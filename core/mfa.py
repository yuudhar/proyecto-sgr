"""Verificación en dos pasos (v56, ISO 27001 A.8.5) con el código de una app autenticadora.

El código es el TOTP del RFC 6238 (el mismo de Google Authenticator y Microsoft Authenticator): seis dígitos que
cambian cada 30 segundos, calculados con HMAC-SHA1 a partir de una clave que comparten el servidor y el celular.
La clave se guarda en `UserProfile.mfa_secret` y la fecha de activación en `UserProfile.mfa_enabled_at`.

Reglas:
- Se acepta el código del intervalo actual y el de los intervalos vecinos (±30 s), por si el reloj del celular
  está un poco corrido.
- Un código ya usado no sirve otra vez: se guarda en la caché el último intervalo aceptado de cada cuenta.
- Es obligatoria para las cuentas internas cuando `SGR_MFA_OBLIGATORIO` está activo (lo está por omisión; el servidor de
  la revisión la deja opcional). Desde la v57, para activarla primero se escribe un código enviado al correo
  (`core/mfa_correo.py`).
  Las cuentas del perfil Cliente pueden activarla desde Mi perfil.
"""
import base64
import hashlib
import hmac
import secrets
import struct
import time
from urllib.parse import quote, urlencode

from django.conf import settings
from django.core.cache import cache
from django.utils import timezone
from django.utils.safestring import mark_safe

from core.clients import is_client

DIGITS = 6
STEP = 30  # segundos
DRIFT = 1  # intervalos aceptados antes y después del actual


def new_secret():
    """Clave nueva de 160 bits en base32, como la recomienda el RFC 4226."""
    return base64.b32encode(secrets.token_bytes(20)).decode("ascii")


def _key(secret):
    secret = (secret or "").strip().replace(" ", "").upper()
    return base64.b32decode(secret + "=" * (-len(secret) % 8))


def code_for(secret, counter):
    digest = hmac.new(_key(secret), struct.pack(">Q", counter), hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    number = (struct.unpack(">I", digest[offset:offset + 4])[0] & 0x7FFFFFFF) % 10 ** DIGITS
    return f"{number:0{DIGITS}d}"


def counter_at(when=None):
    return int((time.time() if when is None else when) // STEP)


def code_at(secret, when=None):
    """El código que muestra la app en ese momento (lo usan las pruebas)."""
    return code_for(secret, counter_at(when))


def clean_code(code):
    return "".join(ch for ch in str(code or "") if not ch.isspace() and ch != "-")


def matching_counter(secret, code, when=None):
    """El intervalo al que corresponde el código, o None si no corresponde a ninguno de los aceptados."""
    code = clean_code(code)
    if len(code) != DIGITS or not code.isdigit() or not secret:
        return None
    now = counter_at(when)
    found = None
    for counter in range(now - DRIFT, now + DRIFT + 1):
        if hmac.compare_digest(code_for(secret, counter), code):
            found = counter
    return found


def _used_key(user, secret):
    # Por cuenta y por clave: al cambiar de celular, el código de la app nueva sirve aunque sea del mismo intervalo.
    return f"sgr-mfa-usado:{user.pk}:{hashlib.sha256(_key(secret)).hexdigest()[:16]}"


def forget_used(user, secret):
    cache.delete(_used_key(user, secret))


def verify(user, secret, code, when=None):
    """True si el código es válido para esa clave y no se usó antes con esa cuenta."""
    counter = matching_counter(secret, code, when)
    if counter is None:
        return False
    if counter <= cache.get(_used_key(user, secret), -1):
        return False
    cache.set(_used_key(user, secret), counter, STEP * (2 * DRIFT + 2))
    return True


# ---------------------------------------------------------------------------------------------------------------
# Estado de cada cuenta
# ---------------------------------------------------------------------------------------------------------------
def profile_of(user, create=False):
    from accounts.models import UserProfile

    profile = UserProfile.objects.filter(user=user).first()
    if profile is None and create:
        profile = UserProfile.objects.create(user=user)
    return profile


def enabled(user):
    profile = profile_of(user)
    return bool(profile and profile.mfa_secret and profile.mfa_enabled_at)


def required(user):
    """Si la cuenta tiene que usar la verificación en dos pasos para entrar."""
    return bool(getattr(settings, "SGR_MFA_OBLIGATORIO", True)) and not is_client(user)


def needed_at_login(user):
    return enabled(user) or required(user)


def activate(user, secret):
    profile = profile_of(user, create=True)
    profile.mfa_secret = secret
    profile.mfa_enabled_at = timezone.now()
    profile.save(update_fields=["mfa_secret", "mfa_enabled_at", "updated_at"])
    return profile


def deactivate(user):
    profile = profile_of(user)
    if profile is None:
        return False
    had = bool(profile.mfa_secret)
    if had:
        forget_used(user, profile.mfa_secret)
    profile.mfa_secret = ""
    profile.mfa_enabled_at = None
    profile.save(update_fields=["mfa_secret", "mfa_enabled_at", "updated_at"])
    return had


def check_user(user, code, when=None):
    """Verifica el código contra la clave activa de la cuenta."""
    profile = profile_of(user)
    if not profile or not profile.mfa_secret or not profile.mfa_enabled_at:
        return False
    return verify(user, profile.mfa_secret, code, when)


# ---------------------------------------------------------------------------------------------------------------
# Códigos de respaldo (por si se pierde el celular)
# ---------------------------------------------------------------------------------------------------------------
# No se guardan en la base: cada código se calcula con HMAC-SHA256 a partir de SECRET_KEY, la cuenta, la clave de la
# app y la «generación» (cuántas veces se renovaron desde que se activó la app). Cada uso y cada renovación quedan en
# la auditoría, y de ahí se sabe cuáles ya se usaron: un código sirve una sola vez. Al configurar otra app (otra
# clave) los códigos anteriores dejan de servir. Si se cambia SECRET_KEY también cambian: hay que renovarlos.
BACKUP_COUNT = 10
BACKUP_LENGTH = 10
BACKUP_USED = "Código de respaldo usado"
BACKUP_RENEWED = "Códigos de respaldo renovados"
_BACKUP_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # sin 0/O ni 1/I, que se confunden al escribirlos


def _active_profile(user):
    profile = profile_of(user)
    return profile if profile and profile.mfa_secret and profile.mfa_enabled_at else None


def _audit_rows(profile, event):
    from core.models import AuditLog

    return AuditLog.objects.filter(
        event=event, affected_entity="UserProfile", record_id=profile.pk, date__gte=profile.mfa_enabled_at,
        deleted_at__isnull=True,
    )


def _generation(profile):
    return _audit_rows(profile, BACKUP_RENEWED).count()


def _backup_code(profile, generation, index):
    # La fecha de activación entra al cálculo: si se activara otra vez con la misma clave, los códigos cambian igual.
    since = profile.mfa_enabled_at.isoformat()
    message = f"sgr-respaldo:{profile.user_id}:{profile.mfa_secret}:{since}:{generation}:{index}".encode()
    digest = hmac.new(settings.SECRET_KEY.encode(), message, hashlib.sha256).digest()
    return "".join(_BACKUP_ALPHABET[byte % len(_BACKUP_ALPHABET)] for byte in digest[:BACKUP_LENGTH])


def _used_indexes(profile, generation):
    prefix = f"{generation}:"
    return {
        int(value[len(prefix):])
        for value in _audit_rows(profile, BACKUP_USED).values_list("new_value", flat=True)
        if value and value.startswith(prefix) and value[len(prefix):].isdigit()
    }


def show_backup(code):
    return f"{code[:5]}-{code[5:]}"


def backup_codes(user):
    """Los códigos vigentes de la cuenta: [(código, usado)], o [] si no tiene la app activada."""
    profile = _active_profile(user)
    if profile is None:
        return []
    generation = _generation(profile)
    used = _used_indexes(profile, generation)
    return [(show_backup(_backup_code(profile, generation, i)), i in used) for i in range(BACKUP_COUNT)]


def backup_left(user):
    return sum(1 for _, used in backup_codes(user) if not used)


def renew_backup(user):
    """Invalida los códigos anteriores y entrega otros diez."""
    from core.audit import log_event

    profile = _active_profile(user)
    if profile is None:
        return []
    log_event(user, BACKUP_RENEWED, profile, new=f"Generación {_generation(profile) + 1}")
    return backup_codes(user)


def looks_like_backup(code):
    code = clean_code(code).upper()
    return len(code) == BACKUP_LENGTH and all(ch in _BACKUP_ALPHABET for ch in code)


def use_backup(user, code):
    """True si es un código de respaldo vigente y sin usar; lo marca como usado."""
    from django.db import transaction

    from accounts.models import UserProfile
    from core.audit import log_event

    code = clean_code(code).upper()
    if not looks_like_backup(code):
        return False
    with transaction.atomic():
        profile = UserProfile.objects.select_for_update().filter(user=user).first()
        if not profile or not profile.mfa_secret or not profile.mfa_enabled_at:
            return False
        generation = _generation(profile)
        used = _used_indexes(profile, generation)
        for index in range(BACKUP_COUNT):
            if index not in used and hmac.compare_digest(_backup_code(profile, generation, index), code):
                log_event(user, BACKUP_USED, profile, new=f"{generation}:{index}")
                return True
    return False


def check_login(user, code, when=None):
    """Para entrar: «app» si es el código de la app, «respaldo» si es un código de respaldo, o None."""
    if check_user(user, code, when):
        return "app"
    if looks_like_backup(code) and use_backup(user, code):
        return "respaldo"
    return None


# ---------------------------------------------------------------------------------------------------------------
# Alta en la app autenticadora
# ---------------------------------------------------------------------------------------------------------------
def issuer():
    return getattr(settings, "SGR_MFA_EMISOR", "SGR La Serena")


def otpauth_uri(user, secret):
    label = quote(f"{issuer()}:{user.get_username()}")
    query = urlencode({"secret": secret, "issuer": issuer(), "digits": DIGITS, "period": STEP})
    return f"otpauth://totp/{label}?{query}"


def qr_svg(uri):
    """El código QR como <svg> para ponerlo directo en la página (sin archivos ni servicios externos)."""
    import segno

    svg = segno.make(uri, error="m").svg_inline(scale=5, border=2, dark="#26221f", light="#ffffff", omitsize=True)
    return mark_safe(svg.replace("<svg ", '<svg role="img" aria-label="Código QR para la app autenticadora" ', 1))


def grouped(secret):
    """La clave en grupos de cuatro, para escribirla a mano si no se puede leer el QR."""
    return " ".join(secret[i:i + 4] for i in range(0, len(secret), 4))
