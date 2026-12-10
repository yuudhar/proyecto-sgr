"""Versión 54: las tarjetas del Kanban se arrastran a otra columna para cambiarlas de estado.

El arrastre en el navegador (kanban-dnd.js) envía lo mismo que el botón de la tarjeta, así que aquí se prueba lo que lo
hace posible y seguro: qué tableros y tarjetas se pueden arrastrar, a qué columnas puede pasar cada tarjeta, que el
servidor siga revisando cada cambio y que los estados que piden datos abran el formulario con ese estado elegido.
"""
from django.urls import reverse

from core.models import AuditLog
from core.registry import registry
from core.testing import PortalTestCase
from operations.models import Activity, Commitment, QuarterChangeRequest, TubeItem
from operations import tube

TABLEROS = ("agenda", "compromisos", "tubo-de-cartas", "eventos-de-organizaciones", "actividades", "cambios-trimestre")


def board_url(slug):
    return reverse("core:atencion") if slug == "actividades" else registry.get(slug).url("list")


def cards(response):
    return [card for column in response.context["board"]["columns"] for card in column["cards"]]


class KanbanDragTests(PortalTestCase):
    """Qué se puede arrastrar y a dónde."""

    def test_the_six_boards_with_states_can_be_dragged_by_who_can_change_them(self):
        self.login_as("admin")
        for slug in TABLEROS:
            with self.subTest(tablero=slug):
                response = self.client.get(board_url(slug), {"vista": "kanban"})
                self.assertTrue(registry.get(slug).canvas.movable)
                self.assertTrue(response.context["board"]["can_drag"])
                self.assertContains(response, "data-canvas-board")
                self.assertContains(response, "Arrastra una tarjeta a otra columna")
                self.assertContains(response, "core/js/kanban-dnd.js")

    def test_a_reader_cannot_drag_and_does_not_see_the_hint(self):
        self.login_as("consulta1")
        for slug in ("agenda", "actividades"):
            with self.subTest(tablero=slug):
                response = self.client.get(board_url(slug), {"vista": "kanban"})
                self.assertFalse(response.context["board"]["can_drag"])
                self.assertNotContains(response, "data-canvas-card")
                self.assertNotContains(response, "Arrastra una tarjeta a otra columna")

    def test_each_column_says_its_state_and_each_card_only_the_states_it_can_reach(self):
        self.login_as("admin")
        response = self.client.get(registry.get("compromisos").url("list"), {"vista": "kanban"})
        self.assertContains(response, 'data-canvas-column="in_progress"')
        for card in cards(response):
            with self.subTest(compromiso=card["code"]):
                status = card["row"].obj.status
                self.assertEqual(set(card["targets"].split()), set(Commitment.TRANSITIONS[status]))
                self.assertNotIn(status, card["targets"].split())

    def test_each_target_has_the_button_the_drop_uses(self):
        self.login_as("admin")
        response = self.client.get(registry.get("agenda").url("list"), {"vista": "kanban"})
        html = response.content.decode()
        card = next(card for card in cards(response) if card["targets"])
        for value in card["targets"].split():
            self.assertIn(f'data-move-to="{value}"', html)


class AttentionMoveTests(PortalTestCase):
    """El estado de una atención se cambia desde el tablero."""

    def activity(self, delegation):
        activity = Activity.objects.filter(
            deleted_at__isnull=True, delegation=delegation, status=Activity.Status.REGISTERED
        ).first()
        if activity is None:
            activity = Activity.objects.filter(deleted_at__isnull=True, delegation=delegation).first()
            Activity.objects.filter(pk=activity.pk).update(status=Activity.Status.REGISTERED)
            activity.refresh_from_db()
        return activity

    def move(self, activity, status):
        return self.client.post(registry.get("actividades").url("move", activity.pk), {"estado": status})

    def test_closing_an_attention_from_the_board_also_closes_its_tube_activity(self):
        activity = self.activity(self.north)
        item = tube.create_for_activity(activity)
        self.login_as("matias.cavieres")
        self.move(activity, Activity.Status.CLOSED)
        activity.refresh_from_db()
        item.refresh_from_db()
        self.assertEqual(activity.status, Activity.Status.CLOSED)
        self.assertEqual(item.status, TubeItem.Status.FULFILLED)
        self.assertTrue(
            AuditLog.objects.filter(affected_entity="Activity", record_id=activity.pk, event="Registro modificado").exists()
        )

    def test_an_attention_can_go_back_to_in_progress(self):
        activity = self.activity(self.north)
        Activity.objects.filter(pk=activity.pk).update(status=Activity.Status.CLOSED)
        self.login_as("matias.cavieres")
        self.move(activity, Activity.Status.IN_PROGRESS)
        activity.refresh_from_db()
        self.assertEqual(activity.status, Activity.Status.IN_PROGRESS)

    def test_a_reader_gets_403_and_the_attention_does_not_change(self):
        activity = self.activity(self.north)
        self.login_as("consulta1")
        self.assertEqual(self.move(activity, Activity.Status.CLOSED).status_code, 403)
        activity.refresh_from_db()
        self.assertEqual(activity.status, Activity.Status.REGISTERED)

    def test_an_attention_of_another_delegation_cannot_be_moved(self):
        activity = self.activity(self.south)
        self.login_as("matias.cavieres")
        self.assertEqual(self.move(activity, Activity.Status.CLOSED).status_code, 404)
        activity.refresh_from_db()
        self.assertEqual(activity.status, Activity.Status.REGISTERED)


class QuarterChangeDragTests(PortalTestCase):
    """Una solicitud de cambio de trimestre se arrastra a Aprobada o Rechazada y se resuelve en su formulario."""

    def setUp(self):
        self.request = QuarterChangeRequest.objects.filter(status=QuarterChangeRequest.Status.PENDING).first()
        self.crud = registry.get("cambios-trimestre")
        self.login_as("jefatura1")

    def card_of(self, response, request):
        return next(card for card in cards(response) if card["row"].obj.pk == request.pk)

    def test_a_pending_request_can_go_to_approved_or_rejected_through_the_form(self):
        response = self.client.get(self.crud.url("list"), {"vista": "kanban"})
        card = self.card_of(response, self.request)
        self.assertEqual(card["targets"].split(), ["approved", "rejected"])
        self.assertEqual(card["moves"], [])
        edit = self.crud.url("update", self.request.pk)
        self.assertEqual([url for _, _, url in card["form_moves"]], [f"{edit}?estado=approved", f"{edit}?estado=rejected"])
        self.assertContains(response, f'href="{edit}?estado=rejected" data-modal-form')

    def test_the_form_opens_with_the_decision_where_the_card_was_dropped(self):
        response = self.client.get(self.crud.url("update", self.request.pk), {"estado": "rejected"})
        self.assertEqual(response.context["form"]["status"].value(), QuarterChangeRequest.Status.REJECTED)

    def test_an_unknown_decision_is_ignored(self):
        response = self.client.get(self.crud.url("update", self.request.pk), {"estado": "cualquier-cosa"})
        self.assertEqual(response.context["form"]["status"].value(), QuarterChangeRequest.Status.PENDING)

    def test_a_decision_cannot_skip_the_form(self):
        response = self.client.post(self.crud.url("move", self.request.pk), {"estado": "approved"}, follow=True)
        self.assertContains(response, "Ese cambio de estado no está permitido.")
        self.request.refresh_from_db()
        self.assertEqual(self.request.status, QuarterChangeRequest.Status.PENDING)

    def test_a_resolved_request_cannot_be_dragged(self):
        QuarterChangeRequest.objects.filter(pk=self.request.pk).update(status=QuarterChangeRequest.Status.REJECTED)
        response = self.client.get(self.crud.url("list"), {"vista": "kanban"})
        self.assertEqual(self.card_of(response, self.request)["targets"], "")
