"""Envía por correo a cada cuenta interna el resumen de sus pendientes (v56, RF-037). Lo corre el temporizador
sgr-avisos cada día hábil a las 08:00.

    python manage.py enviar_avisos              # envía (solo si SGR_AVISOS_CORREO=True)
    python manage.py enviar_avisos --simular    # muestra a quién y qué se enviaría, sin enviar
    python manage.py enviar_avisos --usuario editor_a --simular
"""
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError

from core import avisos


class Command(BaseCommand):
    help = "Envía por correo a cada cuenta interna el resumen de sus compromisos vencidos o por vencer y evidencias por revisar."

    def add_arguments(self, parser):
        parser.add_argument("--simular", action="store_true", help="No envía: solo muestra el resumen de cada cuenta.")
        parser.add_argument("--usuario", help="Solo esta cuenta.")

    def handle(self, *args, **options):
        if not options["simular"] and not avisos.enabled():
            self.stdout.write("Los avisos por correo están apagados (SGR_AVISOS_CORREO). No se envió nada.")
            return
        users = list(avisos.recipients())
        if options["usuario"]:
            users = [u for u in users if u.get_username() == options["usuario"]]
            if not users:
                if get_user_model().objects.filter(username=options["usuario"]).exists():
                    raise CommandError(f"«{options['usuario']}» no recibe avisos (está inactiva, no tiene correo o es Cliente).")
                raise CommandError(f"No existe la cuenta «{options['usuario']}».")
        sent = failed = 0
        for user in users:
            summary = avisos.summary_for(user)
            if not summary.total:
                continue
            line = (
                f"{user.get_username()} <{user.email}>: {len(summary.overdue)} vencido(s), "
                f"{len(summary.due_soon)} por vencer, {summary.to_review} evidencia(s) por revisar"
            )
            if options["simular"]:
                self.stdout.write(line)
                continue
            try:
                avisos.send(summary)
            except Exception as error:  # un correo que falla no detiene los demás
                failed += 1
                self.stderr.write(f"No se pudo enviar a {user.get_username()}: {error}")
                continue
            sent += 1
        if not options["simular"]:
            self.stdout.write(self.style.SUCCESS(f"Avisos enviados: {sent}." + (f" Fallidos: {failed}." if failed else "")))
        if failed:
            raise CommandError(f"{failed} aviso(s) no se pudieron enviar.")
