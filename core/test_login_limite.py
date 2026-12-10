"""Versión 55 (OWASP A07): límite de intentos fallidos en el ingreso web, igual que en la app móvil."""
from django.contrib.auth.models import User
from django.core.cache import cache
from django.urls import reverse

from core import login_limit
from core.models import AuditLog
from core.testing import PASSWORD, PortalTestCase, enroll_mfa, mfa_code

LOGIN = reverse("core:login")


class WebLoginLimitTests(PortalTestCase):
    """Cinco claves equivocadas seguidas bloquean la cuenta 15 minutos desde esa dirección."""

    def setUp(self):
        cache.clear()

    def tearDown(self):
        cache.clear()

    def intentar(self, clave, usuario="consulta1"):
        return self.client.post(LOGIN, {"username": usuario, "password": clave})

    def test_after_five_failures_even_the_right_password_is_refused(self):
        for _ in range(login_limit.LIMIT):
            self.assertEqual(self.intentar("otra-clave").status_code, 200)
        response = self.intentar(PASSWORD)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "demasiados intentos fallidos")
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_the_lock_is_left_in_the_audit_of_the_account(self):
        for _ in range(login_limit.LIMIT):
            self.intentar("otra-clave")
        user = User.objects.get(username="consulta1")
        self.assertTrue(AuditLog.objects.filter(event="Ingreso bloqueado por intentos fallidos", record_id=user.pk).exists())

    def test_a_right_login_resets_the_counter(self):
        for _ in range(login_limit.LIMIT - 1):
            self.intentar("otra-clave")
        self.assertEqual(self.intentar(PASSWORD).status_code, 302)
        self.client.logout()
        for _ in range(login_limit.LIMIT - 1):
            self.intentar("otra-clave")
        self.assertEqual(self.intentar(PASSWORD).status_code, 302)

    def test_another_account_is_not_affected(self):
        for _ in range(login_limit.LIMIT):
            self.intentar("otra-clave")
        self.assertEqual(self.intentar(PASSWORD, usuario="jefatura1").status_code, 302)

    def test_the_web_and_the_app_count_separately(self):
        for _ in range(login_limit.LIMIT):
            self.intentar("otra-clave", usuario="matias.cavieres")
        user = User.objects.get(username="matias.cavieres")
        enroll_mfa(user)
        response = self.client.post(
            "/api/v1/sesion/", {"usuario": "matias.cavieres", "clave": PASSWORD, "codigo": mfa_code(user)}
        )
        self.assertEqual(response.status_code, 200)
