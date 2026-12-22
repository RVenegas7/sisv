"""Pruebas del comando `procesar_codificacion_legacy` (Fase 3)."""

from __future__ import annotations

from datetime import date
from io import StringIO
from unittest.mock import patch

from django.core.management import call_command
from django.test import TestCase

from catalogos.models import CIE11
from codificacion_oms.models import (
    CodigoCIE11NoResuelto,
    LoteCodificacionOMS,
    ResultadoCodificacionOMS,
)
from codificacion_oms.services.oms_icd_service import OmsConexionError, OmsIcdService
from registros.models import Defuncion, DefuncionCausa, FichaVigilancia, Nacimiento


def _resolucion_ok(codigo="BA41.Z", titulo="Infarto", fuente="MAPEO_CIE10"):
    return {
        "codigo": codigo,
        "titulo": titulo,
        "fuente": fuente,
        "codigo_sanitizado": codigo,
        "clasificacion_sanitizacion": "CIE10_DETECTADO",
        "errores_sanitizacion": [],
        "mapeo": {"codigo": codigo, "tipo": "EXA"} if fuente == "MAPEO_CIE10" else None,
        "autocode": None,
        "validacion": {"valido": True, "codigo": codigo},
        "piezas": [],
        "no_resuelto": None,
    }


def _doris_ok(codigo="BA41.Z"):
    return {
        "ok": True,
        "rechazado": False,
        "causa_basica_codigo": codigo,
        "causa_basica_tallo": codigo,
        "causa_basica_uri": "",
        "error": "",
        "warning": "",
        "reglas_sp_m": [{"regla": "SP1", "aplicada": True, "detalle": "SP1: ok"}],
        "reporte": "SP1: ok",
        "reporte_tabular": "SP1;True;;BA41.Z;;SP1: ok",
        "respuesta_cruda": {"code": codigo},
        "certificado_enviado": {},
    }


class ProcesarCodificacionLegacyTests(TestCase):
    def _defuncion(self, numero="LEG-1", **extra):
        datos = {
            "registro_numero": numero,
            "fallecido_nombres": "JUAN",
            "fallecido_apellidos": "PEREZ",
            "fecha_evento": date(2026, 1, 1),
            "sexo": "M",
            "edad": 65,
            "edad_unidad": "ANIOS",
        }
        datos.update(extra)
        return Defuncion.objects.create(**datos)

    def _causa(self, defuncion, codigo="I21.9", texto="Infarto agudo del miocardio"):
        return DefuncionCausa.objects.create(
            defuncion=defuncion,
            parte="I",
            linea="a",
            orden_en_linea=1,
            texto_medico=texto,
            sistema_cie="CIE11"
            if len(codigo.split(".")[0]) == 4 or codigo[:1].isdigit()
            else "CIE10",
            codigo_cluster=codigo,
            es_causa_basica=True,
        )

    @patch.object(OmsIcdService, "procesar_doris")
    @patch.object(OmsIcdService, "resolver_morbilidad")
    @patch.object(OmsIcdService, "mapear_cie10", return_value=None)
    def test_dry_run_no_escribe_en_bd(self, _mapeo, mock_resolver, mock_doris):
        mock_resolver.return_value = _resolucion_ok()
        mock_doris.return_value = _doris_ok()
        d = self._defuncion(cie10_legacy="I21.9")
        self._causa(d)

        salida = StringIO()
        call_command(
            "procesar_codificacion_legacy",
            "--dry-run",
            "--limite=5",
            stdout=salida,
        )
        texto = salida.getvalue()
        self.assertIn("DRY-RUN", texto)
        self.assertIn("BA41.Z", texto)
        self.assertEqual(LoteCodificacionOMS.objects.count(), 0)
        self.assertEqual(ResultadoCodificacionOMS.objects.count(), 0)
        self.assertEqual(CodigoCIE11NoResuelto.objects.count(), 0)

    @patch.object(OmsIcdService, "procesar_doris")
    @patch.object(OmsIcdService, "resolver_morbilidad")
    @patch.object(OmsIcdService, "mapear_cie10", return_value=None)
    def test_ejecucion_guarda_lote_resultado_y_contadores(
        self, _mapeo, mock_resolver, mock_doris
    ):
        mock_resolver.return_value = _resolucion_ok()
        mock_doris.return_value = _doris_ok()
        d = self._defuncion(cie10_legacy="I21.9")
        self._causa(d)

        salida = StringIO()
        call_command(
            "procesar_codificacion_legacy",
            "--limite=5",
            stdout=salida,
        )
        self.assertEqual(LoteCodificacionOMS.objects.count(), 1)
        lote = LoteCodificacionOMS.objects.get()
        self.assertEqual(lote.estado, LoteCodificacionOMS.ESTADO_COMPLETADO)
        self.assertEqual(lote.tipo, LoteCodificacionOMS.TIPO_MORTALIDAD)
        self.assertEqual(lote.total, 1)
        self.assertEqual(lote.procesados, 1)
        self.assertEqual(lote.corregidos, 1)
        self.assertEqual(lote.errores, 0)
        self.assertEqual(lote.discrepancias, 0)

        res = ResultadoCodificacionOMS.objects.get()
        self.assertEqual(res.modulo, ResultadoCodificacionOMS.MODULO_DEFUNCION)
        self.assertEqual(res.objeto_clave, f"defuncion:{d.id}")
        self.assertEqual(res.codigo_cie11_doris, "BA41.Z")
        self.assertEqual(res.estado_validacion, ResultadoCodificacionOMS.ESTADO_VALIDADO)
        self.assertTrue(res.es_vigente)
        self.assertFalse(res.discrepancia)
        self.assertEqual(res.reglas_aplicadas_json[0]["regla"], "SP1")
        # El dato original no se toca.
        d.refresh_from_db()
        self.assertEqual(d.cie10_legacy, "I21.9")
        self.assertIsNone(d.cie11_id)

    @patch.object(OmsIcdService, "procesar_doris")
    @patch.object(OmsIcdService, "resolver_morbilidad")
    @patch.object(OmsIcdService, "mapear_cie10", return_value=None)
    def test_discrepancia_con_cie11_manual(self, _mapeo, mock_resolver, mock_doris):
        mock_resolver.return_value = _resolucion_ok("KD3B.Z")
        mock_doris.return_value = _doris_ok("KD5Z")
        cie11 = CIE11.objects.create(codigo="KD3B.Z", titulo="Muerte fetal", nivel=3)
        d = self._defuncion(cie10_legacy="P95", cie11=cie11)
        self._causa(d, codigo="KD3B.Z", texto="Muerte fetal")

        call_command(
            "procesar_codificacion_legacy",
            "--limite=5",
            stdout=StringIO(),
        )
        res = ResultadoCodificacionOMS.objects.get()
        self.assertTrue(res.discrepancia)
        self.assertEqual(res.estado_validacion, ResultadoCodificacionOMS.ESTADO_DISCREPANCIA)
        self.assertEqual(res.causa_basica_doris, "KD5Z")
        self.assertEqual(res.discrepancia_detalle["manual_codigo"], "KD3B.Z")
        self.assertEqual(LoteCodificacionOMS.objects.get().discrepancias, 1)

    @patch.object(OmsIcdService, "procesar_doris")
    @patch.object(OmsIcdService, "resolver_morbilidad")
    @patch.object(OmsIcdService, "mapear_cie10", return_value=None)
    def test_error_api_no_detiene_el_lote(self, _mapeo, mock_resolver, mock_doris):
        mock_resolver.side_effect = OmsConexionError("sin red")
        for i in range(2):
            d = self._defuncion(numero=f"LEG-ERR-{i}", cie10_legacy="I21.9")
            self._causa(d)

        call_command(
            "procesar_codificacion_legacy",
            "--limite=10",
            stdout=StringIO(),
        )
        self.assertEqual(ResultadoCodificacionOMS.objects.count(), 2)
        self.assertEqual(
            ResultadoCodificacionOMS.objects.filter(
                estado_validacion=ResultadoCodificacionOMS.ESTADO_ERROR_API
            ).count(),
            2,
        )
        lote = LoteCodificacionOMS.objects.get()
        self.assertEqual(lote.procesados, 2)
        self.assertEqual(lote.errores, 2)
        self.assertEqual(lote.estado, LoteCodificacionOMS.ESTADO_COMPLETADO)
        mock_doris.assert_not_called()

    @patch.object(OmsIcdService, "procesar_doris")
    @patch.object(OmsIcdService, "resolver_morbilidad")
    @patch.object(OmsIcdService, "mapear_cie10", return_value=None)
    def test_codigo_no_resuelto_alimenta_tabla(
        self, _mapeo, mock_resolver, mock_doris
    ):
        mock_resolver.return_value = {
            "codigo": "",
            "titulo": "",
            "fuente": "",
            "codigo_sanitizado": "",
            "clasificacion_sanitizacion": "INVALIDO_REQUIERE_REVISION_HUMANA",
            "errores_sanitizacion": ["CODIGO_NO_RECONOCIDO"],
            "mapeo": None,
            "autocode": None,
            "validacion": None,
            "piezas": [],
            "no_resuelto": {
                "codigo_crudo": "ZZZ.9",
                "codigo_normalizado": "ZZZ.9",
                "texto": "Diagnóstico raro",
                "errores": ["CODIGO_NO_RECONOCIDO"],
                "clasificacion": "INVALIDO_REQUIERE_REVISION_HUMANA",
            },
        }
        mock_doris.return_value = {
            **_doris_ok(""),
            "ok": False,
            "rechazado": True,
            "error": "No se pudo asignar ningún código válido de la CIE-11",
        }
        d = self._defuncion(cie10_legacy="ZZZ.9")
        self._causa(d, codigo="ZZZ.9", texto="Diagnóstico raro")

        call_command(
            "procesar_codificacion_legacy",
            "--limite=5",
            stdout=StringIO(),
        )
        res = ResultadoCodificacionOMS.objects.get()
        self.assertEqual(res.estado_validacion, ResultadoCodificacionOMS.ESTADO_REVISION)
        nr = CodigoCIE11NoResuelto.objects.get()
        self.assertEqual(nr.codigo_normalizado, "ZZZ.9")
        self.assertEqual(nr.frecuencia, 1)
        self.assertEqual(nr.lote_id, LoteCodificacionOMS.objects.get().id)
        self.assertEqual(nr.ejemplos_json[0]["clave"], f"defuncion:{d.id}")

    @patch.object(OmsIcdService, "procesar_doris")
    @patch.object(OmsIcdService, "resolver_morbilidad")
    @patch.object(OmsIcdService, "mapear_cie10", return_value=None)
    def test_lote_existente_se_reutiliza(self, _mapeo, mock_resolver, mock_doris):
        mock_resolver.return_value = _resolucion_ok()
        mock_doris.return_value = _doris_ok()
        lote = LoteCodificacionOMS.objects.create(
            tipo=LoteCodificacionOMS.TIPO_MORTALIDAD
        )
        d = self._defuncion(cie10_legacy="I21.9")
        self._causa(d)

        call_command(
            "procesar_codificacion_legacy",
            f"--lote={lote.id}",
            "--limite=5",
            stdout=StringIO(),
        )
        self.assertEqual(LoteCodificacionOMS.objects.count(), 1)
        lote.refresh_from_db()
        self.assertEqual(lote.total, 1)
        self.assertEqual(lote.estado, LoteCodificacionOMS.ESTADO_COMPLETADO)

    @patch.object(OmsIcdService, "procesar_doris")
    @patch.object(OmsIcdService, "resolver_morbilidad")
    @patch.object(OmsIcdService, "mapear_cie10", return_value=None)
    def test_solo_pendientes_filtra(self, _mapeo, mock_resolver, mock_doris):
        mock_resolver.return_value = _resolucion_ok()
        mock_doris.return_value = _doris_ok()
        d1 = self._defuncion(
            numero="LEG-PEND-1", cie10_legacy="I21.9", codificacion_pendiente=True
        )
        self._causa(d1)
        d2 = self._defuncion(
            numero="LEG-PEND-2", cie10_legacy="I21.9", codificacion_pendiente=False
        )
        self._causa(d2)

        call_command(
            "procesar_codificacion_legacy",
            "--dry-run",
            "--solo-pendientes",
            "--limite=10",
            stdout=StringIO(),
        )
        self.assertEqual(mock_doris.call_count, 1)
        self.assertEqual(mock_doris.call_args.kwargs["clave"], "LEG-PEND-1")

    @patch.object(OmsIcdService, "resolver_morbilidad")
    @patch.object(OmsIcdService, "mapear_cie10", return_value=None)
    def test_ficha_usa_texto_y_no_escribe_en_dry_run(self, _mapeo, mock_resolver):
        mock_resolver.return_value = _resolucion_ok("1A40.Z", "Diarrea", "AUTOCODE")
        f = FichaVigilancia.objects.create(
            codigo_notificacion="LEG-MMI-1",
            nombre_evento="Caso de mortalidad materno-infantil (legacy)",
            fecha_notificacion=date(2026, 1, 1),
            fecha_evento=date(2026, 1, 1),
            paciente_nombres="ANA",
            paciente_apellidos="LOPEZ",
            sintomas="Diarrea",
            nota="Edad: 1 Días",
        )
        call_command(
            "procesar_codificacion_legacy",
            "--modelo=ficha",
            "--dry-run",
            "--limite=5",
            stdout=StringIO(),
        )
        mock_resolver.assert_called_once()
        self.assertEqual(mock_resolver.call_args.kwargs["codigo"], "")
        self.assertIn("Diarrea", mock_resolver.call_args.kwargs["texto"])
        self.assertEqual(ResultadoCodificacionOMS.objects.count(), 0)
        _ = f

    @patch.object(OmsIcdService, "resolver_morbilidad")
    @patch.object(OmsIcdService, "mapear_cie10", return_value=None)
    def test_nacimiento_solo_procesa_si_tiene_codigo(self, _mapeo, mock_resolver):
        mock_resolver.return_value = _resolucion_ok("KD5Z", "Afección perinatal", "MAPEO_CIE10")
        con_codigo = Nacimiento.objects.create(
            registro_numero="NAC-1",
            fecha_evento=date(2026, 1, 1),
            madre_nombres="MARIA",
            madre_apellidos="GOMEZ",
            madre_cedula="V-1",
            madre_edad=25,
            cie10_legacy="P95.X",
        )
        Nacimiento.objects.create(
            registro_numero="NAC-2",
            fecha_evento=date(2026, 1, 1),
            madre_nombres="LUISA",
            madre_apellidos="DIAZ",
            madre_cedula="V-2",
            madre_edad=30,
        )
        call_command(
            "procesar_codificacion_legacy",
            "--modelo=nacimiento",
            "--dry-run",
            "--limite=5",
            stdout=StringIO(),
        )
        self.assertEqual(mock_resolver.call_count, 1)
        self.assertEqual(mock_resolver.call_args.kwargs["codigo"], "P95.X")
        _ = con_codigo
