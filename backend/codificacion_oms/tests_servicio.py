"""Pruebas del cliente ICD-API de la OMS (Fase 3)."""

from __future__ import annotations

import json
import urllib.error
from datetime import date
from unittest.mock import patch

from django.test import SimpleTestCase, TestCase

from catalogos.models import CIE10, CIE11, MapeoCIE
from codificacion_oms.services.oms_icd_service import (
    OmsConexionError,
    OmsIcdService,
    OmsRecursoNoEncontrado,
    OmsRespuestaError,
    OmsTimeoutError,
    calcular_edad_iso_desde_fechas,
    construir_certificado_doris,
    formatear_edad_iso,
    mapear_sexo_doris,
    parsear_reglas_doris,
)


class _FakeResponse:
    def __init__(self, payload, status=200):
        self._payload = payload
        self.status = status

    def read(self):
        if isinstance(self._payload, bytes):
            return self._payload
        return json.dumps(self._payload).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class HelpersDorisTests(SimpleTestCase):
    def test_formatear_edad_iso(self):
        self.assertEqual(formatear_edad_iso(65, "ANIOS"), "P65Y")
        self.assertEqual(formatear_edad_iso(6, "MESES"), "P6M")
        self.assertEqual(formatear_edad_iso(15, "DIAS"), "P15D")
        self.assertEqual(formatear_edad_iso(3, "HORAS"), "PT3H")
        self.assertEqual(formatear_edad_iso(None, "ANIOS"), "")
        self.assertEqual(formatear_edad_iso(-1, "ANIOS"), "")

    def test_calcular_edad_iso_desde_fechas(self):
        self.assertEqual(
            calcular_edad_iso_desde_fechas(date(2020, 1, 1), date(2020, 1, 11)),
            "P10D",
        )
        self.assertEqual(
            calcular_edad_iso_desde_fechas(date(2020, 1, 1), date(2020, 7, 1)),
            "P6M",
        )
        self.assertEqual(
            calcular_edad_iso_desde_fechas(date(1950, 1, 1), date(2020, 1, 1)),
            "P70Y",
        )
        self.assertEqual(
            calcular_edad_iso_desde_fechas(None, date(2020, 1, 1)), ""
        )

    def test_mapear_sexo_doris(self):
        self.assertEqual(mapear_sexo_doris("M"), 1)
        self.assertEqual(mapear_sexo_doris("F"), 2)
        self.assertEqual(mapear_sexo_doris("I"), 9)
        self.assertEqual(mapear_sexo_doris(""), 9)

    def test_construir_certificado_doris_parte_i_y_ii(self):
        cert = construir_certificado_doris(
            clave="LEG-1",
            parte_i={
                "a": [{"codigo": "BA41.Z", "texto": "Infarto"}],
                "b": [{"codigo": "BA00.Z", "texto": "HTA"}],
                "c": [],
                "d": [],
            },
            parte_ii=[{"codigo": "5A11", "texto": "Diabetes"}],
            sexo="M",
            edad=65,
            unidad_edad="ANIOS",
            fecha_nacimiento=date(1950, 1, 1),
            fecha_evento=date(2020, 1, 1),
        )
        self.assertEqual(cert["CertificateKey"], "LEG-1")
        self.assertEqual(cert["ICDVersion"], "ICD11")
        self.assertEqual(cert["AdministrativeData"]["Sex"], 1)
        self.assertEqual(cert["AdministrativeData"]["EstimatedAge"], "P65Y")
        self.assertEqual(len(cert["Part1"]), 2)
        self.assertEqual(cert["Part1"][0]["Conditions"][0]["Code"], "BA41.Z")
        self.assertEqual(cert["Part2"]["Conditions"][0]["Code"], "5A11")

    def test_parsear_reglas_doris_tabular_y_reporte(self):
        tabular = (
            "SP1;True;;BA41.Z;8B00.Z;SP1: es la única afección reportada\n"
            "M1;False;;BA41.Z;;M1: no aplica\n"
            "texto sin regla\n"
        )
        reglas = parsear_reglas_doris("", tabular)
        self.assertEqual([r["regla"] for r in reglas], ["SP1", "M1"])
        self.assertTrue(reglas[0]["aplicada"])
        self.assertFalse(reglas[1]["aplicada"])
        self.assertEqual(reglas[0]["detalle"], "SP1: es la única afección reportada")

        reglas_reporte = parsear_reglas_doris(
            "SP1: único código\nM2: no aplicable.\n", ""
        )
        self.assertEqual([r["regla"] for r in reglas_reporte], ["SP1", "M2"])
        self.assertTrue(reglas_reporte[0]["aplicada"])
        self.assertFalse(reglas_reporte[1]["aplicada"])


class OmsIcdServiceHttpTests(SimpleTestCase):
    def setUp(self):
        self.service = OmsIcdService(
            base_url="http://icd-api:80",
            reintentos=2,
            pausa_reintento=0,
            timeout=1,
        )

    @patch("codificacion_oms.services.oms_icd_service.urllib.request.urlopen")
    def test_request_json_reintenta_timeout_y_luego_ok(self, mock_urlopen):
        mock_urlopen.side_effect = [
            TimeoutError("timed out"),
            TimeoutError("timed out"),
            _FakeResponse({"ok": True}),
        ]
        with patch("codificacion_oms.services.oms_icd_service.time.sleep"):
            data = self.service._request_json("GET", "http://icd-api:80/x")
        self.assertEqual(data, {"ok": True})
        self.assertEqual(mock_urlopen.call_count, 3)

    @patch("codificacion_oms.services.oms_icd_service.urllib.request.urlopen")
    def test_request_json_timeout_agotado(self, mock_urlopen):
        mock_urlopen.side_effect = TimeoutError("timed out")
        with patch("codificacion_oms.services.oms_icd_service.time.sleep"):
            with self.assertRaises(OmsTimeoutError):
                self.service._request_json("GET", "http://icd-api:80/x")
        self.assertEqual(mock_urlopen.call_count, 3)

    @patch("codificacion_oms.services.oms_icd_service.urllib.request.urlopen")
    def test_request_json_conexion_rechazada(self, mock_urlopen):
        mock_urlopen.side_effect = urllib.error.URLError("Connection refused")
        with patch("codificacion_oms.services.oms_icd_service.time.sleep"):
            with self.assertRaises(OmsConexionError):
                self.service._request_json("GET", "http://icd-api:80/x")

    @patch("codificacion_oms.services.oms_icd_service.urllib.request.urlopen")
    def test_http_404_es_recurso_no_encontrado(self, mock_urlopen):
        mock_urlopen.side_effect = urllib.error.HTTPError(
            "http://icd-api:80/x", 404, "Not Found", {}, None
        )
        with self.assertRaises(OmsRecursoNoEncontrado):
            self.service._request_json("GET", "http://icd-api:80/x")

    @patch("codificacion_oms.services.oms_icd_service.urllib.request.urlopen")
    def test_http_400_es_respuesta_error_sin_reintento(self, mock_urlopen):
        mock_urlopen.side_effect = urllib.error.HTTPError(
            "http://icd-api:80/x", 400, "Bad Request", {}, None
        )
        with self.assertRaises(OmsRespuestaError):
            self.service._request_json("GET", "http://icd-api:80/x")
        self.assertEqual(mock_urlopen.call_count, 1)

    @patch("codificacion_oms.services.oms_icd_service.urllib.request.urlopen")
    def test_json_invalido_es_respuesta_error(self, mock_urlopen):
        mock_urlopen.return_value = _FakeResponse(b"no-es-json")
        with self.assertRaises(OmsRespuestaError):
            self.service._request_json("GET", "http://icd-api:80/x")

    @patch("codificacion_oms.services.oms_icd_service.urllib.request.urlopen")
    def test_procesar_doris_envia_certificado_y_parsea_respuesta(self, mock_urlopen):
        mock_urlopen.return_value = _FakeResponse(
            {
                "code": "BA41.Z",
                "stemCode": "BA41.Z",
                "uri": "http://id.who.int/icd/release/11/mms/1",
                "report": "SP1: único",
                "tabularReport": "SP1;True;;BA41.Z;;SP1: único",
                "reject": False,
            }
        )
        res = self.service.procesar_doris(
            clave="LEG-1",
            parte_i={"a": [{"codigo": "BA41.Z", "texto": "Infarto"}]},
            sexo="M",
            edad=65,
            unidad_edad="ANIOS",
        )
        self.assertTrue(res["ok"])
        self.assertEqual(res["causa_basica_codigo"], "BA41.Z")
        self.assertEqual(res["reglas_sp_m"][0]["regla"], "SP1")
        req = mock_urlopen.call_args.args[0]
        body = json.loads(req.data.decode("utf-8"))
        self.assertEqual(body["CertificateKey"], "LEG-1")
        self.assertEqual(body["Part1"][0]["Conditions"][0]["Code"], "BA41.Z")

    @patch("codificacion_oms.services.oms_icd_service.urllib.request.urlopen")
    def test_validar_codigo_404_devuelve_invalido(self, mock_urlopen):
        mock_urlopen.side_effect = urllib.error.HTTPError(
            "http://icd-api:80/x", 404, "Not Found", {}, None
        )
        res = self.service.validar_codigo_cie11("ZZZ.9")
        self.assertFalse(res["valido"])
        self.assertEqual(res["http_status"], 404)

    @patch("codificacion_oms.services.oms_icd_service.urllib.request.urlopen")
    def test_autocodificar_texto(self, mock_urlopen):
        mock_urlopen.return_value = _FakeResponse(
            {
                "theCode": "BA41.Z",
                "matchingText": "Infarto agudo del miocardio",
                "matchScore": 0.92,
                "matchLevel": 1,
                "foundationURI": "http://id.who.int/icd/entity/1",
                "linearizationURI": "http://id.who.int/icd/release/11/mms/1",
            }
        )
        res = self.service.autocodificar_texto("infarto agudo")
        self.assertEqual(res["codigo"], "BA41.Z")
        self.assertEqual(res["match_score"], 0.92)
        self.assertIn("searchText=infarto+agudo", mock_urlopen.call_args.args[0].full_url)


class OmsIcdServiceMapeoTests(TestCase):
    def setUp(self):
        self.service = OmsIcdService(
            base_url="http://icd-api:80",
            reintentos=0,
            pausa_reintento=0,
        )
        self.cie10 = CIE10.objects.create(
            codigo="C61", descripcion="Tumor maligno de la próstata"
        )
        self.cie11 = CIE11.objects.create(
            codigo="2C82.Z", titulo="Tumor maligno de la próstata", nivel=3
        )
        MapeoCIE.objects.create(
            cie10=self.cie10, cie11=self.cie11, tipo=MapeoCIE.TIPO_EXACTO
        )

    def test_mapear_cie10_exacto(self):
        res = self.service.mapear_cie10("C61")
        self.assertEqual(res["codigo"], "2C82.Z")
        self.assertEqual(res["tipo"], "EXA")

    def test_mapear_cie10_con_sufijo_x_legacy(self):
        res = self.service.mapear_cie10("C61.X")
        self.assertEqual(res["codigo"], "2C82.Z")
        self.assertEqual(res["codigo_catalogo_cie10"], "C61")

    def test_mapear_cie10_sin_mapeo(self):
        self.assertIsNone(self.service.mapear_cie10("ZZZ.9"))

    @patch.object(OmsIcdService, "validar_codigo_cie11")
    def test_resolver_morbilidad_cie10_mapeado(self, mock_validar):
        mock_validar.return_value = {"valido": True, "codigo": "2C82.Z"}
        res = self.service.resolver_morbilidad(codigo="C61.X")
        self.assertEqual(res["codigo"], "2C82.Z")
        self.assertEqual(res["fuente"], "MAPEO_CIE10")

    @patch.object(OmsIcdService, "validar_codigo_cie11")
    def test_resolver_morbilidad_cie11_valido(self, mock_validar):
        mock_validar.return_value = {"valido": True, "codigo": "2C82.Z"}
        res = self.service.resolver_morbilidad(codigo="2C82.Z")
        self.assertEqual(res["codigo"], "2C82.Z")
        self.assertEqual(res["fuente"], "CODEINFO")

    @patch.object(OmsIcdService, "autocodificar_texto")
    def test_resolver_morbilidad_texto_autocode(self, mock_auto):
        mock_auto.return_value = {
            "codigo": "BA41.Z",
            "titulo": "Infarto",
            "match_score": 0.9,
        }
        res = self.service.resolver_morbilidad(texto="infarto agudo")
        self.assertEqual(res["codigo"], "BA41.Z")
        self.assertEqual(res["fuente"], "AUTOCODE")

    @patch.object(OmsIcdService, "autocodificar_texto")
    def test_resolver_morbilidad_no_resuelto(self, mock_auto):
        mock_auto.return_value = {
            "codigo": "",
            "titulo": "",
            "match_score": 0.0,
        }
        res = self.service.resolver_morbilidad(codigo="ZZZ.9", texto="texto raro")
        self.assertEqual(res["codigo"], "")
        self.assertIsNotNone(res["no_resuelto"])
        self.assertEqual(res["no_resuelto"]["codigo_crudo"], "ZZZ.9")

    @patch.object(OmsIcdService, "validar_codigo_cie11")
    def test_resolver_morbilidad_cluster_valida_piezas(self, mock_validar):
        mock_validar.side_effect = lambda c: {"valido": True, "codigo": c}
        res = self.service.resolver_morbilidad(codigo="5A11/BA41.Z")
        self.assertEqual(res["codigo"], "5A11/BA41.Z")
        self.assertEqual(res["fuente"], "CODEINFO")
        self.assertEqual(mock_validar.call_count, 2)

    @patch("codificacion_oms.services.oms_icd_service.urllib.request.urlopen")
    def test_validar_entidad_uri(self, mock_urlopen):
        mock_urlopen.return_value = _FakeResponse(
            {"id": "http://id.who.int/icd/entity/1", "title": {"@value": "Entidad"}}
        )
        res = self.service.validar_entidad(
            "http://id.who.int/icd/entity/1"
        )
        self.assertTrue(res["valido"])
        self.assertIn("/icd/entity/1", mock_urlopen.call_args.args[0].full_url)
