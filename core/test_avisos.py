"""Versión 56: los pendientes del dashboard llegan por correo (RF-037)."""
from datetime import timedelta
from io import StringIO

from django.contrib.auth.models import User
from django.core import mail
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import override_settings

from core import avisos
from core.testing import PortalTestCase, portal_today
from operations.models import Commitment

ON = override_settings(SGR_AVISOS_CORREO=True, SGR_URL_BASE="https://sgr.ejemplo.cl")


class EmailNoticesTests(PortalTestCase):
    def setUp(self):
        self.user = User.objects.get(username="matias.cavieres")
        self.user.email = "matias@sgr.example"
        self.user.save(update_fields=["email"])
        self.officer = self.user.profile.officer
        open_ones = Commitment.objects.filter(delegation=self.officer.delegation, deleted_at__isnull=True).exclude(
            status=Commitment.Status.FULFILLED
        )
        from organization.models import Officer

        self.other = Officer.objects.filter(delegation=self.officer.delegation).exclude(pk=self.officer.pk).first()
        Commitment.objects.filter(responsible_officer=self.officer).update(responsible_officer=self.other)
        today = portal_today()
        self.late, self.soon, self.far = list(open_ones[:3])
        Commitment.objects.filter(pk=self.late.pk).update(responsible_officer=self.officer, due_date=today - timedelta(days=3))
        Commitment.objects.filter(pk=self.soon.pk).update(responsible_officer=self.officer, due_date=today + timedelta(days=2))
        Commitment.objects.filter(pk=self.far.pk).update(responsible_officer=self.officer, due_date=today + timedelta(days=60))

    def test_the_summary_has_the_late_and_the_soon_commitments_of_the_person(self):
        summary = avisos.summary_for(self.user)
        self.assertEqual(len(summary.overdue), 1)
        self.assertEqual(len(summary.due_soon), 1)
        self.assertEqual(summary.overdue[0]["requester"], self.late.requester)

    def test_a_fulfilled_commitment_is_not_mentioned(self):
        Commitment.objects.filter(pk=self.late.pk).update(status=Commitment.Status.FULFILLED)
        self.assertEqual(avisos.summary_for(self.user).overdue, [])

    @ON
    def test_the_email_lists_them_with_links_to_the_system(self):
        out = StringIO()
        call_command("enviar_avisos", "--usuario", "matias.cavieres", stdout=out)
        self.assertEqual(len(mail.outbox), 1)
        message = mail.outbox[0]
        self.assertEqual(message.to, ["matias@sgr.example"])
        self.assertIn("pendiente", message.subject)
        self.assertIn(self.late.requester, message.body)
        self.assertIn("https://sgr.ejemplo.cl/compromisos/", message.body)
        html = message.alternatives[0][0]
        self.assertIn("Compromisos a tu cargo que ya vencieron", html)
        self.assertIn("Avisos enviados: 1", out.getvalue())

    @ON
    def test_nobody_is_written_when_there_is_nothing_pending(self):
        from evidence.models import Evidence

        Commitment.objects.filter(responsible_officer=self.officer).update(responsible_officer=self.other)
        Evidence.objects.filter(review_status=Evidence.ReviewStatus.PENDING).update(review_status=Evidence.ReviewStatus.APPROVED)
        call_command("enviar_avisos", "--usuario", "matias.cavieres", stdout=StringIO())
        self.assertEqual(mail.outbox, [])

    def test_turned_off_nothing_is_sent(self):
        out = StringIO()
        call_command("enviar_avisos", stdout=out)
        self.assertEqual(mail.outbox, [])
        self.assertIn("apagados", out.getvalue())

    def test_simulate_shows_without_sending(self):
        out = StringIO()
        call_command("enviar_avisos", "--simular", "--usuario", "matias.cavieres", stdout=out)
        self.assertEqual(mail.outbox, [])
        self.assertIn("1 vencido(s), 1 por vencer", out.getvalue())

    def test_clients_and_accounts_without_email_are_left_out(self):
        recipients = {u.username for u in avisos.recipients()}
        self.assertIn("matias.cavieres", recipients)
        self.assertNotIn("cliente1", recipients)
        self.assertFalse(User.objects.filter(username__in=recipients, email="").exists())

    def test_a_reviewer_hears_about_the_evidence_of_others_waiting_for_them(self):
        from evidence.models import Evidence

        self.assertTrue(self.user.has_perm("evidence.add_validation"))
        waiting = (
            Evidence.objects.filter(
                activity__delegation=self.officer.delegation, review_status=Evidence.ReviewStatus.PENDING, deleted_at__isnull=True
            )
            .exclude(author_officer=self.officer)
            .count()
        )
        self.assertGreater(waiting, 0)
        self.assertEqual(avisos.summary_for(self.user).to_review, waiting)

    def test_an_unknown_account_is_an_error(self):
        with self.assertRaises(CommandError):
            call_command("enviar_avisos", "--simular", "--usuario", "no.existe", stdout=StringIO())
