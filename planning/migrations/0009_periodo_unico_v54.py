"""v54: el período (trimestre) es uno solo para todas las delegaciones.

Entre la v51 y la v53 un período podía ser de una delegación, y «Agregar trimestre» creaba una copia por cada delegación
marcada. Antes de quitar la columna se unen los períodos que tienen las mismas fechas: queda uno (el general, si lo
había; si no, el que no está archivado y se creó primero) y las metas, los ajustes y las felicitaciones y reclamos de
los demás pasan a ese. Los períodos de una delegación con fechas propias, que no coinciden con otro, quedan como
generales.
"""
from django.db import migrations


def unir_periodos(apps, schema_editor):
    Period = apps.get_model("planning", "Period")
    Goal = apps.get_model("planning", "Goal")
    Adjustment = apps.get_model("planning", "Adjustment")
    Feedback = apps.get_model("planning", "Feedback")
    grupos = {}
    for periodo in Period._base_manager.order_by("pk"):
        grupos.setdefault((periodo.start_date, periodo.end_date), []).append(periodo)
    for periodos in grupos.values():
        if len(periodos) < 2:
            continue
        periodos.sort(key=lambda p: (p.deleted_at is not None, getattr(p, "delegation_id", None) is not None, p.pk))
        queda, sobran = periodos[0], periodos[1:]
        ids = [p.pk for p in sobran]
        Goal._base_manager.filter(period_id__in=ids).update(period_id=queda.pk)
        Adjustment._base_manager.filter(period_id__in=ids).update(period_id=queda.pk)
        Feedback._base_manager.filter(period_id__in=ids).update(period_id=queda.pk)
        if queda.status != "active" and any(p.status == "active" and p.deleted_at is None for p in sobran):
            queda.status = "active"
            queda.save(update_fields=["status"])
        Period._base_manager.filter(pk__in=ids).delete()


class Migration(migrations.Migration):

    dependencies = [
        ("planning", "0008_felicitaciones_y_reclamos_v53"),
    ]

    operations = [
        migrations.RunPython(unir_periodos, migrations.RunPython.noop),
        migrations.AlterModelOptions(
            name="period",
            options={"ordering": ("-start_date",), "verbose_name": "Período", "verbose_name_plural": "Períodos"},
        ),
        migrations.RemoveField(model_name="period", name="delegation"),
    ]
