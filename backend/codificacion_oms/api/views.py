"""API REST de auditoría de la codificación automatizada OMS (Fase 4).

Expone los resultados guardados en `codificacion_oms` sin modificar los datos
operativos del legacy. Requiere permiso de codificación/administración y respeta
el alcance por organización de los registros de origen.
"""

from __future__ import annotations

from django.db.models import Q
from django.utils import timezone
from rest_framework import viewsets
from rest_framework.decorators import action

from codificacion_oms.api.serializers import (
    CodigoCIE11NoResueltoSerializer,
    LoteCodificacionOMSSerializer,
    ResultadoCodificacionOMSSerializer,
)
from codificacion_oms.models import (
    CodigoCIE11NoResuelto,
    LoteCodificacionOMS,
    ResultadoCodificacionOMS,
)
from codificacion_oms.services.reproceso import (
    RegistroOrigenNoDisponible,
    reprocesar_resultado,
)
from seguridad.services import alcance_registros, permisos_de
from sisv_backend.api import error, ok


def _puede_auditar(user) -> bool:
    permisos = permisos_de(user)
    return bool(permisos.get("puede_codificar") or permisos.get("puede_configurar"))


def _sin_permiso():
    return error(
        "No tiene permiso para auditar la codificación OMS.", status=403
    )


def _verdadero(valor) -> bool:
    return str(valor or "").strip().lower() in ("1", "true", "si", "sí", "on")


def _resultados_por_alcance(qs, user):
    """Restringe resultados según la organización de su registro de origen."""
    alc = alcance_registros(user)
    if not isinstance(alc, dict):
        return qs
    if alc["tipo"] == "CENTRO":
        oid = alc["organizacion_id"]
        return qs.filter(
            Q(defuncion__organizacion_id=oid)
            | Q(ficha__organizacion_id=oid)
            | Q(nacimiento__organizacion_id=oid)
        )
    if alc["tipo"] == "REGIONAL" and alc.get("estado"):
        estado = alc["estado"]
        return qs.filter(
            Q(defuncion__estado=estado)
            | Q(ficha__estado=estado)
            | Q(nacimiento__estado=estado)
        )
    return qs


def _con_errores_transcripcion(qs):
    return qs.exclude(log_errores_transcripcion__isnull=True).exclude(
        log_errores_transcripcion=[]
    )


def _paginacion(request, qs, *, por_defecto=50, maximo=200):
    try:
        pagina = max(1, int(request.query_params.get("pagina", 1)))
        por_pagina = min(
            maximo, max(1, int(request.query_params.get("por_pagina", por_defecto)))
        )
    except (TypeError, ValueError):
        pagina, por_pagina = 1, por_defecto
    total = qs.count()
    inicio = (pagina - 1) * por_pagina
    items = list(qs[inicio : inicio + por_pagina])
    return items, total, {
        "pagina": pagina,
        "por_pagina": por_pagina,
        "total": total,
        "paginas": (total + por_pagina - 1) // por_pagina,
    }


def _resultados_base(request):
    qs = ResultadoCodificacionOMS.objects.select_related(
        "lote",
        "defuncion__organizacion",
        "ficha__organizacion",
        "nacimiento__organizacion",
    )
    return _resultados_por_alcance(qs, request.user)


class ResumenViewSet(viewsets.ViewSet):
    """GET /api/codificacion-oms/resumen/ — KPIs globales de auditoría."""

    def list(self, request):
        if not _puede_auditar(request.user):
            return _sin_permiso()
        base = _resultados_por_alcance(
            ResultadoCodificacionOMS.objects.filter(es_vigente=True), request.user
        )
        por_estado = {
            clave: base.filter(estado_validacion=clave).count()
            for clave, _ in ResultadoCodificacionOMS.ESTADO_VALIDACION_CHOICES
        }
        por_modulo = {
            clave: base.filter(modulo=clave).count()
            for clave, _ in ResultadoCodificacionOMS.MODULO_CHOICES
        }
        por_clasificacion = {
            clave: base.filter(clasificacion_sanitizacion=clave).count()
            for clave, _ in ResultadoCodificacionOMS.CLASIFICACION_CHOICES
        }
        transcripcion = _con_errores_transcripcion(base).count()
        no_resueltos = CodigoCIE11NoResuelto.objects.all()
        ultimo = LoteCodificacionOMS.objects.order_by("-creado_en", "-id").first()
        total = base.count()
        data = {
            "total_procesados": total,
            "validados_automaticos": por_estado[
                ResultadoCodificacionOMS.ESTADO_VALIDADO
            ],
            "discrepancias_detectadas": por_estado[
                ResultadoCodificacionOMS.ESTADO_DISCREPANCIA
            ],
            "discrepancias": por_estado[ResultadoCodificacionOMS.ESTADO_DISCREPANCIA],
            "requiere_revision_humana": por_estado[
                ResultadoCodificacionOMS.ESTADO_REVISION
            ],
            "errores_api": por_estado[ResultadoCodificacionOMS.ESTADO_ERROR_API],
            "errores_transcripcion_corregidos": transcripcion,
            "codigos_no_resueltos": no_resueltos.count(),
            "codigos_no_resueltos_pendientes": no_resueltos.filter(
                estado=CodigoCIE11NoResuelto.ESTADO_PENDIENTE
            ).count(),
            "total_lotes": LoteCodificacionOMS.objects.count(),
            "ultimo_lote": (
                LoteCodificacionOMSSerializer(ultimo).data if ultimo else None
            ),
            "por_estado": por_estado,
            "por_modulo": por_modulo,
            "por_clasificacion": por_clasificacion,
        }
        return ok(data)


class LoteViewSet(viewsets.ReadOnlyModelViewSet):
    """GET /api/codificacion-oms/lotes/ — historial de ejecuciones."""

    serializer_class = LoteCodificacionOMSSerializer

    def _qs(self, request):
        qs = LoteCodificacionOMS.objects.select_related("creado_por").all()
        tipo = request.query_params.get("tipo", "").strip().upper()
        if tipo:
            qs = qs.filter(tipo=tipo)
        estado = request.query_params.get("estado", "").strip().upper()
        if estado:
            qs = qs.filter(estado=estado)
        if "dry_run" in request.query_params:
            qs = qs.filter(dry_run=_verdadero(request.query_params.get("dry_run")))
        return qs

    def list(self, request):
        if not _puede_auditar(request.user):
            return _sin_permiso()
        items, total, paginacion = _paginacion(request, self._qs(request))
        return ok(
            self.get_serializer(items, many=True).data,
            count=total,
            pagination=paginacion,
        )

    def retrieve(self, request, pk=None):
        if not _puede_auditar(request.user):
            return _sin_permiso()
        obj = self._qs(request).filter(pk=pk).first()
        if obj is None:
            return error("Lote no encontrado", status=404)
        return ok(self.get_serializer(obj).data)


class ResultadoViewSet(viewsets.ReadOnlyModelViewSet):
    """GET /api/codificacion-oms/resultados/ y reproceso individual."""

    serializer_class = ResultadoCodificacionOMSSerializer

    def _qs(self, request):
        qs = _resultados_base(request)
        params = request.query_params

        vigente = params.get("vigente", "").strip().lower()
        historicos = params.get("historicos", "").strip().lower()
        if vigente not in ("0", "false", "no", "todos") and not _verdadero(
            historicos
        ):
            qs = qs.filter(es_vigente=True)

        estado = params.get("estado_validacion", "").strip().upper()
        if estado:
            qs = qs.filter(estado_validacion=estado)
        clasificacion = params.get("clasificacion_sanitizacion", "").strip().upper()
        if clasificacion:
            qs = qs.filter(clasificacion_sanitizacion=clasificacion)
        modulo = params.get("modulo", "").strip().upper()
        if modulo:
            qs = qs.filter(modulo=modulo)
        lote = params.get("lote", "").strip()
        if lote:
            try:
                qs = qs.filter(lote_id=int(lote))
            except ValueError:
                qs = qs.none()
        if _verdadero(params.get("discrepancia")):
            qs = qs.filter(discrepancia=True)
        if _verdadero(params.get("errores_transcripcion")):
            qs = _con_errores_transcripcion(qs)
        if _verdadero(params.get("revision_humana")):
            qs = qs.filter(
                estado_validacion=ResultadoCodificacionOMS.ESTADO_REVISION
            )

        q = params.get("q", "").strip()
        if q:
            cond = (
                Q(codigo_original_legacy__icontains=q)
                | Q(codigo_cie11_doris__icontains=q)
                | Q(causa_basica_doris__icontains=q)
                | Q(codigo_normalizado_pre_api__icontains=q)
                | Q(objeto_clave__icontains=q)
                | Q(defuncion__registro_numero__icontains=q)
                | Q(ficha__codigo_notificacion__icontains=q)
                | Q(nacimiento__registro_numero__icontains=q)
            )
            if q.isdigit():
                cond |= Q(pk=int(q))
            qs = qs.filter(cond)
        return qs

    def list(self, request):
        if not _puede_auditar(request.user):
            return _sin_permiso()
        items, total, paginacion = _paginacion(request, self._qs(request))
        return ok(
            self.get_serializer(items, many=True).data,
            count=total,
            pagination=paginacion,
        )

    def retrieve(self, request, pk=None):
        if not _puede_auditar(request.user):
            return _sin_permiso()
        obj = self._qs(request).filter(pk=pk).first()
        if obj is None:
            return error("Resultado no encontrado", status=404)
        return ok(self.get_serializer(obj).data)

    @action(detail=True, methods=["post"])
    def reprocesar(self, request, pk=None):
        """POST /api/codificacion-oms/resultados/{id}/reprocesar/."""
        if not _puede_auditar(request.user):
            return _sin_permiso()
        obj = _resultados_base(request).filter(pk=pk).first()
        if obj is None:
            return error("Resultado no encontrado", status=404)
        datos = request.data if isinstance(request.data, dict) else {}
        codigo = str(
            datos.get("codigo") or datos.get("codigo_corregido") or ""
        ).strip()
        try:
            nuevo, lote = reprocesar_resultado(
                obj, usuario=request.user, codigo=codigo
            )
        except RegistroOrigenNoDisponible as exc:
            return error(str(exc), status=400)
        return ok(
            {
                "resultado": self.get_serializer(nuevo).data,
                "lote": LoteCodificacionOMSSerializer(lote).data,
                "resultado_anterior": obj.id,
            },
            message="Registro reprocesado correctamente",
        )


class NoResueltoViewSet(viewsets.GenericViewSet):
    """GET/PATCH /api/codificacion-oms/no-resueltos/ — revisión manual."""

    serializer_class = CodigoCIE11NoResueltoSerializer

    def _qs(self, request):
        qs = CodigoCIE11NoResuelto.objects.select_related(
            "lote", "revisado_por"
        ).all()
        estado = request.query_params.get("estado", "").strip().upper()
        if estado:
            qs = qs.filter(estado=estado)
        q = request.query_params.get("q", "").strip()
        if q:
            qs = qs.filter(
                Q(codigo_crudo__icontains=q)
                | Q(codigo_normalizado__icontains=q)
                | Q(sugerencia_correccion__icontains=q)
            )
        return qs

    def list(self, request):
        if not _puede_auditar(request.user):
            return _sin_permiso()
        items, total, paginacion = _paginacion(request, self._qs(request))
        return ok(
            self.get_serializer(items, many=True).data,
            count=total,
            pagination=paginacion,
        )

    def retrieve(self, request, pk=None):
        if not _puede_auditar(request.user):
            return _sin_permiso()
        obj = self._qs(request).filter(pk=pk).first()
        if obj is None:
            return error("Código no resuelto no encontrado", status=404)
        return ok(self.get_serializer(obj).data)

    def partial_update(self, request, pk=None):
        if not _puede_auditar(request.user):
            return _sin_permiso()
        obj = self._qs(request).filter(pk=pk).first()
        if obj is None:
            return error("Código no resuelto no encontrado", status=404)
        datos = dict(request.data or {}) if isinstance(request.data, dict) else {}
        if "codigo_corregido" in datos and "sugerencia_correccion" not in datos:
            datos["sugerencia_correccion"] = datos.get("codigo_corregido", "")
        serializer = self.get_serializer(obj, data=datos, partial=True)
        if not serializer.is_valid():
            return error("Datos inválidos", serializer.errors, 400)
        sugerencia = datos.get("sugerencia_correccion")
        if "estado" not in datos and isinstance(sugerencia, str) and sugerencia.strip():
            obj.estado = CodigoCIE11NoResuelto.ESTADO_CORREGIDO
        obj = serializer.save(
            revisado_por=request.user, revisado_en=timezone.now()
        )
        return ok(
            self.get_serializer(obj).data,
            message="Código no resuelto actualizado",
        )
