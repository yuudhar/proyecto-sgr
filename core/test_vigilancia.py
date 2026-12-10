"""Versión 56: alertas de monitoreo por correo (RNF-018), sin un correo cada 10 minutos."""
import shutil
import tempfile
from collections import namedtuple
from datetime import timedelta
from io import StringIO
from pathlib import Path
from unittest import mock

from django.core import mail
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase, override_settings
from django.utils import timezone

from core import vigilancia

Usage = namedtuple("Usage", "total used free")


def all_ok():
    return {key: {"label": label, "ok": True, "detail": ""} for key, label, _ in vigilancia.CHECKS}


def with_failure(key, detail="falló"):
    results = all_ok()
    results[key] = {**results[key], "ok": False, "detail": detail}
    return results


class MonitoringCase(TestCase):
    def setUp(self):
        folder = Path(tempfile.mkdtemp(prefix="sgr-vigilar-"))
        self.addCleanup(shutil.rmtree, folder, ignore_errors=True)
        settings = override_settings(BACKUP_DIR=folder, SGR_ALERTAS_CORREO="ti@sgr.example, jefatura@sgr.example")
        settings.enable()
        self.addCleanup(settings.disable)

    def run_with(self, results):
        with mock.patch("core.vigilancia.run_checks", return_value=results):
            try:
                call_command("vigilar", stdout=StringIO(), stderr=StringIO())
            except CommandError:
                return False
        return True


class MonitoringAlertsTests(MonitoringCase):
    def test_everything_fine_sends_nothing_and_ends_well(self):
        self.assertTrue(self.run_with(all_ok()))
        self.assertEqual(mail.outbox, [])

    def test_a_new_failure_sends_one_alert_to_every_address(self):
        self.assertFalse(self.run_with(with_failure("respaldo", "Respaldo diario: atrasado")))
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ["ti@sgr.example", "jefatura@sgr.example"])
        self.assertIn("alerta", mail.outbox[0].subject)
        self.assertIn("Respaldo diario: atrasado", mail.outbox[0].body)

    def test_the_same_failure_ten_minutes_later_does_not_write_again(self):
        self.run_with(with_failure("web"))
        self.run_with(with_failure("web"))
        self.assertEqual(len(mail.outbox), 1)

    def test_a_failure_that_lasts_gets_a_reminder_after_some_hours(self):
        state = vigilancia.decide(with_failure("web"), {})[3]
        later = timezone.now() + timedelta(hours=7)
        alerts, recovered, reminders, _ = vigilancia.decide(with_failure("web"), state, now=later)
        self.assertEqual((len(alerts), len(recovered), len(reminders)), (0, 0, 1))

    def test_when_it_recovers_it_says_so(self):
        self.run_with(with_failure("base"))
        self.run_with(all_ok())
        self.assertEqual(len(mail.outbox), 2)
        self.assertIn("todo normal", mail.outbox[1].subject)
        self.assertIn("Se normalizó: Base de datos", mail.outbox[1].body)

    @override_settings(SGR_ALERTAS_CORREO="")
    def test_without_addresses_it_only_reports_and_fails(self):
        self.assertFalse(self.run_with(with_failure("disco")))
        self.assertEqual(mail.outbox, [])

    def test_the_test_email_reaches_the_addresses(self):
        call_command("vigilar", "--probar-correo", stdout=StringIO())
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("prueba", mail.outbox[0].subject)


class MonitoringChecksTests(MonitoringCase):
    def test_the_real_checks_run_and_the_database_and_cache_are_fine(self):
        with mock.patch("core.vigilancia.check_web", return_value=(True, "")):
            results = vigilancia.run_checks()
        self.assertEqual(set(results), {key for key, _, _ in vigilancia.CHECKS})
        self.assertTrue(results["base"]["ok"])
        self.assertTrue(results["cache"]["ok"])
        self.assertTrue(results["antivirus"]["ok"])  # apagado: no hay nada que revisar
        self.assertFalse(results["respaldo"]["ok"])  # carpeta vacía: no hay respaldos

    def test_little_free_disk_is_a_failure(self):
        with mock.patch("core.vigilancia.shutil.disk_usage", return_value=Usage(100, 95, 5)):
            ok, detail = vigilancia.check_disk()
        self.assertFalse(ok)
        self.assertIn("5.0 % libre", detail)
        with mock.patch("core.vigilancia.shutil.disk_usage", return_value=Usage(100, 50, 50)):
            self.assertTrue(vigilancia.check_disk()[0])

    def test_the_web_check_reads_the_health_page(self):
        answer = mock.MagicMock()
        answer.__enter__.return_value.read.return_value = b'{"servicio": "ok"}'
        with override_settings(ALLOWED_HOSTS=["32.198.200.215", "localhost"]), mock.patch(
            "core.vigilancia.urllib.request.urlopen", return_value=answer
        ) as urlopen:
            self.assertEqual(vigilancia.check_web(), (True, ""))
        self.assertEqual(urlopen.call_args.args[0].get_header("Host"), "32.198.200.215")
        with mock.patch("core.vigilancia.urllib.request.urlopen", side_effect=OSError("conexión rechazada")):
            ok, detail = vigilancia.check_web()
        self.assertFalse(ok)
        self.assertIn("conexión rechazada", detail)

    @override_settings(SGR_ANTIVIRUS="clamd", SGR_ANTIVIRUS_SOCKET="127.0.0.1:1")
    def test_an_active_antivirus_that_does_not_answer_is_a_failure(self):
        self.assertFalse(vigilancia.check_antivirus()[0])
