"""Límite de intentos fallidos de ingreso (v55, OWASP A07), igual para la web y para la app móvil.

Cinco claves equivocadas seguidas con la misma cuenta desde la misma dirección IP bloquean el ingreso de esa cuenta
desde esa dirección durante 15 minutos, aunque después se escriba la clave correcta. Un ingreso correcto reinicia la
cuenta de intentos. El contador vive en la caché de Django (la misma que usa /salud/): con un solo proceso de Daphne
basta la caché local; con varios procesos hay que usar la caché compartida (CACHE_BACKEND=redis o db).
Al llegar al límite queda «Ingreso bloqueado por intentos fallidos» en la auditoría de la cuenta, si existe.
"""
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.db.models import Q

from core.audit import log_event

LIMIT = 5
WINDOW = 15 * 60  # segundos


def client_ip(request):
    return request.META.get("REMOTE_ADDR", "") if request is not None else ""


def _key(scope, request, username):
    return f"sgr-login:{scope}:{client_ip(request)}:{(username or '').strip().lower()[:150]}"


def blocked(request, username, scope="web"):
    return cache.get(_key(scope, request, username), 0) >= LIMIT


def failed(request, username, scope="web"):
    """Anota un intento fallido. Devuelve cuántos van."""
    key = _key(scope, request, username)
    count = cache.get(key, 0) + 1
    cache.set(key, count, WINDOW)
    if count == LIMIT:
        name = (username or "").strip()
        user = get_user_model().objects.filter(Q(username__iexact=name) | Q(email__iexact=name)).first() if name else None
        if user is not None:
            where = "app móvil" if scope == "api" else "web"
            log_event(user, "Ingreso bloqueado por intentos fallidos", user, new=f"{LIMIT} intentos fallidos ({where}) desde {client_ip(request)}")
    return count


def clear(request, username, scope="web"):
    cache.delete(_key(scope, request, username))
