"""Marca las muertes fetales del legacy en las defunciones ya importadas (§54).

``CERTIFICADO."MFETAL" = 1`` identifica el **certificado de muerte fetal** (mortinato).
El importador ya lo mapea a ``Defuncion.es_muerte_fetal`` para las altas nuevas; este
comando lo **sincroniza en las defunciones que ya estaban cargadas** (las 128 de 2026 y
todo el histórico). Sin ese dato el anexo semanal MMI no las distingue de una defunción
sin edad y las deja fuera de todas las columnas: ni en «nacidos muertos» (que solo mira
``Nacimiento.nacido_vivo``) ni en el detalle neonatal/infantil (que exige edad).

Es idempotente: solo cambia las filas cuyo valor no coincide con el del espejo, y solo
toca el lote ``LEGACY-CERTIFICADO`` (el que crea ``importar_legacy_registros``); no toca
``LEGACY-MMI`` ni el lote de lara. Sin ``--ejecutar`` informa y no modifica nada.
Requiere el esquema espejo ``sismai`` en PostgreSQL: se corre contra el espejo refrescado.
"""

from django.core.management.base import BaseCommand
from django.db import connection, transaction

LOTE = "LEGACY-CERTIFICADO"

_FILTRO = 'c."ID"::bigint::text = d.legacy_id AND d.lote_id = %s'


def consulta(contar, marcar):
    """UPDATE (o COUNT) de las filas que hay que marcar/desmarcar como fetales."""
    condicion = (
        'c."MFETAL" = 1 AND d.es_muerte_fetal = false'
        if marcar
        else '(c."MFETAL" IS NULL OR c."MFETAL" <> 1) AND d.es_muerte_fetal = true'
    )
    if contar:
        return (
            'SELECT count(*) FROM registros_defuncion d JOIN sismai."CERTIFICADO" c '
            f"ON {_FILTRO} WHERE {condicion}"
        )
    valor = "true" if marcar else "false"
    return (
        f"UPDATE registros_defuncion d SET es_muerte_fetal = {valor} "
        'FROM sismai."CERTIFICADO" c '
        f"WHERE {_FILTRO} AND {condicion}"
    )


class Command(BaseCommand):
    help = (
        "Sincroniza Defuncion.es_muerte_fetal con CERTIFICADO.MFETAL del legacy "
        "(1 = muerte fetal). Dry-run por defecto; --ejecutar aplica."
    )

    def add_arguments(self, parser):
        parser.add_argument("--ejecutar", action="store_true", help="Aplica los UPDATE.")

    def handle(self, *args, **opts):
        ejecutar = opts["ejecutar"]
        with connection.cursor() as cur, transaction.atomic():
            cur.execute(consulta(True, marcar=True), [LOTE])
            por_marcar = cur.fetchone()[0]
            cur.execute(consulta(True, marcar=False), [LOTE])
            por_desmarcar = cur.fetchone()[0]
            cur.execute(
                'SELECT count(*) FROM sismai."CERTIFICADO" WHERE "MFETAL" = 1')
            fetales_legacy = cur.fetchone()[0]
            cur.execute(
                "SELECT count(*) FROM registros_defuncion WHERE es_muerte_fetal")
            fetales_app = cur.fetchone()[0]

            self.stdout.write(
                f"muertes fetales: legacy={fetales_legacy} marcadas_en_la_app={fetales_app} "
                f"por_marcar={por_marcar} por_desmarcar={por_desmarcar}"
            )
            if ejecutar:
                if por_marcar:
                    cur.execute(consulta(False, marcar=True), [LOTE])
                    self.stdout.write(f"  Marcadas: {cur.rowcount}")
                if por_desmarcar:
                    cur.execute(consulta(False, marcar=False), [LOTE])
                    self.stdout.write(f"  Desmarcadas: {cur.rowcount}")
            else:
                transaction.set_rollback(True)

        if not ejecutar:
            self.stdout.write("Dry-run: no se modificó nada. Use --ejecutar para aplicar.")
