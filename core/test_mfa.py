"""Versión 56: verificación en dos pasos con una app autenticadora (TOTP, RFC 6238), en la web y en la app móvil."""
import json
import time
from io import StringIO
from unittest import mock

from django.contrib.auth.models import User
from django.core.cache import cache
from django.core.management import call_command
from django.test import override_settings
from django.urls import reverse

from core import login_limit, mfa
from core.models import AuditLog
from core.testing import MFA_TEST_SECRET, PASSWORD, PortalTestCase, enroll_mfa, mfa_code

LOGIN = reverse("core:login")
STEP = reverse("core:mfa")
MANAGE = reverse("core:mfa_manage")
RFC_SECRET = "GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ"  # «12345678901234567890» en base32, la clave del RFC 6238


class TotpTests(PortalTestCase):
    """El código es el mismo que calculan Google Authenticator y Microsoft Authenticator."""

    def test_the_codes_match_the_rfc_6238_vectors(self):
        for when, expected in ((59, "287082"), (1111111109, "081804"), (1234567890, "005924"), (2000000000, "279037")):
            with self.subTest(when=when):
                self.assertEqual(mfa.code_at(RFC_SECRET, when), expected)

    def test_a_neighbour_interval_is_accepted_but_not_one_further(self):
        now = 1_700_000_000
        self.assertIsNotNone(mfa.matching_counter(RFC_SECRET, mfa.code_at(RFC_SECRET, now - 30), when=now))
        self.assertIsNotNone(mfa.matching_counter(RFC_SECRET, mfa.code_at(RFC_SECRET, now + 30), when=now))
        self.assertIsNone(mfa.matching_counter(RFC_SECRET, mfa.code_at(RFC_SECRET, now - 90), when=now))
        self.assertIsNone(mfa.matching_counter(RFC_SECRET, mfa.code_at(RFC_SECRET, now + 90), when=now))

    def test_spaces_are_ignored_and_anything_else_is_refused(self):
        code = mfa.code_at(RFC_SECRET, 59)
        self.assertIsNotNone(mfa.matching_counter(RFC_SECRET, f"{code[:3]} {code[3:]}", when=59))
        for bad in ("", "12345", "1234567", "abcdef", None):
            with self.subTest(bad=bad):
                self.assertIsNone(mfa.matching_counter(RFC_SECRET, bad, when=59))

    def test_a_code_cannot_be_used_twice(self):
        cache.clear()
        user = User.objects.get(username="matias.cavieres")
        code = mfa.code_at(MFA_TEST_SECRET)
        self.assertTrue(mfa.verify(user, MFA_TEST_SECRET, code))
        self.assertFalse(mfa.verify(user, MFA_TEST_SECRET, code))

    def test_new_secrets_are_random_and_160_bits(self):
        first, second = mfa.new_secret(), mfa.new_secret()
        self.assertNotEqual(first, second)
        self.assertEqual(len(first), 32)


@override_settings(SGR_MFA_CODIGO_CORREO=False)  # v57: el paso del correo se prueba en test_mfa_correo.py
class MfaCase(PortalTestCase):
    username = "matias.cavieres"

    def setUp(self):
        cache.clear()
        self.user = User.objects.get(username=self.username)

    def password_step(self, username=None, next_url=None):
        path = LOGIN + (f"?next={next_url}" if next_url else "")
        return self.client.post(path, {"username": username or self.username, "password": PASSWORD})

    def logged_in(self):
        return "_auth_user_id" in self.client.session


class WebLoginWithMfaTests(MfaCase):
    def test_the_password_alone_does_not_open_the_session(self):
        response = self.password_step()
        self.assertRedirects(response, STEP, fetch_redirect_response=False)
        self.assertFalse(self.logged_in())
        self.assertEqual(self.client.get(reverse("core:dashboard")).status_code, 302)

    def test_the_first_login_shows_the_qr_and_activates_with_a_valid_code(self):
        self.password_step()
        page = self.client.get(STEP)
        self.assertContains(page, "Activa la verificación en dos pasos")
        self.assertContains(page, "<svg")
        self.assertNotContains(page, "data:image")
        secret = self.client.session["sgr_mfa_clave_nueva"]
        self.assertContains(page, mfa.grouped(secret))
        response = self.client.post(STEP, {"codigo": mfa.code_at(secret)})
        self.assertRedirects(response, reverse("core:dashboard"), fetch_redirect_response=False)
        self.assertTrue(self.logged_in())
        self.assertTrue(mfa.enabled(self.user))
        self.assertEqual(self.user.profile.__class__.objects.get(user=self.user).mfa_secret, secret)
        self.assertTrue(AuditLog.objects.filter(event="Verificación en dos pasos activada", record_id=self.user.pk).exists())

    def test_reloading_the_activation_page_keeps_the_same_qr(self):
        self.password_step()
        self.client.get(STEP)
        first = self.client.session["sgr_mfa_clave_nueva"]
        self.client.get(STEP)
        self.assertEqual(self.client.session["sgr_mfa_clave_nueva"], first)

    def test_an_enrolled_account_asks_only_for_the_code(self):
        enroll_mfa(self.user)
        self.password_step()
        page = self.client.get(STEP)
        self.assertContains(page, "Escribe tu código")
        self.assertNotContains(page, "<svg")
        response = self.client.post(STEP, {"codigo": mfa_code(self.user)})
        self.assertRedirects(response, reverse("core:dashboard"), fetch_redirect_response=False)
        self.assertTrue(self.logged_in())

    def test_a_wrong_code_keeps_the_user_out(self):
        enroll_mfa(self.user)
        self.password_step()
        response = self.client.post(STEP, {"codigo": "000000" if mfa_code(self.user) != "000000" else "111111"})
        self.assertEqual(response.status_code, 400)
        self.assertContains(response, "El código no es correcto", status_code=400)
        self.assertFalse(self.logged_in())

    def test_five_wrong_codes_send_back_to_the_login_and_block_the_account(self):
        enroll_mfa(self.user)
        self.password_step()
        wrong = "000000" if mfa_code(self.user) != "000000" else "111111"
        for _ in range(login_limit.LIMIT - 1):
            self.client.post(STEP, {"codigo": wrong})
        response = self.client.post(STEP, {"codigo": wrong}, follow=True)
        self.assertRedirects(response, LOGIN)
        self.assertContains(response, "demasiados códigos equivocados")
        self.assertTrue(AuditLog.objects.filter(event="Ingreso bloqueado por intentos fallidos", record_id=self.user.pk).exists())
        self.password_step()
        response = self.client.post(STEP, {"codigo": mfa_code(self.user)})
        self.assertRedirects(response, LOGIN, fetch_redirect_response=False)
        self.assertFalse(self.logged_in())

    def test_the_pending_login_expires(self):
        enroll_mfa(self.user)
        self.password_step()
        later = time.time() + 6 * 60
        with mock.patch("core.views_mfa.time.time", return_value=later):
            response = self.client.post(STEP, {"codigo": mfa_code(self.user)})
        self.assertRedirects(response, LOGIN, fetch_redirect_response=False)
        self.assertFalse(self.logged_in())

    def test_the_code_page_without_a_password_goes_back_to_the_login(self):
        self.assertRedirects(self.client.get(STEP), LOGIN, fetch_redirect_response=False)

    def test_cancel_forgets_the_pending_account(self):
        self.password_step()
        self.assertRedirects(self.client.post(STEP, {"accion": "cancelar"}), LOGIN, fetch_redirect_response=False)
        self.assertNotIn("sgr_mfa_pendiente", self.client.session)

    def test_the_address_the_user_wanted_is_kept(self):
        enroll_mfa(self.user)
        target = reverse("core:atencion")
        self.password_step(next_url=target)
        response = self.client.post(STEP, {"codigo": mfa_code(self.user)})
        self.assertRedirects(response, target, fetch_redirect_response=False)

    @override_settings(SGR_MFA_OBLIGATORIO=False)
    def test_when_it_is_not_mandatory_an_account_without_it_enters_directly(self):
        response = self.password_step()
        self.assertRedirects(response, reverse("core:dashboard"), fetch_redirect_response=False)
        self.assertTrue(self.logged_in())

    @override_settings(SGR_MFA_OBLIGATORIO=False)
    def test_when_it_is_not_mandatory_an_account_that_activated_it_still_needs_the_code(self):
        enroll_mfa(self.user)
        self.assertRedirects(self.password_step(), STEP, fetch_redirect_response=False)


class ClientMfaTests(MfaCase):
    username = "cliente1"

    def test_a_client_enters_without_it_until_they_activate_it(self):
        self.assertFalse(mfa.required(self.user))
        response = self.password_step()
        self.assertRedirects(response, reverse("core:portal_home"), fetch_redirect_response=False)

    def test_a_client_with_it_active_is_asked_for_the_code_and_lands_on_the_portal(self):
        enroll_mfa(self.user)
        self.assertRedirects(self.password_step(), STEP, fetch_redirect_response=False)
        response = self.client.post(STEP, {"codigo": mfa_code(self.user)})
        self.assertRedirects(response, reverse("core:portal_home"), fetch_redirect_response=False)

    def test_a_client_can_deactivate_it_with_a_valid_code(self):
        enroll_mfa(self.user)
        self.client.force_login(self.user)
        response = self.client.post(MANAGE, {"accion": "desactivar", "codigo_actual": mfa_code(self.user)})
        self.assertRedirects(response, reverse("core:profile"), fetch_redirect_response=False)
        self.assertFalse(mfa.enabled(self.user))
        self.assertTrue(AuditLog.objects.filter(event="Verificación en dos pasos desactivada", record_id=self.user.pk).exists())


class ProfileMfaTests(MfaCase):
    def test_the_profile_shows_the_state(self):
        self.client.force_login(self.user)
        self.assertContains(self.client.get(reverse("core:profile")), "Verificación en dos pasos")

    def test_changing_the_phone_needs_the_current_code(self):
        enroll_mfa(self.user)
        self.client.force_login(self.user)
        refused = self.client.post(MANAGE, {"accion": "configurar", "codigo_actual": "12"})
        self.assertEqual(refused.status_code, 400)
        page = self.client.post(MANAGE, {"accion": "configurar", "codigo_actual": mfa_code(self.user)})
        self.assertContains(page, "<svg")
        new_secret = self.client.session["sgr_mfa_clave_perfil"]
        self.assertNotEqual(new_secret, MFA_TEST_SECRET)
        response = self.client.post(MANAGE, {"accion": "confirmar", "codigo": mfa.code_at(new_secret)})
        self.assertContains(response, "Tus códigos de respaldo")  # v56: al confirmar se muestran los códigos nuevos
        self.user.profile.refresh_from_db()
        self.assertEqual(self.user.profile.mfa_secret, new_secret)
        self.assertTrue(AuditLog.objects.filter(event="Verificación en dos pasos cambiada", record_id=self.user.pk).exists())

    def test_an_internal_account_cannot_deactivate_it(self):
        enroll_mfa(self.user)
        self.client.force_login(self.user)
        self.assertNotContains(self.client.get(MANAGE), 'value="desactivar"')
        self.client.post(MANAGE, {"accion": "desactivar", "codigo_actual": mfa_code(self.user)})
        self.assertTrue(mfa.enabled(self.user))


class ApiMfaTests(MfaCase):
    def api(self, **extra):
        return self.client.post(
            "/api/v1/sesion/", json.dumps({"usuario": self.username, "clave": PASSWORD, **extra}), content_type="application/json"
        )

    def test_an_account_that_has_not_activated_it_is_sent_to_the_web(self):
        response = self.api()
        self.assertEqual(response.status_code, 403)
        self.assertTrue(response.json()["requiere_activacion"])

    def test_without_the_code_the_app_is_asked_for_it(self):
        enroll_mfa(self.user)
        response = self.api()
        self.assertEqual(response.status_code, 401)
        self.assertTrue(response.json()["requiere_codigo"])
        self.assertNotIn("token", response.json())

    def test_a_wrong_code_gives_no_token_and_the_right_one_does(self):
        enroll_mfa(self.user)
        wrong = "000000" if mfa_code(self.user) != "000000" else "111111"
        self.assertEqual(self.api(codigo=wrong).status_code, 401)
        response = self.api(codigo=mfa_code(self.user))
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["token"])


class ResetMfaTests(MfaCase):
    def test_the_command_resets_it_and_leaves_it_in_the_audit(self):
        enroll_mfa(self.user)
        out = StringIO()
        call_command("restablecer_verificacion", self.username, "--por", "admin", stdout=out)
        self.assertFalse(mfa.enabled(self.user))
        self.assertIn("Listo", out.getvalue())
        log = AuditLog.objects.get(event="Verificación en dos pasos restablecida", record_id=self.user.pk)
        self.assertEqual(log.user.username, "admin")

    def test_the_django_admin_never_shows_the_secret(self):
        enroll_mfa(self.user)
        self.client.force_login(User.objects.get(username="admin"))
        page = self.client.get(reverse("admin:accounts_userprofile_change", args=[self.user.profile.pk]))
        self.assertEqual(page.status_code, 200)
        self.assertNotContains(page, MFA_TEST_SECRET)

    def test_the_django_admin_action_resets_it(self):
        enroll_mfa(self.user)
        self.client.force_login(User.objects.get(username="admin"))
        self.client.post(
            reverse("admin:accounts_userprofile_changelist"),
            {"action": "reset_mfa", "_selected_action": [self.user.profile.pk]},
        )
        self.assertFalse(mfa.enabled(self.user))


class BackupCodesTests(MfaCase):
    def setUp(self):
        super().setUp()
        enroll_mfa(self.user)

    def first_code(self):
        return mfa.backup_codes(self.user)[0][0]

    def test_there_are_ten_different_codes_that_are_not_stored_in_the_database(self):
        codes = [code for code, _ in mfa.backup_codes(self.user)]
        self.assertEqual(len(set(codes)), 10)
        profile = mfa.profile_of(self.user)
        self.assertNotIn(codes[0].replace("-", ""), profile.mfa_secret)

    def test_a_backup_code_lets_you_in_once(self):
        code = self.first_code()
        self.password_step()
        response = self.client.post(STEP, {"codigo": code.lower()}, follow=True)
        self.assertTrue(self.logged_in())
        self.assertContains(response, "te quedan 9")
        self.client.logout()
        self.password_step()
        response = self.client.post(STEP, {"codigo": code})
        self.assertEqual(response.status_code, 400)
        self.assertFalse(self.logged_in())
        self.assertTrue(AuditLog.objects.filter(event=mfa.BACKUP_USED).exists())

    def test_renewing_invalidates_the_old_codes(self):
        old = self.first_code()
        mfa.renew_backup(self.user)
        self.assertNotEqual(self.first_code(), old)
        self.assertFalse(mfa.use_backup(self.user, old))
        self.assertTrue(mfa.use_backup(self.user, self.first_code()))

    def test_a_new_app_means_new_codes(self):
        old = self.first_code()
        mfa.activate(self.user, mfa.new_secret())
        self.assertFalse(mfa.use_backup(self.user, old))

    def test_seeing_them_in_the_profile_needs_the_current_code_of_the_app(self):
        self.client.force_login(self.user)
        response = self.client.post(MANAGE, {"accion": "codigos", "codigo_actual": "000000" if mfa_code(self.user) != "000000" else "111111"})
        self.assertNotContains(response, self.first_code(), status_code=400)
        response = self.client.post(MANAGE, {"accion": "codigos", "codigo_actual": mfa_code(self.user)})
        self.assertContains(response, self.first_code())

    def test_renewing_from_the_profile_shows_the_new_ones(self):
        old = self.first_code()
        self.client.force_login(self.user)
        response = self.client.post(MANAGE, {"accion": "renovar", "codigo_actual": mfa_code(self.user)})
        self.assertNotContains(response, old)
        self.assertContains(response, self.first_code())

    def test_the_mobile_app_also_accepts_a_backup_code(self):
        response = self.client.post(
            "/api/v1/sesion/",
            json.dumps({"usuario": self.username, "clave": PASSWORD, "codigo": self.first_code()}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(mfa.backup_left(self.user), 9)

    def test_configuring_the_app_shows_the_codes_right_away(self):
        self.client.force_login(self.user)
        self.client.post(MANAGE, {"accion": "configurar", "codigo_actual": mfa_code(self.user)})
        secret = self.client.session["sgr_mfa_clave_perfil"]
        response = self.client.post(MANAGE, {"accion": "confirmar", "codigo": mfa.code_at(secret)})
        self.assertContains(response, "Tus códigos de respaldo")
        self.assertContains(response, self.first_code())
