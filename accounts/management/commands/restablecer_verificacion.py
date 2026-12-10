"""Restablece la verificación en dos pasos de una cuenta (por ejemplo, si la persona perdió el celular).

    python manage.py restablecer_verificacion <usuario> --por <usuario_administrador>

En el siguiente ingreso la cuenta vuelve a configurar su app autenticadora. Queda en la auditoría.
"""
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError

from core import mfa
from core.audit import log_event


class Command(BaseCommand):
    help = "Restablece la verificación en dos pasos de una cuenta para que la configure otra vez."

    def add_arguments(self, parser):
        parser.add_argument("usuario")
        parser.add_argument("--por", required=True, help="Usuario del administrador que pide el cambio (para la auditoría).")

    def handle(self, *args, **options):
        User = get_user_model()
        user = User.objects.filter(username=options["usuario"]).first()
        if user is None:
            raise CommandError(f"No existe la cuenta «{options['usuario']}».")
        admin = User.objects.filter(username=options["por"], is_active=True).first()
        if admin is None:
            raise CommandError(f"No existe la cuenta activa «{options['por']}».")
        if not mfa.deactivate(user):
            self.stdout.write(f"«{user.username}» no tenía la verificación en dos pasos activada.")
            return
        log_event(admin, "Verificación en dos pasos restablecida", user, previous="App autenticadora")
        self.stdout.write(self.style.SUCCESS(f"Listo: «{user.username}» la configurará otra vez en su próximo ingreso."))
