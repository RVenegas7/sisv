"""Modelos de auditoría y resultados de la codificación automatizada OMS.

Estas tablas son **nuevas y separadas** de los modelos operativos de SISV
(`registros.Defuncion`, `registros.FichaVigilancia`, `registros.Nacimiento`).
Nunca escriben `cie10`, `cie11`, `sugerencia_*`, `codificado_por/en` ni tocan
el espejo `sismai` u Oracle: conservan el valor crudo original y el resultado
automatizado para auditoría humana (fases §52 y §60 de PENDIENTES.md).
"""

from django.conf import settings
from django.db import models
from django.db.models import Q


class LoteCodificacionOMS(models.Model):
    TIPO_MORTALIDAD = "MORTALIDAD"
    TIPO_MORBILIDAD = "MORBILIDAD"
    TIPO_MIXTO = "MIXTO"
    TIPO_CHOICES = [
        (TIPO_MORTALIDAD, "Mortalidad (DORIS)"),
        (TIPO_MORBILIDAD, "Morbilidad (autocode/búsqueda)"),
        (TIPO_MIXTO, "Mortalidad y morbilidad"),
    ]

    ORIGEN_ESPEJO = "ESPEJO_POSTGRES"
    ORIGEN_ORACLE = "ORACLE_DIRECTO"
    ORIGEN_CHOICES = [
        (ORIGEN_ESPEJO, "Espejo PostgreSQL (sismai)"),
        (ORIGEN_ORACLE, "Oracle legacy (solo lectura)"),
    ]

    ESTADO_PENDIENTE = "PENDIENTE"
    ESTADO_EN_PROCESO = "EN_PROCESO"
    ESTADO_COMPLETADO = "COMPLETADO"
    ESTADO_ERROR = "ERROR"
    ESTADO_CHOICES = [
        (ESTADO_PENDIENTE, "Pendiente"),
        (ESTADO_EN_PROCESO, "En proceso"),
        (ESTADO_COMPLETADO, "Completado"),
        (ESTADO_ERROR, "Con error"),
    ]

    tipo = models.CharField("Tipo", max_length=12, choices=TIPO_CHOICES)
    origen_datos = models.CharField(
        "Origen de datos", max_length=16, choices=ORIGEN_CHOICES, default=ORIGEN_ESPEJO
    )
    estado = models.CharField(
        "Estado", max_length=12, choices=ESTADO_CHOICES, default=ESTADO_PENDIENTE, db_index=True
    )
    dry_run = models.BooleanField("Simulación (dry-run)", default=False)
    parametros_json = models.JSONField("Parámetros del lote", null=True, blank=True)
    total = models.PositiveIntegerField("Total", default=0)
    procesados = models.PositiveIntegerField("Procesados", default=0)
    corregidos = models.PositiveIntegerField("Corregidos", default=0)
    invalidos = models.PositiveIntegerField("Inválidos", default=0)
    discrepancias = models.PositiveIntegerField("Discrepancias", default=0)
    errores = models.PositiveIntegerField("Errores", default=0)
    iniciado_en = models.DateTimeField("Iniciado en", null=True, blank=True)
    terminado_en = models.DateTimeField("Terminado en", null=True, blank=True)
    creado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
        verbose_name="Creado por",
    )
    log = models.TextField("Bitácora", blank=True, default="")
    creado_en = models.DateTimeField("Creado en", auto_now_add=True)
    actualizado_en = models.DateTimeField("Actualizado en", auto_now=True)

    class Meta:
        verbose_name = "Lote de codificación OMS"
        verbose_name_plural = "Lotes de codificación OMS"
        ordering = ["-creado_en", "-id"]
        indexes = [
            models.Index(fields=["estado", "tipo"], name="ix_lote_oms_estado_tipo"),
        ]

    def __str__(self):
        return f"Lote #{self.pk} {self.tipo} ({self.estado})"


class ResultadoCodificacionOMS(models.Model):
    MODULO_DEFUNCION = "DEFUNCION"
    MODULO_FICHA = "FICHA"
    MODULO_NACIMIENTO = "NACIMIENTO"
    MODULO_CHOICES = [
        (MODULO_DEFUNCION, "Defunción"),
        (MODULO_FICHA, "Ficha de vigilancia"),
        (MODULO_NACIMIENTO, "Nacimiento"),
    ]

    CLASIFICACION_CIE11_VALIDO = "CIE11_VALIDO"
    CLASIFICACION_CIE11_CORREGIDO = "CIE11_CORREGIDO_SINTAXIS"
    CLASIFICACION_CIE10 = "CIE10_DETECTADO"
    CLASIFICACION_TEXTO = "TEXTO_LIBRE"
    CLASIFICACION_INVALIDO = "INVALIDO_REQUIERE_REVISION_HUMANA"
    CLASIFICACION_CHOICES = [
        (CLASIFICACION_CIE11_VALIDO, "CIE-11 válido"),
        (CLASIFICACION_CIE11_CORREGIDO, "CIE-11 corregido en sintaxis"),
        (CLASIFICACION_CIE10, "CIE-10 detectado"),
        (CLASIFICACION_TEXTO, "Texto libre"),
        (CLASIFICACION_INVALIDO, "Inválido: requiere revisión humana"),
    ]

    ESTADO_PENDIENTE = "PENDIENTE"
    ESTADO_VALIDADO = "VALIDADO_AUTOMATICO"
    ESTADO_DISCREPANCIA = "DISCREPANCIA"
    ESTADO_REVISION = "REQUIERE_REVISION_HUMANA"
    ESTADO_ERROR_API = "ERROR_API"
    ESTADO_VALIDACION_CHOICES = [
        (ESTADO_PENDIENTE, "Pendiente"),
        (ESTADO_VALIDADO, "Validado automáticamente"),
        (ESTADO_DISCREPANCIA, "Discrepancia con la codificación manual"),
        (ESTADO_REVISION, "Requiere revisión humana"),
        (ESTADO_ERROR_API, "Error de API"),
    ]

    ORIGEN_ESPEJO = LoteCodificacionOMS.ORIGEN_ESPEJO
    ORIGEN_ORACLE = LoteCodificacionOMS.ORIGEN_ORACLE
    ORIGEN_CHOICES = LoteCodificacionOMS.ORIGEN_CHOICES

    lote = models.ForeignKey(
        LoteCodificacionOMS,
        on_delete=models.PROTECT,
        related_name="resultados",
        verbose_name="Lote",
    )
    modulo = models.CharField("Módulo", max_length=12, choices=MODULO_CHOICES, db_index=True)
    objeto_clave = models.CharField(
        "Clave del objeto", max_length=64, db_index=True,
        help_text="Identificador estable del registro origen (p. ej. defuncion:123).",
    )
    defuncion = models.ForeignKey(
        "registros.Defuncion",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="resultados_codificacion_oms",
        verbose_name="Defunción",
    )
    ficha = models.ForeignKey(
        "registros.FichaVigilancia",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="resultados_codificacion_oms",
        verbose_name="Ficha de vigilancia",
    )
    nacimiento = models.ForeignKey(
        "registros.Nacimiento",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="resultados_codificacion_oms",
        verbose_name="Nacimiento",
    )

    codigo_original_legacy = models.TextField("Código original legacy (intacto)", blank=True, default="")
    datos_origen_json = models.JSONField("Datos origen (snapshot)", null=True, blank=True)
    codigo_normalizado_pre_api = models.CharField(
        "Código normalizado antes de la API", max_length=120, blank=True, default=""
    )
    clasificacion_sanitizacion = models.CharField(
        "Clasificación de sanitización",
        max_length=36,
        choices=CLASIFICACION_CHOICES,
        blank=True,
        default="",
        db_index=True,
    )
    codigo_cie11_doris = models.CharField(
        "Código CIE-11 DORIS (tallo o clúster)", max_length=120, blank=True, default=""
    )
    titulo_cie11_doris = models.CharField(
        "Título CIE-11 DORIS", max_length=500, blank=True, default=""
    )
    causa_basica_doris = models.CharField(
        "Causa básica DORIS", max_length=120, blank=True, default=""
    )
    causa_basica_titulo = models.CharField(
        "Título de la causa básica DORIS", max_length=500, blank=True, default=""
    )
    reglas_aplicadas_json = models.JSONField("Reglas SP/M aplicadas", null=True, blank=True)
    respuesta_api_json = models.JSONField("Respuesta completa de la API OMS", null=True, blank=True)
    estado_validacion = models.CharField(
        "Estado de validación",
        max_length=24,
        choices=ESTADO_VALIDACION_CHOICES,
        default=ESTADO_PENDIENTE,
        db_index=True,
    )
    discrepancia = models.BooleanField("¿Discrepancia con la codificación manual?", default=False, db_index=True)
    discrepancia_detalle = models.JSONField("Detalle de la discrepancia", null=True, blank=True)
    log_errores_transcripcion = models.JSONField("Errores de transcripción detectados", null=True, blank=True)
    es_vigente = models.BooleanField("Es el resultado vigente", default=True, db_index=True)
    origen_dato = models.CharField(
        "Origen del dato", max_length=16, choices=ORIGEN_CHOICES, default=ORIGEN_ESPEJO
    )
    procesado_en = models.DateTimeField("Procesado en", null=True, blank=True)
    actualizado_en = models.DateTimeField("Actualizado en", auto_now=True)

    class Meta:
        verbose_name = "Resultado de codificación OMS"
        verbose_name_plural = "Resultados de codificación OMS"
        ordering = ["-procesado_en", "-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["lote", "modulo", "objeto_clave"],
                name="uq_resultado_oms_lote_objeto",
            ),
            models.UniqueConstraint(
                fields=["modulo", "objeto_clave"],
                condition=Q(es_vigente=True),
                name="uq_resultado_oms_vigente",
            ),
            models.CheckConstraint(
                condition=(
                    (Q(defuncion__isnull=False) & Q(ficha__isnull=True) & Q(nacimiento__isnull=True))
                    | (Q(defuncion__isnull=True) & Q(ficha__isnull=False) & Q(nacimiento__isnull=True))
                    | (Q(defuncion__isnull=True) & Q(ficha__isnull=True) & Q(nacimiento__isnull=False))
                    | (Q(defuncion__isnull=True) & Q(ficha__isnull=True) & Q(nacimiento__isnull=True))
                ),
                name="chk_resultado_oms_un_solo_objeto",
            ),
        ]
        indexes = [
            models.Index(fields=["estado_validacion", "modulo"], name="ix_res_oms_estado_mod"),
            models.Index(fields=["clasificacion_sanitizacion"], name="ix_res_oms_clasif"),
            models.Index(fields=["modulo", "objeto_clave"], name="ix_res_oms_mod_clave"),
        ]

    def __str__(self):
        return f"{self.modulo} {self.objeto_clave} → {self.codigo_cie11_doris or '—'}"


class CodigoCIE11NoResuelto(models.Model):
    ESTADO_PENDIENTE = "PENDIENTE"
    ESTADO_CORREGIDO = "CORREGIDO"
    ESTADO_DESCARTADO = "DESCARTADO"
    ESTADO_CHOICES = [
        (ESTADO_PENDIENTE, "Pendiente"),
        (ESTADO_CORREGIDO, "Corregido"),
        (ESTADO_DESCARTADO, "Descartado"),
    ]

    lote = models.ForeignKey(
        LoteCodificacionOMS,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="codigos_no_resueltos",
        verbose_name="Lote",
    )
    codigo_crudo = models.CharField("Código crudo", max_length=120)
    codigo_normalizado = models.CharField("Código normalizado", max_length=120, unique=True)
    frecuencia = models.PositiveIntegerField("Frecuencia", default=0)
    ejemplos_json = models.JSONField("Ejemplos de registros", null=True, blank=True)
    estado = models.CharField(
        "Estado", max_length=12, choices=ESTADO_CHOICES, default=ESTADO_PENDIENTE, db_index=True
    )
    sugerencia_correccion = models.CharField(
        "Sugerencia de corrección", max_length=120, blank=True, default=""
    )
    revisado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
        verbose_name="Revisado por",
    )
    revisado_en = models.DateTimeField("Revisado en", null=True, blank=True)
    creado_en = models.DateTimeField("Creado en", auto_now_add=True)
    actualizado_en = models.DateTimeField("Actualizado en", auto_now=True)

    class Meta:
        verbose_name = "Código CIE-11 no resuelto"
        verbose_name_plural = "Códigos CIE-11 no resueltos"
        ordering = ["-frecuencia", "codigo_normalizado"]

    def __str__(self):
        return f"{self.codigo_normalizado} ({self.frecuencia})"
