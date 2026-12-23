"""Pruebas de la API de auditoría de codificación OMS (Fase 4)."""

from __future__ import annotations

from datetime import date
from unittest.mock import patch

from tests_sisv import SISVBase

from codificacion_oms.models import (
    CodigoCIE11NoResuelto,
    LoteCodificacionOMS,
    ResultadoCodificacionOMS,
)
from codificacion_oms.services.oms_icd_service import OmsIcdService
from registros.models import (
    Defuncion,
    DefuncionCausa,
    FichaVigilancia,
    Nacimiento,
)


def _resolucion_ok(codigo="BA41.Z", titulo="Infarto"):
    return {
        "codigo": codigo,
        "titulo": titulo,
        "fuente": "MAPEO_CIE10",
        "codigo_sanitizado": codigo,
        "clasificacion_sanitizacion": "CIE10_DETECTADO",
        "errores_sanitizacion": [],
        "mapeo": {"codigo": codigo, "tipo": "EXA"},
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
        "reglas_sp_m": [
            {"regla": "SP1", "aplicada": True, "detalle": "SP1: ok", "columnas": []},
            {"regla": "M1", "aplicada": True, "detalle": "M1: ok", "columnas": []},
        ],
        "reporte": "SP1: ok",
        "reporte_tabular": "SP1;True;;BA41.Z;;SP1: ok",
        "respuesta_cruda": {"code": codigo},
        "certificado_enviado": {},
    }


class AuditoriaOMSApiTests(SISVBase):
    def setUp(self):
        self.lote = LoteCodificacionOMS.objects.create(
            tipo=LoteCodificacionOMS.TIPO_MORTALIDAD,
            estado=LoteCodificacionOMS.ESTADO_COMPLETADO,
            total=3,
            procesados=3,
        )
        self.def_hcb = Defuncion.objects.create(
            registro_numero="LEG-OMS-1",
            fecha_evento=date(2026, 1, 10),
            version_cie="CIE11",
            sexo="M",
            fallecido_nombres="JUAN",
            fallecido_apellidos="PEREZ",
            organizacion=self.org_hcb,
            estado="Lara",
            cie10_legacy="I21.9",
        )
        DefuncionCausa.objects.create(
            defuncion=self.def_hcb,
            parte="I",
            linea="a",
            orden_en_linea=1,
            texto_medico="Infarto agudo del miocardio",
            sistema_cie="CIE10",
            codigo_cluster="I21.9",
            es_causa_basica=True,
        )
        self.def_otro = Defuncion.objects.create(
            registro_numero="LEG-OMS-2",
            fecha_evento=date(2026, 1, 11),
            version_cie="CIE11",
            sexo="F",
            fallecido_nombres="ANA",
            fallecido_apellidos="GOMEZ",
            organizacion=self.org_otro_estado,
            estado="Falcón",
        )
        self.ficha_hcb = FichaVigilancia.objects.create(
            codigo_notificacion="FIC-OMS-1",
            fecha_notificacion=date(2026, 1, 12),
            nombre_evento="Dengue",
            fecha_evento=date(2026, 1, 12),
            paciente_nombres="LUIS",
            paciente_apellidos="DIAZ",
            organizacion=self.org_hcb,
            estado="Lara",
        )
        self.res_discrepancia = ResultadoCodificacionOMS.objects.create(
            lote=self.lote,
            modulo=ResultadoCodificacionOMS.MODULO_DEFUNCION,
            objeto_clave=f"defuncion:{self.def_hcb.id}",
            defuncion=self.def_hcb,
            codigo_original_legacy="C20.X",
            datos_origen_json={
                "cie10_legacy": "C20.X",
                "cie11": "BA41.Z",
                "manual": {
                    "fuente": "cie11",
                    "codigo_cie11": "BA41.Z",
                },
                "causas": [{"parte": "I", "linea": "a", "codigo_cluster": "C20.X"}],
            },
            codigo_normalizado_pre_api="C20.Z",
            clasificacion_sanitizacion=ResultadoCodificacionOMS.CLASIFICACION_CIE11_CORREGIDO,
            codigo_cie11_doris="CA40",
            titulo_cie11_doris="Dengue",
            causa_basica_doris="CA40",
            causa_basica_titulo="Dengue",
            reglas_aplicadas_json=[
                {"regla": "SP1", "aplicada": True, "detalle": "SP1: ok"},
                {"regla": "M1", "aplicada": True, "detalle": "M1: ok"},
            ],
            respuesta_api_json={"doris": {"ok": True}},
            estado_validacion=ResultadoCodificacionOMS.ESTADO_DISCREPANCIA,
            discrepancia=True,
            discrepancia_detalle={
                "manual_codigo": "BA41.Z",
                "manual_fuente": "cie11",
                "doris_codigo": "CA40",
                "coincide": False,
            },
            log_errores_transcripcion=[
                {
                    "parte": "I",
                    "linea": "a",
                    "codigo_crudo": "C20.X",
                    "codigo_sanitizado": "C20.Z",
                    "clasificacion": "CIE11_CORREGIDO_SINTAXIS",
                    "errores": ["SUFIJO_X_LEGACY"],
                    "resuelto": "CA40",
                    "fuente": "AUTOCODE",
                }
            ],
            es_vigente=True,
        )
        self.res_validado = ResultadoCodificacionOMS.objects.create(
            lote=self.lote,
            modulo=ResultadoCodificacionOMS.MODULO_DEFUNCION,
            objeto_clave=f"defuncion:{self.def_otro.id}",
            defuncion=self.def_otro,
            codigo_original_legacy="I21.9",
            datos_origen_json={"manual": {}},
            clasificacion_sanitizacion=ResultadoCodificacionOMS.CLASIFICACION_CIE11_VALIDO,
            codigo_cie11_doris="BA41.Z",
            titulo_cie11_doris="Infarto",
            estado_validacion=ResultadoCodificacionOMS.ESTADO_VALIDADO,
            discrepancia=False,
            es_vigente=True,
        )
        self.res_revision = ResultadoCodificacionOMS.objects.create(
            lote=self.lote,
            modulo=ResultadoCodificacionOMS.MODULO_FICHA,
            objeto_clave=f"ficha:{self.ficha_hcb.id}",
            ficha=self.ficha_hcb,
            codigo_original_legacy="",
            datos_origen_json={"nombre_evento": "Dengue"},
            clasificacion_sanitizacion=ResultadoCodificacionOMS.CLASIFICACION_TEXTO,
            estado_validacion=ResultadoCodificacionOMS.ESTADO_REVISION,
            discrepancia=False,
            es_vigente=True,
        )
        self.no_resuelto = CodigoCIE11NoResuelto.objects.create(
            lote=self.lote,
            codigo_crudo="MH16",
            codigo_normalizado="MH16",
            frecuencia=3,
            ejemplos_json=[{"clave": "defuncion:1", "registro": "LEG-OMS-1"}],
            estado=CodigoCIE11NoResuelto.ESTADO_PENDIENTE,
        )

    # ----------------------------------------------------------- permisos
    def test_requiere_permiso_de_codificacion(self):
        self.login(self.u_trans_hcb)
        r = self.client.get("/api/codificacion-oms/resumen/")
        self.assertEqual(r.status_code, 403)
        self.login(self.u_epi_regional)
        r = self.client.get("/api/codificacion-oms/resultados/")
        self.assertEqual(r.status_code, 403)
        r = self.client.patch(
            f"/api/codificacion-oms/no-resueltos/{self.no_resuelto.id}/",
            {"sugerencia_correccion": "MH16.0"},
            content_type="application/json",
        )
        self.assertEqual(r.status_code, 403)

    def test_anonimo_no_accede(self):
        self.anon_logout()
        r = self.client.get("/api/codificacion-oms/resumen/")
        self.assertIn(r.status_code, (401, 403))

    # ------------------------------------------------------------- resumen
    def test_resumen_global_y_por_alcance(self):
        self.login(self.u_cod_hcb)
        r = self.client.get("/api/codificacion-oms/resumen/")
        self.assertEqual(r.status_code, 200)
        data = r.json()["data"]
        # El codificador del HCB solo ve los resultados de su centro.
        self.assertEqual(data["total_procesados"], 2)
        self.assertEqual(data["validados_automaticos"], 0)
        self.assertEqual(data["discrepancias_detectadas"], 1)
        self.assertEqual(data["requiere_revision_humana"], 1)
        self.assertEqual(data["errores_transcripcion_corregidos"], 1)
        self.assertEqual(data["codigos_no_resueltos"], 1)
        self.assertEqual(data["codigos_no_resueltos_pendientes"], 1)
        self.assertEqual(data["total_lotes"], 1)

        self.login(self.u_admin)
        r = self.client.get("/api/codificacion-oms/resumen/")
        data = r.json()["data"]
        self.assertEqual(data["total_procesados"], 3)
        self.assertEqual(data["validados_automaticos"], 1)
        self.assertEqual(data["por_modulo"]["FICHA"], 1)

    # ---------------------------------------------------------- resultados
    def test_resultados_respeta_alcance_y_detalle_lado_a_lado(self):
        self.login(self.u_cod_hcb)
        r = self.client.get("/api/codificacion-oms/resultados/")
        self.assertEqual(r.status_code, 200)
        payload = r.json()
        self.assertEqual(payload["count"], 2)
        claves = {item["objeto_clave"] for item in payload["data"]}
        self.assertIn(f"defuncion:{self.def_hcb.id}", claves)
        self.assertNotIn(f"defuncion:{self.def_otro.id}", claves)

        r = self.client.get(
            f"/api/codificacion-oms/resultados/{self.res_discrepancia.id}/"
        )
        self.assertEqual(r.status_code, 200)
        detalle = r.json()["data"]
        self.assertEqual(detalle["manual_legacy"]["cie11"], "BA41.Z")
        self.assertEqual(detalle["resultado_oms"]["codigo"], "CA40")
        self.assertEqual(detalle["comparacion"]["manual_codigo"], "BA41.Z")
        self.assertEqual(detalle["comparacion"]["oms_codigo"], "CA40")
        self.assertFalse(detalle["comparacion"]["coincide"])
        self.assertTrue(detalle["tiene_errores_transcripcion"])
        self.assertEqual(detalle["errores_transcripcion"][0]["errores"], ["SUFIJO_X_LEGACY"])
        self.assertEqual([x["regla"] for x in detalle["reglas_sp_m"]], ["SP1", "M1"])
        self.assertEqual(detalle["datos_origen_json"]["cie10_legacy"], "C20.X")

        # Un resultado de otra organización no se expone.
        r = self.client.get(
            f"/api/codificacion-oms/resultados/{self.res_validado.id}/"
        )
        self.assertEqual(r.status_code, 404)

    def test_resultados_filtros_y_busqueda(self):
        self.login(self.u_admin)
        r = self.client.get(
            "/api/codificacion-oms/resultados/?estado_validacion=DISCREPANCIA"
        )
        self.assertEqual(r.json()["count"], 1)
        r = self.client.get(
            "/api/codificacion-oms/resultados/?clasificacion_sanitizacion=CIE11_CORREGIDO_SINTAXIS"
        )
        self.assertEqual(r.json()["count"], 1)
        r = self.client.get("/api/codificacion-oms/resultados/?modulo=FICHA")
        self.assertEqual(r.json()["count"], 1)
        r = self.client.get("/api/codificacion-oms/resultados/?errores_transcripcion=1")
        self.assertEqual(r.json()["count"], 1)
        r = self.client.get("/api/codificacion-oms/resultados/?discrepancia=1")
        self.assertEqual(r.json()["count"], 1)
        r = self.client.get("/api/codificacion-oms/resultados/?q=CA40")
        self.assertEqual(r.json()["count"], 1)
        r = self.client.get("/api/codificacion-oms/resultados/?q=LEG-OMS-2")
        self.assertEqual(r.json()["count"], 1)
        r = self.client.get(
            f"/api/codificacion-oms/resultados/?q=defuncion:{self.def_hcb.id}"
        )
        self.assertEqual(r.json()["count"], 1)
        r = self.client.get("/api/codificacion-oms/resultados/?por_pagina=1")
        self.assertEqual(len(r.json()["data"]), 1)
        self.assertEqual(r.json()["pagination"]["paginas"], 3)

    # --------------------------------------------------------------- lotes
    def test_lotes_historial(self):
        self.login(self.u_cod_hcb)
        r = self.client.get("/api/codificacion-oms/lotes/")
        self.assertEqual(r.status_code, 200)
        payload = r.json()
        self.assertEqual(payload["count"], 1)
        self.assertEqual(payload["data"][0]["id"], self.lote.id)
        self.assertEqual(payload["data"][0]["tipo_label"], "Mortalidad (DORIS)")

    # -------------------------------------------------------- no resueltos
    def test_no_resueltos_listado_y_correccion_manual(self):
        self.login(self.u_cod_hcb)
        r = self.client.get("/api/codificacion-oms/no-resueltos/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["count"], 1)
        item = r.json()["data"][0]
        self.assertEqual(item["codigo_normalizado"], "MH16")
        self.assertEqual(item["frecuencia"], 3)

        r = self.client.patch(
            f"/api/codificacion-oms/no-resueltos/{self.no_resuelto.id}/",
            {"sugerencia_correccion": "MH16.0"},
            content_type="application/json",
        )
        self.assertEqual(r.status_code, 200)
        data = r.json()["data"]
        self.assertEqual(data["sugerencia_correccion"], "MH16.0")
        self.assertEqual(data["estado"], CodigoCIE11NoResuelto.ESTADO_CORREGIDO)
        self.assertEqual(data["revisado_por_username"], "cod_hcb")
        self.assertIsNotNone(data["revisado_en"])

        r = self.client.patch(
            f"/api/codificacion-oms/no-resueltos/{self.no_resuelto.id}/",
            {"estado": "INVALIDO"},
            content_type="application/json",
        )
        self.assertEqual(r.status_code, 400)

        r = self.client.patch(
            f"/api/codificacion-oms/no-resueltos/{self.no_resuelto.id}/",
            {"estado": CodigoCIE11NoResuelto.ESTADO_DESCARTADO},
            content_type="application/json",
        )
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["data"]["estado"], "DESCARTADO")

    # ----------------------------------------------------------- reprocesar
    @patch.object(OmsIcdService, "procesar_doris")
    @patch.object(OmsIcdService, "resolver_morbilidad")
    @patch.object(OmsIcdService, "mapear_cie10", return_value=None)
    def test_reprocesar_crea_lote_y_resultado_vigente(
        self, _mapeo, mock_resolver, mock_doris
    ):
        mock_resolver.return_value = _resolucion_ok()
        mock_doris.return_value = _doris_ok()
        self.login(self.u_cod_hcb)
        r = self.client.post(
            f"/api/codificacion-oms/resultados/{self.res_discrepancia.id}/reprocesar/",
            {"codigo": "BA41.Z"},
            content_type="application/json",
        )
        self.assertEqual(r.status_code, 200, r.content)
        payload = r.json()["data"]
        nuevo_id = payload["resultado"]["id"]
        self.assertNotEqual(nuevo_id, self.res_discrepancia.id)
        self.assertEqual(payload["resultado"]["codigo_cie11_doris"], "BA41.Z")
        self.assertEqual(
            payload["resultado"]["estado_validacion"],
            ResultadoCodificacionOMS.ESTADO_VALIDADO,
        )
        self.assertEqual(
            payload["resultado"]["datos_origen_json"]["reproceso_codigo_override"],
            "BA41.Z",
        )
        self.assertEqual(payload["lote"]["total"], 1)
        self.assertEqual(payload["lote"]["procesados"], 1)
        self.assertEqual(LoteCodificacionOMS.objects.count(), 2)

        self.res_discrepancia.refresh_from_db()
        self.assertFalse(self.res_discrepancia.es_vigente)
        nuevo = ResultadoCodificacionOMS.objects.get(pk=nuevo_id)
        self.assertTrue(nuevo.es_vigente)
        self.assertEqual(nuevo.lote.creado_por_id, self.u_cod_hcb.id)

        # El listado vigente ya no muestra el resultado anterior.
        r = self.client.get(
            f"/api/codificacion-oms/resultados/?q=defuncion:{self.def_hcb.id}"
        )
        self.assertEqual(r.json()["count"], 1)
        self.assertEqual(r.json()["data"][0]["id"], nuevo_id)

        # El histórico sigue consultable si se pide.
        r = self.client.get(
            f"/api/codificacion-oms/resultados/?historicos=1&q=defuncion:{self.def_hcb.id}"
        )
        self.assertEqual(r.json()["count"], 2)

    @patch.object(OmsIcdService, "procesar_doris")
    @patch.object(OmsIcdService, "resolver_morbilidad")
    @patch.object(OmsIcdService, "mapear_cie10", return_value=None)
    def test_reprocesar_respeta_alcance_y_permiso(
        self, _mapeo, mock_resolver, mock_doris
    ):
        mock_resolver.return_value = _resolucion_ok()
        mock_doris.return_value = _doris_ok()
        self.login(self.u_cod_hcb)
        r = self.client.post(
            f"/api/codificacion-oms/resultados/{self.res_validado.id}/reprocesar/",
            {},
            content_type="application/json",
        )
        self.assertEqual(r.status_code, 404)
        self.login(self.u_trans_hcb)
        r = self.client.post(
            f"/api/codificacion-oms/resultados/{self.res_discrepancia.id}/reprocesar/",
            {},
            content_type="application/json",
        )
        self.assertEqual(r.status_code, 403)

    @patch.object(OmsIcdService, "resolver_morbilidad")
    @patch.object(OmsIcdService, "mapear_cie10", return_value=None)
    def test_reprocesar_morbilidad_con_codigo_corregido(self, _mapeo, mock_resolver):
        mock_resolver.return_value = _resolucion_ok(codigo="CA40", titulo="Dengue")
        self.login(self.u_cod_hcb)
        r = self.client.post(
            f"/api/codificacion-oms/resultados/{self.res_revision.id}/reprocesar/",
            {"codigo": "CA40"},
            content_type="application/json",
        )
        self.assertEqual(r.status_code, 200, r.content)
        nuevo = r.json()["data"]["resultado"]
        self.assertEqual(nuevo["codigo_cie11_doris"], "CA40")
        self.assertEqual(nuevo["estado_validacion"], "VALIDADO_AUTOMATICO")
