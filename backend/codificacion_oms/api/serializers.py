"""Serializers de la API de auditoría de codificación OMS (Fase 4)."""

from __future__ import annotations

from rest_framework import serializers

from codificacion_oms.models import (
    CodigoCIE11NoResuelto,
    LoteCodificacionOMS,
    ResultadoCodificacionOMS,
)


class LoteCodificacionOMSSerializer(serializers.ModelSerializer):
    creado_por_username = serializers.CharField(
        source="creado_por.username", read_only=True, default=""
    )

    class Meta:
        model = LoteCodificacionOMS
        fields = [
            "id",
            "tipo",
            "tipo_label",
            "origen_datos",
            "origen_datos_label",
            "estado",
            "estado_label",
            "dry_run",
            "parametros_json",
            "total",
            "procesados",
            "corregidos",
            "invalidos",
            "discrepancias",
            "errores",
            "iniciado_en",
            "terminado_en",
            "creado_por",
            "creado_por_username",
            "creado_en",
            "actualizado_en",
            "log",
        ]
        read_only_fields = fields

    tipo_label = serializers.CharField(source="get_tipo_display", read_only=True)
    origen_datos_label = serializers.CharField(
        source="get_origen_datos_display", read_only=True
    )
    estado_label = serializers.CharField(source="get_estado_display", read_only=True)


class ResultadoCodificacionOMSSerializer(serializers.ModelSerializer):
    lote_tipo = serializers.CharField(source="lote.tipo", read_only=True)
    modulo_label = serializers.CharField(source="get_modulo_display", read_only=True)
    estado_validacion_label = serializers.CharField(
        source="get_estado_validacion_display", read_only=True
    )
    clasificacion_sanitizacion_label = serializers.CharField(
        source="get_clasificacion_sanitizacion_display", read_only=True
    )
    registro_numero = serializers.SerializerMethodField()
    organizacion = serializers.SerializerMethodField()
    manual_legacy = serializers.SerializerMethodField()
    resultado_oms = serializers.SerializerMethodField()
    comparacion = serializers.SerializerMethodField()
    errores_transcripcion = serializers.SerializerMethodField()
    tiene_errores_transcripcion = serializers.SerializerMethodField()
    reglas_sp_m = serializers.JSONField(source="reglas_aplicadas_json", read_only=True)

    class Meta:
        model = ResultadoCodificacionOMS
        fields = [
            "id",
            "lote",
            "lote_tipo",
            "modulo",
            "modulo_label",
            "objeto_clave",
            "defuncion",
            "ficha",
            "nacimiento",
            "registro_numero",
            "organizacion",
            "codigo_original_legacy",
            "datos_origen_json",
            "codigo_normalizado_pre_api",
            "clasificacion_sanitizacion",
            "clasificacion_sanitizacion_label",
            "codigo_cie11_doris",
            "titulo_cie11_doris",
            "causa_basica_doris",
            "causa_basica_titulo",
            "reglas_aplicadas_json",
            "reglas_sp_m",
            "respuesta_api_json",
            "estado_validacion",
            "estado_validacion_label",
            "discrepancia",
            "discrepancia_detalle",
            "log_errores_transcripcion",
            "errores_transcripcion",
            "tiene_errores_transcripcion",
            "es_vigente",
            "origen_dato",
            "procesado_en",
            "actualizado_en",
            "manual_legacy",
            "resultado_oms",
            "comparacion",
        ]
        read_only_fields = fields

    def _registro(self, obj):
        if obj.modulo == ResultadoCodificacionOMS.MODULO_DEFUNCION:
            return obj.defuncion
        if obj.modulo == ResultadoCodificacionOMS.MODULO_FICHA:
            return obj.ficha
        if obj.modulo == ResultadoCodificacionOMS.MODULO_NACIMIENTO:
            return obj.nacimiento
        return None

    def get_registro_numero(self, obj):
        reg = self._registro(obj)
        if reg is None:
            return ""
        return (
            getattr(reg, "registro_numero", "")
            or getattr(reg, "codigo_notificacion", "")
        )

    def get_organizacion(self, obj):
        reg = self._registro(obj)
        if reg is None or not getattr(reg, "organizacion_id", None):
            return None
        org = reg.organizacion
        return {
            "id": org.id,
            "codigo": org.codigo,
            "nombre": org.nombre,
            "estado": org.estado,
        }

    @staticmethod
    def _manual(obj):
        snapshot = obj.datos_origen_json if isinstance(obj.datos_origen_json, dict) else {}
        manual = snapshot.get("manual") if isinstance(snapshot.get("manual"), dict) else {}
        return {
            "codigo_original": obj.codigo_original_legacy or "",
            "cie10_legacy": snapshot.get("cie10_legacy", ""),
            "cie10": snapshot.get("cie10", ""),
            "cie11": snapshot.get("cie11", ""),
            "causa_basica_cluster": snapshot.get("causa_basica_cluster", ""),
            "fuente": manual.get("fuente", ""),
            "codigo_cie11": manual.get("codigo_cie11", ""),
            "codigo_cie10": manual.get("codigo_cie10", ""),
            "tipo_mapeo": manual.get("tipo", ""),
        }

    def get_manual_legacy(self, obj):
        return self._manual(obj)

    def get_resultado_oms(self, obj):
        return {
            "codigo": obj.codigo_cie11_doris or obj.causa_basica_doris or "",
            "titulo": obj.titulo_cie11_doris or obj.causa_basica_titulo or "",
            "causa_basica_codigo": obj.causa_basica_doris or obj.codigo_cie11_doris or "",
            "causa_basica_titulo": obj.causa_basica_titulo or obj.titulo_cie11_doris or "",
            "estado_validacion": obj.estado_validacion,
            "estado_validacion_label": obj.get_estado_validacion_display(),
        }

    def get_comparacion(self, obj):
        manual = self._manual(obj)
        detalle = obj.discrepancia_detalle if isinstance(obj.discrepancia_detalle, dict) else {}
        manual_codigo = (
            detalle.get("manual_codigo")
            or manual.get("codigo_cie11")
            or manual.get("cie11")
            or ""
        )
        oms_codigo = obj.codigo_cie11_doris or obj.causa_basica_doris or ""
        coincide = detalle.get("coincide")
        if coincide is None and manual_codigo and oms_codigo:
            coincide = manual_codigo.strip().upper() == oms_codigo.strip().upper()
        return {
            "manual_codigo": manual_codigo,
            "manual_fuente": detalle.get("manual_fuente") or manual.get("fuente", ""),
            "manual_codigo_original": obj.codigo_original_legacy or "",
            "oms_codigo": oms_codigo,
            "oms_titulo": obj.titulo_cie11_doris or obj.causa_basica_titulo or "",
            "coincide": coincide,
            "discrepancia": bool(obj.discrepancia),
            "doris_rechazado": detalle.get("doris_rechazado", False),
            "doris_error": detalle.get("doris_error", ""),
            "motivo": detalle.get("motivo", ""),
            "error_api": detalle.get("error_api", ""),
        }

    def get_errores_transcripcion(self, obj):
        entradas = obj.log_errores_transcripcion or []
        resultado = []
        for entrada in entradas:
            if not isinstance(entrada, dict):
                continue
            resultado.append(
                {
                    "parte": entrada.get("parte", ""),
                    "linea": entrada.get("linea", ""),
                    "orden": entrada.get("orden", 0),
                    "codigo_crudo": entrada.get("codigo_crudo", ""),
                    "codigo_sanitizado": entrada.get("codigo_sanitizado", ""),
                    "clasificacion": entrada.get("clasificacion", ""),
                    "errores": entrada.get("errores") or [],
                    "resuelto": entrada.get("resuelto", ""),
                    "fuente": entrada.get("fuente", ""),
                }
            )
        return resultado

    def get_tiene_errores_transcripcion(self, obj):
        return any(
            bool(e.get("errores"))
            for e in (obj.log_errores_transcripcion or [])
            if isinstance(e, dict)
        )


class CodigoCIE11NoResueltoSerializer(serializers.ModelSerializer):
    lote_id = serializers.IntegerField(read_only=True)
    estado_label = serializers.CharField(source="get_estado_display", read_only=True)
    revisado_por_username = serializers.CharField(
        source="revisado_por.username", read_only=True, default=""
    )
    codigo_corregido = serializers.CharField(
        source="sugerencia_correccion", read_only=True
    )

    class Meta:
        model = CodigoCIE11NoResuelto
        fields = [
            "id",
            "lote",
            "lote_id",
            "codigo_crudo",
            "codigo_normalizado",
            "frecuencia",
            "ejemplos_json",
            "estado",
            "estado_label",
            "sugerencia_correccion",
            "codigo_corregido",
            "revisado_por",
            "revisado_por_username",
            "revisado_en",
            "creado_en",
            "actualizado_en",
        ]
        read_only_fields = [
            "id",
            "lote",
            "lote_id",
            "codigo_crudo",
            "codigo_normalizado",
            "frecuencia",
            "ejemplos_json",
            "revisado_por",
            "revisado_en",
            "creado_en",
            "actualizado_en",
        ]

    def validate_estado(self, value):
        validos = {c[0] for c in CodigoCIE11NoResuelto.ESTADO_CHOICES}
        if value not in validos:
            raise serializers.ValidationError(
                "Estado no válido. Use PENDIENTE, CORREGIDO o DESCARTADO."
            )
        return value
