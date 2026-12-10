from django.core.management.base import BaseCommand, CommandError

from core import respaldo, respaldo_s3


class Command(BaseCommand):
    help = (
        "Hace un respaldo de la base de datos y de los archivos subidos (evidencias y fotos) en BACKUP_DIR "
        "y borra los respaldos con más de BACKUP_KEEP_DAYS días. Lo corre solo el temporizador sgr-respaldo."
    )

    def add_arguments(self, parser):
        parser.add_argument("--dias", type=int, help="Días que se guardan los respaldos (por defecto BACKUP_KEEP_DAYS).")
        parser.add_argument("--sin-limpiar", action="store_true", help="No borra los respaldos antiguos.")
        parser.add_argument("--listar", action="store_true", help="Solo muestra los respaldos que hay, sin hacer uno nuevo.")
        parser.add_argument("--subir", metavar="SELLO", help="Solo sube a S3 un respaldo que ya existe (por ejemplo, si la copia falló).")

    def handle(self, *args, **options):
        if options["listar"]:
            backups = respaldo.list_backups()
            if not backups:
                self.stdout.write(f"No hay respaldos en {respaldo.backup_dir()}.")
            for data in backups:
                mb = (data["base"]["bytes"] + data["archivos"]["bytes"]) / 1024 / 1024
                self.stdout.write(f"{data['sello']}  {data['creado']}  {data['version']}  {mb:.1f} MB")
            return
        if options["subir"]:
            try:
                data = respaldo.find_backup(options["subir"])
            except respaldo.BackupError as exc:
                raise CommandError(str(exc)) from exc
            self.copy_to_s3(data, required=True)
            return
        try:
            data = respaldo.make_backup()
        except respaldo.BackupError as exc:
            raise CommandError(str(exc)) from exc
        self.stdout.write(
            self.style.SUCCESS(
                f"Respaldo {data['sello']} listo en {respaldo.backup_dir()}: base {data['base']['bytes']} bytes, "
                f"archivos {data['archivos']['bytes']} bytes ({data['archivos']['elementos']} elementos)."
            )
        )
        if not options["sin_limpiar"]:
            removed = respaldo.apply_retention(options["dias"])
            if removed:
                self.stdout.write(f"Se borraron {len(removed)} respaldo(s) antiguo(s): {', '.join(removed)}.")
        self.copy_to_s3(data)

    def copy_to_s3(self, data, required=False):
        """v56: con SGR_RESPALDO_S3 el respaldo se copia también fuera del servidor. Si falla, el comando termina con
        error (el respaldo local ya quedó hecho) para que el temporizador y el monitoreo lo muestren."""
        if not respaldo_s3.enabled():
            if required:
                raise CommandError("SGR_RESPALDO_S3 está vacío: no hay a dónde subir el respaldo.")
            return
        try:
            respaldo_s3.upload(data)
        except respaldo_s3.S3Error as exc:
            raise CommandError(f"El respaldo {data['sello']} quedó en el servidor, pero no se copió a S3: {exc}") from exc
        self.stdout.write(self.style.SUCCESS(f"Copia del respaldo {data['sello']} subida a {respaldo_s3.destination()}."))
