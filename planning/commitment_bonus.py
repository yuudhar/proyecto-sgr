"""RF-020 (v56): los compromisos cumplidos a tiempo suman al resultado de cada funcionario.

Regla (configurable, apagada mientras la clienta no fije el peso):

* Cuentan los compromisos de los que el funcionario es **responsable**, con fecha comprometida dentro del período y
  que ya vencieron o ya están realizados (uno que todavía está en plazo no se cuenta: no hay nada que exigir aún).
* **A tiempo** es «Realizado» en la fecha comprometida o antes, según el historial de estados (RF-018).
* La bonificación es `SGR_PESO_COMPROMISOS × a tiempo ÷ contados`: con peso 10, quien cumple a tiempo 8 de 10
  compromisos suma 8 puntos porcentuales; quien cumple todos, 10.

Se guarda como un **ajuste** (tabla Ajuste, la misma de las felicitaciones y los reclamos, RF-046), uno por
funcionario y período, con el detalle en el motivo. Así aparece donde ya se suman los ajustes, sin tablas nuevas.
Con `SGR_PESO_COMPROMISOS=0` (el valor por defecto) no se crea ningún ajuste y los que hubiera se archivan.
"""
from decimal import ROUND_HALF_UP, Decimal

from django.conf import settings
from django.contrib.auth import get_user_model
from django.utils import timezone

from operations.models import Commitment

from .models import Adjustment, Period

REASON_PREFIX = "Compromisos cumplidos a tiempo"
CENTS = Decimal("0.01")


def weight():
    try:
        value = Decimal(str(getattr(settings, "SGR_PESO_COMPROMISOS", 0) or 0))
    except ArithmeticError:
        return Decimal(0)
    return max(Decimal(0), min(value, Decimal(100)))


def enabled():
    return weight() > 0


def period_for(day):
    from . import periods

    return periods.containing(day)


def counted(officer_id, period, today=None):
    """Compromisos del funcionario que cuentan en el período y cuántos se realizaron a tiempo."""
    from core.commitments import fulfilled_dates, realized_on

    today = today or timezone.localdate()
    rows = list(
        Commitment.objects.filter(
            responsible_officer_id=officer_id,
            deleted_at__isnull=True,
            due_date__range=(period.start_date, period.end_date),
        )
    )
    rows = [c for c in rows if c.status == Commitment.Status.FULFILLED or c.due_date < today]
    dates = fulfilled_dates([c.pk for c in rows])
    on_time = sum(
        1 for c in rows if c.status == Commitment.Status.FULFILLED and realized_on(c, dates) <= c.due_date
    )
    return on_time, len(rows)


def bonus_for(on_time, total):
    if not total:
        return Decimal(0)
    return (weight() * on_time / total).quantize(CENTS, rounding=ROUND_HALF_UP)


def _existing(officer_id, period_id):
    return Adjustment.objects.filter(
        officer_id=officer_id, period_id=period_id, reason__startswith=REASON_PREFIX, deleted_at__isnull=True
    ).order_by("pk")


def _responsible(user):
    if user is not None and getattr(user, "pk", None):
        return user
    return get_user_model().objects.filter(is_superuser=True, is_active=True).order_by("pk").first()


def sync(officer_id, period, user=None, today=None):
    """Deja al día el ajuste de compromisos de un funcionario en un período. Devuelve el ajuste vigente o None."""
    existing = list(_existing(officer_id, period.pk))
    on_time, total = counted(officer_id, period, today) if enabled() else (0, 0)
    value = bonus_for(on_time, total)
    if value <= 0:
        if existing:
            Adjustment.objects.filter(pk__in=[a.pk for a in existing]).update(deleted_at=timezone.now())
        return None
    reason = f"{REASON_PREFIX}: {on_time} de {total} (peso {weight().normalize():f} %)"
    keep, extra = (existing[0], existing[1:]) if existing else (None, [])
    if extra:
        Adjustment.objects.filter(pk__in=[a.pk for a in extra]).update(deleted_at=timezone.now())
    if keep is not None:
        if keep.percentage_value != value or keep.reason != reason or keep.kind != Adjustment.Kind.BONUS:
            Adjustment.objects.filter(pk=keep.pk).update(kind=Adjustment.Kind.BONUS, reason=reason, percentage_value=value)
            keep.refresh_from_db()
        return keep
    responsible = _responsible(user)
    if responsible is None:
        return None
    return Adjustment.objects.create(
        kind=Adjustment.Kind.BONUS,
        reason=reason,
        percentage_value=value,
        officer_id=officer_id,
        period=period,
        responsible_user=responsible,
    )


def sync_for_commitment(officer_id, due_date, user=None):
    if not officer_id or due_date is None:
        return None
    period = period_for(due_date)
    if period is None or period.status == Period.Status.CLOSED:  # un período cerrado ya no cambia (RN-013)
        return None
    return sync(officer_id, period, user)


def sync_all(user=None, include_closed=False):
    """Recalcula todos los ajustes de compromisos (al cambiar el peso o cada día, porque los vencidos cambian solos)."""
    periods = Period.objects.filter(deleted_at__isnull=True)
    if not include_closed:
        periods = periods.exclude(status=Period.Status.CLOSED)
    done = 0
    for period in periods:
        officers = set(
            Commitment.objects.filter(
                deleted_at__isnull=True, due_date__range=(period.start_date, period.end_date)
            ).values_list("responsible_officer_id", flat=True)
        )
        officers |= set(_existing_officers(period))
        for officer_id in officers:
            if officer_id:
                sync(officer_id, period, user)
                done += 1
    return done


def _existing_officers(period):
    return (
        Adjustment.objects.filter(period=period, reason__startswith=REASON_PREFIX, deleted_at__isnull=True)
        .values_list("officer_id", flat=True)
    )
