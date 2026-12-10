"""Versión 55: API de la app móvil. El Funcionario inicia sesión, ve sus compromisos y sube evidencias desde el celular;
la aprobación sigue en la web («Validar evidencias»)."""
import io
import json

from django.contrib.auth.models import User
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from PIL import Image

from core import api
from core.models import AuditLog
from core.testing import PASSWORD, PortalTestCase, enroll_mfa, mfa_code
from evidence.models import Evidence, Validation
from operations.models import Activity, Commitment

LOGIN = "/api/v1/sesion/"
LIST = "/api/v1/compromisos/"


def jpeg():
    data = io.BytesIO()
    Image.new("RGB", (80, 60), (40, 120, 60)).save(data, "JPEG")
    return SimpleUploadedFile("foto-visita.jpg", data.getvalue(), content_type="image/jpeg")


class ApiCase(PortalTestCase):
    """Matías Cavieres (Funcionario, Delegación Norte) queda a cargo de un compromiso con su atención."""

    username = "matias.cavieres"

    def setUp(self):
        cache.clear()
        self.user = User.objects.get(username=self.username)
        self.officer = self.user.profile.officer
        delegation = self.officer.delegation
        self.commitment = Commitment.objects.filter(
            delegation=delegation, origin_activity__isnull=False, deleted_at__isnull=True
        ).first()
        if self.commitment is None:  # la base de prueba no siempre une un compromiso con su atención: se une uno
            self.commitment = Commitment.objects.filter(delegation=delegation, deleted_at__isnull=True).first()
            activity = Activity.objects.filter(delegation=delegation, commitment__isnull=True, deleted_at__isnull=True).first()
            Activity.objects.filter(pk=activity.pk).update(commitment=self.commitment)
        Commitment.objects.filter(pk=self.commitment.pk).update(responsible_officer=self.officer)
        self.commitment.refresh_from_db()
        self.activity = Activity.objects.get(commitment=self.commitment)
        enroll_mfa(self.user)  # v56: la cuenta ya activó su verificación en dos pasos

    def login(self, username=None, password=PASSWORD):
        from core import mfa

        data = {"usuario": username or self.username, "clave": password}
        account = User.objects.filter(username=data["usuario"]).first()
        if account is not None and mfa.enabled(account):
            data["codigo"] = mfa_code(account)
        return self.client.post(LOGIN, json.dumps(data), content_type="application/json")

    def token(self):
        return self.login().json()["token"]

    def auth(self, token=None):
        return {"HTTP_AUTHORIZATION": f"Bearer {token or self.token()}"}

    def upload(self, file, commitment=None, token=None):
        pk = (commitment or self.commitment).pk
        return self.client.post(f"{LIST}{pk}/evidencias/", {"archivo": file}, **self.auth(token))


class ApiLoginTests(ApiCase):
    """Iniciar sesión en la app."""

    def test_a_field_officer_gets_a_token_and_their_data(self):
        response = self.login()
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertTrue(body["token"])
        self.assertEqual(body["persona"]["nombre"], self.officer.name)
        self.assertEqual(body["persona"]["delegacion"], self.officer.delegation.name)
        self.assertTrue(AuditLog.objects.filter(event="Inicio de sesión en la app móvil", record_id=self.user.pk).exists())

    def test_a_wrong_password_and_an_unknown_user_answer_the_same(self):
        wrong = self.login(password="otra-clave")
        unknown = self.login(username="nadie.existe")
        self.assertEqual((wrong.status_code, unknown.status_code), (401, 401))
        self.assertEqual(wrong.json(), unknown.json())

    def test_five_failed_attempts_block_for_a_while(self):
        for _ in range(api.LOGIN_LIMIT):
            self.login(password="otra-clave")
        blocked = self.login()
        self.assertEqual(blocked.status_code, 429)
        self.assertNotIn("token", blocked.json())

    def test_a_reader_cannot_use_the_app(self):
        response = self.login(username="consulta1")
        self.assertEqual(response.status_code, 403)
        self.assertNotIn("token", response.json())

    def test_only_post_is_accepted(self):
        self.assertEqual(self.client.get(LOGIN).status_code, 405)


class ApiTokenTests(ApiCase):
    """El token: firmado, con vencimiento y atado a la clave."""

    def test_without_a_token_or_with_a_forged_one_it_is_401(self):
        self.assertEqual(self.client.get(LIST).status_code, 401)
        self.assertEqual(self.client.get(LIST, HTTP_AUTHORIZATION="Bearer inventado").status_code, 401)

    def test_changing_the_password_invalidates_the_token(self):
        token = self.token()
        self.user.set_password("Otra-Clave-2026!")
        self.user.save()
        self.assertEqual(self.client.get(LIST, **self.auth(token)).status_code, 401)

    def test_a_deactivated_account_loses_access(self):
        token = self.token()
        User.objects.filter(pk=self.user.pk).update(is_active=False)
        self.assertEqual(self.client.get(LIST, **self.auth(token)).status_code, 401)

    def test_the_token_expires(self):
        token = self.token()
        with override_settings(API_TOKEN_HOURS=0):
            self.assertEqual(self.client.get(LIST, **self.auth(token)).status_code, 401)

    def test_the_session_cookie_is_not_used(self):
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(LIST).status_code, 401)


class ApiCommitmentTests(ApiCase):
    """Los compromisos que ve la app."""

    def test_only_own_commitments_are_listed(self):
        body = self.client.get(LIST, **self.auth()).json()
        ids = {item["id"] for item in body["compromisos"]}
        self.assertIn(self.commitment.pk, ids)
        own = set(Commitment.objects.filter(responsible_officer=self.officer, deleted_at__isnull=True).values_list("pk", flat=True))
        self.assertEqual(ids, own)

    def test_the_detail_shows_its_attention_and_evidence(self):
        Evidence.objects.create(activity=self.activity, author_officer=self.officer, file_link="evidencias/x.pdf")
        detail = self.client.get(f"{LIST}{self.commitment.pk}/", **self.auth()).json()["compromiso"]
        self.assertEqual(detail["atencion"]["id"], self.activity.pk)
        self.assertTrue(detail["puede_subir"])
        self.assertEqual(detail["evidencias"][0]["estado"], Evidence.ReviewStatus.PENDING)

    def test_a_commitment_of_someone_else_is_404(self):
        other = Commitment.objects.exclude(responsible_officer=self.officer).filter(deleted_at__isnull=True).first()
        self.assertEqual(self.client.get(f"{LIST}{other.pk}/", **self.auth()).status_code, 404)
        self.assertEqual(self.upload(jpeg(), commitment=other).status_code, 404)


class ApiEvidenceUploadTests(ApiCase):
    """Subir una evidencia desde el celular y verla aprobada después de la revisión en la web."""

    def test_a_photo_becomes_a_pending_evidence_with_its_code_and_audit(self):
        response = self.upload(jpeg())
        self.assertEqual(response.status_code, 201)
        body = response.json()["evidencia"]
        evidence = Evidence.objects.get(unique_code=body["codigo"])
        self.assertEqual(evidence.activity, self.activity)
        self.assertEqual(evidence.author_officer, self.officer)
        self.assertEqual(evidence.review_status, Evidence.ReviewStatus.PENDING)
        self.assertTrue(evidence.unique_code.startswith("EVD-"))
        self.assertIn("foto-visita.jpg", evidence.metadata)
        self.assertTrue(AuditLog.objects.filter(event="Registro creado", affected_entity="Evidence", record_id=evidence.pk).exists())

    def test_a_file_that_is_not_what_it_says_is_refused(self):
        fake = SimpleUploadedFile("foto.jpg", b"esto no es una imagen", content_type="image/jpeg")
        response = self.upload(fake)
        self.assertEqual(response.status_code, 400)
        self.assertIn("error", response.json())
        self.assertFalse(Evidence.objects.filter(activity=self.activity, metadata__contains="foto.jpg").exists())

    def test_without_a_file_it_says_so(self):
        response = self.client.post(f"{LIST}{self.commitment.pk}/evidencias/", {}, **self.auth())
        self.assertEqual(response.status_code, 400)

    def test_a_commitment_without_attention_cannot_receive_evidence(self):
        bare = Commitment.objects.filter(origin_activity__isnull=True, delegation=self.officer.delegation).first()
        if bare is None:
            self.skipTest("La base de prueba no tiene un compromiso sin atención")
        Commitment.objects.filter(pk=bare.pk).update(responsible_officer=self.officer)
        self.assertEqual(self.upload(jpeg(), commitment=bare).status_code, 409)

    def test_the_app_sees_the_approval_made_on_the_web(self):
        code = self.upload(jpeg()).json()["evidencia"]["codigo"]
        evidence = Evidence.objects.get(unique_code=code)
        Validation.objects.create(
            evidence=evidence, decision=Validation.Decision.APPROVED, notes="Foto clara de la visita.", reviewer_officer=self.officer
        )
        Evidence.objects.filter(pk=evidence.pk).update(review_status=Evidence.ReviewStatus.APPROVED)
        detail = self.client.get(f"{LIST}{self.commitment.pk}/", **self.auth()).json()["compromiso"]
        shown = next(e for e in detail["evidencias"] if e["codigo"] == code)
        self.assertEqual(shown["estado_texto"], "Aprobada")
        self.assertEqual(shown["observacion"], "Foto clara de la visita.")
