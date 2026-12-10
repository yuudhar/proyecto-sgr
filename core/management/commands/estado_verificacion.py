"""Estado de la verificación en dos pasos en este servidor (v57).

Muestra si es obligatoria, si se pide el código por correo antes del QR y qué cuentas internas activas todavía no
la activan. Marca las que no podrían activarla porque no tienen un correo donde recibir el código (vacío o de un
dominio de ejemplo, como los de los datos de demostración). Lo usa `deploy/al2023/verificacion_obligatoria.sh si`
antes de hacerla obligatoria: esas cuentas quedarían sin poder entrar.

    python manage.py estado_verificacion            # resumen y lista de cuentas sin correo útil
    python manage.py estado_verificacion --contar   # solo el número de cuentas sin correo útil (para scripts)
"""
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand

from core import mfa, mfa_correo
from core.clients import is_client

DOMINIOS_DE_EJEMPLO = (".example", ".invalid", ".test", ".local")


def correo_util(email):
    email = (email or "").strip().lower()
    if "@" not in email:
        return False
    domain = email.rsplit("@", 1)[1]
    return not any(domain == d.lstrip(".") or domain.endswith(d) for d in DOMINIOS_DE_EJEMPLO)


def cuentas_sin_correo_util():
    """Cuentas internas activas que aún no activan la verificación y no tienen dónde recibir el código."""
    User = get_user_model()
    sin = []
    for user in User.objects.filter(is_active=True).order_by("username"):
        if is_client(user) or mfa.enabled(user):
            continue
        if not correo_util(user.email):
            sin.append(user)
    return sin


class Command(BaseCommand):
    help = "Muestra si la verificación en dos pasos es obligatoria y qué cuentas internas no podrían activarla."

    def add_arguments(self, parser):
        parser.add_argument("--contar", action="store_true", help="Solo escribe cuántas cuentas no tienen un correo útil.")

    def handle(self, *args, **options):
        sin = cuentas_sin_correo_util()
        if options["contar"]:
            self.stdout.write(str(len(sin)))
            return
        User = get_user_model()
        internas = [u for u in User.objects.filter(is_active=True) if not is_client(u)]
        activadas = sum(1 for u in internas if mfa.enabled(u))
        si_no = lambda valor: "sí" if valor else "no"  # noqa: E731
        self.stdout.write(f"Obligatoria para las cuentas internas: {si_no(getattr(settings, 'SGR_MFA_OBLIGATORIO', True))}")
        self.stdout.write(f"Código por correo antes del QR: {si_no(mfa_correo.active())}")
        self.stdout.write(f"Cuentas internas activas: {len(internas)} (con la verificación activada: {activadas})")
        if not sin:
            self.stdout.write("Todas las cuentas internas sin activarla tienen un correo donde recibir el código.")
            return
        self.stdout.write(f"Sin un correo donde recibir el código ({len(sin)}):")
        for user in sin:
            self.stdout.write(f"  {user.get_username()}  <{user.email or 'sin correo'}>")
        if mfa_correo.active():
            self.stdout.write("Si la verificación es obligatoria, estas cuentas no podrán activarla ni entrar hasta tener un correo real.")
