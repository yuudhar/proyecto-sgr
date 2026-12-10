"""Pantallas de la verificación en dos pasos (v56): el segundo paso del ingreso y su configuración en Mi perfil.

El ingreso queda en dos pasos: el formulario de usuario y contraseña no inicia la sesión, solo deja la cuenta
«pendiente» en la sesión del navegador por unos minutos. La sesión se inicia recién aquí, con un código válido.
Así nadie entra con la contraseña sola, aunque conozca la dirección de las demás páginas.
"""
import time

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth import login as auth_login
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render, resolve_url
from django.urls import reverse
from django.views.decorators.debug import sensitive_post_parameters

from core import login_limit, mfa, mfa_correo
from core.audit import log_event
from core.clients import is_client

PENDING = "sgr_mfa_pendiente"
NEW_SECRET = "sgr_mfa_clave_nueva"
PROFILE_SECRET = "sgr_mfa_clave_perfil"

TOO_MANY = (
    "Hubo demasiados códigos equivocados con esta cuenta. Espera 15 minutos y vuelve a ingresar. "
    "Si perdiste el celular, pide a un administrador que restablezca tu verificación en dos pasos."
)
WRONG_CODE = "El código no es correcto o ya se usó. Escribe el que muestra ahora tu app: cambia cada 30 segundos."


def start(request, user, next_url=""):
    """Deja la cuenta pendiente del segundo paso (lo llama el formulario de ingreso)."""
    request.session[PENDING] = {
        "u": user.pk,
        "b": getattr(user, "backend", "") or settings.AUTHENTICATION_BACKENDS[0],
        "t": time.time(),
        "n": next_url or "",
    }
    request.session.pop(NEW_SECRET, None)
    mfa_correo.clear(request)
    return redirect("core:mfa")


def _clear(request):
    request.session.pop(PENDING, None)
    request.session.pop(NEW_SECRET, None)
    mfa_correo.clear(request)


def _touch(request, data):
    """Da otros minutos para el paso siguiente (leer el correo toma más que abrir la app)."""
    data["t"] = time.time()
    request.session[PENDING] = data


def email_context(request, user, error=""):
    return {
        "email_step": True,
        "error": error,
        "email_masked": mfa_correo.masked(user.email),
        "no_email": not (user.email or "").strip(),
        "wait": mfa_correo.wait_seconds(request, user),
        "minutes": mfa_correo.MINUTES,
    }


def _email_step(request, user, scope):
    """El paso del código por correo (v57). Devuelve (error, listo): listo=True cuando el código fue correcto."""
    username = user.get_username()
    action = request.POST.get("accion", "") if request.method == "POST" else ""
    if request.method == "POST" and "codigo_correo" in request.POST:
        if mfa_correo.check(request, user, request.POST.get("codigo_correo")):
            login_limit.clear(request, username, scope=scope)
            return "", True
        login_limit.failed(request, username, scope=scope)
        return mfa_correo.WRONG, False
    if action == "reenviar" or not mfa_correo.sent(request, user):
        wait = mfa_correo.wait_seconds(request, user)
        if action == "reenviar" and wait:
            messages.info(request, f"Espera {wait} segundos para pedir otro código. El anterior sigue sirviendo.")
            return "", False
        error = mfa_correo.send(request, user)
        if not error and action == "reenviar":
            messages.info(request, f"Te enviamos otro código a {mfa_correo.masked(user.email)}.")
        return error, False
    return "", False


def _pending(request):
    data = request.session.get(PENDING)
    if not isinstance(data, dict):
        return None, None
    if time.time() - float(data.get("t", 0)) > settings.SGR_MFA_MINUTOS * 60:
        _clear(request)
        return None, None
    user = get_user_model().objects.filter(pk=data.get("u"), is_active=True).first()
    if user is None:
        _clear(request)
    return data, user


def home_for(user):
    return reverse("core:portal_home") if is_client(user) else resolve_url(settings.LOGIN_REDIRECT_URL)


def enrollment_context(user, secret):
    uri = mfa.otpauth_uri(user, secret)
    return {"qr": mfa.qr_svg(uri), "secret_grouped": mfa.grouped(secret), "issuer": mfa.issuer()}


@sensitive_post_parameters("codigo", "codigo_correo")
def login_step(request):
    if request.user.is_authenticated:
        return redirect(home_for(request.user))
    data, user = _pending(request)
    if user is None:
        messages.info(request, "Tu ingreso venció o no empezó. Escribe de nuevo tu usuario y tu contraseña.")
        return redirect("core:login")
    if request.method == "POST" and request.POST.get("accion") == "cancelar":
        _clear(request)
        return redirect("core:login")

    enrolling = not mfa.enabled(user)
    if enrolling and not mfa_correo.verified(request, user):
        # v57: antes del QR, el código enviado al correo de la cuenta.
        username = user.get_username()
        if request.method == "POST" and login_limit.blocked(request, username, scope="mfa-correo"):
            _clear(request)
            messages.error(request, TOO_MANY)
            return redirect("core:login")
        before = mfa_correo.wait_seconds(request, user)
        error, done = _email_step(request, user, "mfa-correo")
        if done or (not error and mfa_correo.wait_seconds(request, user) > before):
            _touch(request, data)  # recién enviado o recién confirmado: el tiempo corre desde ahora
        if done:
            return redirect("core:mfa")
        if login_limit.blocked(request, username, scope="mfa-correo"):
            _clear(request)
            messages.error(request, TOO_MANY)
            return redirect("core:login")
        context = {"enrolling": True, "account": user.get_username(), **email_context(request, user, error)}
        return render(request, "registration/mfa.html", context, status=400 if error else 200)

    secret = None
    if enrolling:
        secret = request.session.get(NEW_SECRET) or mfa.new_secret()
        request.session[NEW_SECRET] = secret

    error = ""
    if request.method == "POST":
        username = user.get_username()
        if login_limit.blocked(request, username, scope="mfa"):
            _clear(request)
            messages.error(request, TOO_MANY)
            return redirect("core:login")
        code = request.POST.get("codigo", "")
        kind = ("app" if mfa.verify(user, secret, code) else None) if enrolling else mfa.check_login(user, code)
        if kind:
            login_limit.clear(request, username, scope="mfa")
            if enrolling:
                mfa.activate(user, secret)
                log_event(user, "Verificación en dos pasos activada", user, new="App autenticadora (al ingresar)")
            next_url, backend = data.get("n") or "", data.get("b")
            _clear(request)
            auth_login(request, user, backend=backend)
            if enrolling:
                messages.success(
                    request,
                    "Listo: activaste la verificación en dos pasos. Desde ahora, cada vez que entres te pediremos "
                    "el código de tu app. Guarda tus códigos de respaldo en Mi perfil › Verificación en dos pasos.",
                )
            elif kind == "respaldo":
                left = mfa.backup_left(user)
                messages.warning(
                    request,
                    f"Entraste con un código de respaldo: te quedan {left}. Si perdiste el celular, configura tu app "
                    "otra vez en Mi perfil › Verificación en dos pasos.",
                )
            return redirect(next_url or home_for(user))
        if login_limit.failed(request, username, scope="mfa") >= login_limit.LIMIT:
            _clear(request)
            messages.error(request, TOO_MANY)
            return redirect("core:login")
        error = WRONG_CODE

    context = {"enrolling": enrolling, "error": error, "account": user.get_username()}
    if enrolling:
        context.update(enrollment_context(user, secret))
    return render(request, "registration/mfa.html", context, status=400 if error else 200)


@login_required
@sensitive_post_parameters("codigo", "codigo_actual", "codigo_correo")
def manage(request):
    """Mi perfil › Verificación en dos pasos: ver el estado, cambiar de celular o (si no es obligatoria) desactivarla."""
    user = request.user
    is_on = mfa.enabled(user)
    is_required = mfa.required(user)
    action = request.POST.get("accion", "") if request.method == "POST" else ""
    error = ""
    secret = None
    username = user.get_username()

    if action and login_limit.blocked(request, username, scope="mfa-perfil"):
        messages.error(request, TOO_MANY)
        return redirect("core:mfa_manage")

    def wrong():
        login_limit.failed(request, username, scope="mfa-perfil")
        return WRONG_CODE

    backup = None
    email_step = False
    if action in ("configurar", "correo", "reenviar") and not is_on and not mfa_correo.verified(request, user):
        # v57: para activarla desde Mi perfil, primero el código enviado al correo de la cuenta.
        error, done = _email_step(request, user, "mfa-perfil")
        if done:
            secret = mfa.new_secret()
            request.session[PROFILE_SECRET] = secret
        else:
            email_step = True
        action = "correo"
    if action == "correo":
        pass
    elif action in ("codigos", "renovar"):
        if not is_on or not mfa.check_user(user, request.POST.get("codigo_actual", "")):
            error = wrong()
        else:
            login_limit.clear(request, username, scope="mfa-perfil")
            backup = mfa.renew_backup(user) if action == "renovar" else mfa.backup_codes(user)
            if action == "renovar":
                messages.success(request, "Listo: estos son tus códigos nuevos. Los anteriores ya no sirven.")
    elif action == "configurar":
        if is_on and not mfa.check_user(user, request.POST.get("codigo_actual", "")):
            error = wrong()
        else:
            secret = mfa.new_secret()
            request.session[PROFILE_SECRET] = secret
    elif action == "confirmar":
        secret = request.session.get(PROFILE_SECRET)
        if not secret or (not is_on and not mfa_correo.verified(request, user)):
            return redirect("core:mfa_manage")
        if mfa.verify(user, secret, request.POST.get("codigo", "")):
            login_limit.clear(request, username, scope="mfa-perfil")
            request.session.pop(PROFILE_SECRET, None)
            mfa_correo.clear(request)
            mfa.activate(user, secret)
            event = "Verificación en dos pasos cambiada" if is_on else "Verificación en dos pasos activada"
            log_event(user, event, user, new="App autenticadora (desde Mi perfil)")
            messages.success(
                request,
                "Listo: tu app autenticadora quedó configurada. Guarda estos códigos de respaldo: los anteriores ya no sirven."
                if is_on else "Listo: activaste la verificación en dos pasos. Guarda estos códigos de respaldo.",
            )
            backup = mfa.backup_codes(user)
            secret = None
            is_on = True
        else:
            error = wrong()
    elif action == "desactivar":
        if is_required:
            messages.error(request, "Para tu cuenta la verificación en dos pasos es obligatoria: no se puede desactivar.")
            return redirect("core:mfa_manage")
        if not mfa.check_user(user, request.POST.get("codigo_actual", "")):
            error = wrong()
        else:
            login_limit.clear(request, username, scope="mfa-perfil")
            mfa.deactivate(user)
            log_event(user, "Verificación en dos pasos desactivada", user, previous="App autenticadora")
            messages.info(request, "Desactivaste la verificación en dos pasos.")
            return redirect("core:profile")
    elif action == "cancelar":
        request.session.pop(PROFILE_SECRET, None)
        mfa_correo.clear(request)
        return redirect("core:profile")

    profile = mfa.profile_of(user)
    context = {
        "is_on": is_on,
        "is_required": is_required,
        "enabled_at": profile.mfa_enabled_at if profile else None,
        "error": error,
        "configuring": secret is not None,
        "backup": backup,
        "backup_left": mfa.backup_left(user) if is_on and backup is None else None,
    }
    if email_step:
        context.update(email_context(request, user, error))
    if secret is not None:
        context.update(enrollment_context(user, secret))
    return render(request, "core/mfa_manage.html", context, status=400 if error else 200)
