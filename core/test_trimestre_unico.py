"""Versión 54: el trimestre es uno solo para todas las delegaciones (antes, entre la v51 y la v53, podía ser de una)."""
from datetime import date
from decimal import Decimal
from importlib import import_module

from django.apps import apps
from django.urls import reverse
from django.utils import timezone

from core.forms import QuarterAddForm
from core.registry import registry
from core.testing import PortalTestCase
from operations import tube
from operations.quarters import next_period, period_of
from organization.models import Item, Officer
from planning.models import Goal, Period
from planning.periods import containing as periods_containing


def make_period(start, end, **changes):
    values = {"start_date": start, "end_date": end, "computable_days": 60}
    values.update(changes)
    return Period.objects.create(**values)


class QuarterScopeTests(PortalTestCase):
    """Qué período rige para una fecha: el mismo en todas las delegaciones."""

    def test_the_same_quarter_rules_for_every_delegation(self):
        quarter = make_period(date(2031, 1, 1), date(2031, 3, 31))
        self.assertEqual(period_of(date(2031, 2, 1)), quarter)
        # El plazo por defecto del tubo de cartas es el fin de ese mismo trimestre, sin importar la delegación.
        self.assertEqual(tube.default_due_date(date(2031, 2, 1)), date(2031, 3, 31))

    def test_a_date_outside_every_quarter_has_none(self):
        make_period(date(2031, 1, 1), date(2031, 3, 31))
        self.assertIsNone(period_of(date(2031, 5, 1)))

    def test_the_next_quarter_is_the_one_that_follows(self):
        first = make_period(date(2031, 1, 1), date(2031, 3, 31))
        second = make_period(date(2031, 4, 1), date(2031, 6, 30))
        make_period(date(2031, 7, 1), date(2031, 9, 30))
        self.assertEqual(next_period(first), second)

    def test_archived_quarters_do_not_count(self):
        make_period(date(2031, 1, 1), date(2031, 3, 31), deleted_at=timezone.now())
        self.assertIsNone(period_of(date(2031, 2, 1)))

    def test_the_period_has_no_delegation(self):
        self.assertNotIn("delegation", [field.name for field in Period._meta.get_fields()])
        self.assertNotIn("Delegación", str(make_period(date(2031, 1, 1), date(2031, 3, 31))))


class QuarterFormTests(PortalTestCase):
    """Los años y trimestres del formulario."""

    def test_each_quarter_has_its_calendar_dates(self):
        self.assertEqual(QuarterAddForm.dates_of(2031, 1), (date(2031, 1, 1), date(2031, 3, 31)))
        self.assertEqual(QuarterAddForm.dates_of(2031, 2), (date(2031, 4, 1), date(2031, 6, 30)))
        self.assertEqual(QuarterAddForm.dates_of(2031, 3), (date(2031, 7, 1), date(2031, 9, 30)))
        self.assertEqual(QuarterAddForm.dates_of(2031, 4), (date(2031, 10, 1), date(2031, 12, 31)))


class QuarterAddTests(PortalTestCase):
    """La pantalla «Agregar trimestre»."""

    url = "core:quarter_add"

    def data(self, **changes):
        values = {
            "year": 2031,
            "quarter": 1,
            "computable_days": "",
            "collective_threshold": "85",
            "amber_threshold": "60",
            "status": Period.Status.PLANNED,
        }
        values.update(changes)
        return values

    def created(self):
        return Period.objects.filter(start_date=date(2031, 1, 1))

    def test_the_list_offers_the_button_to_who_can_add_periods(self):
        self.login_as("coordinacion1")
        response = self.client.get(reverse("core:periodos_list"))
        self.assertContains(response, reverse(self.url))
        self.assertContains(response, "Agregar trimestre")

    def test_who_cannot_add_periods_gets_403(self):
        self.login_as("matias.cavieres")
        self.assertEqual(self.client.get(reverse(self.url)).status_code, 403)
        self.assertEqual(self.client.post(reverse(self.url), self.data()).status_code, 403)
        self.assertFalse(self.created().exists())

    def test_the_screen_starts_with_this_year_and_does_not_ask_for_delegations(self):
        self.login_as("coordinacion1")
        response = self.client.get(reverse(self.url))
        self.assertEqual(response.status_code, 200)
        form = response.context["form"]
        self.assertEqual(form.initial["year"], date.today().year)
        self.assertNotIn("delegations", form.fields)
        self.assertContains(response, "rige para todas las delegaciones")
        self.assertContains(response, "quarter-add.js")

    def test_a_single_quarter_is_created_for_every_delegation(self):
        self.login_as("coordinacion1")
        response = self.client.post(reverse(self.url), self.data())
        self.assertRedirects(response, reverse("core:periodos_list"), fetch_redirect_response=False)
        self.assertEqual(self.created().count(), 1)
        period = self.created().get()
        self.assertEqual(period.end_date, date(2031, 3, 31))
        self.assertEqual(period.collective_threshold, Decimal("85"))
        self.assertEqual(period.amber_threshold, Decimal("60"))
        self.assertEqual(period.status, Period.Status.PLANNED)

    def test_the_days_are_calculated_when_left_empty(self):
        self.login_as("coordinacion1")
        self.client.post(reverse(self.url), self.data())
        # 2031: del 1 de enero (miércoles) al 31 de marzo hay 64 días de lunes a viernes.
        self.assertEqual(self.created().get().computable_days, 64)

    def test_the_days_written_by_hand_are_kept(self):
        self.login_as("coordinacion1")
        self.client.post(reverse(self.url), self.data(computable_days="60"))
        self.assertEqual(self.created().get().computable_days, 60)

    def test_more_days_than_the_quarter_has_is_refused(self):
        self.login_as("coordinacion1")
        response = self.client.post(reverse(self.url), self.data(computable_days="120"))
        self.assertEqual(response.status_code, 200)
        self.assertIn("computable_days", response.context["form"].errors)
        self.assertFalse(self.created().exists())

    def test_the_amber_threshold_must_be_below_the_goal(self):
        self.login_as("coordinacion1")
        response = self.client.post(reverse(self.url), self.data(amber_threshold="90"))
        self.assertEqual(response.status_code, 200)
        self.assertIn("amber_threshold", response.context["form"].errors)

    def test_an_overlap_with_another_quarter_is_refused(self):
        make_period(date(2031, 2, 1), date(2031, 4, 30))
        self.login_as("coordinacion1")
        response = self.client.post(reverse(self.url), self.data())
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Ya existe un período que se traslapa con ese trimestre")
        self.assertFalse(self.created().exists())

    def test_several_quarters_can_be_open_at_the_same_time(self):
        make_period(date(2030, 10, 1), date(2030, 12, 31), status=Period.Status.ACTIVE)
        self.login_as("coordinacion1")
        response = self.client.post(reverse(self.url), self.data(status=Period.Status.ACTIVE))
        self.assertRedirects(response, reverse("core:periodos_list"), fetch_redirect_response=False)
        self.assertEqual(self.created().get().status, Period.Status.ACTIVE)

    def test_the_other_parameters_are_copied_from_the_last_quarter(self):
        make_period(date(2030, 10, 1), date(2030, 12, 31), compliment_value=Decimal("15"), complaint_value=Decimal("25"))
        self.login_as("coordinacion1")
        self.client.post(reverse(self.url), self.data())
        period = self.created().get()
        self.assertEqual((period.compliment_value, period.complaint_value), (Decimal("15"), Decimal("25")))

    def test_the_creation_is_audited_once(self):
        from core.models import AuditLog

        self.login_as("coordinacion1")
        before = AuditLog.objects.filter(affected_entity="Period", event="Registro creado").count()
        self.client.post(reverse(self.url), self.data())
        after = AuditLog.objects.filter(affected_entity="Period", event="Registro creado").count()
        self.assertEqual(after - before, 1)


class PeriodListAndFormTests(PortalTestCase):
    """El mantenedor de períodos: los mismos para todos y sin delegación."""

    def form_data(self, **changes):
        values = {
            "start_date": "2031-03-15",
            "end_date": "2031-06-30",
            "computable_days": 60,
            "status": Period.Status.PLANNED,
            "collective_threshold": 80,
            "amber_threshold": 60,
            "weighted_cap": 120,
            "compliment_value": 10,
            "complaint_value": 30,
            "compliment_limit": 3,
            "parameters_version": "1",
        }
        values.update(changes)
        return values

    def test_every_delegation_sees_the_same_periods(self):
        quarter = make_period(date(2031, 1, 1), date(2031, 3, 31))
        user = self.login_as("jefatura1")
        self.give_perm(user, "planning.view_period")
        shown = [row.obj.pk for row in self.client.get(reverse("core:periodos_list"), {"q": ""}).context["rows"]]
        self.assertIn(quarter.pk, shown)

    def test_the_form_does_not_ask_for_a_delegation(self):
        self.login_as("coordinacion1")
        response = self.client.get(reverse("core:periodos_create"))
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("delegation", response.context["form"].fields)

    def test_the_form_refuses_an_overlap_with_any_period(self):
        make_period(date(2031, 1, 1), date(2031, 3, 31))
        self.login_as("coordinacion1")
        response = self.client.post(reverse("core:periodos_create"), self.form_data())
        self.assertEqual(response.status_code, 200)
        self.assertIn("start_date", response.context["form"].errors)

    def test_a_period_that_does_not_overlap_is_saved(self):
        make_period(date(2031, 1, 1), date(2031, 3, 31))
        self.login_as("coordinacion1")
        response = self.client.post(reverse("core:periodos_create"), self.form_data(start_date="2031-04-01"))
        self.assertEqual(response.status_code, 302)


    def test_the_current_quarter_can_be_edited_while_other_quarters_are_open(self):
        make_period(date(2031, 1, 1), date(2031, 3, 31), status=Period.Status.ACTIVE)
        current = make_period(date(2031, 4, 1), date(2031, 6, 30), status=Period.Status.ACTIVE)
        self.login_as("coordinacion1")
        response = self.client.post(
            registry.get("periodos").url("update", current.pk),
            self.form_data(start_date="2031-04-01", status=Period.Status.ACTIVE, computable_days=62),
        )
        self.assertEqual(response.status_code, 302)
        current.refresh_from_db()
        self.assertEqual(current.computable_days, 62)

    def test_two_open_periods_still_cannot_overlap(self):
        make_period(date(2031, 1, 1), date(2031, 3, 31), status=Period.Status.ACTIVE)
        self.login_as("coordinacion1")
        response = self.client.post(reverse("core:periodos_create"), self.form_data(status=Period.Status.ACTIVE))
        self.assertEqual(response.status_code, 200)
        self.assertIn("start_date", response.context["form"].errors)

    def test_the_current_period_is_the_one_of_today(self):
        from core import entry_rules
        from core.results import current_period

        today = entry_rules.portal_today()
        Period.objects.update(deleted_at=timezone.now())
        of_today = make_period(today.replace(day=1), today.replace(day=28), status=Period.Status.PLANNED)
        make_period(date(today.year + 3, 1, 1), date(today.year + 3, 3, 31), status=Period.Status.ACTIVE)
        self.assertEqual(periods_containing(today), of_today)
        self.assertEqual(current_period(), of_today)

class PeriodMergeTests(PortalTestCase):
    """La migración de la v54 une los trimestres que quedaron repetidos (uno por delegación) en uno solo."""

    def merge(self):
        import_module("planning.migrations.0009_periodo_unico_v54").unir_periodos(apps, None)

    def goal_in(self, period):
        officer = Officer.objects.filter(deleted_at__isnull=True).first()
        return Goal.objects.create(
            target_value=5, unit="atenciones", weight=100, item=Item.objects.first(), officer=officer, period=period
        )

    def test_quarters_with_the_same_dates_become_one_and_keep_their_goals(self):
        first = make_period(date(2031, 1, 1), date(2031, 3, 31))
        repeated = make_period(date(2031, 1, 1), date(2031, 3, 31))
        goal = self.goal_in(repeated)
        self.merge()
        self.assertEqual(list(Period.objects.filter(start_date=date(2031, 1, 1))), [first])
        goal.refresh_from_db()
        self.assertEqual(goal.period, first)

    def test_the_active_status_is_kept_when_joining(self):
        first = make_period(date(2031, 1, 1), date(2031, 3, 31), status=Period.Status.PLANNED)
        make_period(date(2031, 1, 1), date(2031, 3, 31), status=Period.Status.ACTIVE)
        self.merge()
        first.refresh_from_db()
        self.assertEqual(first.status, Period.Status.ACTIVE)

    def test_the_archived_copy_does_not_win_and_different_dates_are_left_alone(self):
        archived = make_period(date(2031, 1, 1), date(2031, 3, 31), deleted_at=timezone.now())
        alive = make_period(date(2031, 1, 1), date(2031, 3, 31))
        other = make_period(date(2031, 4, 1), date(2031, 6, 30))
        self.merge()
        self.assertFalse(Period._base_manager.filter(pk=archived.pk).exists())
        self.assertTrue(Period.objects.filter(pk=alive.pk).exists())
        self.assertTrue(Period.objects.filter(pk=other.pk).exists())
