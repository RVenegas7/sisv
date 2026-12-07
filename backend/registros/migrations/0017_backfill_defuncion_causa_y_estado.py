from django.db import migrations
from django.db.models import Q


def backfill(apps, schema_editor):
    Defuncion = apps.get_model("registros", "Defuncion")
    DefuncionCausa = apps.get_model("registros", "DefuncionCausa")
    CIE10 = apps.get_model("catalogos", "CIE10")
    CIE11 = apps.get_model("catalogos", "CIE11")

    # 1) Estado de registro para filas existentes (0016 las dejó en BORRADOR).
    #    No hay borradores previos: todo lo existente era registro capturado/importado.
    Defuncion.objects.filter(codificado_en__isnull=False).update(estado_registro="CODIFICADO")
    Defuncion.objects.filter(codificacion_pendiente=True).exclude(estado_registro="CODIFICADO").update(estado_registro="EN_CODIFICACION")
    Defuncion.objects.filter(estado_registro="BORRADOR").update(estado_registro="COMPLETO")

    # 2) Causa básica codificada/confirmada -> fila detalle I/a/1 + cabecera.
    qs = Defuncion.objects.filter(Q(cie10_id__isnull=False) | Q(cie11_id__isnull=False)).exclude(
        causa_basica_linea_id__isnull=False
    ).only(
        "id", "cie10_id", "cie11_id", "causa_basica_cluster", "causa_basica_linea_id",
        "sugerencia_codigo", "cie10_legacy", "causa_directa", "causa_descrita_medico",
        "legacy_id", "legacy_tabla",
    )

    for d in qs.iterator(chunk_size=2000):
        if d.cie11_id:
            sistema = "CIE11"
            codigo = (d.causa_basica_cluster or d.sugerencia_codigo or "").strip()
            if not codigo:
                codigo = CIE11.objects.filter(pk=d.cie11_id).values_list("codigo", flat=True).first() or ""
            cie10_tallo_id = None
            cie11_tallo_id = d.cie11_id
        else:
            sistema = "CIE10"
            codigo = (d.causa_basica_cluster or d.cie10_legacy or d.sugerencia_codigo or "").strip()
            if not codigo:
                codigo = CIE10.objects.filter(pk=d.cie10_id).values_list("codigo", flat=True).first() or ""
            cie10_tallo_id = d.cie10_id
            cie11_tallo_id = None

        causa, _ = DefuncionCausa.objects.get_or_create(
            defuncion_id=d.id,
            parte="I",
            linea="a",
            orden_en_linea=1,
            defaults={
                "texto_medico": (d.causa_directa or d.causa_descrita_medico or "")[:5000],
                "sistema_cie": sistema,
                "cie10_tallo_id": cie10_tallo_id,
                "cie11_tallo_id": cie11_tallo_id,
                "codigo_cluster": (codigo or "")[:120],
                "es_causa_basica": True,
                "origen_dato": "LEGACY" if (d.legacy_id or d.legacy_tabla) else "IMPORTACION",
            },
        )
        updates = {}
        if not d.causa_basica_linea_id:
            updates["causa_basica_linea_id"] = causa.id
        if not d.causa_basica_cluster and codigo:
            updates["causa_basica_cluster"] = codigo[:120]
        if updates:
            Defuncion.objects.filter(pk=d.id).update(**updates)


def noop(apps, schema_editor):
    pass


class Migration(migrations.Migration):
    dependencies = [
        ("registros", "0016_defuncion_causa_y_estado_registro"),
        ("catalogos", "0002_cie10_origen"),
    ]

    operations = [
        migrations.RunPython(backfill, noop),
    ]
