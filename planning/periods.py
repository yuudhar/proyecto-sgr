"""Períodos (trimestres) del sistema.

Desde la v54 un período es uno solo para todas las delegaciones: el trimestre en que cae una fecha es el mismo para
Norte, Sur y cualquier otra delegación. (Entre la v51 y la v53 un período podía ser de una delegación.)
"""
from .models import Period


def active():
    """Los períodos no archivados."""
    return Period.objects.filter(deleted_at__isnull=True)


def containing(day):
    """El período (no archivado) que contiene esa fecha, o None."""
    if day is None:
        return None
    return active().filter(start_date__lte=day, end_date__gte=day).order_by("-start_date").first()


def following(period):
    """El primer período (no archivado) que empieza después de que termina el indicado, o None."""
    if period is None:
        return None
    return active().filter(start_date__gt=period.end_date).order_by("start_date").first()
