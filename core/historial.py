"""Historial de valores de los parámetros (RF-038, v58).

Los catálogos y parámetros del cálculo (ponderadores, umbrales, metas, ítems, cargos, servicios y tipos de gestión) no
tienen una tabla de historial propia: cada cambio hecho desde las pantallas del SGR ya queda en la auditoría
(core_auditlog) con la fecha, quién lo hizo y el valor anterior y el nuevo de cada campo. Este módulo lee esos registros
y arma, para la ficha de un registro, la lista de valores con su vigencia: desde cuándo rigió cada valor y hasta cuándo.

No guarda nada ni agrega tablas. Lo que se cambie por fuera de las pantallas (el panel de Django, un comando de carga o
una migración) no pasa por la auditoría y por eso no aparece; la ficha lo dice.
"""
import re
from dataclasses import dataclass, field
from datetime import datetime

from core import ui
from core.audit import IGNORED_FIELDS
from core.models import AuditLog

MAX_ENTRIES = 100
EVENTS = ("Registro creado", "Registro modificado", "Registro archivado", "Registro restaurado")


@dataclass
class Change:
    label: str
    before: str
    after: str
    until: datetime = None  # cuándo dejó de regir el valor nuevo (None: sigue vigente)


@dataclass
class Entry:
    date: datetime
    event: str
    user: str
    changes: list = field(default_factory=list)


def field_labels(model):
    """Los nombres con que la auditoría anota los campos del modelo (los mismos que usa changed_fields)."""
    return [ui.initial_capital(f.verbose_name) for f in model._meta.concrete_fields if f.name not in IGNORED_FIELDS]


def plain_number(value):
    """«90.00» y «95» se muestran igual que en la ficha: sin ceros sobrantes después del punto (90 → 95)."""
    if re.fullmatch(r"-?\d+\.\d+", value or ""):
        return value.rstrip("0").rstrip(".")
    return value


def split_values(text, labels):
    """Separa «Campo: valor; Otro campo: valor» en pares, aunque un valor tenga «; » dentro.

    Solo empieza un par nuevo cuando lo que sigue al «; » es el nombre de un campo del modelo.
    """
    if not text:
        return []
    known = sorted(labels, key=len, reverse=True)
    pairs = []
    for part in text.split("; "):
        label = next((name for name in known if part.startswith(f"{name}: ")), None)
        if label is not None or not pairs:
            label = label or part.split(": ", 1)[0]
            pairs.append([label, part[len(label) + 2:] if part.startswith(f"{label}: ") else part])
        else:
            pairs[-1][1] += "; " + part
    return [(label, value) for label, value in pairs]


def entries_for(obj):
    """Cambios del registro según la auditoría, del más reciente al más antiguo, con la vigencia de cada uno."""
    model = type(obj)
    labels = field_labels(model)
    logs = (
        AuditLog.objects.filter(
            affected_entity=model.__name__, record_id=obj.pk, event__in=EVENTS, deleted_at__isnull=True
        )
        .select_related("user")
        .order_by("-date", "-pk")[:MAX_ENTRIES]
    )
    entries = []
    for log in logs:
        who = log.user.get_full_name() or log.user.get_username()
        entry = Entry(date=log.date, event=log.event, user=who)
        if log.event == "Registro modificado":
            before = dict(split_values(log.previous_value, labels))
            after = split_values(log.new_value, labels)
            entry.changes = [
                Change(label, plain_number(before.get(label, "(vacío)")), plain_number(value)) for label, value in after
            ]
        entries.append(entry)
    # Cada valor rige desde su cambio hasta el siguiente cambio del mismo campo.
    next_change = {}
    for entry in entries:  # del más reciente al más antiguo
        for change in entry.changes:
            change.until = next_change.get(change.label)
            next_change[change.label] = entry.date
    return entries


def panel(request, crud, obj):
    """Datos de la sección «Historial de cambios» de la ficha, o None si ese catálogo no la lleva."""
    if not getattr(crud, "show_history", False):
        return None
    entries = entries_for(obj)
    return {
        "entries": entries,
        "changes": sum(len(e.changes) for e in entries),
        "limit": MAX_ENTRIES,
        "full": len(entries) >= MAX_ENTRIES,
    }
