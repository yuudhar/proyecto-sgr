"""Trimestres (períodos) de una atención: en cuál cae una fecha y cuál es el siguiente.

Una atención pertenece al trimestre cuyo período contiene su fecha: para pasarla a otro trimestre hay que cambiarle la
fecha (lo hace una solicitud de cambio de trimestre aprobada por Jefatura). Desde la v54 los trimestres son los mismos
para todas las delegaciones.
"""
from planning import periods


def period_of(day):
    """El período (no archivado) que contiene esa fecha, o None."""
    return periods.containing(day)


def next_period(period):
    """El primer período no archivado que empieza después de que termina el indicado, o None."""
    return periods.following(period)
