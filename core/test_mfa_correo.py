"""Versión 57: código por correo antes de mostrar el QR de la verificación en dos pasos, y el paso a obligatoria."""
import re
import time
from io import StringIO
from pathlib import Path
from unittest import mock

from django.conf import settings
from django.contrib.auth.models import User
from django.core import mail
from django.core.cache import cache
from django.core.management import call_command
from django.test import SimpleTestCase, override_settings
from django.urls import reverse

from core import mfa, mfa_correo
from core.models import AuditLog
from core.testing import PASSWORD, PortalTestCase, enroll_mfa, mfa_code

LOGIN = reverse("core:login")
STEP = reverse("core:mfa")
MANAGE = reverse("core:mfa_manage")
CON_CORREO = override_settings(SGR_MFA_CODIGO_CORREO=True, EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")


def codigo_del_correo():
    return re.search(r"^\s+(\d{6})\s*$", mail.outbox[-1].body, re.M).group(1)


class EmailCodeCase(PortalTestCase):
    username = "matias.cavieres"

    def setUp(self):
        cache.clear()
        self.user = User.objects.get(username=self.username)
        self.user.email = "persona+prueba@ejemplo-real.cl"
        self.user.save(update_fields=["email"])

    def password_step(self):
        return self.client.post(LOGIN, {"username": self.username, "password": PASSWORD})


@CON_CORREO
class EmailCodeAtLoginTests(EmailCodeCase):
    def test_the_qr_is_not_shown_until_the_email_code_is_written(self):
        self.password_step()
        page = self.client.get(STEP)
        self.assertContains(page, "Confirma que eres tú")
        self.assertContains(page, "p•••a@ejemplo-real.cl")
        self.assertNotContains(page, "<svg")
        self.assertNotContains(page, "mfa-secret")
        self.assertNotIn("sgr_mfa_clave_nueva", self.client.session)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, [self.user.email])

    def test_the_right_email_code_shows_the_qr_and_the_app_code_activates_it(self):
        self.password_step()
        self.client.get(STEP)
        response = self.client.post(STEP, {"codigo_correo": codigo_del_correo()})
        self.assertRedirects(response, STEP, fetch_redirect_response=False)
        page = self.client.get(STEP)
        self.assertContains(page, "<svg")
        secret = self.client.session["sgr_mfa_clave_nueva"]
        response = self.client.post(STEP, {"codigo": mfa.code_at(secret)})
        self.assertRedirects(response, reverse("core:dashboard"), fetch_redirect_response=False)
        self.assertTrue(mfa.enabled(self.user))
        self.assertNotIn(mfa_correo.SESSION, self.client.session)

    def test_a_wrong_email_code_keeps_the_qr_hidden(self):
        self.password_step()
        self.client.get(STEP)
        correcto = codigo_del_correo()
        equivocado = "000000" if correcto != "000000" else "111111"
        page = self.client.post(STEP, {"codigo_correo": equivocado})
        self.assertEqual(page.status_code, 400)
        self.assertContains(page, "no es correcto", status_code=400)
        self.assertNotContains(page, "<svg", status_code=400)
        self.assertFalse(mfa.enabled(self.user))

    def test_an_expired_email_code_is_refused(self):
        self.password_step()
        self.client.get(STEP)
        codigo = codigo_del_correo()
        session = self.client.session
        session[mfa_correo.SESSION] = {**session[mfa_correo.SESSION], "t": time.time() - (mfa_correo.MINUTES + 1) * 60}
        session.save()
        page = self.client.post(STEP, {"codigo_correo": codigo})
        self.assertContains(page, "ya venció", status_code=400)
        self.assertNotContains(page, "<svg", status_code=400)

    def test_five_wrong_email_codes_send_back_to_the_login(self):
        self.password_step()
        self.client.get(STEP)
        equivocado = "000000" if codigo_del_correo() != "000000" else "111111"
        for _ in range(5):
            response = self.client.post(STEP, {"codigo_correo": equivocado})
        self.assertRedirects(response, LOGIN, fetch_redirect_response=False)
        self.assertNotIn("sgr_mfa_pendiente", self.client.session)

    def test_reloading_does_not_send_another_email_and_resend_waits_a_minute(self):
        self.password_step()
        self.client.get(STEP)
        self.client.get(STEP)
        self.client.post(STEP, {"accion": "reenviar"})
        self.assertEqual(len(mail.outbox), 1)
        with mock.patch("core.mfa_correo.time.time", return_value=time.time() + mfa_correo.RESEND_SECONDS + 1):
            self.client.post(STEP, {"accion": "reenviar"})
        self.assertEqual(len(mail.outbox), 2)

    def test_the_code_is_not_stored_in_the_session_nor_in_the_audit(self):
        self.password_step()
        self.client.get(STEP)
        codigo = codigo_del_correo()
        self.assertNotIn(codigo, str(dict(self.client.session)))
        evento = AuditLog.objects.get(event="Código para activar la verificación enviado por correo", record_id=self.user.pk)
        self.assertNotIn(codigo, f"{evento.previous_value} {evento.new_value}")
        self.assertEqual(evento.new_value, "p•••a@ejemplo-real.cl")

    def test_an_account_without_email_cannot_see_the_qr(self):
        self.user.email = ""
        self.user.save(update_fields=["email"])
        self.password_step()
        page = self.client.get(STEP)
        self.assertContains(page, "no tiene un correo registrado", status_code=400)
        self.assertNotContains(page, "<svg", status_code=400)
        self.assertEqual(len(mail.outbox), 0)

    def test_if_the_mail_server_fails_the_qr_stays_hidden(self):
        self.password_step()
        with mock.patch("core.mfa_correo.send_mail", side_effect=OSError("sin conexión")):
            page = self.client.get(STEP)
        self.assertContains(page, "No pudimos enviar el correo", status_code=400)
        self.assertNotContains(page, "<svg", status_code=400)

    def test_an_account_that_already_has_it_only_writes_the_app_code(self):
        enroll_mfa(self.user)
        self.password_step()
        page = self.client.get(STEP)
        self.assertContains(page, "Escribe tu código")
        self.assertEqual(len(mail.outbox), 0)
        response = self.client.post(STEP, {"codigo": mfa_code(self.user)})
        self.assertRedirects(response, reverse("core:dashboard"), fetch_redirect_response=False)


@CON_CORREO
class EmailCodeInProfileTests(EmailCodeCase):
    def test_activating_from_the_profile_asks_for_the_email_code_first(self):
        self.client.force_login(self.user)
        page = self.client.post(MANAGE, {"accion": "configurar"})
        self.assertContains(page, "Confirma que eres tú")
        self.assertNotContains(page, "<svg")
        self.assertNotIn("sgr_mfa_clave_perfil", self.client.session)
        page = self.client.post(MANAGE, {"accion": "correo", "codigo_correo": codigo_del_correo()})
        self.assertContains(page, "<svg")
        secret = self.client.session["sgr_mfa_clave_perfil"]
        page = self.client.post(MANAGE, {"accion": "confirmar", "codigo": mfa.code_at(secret)})
        self.assertContains(page, "Tus códigos de respaldo")
        self.assertTrue(mfa.enabled(self.user))

    def test_confirming_without_the_email_code_does_nothing(self):
        self.client.force_login(self.user)
        session = self.client.session
        session["sgr_mfa_clave_perfil"] = mfa.new_secret()
        session.save()
        secret = self.client.session["sgr_mfa_clave_perfil"]
        self.client.post(MANAGE, {"accion": "confirmar", "codigo": mfa.code_at(secret)})
        self.assertFalse(mfa.enabled(self.user))

    def test_changing_the_phone_still_uses_the_current_app_code(self):
        enroll_mfa(self.user)
        self.client.force_login(self.user)
        page = self.client.post(MANAGE, {"accion": "configurar", "codigo_actual": mfa_code(self.user)})
        self.assertContains(page, "<svg")
        self.assertEqual(len(mail.outbox), 0)


@override_settings(SGR_MFA_CODIGO_CORREO=False)
class WithoutEmailStepTests(EmailCodeCase):
    def test_without_mail_configured_the_qr_is_shown_directly(self):
        self.password_step()
        page = self.client.get(STEP)
        self.assertContains(page, "<svg")
        self.assertEqual(len(mail.outbox), 0)

    def test_by_default_it_follows_whether_the_server_has_mail(self):
        texto = (Path(settings.BASE_DIR) / "sgr_project" / "settings.py").read_text(encoding="utf-8")
        self.assertIn('SGR_MFA_CODIGO_CORREO = _env_bool("SGR_MFA_CODIGO_CORREO", bool(EMAIL_HOST))', texto)
        self.assertFalse(mfa_correo.active())


class MandatoryToggleTests(PortalTestCase):
    def test_the_status_command_lists_internal_accounts_without_a_real_email(self):
        user = User.objects.get(username="matias.cavieres")
        user.email = "matias@sgr.example"
        user.save(update_fields=["email"])
        out = StringIO()
        call_command("estado_verificacion", stdout=out)
        self.assertIn("matias.cavieres", out.getvalue())
        self.assertIn("Obligatoria para las cuentas internas", out.getvalue())

    def test_the_count_ignores_accounts_with_a_real_email_or_already_enrolled(self):
        from core.management.commands.estado_verificacion import correo_util, cuentas_sin_correo_util

        self.assertTrue(correo_util("yuudhar+admin@gmail.com"))
        for malo in ("", "admin@sgr.example", "x@revision.sgr.example", "sin-arroba"):
            self.assertFalse(correo_util(malo), malo)
        user = User.objects.get(username="matias.cavieres")
        user.email = "persona@gmail.com"
        user.save(update_fields=["email"])
        self.assertNotIn(user, cuentas_sin_correo_util())
        user.email = ""
        user.save(update_fields=["email"])
        enroll_mfa(user)
        self.assertNotIn(user, cuentas_sin_correo_util())

    def test_the_count_option_prints_only_a_number(self):
        out = StringIO()
        call_command("estado_verificacion", "--contar", stdout=out)
        self.assertRegex(out.getvalue().strip(), r"^\d+$")


class MandatoryScriptTests(SimpleTestCase):
    script = Path(settings.BASE_DIR) / "deploy" / "al2023" / "verificacion_obligatoria.sh"

    def test_the_script_changes_only_the_setting_restarts_and_checks_accounts_first(self):
        text = self.script.read_text(encoding="utf-8")
        self.assertIn("sed -i '/^SGR_MFA_OBLIGATORIO=/d'", text)
        self.assertIn("systemctl restart sgr", text)
        self.assertLess(text.index("estado_verificacion --contar"), text.index("sed -i"))
        self.assertNotIn("PASSWORD", text)

    def test_the_env_example_leaves_it_optional_and_quotes_values_with_spaces(self):
        lineas = (Path(settings.BASE_DIR) / "deploy" / "al2023" / "sgr.env.example").read_text(encoding="utf-8").splitlines()
        self.assertIn("SGR_MFA_OBLIGATORIO=False", lineas)
        for linea in lineas:
            if "=" in linea and not linea.startswith("#"):
                valor = linea.split("=", 1)[1]
                if " " in valor:
                    self.assertTrue(valor.startswith('"') and valor.endswith('"'), linea)
