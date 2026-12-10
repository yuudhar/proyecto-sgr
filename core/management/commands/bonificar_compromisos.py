"""RF-020 (v56): recalcula la bonificación por compromisos cumplidos a tiempo de todos los funcionarios.

Corre cada día hábil antes de los avisos (sgr-avisos.service), porque un compromiso que vence sin realizarse cambia
el resultado sin que nadie lo edite. También sirve después de cambiar SGR_PESO_COMPROMISOS: con peso 0 archiva los
ajustes que hubiera.

    python manage.py bonificar_compromisos
    python manage.py bonificar_compromisos --por admin --incluir-cerrados
"""
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError

from planning import commitment_bonus


class Command(BaseCommand):
    help = "Recalcula la bonificación por compromisos cumplidos a tiempo (RF-020)."

    def add_arguments(self, parser):
        parser.add_argument("--por", help="Cuenta que queda como responsable de los ajustes nuevos (por defecto, el primer Super Usuario).")
        parser.add_argument("--incluir-cerrados", action="store_true", help="También los períodos cerrados.")

    def handle(self, *args, **options):
        user = None
        if options["por"]:
            user = get_user_model().objects.filter(username=options["por"]).first()
            if user is None:
                raise CommandError(f"No existe la cuenta {options['por']}.")
        done = commitment_bonus.sync_all(user, include_closed=options["incluir_cerrados"])
        if commitment_bonus.enabled():
            self.stdout.write(f"Peso de los compromisos: {commitment_bonus.weight().normalize():f} %. Funcionarios revisados: {done}.")
        else:
            self.stdout.write(f"SGR_PESO_COMPROMISOS es 0: los compromisos no suman. Funcionarios revisados: {done}.")
