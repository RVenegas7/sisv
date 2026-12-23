"""Reproceso individual de un resultado de codificación OMS (Fase 4).

Reutiliza la lógica del comando `procesar_codificacion_legacy` para evaluar un
único registro contra `sisv_icd_api` y guardar el nuevo resultado como vigente
en un lote nuevo, sin tocar los datos originales del legacy.
"""

from __future__ import annotations

from io import StringIO

from django.db import transaction
from django.utils import timezone

from codificacion_oms.management.commands.procesar_codificacion_legacy import (
    Command,
    MODELOS,
)
from codificacion_oms.models import LoteCodificacionOMS, ResultadoCodificacionOMS
from codificacion_oms.services.oms_icd_service import OmsError, OmsIcdService

MODULO_A_NOMBRE = {
    ResultadoCodificacionOMS.MODULO_DEFUNCION: "defuncion",
    ResultadoCodificacionOMS.MODULO_FICHA: "ficha",
    ResultadoCodificacionOMS.MODULO_NACIMIENTO: "nacimiento",
}


class RegistroOrigenNoDisponible(Exception):
    """El registro operativo asociado al resultado ya no existe."""


def _obtener_registro(resultado: ResultadoCodificacionOMS):
    nombre = MODULO_A_NOMBRE.get(resultado.modulo)
    if nombre is None:
        raise RegistroOrigenNoDisponible(
            f"Módulo no soportado para reproceso: {resultado.modulo}."
        )
    registro = getattr(resultado, nombre, None)
    if registro is not None:
        return nombre, registro
    # Respaldo: reconstruir por la clave estable (`defuncion:123`).
    clave = resultado.objeto_clave or ""
    if ":" in clave:
        _, pk = clave.split(":", 1)
        try:
            registro = MODELOS[nombre]["modelo"].objects.filter(pk=int(pk)).first()
        except (TypeError, ValueError):
            registro = None
    if registro is None:
        raise RegistroOrigenNoDisponible(
            "El registro operativo asociado al resultado ya no existe."
        )
    return nombre, registro


def reprocesar_resultado(
    resultado: ResultadoCodificacionOMS,
    usuario=None,
    codigo: str = "",
) -> tuple[ResultadoCodificacionOMS, LoteCodificacionOMS]:
    """Evalúa de nuevo un registro y devuelve `(resultado_vigente, lote)`.

    `codigo` permite probar una corrección manual sin modificar el registro
    operativo original; queda registrada en el snapshot del nuevo resultado.
    """
    nombre, registro = _obtener_registro(resultado)
    info = MODELOS[nombre]
    codigo = (codigo or "").strip()
    usuario_autenticado = (
        usuario if getattr(usuario, "is_authenticated", False) else None
    )
    parametros = {
        "reproceso_de": resultado.id,
        "modulo": resultado.modulo,
        "objeto_clave": resultado.objeto_clave,
        "codigo_override": codigo,
        "usuario": getattr(usuario, "username", ""),
    }

    with transaction.atomic():
        lote = LoteCodificacionOMS.objects.create(
            tipo=info["tipo_lote"],
            origen_datos=LoteCodificacionOMS.ORIGEN_ESPEJO,
            estado=LoteCodificacionOMS.ESTADO_EN_PROCESO,
            dry_run=False,
            parametros_json=parametros,
            iniciado_en=timezone.now(),
            creado_por=usuario_autenticado,
        )
        cmd = Command(stdout=StringIO(), stderr=StringIO())
        cmd._inicializar_estado(
            dry_run=False,
            solo_pendientes=False,
            lote=lote,
            service=OmsIcdService(),
        )
        if codigo:
            setattr(registro, "_codigo_override", codigo)
        try:
            if nombre == "defuncion":
                res = cmd._procesar_defuncion(registro)
            elif nombre == "ficha":
                res = cmd._procesar_ficha(registro)
            else:
                res = cmd._procesar_nacimiento(registro)
        except OmsError as exc:
            res = cmd._resultado_error_inesperado(registro, nombre, exc)
        except Exception as exc:  # noqa: BLE001 - se registra como error del resultado
            res = cmd._resultado_error_inesperado(registro, nombre, exc)
        if codigo and isinstance(res.datos_origen_json, dict):
            res.datos_origen_json = {
                **res.datos_origen_json,
                "reproceso_codigo_override": codigo,
            }
        cmd._registrar_resultado(res, nombre)
        cmd._guardar_no_resueltos()
        cmd._finalizar_lote(parametros)

    nuevo = ResultadoCodificacionOMS.objects.select_related(
        "lote", "defuncion", "ficha", "nacimiento"
    ).get(pk=res.pk)
    return nuevo, lote
