"""Código por correo antes de mostrar el QR de la verificación en dos pasos (v57, ISO 27001 A.8.5).

Para activar la app autenticadora (en el primer ingreso o desde Mi perfil), primero se envía un código de 6 dígitos
al correo de la cuenta; recién con ese código se muestra el QR. Cuando la verificación es obligatoria, en el primer ingreso la clave de la
app solo la ve quien además de la contraseña tiene acceso al correo registrado. Mientras sea opcional, quien tiene la
contraseña ya entra y puede cambiar su correo en Mi perfil: el paso no protege a una cuenta que no la activó.

Reglas:
- Funciona cuando `SGR_MFA_CODIGO_CORREO` está activo. Por omisión lo está si el servidor tiene correo configurado
  (`EMAIL_HOST`); sin correo no habría cómo recibir el código.
- El código dura `MINUTES` minutos y sirve una vez. En la sesión no se guarda el código, solo su HMAC con una sal.
- Se puede pedir otro después de `RESEND_SECONDS` segundos. Los códigos equivocados cuentan para el mismo límite de
  cinco intentos y 15 minutos del ingreso (alcance «mfa-correo»).
- El código nunca se escribe en la auditoría ni en los mensajes de la pantalla.
"""
import hashlib
import hmac
import logging
import secrets
import time

from django.conf import settings
from django.core.mail import send_mail

from core.audit import log_event

logger = logging.getLogger(__name__)

SESSION = "sgr_mfa_correo"
DIGITS = 6
MINUTES = 10
RESEND_SECONDS = 60

NO_EMAIL = (
    "Tu cuenta no tiene un correo registrado, así que no podemos enviarte el código para activar la verificación "
    "en dos pasos. Pide a un administrador del sistema que registre tu correo."
)
NOT_SENT = "No pudimos enviar el correo con el código. Intenta de nuevo en unos minutos o avisa a un administrador."
WRONG = "El código del correo no es correcto o ya venció. Revisa el último correo que te enviamos o pide otro."


def active():
    return bool(getattr(settings, "SGR_MFA_CODIGO_CORREO", False))


def masked(email):
    """«yuudhar+admin@gmail.com» → «y•••n@gmail.com»: se ve a qué correo llegó sin mostrarlo entero."""
    local, _, domain = (email or "").partition("@")
    local = local.split("+", 1)[0]
    if not domain or not local:
        return ""
    return f"{local[0]}•••{local[-1] if len(local) > 1 else ''}@{domain}"


def _digest(salt, user_pk, code):
    message = f"{user_pk}:{code}".encode()
    return hmac.new(f"{settings.SECRET_KEY}:{salt}".encode(), message, hashlib.sha256).hexdigest()


def _state(request, user):
    data = request.session.get(SESSION)
    if isinstance(data, dict) and data.get("u") == user.pk:
        return data
    return None


def clear(request):
    request.session.pop(SESSION, None)


def verified(request, user):
    """True si en esta sesión ya se escribió el código del correo de esta cuenta (o si el paso no está activo)."""
    if not active():
        return True
    data = _state(request, user)
    return bool(data and data.get("ok"))


def sent(request, user):
    return _state(request, user) is not None


def wait_seconds(request, user):
    """Segundos que faltan para poder pedir otro código (0 si ya se puede)."""
    data = _state(request, user)
    if not data:
        return 0
    return max(0, int(RESEND_SECONDS - (time.time() - float(data.get("t", 0)))))


def send(request, user):
    """Envía un código nuevo al correo de la cuenta. Devuelve el mensaje de error, o "" si se envió."""
    email = (user.email or "").strip()
    if not email:
        return NO_EMAIL
    if wait_seconds(request, user):
        return ""  # ya hay un código reciente: no se manda otro todavía
    code = f"{secrets.randbelow(10 ** DIGITS):0{DIGITS}d}"
    salt = secrets.token_hex(8)
    name = user.get_full_name() or user.get_username()
    issuer = getattr(settings, "SGR_MFA_EMISOR", "SGR")
    body = (
        f"Hola, {name}:\n\n"
        f"Tu código para activar la verificación en dos pasos en {issuer} es:\n\n"
        f"    {code}\n\n"
        f"Vence en {MINUTES} minutos y sirve una sola vez. Escríbelo en la pantalla donde lo pediste; después verás "
        "el código QR para tu app autenticadora.\n\n"
        "Si no fuiste tú, alguien conoce tu contraseña: cámbiala apenas puedas y avisa a un administrador.\n"
    )
    try:
        send_mail(f"{issuer}: código para activar la verificación en dos pasos", body, None, [email])
    except Exception:  # el servidor de correo no respondió o rechazó el envío
        logger.exception("No se pudo enviar el código de la verificación en dos pasos a la cuenta %s", user.pk)
        return NOT_SENT
    request.session[SESSION] = {"u": user.pk, "s": salt, "h": _digest(salt, user.pk, code), "t": time.time(), "ok": False}
    log_event(user, "Código para activar la verificación enviado por correo", user, new=masked(email))
    return ""


def check(request, user, code):
    """True si el código es el último enviado a esta cuenta y no venció. Al acertar, el código ya no sirve otra vez."""
    data = _state(request, user)
    code = "".join(ch for ch in str(code or "") if ch.isdigit())
    if not data or data.get("ok") or len(code) != DIGITS:
        return False
    if time.time() - float(data.get("t", 0)) > MINUTES * 60:
        return False
    if not hmac.compare_digest(_digest(data.get("s", ""), user.pk, code), data.get("h", "")):
        return False
    request.session[SESSION] = {"u": user.pk, "ok": True, "t": data.get("t")}
    return True
