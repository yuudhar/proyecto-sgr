"""Alertas de monitoreo (v56, RNF-018): un chequeo cada 10 minutos que avisa por correo cuando algo falla.

El comando `vigilar` (temporizador sgr-vigilar) revisa:
- que la página /salud/ responda a través de Apache (SGR_VIGILAR_URL);
- que la base de datos y la caché respondan;
- que el último respaldo tenga menos de BACKUP_MAX_AGE_HOURS y, si está activa, que su copia en S3 esté al día;
- que quede espacio en el disco (SGR_VIGILAR_DISCO_MINIMO, porcentaje libre);
- que el antivirus responda, si está activo.

El estado de cada chequeo se guarda en BACKUP_DIR/estado-vigilancia.dat. Solo se escribe a SGR_ALERTAS_CORREO cuando
un chequeo pasa de bien a mal (alerta), cuando vuelve a estar bien (normalizado) o, si sigue mal, cada
SGR_VIGILAR_REPETIR_HORAS horas (recordatorio). Así no llega un correo cada 10 minutos.
"""
import json
import shutil
import urllib.request
from datetime import datetime, timedelta
from pathlib import Path

from django.conf import settings
from django.core.cache import cache
from django.core.mail import send_mail
from django.db import connection
from django.utils import timezone

from core import antivirus, respaldo, respaldo_s3

STATE_FILE = "estado-vigilancia.dat"


def _url():
    return getattr(settings, "SGR_VIGILAR_URL", "") or "http://127.0.0.1/salud/"


def _host():
    hosts = [h for h in settings.ALLOWED_HOSTS if h and h != "*" and not h.startswith(".")]
    return hosts[0] if hosts else ""


def check_web():
    # Con el mismo Host que el sitio público: Django rechaza los nombres que no están en ALLOWED_HOSTS.
    headers = {"Host": _host()} if _host() else {}
    try:
        with urllib.request.urlopen(urllib.request.Request(_url(), headers=headers), timeout=10) as response:
            data = json.loads(response.read().decode("utf-8"))
        if data.get("servicio") == "ok":
            return True, ""
        return False, f"/salud/ respondió {data}"
    except Exception as error:  # urllib lanza muchos tipos distintos según la falla
        return False, f"/salud/ no respondió ({error})"


def check_database():
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
        return True, ""
    except Exception as error:
        return False, f"La base de datos no responde ({error})"


def check_cache():
    try:
        cache.set("sgr:vigilar", "ok", 30)
        return (True, "") if cache.get("sgr:vigilar") == "ok" else (False, "La caché no devolvió lo guardado")
    except Exception as error:
        return False, f"La caché no responde ({error})"


def check_backup():
    state = respaldo.status()
    return (True, "") if state == "ok" else (False, f"Respaldo diario: {state}")


def check_s3():
    state = respaldo_s3.status()
    if state in ("ok", "apagado"):
        return True, ""
    record = respaldo_s3.last_status() or {}
    detail = f": {record['error']}" if record.get("error") else ""
    return False, f"Copia del respaldo en S3: {state}{detail}"


def check_disk():
    minimum = float(getattr(settings, "SGR_VIGILAR_DISCO_MINIMO", 10))
    worst = None
    for folder in {Path(settings.BASE_DIR), Path(settings.MEDIA_ROOT), Path(settings.BACKUP_DIR)}:
        target = folder if folder.exists() else folder.parent
        if not target.exists():
            continue
        usage = shutil.disk_usage(target)
        free = usage.free * 100 / usage.total
        if worst is None or free < worst[0]:
            worst = (free, target)
    if worst is None or worst[0] >= minimum:
        return True, ""
    return False, f"Queda {worst[0]:.1f} % libre en el disco de {worst[1]} (mínimo {minimum:g} %)"


def check_antivirus():
    if not antivirus.enabled():
        return True, ""
    return (True, "") if antivirus.ping() else (False, "El antivirus (clamd) no responde")


CHECKS = (
    ("web", "Servicio web (/salud/)", check_web),
    ("base", "Base de datos", check_database),
    ("cache", "Caché", check_cache),
    ("respaldo", "Respaldo diario", check_backup),
    ("s3", "Copia del respaldo en S3", check_s3),
    ("disco", "Espacio en disco", check_disk),
    ("antivirus", "Antivirus", check_antivirus),
)


def run_checks():
    results = {}
    for key, label, function in CHECKS:
        ok, detail = function()
        results[key] = {"label": label, "ok": ok, "detail": detail}
    return results


def _state_path():
    return Path(settings.BACKUP_DIR) / STATE_FILE


def load_state():
    try:
        return json.loads(_state_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def save_state(state):
    path = _state_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")


def decide(results, state, now=None):
    """Compara con el estado anterior. Devuelve (alertas, normalizados, recordatorios, estado nuevo)."""
    now = now or timezone.now()
    repeat = timedelta(hours=float(getattr(settings, "SGR_VIGILAR_REPETIR_HORAS", 6)))
    alerts, recovered, reminders, new_state = [], [], [], {}
    for key, result in results.items():
        before = state.get(key, {})
        if result["ok"]:
            if before.get("ok") is False:
                recovered.append(result)
            new_state[key] = {"ok": True}
            continue
        last_mail = before.get("aviso")
        if before.get("ok") is not False:
            alerts.append(result)
            last_mail = now.isoformat()
        elif last_mail is None or now - datetime.fromisoformat(last_mail) >= repeat:
            reminders.append(result)
            last_mail = now.isoformat()
        new_state[key] = {"ok": False, "desde": before.get("desde") or now.isoformat(), "aviso": last_mail, "detalle": result["detail"]}
    return alerts, recovered, reminders, new_state


def recipients():
    raw = getattr(settings, "SGR_ALERTAS_CORREO", "") or ""
    return [address.strip() for address in raw.replace(";", ",").split(",") if address.strip()]


def notify(alerts, recovered, reminders):
    to = recipients()
    if not to or not (alerts or recovered or reminders):
        return False
    host = getattr(settings, "SGR_URL_BASE", "") or "el servidor del SGR"
    lines = [f"Chequeo automático del SGR en {host}, {timezone.localtime():%d/%m/%Y %H:%M}.", ""]
    for title, items in (("Falló", alerts), ("Sigue fallando", reminders), ("Se normalizó", recovered)):
        for item in items:
            lines.append(f"- {title}: {item['label']}" + (f". {item['detail']}" if item["detail"] else ""))
    lines += ["", "Revisa el servidor: systemctl status sgr y journalctl -u sgr -n 100."]
    if alerts or reminders:
        subject = f"SGR: alerta, {len(alerts) + len(reminders)} chequeo(s) con problemas"
    else:
        subject = "SGR: todo normal otra vez"
    send_mail(subject, "\n".join(lines), None, to)
    return True
