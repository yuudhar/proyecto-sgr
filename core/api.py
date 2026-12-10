"""API de la app móvil (v55): iniciar sesión, ver los compromisos propios y subir evidencias desde el celular.

La app la usa el Funcionario en terreno. La aprobación de las evidencias sigue en la plataforma web («Validar
evidencias»), como cualquier otra evidencia: la app solo ve en qué quedó cada una.

Decisiones:

* **Sin tablas nuevas.** El token es una firma de Django (`django.core.signing`) con el id de la cuenta y una huella de
  su contraseña: vence a las `API_TOKEN_HOURS` horas y deja de servir en cuanto la persona cambia su clave o su cuenta
  se desactiva. Cerrar sesión en la app borra el token del celular.
* **Las mismas reglas que la web.** Subir una evidencia usa el mismo formulario (tipo real del archivo y tamaño máximo),
  el mismo guardado (código EVD-…, metadatos, aviso en vivo) y la misma auditoría que la pantalla Evidencias. Se exige
  el permiso de crear evidencias y solo se ven los compromisos de los que la persona es responsable, en su delegación.
* **Respuestas sin detalles internos.** Los errores son JSON con un mensaje para mostrar en la app; una cuenta que no
  existe y una clave equivocada responden igual.
"""
import json

from django.conf import settings
from django.contrib.auth import authenticate, get_user_model
from django.core import signing
from django.db import IntegrityError
from django.db.models import Case, IntegerField, Value, When
from django.http import JsonResponse
from django.utils.crypto import constant_time_compare, salted_hmac
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from core import login_limit, mfa, ui
from core.access import request_officer
from core.audit import log_event
from core.clients import is_client
from core.crud import CrudCreateView, registry
from evidence.models import Evidence, Validation
from operations.models import Commitment

TOKEN_SALT = "sgr.api.v1"
LOGIN_LIMIT = login_limit.LIMIT  # intentos fallidos seguidos por cuenta y dirección IP
LOGIN_WINDOW = login_limit.WINDOW  # segundos que dura el bloqueo


def error(message, status, **extra):
    return JsonResponse({"error": message, **extra}, status=status)


# ------------------------------------------------------------------------------------------------------------------
# Token
# ------------------------------------------------------------------------------------------------------------------
def fingerprint(user):
    """Huella de la contraseña y del estado de la cuenta: cambia si se cambia la clave o se desactiva la cuenta."""
    return salted_hmac(TOKEN_SALT, f"{user.pk}:{user.password}:{user.is_active}").hexdigest()[:24]


def make_token(user):
    return signing.dumps({"u": user.pk, "h": fingerprint(user)}, salt=TOKEN_SALT, compress=True)


def user_from_token(token):
    """La cuenta del token, o None si el token no es válido, venció o la clave cambió."""
    try:
        data = signing.loads(token, salt=TOKEN_SALT, max_age=settings.API_TOKEN_HOURS * 3600)
    except signing.BadSignature:  # también SignatureExpired
        return None
    if not isinstance(data, dict):
        return None
    user = get_user_model().objects.filter(pk=data.get("u"), is_active=True).first()
    if user is None or not constant_time_compare(str(data.get("h", "")), fingerprint(user)):
        return None
    return user


def can_use_app(user):
    """La app es para funcionarios con permiso de subir evidencias; los clientes y las cuentas sin ficha, no."""
    if is_client(user):
        return False
    profile = getattr(user, "profile", None)
    if profile is None or profile.officer_id is None:
        return False
    return registry.get("evidencias").can_add(user)


def api_view(view):
    """Autentica con «Authorization: Bearer <token>» y deja la cuenta en request.user (sin sesión ni cookies)."""

    def wrapper(request, *args, **kwargs):
        header = request.headers.get("Authorization", "")
        token = header[7:].strip() if header.startswith("Bearer ") else ""
        user = user_from_token(token) if token else None
        if user is None:
            return error("Tu sesión venció o no es válida. Vuelve a iniciar sesión.", 401)
        if not can_use_app(user):
            return error("Esta cuenta no puede usar la app.", 403)
        request.user = user
        return view(request, *args, **kwargs)

    wrapper.__name__ = view.__name__
    wrapper.__doc__ = view.__doc__
    return csrf_exempt(wrapper)


# ------------------------------------------------------------------------------------------------------------------
# Datos que ve la app
# ------------------------------------------------------------------------------------------------------------------
def person(user):
    officer = user.profile.officer
    position = getattr(officer, "position", None)
    return {
        "usuario": user.username,
        "nombre": officer.name,
        "cargo": str(position) if position else "",
        "delegacion": officer.delegation.name if officer.delegation_id else "",
    }


def evidence_data(evidence):
    last = evidence.validations.order_by("-date", "-pk").first()
    return {
        "codigo": evidence.unique_code,
        "estado": evidence.review_status,
        "estado_texto": evidence.get_review_status_display(),
        "subida": ui.fmt_date(evidence.uploaded_at),
        "observacion": (last.notes or "") if last is not None else "",
    }


def commitment_data(commitment, detail=False):
    crud = registry.get("compromisos" if commitment.physical else "agenda")
    activity = getattr(commitment, "origin_activity", None)
    data = {
        "id": commitment.pk,
        "codigo": crud.code_of(commitment) or f"N.° {commitment.pk}",
        "tipo": "Compromiso en terreno" if commitment.physical else "Agenda colectiva",
        "solicitante": commitment.requester,
        "descripcion": commitment.description or "",
        "territorio": str(commitment.territory) if commitment.territory_id else "",
        "fecha_comprometida": ui.fmt_date(commitment.due_date),
        "estado": commitment.status,
        "estado_texto": commitment.get_status_display(),
        "puede_subir": activity is not None and activity.deleted_at is None,
    }
    evidences = list(
        Evidence.objects.filter(activity=activity, deleted_at__isnull=True).order_by("-uploaded_at")
    ) if activity is not None else []
    data["evidencias_pendientes"] = sum(e.review_status == Evidence.ReviewStatus.PENDING for e in evidences)
    data["evidencias_total"] = len(evidences)
    if detail:
        data["atencion"] = (
            {"id": activity.pk, "codigo": registry.get("actividades").code_of(activity), "fecha": ui.fmt_date(activity.date)}
            if activity is not None
            else None
        )
        data["evidencias"] = [evidence_data(e) for e in evidences]
    return data


def own_commitments(request):
    """Los compromisos de los que la persona es responsable, en su delegación: primero los abiertos, por fecha."""
    officer = request_officer(request)
    done = Case(When(status=Commitment.Status.FULFILLED, then=Value(1)), default=Value(0), output_field=IntegerField())
    return (
        Commitment.objects.filter(
            responsible_officer=officer, delegation_id=officer.delegation_id, deleted_at__isnull=True
        )
        .select_related("territory", "origin_activity")
        .annotate(done=done)
        .order_by("done", "due_date", "pk")
    )


# ------------------------------------------------------------------------------------------------------------------
# Vistas
# ------------------------------------------------------------------------------------------------------------------
def client_ip(request):
    return request.META.get("REMOTE_ADDR", "")


@csrf_exempt
@require_POST
def login(request):
    """POST {usuario, clave[, codigo]} → {token, vence_en_horas, persona}. Cinco intentos fallidos bloquean 15 minutos.

    Si la cuenta tiene la verificación en dos pasos, sin «codigo» (o con uno equivocado) responde 401 con
    «requiere_codigo»; si le es obligatoria y aún no la activa, 403 con «requiere_activacion».
    """
    try:
        body = json.loads(request.body or b"{}") if request.content_type == "application/json" else request.POST
    except ValueError:
        return error("La solicitud no es válida.", 400)
    username = str(body.get("usuario", "")).strip()[:150]
    password = str(body.get("clave", ""))
    if not username or not password:
        return error("Escribe tu usuario y tu clave.", 400)
    if login_limit.blocked(request, username, scope="api"):
        return error("Demasiados intentos fallidos. Espera 15 minutos y vuelve a intentarlo.", 429)
    user = authenticate(request, username=username, password=password)
    if user is None:
        login_limit.failed(request, username, scope="api")
        return error("Usuario o clave incorrectos.", 401)
    if not can_use_app(user):
        log_event(user, "Acceso a la app móvil rechazado", user, new="La cuenta no puede subir evidencias")
        return error("Esta cuenta no puede usar la app.", 403)
    login_limit.clear(request, username, scope="api")
    # v56: la verificación en dos pasos también vale para la app.
    if mfa.enabled(user):
        code = str(body.get("codigo", "")).strip()[:16]
        if not code:
            return error("Escribe el código de 6 dígitos de tu app autenticadora.", 401, requiere_codigo=True)
        if login_limit.blocked(request, username, scope="api-mfa"):
            return error("Demasiados códigos equivocados. Espera 15 minutos y vuelve a intentarlo.", 429)
        if not mfa.check_login(user, code):
            login_limit.failed(request, username, scope="api-mfa")
            return error("El código no es correcto o ya se usó. Escribe el que muestra ahora tu app.", 401, requiere_codigo=True)
        login_limit.clear(request, username, scope="api-mfa")
    elif mfa.required(user):
        return error(
            "Primero activa la verificación en dos pasos ingresando a la web del SGR; después vuelve a la app.",
            403,
            requiere_activacion=True,
        )
    log_event(user, "Inicio de sesión en la app móvil", user)
    return JsonResponse(
        {"token": make_token(user), "vence_en_horas": settings.API_TOKEN_HOURS, "persona": person(user)}
    )


@api_view
@require_GET
def me(request):
    return JsonResponse({"persona": person(request.user)})


@api_view
@require_GET
def commitments(request):
    return JsonResponse({"compromisos": [commitment_data(c) for c in own_commitments(request)]})


@api_view
@require_GET
def commitment_detail(request, pk):
    commitment = own_commitments(request).filter(pk=pk).first()
    if commitment is None:
        return error("Ese compromiso no existe o no está a tu cargo.", 404)
    return JsonResponse({"compromiso": commitment_data(commitment, detail=True)})


@api_view
@require_http_methods(["POST"])
def upload_evidence(request, pk):
    """POST multipart con «archivo»: crea la evidencia de la atención del compromiso, pendiente de revisión."""
    commitment = own_commitments(request).filter(pk=pk).first()
    if commitment is None:
        return error("Ese compromiso no existe o no está a tu cargo.", 404)
    activity = getattr(commitment, "origin_activity", None)
    if activity is None or activity.deleted_at is not None:
        return error("Este compromiso no tiene una atención a la que subir evidencias.", 409)
    if "archivo" not in request.FILES:
        return error("Elige una foto o un archivo para subir.", 400)
    crud = registry.get("evidencias")
    view = CrudCreateView(crud=crud)
    view.request = request
    request.FILES["file_link"] = request.FILES["archivo"]
    form = view.make_form(
        request, data={"activity": activity.pk, "author_officer": request_officer(request).pk}
    )
    if not form.is_valid():
        messages = [str(m) for field in form.errors.values() for m in field]
        return error(" ".join(messages) or "No se pudo guardar la evidencia.", 400)
    try:
        evidence = view.save(request, form, creating=True)
    except IntegrityError:
        return error("No se pudo guardar la evidencia. Inténtalo de nuevo.", 409)
    return JsonResponse({"evidencia": evidence_data(evidence)}, status=201)


# ------------------------------------------------------------------------------------------------------------------
# v56: novedades para el aviso dentro de la app
# ------------------------------------------------------------------------------------------------------------------
NEWS_MAX_DAYS = 30
NEWS_LIMIT = 20
NEWS_DECISION = {"approved": "aprobada", "rejected": "rechazada", "flagged": "observada"}  # «la evidencia quedó…»


def news_since(raw):
    """La fecha «desde» que manda la app (ISO 8601); por omisión, el último día. No más de 30 días atrás."""
    from datetime import timedelta

    from django.utils import timezone
    from django.utils.dateparse import parse_datetime

    now = timezone.now()
    since = parse_datetime(raw or "") if raw else None
    if since is not None and timezone.is_naive(since):
        since = timezone.make_aware(since)
    if since is None:
        since = now - timedelta(days=1)
    return max(min(since, now), now - timedelta(days=NEWS_MAX_DAYS)), now


@api_view
@require_GET
def news(request):
    """Lo nuevo para la persona desde «desde»: revisiones de sus evidencias y compromisos nuevos a su cargo.

    También trae cuántos compromisos están vencidos o por vencer. La app lo pide al abrirse y cada minuto mientras
    está abierta, y guarda «ahora» para la próxima consulta. Es un aviso dentro de la app, no una notificación push.
    """
    from datetime import timedelta

    from django.utils import timezone

    from core.commitments import DUE_SOON_DAYS

    since, now = news_since(request.GET.get("desde"))
    officer = request_officer(request)
    mine = own_commitments(request)
    by_activity = {}
    for commitment in mine:
        activity = getattr(commitment, "origin_activity", None)
        if activity is not None:
            by_activity[activity.pk] = commitment
    items = []
    reviews = (
        Validation.objects.filter(
            deleted_at__isnull=True,
            date__gt=since,
            evidence__deleted_at__isnull=True,
            evidence__author_officer=officer,
            evidence__activity__delegation_id=officer.delegation_id,
        )
        .select_related("evidence")
        .order_by("-date", "-pk")[:NEWS_LIMIT]
    )
    for review in reviews:
        commitment = by_activity.get(review.evidence.activity_id)
        text = f"Tu evidencia {review.evidence.unique_code} quedó {NEWS_DECISION.get(review.decision, review.get_decision_display().lower())}."
        items.append({
            "tipo": "evidencia",
            "texto": text,
            "detalle": review.notes or "",
            "compromiso": commitment.pk if commitment else None,
            "fecha": timezone.localtime(review.date).strftime("%d/%m/%Y %H:%M"),
            "_orden": review.date,
        })
    for commitment in mine.filter(created_at__gt=since).order_by("-created_at")[:NEWS_LIMIT]:
        items.append({
            "tipo": "compromiso",
            "texto": f"Nuevo compromiso a tu cargo: {commitment.requester}, para el {ui.fmt_date(commitment.due_date)}.",
            "detalle": commitment.description or "",
            "compromiso": commitment.pk,
            "fecha": timezone.localtime(commitment.created_at).strftime("%d/%m/%Y %H:%M"),
            "_orden": commitment.created_at,
        })
    items.sort(key=lambda item: item.pop("_orden"), reverse=True)
    today = timezone.localdate()
    open_ones = mine.exclude(status=Commitment.Status.FULFILLED)
    return JsonResponse({
        "ahora": now.isoformat(),
        "novedades": items[:NEWS_LIMIT],
        "vencidos": open_ones.filter(due_date__lt=today).count(),
        "por_vencer": open_ones.filter(due_date__gte=today, due_date__lte=today + timedelta(days=DUE_SOON_DAYS)).count(),
    })
