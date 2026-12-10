"""Avisos por correo (v56, RF-037): los pendientes que el dashboard muestra en pantalla llegan también al correo.

Cada día hábil, el comando `enviar_avisos` (temporizador sgr-avisos) manda a cada cuenta interna activa con correo un
resumen de lo que tiene pendiente, con los mismos permisos y la misma delegación que vería al entrar:

- sus compromisos vencidos y los que vencen en los próximos días (`SGR_DIAS_POR_VENCER`, 7 por omisión);
- las evidencias de otras personas que le toca revisar, si tiene permiso para validar.

Si no tiene nada pendiente, no se le escribe. Se activa con SGR_AVISOS_CORREO=True y necesita un servidor de correo
(EMAIL_HOST y los demás datos del .env).
"""
from dataclasses import dataclass, field
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied
from django.core.mail import send_mail
from django.http import HttpRequest
from django.template.loader import render_to_string
from django.urls import reverse

from core import ui
from core.clients import is_client
from core.commitments import DUE_SOON_DAYS
from core.entry_rules import portal_today

MAX_ROWS = 10


@dataclass
class Summary:
    user: object
    overdue: list = field(default_factory=list)
    due_soon: list = field(default_factory=list)
    to_review: int = 0

    @property
    def total(self):
        return len(self.overdue) + len(self.due_soon) + self.to_review


def enabled():
    return bool(getattr(settings, "SGR_AVISOS_CORREO", False))


def base_url():
    return (getattr(settings, "SGR_URL_BASE", "") or "").rstrip("/")


def link(path):
    return f"{base_url()}{path}" if base_url() else ""


def request_for(user):
    """Una petición mínima de la cuenta, para usar las mismas reglas de permisos y delegación que las pantallas."""
    request = HttpRequest()
    request.user = user
    request.session = {}
    request.method = "GET"
    return request


def summary_for(user, today=None):
    from core.access import request_officer
    from core.crud import registry
    from core.views import reviewable_evidence
    from evidence.models import Evidence
    from operations.models import Commitment

    today = today or portal_today()
    summary = Summary(user)
    request = request_for(user)
    try:
        officer = request_officer(request)
        commitments = registry.get("compromisos")
        if officer is not None and commitments.has_perm(user, "view"):
            mine = (
                commitments.get_queryset(request)
                .filter(responsible_officer=officer)
                .exclude(status=Commitment.Status.FULFILLED)
                .order_by("due_date", "pk")
            )
            for commitment in mine.filter(due_date__lte=today + timedelta(days=DUE_SOON_DAYS)):
                row = {
                    "code": commitments.code_of(commitment) or f"N.° {commitment.pk}",
                    "requester": commitment.requester,
                    "due": ui.fmt_date(commitment.due_date),
                    "url": link(reverse("core:compromisos_detail", args=[commitment.pk])),
                }
                (summary.overdue if commitment.due_date < today else summary.due_soon).append(row)
        if user.has_perm("evidence.add_validation"):
            summary.to_review = reviewable_evidence(request)[1].filter(review_status=Evidence.ReviewStatus.PENDING).count()
    except PermissionDenied:  # cuenta sin delegación asignada: no hay nada que avisarle
        return summary
    return summary


def recipients():
    User = get_user_model()
    for user in User.objects.filter(is_active=True).exclude(email="").order_by("username"):
        if not is_client(user):
            yield user


def send(summary):
    context = {
        "summary": summary,
        "name": summary.user.get_full_name() or summary.user.get_username(),
        "days": DUE_SOON_DAYS,
        "max_rows": MAX_ROWS,
        "overdue": summary.overdue[:MAX_ROWS],
        "due_soon": summary.due_soon[:MAX_ROWS],
        "review_url": link(reverse("core:validate_list")),
        "home_url": link(reverse("core:login")),
        "institution": "Ilustre Municipalidad de La Serena",
    }
    subject = f"SGR: tienes {summary.total} pendiente{'s' if summary.total != 1 else ''}"
    send_mail(
        subject,
        render_to_string("core/email/avisos.txt", context),
        None,
        [summary.user.email],
        html_message=render_to_string("core/email/avisos.html", context),
    )
