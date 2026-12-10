"""Chequeo de monitoreo del SGR (v56, RNF-018). Lo corre el temporizador sgr-vigilar cada 10 minutos.

    python manage.py vigilar                  # revisa, guarda el estado y avisa por correo si algo cambió
    python manage.py vigilar --probar-correo  # manda un correo de prueba a SGR_ALERTAS_CORREO

Termina con error si algún chequeo falla, así también se ve en `systemctl status sgr-vigilar`.
"""
from django.core.mail import send_mail
from django.core.management.base import BaseCommand, CommandError

from core import vigilancia


class Command(BaseCommand):
    help = "Revisa el servicio web, la base, la caché, los respaldos, el disco y el antivirus; avisa por correo si algo falla."

    def add_arguments(self, parser):
        parser.add_argument("--probar-correo", action="store_true", help="Solo envía un correo de prueba a SGR_ALERTAS_CORREO.")

    def handle(self, *args, **options):
        if options["probar_correo"]:
            to = vigilancia.recipients()
            if not to:
                raise CommandError("SGR_ALERTAS_CORREO está vacío: no hay a quién escribir.")
            send_mail("SGR: correo de prueba del monitoreo", "Si te llegó este correo, las alertas del SGR funcionan.", None, to)
            self.stdout.write(self.style.SUCCESS(f"Correo de prueba enviado a {', '.join(to)}."))
            return
        results = vigilancia.run_checks()
        alerts, recovered, reminders, state = vigilancia.decide(results, vigilancia.load_state())
        try:
            sent = vigilancia.notify(alerts, recovered, reminders)
        except Exception as error:  # sin correo, el resultado igual queda en journald
            sent = False
            self.stderr.write(f"No se pudo enviar el aviso por correo: {error}")
            for key, result in results.items():  # sin aviso enviado: se reintenta en el próximo chequeo
                if any(result is pending for pending in alerts + reminders):
                    state[key]["aviso"] = None
        vigilancia.save_state(state)
        for key, result in results.items():
            mark = "ok" if result["ok"] else "FALLA"
            self.stdout.write(f"{mark:5}  {result['label']}" + (f": {result['detail']}" if result["detail"] else ""))
        if sent:
            self.stdout.write("Aviso enviado por correo.")
        failing = [r["label"] for r in results.values() if not r["ok"]]
        if failing:
            raise CommandError(f"Chequeos con problemas: {', '.join(failing)}.")
