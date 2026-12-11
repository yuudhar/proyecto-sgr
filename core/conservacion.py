"""RNF-009 (v56): política de conservación de los datos personales (Ley 19.628).

Los datos se guardan solo mientras sirven para lo que se recogieron. Este módulo revisa qué datos ya cumplieron su plazo
y, solo si se pide, actúa sobre lo que la política permite tocar. Todo lo que hace es reversible o técnico:

- Sesiones vencidas: se borran (son técnicas; Django ya no las acepta).
- Beneficiarios sin atenciones en los últimos SGR_CONSERVAR_BENEFICIARIOS_ANIOS años y sin cargo vigente en una
  organización: se archivan (deleted_at), igual que con el botón Archivar. Su historial no se toca y se pueden restaurar.
  Con el plazo en 0 (lo que viene por omisión) no se archiva nadie: la decisión es de la municipalidad.

Lo demás solo se informa y nunca se modifica desde aquí. Las atenciones, evidencias y validaciones son registros
municipales y además alimentan los indicadores de períodos cerrados. El registro de auditoría es la evidencia de
quién hizo qué (ISO/IEC 27001, control 8.15).

    python manage.py conservar_datos              # solo informa
    python manage.py conservar_datos --aplicar    # borra sesiones vencidas y archiva lo que el plazo permite
"""
from dataclasses import dataclass, field
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.sessions.models import Session
from django.db import transaction
from django.db.models import Exists, OuterRef, Q
from django.utils import timezone

from core.audit import log_event

EVENTO = "Registro archivado"
MOTIVO = "conservación de datos (RNF-009)"


@dataclass
class Linea:
    dato: str
    cantidad: int | None  # None: no aplica contar
    plazo: str
    accion: str  # qué hace --aplicar con estos registros
    hechos: int = 0
    detalle: list = field(default_factory=list)


def anios_beneficiarios():
    return max(0, int(getattr(settings, "SGR_CONSERVAR_BENEFICIARIOS_ANIOS", 0) or 0))


def corte(anios, hoy=None):
    hoy = hoy or timezone.localdate()
    try:
        return hoy.replace(year=hoy.year - anios)
    except ValueError:  # 29 de febrero
        return hoy.replace(year=hoy.year - anios, day=28)


def beneficiarios_inactivos(anios, hoy=None):
    """Beneficiarios vigentes cuya última atención (vigente o archivada) es anterior al corte, o que nunca tuvieron una
    y se crearon antes del corte, y que no son directivos vigentes de ninguna organización."""
    from operations.models import Activity
    from organization.models import Beneficiary, OrganizationLeader

    limite = corte(anios, hoy)
    directivos = OrganizationLeader.objects.filter(deleted_at__isnull=True, beneficiary__isnull=False)
    # Con subconsultas y no con un máximo agrupado más el filtro por fecha de creación: MariaDB rechaza esa mezcla
    # («Unknown column ... created_at in 'HAVING'»), aunque SQLite la acepta.
    atenciones = Activity.objects.filter(beneficiary=OuterRef("pk"))
    return (
        Beneficiary.objects.filter(deleted_at__isnull=True)
        .filter(~Exists(atenciones.filter(date__gte=limite)))
        .filter(Exists(atenciones) | Q(created_at__date__lt=limite))
        .exclude(pk__in=directivos.values("beneficiary_id"))
        .order_by("pk")
    )


def _responsable(user):
    if user is not None and getattr(user, "pk", None):
        return user
    return get_user_model().objects.filter(is_superuser=True, is_active=True).order_by("pk").first()


def revisar(aplicar=False, user=None, hoy=None):
    """Devuelve una Linea por cada tipo de dato. Con aplicar=True además actúa sobre los que la política permite."""
    from core.models import AuditLog
    from evidence.models import Evidence
    from operations.models import Activity
    from organization.models import Beneficiary

    lineas = []
    ahora = timezone.now()

    sesiones = Session.objects.filter(expire_date__lt=ahora)
    linea = Linea("Sesiones vencidas", sesiones.count(), "al vencer", "se borran")
    if aplicar:
        linea.hechos = sesiones.delete()[0]
    lineas.append(linea)

    anios = anios_beneficiarios()
    if anios:
        candidatos = list(beneficiarios_inactivos(anios, hoy))
        linea = Linea("Beneficiarios sin atenciones", len(candidatos), f"{anios} años sin atenciones", "se archivan")
        linea.detalle = [str(b) for b in candidatos[:20]]
        if aplicar and candidatos:
            responsable = _responsable(user)
            if responsable is None:
                raise ValueError("No hay un Super Usuario activo para quedar como responsable en la auditoría.")
            with transaction.atomic():
                for beneficiario in candidatos:
                    Beneficiary.objects.filter(pk=beneficiario.pk, deleted_at__isnull=True).update(deleted_at=ahora)
                    log_event(responsable, EVENTO, beneficiario, previous="deleted_at=None",
                              new=f"deleted_at={ahora.isoformat()}; {MOTIVO}")
            linea.hechos = len(candidatos)
    else:
        total = Beneficiary.objects.filter(deleted_at__isnull=True).count()
        linea = Linea("Beneficiarios", total, "sin plazo (SGR_CONSERVAR_BENEFICIARIOS_ANIOS=0)", "nada")
    lineas.append(linea)

    for nombre, modelo in (("Atenciones archivadas", Activity), ("Evidencias archivadas", Evidence),
                           ("Beneficiarios archivados", Beneficiary)):
        lineas.append(Linea(nombre, modelo.objects.filter(deleted_at__isnull=False).count(),
                            "registro municipal", "nada (solo se informa)"))

    primera = AuditLog.objects.order_by("date").values_list("date", flat=True).first()
    linea = Linea("Registro de auditoría", AuditLog.objects.count(), "se conserva completo", "nada (solo se informa)")
    if primera:
        linea.detalle = [f"desde el {timezone.localtime(primera):%d-%m-%Y}"]
    lineas.append(linea)

    lineas.append(Linea("Respaldos", None, f"{settings.BACKUP_KEEP_DAYS} días", "los borra «respaldar» al vencer"))
    return lineas

