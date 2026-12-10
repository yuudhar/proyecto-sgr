"""Versión 56: cada respaldo se copia también en Amazon S3 con la CLI de AWS. Las pruebas reemplazan la CLI por una
simulación: no se conecta a AWS."""
import subprocess
from io import StringIO
from unittest import mock

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import override_settings

from core import respaldo, respaldo_s3
from core.test_respaldo import BackupBase

DEST = "s3://bucket-de-prueba/sgr"


def ok(*args, **kwargs):
    return subprocess.CompletedProcess(args[0], 0, "", "")


def denied(*args, **kwargs):
    return subprocess.CompletedProcess(args[0], 1, "", "An error occurred (AccessDenied) when calling the PutObject operation")


class BackupToS3Tests(BackupBase):
    def test_turned_off_nothing_is_uploaded(self):
        with mock.patch("core.respaldo_s3.subprocess.run") as run:
            call_command("respaldar", stdout=StringIO())
        run.assert_not_called()
        self.assertEqual(respaldo_s3.status(), "apagado")

    @override_settings(SGR_RESPALDO_S3=DEST)
    def test_the_three_files_go_to_the_bucket_encrypted(self):
        with mock.patch("core.respaldo_s3.subprocess.run", side_effect=ok) as run:
            out = StringIO()
            call_command("respaldar", stdout=out)
        data = respaldo.list_backups()[0]
        uploaded = [call.args[0] for call in run.call_args_list]
        self.assertEqual(len(uploaded), 3)
        targets = [command[4] for command in uploaded]
        self.assertEqual(
            targets,
            [f"{DEST}/{data['base']['archivo']}", f"{DEST}/{data['archivos']['archivo']}", f"{DEST}/{data['sello']}.json"],
        )
        for command in uploaded:
            self.assertEqual(command[1:3], ["s3", "cp"])
            self.assertIn("AES256", command)
        self.assertIn("subida a", out.getvalue())
        self.assertEqual(respaldo_s3.status(), "ok")

    @override_settings(SGR_RESPALDO_S3=DEST)
    def test_a_failed_upload_keeps_the_local_backup_and_ends_with_an_error(self):
        with mock.patch("core.respaldo_s3.subprocess.run", side_effect=denied):
            with self.assertRaises(CommandError) as caught:
                call_command("respaldar", stdout=StringIO())
        self.assertIn("quedó en el servidor", str(caught.exception))
        self.assertIn("AccessDenied", str(caught.exception))
        self.assertEqual(len(respaldo.list_backups()), 1)
        self.assertEqual(respaldo_s3.status(), "error")

    @override_settings(SGR_RESPALDO_S3=DEST)
    def test_a_failed_copy_can_be_retried_with_its_stamp(self):
        with mock.patch("core.respaldo_s3.subprocess.run", side_effect=denied), self.assertRaises(CommandError):
            call_command("respaldar", stdout=StringIO())
        stamp = respaldo.list_backups()[0]["sello"]
        with mock.patch("core.respaldo_s3.subprocess.run", side_effect=ok) as run:
            call_command("respaldar", "--subir", stamp, stdout=StringIO())
        self.assertEqual(run.call_count, 3)
        self.assertEqual(respaldo_s3.status(), "ok")

    @override_settings(SGR_RESPALDO_S3=DEST)
    def test_a_newer_local_backup_without_copy_is_late(self):
        with mock.patch("core.respaldo_s3.subprocess.run", side_effect=ok):
            call_command("respaldar", stdout=StringIO())
        with mock.patch.object(respaldo, "new_stamp", return_value="sgr-20990101-000000"):
            respaldo.make_backup()
        self.assertEqual(respaldo_s3.status(), "atrasado")

    @override_settings(SGR_RESPALDO_S3="mi-bucket/sgr")
    def test_the_destination_has_to_be_an_s3_address(self):
        with mock.patch("core.respaldo_s3.subprocess.run") as run, self.assertRaises(CommandError):
            call_command("respaldar", stdout=StringIO())
        run.assert_not_called()

    def test_the_status_file_is_not_taken_for_a_backup(self):
        with override_settings(SGR_RESPALDO_S3=DEST), mock.patch("core.respaldo_s3.subprocess.run", side_effect=ok):
            call_command("respaldar", stdout=StringIO())
        self.assertEqual(len(respaldo.list_backups()), 1)
        self.assertEqual(respaldo.status(), "ok")
