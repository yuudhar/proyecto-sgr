"""Versión 56: novedades para el aviso dentro de la app (revisiones de evidencias y compromisos nuevos)."""
from datetime import timedelta

from django.utils import timezone

from core.test_api_movil import ApiCase
from evidence.models import Evidence, Validation
from operations.models import Commitment
from organization.models import Officer

NEWS = "/api/v1/novedades/"


class ApiNewsTests(ApiCase):
    def setUp(self):
        super().setUp()
        self.reviewer = Officer.objects.filter(delegation=self.officer.delegation).exclude(pk=self.officer.pk).first()
        self.evidence = Evidence.objects.create(activity=self.activity, author_officer=self.officer, file_link="evidencias/n.pdf")

    def review(self, evidence=None, decision=Validation.Decision.APPROVED, notes=""):
        return Validation.objects.create(
            evidence=evidence or self.evidence, reviewer_officer=self.reviewer, decision=decision, notes=notes, result="r"
        )

    def news(self, since=None, token=None):
        query = {"desde": since.isoformat()} if since else {}
        return self.client.get(NEWS, query, **self.auth(token))

    def test_a_review_of_my_evidence_is_news_with_its_commitment(self):
        since = timezone.now() - timedelta(minutes=1)
        self.review(decision=Validation.Decision.REJECTED, notes="La foto no se ve")
        body = self.news(since).json()
        first = body["novedades"][0]
        self.assertEqual(first["tipo"], "evidencia")
        self.assertIn("quedó rechazada", first["texto"])
        self.assertEqual(first["detalle"], "La foto no se ve")
        self.assertEqual(first["compromiso"], self.commitment.pk)

    def test_what_happened_before_since_is_not_repeated(self):
        self.review()
        body = self.news(timezone.now() + timedelta(seconds=1)).json()
        self.assertEqual(body["novedades"], [])
        self.assertIn("ahora", body)

    def test_a_new_commitment_assigned_to_me_is_news(self):
        since = timezone.now() - timedelta(minutes=1)
        other = Commitment.objects.exclude(pk=self.commitment.pk).filter(delegation=self.officer.delegation).first()
        Commitment.objects.filter(pk=other.pk).update(responsible_officer=self.officer, created_at=timezone.now())
        texts = [item["texto"] for item in self.news(since).json()["novedades"]]
        self.assertTrue(any("Nuevo compromiso a tu cargo" in text and other.requester in text for text in texts))

    def test_reviews_of_evidence_of_someone_else_are_not_shown(self):
        since = timezone.now() - timedelta(minutes=1)
        theirs = Evidence.objects.create(activity=self.activity, author_officer=self.reviewer, file_link="evidencias/o.pdf")
        self.review(evidence=theirs)
        kinds = [item["tipo"] for item in self.news(since).json()["novedades"]]
        self.assertNotIn("evidencia", kinds)

    def test_it_counts_the_overdue_and_due_soon_commitments(self):
        today = timezone.localdate()
        Commitment.objects.filter(pk=self.commitment.pk).update(due_date=today - timedelta(days=2), status=Commitment.Status.PENDING)
        body = self.news().json()
        self.assertGreaterEqual(body["vencidos"], 1)
        self.assertIn("por_vencer", body)

    def test_without_token_it_is_refused(self):
        self.assertEqual(self.client.get(NEWS).status_code, 401)

    def test_a_very_old_or_wrong_since_is_limited(self):
        self.assertEqual(self.client.get(NEWS, {"desde": "no-es-fecha"}, **self.auth()).status_code, 200)
        self.assertEqual(self.client.get(NEWS, {"desde": "2000-01-01T00:00:00"}, **self.auth()).status_code, 200)
