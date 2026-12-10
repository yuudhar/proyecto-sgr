"""Revisión de los archivos subidos con el antivirus ClamAV (v56, RNF-017, ISO 27001 A.8.7).

Cada archivo que pasa por `uploads.check_upload` (evidencias, fotos de perfil y respaldos de cartas) se envía al
servicio `clamd` con el comando INSTREAM antes de guardarse. Si el antivirus encuentra algo, el archivo se rechaza
con un mensaje y queda una advertencia en el registro del servidor (journald).

Configuración (.env):
- SGR_ANTIVIRUS: vacío = apagado (como hasta la v55); «clamd» = revisar cada archivo.
- SGR_ANTIVIRUS_SOCKET: socket de clamd. Una ruta (por omisión /run/clamd.scan/clamd.sock, el de Amazon Linux)
  o «host:puerto» si clamd escucha por TCP.
- SGR_ANTIVIRUS_ESTRICTO: si clamd no responde, False (por omisión) acepta el archivo y deja una advertencia;
  True lo rechaza hasta que el antivirus vuelva.
"""
import logging
import socket
import struct
from collections import namedtuple

from django.conf import settings
from django.core.exceptions import ValidationError

logger = logging.getLogger("sgr.antivirus")

CHUNK = 64 * 1024
TIMEOUT = 30  # segundos

Result = namedtuple("Result", "status detail")  # status: limpio, infectado, sin_revisar, apagado


def enabled():
    return (getattr(settings, "SGR_ANTIVIRUS", "") or "").strip().lower() == "clamd"


def _connect():
    target = getattr(settings, "SGR_ANTIVIRUS_SOCKET", "") or "/run/clamd.scan/clamd.sock"
    if target.startswith("/"):
        sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        sock.settimeout(TIMEOUT)
        sock.connect(target)
        return sock
    host, _, port = target.rpartition(":")
    return socket.create_connection((host or "127.0.0.1", int(port)), timeout=TIMEOUT)


def _reply(sock):
    data = b""
    while not data.endswith(b"\0"):
        part = sock.recv(4096)
        if not part:
            break
        data += part
    return data.rstrip(b"\0").decode("utf-8", "replace").strip()


def ping():
    """True si clamd responde (lo usa el chequeo de monitoreo)."""
    try:
        with _connect() as sock:
            sock.sendall(b"zPING\0")
            return _reply(sock) == "PONG"
    except (OSError, ValueError):
        return False


def scan(uploaded):
    """Envía el archivo a clamd. No cambia la posición de lectura del archivo para quien lo use después."""
    if not enabled():
        return Result("apagado", "")
    try:
        uploaded.seek(0)
        with _connect() as sock:
            sock.sendall(b"zINSTREAM\0")
            for chunk in iter(lambda: uploaded.read(CHUNK), b""):
                sock.sendall(struct.pack(">I", len(chunk)) + chunk)
            sock.sendall(struct.pack(">I", 0))
            answer = _reply(sock)
    except (OSError, ValueError) as error:
        return Result("sin_revisar", f"El antivirus no respondió: {error}")
    finally:
        uploaded.seek(0)
    if answer.endswith("FOUND"):
        return Result("infectado", answer.split(":", 1)[-1].removesuffix("FOUND").strip())
    if answer.endswith("OK"):
        return Result("limpio", "")
    return Result("sin_revisar", f"Respuesta del antivirus: {answer or '(vacía)'}")


def check(uploaded):
    """Rechaza el archivo si tiene un virus; si el antivirus no responde, depende de SGR_ANTIVIRUS_ESTRICTO."""
    result = scan(uploaded)
    name = getattr(uploaded, "name", "")
    if result.status == "infectado":
        logger.warning("Archivo rechazado por el antivirus: %s (%s)", name, result.detail)
        raise ValidationError(
            "El antivirus encontró un virus o código malicioso en el archivo, así que no se guardó. "
            "Revisa tu equipo y sube una copia limpia.",
            code="virus",
        )
    if result.status == "sin_revisar":
        logger.warning("Archivo sin revisar por el antivirus: %s. %s", name, result.detail)
        if getattr(settings, "SGR_ANTIVIRUS_ESTRICTO", False):
            raise ValidationError(
                "No se pudo revisar el archivo con el antivirus. Inténtalo de nuevo en unos minutos.",
                code="antivirus",
            )
    return result
