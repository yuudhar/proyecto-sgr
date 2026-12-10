"""Copia de cada respaldo fuera del servidor, en Amazon S3 (v56, ISO 27001 A.8.13).

El respaldo diario (`core/respaldo.py`) queda en el mismo disco del servidor: si se pierde la instancia, se pierden
también los respaldos. Con SGR_RESPALDO_S3=s3://<bucket>/<carpeta> el comando `respaldar` sube además los tres
archivos de cada respaldo (base, archivos y ficha con sus huellas) con la CLI de AWS, que ya viene en Amazon Linux.

- Las credenciales no van en el .env: la instancia usa un rol de IAM con permiso s3:PutObject sobre esa carpeta.
- Los objetos se suben con cifrado del lado del servidor (SSE-S3, AES-256).
- Cuánto tiempo se guardan en S3 lo decide una regla de ciclo de vida del bucket, no este código.
- El resultado de la última copia queda en BACKUP_DIR/estado-s3.dat para el chequeo de monitoreo.
"""
import json
import shutil
import subprocess

from django.conf import settings
from django.utils import timezone

from core import respaldo

STATUS_FILE = "estado-s3.dat"
TIMEOUT = 30 * 60  # segundos por archivo


class S3Error(Exception):
    pass


def destination():
    return (getattr(settings, "SGR_RESPALDO_S3", "") or "").strip().rstrip("/")


def enabled():
    return bool(destination())


def _aws():
    return shutil.which("aws") or "aws"


def files_of(data):
    folder = respaldo.backup_dir()
    return [folder / data["base"]["archivo"], folder / data["archivos"]["archivo"], folder / f"{data['sello']}.json"]


def _save_status(stamp, ok, error=""):
    record = {"sello": stamp, "ok": ok, "cuando": timezone.now().isoformat(), "error": error[:500]}
    path = respaldo.backup_dir() / STATUS_FILE
    path.write_text(json.dumps(record, ensure_ascii=False), encoding="utf-8")
    try:
        path.chmod(0o600)
    except OSError:
        pass
    return record


def upload(data):
    """Sube los tres archivos del respaldo. Lanza S3Error si alguno no se pudo subir."""
    dest = destination()
    if not dest.startswith("s3://"):
        raise S3Error("SGR_RESPALDO_S3 tiene que empezar con s3:// (por ejemplo s3://mi-bucket/sgr).")
    for path in files_of(data):
        if not path.is_file():
            _save_status(data["sello"], False, f"Falta {path.name}")
            raise S3Error(f"Falta el archivo {path.name} del respaldo {data['sello']}.")
        command = [_aws(), "s3", "cp", str(path), f"{dest}/{path.name}", "--only-show-errors", "--sse", "AES256"]
        try:
            result = subprocess.run(command, capture_output=True, text=True, timeout=TIMEOUT)
        except (OSError, subprocess.TimeoutExpired) as error:
            _save_status(data["sello"], False, str(error))
            raise S3Error(f"No se pudo ejecutar la CLI de AWS: {error}") from error
        if result.returncode != 0:
            detail = (result.stderr or result.stdout or "sin detalle").strip()
            _save_status(data["sello"], False, detail)
            raise S3Error(f"No se pudo subir {path.name} a {dest}: {detail}")
    return _save_status(data["sello"], True)


def last_status():
    try:
        return json.loads((respaldo.backup_dir() / STATUS_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def status():
    """«apagado», «ok», «error» (la última copia falló) o «atrasado» (el último respaldo local no se copió)."""
    if not enabled():
        return "apagado"
    record = last_status()
    if record is None:
        return "atrasado"
    if not record.get("ok"):
        return "error"
    backups = [b for b in respaldo.list_backups() if not b["sello"].startswith(respaldo.SAFETY_PREFIX)]
    if backups and backups[0]["sello"] != record.get("sello"):
        return "atrasado"
    return "ok"
