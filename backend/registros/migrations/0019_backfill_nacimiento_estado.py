from django.db import migrations


def backfill(apps, schema_editor):
    Nacimiento = apps.get_model("registros", "Nacimiento")

    # 0018 dejó todo el histórico en BORRADOR (el default del campo nuevo).
    # No hay borradores previos: lo existente es registro capturado o importado.
    # Se marca codificado lo confirmado, en codificación lo pendiente y el resto
    # queda COMPLETO para no reabrir 438k certificados.
    Nacimiento.objects.filter(codificado_en__isnull=False).update(estado_registro="CODIFICADO")
    Nacimiento.objects.filter(codificacion_pendiente=True).exclude(
        estado_registro="CODIFICADO"
    ).update(estado_registro="EN_CODIFICACION")
    Nacimiento.objects.filter(estado_registro="BORRADOR").update(estado_registro="COMPLETO")


def noop(apps, schema_editor):
    pass


class Migration(migrations.Migration):
    dependencies = [
        ("registros", "0018_nacimiento_certificador_cargo_and_more"),
    ]

    operations = [
        migrations.RunPython(backfill, noop),
    ]
