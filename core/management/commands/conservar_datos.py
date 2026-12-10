"""RNF-009 (v56): revisa los plazos de conservación de los datos y, con --aplicar, actúa sobre lo que la política permite.

    python manage.py conservar_datos
    python manage.py conservar_datos --aplicar --por admin

La política completa está en docs/CONSERVACION_DATOS.md.
"""
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError

from core import conservacion


class Command(BaseCommand):
    help = "Informa los plazos de conservación de los datos (RNF-009); con --aplicar borra sesiones vencidas y archiva lo que el plazo permite."

    def add_arguments(self, parser):
        parser.add_argument("--aplicar", action="store_true", help="Además de informar, actúa. Sin esta opción no cambia nada.")
        parser.add_argument("--por", help="Cuenta que queda como responsable en la auditoría (por defecto, el primer Super Usuario).")

    def handle(self, *args, **options):
        user = None
        if options["por"]:
            user = get_user_model().objects.filter(username=options["por"]).first()
            if user is None:
                raise CommandError(f"No existe la cuenta {options['por']}.")
        try:
            lineas = conservacion.revisar(aplicar=options["aplicar"], user=user)
        except ValueError as error:
            raise CommandError(str(error))
        for linea in lineas:
            cantidad = "" if linea.cantidad is None else f": {linea.cantidad}"
            texto = f"- {linea.dato}{cantidad} · plazo: {linea.plazo} · {linea.accion}"
            if options["aplicar"] and linea.hechos:
                texto += f" → hecho en {linea.hechos}"
            self.stdout.write(texto)
            for extra in linea.detalle:
                self.stdout.write(f"    {extra}")
        if not options["aplicar"]:
            self.stdout.write("Solo se informó. Para actuar, repite con --aplicar.")
