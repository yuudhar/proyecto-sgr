"""Versión 58: historial de valores de los parámetros con su vigencia (RF-038), leído de la auditoría."""

from django.urls import reverse
from django.utils import timezone

from core.audit import log_event
from core.crud import version_of
from core.historial import plain_number, split_values
from core.models import AuditLog
from core.testing import PortalTestCase
from organization.models import Position, PositionItem


class ParameterHistoryTests(PortalTestCase):
    """La ficha de un parámetro muestra qué valor tuvo cada campo y desde cuándo hasta cuándo rigió."""

    def setUp(self):
        self.admin = self.login_as("admin")
        self.position_item = PositionItem.objects.filter(kind=PositionItem.Kind.NORMAL, deleted_at__isnull=True).first()

    def detail(self, obj=None, slug="items_de_cargo"):
        obj = obj or self.position_item
        return self.client.get(reverse(f"core:{slug}_detail", args=[obj.pk]))

    def change_weight(self, weight):
        item = self.position_item
        item.refresh_from_db()
        response = self.client.post(
            reverse("core:items_de_cargo_update", args=[item.pk]),
            {
                "position": item.position_id,
                "item": item.item_id,
                "kind": item.kind,
                "weight": weight,
                "max_cap": item.max_cap or "",
                "valid_from": item.valid_from.isoformat(),
                "valid_until": item.valid_until.isoformat() if item.valid_until else "",
                "_version": version_of(item),
            },
        )
        self.assertEqual(response.status_code, 302, getattr(response, "context", None) and response.context.get("form").errors)

    def test_a_changed_weight_shows_the_previous_and_new_value_who_and_when(self):
        before = plain_number(f"{self.position_item.weight}")
        self.change_weight("33.50")
        response = self.detail()
        self.assertContains(response, "Historial de cambios")
        entry = response.context["history"]["entries"][0]
        self.assertEqual(entry.event, "Registro modificado")
        self.assertEqual(entry.user, self.admin.get_full_name() or "admin")
        change = entry.changes[0]
        self.assertEqual(change.label, "Ponderador")
        self.assertEqual(change.before, before)
        self.assertEqual(change.after, "33.5")
        self.assertIsNone(change.until)
        self.assertContains(response, "Vigente")

    def test_each_value_is_valid_until_the_next_change_of_the_same_field(self):
        self.change_weight("20.00")
        self.change_weight("25.00")
        entries = self.detail().context["history"]["entries"]
        newest, older = entries[0].changes[0], entries[1].changes[0]
        self.assertEqual(older.after, "20")
        self.assertEqual((newest.before, newest.after), ("20", "25"))
        self.assertEqual(older.until, entries[0].date)
        self.assertIsNone(newest.until)

    def test_only_this_record_and_only_active_audit_entries_are_shown(self):
        other = PositionItem.objects.exclude(pk=self.position_item.pk).filter(deleted_at__isnull=True).first()
        log_event(self.admin, "Registro modificado", other, previous="Ponderador: 1.00", new="Ponderador: 2.00")
        hidden = log_event(self.admin, "Registro modificado", self.position_item, previous="Ponderador: 3.00", new="Ponderador: 4.00")
        AuditLog.objects.filter(pk=hidden.pk).update(deleted_at=timezone.now())
        self.assertEqual(self.detail().context["history"]["entries"], [])
        self.assertContains(self.detail(), "no tiene cambios guardados desde las pantallas del SGR")

    def test_creation_and_archive_events_appear_without_field_changes(self):
        log_event(self.admin, "Registro creado", self.position_item, new=str(self.position_item))
        entries = self.detail().context["history"]["entries"]
        self.assertEqual([e.event for e in entries], ["Registro creado"])
        self.assertEqual(entries[0].changes, [])

    def test_the_position_and_period_pages_have_the_history_too(self):
        position = Position.objects.filter(deleted_at__isnull=True).first()
        self.assertContains(self.detail(position, "cargos"), "Historial de cambios")
        from planning.models import Period
        period = Period.objects.filter(deleted_at__isnull=True).first()
        self.assertContains(self.detail(period, "periodos"), "Historial de cambios")

    def test_records_that_are_not_parameters_have_no_history_section(self):
        activity = self.activity_any()
        response = self.client.get(reverse("core:actividades_detail", args=[activity.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertIsNone(response.context["history"])
        self.assertNotContains(response, "Historial de cambios")

    def activity_any(self):
        from operations.models import Activity
        return Activity.objects.filter(deleted_at__isnull=True, delegation=self.north).first()

    def test_the_history_follows_the_permission_to_see_the_parameter(self):
        self.change_weight("30.00")
        self.login_as("coordinacion1")  # Coordinación administra los ponderadores: ve la ficha y su historial
        self.assertContains(self.detail(), "Historial de cambios")
        self.login_as("consulta1")  # Consulta no ve los ponderadores: tampoco su historial
        self.assertEqual(self.detail().status_code, 403)


class SplitValuesTests(PortalTestCase):
    """La auditoría junta los campos con «; »; un valor que tiene «; » adentro no se corta."""

    LABELS = ["Nombre", "Descripción", "Ponderador"]

    def test_values_are_split_by_field_names(self):
        self.assertEqual(
            split_values("Nombre: Visitas; Ponderador: 20.00", self.LABELS),
            [("Nombre", "Visitas"), ("Ponderador", "20.00")],
        )

    def test_a_value_with_a_semicolon_inside_stays_whole(self):
        self.assertEqual(
            split_values("Descripción: Visitas; también llamadas; Ponderador: 20.00", self.LABELS),
            [("Descripción", "Visitas; también llamadas"), ("Ponderador", "20.00")],
        )

    def test_numbers_are_shown_without_extra_zeros(self):
        self.assertEqual([plain_number(v) for v in ("90.00", "95", "33.50", "12.5", "Visitas 2.0 x")], ["90", "95", "33.5", "12.5", "Visitas 2.0 x"])

    def test_empty_text_gives_no_pairs(self):
        self.assertEqual(split_values("", self.LABELS), [])
        self.assertEqual(split_values(None, self.LABELS), [])
