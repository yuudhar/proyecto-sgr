"""Versión 56, RF-020: los compromisos cumplidos a tiempo suman al resultado del funcionario (con peso configurable)."""
from datetime import timedelta
from decimal import Decimal
from io import StringIO

from django.contrib.auth.models import User
from django.core.management import call_command
from django.test import override_settings
from django.utils import timezone

from core.commitments import record_status
from core.testing import PortalTestCase
from operations.models import Commitment
from organization.models import Officer
from planning import commitment_bonus, feedback, periods
from planning.models import Adjustment, Period

WEIGHT_10 = override_settings(SGR_PESO_COMPROMISOS="10")


class CommitmentBonusTests(PortalTestCase):
    def setUp(self):
        self.user = User.objects.get(username="matias.cavieres")
        self.officer = self.user.profile.officer
        self.today = timezone.localdate()
        self.period = periods.containing(self.today)
        other = Officer.objects.filter(delegation=self.officer.delegation).exclude(pk=self.officer.pk).first()
        Commitment.objects.filter(responsible_officer=self.officer).update(responsible_officer=other)
        mine = list(Commitment.objects.filter(delegation=self.officer.delegation, deleted_at__isnull=True)[:4])
        self.on_time, self.late, self.overdue, self.future = mine
        plan = (
            (self.on_time, 5, Commitment.Status.FULFILLED),
            (self.late, -10, Commitment.Status.FULFILLED),
            (self.overdue, -3, Commitment.Status.PENDING),
            (self.future, 15, Commitment.Status.PENDING),
        )
        for commitment, days, status in plan:
            Commitment.objects.filter(pk=commitment.pk).update(
                responsible_officer=self.officer, due_date=self.today + timedelta(days=days), status=status
            )
            commitment.refresh_from_db()
            if status == Commitment.Status.FULFILLED:
                record_status(self.user, commitment, Commitment.Status.IN_PROGRESS, status)  # realizado hoy

    def bonus(self):
        return Adjustment.objects.filter(
            officer=self.officer, period=self.period, reason__startswith=commitment_bonus.REASON_PREFIX, deleted_at__isnull=True
        )

    def test_with_weight_zero_commitments_do_not_add_anything(self):
        self.assertIsNone(commitment_bonus.sync(self.officer.pk, self.period, self.user))
        self.assertFalse(self.bonus().exists())

    @WEIGHT_10
    def test_only_the_due_or_done_ones_count_and_only_on_time_ones_add(self):
        self.assertEqual(commitment_bonus.counted(self.officer.pk, self.period), (1, 3))
        adjustment = commitment_bonus.sync(self.officer.pk, self.period, self.user)
        self.assertEqual(adjustment.kind, Adjustment.Kind.BONUS)
        self.assertEqual(adjustment.percentage_value, Decimal("3.33"))
        self.assertIn("1 de 3", adjustment.reason)

    @WEIGHT_10
    def test_the_bonus_reaches_the_result_of_the_officer(self):
        before = feedback.net_by_officer(self.period, [self.officer.pk]).get(self.officer.pk, Decimal(0))
        commitment_bonus.sync(self.officer.pk, self.period, self.user)
        after = feedback.net_by_officer(self.period, [self.officer.pk])[self.officer.pk]
        self.assertEqual(after - before, Decimal("3.33"))

    @WEIGHT_10
    def test_fulfilling_a_commitment_updates_the_bonus_by_itself(self):
        commitment_bonus.sync(self.officer.pk, self.period, self.user)
        with self.captureOnCommitCallbacks(execute=True):
            self.overdue.due_date = self.today + timedelta(days=1)
            self.overdue.status = Commitment.Status.FULFILLED
            self.overdue.save()
            record_status(self.user, self.overdue, Commitment.Status.PENDING, Commitment.Status.FULFILLED)
        self.assertEqual(self.bonus().count(), 1)
        self.assertEqual(self.bonus().get().percentage_value, Decimal("6.67"))

    @WEIGHT_10
    def test_a_recalculation_keeps_a_single_adjustment(self):
        commitment_bonus.sync(self.officer.pk, self.period, self.user)
        commitment_bonus.sync(self.officer.pk, self.period, self.user)
        call_command("bonificar_compromisos", stdout=StringIO())
        self.assertEqual(self.bonus().count(), 1)

    def test_putting_the_weight_back_to_zero_archives_the_bonus(self):
        with WEIGHT_10:
            commitment_bonus.sync(self.officer.pk, self.period, self.user)
        out = StringIO()
        call_command("bonificar_compromisos", stdout=out)
        self.assertFalse(self.bonus().exists())
        self.assertIn("no suman", out.getvalue())

    @WEIGHT_10
    def test_nothing_on_time_means_no_bonus(self):
        Commitment.objects.filter(pk=self.on_time.pk).update(status=Commitment.Status.PENDING)
        self.assertIsNone(commitment_bonus.sync(self.officer.pk, self.period, self.user))
        self.assertFalse(self.bonus().exists())

    @WEIGHT_10
    def test_a_closed_period_is_not_touched(self):
        Period.objects.filter(pk=self.period.pk).update(status=Period.Status.CLOSED)
        self.assertIsNone(commitment_bonus.sync_for_commitment(self.officer.pk, self.on_time.due_date, self.user))
        self.assertFalse(self.bonus().exists())

    @override_settings(SGR_PESO_COMPROMISOS="no-es-numero")
    def test_a_wrong_weight_counts_as_zero(self):
        self.assertFalse(commitment_bonus.enabled())
