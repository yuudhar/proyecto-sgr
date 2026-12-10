"""Versión 56, RNF-009: política de conservación de los datos (comando conservar_datos)."""
from datetime import timedelta
from io import StringIO

from django.contrib.auth.models import User
from django.contrib.sessions.models import Session
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import override_settings
from django.utils import timezone

from core import conservacion
from core.models import AuditLog
from core.testing import PortalTestCase
from operations.models import Activity
from organization.models import Beneficiary, OrganizationLeader
from planning.models import Indicator

DOS_ANIOS = override_settings(SGR_CONSERVAR_BENEFICIARIOS_ANIOS=2)


class RetentionPolicyTests(PortalTestCase):
    def setUp(self):
        self.admin = User.objects.filter(is_superuser=True).order_by("pk").first()
        hoy = timezone.localdate()
        hace_3 = timezone.now() - timedelta(days=3 * 366)
        self.antiguo = Beneficiary.objects.create(rut="77777771-7", name="Persona Sin Atenciones Hace Años")
        self.reciente = Beneficiary.objects.create(rut="77777772-5", name="Persona Recién Registrada")
        self.atendido = Beneficiary.objects.create(rut="77777773-3", name="Persona Atendida Hace Poco")
        self.directivo = Beneficiary.objects.create(rut="77777774-1", name="Persona Directiva")
        Beneficiary.objects.filter(pk__in=[self.antiguo.pk, self.atendido.pk, self.directivo.pk]).update(created_at=hace_3)
        actividad = Activity.objects.filter(deleted_at__isnull=True).first()
        Activity.objects.filter(pk=actividad.pk).update(beneficiary=self.atendido, date=hoy - timedelta(days=30))
        lider = OrganizationLeader.objects.filter(deleted_at__isnull=True).first()
        OrganizationLeader.objects.filter(pk=lider.pk).update(beneficiary=self.directivo)

    def salida(self, *args):
        out = StringIO()
        call_command("conservar_datos", *args, stdout=out)
        return out.getvalue()

    def test_without_a_term_nothing_is_archived_even_with_apply(self):
        self.salida("--aplicar")
        self.assertIsNone(Beneficiary.objects.get(pk=self.antiguo.pk).deleted_at)

    @DOS_ANIOS
    def test_only_beneficiaries_without_recent_activities_or_leadership_are_candidates(self):
        candidatos = set(conservacion.beneficiarios_inactivos(2).values_list("pk", flat=True))
        self.assertIn(self.antiguo.pk, candidatos)
        self.assertNotIn(self.reciente.pk, candidatos)
        self.assertNotIn(self.atendido.pk, candidatos)
        self.assertNotIn(self.directivo.pk, candidatos)

    @DOS_ANIOS
    def test_without_apply_it_only_reports(self):
        texto = self.salida()
        self.assertIn("Beneficiarios sin atenciones", texto)
        self.assertIn("Solo se informó", texto)
        self.assertIsNone(Beneficiary.objects.get(pk=self.antiguo.pk).deleted_at)

    @DOS_ANIOS
    def test_apply_archives_with_an_audit_row_and_can_be_restored(self):
        self.salida("--aplicar", "--por", self.admin.username)
        antiguo = Beneficiary.objects.get(pk=self.antiguo.pk)
        self.assertIsNotNone(antiguo.deleted_at)
        self.assertIsNone(Beneficiary.objects.get(pk=self.directivo.pk).deleted_at)
        fila = AuditLog.objects.get(affected_entity="Beneficiary", record_id=antiguo.pk, event=conservacion.EVENTO)
        self.assertEqual(fila.user, self.admin)
        self.assertIn(conservacion.MOTIVO, fila.new_value)
        self.assertEqual((antiguo.name, antiguo.rut), ("Persona Sin Atenciones Hace Años", "77777771-7"))

    @DOS_ANIOS
    def test_indicators_and_municipal_records_do_not_change(self):
        antes = list(Indicator.objects.order_by("pk").values_list("pk", "progress", "compliance", "weighting", "status_light"))
        self.assertTrue(antes, "la base de prueba debía traer indicadores calculados")
        actividades = Activity.objects.filter(deleted_at__isnull=True).count()
        auditoria = AuditLog.objects.exclude(event=conservacion.EVENTO).count()
        self.salida("--aplicar")
        self.assertEqual(antes, list(Indicator.objects.order_by("pk").values_list("pk", "progress", "compliance", "weighting", "status_light")))
        self.assertEqual(actividades, Activity.objects.filter(deleted_at__isnull=True).count())
        self.assertEqual(auditoria, AuditLog.objects.exclude(event=conservacion.EVENTO).count())

    def test_expired_sessions_are_deleted_only_with_apply(self):
        Session.objects.create(session_key="vencida" + "x" * 25, session_data="", expire_date=timezone.now() - timedelta(days=1))
        Session.objects.create(session_key="vigente" + "x" * 25, session_data="", expire_date=timezone.now() + timedelta(days=1))
        self.salida()
        self.assertEqual(Session.objects.count(), 2)
        self.salida("--aplicar")
        self.assertEqual(list(Session.objects.values_list("session_key", flat=True)), ["vigente" + "x" * 25])

    def test_an_unknown_account_is_refused(self):
        with self.assertRaises(CommandError):
            self.salida("--aplicar", "--por", "no-existe")
