"""Versión 56: los archivos subidos pasan por el antivirus ClamAV (clamd) antes de guardarse.

Las pruebas levantan un clamd de mentira en 127.0.0.1 que habla el mismo protocolo INSTREAM y marca como
infectado cualquier archivo que contenga MARCA. No se usa ni se guarda un virus de prueba real.
"""
import socketserver
import struct
import threading
from unittest import mock

from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase, override_settings
from django.urls import reverse

from core import antivirus, uploads
from core.testing import PortalTestCase

MARCA = b"ARCHIVO-MARCADO-POR-LA-PRUEBA"
PDF = b"%PDF-1.4\n" + b"contenido de prueba\n" * 50


class FakeClamd(socketserver.BaseRequestHandler):
    def handle(self):
        command = b""
        while not command.endswith(b"\0"):
            command += self.request.recv(1)
        if command == b"zPING\0":
            self.request.sendall(b"PONG\0")
            return
        data = b""
        while True:
            size = struct.unpack(">I", self._exactly(4))[0]
            if size == 0:
                break
            data += self._exactly(size)
        type(self).received.append(data)
        answer = b"stream: Prueba.Marcada FOUND\0" if MARCA in data else b"stream: OK\0"
        self.request.sendall(answer)

    def _exactly(self, n):
        buf = b""
        while len(buf) < n:
            buf += self.request.recv(n - len(buf))
        return buf


class ClamdCase:
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        FakeClamd.received = []
        cls.server = socketserver.ThreadingTCPServer(("127.0.0.1", 0), FakeClamd)
        cls.server.daemon_threads = True
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.address = f"127.0.0.1:{cls.server.server_address[1]}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        super().tearDownClass()

    def on(self, **extra):
        return override_settings(SGR_ANTIVIRUS="clamd", SGR_ANTIVIRUS_SOCKET=self.address, **extra)


def pdf(content=PDF, name="acta.pdf"):
    return SimpleUploadedFile(name, content, content_type="application/pdf")


class AntivirusRulesTests(ClamdCase, SimpleTestCase):
    def test_turned_off_nothing_is_sent(self):
        with override_settings(SGR_ANTIVIRUS=""):
            self.assertEqual(antivirus.scan(pdf()).status, "apagado")

    def test_a_clean_file_passes_and_the_whole_content_is_sent(self):
        FakeClamd.received.clear()
        big = PDF + b"x" * (antivirus.CHUNK * 2 + 10)
        with self.on():
            self.assertEqual(antivirus.scan(pdf(big)).status, "limpio")
        self.assertEqual(FakeClamd.received[-1], big)

    def test_an_infected_file_is_refused_with_a_message(self):
        with self.on(), self.assertRaises(ValidationError) as caught:
            uploads.check_upload(pdf(PDF + MARCA), uploads.EVIDENCE_TYPES, 10)
        self.assertEqual(caught.exception.code, "virus")
        self.assertIn("antivirus encontró", caught.exception.messages[0])

    def test_after_the_scan_the_file_can_still_be_read_from_the_start(self):
        uploaded = pdf()
        with self.on():
            uploads.check_upload(uploaded, uploads.EVIDENCE_TYPES, 10)
        self.assertEqual(uploaded.read(5), b"%PDF-")

    def test_if_clamd_does_not_answer_the_file_is_accepted_unless_strict(self):
        with override_settings(SGR_ANTIVIRUS="clamd", SGR_ANTIVIRUS_SOCKET="127.0.0.1:1"):
            with self.assertLogs("sgr.antivirus", "WARNING"):
                self.assertEqual(antivirus.check(pdf()).status, "sin_revisar")
        with override_settings(SGR_ANTIVIRUS="clamd", SGR_ANTIVIRUS_SOCKET="127.0.0.1:1", SGR_ANTIVIRUS_ESTRICTO=True):
            with self.assertLogs("sgr.antivirus", "WARNING"), self.assertRaises(ValidationError) as caught:
                antivirus.check(pdf())
        self.assertEqual(caught.exception.code, "antivirus")

    def test_ping_tells_whether_clamd_is_alive(self):
        with self.on():
            self.assertTrue(antivirus.ping())
        with override_settings(SGR_ANTIVIRUS_SOCKET="127.0.0.1:1"):
            self.assertFalse(antivirus.ping())

    def test_the_type_is_checked_before_bothering_the_antivirus(self):
        with self.on(), mock.patch("core.antivirus.scan") as scan:
            with self.assertRaises(ValidationError):
                uploads.check_upload(pdf(b"no es un pdf"), uploads.EVIDENCE_TYPES, 10)
        scan.assert_not_called()


class AntivirusOnScreenTests(ClamdCase, PortalTestCase):
    def test_the_evidence_screen_refuses_an_infected_file(self):
        from evidence.models import Evidence

        user = self.login_as("matias.cavieres")
        activity = self.activity_with_room(user)
        before = Evidence.objects.count()
        with self.on():
            response = self.client.post(
                reverse("core:evidencias_create"),
                {"activity": activity.pk, "file_link": pdf(PDF + MARCA)},
            )
        self.assertEqual(Evidence.objects.count(), before)
        self.assertContains(response, "antivirus encontró", status_code=response.status_code)

    def activity_with_room(self, user):
        from operations.models import Activity

        return Activity.objects.filter(delegation=user.profile.officer.delegation, deleted_at__isnull=True).first()
