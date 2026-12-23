"""Pruebas de registros: CRUD, alcance multicentro, permisos, CIE por fecha, dashboard."""

import json
import os
import shutil
import tempfile
from datetime import date, datetime, timedelta
from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError
from django.utils import timezone
from tests_sisv import SISVBase, FECHA_CORTE

from registros.management.commands.exportar_rutalara import (
    SPEC_JSON, _linea_evento, _sanear, _sql_auditoria, _valor_csv,
)
from registros.models import ConfiguracionGeneral, Defuncion, FichaVigilancia, Nacimiento
from vigilancia.services import semana_epidemiologica


class NacimientoCRUDTests(SISVBase):
    def test_crear_nacimiento_cie11(self):
        self.login(self.u_trans_hcb)
        r = self.client.post(
            "/api/registros/nacimientos/",
            self.datos_nacimiento("N-0001"),
            content_type="application/json",
        )
        self.assertEqual(r.status_code, 201)
        data = r.json()["data"]
        self.assertEqual(data["registro_numero"], "N-0001")
        self.assertEqual(data["organizacion"], self.org_hcb.pk)
        self.assertEqual(data["organizacion_nombre"], self.org_hcb.nombre)
        self.assertEqual(data["cie11_detalle"]["codigo"], self.cie11_categoria.codigo)

    def test_centro_se_ejecuta_ignorando_org_ajena(self):
        self.login(self.u_trans_hcb)
        r = self.client.post(
            "/api/registros/nacimientos/",
            self.datos_nacimiento("N-0002", organizacion=self.org_cabudare.pk),
            content_type="application/json",
        )
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.json()["data"]["organizacion"], self.org_hcb.pk)

    def test_fecha_antigua_exige_cie10(self):
        self.login(self.u_trans_hcb)
        r = self.client.post(
            "/api/registros/nacimientos/",
            self.datos_nacimiento("N-0003", fecha="2020-03-01"),
            content_type="application/json",
        )
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.json()["data"]["version_cie"], "CIE10")
        self.assertEqual(r.json()["data"]["cie10_detalle"]["codigo"], self.cie10_antiguo.codigo)

    def test_cie11_no_valido_en_evento_historico(self):
        self.login(self.u_trans_hcb)
        datos = self.datos_nacimiento("N-0003", fecha="2020-03-01")
        datos["version_cie"] = "CIE11"
        r = self.client.post("/api/registros/nacimientos/", datos, content_type="application/json")
        self.assertEqual(r.status_code, 400)

    def test_categoria_obliga_subgrupo(self):
        self.login(self.u_trans_hcb)
        r = self.client.post(
            "/api/registros/nacimientos/",
            self.datos_nacimiento("N-0004", cie11=self.cie11_con_subgrupo_oblig),
            content_type="application/json",
        )
        self.assertEqual(r.status_code, 400)

    def test_subgrupo_valido(self):
        self.login(self.u_trans_hcb)
        r = self.client.post(
            "/api/registros/nacimientos/",
            self.datos_nacimiento("N-0005", cie11=self.cie11_subgrupo),
            content_type="application/json",
        )
        self.assertEqual(r.status_code, 201)

    def test_registro_duplicado_rechazado(self):
        self.login(self.u_trans_hcb)
        payload = self.datos_nacimiento("N-0006")
        self.assertEqual(self.client.post("/api/registros/nacimientos/", payload,
                                          content_type="application/json").status_code, 201)
        self.assertEqual(self.client.post("/api/registros/nacimientos/", payload,
                                          content_type="application/json").status_code, 400)

    def test_editar_y_listar(self):
        self.login(self.u_dire_hcb)
        creado = self.client.post("/api/registros/nacimientos/", self.datos_nacimiento("N-0007"),
                                  content_type="application/json").json()["data"]
        r = self.client.patch(
            f"/api/registros/nacimientos/{creado['id']}/",
            {"madre_nombres": "María"},
            content_type="application/json",
        )
        self.assertEqual(r.status_code, 200)
        lista = self.client.get("/api/registros/nacimientos/?q=0007")
        self.assertEqual(lista.status_code, 200)
        self.assertEqual(lista.json()["count"], 1)


class PermisosRegistrosTests(SISVBase):
    def test_epidemiologo_solo_lee(self):
        self.login(self.u_epi_regional)
        r = self.client.post("/api/registros/nacimientos/", self.datos_nacimiento("N-0100"),
                             content_type="application/json")
        self.assertEqual(r.status_code, 403)

    def test_transcriptor_no_elimina(self):
        self.login(self.u_trans_hcb)
        creado = self.client.post("/api/registros/nacimientos/", self.datos_nacimiento("N-0101"),
                                  content_type="application/json").json()["data"]
        r = self.client.delete(f"/api/registros/nacimientos/{creado['id']}/")
        self.assertEqual(r.status_code, 403)

    def test_director_elimina(self):
        self.login(self.u_dire_hcb)
        creado = self.client.post("/api/registros/nacimientos/", self.datos_nacimiento("N-0102"),
                                  content_type="application/json").json()["data"]
        r = self.client.delete(f"/api/registros/nacimientos/{creado['id']}/")
        self.assertEqual(r.status_code, 200)

    def test_codificador_no_edita_solo_confirma(self):
        self.login(self.u_trans_hcb)
        creado = self.client.post("/api/registros/nacimientos/", self.datos_nacimiento("N-0103"),
                                  content_type="application/json").json()["data"]
        self.login(self.u_cod_hcb)
        # El rol CODIFICADOR ya no edita el certificado…
        r = self.client.patch(f"/api/registros/nacimientos/{creado['id']}/", {"sexo": "M"},
                              content_type="application/json")
        self.assertEqual(r.status_code, 403)
        # …pero sí confirma la codificación CIE sugerida.
        r = self.client.post(
            "/api/registros/consulta/confirmar/",
            {"modulo": "nacimientos", "numero": "N-0103", "codigo": self.cie11_subgrupo.codigo},
            content_type="application/json",
        )
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["data"]["codificado_por"], self.u_cod_hcb.pk)


class AlcanceTests(SISVBase):
    def test_centro_solo_ve_su_centro(self):
        self.login(self.u_trans_hcb)
        self.client.post("/api/registros/nacimientos/", self.datos_nacimiento("HA-001"),
                         content_type="application/json")
        self.login(self.u_trans_cabudare)
        self.client.post("/api/registros/nacimientos/", self.datos_nacimiento("CA-001"),
                         content_type="application/json")
        self.login(self.u_trans_hcb)
        r = self.client.get("/api/registros/nacimientos/")
        self.assertEqual(r.json()["count"], 1)
        self.assertEqual(r.json()["data"][0]["organizacion"], self.org_hcb.pk)

    def test_centro_no_ve_detalle_ajeno(self):
        self.login(self.u_trans_cabudare)
        creado = self.client.post("/api/registros/nacimientos/", self.datos_nacimiento("CA-002"),
                                  content_type="application/json").json()["data"]
        self.login(self.u_trans_hcb)
        r = self.client.get(f"/api/registros/nacimientos/{creado['id']}/")
        self.assertEqual(r.status_code, 404)

    def test_regional_ve_todo_el_estado(self):
        self.login(self.u_trans_hcb)
        self.client.post("/api/registros/nacimientos/", self.datos_nacimiento("HA-002", estado="Lara"),
                         content_type="application/json")
        self.login(self.u_trans_cabudare)
        self.client.post("/api/registros/nacimientos/", self.datos_nacimiento("CA-003", estado="Lara"),
                         content_type="application/json")
        self.login(self.u_trans_otro)
        self.client.post("/api/registros/nacimientos/", self.datos_nacimiento("FO-001", estado="Falcón"),
                         content_type="application/json")
        self.login(self.u_trans_regional)
        r = self.client.get("/api/registros/nacimientos/")
        self.assertEqual(r.json()["count"], 2)

    def test_regional_puede_elegir_centro_destino(self):
        self.login(self.u_trans_regional)
        r = self.client.post(
            "/api/registros/nacimientos/",
            self.datos_nacimiento("RE-001", organizacion=self.org_cabudare.pk),
            content_type="application/json",
        )
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.json()["data"]["organizacion"], self.org_cabudare.pk)

    def test_admin_ve_todo(self):
        self.login(self.u_trans_hcb)
        self.client.post("/api/registros/nacimientos/", self.datos_nacimiento("HA-003"),
                         content_type="application/json")
        self.login(self.u_trans_otro)
        self.client.post("/api/registros/nacimientos/", self.datos_nacimiento("FO-002"),
                         content_type="application/json")
        self.login(self.u_admin)
        r = self.client.get("/api/registros/nacimientos/")
        self.assertEqual(r.json()["count"], 2)


class DashboardTests(SISVBase):
    def test_dashboard_anio_y_todos(self):
        self.login(self.u_admin)
        self.client.post("/api/registros/nacimientos/", self.datos_nacimiento("DB-2020", fecha="2020-03-01"),
                         content_type="application/json")
        self.client.post("/api/registros/nacimientos/", self.datos_nacimiento("DB-2023"),
                         content_type="application/json")
        r_todos = self.client.get("/api/registros/dashboard/?anio=todos")
        self.assertEqual(r_todos.status_code, 200)
        self.assertEqual(r_todos.json()["data"]["totales"]["nacimientos"], 2)
        r_2020 = self.client.get("/api/registros/dashboard/?anio=2020")
        self.assertEqual(r_2020.json()["data"]["totales"]["nacimientos"], 1)
        r_2030 = self.client.get("/api/registros/dashboard/?anio=2030")
        self.assertEqual(r_2030.json()["data"]["totales"]["nacimientos"], 0)

    def test_dashboard_por_semana(self):
        self.login(self.u_admin)
        self.client.post("/api/registros/nacimientos/", self.datos_nacimiento("DB-001"),
                         content_type="application/json")
        r = self.client.get("/api/registros/dashboard/?anio=2023")
        data = r.json()["data"]
        self.assertIn("por_semana", data)
        self.assertEqual(sum(sum(v.values()) for v in data["por_semana"].values()), 1)


class ReportesYConfigTests(SISVBase):
    def test_reportes_requieren_sesion(self):
        r = self.anon_logout().get("/api/registros/reportes/?desde=2023-01-01&hasta=2023-12-31")
        self.assertIn(r.status_code, (401, 403))

    def test_reportes_exportar_csv(self):
        self.login(self.u_admin)
        r = self.client.get("/api/registros/reportes/exportar/?desde=2023-01-01&hasta=2023-12-31")
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r["Content-Type"].startswith("text/csv"))
        self.assertTrue(b"".join(r.streaming_content).startswith(b"\xef\xbb\xbf"))

    def test_config_transcriptor_denegado(self):
        self.login(self.u_trans_hcb)
        r = self.client.put(
            "/api/registros/configuracion/",
            {"estado": "Lara", "fecha_corte_cie11": FECHA_CORTE.isoformat()},
            content_type="application/json",
        )
        self.assertEqual(r.status_code, 403)

    def test_config_director_autorizado(self):
        self.login(self.u_dire_hcb)
        r = self.client.put(
            "/api/registros/configuracion/",
            {"estado": "Lara", "municipio": "Iribarren", "parroquia": "Santa Rosa",
             "fecha_corte_cie11": FECHA_CORTE.isoformat()},
            content_type="application/json",
        )
        self.assertEqual(r.status_code, 200)
        r = self.client.get("/api/registros/configuracion/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["data"]["estado"], "Lara")

    def test_reporte_comparativo(self):
        self.login(self.u_admin)
        self.client.post("/api/registros/nacimientos/", self.datos_nacimiento("CMP-2023"),
                         content_type="application/json")
        r = self.client.get("/api/registros/reportes/comparativo/?anio1=2023&anio2=2022")
        self.assertEqual(r.status_code, 200)
        data = r.json()["data"]
        self.assertEqual(data["anio1"], 2023)
        claves = [s["clave"] for s in data["series"]]
        self.assertEqual(claves, ["nacimientos", "muertes", "muertes_maternas", "muertes_neonatales", "mmi"])
        self.assertEqual(data["totales"]["nacimientos"]["2023"], 1)
        self.assertEqual(len(data["semanas"]), 53)
        serie_nac = data["series"][0]["anio1"]
        self.assertEqual(sum(serie_nac.values()), 1)


class AnioEpidemiologicoTests(SISVBase):
    """El filtro por año es **epidemiológico**, no civil.

    Regresión del bug: la semana 53 de 2025 va del 28-12-2025 al 03-01-2026, así que
    los certificados del 1, 2 y 3 de enero de 2026 son de 2025, y la semana 1 de 2026
    arranca el domingo 04-01-2026. Con `fecha_evento__year` esos registros se contaban en
    2026 y desaparecían del reporte de 2025.
    """

    def _defuncion(self, uid, fecha):
        return Defuncion.objects.create(
            registro_numero=uid,
            fecha_evento=fecha,
            organizacion=self.org_hcb,
            fallecido_nombres="Test",
            sexo="F",
        )

    def test_enero_2026_pertenece_a_la_semana_53_de_2025(self):
        self._defuncion("D-30-DIC", date(2025, 12, 30))
        self._defuncion("D-01-ENE", date(2026, 1, 1))
        self._defuncion("D-03-ENE", date(2026, 1, 3))
        self._defuncion("D-04-ENE", date(2026, 1, 4))
        self.login(self.u_admin)
        d2025 = self.client.get("/api/registros/dashboard/?anio=2025").json()["data"]
        d2026 = self.client.get("/api/registros/dashboard/?anio=2026").json()["data"]
        self.assertEqual(d2025["totales"]["defunciones"], 3)
        self.assertEqual(d2026["totales"]["defunciones"], 1)
        # y en el comparativo, con la misma convención
        comp = self.client.get(
            "/api/registros/reportes/comparativo/?anio1=2025&anio2=2026"
        ).json()["data"]
        self.assertEqual(comp["totales"]["muertes"]["2025"], 3)
        self.assertEqual(comp["totales"]["muertes"]["2026"], 1)

    def test_la_semana_53_aparece_como_53_y_no_como_1(self):
        self._defuncion("D-53", date(2025, 12, 28))
        self.login(self.u_admin)
        por_semana = self.client.get("/api/registros/dashboard/?anio=2025").json()["data"]["por_semana"]
        # por_semana = {"<semana>": {"<módulo>": n}}
        self.assertEqual(por_semana.get("53", {}).get("defunciones"), 1)
        self.assertNotIn("1", por_semana)

    def test_lista_filtra_por_anio_epidemiologico(self):
        self._defuncion("D-LISTA-2025", date(2025, 12, 30))
        self._defuncion("D-LISTA-2026", date(2026, 1, 4))
        self.login(self.u_admin)
        r = self.client.get("/api/registros/defunciones/?anio=2025").json()
        self.assertEqual(r["count"], 1)
        self.assertEqual(r["data"][0]["registro_numero"], "D-LISTA-2025")


class MuerteMaternaTests(SISVBase):
    """La muerte materna sale del registro de investigación de la oficina.

    `Defuncion.embarazo_o_puerperio` (`CERTIFICADO.HPRESENCIAEMBARAZO`) es un aviso
    opcional del certificador, no un registro: en 2026 lo diligencia en 7 de las 18
    muertes maternas. Por eso el indicador de MM se lee de
    `sismai."RENGLON_CASOSMM"` enlazado a `CASOS_MMI`, y el del certificado se reporta
    aparte. Estas pruebas fijan ese comportamiento con la fuente legacy ausente
    (sqlite), que es exactamente cuando el tablero debe caer al certificado.
    """

    def _defuncion(self, uid, mm, pendiente):
        return Defuncion.objects.create(
            registro_numero=uid,
            fecha_evento=date(2023, 6, 1),
            organizacion=self.org_hcb,
            fallecido_nombres="Test",
            sexo="F",
            embarazo_o_puerperio=mm,
            codificacion_pendiente=pendiente,
        )

    def _registro_legacy(self, org_id, por_semana):
        """Simula el registro de investigación: `{org_id: {semana: cantidad}}`."""
        with patch("registros.views.muerte_materna_por_semana", return_value=por_semana):
            return self.client.get("/api/registros/dashboard/?anio=2023").json()["data"][
                "mortalidad_materno_infantil"]

    def test_sin_registro_legacy_cae_al_certificado(self):
        """Sin la fuente legacy el tablero usa el certificado y lo dice.

        Mostrar 0 porque no se pudo leer el registro sería afirmar que no hubo muertes
        maternas, que es lo contrario de lo que se sabe. Y avisar en el log es parte
        del contrato: un tablero que calla la caída de la fuente es un tablero que
        parece sano.
        """
        self._defuncion("MM-01", True, True)
        self._defuncion("MM-02", True, False)
        self._defuncion("NO-MM", False, False)
        self.login(self.u_admin)
        with self.assertLogs("registros.services", level="WARNING") as logs:
            mmi = self.client.get("/api/registros/dashboard/?anio=2023").json()["data"][
                "mortalidad_materno_infantil"]
        self.assertIn("RENGLON_CASOSMM", logs.output[0])
        self.assertEqual(mmi["mm"], 2)
        self.assertEqual(mmi["mm_fuente"], "CERTIFICADO")
        self.assertEqual(mmi["mm_codificadas"], 1)
        self.assertEqual(mmi["mm_pendientes"], 1)
        self.assertEqual(mmi["mm_codificadas"] + mmi["mm_pendientes"], mmi["mm_certificadas"])

    def test_el_registro_de_la_oficina_manda_sobre_el_certificado(self):
        """El caso real de 2026: 18 en el registro de la oficina, 7 en los certificados."""
        self._defuncion("MM-01", True, True)
        self.login(self.u_admin)
        mmi = self._registro_legacy(None, {22: 18})
        self.assertEqual(mmi["mm"], 18)
        self.assertEqual(mmi["mm_fuente"], "REGISTRO_INVESTIGACION")
        # El certificado no se pierde: sigue visible al lado.
        self.assertEqual(mmi["mm_certificadas"], 1)

    def test_un_registro_vacio_no_es_un_cero(self):
        """Un dict vacío significa "cero muertes en el periodo", no "no se pudo leer"."""
        self._defuncion("MM-01", True, True)
        self.login(self.u_admin)
        mmi = self._registro_legacy(None, {})
        self.assertEqual(mmi["mm"], 0)
        self.assertEqual(mmi["mm_fuente"], "REGISTRO_INVESTIGACION")

    def test_comparativo_cuenta_mm_sin_cie(self):
        self._defuncion("MM-03", True, True)
        self.login(self.u_admin)
        data = self.client.get(
            "/api/registros/reportes/comparativo/?anio1=2023&anio2=2022"
        ).json()["data"]
        self.assertEqual(data["totales"]["muertes_maternas"]["2023"], 1)


class DefuncionYFichaTests(SISVBase):
    def test_crear_defuncion(self):
        self.login(self.u_trans_hcb)
        r = self.client.post(
            "/api/registros/defunciones/",
            {"registro_numero": "D-0001", "fecha_evento": "2023-06-01", "version_cie": "CIE11",
             "cie11": self.cie11_categoria.pk, "sexo": "F",
             "fallecido_nombres": "Pedro", "fallecido_apellidos": "Gómez"},
            content_type="application/json",
        )
        self.assertEqual(r.status_code, 201)

    def test_crear_ficha(self):
        self.login(self.u_trans_hcb)
        r = self.client.post(
            "/api/registros/fichas-vigilancia/",
            {"codigo_notificacion": "FV-0001", "nombre_evento": "Dengue",
             "fecha_evento": "2023-06-01", "fecha_notificacion": "2023-06-02",
             "version_cie": "CIE11", "cie11": self.cie11_categoria.pk,
             "sexo": "F", "paciente_nombres": "María", "paciente_apellidos": "Rojas",
             "clasificacion": "CONFIRMADO"},
            content_type="application/json",
        )
        self.assertEqual(r.status_code, 201)

class DefuncionEV14Tests(SISVBase):
    """El formulario de defunción sigue el certificado oficial EV-14.

    El EV-14 tiene secciones que el modelo anterior no tenía: Identification
    completa del fallecido, muerte fetal con datos de la madre, muerte violenta,
    certificación médica (antecedentes, diagnóstico confirmado por, cirugía) y
    registro civil. Estas pruebas fijan que esos campos se pueden cargar y volver a
    leer, y que la defunción materna del certificado no se pisa con el nuevo detalle
    de la madre: `embarazo_o_puerperio` sigue siendo el indicador que lee el tablero.
    """

    def _post(self, **extra):
        datos = {
            "registro_numero": "D-EV14",
            "fecha_evento": "2023-06-01",
            "version_cie": "CIE11",
            "cie11": self.cie11_categoria.pk,
            "sexo": "F",
            "fallecido_nombres": "Pedro",
            "fallecido_apellidos": "Gómez",
            "organizacion": self.org_hcb.id,
        }
        datos.update(extra)
        return self.client.post(
            "/api/registros/defunciones/", datos, content_type="application/json"
        )

    def test_seccion_i_identificacion(self):
        self.login(self.u_trans_hcb)
        r = self._post(
            nacionalidad="V", segundo_nombre="José", segundo_apellido="Ramírez",
            estado_civil="CASADO", profesion="Docente",
            ocupacion_lugar_trabajo="Escuela Bilingüe", sabe_leer_escribir="SI",
            residencia_habitual="Av. Principal con calle 5", asistencia_medica="SI",
        )
        self.assertEqual(r.status_code, 201, r.content)
        d = r.json()["data"]
        self.assertEqual(d["nacionalidad"], "V")
        self.assertEqual(d["segundo_nombre"], "José")
        self.assertEqual(d["estado_civil"], "CASADO")
        self.assertEqual(d["residencia_habitual"], "Av. Principal con calle 5")

    def test_seccion_ii_muerte_fetal_y_datos_de_la_madre(self):
        self.login(self.u_trans_hcb)
        r = self._post(
            es_muerte_fetal=True, peso_nacer_gramos=800, edad_gestacional_semanas=28,
            tipo_embarazo="UNICO", tipo_parto="CESAREA", asistencia_parto="Médico",
            madre_apellidos="Pérez", madre_nombres="Ana", madre_cedula="V-12345678",
            madre_numero_gestas=3, madre_fecha_ultima_gesta="2023-06-01",
            madre_embarazada="SI", madre_puerperio="DENTRO42D",
            embarazo_o_puerperio=True,
        )
        self.assertEqual(r.status_code, 201, r.content)
        d = r.json()["data"]
        self.assertTrue(d["es_muerte_fetal"])
        self.assertEqual(d["peso_nacer_gramos"], 800)
        self.assertEqual(d["edad_gestacional_semanas"], 28)
        self.assertEqual(d["madre_puerperio"], "DENTRO42D")
        # El detalle de la madre no suplanta el indicador que lee el tablero.
        self.assertTrue(d["embarazo_o_puerperio"])

    def test_seccion_v_muerte_violenta(self):
        self.login(self.u_trans_hcb)
        r = self._post(
            manera_de_morir="AGRESION", fecha_hecho_violento="2023-06-01",
            hora_hecho_violento="18:30", descripcion_hecho_violento="Herida por arma blanca",
        )
        self.assertEqual(r.status_code, 201, r.content)
        d = r.json()["data"]
        self.assertEqual(d["manera_de_morir"], "AGRESION")
        self.assertEqual(d["descripcion_hecho_violento"], "Herida por arma blanca")

    def test_seccion_vi_certificacion_medica(self):
        self.login(self.u_trans_hcb)
        r = self._post(
            causa_directa="Choque séptico", causa_antecedentes="Diabetes mellitus",
            otros_estados_patologicos="Hipertensión arterial",
            intervalo_enf_muerte="Días", autopsia=True,
            diagnostico_examen_cadaver=True, diagnostico_historia_clinica=True,
            cirugia=True, fecha_ultima_cirugia="2023-05-01",
            descripcion_cirugia="Colecistectomía", correo_contacto="medico@ejemplo.ve",
            matricula_mpps="MPPS-1234",
        )
        self.assertEqual(r.status_code, 201, r.content)
        d = r.json()["data"]
        self.assertEqual(d["causa_antecedentes"], "Diabetes mellitus")
        self.assertTrue(d["autopsia"])
        self.assertTrue(d["diagnostico_examen_cadaver"])
        self.assertTrue(d["diagnostico_historia_clinica"])
        self.assertFalse(d["diagnostico_examen_laboratorio"])
        self.assertTrue(d["cirugia"])
        self.assertEqual(d["descripcion_cirugia"], "Colecistectomía")

    def test_seccion_vii_registro_civil(self):
        self.login(self.u_trans_hcb)
        r = self._post(
            registro_civil_nombre="Registro Civil de Barquisimeto",
            numero_acta_defuncion="A-123", folio_defuncion="45", fecha_registro="2023-06-05",
            declarante_nombres="María Gómez", declarante_cedula="V-87654321",
            registrador_civil_nombres="Luis Pérez", registrador_civil_cedula="V-11223344",
            gaceta="42.318", resolucion="RES-001",
        )
        self.assertEqual(r.status_code, 201, r.content)
        d = r.json()["data"]
        self.assertEqual(d["registro_civil_nombre"], "Registro Civil de Barquisimeto")
        self.assertEqual(d["numero_acta_defuncion"], "A-123")
        self.assertEqual(d["fecha_registro"], "2023-06-05")
        self.assertEqual(d["gaceta"], "42.318")

    def test_los_certificados_existentes_no_cambian(self):
        """Los campos nuevos son opcionales: un certificado mínimo se sigue creando."""
        self.login(self.u_trans_hcb)
        r = self.client.post(
            "/api/registros/defunciones/",
            {"registro_numero": "D-MIN", "fecha_evento": "2023-06-01", "version_cie": "CIE11",
             "cie11": self.cie11_categoria.pk, "sexo": "M",
             "fallecido_nombres": "Luis", "fallecido_apellidos": "Soto",
             "organizacion": self.org_hcb.id},
            content_type="application/json",
        )
        self.assertEqual(r.status_code, 201, r.content)
        d = r.json()["data"]
        self.assertEqual(d["nacionalidad"], "")
        self.assertEqual(d["manera_de_morir"], "")
        self.assertFalse(d["es_muerte_fetal"])
        self.assertFalse(d["cirugia"])

    def test_manera_de_morir_invalida_se_rechaza(self):
        self.login(self.u_trans_hcb)
        r = self._post(manera_de_morir="MAGIA")
        self.assertEqual(r.status_code, 400)
        self.assertIn("manera_de_morir", r.json()["errors"])


class DefuncionEV14AmpliadoTests(SISVBase):
    """Campos del EV-14 agregados en la ampliación de octubre 2026.

    Identificación ampliada (etnia, edad con unidad, lugar de nacimiento detallado,
    partida de nacimiento), bloque de mujeres en edad fértil, causa de muerte descrita
    por el médico, cargo/tipo de certificación, destino del cadáver y ampliación del
    registro civil. Todos opcionales; la defunción mínima ya existente sigue igual.
    """

    def _post(self, **extra):
        datos = {
            "registro_numero": "D-EV14-AMP",
            "fecha_evento": "2023-06-01",
            "version_cie": "CIE11",
            "cie11": self.cie11_categoria.pk,
            "sexo": "F",
            "fallecido_nombres": "Pedro",
            "fallecido_apellidos": "Gómez",
            "organizacion": self.org_hcb.id,
        }
        datos.update(extra)
        return self.client.post(
            "/api/registros/defunciones/", datos, content_type="application/json"
        )

    def test_identificacion_ampliada(self):
        self.login(self.u_trans_hcb)
        r = self._post(
            etnia="MESTIZO", edad=42, edad_unidad="ANIOS",
            nacimiento_entidad="Lara", nacimiento_pais="Venezuela",
            sitio_ocurrencia="Av. Venezuela", area_ocurrencia="CALLES",
            codigo_comunidad="13009000101", ubicacion_geografica="10.07,-69.32",
            partida_tomo="1", partida_folio="22", partida_libro="3", partida_acta="A-77",
        )
        self.assertEqual(r.status_code, 201, r.content)
        d = r.json()["data"]
        self.assertEqual(d["etnia"], "MESTIZO")
        self.assertEqual(d["edad"], 42)
        self.assertEqual(d["edad_unidad"], "ANIOS")
        self.assertEqual(d["nacimiento_entidad"], "Lara")
        self.assertEqual(d["area_ocurrencia"], "CALLES")
        self.assertEqual(d["partida_acta"], "A-77")

    def test_mujeres_en_edad_fertil(self):
        self.login(self.u_trans_hcb)
        r = self._post(
            fertil_numero_gestas=3, fertil_fecha_ultima_gesta="2023-01-15",
            fertil_estaba_embarazada="SI", fertil_puerperio="DENTRO42D",
            fertil_contribuyo_muerte="SI", fertil_nacidos_vivos=2,
            fertil_nacidos_fallecidos=0, fertil_muertes_fetales=0, fertil_abortos=1,
        )
        self.assertEqual(r.status_code, 201, r.content)
        d = r.json()["data"]
        self.assertEqual(d["fertil_numero_gestas"], 3)
        self.assertEqual(d["fertil_estaba_embarazada"], "SI")
        self.assertEqual(d["fertil_contribuyo_muerte"], "SI")
        self.assertEqual(d["fertil_abortos"], 1)

    def test_causa_certificacion_y_destino_cadaver(self):
        self.login(self.u_trans_hcb)
        r = self._post(
            causa_descrita_medico="Infarto agudo de miocardio",
            causa_aplicando_reglas="Infarto agudo de miocardio",
            causa_primera_parte="Infarto agudo de miocardio",
            causa_segunda_parte="Cardiopatía isquémica",
            diagnostico_otro="Resonancia magnética",
            cargo_medico="Médico de guardia", tipo_certificacion="MEDICA",
            telefono_medico="0414-1234567", direccion_medico="Hospital Central",
            destino_cadaver="INHUMACION", numero_permiso="PERM-001",
        )
        self.assertEqual(r.status_code, 201, r.content)
        d = r.json()["data"]
        self.assertEqual(d["causa_descrita_medico"], "Infarto agudo de miocardio")
        self.assertEqual(d["tipo_certificacion"], "MEDICA")
        self.assertEqual(d["destino_cadaver"], "INHUMACION")
        self.assertEqual(d["numero_permiso"], "PERM-001")

    def test_registro_civil_ampliado(self):
        self.login(self.u_trans_hcb)
        r = self._post(
            registro_civil_entidad="Lara",
            padre_fallecido_nombres="José Gómez", padre_fallecido_cedula="V-13579246",
            declarante_nacionalidad="V", registrador_civil_nacionalidad="E",
        )
        self.assertEqual(r.status_code, 201, r.content)
        d = r.json()["data"]
        self.assertEqual(d["registro_civil_entidad"], "Lara")
        self.assertEqual(d["padre_fallecido_nombres"], "José Gómez")
        self.assertEqual(d["declarante_nacionalidad"], "V")
        self.assertEqual(d["registrador_civil_nacionalidad"], "E")

    def test_numericos_vacios_se_guardan_como_nulo(self):
        """El formulario envía "" en los numéricos vacíos y DRF los rechazaba.

        Los campos numéricos/fecha que quedan en blanco deben guardarse como None, no
        devolver 400 (afecta también a `peso_nacer_gramos` y `edad_gestacional_semanas`).
        """
        self.login(self.u_trans_hcb)
        r = self._post(
            peso_nacer_gramos="", edad_gestacional_semanas="", edad="",
            fertil_numero_gestas="", fertil_abortos="", numero_permiso="",
        )
        self.assertEqual(r.status_code, 201, r.content)
        d = r.json()["data"]
        self.assertIsNone(d["peso_nacer_gramos"])
        self.assertIsNone(d["edad"])
        self.assertIsNone(d["fertil_numero_gestas"])

    def test_destino_cadaver_invalido_se_rechaza(self):
        self.login(self.u_trans_hcb)
        r = self._post(destino_cadaver="MOMIFICACION")
        self.assertEqual(r.status_code, 400)
        self.assertIn("destino_cadaver", r.json()["errors"])

    def test_campos_nuevos_opcionales_en_certificado_minimo(self):
        self.login(self.u_trans_hcb)
        r = self._post()
        self.assertEqual(r.status_code, 201, r.content)
        d = r.json()["data"]
        self.assertIsNone(d["edad"])
        self.assertEqual(d["etnia"], "")
        self.assertEqual(d["fertil_estaba_embarazada"], "")
        self.assertEqual(d["destino_cadaver"], "")


class CoberturaTableroTests(SISVBase):
    """El tablero tiene que avisar cuando la serie tiene un hueco.

    Sin esto, un corte de captura se ve igual que un mes sin casos: los dos son una
    linea que baja a cero. Estas pruebas fijan las dos señales que usa el aviso
    (`meses_sin_datos` y `atraso_dias`) y que el mes en curso NO se marque, porque a
    mitad de mes siempre esta a medias y avisar seria mentir.
    """

    def _cobertura(self, anio=2026):
        self.login(self.u_admin)
        return self.client.get(f"/api/registros/dashboard/?anio={anio}").json()["data"]["cobertura"]

    def test_marca_mes_terminado_sin_registros(self):
        # Datos en mayo y en julio: junio quedo en cero.
        for uid, mes in (("D-MAY", 5), ("D-JUL", 7)):
            Defuncion.objects.create(
                registro_numero=uid, fecha_evento=date(2026, mes, 10),
                organizacion=self.org_hcb, fallecido_nombres="T", sexo="F",
            )
        cov = self._cobertura()
        self.assertFalse(cov["completo"])
        self.assertEqual(cov["meses_sin_datos"], ["junio de 2026"])

    def test_mes_en_curso_no_se_marca_como_hueco(self):
        """Septiembre 2026 esta a medias hoy: no es un hueco, es carga en curso."""
        hoy = date.today()
        # Mes anterior y mes en curso: entre los dos no puede quedar ningun hueco.
        anterior = (hoy.replace(day=1) - timedelta(days=1))
        Defuncion.objects.create(
            registro_numero="D-MES-ANT", fecha_evento=anterior,
            organizacion=self.org_hcb, fallecido_nombres="T", sexo="F",
        )
        Defuncion.objects.create(
            registro_numero="D-MES-ACT", fecha_evento=hoy,
            organizacion=self.org_hcb, fallecido_nombres="T", sexo="F",
        )
        cov = self._cobertura()
        self.assertEqual(cov["meses_sin_datos"], [])

    def test_ultima_fecha_y_atraso_por_modulo(self):
        Defuncion.objects.create(
            registro_numero="D-ATRASO", fecha_evento=date(2026, 6, 1),
            organizacion=self.org_hcb, fallecido_nombres="T", sexo="F",
        )
        cov = self._cobertura()
        mod = cov["por_modulo"]["defunciones"]
        self.assertEqual(mod["ultima_fecha"], "2026-06-01")
        self.assertEqual(mod["atraso_dias"], (date.today() - date(2026, 6, 1)).days)
        # 2026-06-01 -> hoy es mucho mas de 45 dias: el tablero no esta completo.
        self.assertFalse(cov["completo"])

    def test_serie_sin_huecos_recientes_es_completa(self):
        Defuncion.objects.create(
            registro_numero="D-OK", fecha_evento=date.today() - timedelta(days=5),
            organizacion=self.org_hcb, fallecido_nombres="T", sexo="F",
        )
        cov = self._cobertura()
        self.assertEqual(cov["meses_sin_datos"], [])
        self.assertTrue(cov["completo"])


class MesesDegradadosTableroTests(SISVBase):
    """El aviso tiene que detectar una caida sostenida, no un mes bajo suelto.

    La referencia son los ultimos meses *normales*: con una mediana movil corriente,
    a los 12 meses de caida la base ya estaria tan baja como la caida y dejaria de
    avisar. Estas pruebas fijan esa propiedad y que el aviso solo se muestre en el
    año que se esta mirando.
    """

    def _sembrar(self, anio, mes, total, prefijo):
        Defuncion.objects.bulk_create([
            Defuncion(
                registro_numero=f"{prefijo}-{i}",
                fecha_evento=date(anio, mes, 10),
                organizacion=self.org_hcb,
                fallecido_nombres="T",
                sexo="F",
            )
            for i in range(total)
        ])

    def _sembrar_normales(self, meses, total=100):
        anio, mes = 2023, 4
        for _ in range(meses):
            self._sembrar(anio, mes, total, f"N-{anio}{mes:02d}")
            mes += 1
            if mes > 12:
                mes = 1
                anio += 1

    def _sembrar_colapso(self):
        self._sembrar_normales(14)
        self._sembrar(2024, 6, 5, "COLLAPSE")

    def _cobertura(self, anio=2024):
        self.login(self.u_admin)
        return self.client.get(f"/api/registros/dashboard/?anio={anio}").json()["data"]["cobertura"]

    def test_detecta_caida_sostenida(self):
        self._sembrar_colapso()
        cov = self._cobertura(2024)
        self.assertFalse(cov["completo"])
        detalle = cov["meses_degradados"]["por_modulo"]["defunciones"]
        self.assertIn("junio de 2024", detalle["meses"])
        self.assertEqual(detalle["desde"], "junio de 2024")

    def test_solo_reporta_el_anio_que_se_mira(self):
        self._sembrar_colapso()
        cov = self._cobertura(2026)
        self.assertEqual(cov["meses_degradados"]["por_modulo"], {})

    def test_se_puede_desactivar(self):
        self._sembrar_colapso()
        cfg = ConfiguracionGeneral.obtener()
        cfg.detectar_meses_degradados = False
        cfg.save()
        cov = self._cobertura(2024)
        self.assertFalse(cov["meses_degradados"]["activo"])
        self.assertEqual(cov["meses_degradados"]["por_modulo"], {})

    def test_un_mes_bajo_suelto_no_se_marca(self):
        # Una variacion normal (55 contra 100) no llega al 40 %: no es una caida.
        self._sembrar_normales(14)
        self._sembrar(2024, 6, 55, "BAJO")
        cov = self._cobertura(2024)
        self.assertEqual(cov["meses_degradados"]["por_modulo"], {})

    def test_configuracion_valida_los_parametros(self):
        self.login(self.u_dire_hcb)
        invalidos = (
            {"factor_mes_degradado": 1.5},
            {"factor_mes_degradado": "x"},
            {"min_meses_historia": 1},
        )
        for payload in invalidos:
            r = self.client.put(
                "/api/registros/configuracion/", payload, content_type="application/json"
            )
            self.assertEqual(r.status_code, 400, payload)
        r = self.client.get("/api/registros/configuracion/")
        self.assertIn("factor_mes_degradado", r.json()["data"])
        self.assertIn("detectar_meses_degradados", r.json()["data"])


# --------------------------------------------------------------------------- #
# Cargador de la recuperacion MM/MN (PENDIENTES 17.17/17.24)                        #
# --------------------------------------------------------------------------- #
CAB_MUERTE = (
    "ID;FECHA_M;NOMBRE;APELLIDO;CEDULA;SEXO;EDAD;TIPOEDAD;FECHA_N;HORAMUERTE;"
    "HESTADOCIVIL;HSITIO_M;HESTABLECIMIENTO;HESTABLECIMIENTO_OCUR;HLOCARESIDENCIA;"
    "HPRESENCIAEMBARAZO;HCAUSABASICA;AUTOPSIA;HMEDICOFIRMANTE;OTROMEDFIRMANTE;MFETAL;"
    "STATUS;FECHAOPERACION"
)
CAB_ESTABLECIMIENTO = "ID;CODIGO;NOMBRE;PADRE;DESCRIPCION;HTIPO;HLOCALIDAD;STATUS"
CAB_CIE10 = "SEQ_ID_ACTUAL;COD_CLASIFICACION;DES_CLASIFICACIO1;DES_CLASIFICACIO2"
CAB_GEO = "NUM_REGION;NOMBRELARGO"
CAB_CAUSA_M = "HCERTIFICADO;HCIE10;ORDENLISTA;DESENFERMEDAD"
CAB_RNACIDO = (
    "ID;HCERTIFICADO;NOMBRES;HSEXO;NACIMIENTO;PESO;TALLA;HTIPOPARTO;HFORMAPARTO;"
    "VIVO_MUERTO;SEMANAGESTACION"
)
CAB_MADRE = (
    "ID;HCERTIFICADO;CEDULA;NOMBRES;APELLIDOS;EDADM;EDADP;ESTADOCIVIL;"
    "FECHANACIMIENTO_MADRE;HRESIDENCIA;NACVIVOS;MUERTESFETALES;HULTIMOGRADO;CONTROLPRENATAL"
)


def _csv(nombre, cabecera, filas):
    """Arma un CSV del legacy: encabezado del propio SQL + filas separadas por ';'."""
    return nombre, cabecera + "\n" + "".join(";".join(str(x) for x in f) + "\n" for f in filas)


class CargarMMMNTests(SISVBase):
    """Pruebas del comando `cargar_mm_mn_roto`.

    Lo que se protege aca, en orden de importancia:
      1. no duplica al re-correr (idempotencia),
      2. no borra la codificacion que hizo el codificador a mano,
      3. la muerte materna sale del CSV (HPRESENCIAEMBARAZO 1 o 2), no de un rango de fechas,
      4. la organizacion sale del arbol Lara por nombre, y los-setting de fuera quedan sueltos,
      5. la causa cae a CAUSA_M y, si no hay, al catalogo CIE-10 legacy.
    """

    def _montar(self, muertes=(), establishing=(), cie=(), geo=(), causas=(),
                rnacidos=(), madres=()):
        d = tempfile.mkdtemp(prefix="cargar_mm_mn_")
        self.addCleanup(shutil.rmtree, d, True)
        # El árbol Lara del legacy arranca en la raíz 67754 (DES Lara).
        arbol = [(67754, "LARA", "Direccion de Epidemiologia del Estado Lara", "", "", "", "", "1")]
        for r, n in establishing:
            padre = 67754 if r == 67754 else (r - 1)
            arbol.append((r, f"LARA-{r}", n, padre, "", "", "", "1"))
        archivos = [
            _csv("muerte.csv", CAB_MUERTE, muertes),
            _csv("establecimiento.csv", CAB_ESTABLECIMIENTO, arbol),
            _csv("cie10_legacy.csv", CAB_CIE10, cie),
            _csv("org_geografica.csv", CAB_GEO, geo),
            _csv("causa_m.csv", CAB_CAUSA_M, causas),
            _csv("nac_rnacido.csv", CAB_RNACIDO, rnacidos),
            _csv("nac_madre.csv", CAB_MADRE, madres),
        ]
        for nombre, texto in archivos:
            with open(os.path.join(d, nombre), "w", encoding="utf-8") as fh:
                fh.write(texto)
        return d

    @staticmethod
    def _muerte(id_, fecha_m, fecha_n, *, sexo=2, edad=30, embarazo=0,
                causa=0, est=1, est_ocur=None, res=0, omitidos=()):
        """Fila de muerte.csv con las 23 columnas en el orden del SQL."""
        base = [id_, fecha_m, "NOMBRE", "APELLIDO", "V12345678", sexo, edad, "A", fecha_n,
                "08:30 AM", 1, 1, est, est_ocur if est_ocur is not None else est, res,
                embarazo, causa, 0, 2, "", 0, 1, fecha_m]
        for i in omitidos:
            base[i] = ""
        return base

    # -- 1. idempotencia ----------------------------------------------------
    def test_dry_run_no_escribe(self):
        d = self._montar(muertes=[self._muerte(5001, "2026-08-10", "1950-01-01")])
        call_command("cargar_mm_mn_roto", directorio=d)
        self.assertFalse(Defuncion.objects.filter(registro_numero__startswith="LEG-CERT-").exists())

    def test_carga_y_no_duplica_al_recorrer(self):
        d = self._montar(muertes=[self._muerte(5001, "2026-08-10", "1950-01-01")])
        call_command("cargar_mm_mn_roto", directorio=d, ejecutar=True)
        self.assertEqual(Defuncion.objects.filter(registro_numero="LEG-CERT-5001").count(), 1)
        d2 = self._muerte(5002, "2026-08-11", "1951-01-01")
        self._montar(muertes=[d2])
        with open(os.path.join(d, "muerte.csv"), "w", encoding="utf-8") as fh:
            fh.write(CAB_MUERTE + "\n" + ";".join(str(x) for x in d2) + "\n")
        call_command("cargar_mm_mn_roto", directorio=d, ejecutar=True)
        self.assertEqual(Defuncion.objects.filter(registro_numero__startswith="LEG-CERT-").count(), 2)
        call_command("cargar_mm_mn_roto", directorio=d, ejecutar=True)
        self.assertEqual(Defuncion.objects.filter(registro_numero__startswith="LEG-CERT-").count(), 2)

    # -- 2. no pisa trabajo humano -----------------------------------------
    def test_no_pisa_cie_revisado_ni_causa_corregida(self):
        d = self._montar(muertes=[self._muerte(5003, "2026-08-10", "1950-01-01", causa=700)])
        call_command("cargar_mm_mn_roto", directorio=d, ejecutar=True)
        obj = Defuncion.objects.get(registro_numero="LEG-CERT-5003")
        obj.cie10_legacy = "J18.9"
        obj.cie10 = self.cie10_otro
        obj.codificacion_pendiente = False
        obj.causa_directa = "NEUMONIA (CORREGIDO A MANO)"
        obj.save()
        call_command("cargar_mm_mn_roto", directorio=d, ejecutar=True)
        obj.refresh_from_db()
        self.assertEqual(obj.cie10_legacy, "J18.9")
        self.assertEqual(obj.cie10, self.cie10_otro)
        self.assertFalse(obj.codificacion_pendiente)
        self.assertEqual(obj.causa_directa, "NEUMONIA (CORREGIDO A MANO)")

    def test_vacio_no_borra_causa_ya_cargada(self):
        """CAUSA_M vacio no puede borrar una causa que alguien ya cargo."""
        d = self._montar(muertes=[self._muerte(5004, "2026-08-10", "1950-01-01")])
        call_command("cargar_mm_mn_roto", directorio=d, ejecutar=True)
        obj = Defuncion.objects.get(registro_numero="LEG-CERT-5004")
        obj.causa_directa = "TBC"
        obj.save()
        call_command("cargar_mm_mn_roto", directorio=d, ejecutar=True)
        obj.refresh_from_db()
        self.assertEqual(obj.causa_directa, "TBC")

    # -- 3. muerte materna --------------------------------------------------
    def test_muerte_materna_por_codigo_1_y_2(self):
        """HPRIMERA 1 = al momento, 2 = ultimos 12 meses: las dos son MM."""
        filas = [self._muerte(6001 + c, "2026-08-10", "1990-01-01", sexo=1, edad=30, embarazo=c, causa=0)
                 for c in (1, 2)]
        d = self._montar(muertes=filas)
        call_command("cargar_mm_mn_roto", directorio=d, ejecutar=True)
        self.assertEqual(Defuncion.objects.filter(embarazo_o_puerperio=True).count(), 2)

    def test_no_muerte_materna_codigos_3_y_0(self):
        filas = [self._muerte(6010 + c, "2026-08-10", "1990-01-01", sexo=1, edad=30, embarazo=c)
                 for c in (0, 3)]
        d = self._montar(muertes=filas)
        call_command("cargar_mm_mn_roto", directorio=d, ejecutar=True)
        self.assertEqual(Defuncion.objects.filter(embarazo_o_puerperio=True).count(), 0)

    def test_muerte_neonatal_0_a_30_dias_inclusive(self):
        """El MN son 0-30 dias inclusive; a los 31 ya no es neonatal."""
        from io import StringIO
        filas = [self._muerte(7001, "2026-08-10", "2026-08-09"),   # 1 dia
                 self._muerte(7002, "2026-08-10", "2026-07-11"),   # 30 dias
                 self._muerte(7003, "2026-08-10", "2026-07-10")]   # 31 dias
        d = self._montar(muertes=filas)
        salida = StringIO()
        call_command("cargar_mm_mn_roto", directorio=d, ejecutar=True, stdout=salida)
        self.assertIn("mn=2", salida.getvalue())
        self.assertEqual(Defuncion.objects.filter(registro_numero__startswith="LEG-CERT-").count(), 3)

    # -- 4. organizacion ----------------------------------------------------
    def test_organizacion_por_nombre_del_arbol_lara(self):
        """Se resuelve por NOMBRE; el ID del legacy es una trampa."""
        d = self._montar(
            muertes=[self._muerte(8001, "2026-08-10", "1950-01-01", est=101, res=900)],
            establishing=[(101, "Hospital Central de Barquisimeto")],
            geo=[(900, "Estado Lara, Municipio Iribarren, Parroquia Santa Rosa")],
        )
        call_command("cargar_mm_mn_roto", directorio=d, ejecutar=True)
        obj = Defuncion.objects.get(registro_numero="LEG-CERT-8001")
        self.assertEqual(obj.organizacion, self.org_hcb)
        self.assertEqual(obj.establecimiento, "Hospital Central de Barquisimeto")
        self.assertEqual((obj.estado, obj.municipio, obj.parroquia), ("Lara", "Iribarren", "Santa Rosa"))

    def test_establecimiento_fuera_del_arbol_queda_sin_organizacion(self):
        """El hospital de otro estado existe en el catalogo pero cuelga de otra raiz."""
        d = self._montar(
            muertes=[self._muerte(8002, "2026-08-10", "1950-01-01", est=500)],
            establishing=[(500, "HOSPITAL DE OTRO ESTADO")],
        )
        call_command("cargar_mm_mn_roto", directorio=d, ejecutar=True)
        obj = Defuncion.objects.get(registro_numero="LEG-CERT-8002")
        self.assertIsNone(obj.organizacion_id)

    def test_catalogo_sin_raices_lara_aborta(self):
        """Sin las raíces NO se decide el alcance: se aborta, no se adivina."""
        d = self._montar(
            muertes=[self._muerte(8004, "2026-08-10", "1950-01-01")],
            establishing=[],
        )
        with open(os.path.join(d, "establecimiento.csv"), "w", encoding="utf-8") as fh:
            fh.write(CAB_ESTABLECIMIENTO + "\n1;X;HOSPITAL SIN RAIZ;0;;;;1\n")
        with self.assertRaisesMessage(CommandError, "raiz Lara"):
            call_command("cargar_mm_mn_roto", directorio=d, ejecutar=True)
        self.assertFalse(Defuncion.objects.filter(registro_numero__startswith="LEG-CERT-").exists())

    def test_duplicado_en_el_csv_no_revienta_el_lote(self):
        """El mismo certificado dos veces: avisa y sigue, no UNIQUE y lote perdido."""
        d = self._montar(muertes=[self._muerte(8005, "2026-08-10", "1950-01-01")],
                        establishing=[])
        with open(os.path.join(d, "muerte.csv"), "a", encoding="utf-8") as fh:
            fh.write(";".join(str(x) for x in self._muerte(8005, "2026-08-11", "1950-01-01")) + "\n")
        call_command("cargar_mm_mn_roto", directorio=d, ejecutar=True)
        self.assertEqual(Defuncion.objects.filter(registro_numero="LEG-CERT-8005").count(), 1)

    def test_limite_no_trunca_los_catalogos(self):
        """`--limite` es para los datos: si truncara el catalogo, la org quedaria mal."""
        d = self._montar(
            muertes=[self._muerte(8003, "2026-08-10", "1950-01-01", est=101)],
            establishing=[(101, "Hospital Central de Barquisimeto")],
        )
        call_command("cargar_mm_mn_roto", directorio=d, ejecutar=True, limite=1)
        obj = Defuncion.objects.get(registro_numero="LEG-CERT-8003")
        self.assertEqual(obj.organizacion, self.org_hcb)

    # -- 5. causa -----------------------------------------------------------
    def test_causa_toma_primera_linea_de_causa_m(self):
        d = self._montar(
            muertes=[self._muerte(9001, "2026-08-10", "1950-01-01", causa=700)],
            causas=[(9001, 700, 2, "SEGUNDA LINEA"), (9001, 700, 1, "PRIMERA LINEA")],
        )
        call_command("cargar_mm_mn_roto", directorio=d, ejecutar=True)
        self.assertEqual(
            Defuncion.objects.get(registro_numero="LEG-CERT-9001").causa_directa, "PRIMERA LINEA"
        )

    def test_causa_cae_al_catalogo_cie10_legacy(self):
        d = self._montar(
            muertes=[self._muerte(9002, "2026-08-10", "1950-01-01", causa=700)],
            cie=[(700, "J18", "Neumonia", "")],
        )
        call_command("cargar_mm_mn_roto", directorio=d, ejecutar=True)
        self.assertEqual(
            Defuncion.objects.get(registro_numero="LEG-CERT-9002").causa_directa, "Neumonia"
        )

    def test_sin_causa_queda_pendiente_de_codificacion(self):
        d = self._montar(muertes=[self._muerte(9003, "2026-08-10", "1950-01-01")])
        call_command("cargar_mm_mn_roto", directorio=d, ejecutar=True)
        obj = Defuncion.objects.get(registro_numero="LEG-CERT-9003")
        self.assertTrue(obj.codificacion_pendiente)
        self.assertEqual(obj.causa_directa, "")

    # -- 6. limpios ---------------------------------------------------------
    def test_encabezado_equivocado_aborta_con_mensaje_util(self):
        d = self._montar(muertes=[self._muerte(9004, "2026-08-10", "1950-01-01")])
        with open(os.path.join(d, "muerte.csv"), "w", encoding="utf-8") as fh:
            fh.write("ID;FECHA;NOMBRE\n9004;2026-08-10;X\n")
        with self.assertRaisesMessage(CommandError, "faltan columnas"):
            call_command("cargar_mm_mn_roto", directorio=d, ejecutar=True)

    def test_fecha_ilegable_se_omite_y_no_rompe(self):
        filas = [self._muerte(9005, "NO-ES-FECHA", "1950-01-01"),
                 self._muerte(9006, "2026-08-10", "1950-01-01")]
        d = self._montar(muertes=filas)
        call_command("cargar_mm_mn_roto", directorio=d, ejecutar=True)
        self.assertTrue(Defuncion.objects.filter(registro_numero="LEG-CERT-9006").exists())
        self.assertFalse(Defuncion.objects.filter(registro_numero="LEG-CERT-9005").exists())

    # -- 7. nacimientos -----------------------------------------------------
    def test_nacimiento_desde_rnacido_sin_certificado(self):
        """6 de los 29 rnacidos de agosto no tienen certificado y aun así se cargan."""
        d = self._montar(
            rnacidos=[(3001, "", "BEBE UNO", 1, "2026-08-13", 3000, 49, 1, 1, 1, 39)],
            madres=[(4001, "", "V87654321", "MARIA", "PEREZ", 30, 24, 2, "1996-04-09", 900, 1, 0, "B", 1)],
        )
        call_command("cargar_mm_mn_roto", directorio=d, ejecutar=True)
        nac = Nacimiento.objects.get(registro_numero="LEG-RN-3001")
        self.assertEqual(nac.fecha_evento, date(2026, 8, 13))
        self.assertEqual(nac.sexo, "F")
        self.assertEqual(nac.peso_gramos, 3000)
        self.assertEqual(nac.madre_cedula, "V87654321")
        self.assertEqual(nac.madre_estado_civil, "CASADA")

    def test_nacimiento_no_inventa_estado_civil(self):
        d = self._montar(
            rnacidos=[(3002, "", "BEBE", 2, "2026-08-13", 3000, 49, 1, 1, 1, 39)],
            madres=[(4002, "", "V1", "ANA", "GOMEZ", 25, 20, "", "2001-01-01", 900, 1, 0, "A", 1)],
        )
        call_command("cargar_mm_mn_roto", directorio=d, ejecutar=True)
        self.assertEqual(Nacimiento.objects.get(registro_numero="LEG-RN-3002").madre_estado_civil, "SOLTERA")

    def test_nacimiento_muerto_nace_sin_fallecido(self):
        d = self._montar(rnacidos=[(3003, "", "BEBE", 1, "2026-08-13", 0, 0, 1, 1, 2, 39)])
        call_command("cargar_mm_mn_roto", directorio=d, ejecutar=True)
        self.assertTrue(Nacimiento.objects.filter(registro_numero="LEG-RN-3003").exists())


class NacimientoEV25Tests(SISVBase):
    """El formulario de nacimiento sigue el certificado oficial EV-25.

    El EV-25 agrega identificación del recién nacido, nacionalidad y residencia
    habitual de la madre y del padre (por parroquia o comunidad del territorio) y los
    datos del responsable de la certificación. Nada de esto es obligatorio: el
    certificado mínimo se sigue creando igual que antes.
    """

    def _post(self, **extra):
        datos = self.datos_nacimiento("N-EV25", **extra)
        return self.client.post(
            "/api/registros/nacimientos/", datos, content_type="application/json"
        )

    def test_certificado_minimo_sigue_creandose(self):
        self.login(self.u_trans_hcb)
        r = self._post()
        self.assertEqual(r.status_code, 201, r.content)
        self.assertEqual(r.json()["data"]["nino_nombres"], "")

    def test_cabecera_y_recien_nacido(self):
        self.login(self.u_trans_hcb)
        r = self._post(
            nino_nombres="Anne Sofía", nino_apellidos="Pérez Rojas",
            numero_historia_clinica="HC-2026-001",
            fecha_emision="2026-02-01", numero_planilla="PL-0001",
            tipo_numero_certificado="COMPLETO",
            certificador_nombres="Dr. José Mora", certificador_cedula="V-9876543",
            certificador_matricula_mpps="MSDS-123", director_establecimiento="Dra. Rojas",
        )
        self.assertEqual(r.status_code, 201, r.content)
        d = r.json()["data"]
        self.assertEqual(d["nino_nombres"], "Anne Sofía")
        self.assertEqual(d["numero_historia_clinica"], "HC-2026-001")
        self.assertEqual(d["tipo_numero_certificado"], "COMPLETO")
        self.assertEqual(d["certificador_matricula_mpps"], "MSDS-123")
        self.assertEqual(d["director_establecimiento"], "Dra. Rojas")

    def test_sexo_hermafrodita_y_sin_informacion(self):
        self.login(self.u_trans_hcb)
        r = self._post(sexo="I")
        self.assertEqual(r.status_code, 201, r.content)
        self.assertEqual(r.json()["data"]["sexo_label"], "Hermafrodita")
        r = self._post(registro_numero="N-EV25-N", sexo="N")
        self.assertEqual(r.status_code, 201, r.content)
        self.assertEqual(r.json()["data"]["sexo_label"], "Sin información")

    def test_residencia_madre_por_parroquia(self):
        self.login(self.u_trans_hcb)
        r = self._post(
            madre_nacionalidad="V", madre_residencia="V",
            madre_residencia_direccion="Calle 5 con carrera 3",
            madre_residencia_parroquia=self.par_parroquia.pk,
        )
        self.assertEqual(r.status_code, 201, r.content)
        d = r.json()["data"]
        self.assertEqual(d["madre_nacionalidad"], "V")
        self.assertEqual(d["madre_residencia_territorio"]["parroquia"]["nombre"], "Santa Rosa")
        self.assertEqual(d["madre_residencia_territorio"]["estado"]["nombre"], "Lara")
        self.assertIsNone(d["madre_residencia_territorio"]["comunidad"])

    def test_residencia_padre_por_comunidad(self):
        self.login(self.u_trans_hcb)
        r = self._post(padre_residencia="V", padre_residencia_comunidad=self.par_comunidad.pk)
        self.assertEqual(r.status_code, 201, r.content)
        d = r.json()["data"]
        self.assertEqual(d["padre_residencia_territorio"]["comunidad"]["nombre"], "La Mata")
        self.assertEqual(d["padre_residencia_territorio"]["parroquia"]["nombre"], "Santa Rosa")

    def test_residencia_con_nivel_equivocado_da_400(self):
        self.login(self.u_trans_hcb)
        r = self._post(madre_residencia_parroquia=self.par_comunidad.pk)
        self.assertEqual(r.status_code, 400)
        self.assertIn("madre_residencia_parroquia", r.json()["errors"])

    def test_persona_atendio_parto_y_ocupaciones(self):
        self.login(self.u_trans_hcb)
        r = self._post(
            persona_atendio_parto="PARTERA", nombre_persona_atendio="Marta Rojas",
            madre_ocupacion="Docente", padre_ocupacion="Obrero",
        )
        self.assertEqual(r.status_code, 201, r.content)
        d = r.json()["data"]
        self.assertEqual(d["persona_atendio_parto"], "PARTERA")
        self.assertEqual(d["nombre_persona_atendio"], "Marta Rojas")
        self.assertEqual(d["madre_ocupacion"], "Docente")
        self.assertEqual(d["padre_ocupacion"], "Obrero")

    def test_registro_civil_complemento(self):
        self.login(self.u_trans_hcb)
        r = self._post(
            libro="L-1", folio=5, acta=12, fecha_registro="2026-02-10",
            registro_civil_nombre="Registro Civil Municipio Iribarren",
            registrador_civil_nombres="Luis Pérez", registrador_civil_cedula="V-11223344",
        )
        self.assertEqual(r.status_code, 201, r.content)
        d = r.json()["data"]
        self.assertEqual(d["fecha_registro"], "2026-02-10")
        self.assertEqual(d["registro_civil_nombre"], "Registro Civil Municipio Iribarren")
        self.assertEqual(d["registrador_civil_cedula"], "V-11223344")

    def test_detalle_de_consulta_incluye_los_campos_nuevos(self):
        from registros.presentacion import detalle_certificado

        self.login(self.u_trans_hcb)
        r = self._post(
            persona_atendio_parto="MEDICO", nombre_persona_atendio="Dr. José Mora",
            madre_ocupacion="Docente", padre_ocupacion="Obrero",
            fecha_registro="2026-02-10", registrador_civil_nombres="Luis Pérez",
        )
        self.assertEqual(r.status_code, 201, r.content)
        registro = Nacimiento.objects.get(registro_numero="N-EV25")
        planos = {
            c["campo"]: (b["grupo"], c["valor"])
            for b in detalle_certificado(registro)
            for c in b["campos"]
        }
        self.assertEqual(planos["persona_atendio_parto"], ("Recién nacido", "Médico"))
        self.assertEqual(planos["madre_ocupacion"][0], "Madre")
        self.assertEqual(planos["padre_ocupacion"][0], "Padre")
        self.assertEqual(planos["registrador_civil_nombres"][0], "Registro civil")


class ReporteSemanalMMITests(SISVBase):
    """Anexo semanal de mortalidad materna e infantil (reporte generado).

    El reporte se arma con los certificados (`Nacimiento`/`Defuncion`) y con el registro
    de investigación de MM cuando está disponible. Con la fuente legacy ausente (sqlite)
    cae al certificado y lo declara, igual que el tablero.
    """

    def setUp(self):
        self.fecha = date(2023, 5, 3)  # miércoles; la semana abre el domingo 30-04
        _, self.semana = semana_epidemiologica(self.fecha)

    def _url(self, **extra):
        params = {"anio": 2023, "semana": self.semana, **extra}
        qs = "&".join(f"{k}={v}" for k, v in params.items())
        return f"/api/registros/reportes/semanal-mmi/?{qs}"

    def _nac(self, uid, vivo=True, org=None):
        return Nacimiento.objects.create(
            registro_numero=uid, fecha_evento=self.fecha, organizacion=org or self.org_hcb,
            sexo="F", nacido_vivo=vivo, madre_nombres="Ana", madre_apellidos="Pérez",
            madre_cedula="V-1", madre_edad=25,
        )

    def _def(self, uid, fecha_nacimiento, org=None, embarazo=False, sexo="M"):
        return Defuncion.objects.create(
            registro_numero=uid, fecha_evento=self.fecha, organizacion=org or self.org_hcb,
            fallecido_nombres="Test", fallecido_apellidos="Uno", sexo=sexo,
            fecha_nacimiento=fecha_nacimiento, embarazo_o_puerperio=embarazo,
        )

    def _centro(self, data, org):
        return next(c for c in data["centros"] if c["organizacion_id"] == org.pk)

    def test_resumen_por_centro(self):
        self._nac("RN-1")
        self._nac("RN-2")
        self._nac("RN-3", vivo=False)
        self._def("D-NEO", self.fecha - timedelta(days=3))
        self._def("D-INF", self.fecha - timedelta(days=100))
        self._def("D-4", self.fecha - timedelta(days=3 * 365))
        self._def("D-NO", self.fecha - timedelta(days=40 * 365))
        self.login(self.u_admin)
        r = self.client.get(self._url())
        self.assertEqual(r.status_code, 200)
        d = r.json()["data"]
        self.assertEqual(d["semana"], self.semana)
        self.assertEqual(d["desde"], "2023-04-30")
        self.assertEqual(d["hasta"], "2023-05-06")
        c = self._centro(d, self.org_hcb)
        self.assertEqual(c["nacimientos"], 3)
        self.assertEqual(c["nacidos_vivos"], 2)
        self.assertEqual(c["nacidos_muertos"], 1)
        self.assertEqual(c["muertes_neonatales"], 1)
        self.assertEqual(c["muertes_infantiles"], 2)  # neonatal + 31-364 días
        self.assertEqual(c["muertes_1_4"], 1)
        self.assertEqual(len(c["detalle_infantil"]), 3)

    def test_muerte_fetal_cuenta_como_nacido_muerto_y_se_lista(self):
        """§54: MFETAL=1 no genera nacimiento y llega sin edad; el anexo la perdía."""
        Defuncion.objects.create(
            registro_numero="LEG-CERT-4957971", fecha_evento=self.fecha,
            organizacion=self.org_hcb, fallecido_nombres="Mateo",
            fallecido_apellidos="Cedeño", sexo="F", es_muerte_fetal=True,
        )
        self.login(self.u_admin)
        c = self._centro(self.client.get(self._url()).json()["data"], self.org_hcb)
        self.assertEqual(c["nacidos_muertos"], 1)
        self.assertEqual(c["muertes_neonatales"], 0)
        self.assertEqual(c["muertes_infantiles"], 0)
        self.assertEqual(c["detalle_infantil"], [])
        self.assertEqual(len(c["detalle_fetal"]), 1)
        self.assertEqual(c["detalle_fetal"][0]["nombres"], "Mateo")

    def test_muerte_fetal_no_entra_a_neonatal_aunque_tenga_edad(self):
        Defuncion.objects.create(
            registro_numero="LEG-CERT-FETAL-EDAD", fecha_evento=self.fecha,
            organizacion=self.org_hcb, fallecido_nombres="Fetal",
            fallecido_apellidos="Con edad", sexo="M",
            edad=2, edad_unidad="DIAS", es_muerte_fetal=True,
        )
        self.login(self.u_admin)
        c = self._centro(self.client.get(self._url()).json()["data"], self.org_hcb)
        self.assertEqual(c["nacidos_muertos"], 1)
        self.assertEqual(c["muertes_neonatales"], 0)
        self.assertEqual(len(c["detalle_infantil"]), 0)
        self.assertEqual(len(c["detalle_fetal"]), 1)

    def test_corte_neonatal_0_a_30_dias_inclusive(self):
        """30 dias sigue siendo neonatal; a los 31 pasa a mortalidad infantil."""
        self._nac("RN-30")
        self._def("D-30", self.fecha - timedelta(days=30))
        self._def("D-31", self.fecha - timedelta(days=31))
        self.login(self.u_admin)
        d = self.client.get(self._url()).json()["data"]
        c = self._centro(d, self.org_hcb)
        self.assertEqual(c["muertes_neonatales"], 1)
        self.assertEqual(c["muertes_infantiles"], 2)

    def test_edad_declarada_manda_sobre_la_fecha_de_nacimiento(self):
        """§44: 20 minutos de vida con FECHA_N un año antes sigue siendo neonatal."""
        Defuncion.objects.create(
            registro_numero="LEG-CERT-4957244", fecha_evento=self.fecha,
            organizacion=self.org_hcb, fallecido_nombres="Jacob",
            fallecido_apellidos="Cantillo", sexo="M",
            fecha_nacimiento=self.fecha - timedelta(days=365),
            edad=0, edad_unidad="HORAS",
        )
        self.login(self.u_admin)
        c = self._centro(self.client.get(self._url()).json()["data"], self.org_hcb)
        self.assertEqual(c["muertes_neonatales"], 1)
        detalle = next(x for x in c["detalle_infantil"] if x["nombres"] == "Jacob")
        self.assertEqual((detalle["edad"], detalle["unidad_edad"]), (0, "H"))

    def test_mm_sin_registro_legacy_cae_al_certificado(self):
        self._def("MM-1", None, embarazo=True)
        self._def("MM-2", None, embarazo=True)
        self._def("NO-MM", None)
        self.login(self.u_admin)
        with self.assertLogs("registros.services", level="WARNING"):
            d = self.client.get(self._url()).json()["data"]
        c = self._centro(d, self.org_hcb)
        self.assertEqual(c["mm_fuente"], "CERTIFICADO")
        self.assertEqual(c["muertes_maternas"], 2)
        self.assertEqual(c["mm_certificadas"], 2)

    def test_mm_del_registro_de_investigacion(self):
        self._def("MM-CERT", None, embarazo=False)
        caso = {
            "legacy_id": 1, "organizacion_id": self.org_hcb.pk, "fecha": "2023-05-02",
            "nacionalidad": "V", "cedula": "12345678", "nombres": "Ana",
            "apellidos": "Díaz", "edad": 27, "unidad_edad": "", "sexo": 2,
            "residencia": "Barrio X", "residencia_ubicacion": "País VENEZUELA, Estado LARA",
            "residencia_pais": None,
        }
        self.login(self.u_admin)
        with patch("registros.views.muerte_materna_por_organizacion",
                   return_value={self.org_hcb.pk: {self.semana: 1}}), \
                patch("registros.views.muerte_materna_detalle", return_value=[caso]):
            d = self.client.get(self._url()).json()["data"]
        c = self._centro(d, self.org_hcb)
        self.assertEqual(c["mm_fuente"], "REGISTRO_INVESTIGACION")
        self.assertEqual(c["muertes_maternas"], 1)
        self.assertEqual(c["detalle_materna"][0]["cedula"], "12345678")
        self.assertEqual(c["detalle_materna"][0]["unidad_edad"], "A")

    def test_alcance_centro_solo_su_centro(self):
        self._nac("RN-HCB")
        self._nac("RN-CAB", org=self.org_cabudare)
        self.login(self.u_trans_hcb)
        d = self.client.get(self._url()).json()["data"]
        self.assertEqual({c["organizacion_id"] for c in d["centros"]}, {self.org_hcb.pk})

    def test_centro_sin_datos_aparece_en_ceros(self):
        self.login(self.u_trans_cabudare)
        d = self.client.get(self._url()).json()["data"]
        self.assertEqual(len(d["centros"]), 1)
        self.assertEqual(d["centros"][0]["organizacion_id"], self.org_cabudare.pk)
        self.assertEqual(d["centros"][0]["nacimientos"], 0)

    def test_csv_tiene_resumen_y_secciones(self):
        self._nac("RN-1")
        self._def("D-NEO", self.fecha - timedelta(days=3))
        Defuncion.objects.create(
            registro_numero="LEG-CERT-FETAL", fecha_evento=self.fecha,
            organizacion=self.org_hcb, fallecido_nombres="Fetal",
            fallecido_apellidos="Uno", sexo="F", es_muerte_fetal=True,
        )
        self.login(self.u_admin)
        r = self.client.get(self._url(formato="csv"))
        self.assertTrue(r["Content-Type"].startswith("text/csv"))
        texto = b"".join(r.streaming_content).decode("utf-8-sig")
        self.assertTrue(texto.startswith("seccion,establecimiento"))
        self.assertIn("RESUMEN", texto)
        self.assertIn("INFANTIL", texto)
        self.assertIn("FETAL", texto)

    def test_semana_obligatoria(self):
        self.login(self.u_admin)
        r = self.client.get("/api/registros/reportes/semanal-mmi/?anio=2023")
        self.assertEqual(r.status_code, 400)


class ReportesMMMNTests(SISVBase):
    """MM y MI por mes y semana (módulo «Registros → MM / MI»).

    Con la fuente legacy ausente (sqlite) el MM cae al certificado y lo declara, igual
    que el tablero. La MI son los menores de 1 año (0-364 días), desglosados en
    neonatal (0-30 días inclusive) y post-neonatal (31-364), contados por el mes de la
    defunción; cada semana se asigna al mes de su domingo.
    """

    def _def(self, uid, fecha, org=None, nacimiento=None, embarazo=False, edad=None,
             unidad="", numero_certificado=""):
        return Defuncion.objects.create(
            registro_numero=uid, fecha_evento=fecha, organizacion=org or self.org_hcb,
            fallecido_nombres="Test", fallecido_apellidos="Uno", sexo="F",
            fecha_nacimiento=nacimiento, embarazo_o_puerperio=embarazo,
            edad=edad, edad_unidad=unidad, numero_certificado=numero_certificado,
        )

    def _url(self, anio=2023):
        return f"/api/registros/reportes/mm-mn-mensual/?anio={anio}"

    def _detalle(self, desde, hasta, tipo=""):
        url = f"/api/registros/reportes/mm-mi-detalle/?desde={desde}&hasta={hasta}"
        return f"{url}&tipo={tipo}" if tipo else url

    def _violenta(self, uid, fecha, org=None):
        return FichaVigilancia.objects.create(
            codigo_notificacion=uid, lote_id="LEGACY-VIOLENTA",
            nombre_evento="Muerte violenta — HOMICIDIO (legacy)",
            fecha_notificacion=fecha, fecha_evento=fecha,
            paciente_nombres="Test", paciente_apellidos="Violenta",
            organizacion=org or self.org_hcb,
        )

    def test_mm_por_mes_cae_al_certificado_sin_fuente_legacy(self):
        self._def("MM-1", date(2023, 2, 10), embarazo=True)
        self._def("MM-2", date(2023, 2, 20), embarazo=True)
        self._def("MM-3", date(2023, 5, 2), embarazo=True)
        self._def("NO-MM", date(2023, 5, 3), embarazo=False)
        self.login(self.u_admin)
        r = self.client.get(self._url())
        self.assertEqual(r.status_code, 200)
        d = r.json()["data"]
        self.assertEqual(d["mm_fuente"], "CERTIFICADO")
        self.assertEqual(len(d["meses"]), 12)
        meses = {m["mes"]: m for m in d["meses"]}
        self.assertEqual(meses[2]["mm"], 2)
        self.assertEqual(meses[5]["mm"], 1)
        self.assertEqual(meses[1]["mm"], 0)
        self.assertEqual(d["total"]["mm"], 3)
        self.assertEqual(d["total"]["mm_certificadas"], 3)

    def test_mi_0_a_364_dias_con_desglose_neonatal(self):
        self._def("MN-30", date(2023, 3, 10), nacimiento=date(2023, 2, 8))     # 30 días
        self._def("MN-31", date(2023, 3, 11), nacimiento=date(2023, 2, 8))     # 31 días
        self._def("MN-0", date(2023, 4, 1), nacimiento=date(2023, 4, 1))       # 0 días
        self._def("MN-364", date(2023, 5, 1), nacimiento=date(2022, 5, 2))     # 364 días
        self._def("ADULTO", date(2023, 5, 2), nacimiento=date(2000, 1, 1))
        self._def("SIN-FECHA-NAC", date(2023, 4, 2))
        self.login(self.u_admin)
        d = self.client.get(self._url()).json()["data"]
        meses = {m["mes"]: m for m in d["meses"]}
        self.assertEqual((meses[3]["mi"], meses[3]["mi_neonatal"], meses[3]["mi_postneonatal"]), (2, 1, 1))
        self.assertEqual((meses[4]["mi"], meses[4]["mi_neonatal"]), (1, 1))
        self.assertEqual((meses[5]["mi"], meses[5]["mi_postneonatal"]), (1, 1))
        self.assertEqual(meses[2]["mi"], 0)
        self.assertEqual(d["total"]["mi"], 4)
        self.assertEqual(d["total"]["mi_neonatal"], 2)
        self.assertEqual(d["total"]["mi_postneonatal"], 2)

    def test_mi_usa_la_edad_declarada_sobre_la_fecha_de_nacimiento(self):
        """§44: el certificado 4957244 murió a los 20 minutos y trae FECHA_N un año antes."""
        self._def("CERT-4957244", date(2026, 1, 10), nacimiento=date(2025, 1, 10),
                  edad=0, unidad="HORAS")
        self._def("EDAD-ANIOS", date(2026, 1, 11), edad=1, unidad="ANIOS")
        self.login(self.u_admin)
        d = self.client.get(self._url(anio=2026)).json()["data"]
        meses = {m["mes"]: m for m in d["meses"]}
        self.assertEqual(meses[1]["mi"], 1)
        self.assertEqual(meses[1]["mi_neonatal"], 1)
        self.assertEqual(meses[1]["mi_postneonatal"], 0)

    def test_meses_siempre_son_doce_con_nombre(self):
        self.login(self.u_admin)
        d = self.client.get(self._url(anio=2026)).json()["data"]
        self.assertEqual([m["mes"] for m in d["meses"]], list(range(1, 13)))
        self.assertEqual(d["meses"][0]["nombre"], "enero")
        self.assertEqual(d["meses"][11]["nombre"], "diciembre")
        self.assertEqual(
            d["total"],
            {"mm": 0, "mv": 0, "mm_mv": 0, "mi": 0, "mi_neonatal": 0,
             "mi_postneonatal": 0, "mm_certificadas": 0},
        )

    def test_semanas_por_mes_y_corte_del_domingo(self):
        """Cada mes cuenta solo los días de sus semanas: la suma cuadra con el mes."""
        # 2023-03-01 es miércoles: su semana empieza el domingo 26/02 (febrero).
        self._def("MM-FEB", date(2023, 3, 1), embarazo=True)
        # 2023-03-31 es viernes: su semana empieza el domingo 26/03 (marzo).
        self._def("MM-MAR", date(2023, 3, 31), embarazo=True)
        self.login(self.u_admin)
        d = self.client.get(self._url(anio=2023)).json()["data"]
        meses = {m["mes"]: m for m in d["meses"]}
        self.assertEqual(meses[3]["mm"], 2)
        self.assertEqual(sum(s["mm"] for s in meses[3]["semanas"]), 2)
        # Febrero lista la misma semana, pero recortada a sus días: sin casos.
        self.assertEqual(meses[2]["mm"], 0)
        self.assertEqual(sum(s["mm"] for s in meses[2]["semanas"]), 0)
        en_febrero = next(s for s in meses[2]["semanas"] if s["desde"] == "2023-02-26")
        en_marzo = next(s for s in meses[3]["semanas"] if s["desde"] == "2023-02-26")
        self.assertEqual((en_febrero["mm"], en_marzo["mm"]), (0, 1))
        self.assertEqual((en_febrero["detalle_desde"], en_febrero["detalle_hasta"]),
                         ("2023-02-26", "2023-02-28"))
        self.assertEqual((en_marzo["detalle_desde"], en_marzo["detalle_hasta"]),
                         ("2023-03-01", "2023-03-04"))
        self.assertTrue(en_febrero["parcial"] and en_marzo["parcial"])
        for m in (2, 3):
            for s in meses[m]["semanas"]:
                desde = date.fromisoformat(s["desde"])
                hasta = date.fromisoformat(s["hasta"])
                self.assertEqual(desde.weekday(), 6)   # domingo
                self.assertEqual(hasta.weekday(), 5)   # sábado
                self.assertEqual((hasta - desde).days, 6)
                # El rango del detalle siempre cae dentro del mes que lo lista.
                self.assertGreaterEqual(s["detalle_desde"], f"2023-{m:02d}-01")
                self.assertLessEqual(s["detalle_hasta"], s["hasta"])
        # La suma de las semanas de cada mes es el total del mes (MM, violentas y MI).
        for m in d["meses"]:
            self.assertEqual(sum(s["mm"] for s in m["semanas"]), m["mm"])
            self.assertEqual(sum(s["mv"] for s in m["semanas"]), m["mv"])
            self.assertEqual(sum(s["mi"] for s in m["semanas"]), m["mi"])
        # Año epidemiológico 2023 completo: 52 semanas únicas (algunas, en dos meses).
        unicas = {(s["anio"], s["semana"]) for m in d["meses"] for s in m["semanas"]}
        self.assertEqual(len(unicas), 52)
        self.assertGreaterEqual(sum(len(m["semanas"]) for m in d["meses"]), 52)
        self.assertEqual(
            sum(s["mm"] for m in d["meses"] for s in m["semanas"]), d["total"]["mm"])

    def test_mes_cuenta_solo_sus_dias_y_el_detalle_cuadra(self):
        """Junio 2026: 5 MM, aunque 2 caigan en la semana que empieza el 31/05."""
        self._def("MM-01", date(2026, 6, 1), embarazo=True, numero_certificado="8001")
        self._def("MM-04", date(2026, 6, 4), embarazo=True, numero_certificado="8002")
        self._def("MM-27", date(2026, 6, 27), embarazo=True, numero_certificado="8003")
        self._def("MM-28", date(2026, 6, 28), embarazo=True, numero_certificado="8004")
        self._def("MM-30", date(2026, 6, 30), embarazo=True, numero_certificado="8005")
        self.login(self.u_admin)
        d = self.client.get(self._url(anio=2026)).json()["data"]
        meses = {m["mes"]: m for m in d["meses"]}
        junio, mayo = meses[6], meses[5]
        self.assertEqual(junio["mm"], 5)
        self.assertEqual(sum(s["mm"] for s in junio["semanas"]), 5)
        self.assertEqual(sum(s["mm"] for s in mayo["semanas"]), mayo["mm"])
        # La semana del 31/05 se lista en los dos meses, cada uno con su parte.
        en_mayo = next(s for s in mayo["semanas"] if s["desde"] == "2026-05-31")
        en_junio = next(s for s in junio["semanas"] if s["desde"] == "2026-05-31")
        self.assertEqual((en_mayo["mm"], en_junio["mm"]), (0, 2))
        self.assertEqual((en_junio["detalle_desde"], en_junio["detalle_hasta"]),
                         ("2026-06-01", "2026-06-06"))
        self.assertTrue(en_junio["parcial"])
        # El «Ver certificados (N)» de la fila lista exactamente esos N casos.
        det = self.client.get(
            self._detalle(en_junio["detalle_desde"], en_junio["detalle_hasta"], "MM")
        ).json()["data"]
        self.assertEqual(len(det["filas"]), en_junio["mm"])
        self.assertEqual(
            {f["numero_certificado"] for f in det["filas"]}, {"8001", "8002"})

    def test_semanas_no_muestran_semanas_futuras(self):
        hoy = date.today()
        self.login(self.u_admin)
        d = self.client.get(self._url(anio=hoy.year)).json()["data"]
        for m in d["meses"]:
            for s in m["semanas"]:
                self.assertLessEqual(date.fromisoformat(s["desde"]), hoy)

    def test_violentas_se_suman_aparte_y_en_el_total(self):
        self._def("MM-1", date(2023, 2, 10), embarazo=True)
        self._violenta("VIOL-1", date(2023, 2, 12))
        self._violenta("VIOL-2", date(2023, 2, 20))
        self._violenta("VIOL-3", date(2023, 4, 2))
        # Una ficha de otro lote no cuenta como violenta.
        FichaVigilancia.objects.create(
            codigo_notificacion="MMI-1", lote_id="LEGACY-MMI",
            nombre_evento="Caso de mortalidad materno-infantil (legacy)",
            fecha_notificacion=date(2023, 2, 15), fecha_evento=date(2023, 2, 15),
            paciente_nombres="Test", paciente_apellidos="Mmi",
            organizacion=self.org_hcb,
        )
        self.login(self.u_admin)
        d = self.client.get(self._url()).json()["data"]
        meses = {m["mes"]: m for m in d["meses"]}
        self.assertEqual(meses[2]["mm"], 1)
        self.assertEqual(meses[2]["mv"], 2)
        self.assertEqual(meses[2]["mm_mv"], 3)
        self.assertEqual(meses[4]["mv"], 1)
        self.assertEqual(d["total"]["mm"], 1)
        self.assertEqual(d["total"]["mv"], 3)
        self.assertEqual(d["total"]["mm_mv"], 4)

    def test_violentas_respetan_alcance(self):
        self._violenta("VIOL-HCB", date(2023, 2, 12), org=self.org_hcb)
        self._violenta("VIOL-CAB", date(2023, 2, 13), org=self.org_cabudare)
        self.login(self.u_trans_hcb)
        d = self.client.get(self._url()).json()["data"]
        self.assertEqual(d["total"]["mv"], 1)

    def test_respeta_alcance_de_centro(self):
        self._def("MM-HCB", date(2023, 2, 10), org=self.org_hcb, embarazo=True)
        self._def("MM-CAB", date(2023, 2, 11), org=self.org_cabudare, embarazo=True)
        self._def("MN-HCB", date(2023, 3, 10), org=self.org_hcb, nacimiento=date(2023, 3, 1))
        self._def("MN-CAB", date(2023, 3, 12), org=self.org_cabudare, nacimiento=date(2023, 3, 2))
        self.login(self.u_trans_hcb)
        d = self.client.get(self._url()).json()["data"]
        self.assertEqual(d["total"]["mm"], 1)
        self.assertEqual(d["total"]["mi"], 1)
        self.assertEqual(d["total"]["mi_neonatal"], 1)

    def test_alias_mm_mi_responde_igual(self):
        """La ruta nueva `mm-mi-mensual/` y la heredada `mm-mn-mensual/` son la misma vista."""
        self.login(self.u_admin)
        nueva = self.client.get("/api/registros/reportes/mm-mi-mensual/?anio=2023")
        vieja = self.client.get("/api/registros/reportes/mm-mn-mensual/?anio=2023")
        self.assertEqual(nueva.status_code, 200)
        self.assertEqual(nueva.json(), vieja.json())

    def test_exige_sesion(self):
        self.client.logout()
        r = self.client.get(self._url())
        self.assertIn(r.status_code, (401, 403))

    # --- Detalle de la semana: qué certificados componen el número de la tabla ---

    def test_detalle_semana_lista_certificados_y_cuadra_con_el_contador(self):
        """Semana del domingo 12/02/2023 al sábado 18/02/2023."""
        self._def("MI-NEO", date(2023, 2, 14), nacimiento=date(2023, 2, 1),
                  numero_certificado="7001")
        self._def("MI-POST", date(2023, 2, 15), nacimiento=date(2022, 6, 1),
                  numero_certificado="7002")
        self._def("MM-1", date(2023, 2, 16), embarazo=True, numero_certificado="7003")
        self._violenta("VIOL-1", date(2023, 2, 17))
        self._def("FUERA", date(2023, 3, 1), nacimiento=date(2023, 2, 20),
                  numero_certificado="7004")
        self.login(self.u_admin)

        # Lo que dice la tabla semanal...
        d = self.client.get(self._url(anio=2023)).json()["data"]
        semana = next(s for m in d["meses"] for s in m["semanas"] if s["desde"] == "2023-02-12")

        # ...es exactamente lo que lista el detalle.
        det = self.client.get(self._detalle("2023-02-12", "2023-02-18")).json()["data"]
        self.assertEqual(det["mm_fuente"], "CERTIFICADO")
        self.assertEqual(det["total"]["mi"], semana["mi"])
        self.assertEqual(det["total"]["mi_neonatal"], semana["mi_neonatal"])
        self.assertEqual(det["total"]["mi_postneonatal"], semana["mi_postneonatal"])
        self.assertEqual(det["total"]["mm"], semana["mm"])
        self.assertEqual(det["total"]["mv"], semana["mv"])
        self.assertEqual(det["total"]["mi"], 2)
        self.assertEqual(det["total"]["mm"], 1)
        self.assertEqual(det["total"]["mv"], 1)
        self.assertEqual(det["total"]["mm_mv"], 2)

        self.assertEqual(len(det["filas"]), 4)
        numeros = {
            f["numero_certificado"] for f in det["filas"] if f["modulo"] == "defunciones"
        }
        self.assertEqual(numeros, {"7001", "7002", "7003"})
        # Orden: primero la MI neonatal, después la post-neonatal, luego MM y la violenta.
        self.assertEqual(
            [f["tipo"] for f in det["filas"]],
            ["MI_NEONATAL", "MI_POSTNEONATAL", "MM", "VIOLENTA"],
        )
        primera = det["filas"][0]
        self.assertEqual(primera["nombres"], "Test")
        self.assertEqual(primera["apellidos"], "Uno")
        self.assertEqual(primera["dias_vida"], 13)
        self.assertTrue(primera["consultable"])
        self.assertEqual(primera["id"], Defuncion.objects.get(registro_numero="MI-NEO").pk)

        # El filtro por tipo deja solo la serie de la pantalla.
        solo_mi = self.client.get(self._detalle("2023-02-12", "2023-02-18", "MI")).json()["data"]
        self.assertEqual(
            [f["tipo"] for f in solo_mi["filas"]], ["MI_NEONATAL", "MI_POSTNEONATAL"]
        )
        solo_mm = self.client.get(self._detalle("2023-02-12", "2023-02-18", "MM")).json()["data"]
        self.assertEqual([f["tipo"] for f in solo_mm["filas"]], ["MM", "VIOLENTA"])

    def test_detalle_respeta_alcance(self):
        self._def("MI-HCB", date(2023, 2, 14), org=self.org_hcb, nacimiento=date(2023, 2, 1))
        self._def("MI-CAB", date(2023, 2, 15), org=self.org_cabudare, nacimiento=date(2023, 2, 1))
        self._violenta("VIOL-HCB", date(2023, 2, 16), org=self.org_hcb)
        self._violenta("VIOL-CAB", date(2023, 2, 17), org=self.org_cabudare)
        self.login(self.u_trans_hcb)
        det = self.client.get(self._detalle("2023-02-12", "2023-02-18")).json()["data"]
        self.assertEqual(det["total"]["mi"], 1)
        self.assertEqual(det["total"]["mv"], 1)
        self.assertEqual(
            {f["centro"] for f in det["filas"]}, {"Hospital Central de Barquisimeto"}
        )

    def test_detalle_mm_entrega_la_edad_en_anios(self):
        """La API rotula la unidad como «ANIOS», no con el código crudo del legacy."""
        caso = {
            "legacy_id": 997152827, "organizacion_id": self.org_hcb.pk,
            "fecha": "2026-01-31", "nacionalidad": "V", "cedula": "",
            "nombres": "Darianny", "apellidos": "Mendoza", "edad": 21,
            "unidad_edad": "A", "sexo": 2, "residencia": "",
            "residencia_ubicacion": "", "residencia_pais": None,
        }
        self.login(self.u_admin)
        with patch("registros.views.muerte_materna_detalle", return_value=[caso]):
            det = self.client.get(
                self._detalle("2026-01-25", "2026-01-31", "MM")).json()["data"]
        self.assertEqual(det["mm_fuente"], "REGISTRO_INVESTIGACION")
        self.assertEqual([f["tipo"] for f in det["filas"]], ["MM"])
        fila = det["filas"][0]
        self.assertEqual((fila["edad"], fila["edad_unidad"]), (21, "ANIOS"))

    def test_servicio_mm_normaliza_la_unidad_sucia_a_anios(self):
        """§21.4: `RENGLON_CASOSMM` trae D/M/H con edades de 15 a 49; se informa en años.

        El caso «21 D» de la semana 4/2026 es una mujer de 21 años, no un bebé de
        21 días: el formulario legacy arrastra la unidad de otro campo. La unidad
        se normaliza en la fuente, para todos los consumidores.
        """
        from registros.services import muerte_materna_detalle

        class _Cursor:
            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def execute(self, *args):
                pass

            def fetchall(self):
                return [(
                    997152827, date(2026, 1, 31), 123, "V", "", "Darianny",
                    "Mendoza", 21, "D", 2, 0, "", "",
                )]

        class _Conexion:
            def cursor(self):
                return _Cursor()

        with patch("registros.services.connection", _Conexion()), \
                patch("registros.services._resolver_organizaciones",
                      return_value={123: self.org_hcb.pk}):
            detalle = muerte_materna_detalle(date(2026, 1, 25), date(2026, 1, 31))
        self.assertEqual(len(detalle), 1)
        self.assertEqual(detalle[0]["unidad_edad"], "A")

    def test_detalle_semana_sin_casos(self):
        self.login(self.u_admin)
        det = self.client.get(self._detalle("2023-02-12", "2023-02-18")).json()["data"]
        self.assertEqual(det["filas"], [])
        self.assertEqual(det["total"]["mi"], 0)
        self.assertEqual(det["total"]["mm"], 0)

    def test_detalle_exige_rango_y_tipo_validos(self):
        self.login(self.u_admin)
        self.assertEqual(
            self.client.get("/api/registros/reportes/mm-mi-detalle/").status_code, 400
        )
        self.assertEqual(
            self.client.get(self._detalle("2023-02-18", "2023-02-12")).status_code, 400
        )
        self.assertEqual(
            self.client.get(self._detalle("2023-02-12", "2023-02-18", "XX")).status_code, 400
        )


class SugerenciaCatalogoTests(SISVBase):
    """La sugerencia de codificación es offline: solo cruza texto con el catálogo CIE."""

    def test_prefiere_el_codigo_mas_especifico(self):
        from registros.sugerencia import sugerir

        obj = Defuncion(version_cie="CIE11", causa_primera_parte="Dengue grave")
        res = sugerir(obj)
        self.assertEqual(res["origen"], "CATALOGO")
        self.assertEqual(res["causa_basica"]["codigo"], self.cie11_subgrupo.codigo)

    def test_sin_texto_no_hay_candidatos(self):
        from registros.sugerencia import sugerir

        res = sugerir(Defuncion(version_cie="CIE11"))
        self.assertIsNone(res["causa_basica"])
        self.assertEqual(res["candidatos"], [])

    def test_crosswalk_del_codigo_legacy(self):
        from registros.sugerencia import sugerir

        obj = Defuncion(version_cie="CIE11", cie10_legacy="J18.9")
        res = sugerir(obj)
        self.assertEqual(res["causa_basica"]["codigo"], self.cie11_categoria.codigo)
        self.assertEqual(res["causa_basica"]["fuente"], "CROSSWALK")
        # §41: el origen distingue la propuesta fiable (legacy) de la arriesgada (texto).
        self.assertEqual(res["origen"], "LEGACY")

    def test_origen_catalogo_solo_cuando_sale_del_texto(self):
        """Sin código legacy, la propuesta sale del texto y el origen queda CATALOGO."""
        from registros.sugerencia import sugerir

        res = sugerir(Defuncion(version_cie="CIE11", causa_primera_parte="Dengue grave"))
        self.assertEqual(res["causa_basica"]["fuente"], "CIE11")
        self.assertEqual(res["origen"], "CATALOGO")


class ProponerCodificacionTests(SISVBase):
    """`proponer_codificacion` llena la sugerencia pero NUNCA confirma la codificación.

    Es la regla del flujo (codificador.md): la persona que codifica decide caso por caso.
    """

    def _defuncion(self, numero, **extra):
        datos = {
            "registro_numero": numero,
            # 2023-06-01 es posterior al corte (FECHA_CORTE_CIE11 = 2022-01-01) → CIE11.
            "fecha_evento": "2023-06-01",
            "version_cie": "CIE11",
            "fallecido_nombres": "X",
        }
        datos.update(extra)
        return Defuncion.objects.create(**datos)

    def _correr(self, *args):
        from io import StringIO

        from django.core.management import call_command

        salida = StringIO()
        call_command("proponer_codificacion", *args, stdout=salida)
        return salida.getvalue()

    def test_deja_la_propuesta_sin_confirmar(self):
        d = self._defuncion("P-1", cie10_legacy="J18.9")
        self._correr("--limite", "1", "--ejecutar")

        d.refresh_from_db()
        self.assertEqual(d.sugerencia_codigo, self.cie11_categoria.codigo)
        self.assertEqual(d.sugerencia_origen, "LEGACY")
        self.assertIsNotNone(d.sugerencia_en)
        # Lo esencial: sigue pendiente de confirmación humana.
        self.assertIsNone(d.codificado_en)
        self.assertIsNone(d.codificado_por)

    def test_no_reescribe_lo_ya_propuesto(self):
        d = self._defuncion("P-2", cie10_legacy="J18.9")
        self._correr("--limite", "1", "--ejecutar")
        d.refresh_from_db()
        primera = d.sugerencia_en

        self._correr("--limite", "1", "--ejecutar")
        d.refresh_from_db()
        self.assertEqual(d.sugerencia_en, primera)

    def test_no_pisa_la_sugerencia_que_vino_del_legacy(self):
        """§52: el motor de texto no reemplaza una sugerencia con `origen=LEGACY`.

        La fuente fiable es el código que ya estaba en el certificado; recalcularla es
        trabajo de `importar_codificacion_legacy --rehacer`, no de este comando. Ni
        siquiera con `--rehacer`, que aquí solo refresca las propuestas de texto.
        """
        from django.utils import timezone

        d = self._defuncion("P-6", cie10_legacy="J18.9")
        Defuncion.objects.filter(pk=d.pk).update(
            sugerencia_codigo="1A00",
            sugerencia_titulo="Cólera",
            sugerencia_origen="LEGACY",
            sugerencia_en=timezone.now(),
        )

        salida = self._correr("--limite", "5", "--rehacer", "--ejecutar")

        d.refresh_from_db()
        self.assertEqual(d.sugerencia_codigo, "1A00")
        self.assertEqual(d.sugerencia_origen, "LEGACY")
        self.assertIn("omitidos por legacy: 1", salida)
        self.assertIsNone(d.codificado_en)

    def test_rehacer_refresca_la_ficha_aunque_el_codigo_no_cambie(self):
        """`--rehacer` reescribe la metainformación: reclassifica el `origen` obsoleto.

        Caso real (§41): 42 propuestas guardadas antes de añadir el origen LEGACY seguían
        marcadas CATALOGO aunque venían del código del certificado.
        """
        d = self._defuncion("P-5", cie10_legacy="J18.9")
        self._correr("--limite", "1", "--ejecutar")
        d.refresh_from_db()
        # Simula la propuesta antigua con el origen mal rotulado.
        Defuncion.objects.filter(pk=d.pk).update(sugerencia_origen="CATALOGO")
        primera = d.sugerencia_en

        self._correr("--limite", "1", "--rehacer", "--ejecutar")
        d.refresh_from_db()
        self.assertEqual(d.sugerencia_origen, "LEGACY")
        self.assertNotEqual(d.sugerencia_en, primera)  # se refrescó
        self.assertIsNone(d.codificado_en)  # y sigue sin confirmar

    def test_dry_run_no_escribe(self):
        d = self._defuncion("P-3", cie10_legacy="J18.9")
        salida = self._correr("--limite", "1")
        self.assertIn("DRY-RUN", salida)
        d.refresh_from_db()
        self.assertEqual(d.sugerencia_codigo, "")
        self.assertIsNone(d.sugerencia_en)

    def test_sin_codigo_legacy_no_cae_al_texto_por_defecto(self):
        """La propuesta por texto es arriesgada: por defecto NO se guarda (§41)."""
        d = self._defuncion("P-4", causa_primera_parte="Dengue grave")
        self._correr("--limite", "1", "--ejecutar")
        d.refresh_from_db()
        self.assertEqual(d.sugerencia_codigo, "")

        self._correr("--limite", "1", "--todo", "--rehacer", "--ejecutar")
        d.refresh_from_db()
        self.assertEqual(d.sugerencia_origen, "CATALOGO")
        self.assertIsNone(d.codificado_en)


class ConsultaYConfirmacionTests(SISVBase):
    """Consulta por número (detalle completo) y confirmación de codificación con auditoría."""

    def _defuncion(self, numero="D-0001", **extra):
        datos = {
            "registro_numero": numero,
            "fecha_evento": "2023-05-01",
            "version_cie": "CIE11",
            "sexo": "M",
            "fallecido_nombres": "Juan",
            "fallecido_apellidos": "Pérez",
            "causa_primera_parte": "Dengue grave",
            "cie11": self.cie11_categoria.pk,
        }
        datos.update(extra)
        return self.client.post("/api/registros/defunciones/", datos, content_type="application/json")

    def _consulta(self, numero, modulo="defunciones"):
        return self.client.get(f"/api/registros/consulta/?modulo={modulo}&numero={numero}")

    def test_consulta_devuelve_detalle_completo_y_sugerencia(self):
        self.login(self.u_trans_hcb)
        self._defuncion()
        self.login(self.u_cod_hcb)
        r = self._consulta("D-0001")
        self.assertEqual(r.status_code, 200)
        data = r.json()["data"]
        self.assertEqual(data["numero"], "D-0001")
        self.assertTrue(data["puede_codificar"])
        grupos = [b["grupo"] for b in data["detalle"]]
        self.assertIn("Certificación médica", grupos)
        self.assertIn("Codificación CIE", grupos)
        campos = {c["campo"]: c["valor"] for b in data["detalle"] for c in b["campos"]}
        self.assertEqual(campos["causa_primera_parte"], "Dengue grave")
        self.assertEqual(campos["fallecido_nombres"], "Juan")
        self.assertEqual(data["sugerencia"]["codigo"], self.cie11_subgrupo.codigo)
        self.assertEqual(data["sugerencia"]["version"], "CIE11")

    def test_consulta_fuera_de_alcance_es_404(self):
        self.login(self.u_trans_hcb)
        self._defuncion("D-0002")
        self.login(self.u_trans_cabudare)
        self.assertEqual(self._consulta("D-0002").status_code, 404)

    def test_numero_inexistente_es_404(self):
        self.login(self.u_cod_hcb)
        self.assertEqual(self._consulta("NO-EXISTE").status_code, 404)

    def test_consulta_por_id_abre_ese_registro_y_no_el_mas_reciente(self):
        """El detalle semanal abre por id: el número impreso se repite en el histórico."""
        self.login(self.u_trans_hcb)
        self._defuncion("D-0008", numero_certificado="7001")
        self._defuncion("D-0009", numero_certificado="7001")
        self.login(self.u_cod_hcb)
        objetivo = Defuncion.objects.get(registro_numero="D-0009")
        r = self.client.get(f"/api/registros/consulta/?modulo=defunciones&id={objetivo.pk}")
        self.assertEqual(r.status_code, 200)
        data = r.json()["data"]
        self.assertEqual(data["numero"], "D-0009")
        self.assertEqual(data["numero_origen"], "id")
        self.assertEqual(data["numero_fisico"], "7001")

    def test_consulta_por_id_fuera_de_alcance_es_404(self):
        self.login(self.u_trans_hcb)
        self._defuncion("D-0010")
        objetivo = Defuncion.objects.get(registro_numero="D-0010")
        self.login(self.u_trans_cabudare)
        r = self.client.get(f"/api/registros/consulta/?modulo=defunciones&id={objetivo.pk}")
        self.assertEqual(r.status_code, 404)

    def test_confirmar_registra_auditoria_y_codigo(self):
        self.login(self.u_trans_hcb)
        self._defuncion("D-0003")
        self.login(self.u_cod_hcb)
        sugerido = self._consulta("D-0003").json()["data"]["sugerencia"]["codigo"]
        r = self.client.post(
            "/api/registros/consulta/confirmar/",
            {"modulo": "defunciones", "numero": "D-0003", "codigo": sugerido},
            content_type="application/json",
        )
        self.assertEqual(r.status_code, 200)
        data = r.json()["data"]
        self.assertEqual(data["codificado_por"], self.u_cod_hcb.pk)
        self.assertIsNotNone(data["codificado_en"])
        self.assertFalse(data["codificacion_pendiente"])
        obj = Defuncion.objects.get(registro_numero="D-0003")
        self.assertEqual(obj.codificado_por_id, self.u_cod_hcb.pk)
        self.assertEqual(obj.sugerencia_codigo, sugerido)
        self.assertEqual(obj.cie11.codigo, sugerido)

    def test_transcriptor_no_puede_confirmar(self):
        self.login(self.u_trans_hcb)
        self._defuncion("D-0004")
        r = self.client.post(
            "/api/registros/consulta/confirmar/",
            {"modulo": "defunciones", "numero": "D-0004", "codigo": self.cie11_subgrupo.codigo},
            content_type="application/json",
        )
        self.assertEqual(r.status_code, 403)

    def test_codigo_inexistente_es_400(self):
        self.login(self.u_trans_hcb)
        self._defuncion("D-0005")
        self.login(self.u_cod_hcb)
        r = self.client.post(
            "/api/registros/consulta/confirmar/",
            {"modulo": "defunciones", "numero": "D-0005", "codigo": "ZZZ.9"},
            content_type="application/json",
        )
        self.assertEqual(r.status_code, 400)

    def test_version_incoherente_con_la_fecha_es_400(self):
        self.login(self.u_trans_hcb)
        self._defuncion("D-0006", fecha_evento="2020-03-01", version_cie="CIE10",
                        cie10=self.cie10_antiguo.pk, cie11=None)
        self.login(self.u_cod_hcb)
        r = self.client.post(
            "/api/registros/consulta/confirmar/",
            {"modulo": "defunciones", "numero": "D-0006", "version_cie": "CIE11",
             "codigo": self.cie11_subgrupo.codigo},
            content_type="application/json",
        )
        self.assertEqual(r.status_code, 400)

    def test_sugerencia_no_se_recalcula_tras_confirmar(self):
        self.login(self.u_trans_hcb)
        self._defuncion("D-0007")
        self.login(self.u_cod_hcb)
        en1 = self._consulta("D-0007").json()["data"]["sugerencia"]["en"]
        self.client.post(
            "/api/registros/consulta/confirmar/",
            {"modulo": "defunciones", "numero": "D-0007", "codigo": self.cie11_subgrupo.codigo},
            content_type="application/json",
        )
        data = self._consulta("D-0007").json()["data"]
        self.assertEqual(data["sugerencia"]["en"], en1)
        self.assertIsNotNone(data["registro"]["codificado_en"])

    def test_sugerencia_legacy_no_se_pisa_al_abrir(self):
        """§52: la propuesta que sale del código del legacy manda sobre el texto."""
        self.login(self.u_trans_hcb)
        self._defuncion("D-0008")
        d = Defuncion.objects.get(registro_numero="D-0008")
        detalle = {
            "texto": "Diabetes mellitus",
            "version": "CIE11",
            "origen": "LEGACY",
            "causa_basica": {
                "codigo": self.cie11_categoria.codigo,
                "titulo": self.cie11_categoria.titulo,
                "fuente": "INTERVALO_A",
            },
            "candidatos": [],
        }
        Defuncion.objects.filter(pk=d.pk).update(
            sugerencia_codigo=self.cie11_categoria.codigo,
            sugerencia_titulo=self.cie11_categoria.titulo,
            sugerencia_origen="LEGACY",
            sugerencia_json=detalle,
            sugerencia_en="2026-12-01T10:00:00Z",
        )
        self.login(self.u_cod_hcb)
        data = self._consulta("D-0008").json()["data"]
        self.assertEqual(data["sugerencia"]["origen"], "LEGACY")
        self.assertEqual(data["sugerencia"]["codigo"], self.cie11_categoria.codigo)
        self.assertEqual(data["sugerencia"]["version"], "CIE11")
        self.assertEqual(data["sugerencia"]["detalle"], detalle)
        # Sigue sin confirmar: la abrir solo se muestra, no se codifica.
        self.assertIsNone(data["registro"]["codificado_en"])


class ConsultaPorNumeroFisicoTests(SISVBase):
    """§31: se busca por el número impreso del certificado, con respaldo al legacy.

    El operario tiene el papel en la mano: el número que teclea es el de la planilla o el
    del MSDS, no el `LEG-CERT-<id>` de Oracle.
    """

    def _defuncion(self, numero, fisico="", fecha="2023-05-01", **extra):
        datos = {
            "registro_numero": numero,
            "numero_certificado": fisico,
            "fecha_evento": fecha,
            "version_cie": "CIE11",
            "sexo": "M",
            "fallecido_nombres": "Juan",
            "fallecido_apellidos": "Pérez",
            "causa_primera_parte": "Dengue grave",
            "cie11": self.cie11_categoria.pk,
        }
        datos.update(extra)
        return self.client.post("/api/registros/defunciones/", datos, content_type="application/json")

    def _consulta(self, numero, modulo="defunciones"):
        return self.client.get(f"/api/registros/consulta/?modulo={modulo}&numero={numero}")

    def _nacimiento(self, numero, planilla="", fecha="2023-05-01"):
        return self.crear_nacimiento(numero, fecha=fecha, numero_planilla=planilla)

    def test_defuncion_por_numero_impreso(self):
        self.login(self.u_trans_hcb)
        self.assertEqual(self._defuncion("LEG-CERT-999473093", "5143453").status_code, 201)
        self.login(self.u_cod_hcb)
        r = self._consulta("5143453")
        self.assertEqual(r.status_code, 200)
        data = r.json()["data"]
        self.assertEqual(data["numero_origen"], "fisico")
        self.assertEqual(data["numero_fisico"], "5143453")
        # `numero` sigue siendo el identificador único con el que se confirma.
        self.assertEqual(data["numero"], "LEG-CERT-999473093")
        self.assertEqual(data["coincidencias"], 1)
        self.assertEqual(data["aviso"], "")

    def test_nacimiento_por_numero_de_planilla(self):
        self.login(self.u_trans_hcb)
        self.assertEqual(self._nacimiento("LEG-RN-1", "0123456").status_code, 201)
        r = self._consulta("0123456", modulo="nacimientos")
        self.assertEqual(r.status_code, 200)
        data = r.json()["data"]
        self.assertEqual(data["numero_origen"], "fisico")
        self.assertEqual(data["numero"], "LEG-RN-1")
        self.assertEqual(data["numero_fisico"], "0123456")

    def test_respaldo_al_numero_de_registro_legacy(self):
        self.login(self.u_trans_hcb)
        self._defuncion("LEG-CERT-42", "5143453")
        data = self._consulta("LEG-CERT-42").json()["data"]
        self.assertEqual(data["numero_origen"], "registro")
        self.assertEqual(data["numero"], "LEG-CERT-42")

    def test_numero_con_puntos_o_espacios_se_encuentra_sin_ellos(self):
        self.login(self.u_trans_hcb)
        self.assertEqual(self._defuncion("LEG-CERT-7", "7.449.2").status_code, 201)
        self.assertEqual(self._defuncion("LEG-CERT-9", ".223487").status_code, 201)
        self.assertEqual(self._nacimiento("LEG-RN-9", "047 07745").status_code, 201)
        self.assertEqual(self._consulta("74492").json()["data"]["numero_fisico"], "7.449.2")
        # Separadores en los extremos y entre los dígitos (dato transcrito del legacy, §35).
        self.assertEqual(self._consulta("223487").json()["data"]["numero_fisico"], ".223487")
        self.assertEqual(
            self._consulta("04707745", modulo="nacimientos").json()["data"]["numero_fisico"], "047 07745"
        )

    def test_numero_impreso_repetido_avisa_y_devuelve_el_mas_reciente(self):
        self.login(self.u_trans_hcb)
        self._defuncion("LEG-CERT-1", "555000", fecha="2023-05-01")
        self._defuncion("LEG-CERT-2", "555000", fecha="2023-07-15")
        self.login(self.u_cod_hcb)
        data = self._consulta("555000").json()["data"]
        self.assertEqual(data["coincidencias"], 2)
        self.assertEqual(data["numero"], "LEG-CERT-2")
        self.assertIn("555000", data["aviso"])
        self.assertEqual(len(data["candidatos"]), 2)
        self.assertEqual(
            [c["registro_numero"] for c in data["candidatos"]], ["LEG-CERT-2", "LEG-CERT-1"]
        )
        self.assertIn("fecha_evento", data["candidatos"][0])

    def test_numero_impreso_de_otro_centro_es_404(self):
        self.login(self.u_trans_hcb)
        self._defuncion("LEG-CERT-3", "777123")
        self.login(self.u_trans_cabudare)
        self.assertEqual(self._consulta("777123").status_code, 404)

    def test_confirmar_con_el_numero_impreso_codifica_ese_certificado(self):
        self.login(self.u_trans_hcb)
        self._defuncion("LEG-CERT-4", "888123")
        self.login(self.u_cod_hcb)
        sugerido = self._consulta("888123").json()["data"]["sugerencia"]["codigo"]
        r = self.client.post(
            "/api/registros/consulta/confirmar/",
            {"modulo": "defunciones", "numero": "888123", "codigo": sugerido},
            content_type="application/json",
        )
        self.assertEqual(r.status_code, 200)
        obj = Defuncion.objects.get(registro_numero="LEG-CERT-4")
        self.assertEqual(obj.codificado_por_id, self.u_cod_hcb.pk)
        self.assertFalse(obj.codificacion_pendiente)

    def test_listado_de_defunciones_busca_por_numero_impreso(self):
        self.login(self.u_trans_hcb)
        self._defuncion("LEG-CERT-5", "999321")
        self._defuncion("LEG-CERT-6", "111222")
        r = self.client.get("/api/registros/defunciones/?q=999321")
        self.assertEqual(r.status_code, 200)
        numeros = [x["registro_numero"] for x in r.json()["data"]]
        self.assertEqual(numeros, ["LEG-CERT-5"])

    def test_bandeja_de_codificacion_busca_por_numero_impreso(self):
        self.login(self.u_trans_hcb)
        self.assertEqual(self._defuncion("LEG-CERT-8", "424242").status_code, 201)
        # `RegistroConCIE.save()` da por codificado lo que ya trae CIE; la bandeja solo
        # lista pendientes, así que se marca como los importados del legacy.
        Defuncion.objects.filter(registro_numero="LEG-CERT-8").update(codificacion_pendiente=True)
        r = self.client.get("/api/registros/codificacion/?modulo=defunciones&q=424242&anio=todos")
        self.assertEqual(r.status_code, 200)
        self.assertEqual([x["registro_numero"] for x in r.json()["data"]], ["LEG-CERT-8"])

    def test_ficha_sigue_consultandose_por_su_codigo(self):
        from django.utils import timezone

        from registros.models import FichaVigilancia

        FichaVigilancia.objects.create(
            codigo_notificacion="FIC-2026-001",
            nombre_evento="Dengue",
            fecha_notificacion="2026-05-01",
            fecha_evento="2026-05-01",
            paciente_nombres="Ana",
            paciente_apellidos="Rojas",
            organizacion=self.org_hcb,
            version_cie="CIE11",
            cie11=self.cie11_categoria,
        )
        self.login(self.u_cod_hcb)
        data = self._consulta("FIC-2026-001", modulo="fichas").json()["data"]
        self.assertEqual(data["numero_origen"], "registro")
        self.assertEqual(data["numero_fisico"], "")
        self.assertEqual(data["numero"], "FIC-2026-001")


class ConsultaPorSufijoRegistroTests(SISVBase):
    """§49: el Nº de registro se teclea acortado (``998706314`` → ``LEG-CERT-998706314``).

    Aplica a defunciones (`LEG-CERT-<id>`) y nacimientos (`LEG-RN-<id>`). El sufijo exige
    **8 dígitos** y que antes no haya otro dígito, para no confundir ``998706314`` con
    ``1998706314``. El número impreso (MSDS/planilla) tiene prioridad.
    """

    def _defuncion(self, numero, fisico="", fecha="2023-05-01"):
        return self.client.post(
            "/api/registros/defunciones/",
            {
                "registro_numero": numero,
                "numero_certificado": fisico,
                "fecha_evento": fecha,
                "version_cie": "CIE11",
                "sexo": "M",
                "fallecido_nombres": "Juan",
                "fallecido_apellidos": "Pérez",
                "causa_primera_parte": "Dengue grave",
                "cie11": self.cie11_categoria.pk,
            },
            content_type="application/json",
        )

    def _consulta(self, numero, modulo="defunciones"):
        return self.client.get(f"/api/registros/consulta/?modulo={modulo}&numero={numero}")

    def test_defuncion_por_sufijo_del_numero_de_registro(self):
        self.login(self.u_trans_hcb)
        self.assertEqual(self._defuncion("LEG-CERT-998706314", "4959776010").status_code, 201)
        self.login(self.u_cod_hcb)
        data = self._consulta("998706314").json()["data"]
        self.assertEqual(data["numero_origen"], "registro_sufijo")
        self.assertEqual(data["numero"], "LEG-CERT-998706314")
        self.assertEqual(data["numero_fisico"], "4959776010")
        self.assertEqual(data["coincidencias"], 1)
        self.assertIn("LEG-CERT-998706314", data["aviso"])

    def test_nacimiento_por_sufijo_del_numero_de_registro(self):
        self.login(self.u_trans_hcb)
        self.assertEqual(
            self.crear_nacimiento("LEG-RN-999772242", numero_planilla="12330398").status_code, 201
        )
        data = self._consulta("999772242", modulo="nacimientos").json()["data"]
        self.assertEqual(data["numero_origen"], "registro_sufijo")
        self.assertEqual(data["numero"], "LEG-RN-999772242")
        self.assertEqual(data["numero_fisico"], "12330398")

    def test_sufijo_corto_no_inventa_coincidencias(self):
        """Con menos de 8 dígitos no se busca por sufijo: es donde hay ambigüedad real."""
        self.login(self.u_trans_hcb)
        self._defuncion("LEG-CERT-998706314")
        self.login(self.u_cod_hcb)
        self.assertEqual(self._consulta("8706314").status_code, 404)

    def test_sufijo_no_confunde_con_un_digito_previo(self):
        """``998706314`` no debe encontrar ``LEG-CERT-1998706314`` (el 1 va delante)."""
        self.login(self.u_trans_hcb)
        self._defuncion("LEG-CERT-1998706314")
        self.login(self.u_cod_hcb)
        self.assertEqual(self._consulta("998706314").status_code, 404)

    def test_sufijo_ambiguo_avisa_y_lista_candidatos(self):
        self.login(self.u_trans_hcb)
        self._defuncion("LEG-CERT-998706314", fecha="2023-05-01")
        self._defuncion("DEF-2026-998706314", fecha="2023-07-15")
        self.login(self.u_cod_hcb)
        data = self._consulta("998706314").json()["data"]
        self.assertEqual(data["coincidencias"], 2)
        self.assertEqual(data["numero"], "DEF-2026-998706314")
        self.assertIn("2 registros", data["aviso"])
        self.assertEqual(len(data["candidatos"]), 2)

    def test_numero_impreso_tiene_prioridad_sobre_el_sufijo(self):
        self.login(self.u_trans_hcb)
        self._defuncion("LEG-CERT-998706314")
        self._defuncion("LEG-CERT-123456789", "998706314")
        self.login(self.u_cod_hcb)
        data = self._consulta("998706314").json()["data"]
        self.assertEqual(data["numero_origen"], "fisico")
        self.assertEqual(data["numero"], "LEG-CERT-123456789")

    def test_el_registro_completo_sigue_funcionando(self):
        self.login(self.u_trans_hcb)
        self._defuncion("LEG-CERT-998706314")
        data = self._consulta("LEG-CERT-998706314").json()["data"]
        self.assertEqual(data["numero_origen"], "registro")
        self.assertEqual(data["numero"], "LEG-CERT-998706314")

    def test_sufijo_fuera_de_alcance_es_404(self):
        self.login(self.u_trans_hcb)
        self._defuncion("LEG-CERT-998706314")
        self.login(self.u_trans_cabudare)
        self.assertEqual(self._consulta("998706314").status_code, 404)

    def test_listado_de_defunciones_busca_por_sufijo(self):
        self.login(self.u_trans_hcb)
        self._defuncion("LEG-CERT-998706314")
        self._defuncion("LEG-CERT-111111111")
        r = self.client.get("/api/registros/defunciones/?q=998706314")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(
            [x["registro_numero"] for x in r.json()["data"]], ["LEG-CERT-998706314"]
        )


class ExportarRutalaraSanearTests(SISVBase):
    """§39.6.3: el CSV es `|`-separado sin escapado, así que un `|` dentro de un
    texto (artefacto del legacy) se reemplaza por un espacio al escribir, para
    que el CSV se pueda recargar con SQL*Loader."""

    def test_sanea_pipe_en_texto(self):
        self.assertEqual(_sanear("AVENIDA 4 N| 175"), "AVENIDA 4 N  175")

    def test_deja_intacto_lo_que_no_tiene_pipe(self):
        self.assertEqual(_sanear("HOSPITAL CENTRAL"), "HOSPITAL CENTRAL")

    def test_pipe_suelto_queda_espacio(self):
        self.assertEqual(_sanear("|"), " ")

    def test_valor_csv_nulos_fechas_y_enteros(self):
        self.assertEqual(_valor_csv(None), "")
        self.assertEqual(_valor_csv(datetime(2026, 12, 15, 8, 30, 5)), "2026-12-15 08:30:05")
        self.assertEqual(_valor_csv(date(2026, 12, 15)), "2026-12-15")
        self.assertEqual(_valor_csv(2048.0), "2048")
        self.assertEqual(_valor_csv(Decimal("0")), "0")

    def test_linea_evento_incluye_status_y_ams(self):
        # T_EVENTOS.csv lleva las 6 columnas del DDL real, sin cabecera.
        self.assertEqual(
            _linea_evento("CERTNACIMIENTO", "1", "2026-12-15 08:00:00", 123,
                          Decimal("0"), "20261250"),
            "CERTNACIMIENTO|1|2026-12-15 08:00:00|123|0|20261250",
        )

    def test_linea_evento_status_ams_nulos_como_vacios(self):
        self.assertEqual(
            _linea_evento("USUARIOS", "2", "2026-12-15 08:00:00", 7, None, None),
            "USUARIOS|2|2026-12-15 08:00:00|7||",
        )


class ExportarRutalaraSpecTests(SISVBase):
    """Estructura del spec alineada con el sobre real del 15/12/2026."""

    def test_t_certnaci_incluye_validado_e_id_old(self):
        with open(SPEC_JSON, encoding="utf-8") as f:
            spec = json.load(f)
        cols = spec["columnas"]["T_CERTNACI"]
        self.assertEqual(cols[-2:], ["VALIDADO", "ID_OLD"])
        self.assertEqual(len(cols), 32)
        self.assertEqual(spec["mapeo"]["CERTNACIMIENTO"], ["CERTNACIMIENTO", "T_CERTNACI"])

    def test_mapeo_incluye_renglon_casosmm(self):
        """El sobre del 22/12 trajo eventos de RENGLON_CASOSMM: faltaba en el mapeo."""
        with open(SPEC_JSON, encoding="utf-8") as f:
            spec = json.load(f)
        self.assertEqual(spec["mapeo"]["RENGLON_CASOSMM"], ["RENGLON_CASOSMM", "T_RCASOSMM"])
        self.assertIn("T_RCASOSMM", spec["columnas"])

    def test_t_auditoria_se_exporta_completa_sin_eventos(self):
        """§16: T_AUDITORIA viaja completa desde SMP_JOB_HISTORY_U, no event-driven."""
        with open(SPEC_JSON, encoding="utf-8") as f:
            spec = json.load(f)
        cols = spec["columnas"]["T_AUDITORIA"]
        self.assertEqual(cols, [
            "ID", "NOMBREFORMA", "NOMBRETABLA", "EVENTO", "NOMBREREGISTRO",
            "IDREGISTRO", "PC", "HUSUARIO", "FECHA_OPE", "STATUS",
        ])
        sql = _sql_auditoria(cols)
        self.assertTrue(sql.startswith(
            'SELECT "ID", "NOMBREFORMA", "NOMBRETABLA", "EVENTO", '
            '"NOMBREREGISTRO", "IDREGISTRO", "PC", "HUSUARIO", "FECHA_OPE", '
            '"STATUS" FROM sismai."SMP_JOB_HISTORY_U" '
        ))
        self.assertIn('"STATUS" IS NULL', sql)
        self.assertIn("TO_CHAR(\"FECHA_OPE\", 'YYYY') >= '2019'", sql)
        self.assertTrue(sql.endswith('ORDER BY "ID"'))



class ProductividadTests(SISVBase):
    """§45: quién transcribió (alta) y quién codificó, por persona y periodo.

    Se mide en dos columnas porque son roles distintos: TRANSCRIPTOR da de alta y
    CODIFICADOR confirma el CIE. El histórico de natalidad trae el login de Oracle
    (`transcrito_legacy`) y no se mezcla con las cuentas de SISV; las defunciones del
    legacy no se pueden atribuir y se informan como «sin atribuir».
    """

    def _nac(self, uid, fecha, **extra):
        datos = dict(
            registro_numero=uid, fecha_evento=fecha, organizacion=self.org_hcb,
            madre_nombres="Ana", madre_apellidos="Pérez", madre_cedula="V-1", madre_edad=25,
        )
        datos.update(extra)
        return Nacimiento.objects.create(**datos)

    def _def(self, uid, fecha, **extra):
        return Defuncion.objects.create(
            registro_numero=uid, fecha_evento=fecha, organizacion=self.org_hcb,
            fallecido_nombres="Test", fallecido_apellidos="Uno", sexo="F", **extra,
        )

    def _url(self, **params):
        base = {"desde": "2023-01-01", "hasta": "2023-12-31", "modulo": "nacimientos"}
        base.update(params)
        partes = "&".join(f"{k}={v}" for k, v in base.items() if v not in (None, ""))
        return f"/api/registros/productividad/?{partes}"

    def test_el_alta_registra_quien_transcribio(self):
        self.login(self.u_trans_hcb)
        r = self.crear_nacimiento("P-ALTA")
        self.assertEqual(r.status_code, 201)
        d = r.json()["data"]
        self.assertEqual(d["transcrito_por"], self.u_trans_hcb.pk)
        self.assertEqual(
            d["transcrito_por_nombre"],
            self.u_trans_hcb.get_full_name() or self.u_trans_hcb.get_username(),
        )
        self.assertIsNotNone(d["transcrito_en"])

    def test_el_patch_no_cambia_el_transcriptor(self):
        self.login(self.u_trans_hcb)
        creado = self.crear_nacimiento("P-PATCH").json()["data"]
        self.login(self.u_dire_hcb)
        r = self.client.patch(
            f"/api/registros/nacimientos/{creado['id']}/",
            {"madre_edad": 31, "transcrito_por": self.u_dire_hcb.pk},
            content_type="application/json",
        )
        self.assertEqual(r.status_code, 200)
        # El campo es read-only en el serializer: el PATCH no lo cambia.
        self.assertEqual(r.json()["data"]["transcrito_por"], self.u_trans_hcb.pk)

    def test_reporte_agrupa_por_persona_y_mes(self):
        self._nac("P-1", date(2023, 5, 2), transcrito_por=self.u_trans_hcb,
                  transcrito_en=timezone.make_aware(datetime(2023, 5, 2, 9, 0)))
        self._nac("P-2", date(2023, 5, 3), transcrito_por=self.u_trans_hcb,
                  transcrito_en=timezone.make_aware(datetime(2023, 5, 3, 9, 0)))
        self._nac("P-3", date(2023, 6, 4), transcrito_por=self.u_trans_hcb,
                  transcrito_en=timezone.make_aware(datetime(2023, 6, 4, 9, 0)))
        self._nac("P-SIN", date(2023, 6, 5))  # importado, sin autor
        self.login(self.u_admin)
        d = self.client.get(self._url(agrupar="mes")).json()["data"]
        filas = {(f["usuario"], f["periodo"]): f for f in d["filas"]}
        mayo = filas[("trans_hcb", "2023-05")]
        self.assertEqual((mayo["transcritos"], mayo["dias_trabajados"], mayo["promedio_dia"]),
                         (2, 2, 1.0))
        self.assertEqual(filas[("trans_hcb", "2023-06")]["transcritos"], 1)
        self.assertEqual(d["total"]["transcritos"], 3)
        sin = {s["modulo"]: s for s in d["sin_atribuir"]}
        self.assertEqual(sin["nacimientos"]["sin_atribuir"], 1)
        self.assertEqual(sin["nacimientos"]["total"], 4)

    def test_reporte_agrupa_por_dia_y_semana(self):
        self._nac("P-D", date(2023, 5, 2), transcrito_por=self.u_trans_hcb,
                  transcrito_en=timezone.make_aware(datetime(2023, 5, 2, 9, 0)))
        self.login(self.u_admin)
        dia = self.client.get(self._url(agrupar="dia")).json()["data"]
        self.assertEqual(dia["filas"][0]["periodo"], "2023-05-02")
        semana = self.client.get(self._url(agrupar="semana")).json()["data"]
        self.assertTrue(semana["filas"][0]["periodo"].startswith("2023-S"))

    def test_codificados_se_miden_aparte_de_transcritos(self):
        self._nac(
            "P-COD", date(2023, 5, 2), transcrito_por=self.u_trans_hcb,
            transcrito_en=timezone.make_aware(datetime(2023, 5, 2, 9, 0)),
            codificado_por=self.u_cod_hcb,
            codificado_en=timezone.make_aware(datetime(2023, 5, 3, 10, 0)),
            codificacion_pendiente=False,
        )
        self.login(self.u_admin)
        d = self.client.get(self._url(agrupar="mes")).json()["data"]
        filas = {(f["usuario"], f["periodo"]): f for f in d["filas"]}
        self.assertEqual(filas[("trans_hcb", "2023-05")]["transcritos"], 1)
        self.assertEqual(filas[("trans_hcb", "2023-05")]["codificados"], 0)
        self.assertEqual(filas[("cod_hcb", "2023-05")]["codificados"], 1)

    def test_el_login_legacy_no_se_mezcla_con_cuentas_sisv(self):
        self._nac("P-LEG", date(2023, 5, 2), transcrito_legacy="JUANANAT",
                  transcrito_en=timezone.make_aware(datetime(2023, 5, 2, 9, 0)))
        self.login(self.u_admin)
        d = self.client.get(self._url(agrupar="mes")).json()["data"]
        fila = d["filas"][0]
        self.assertEqual((fila["origen"], fila["usuario"], fila["transcritos"]), ("LEGACY", "JUANANAT", 1))
        sin = {s["modulo"]: s for s in d["sin_atribuir"]}
        self.assertEqual(sin["nacimientos"]["sin_atribuir"], 0)

    def test_defunciones_sin_atribuir_se_informan_con_su_total(self):
        self._def("D-1", date(2023, 3, 1))
        self._def("D-2", date(2023, 3, 2))
        self.login(self.u_admin)
        d = self.client.get(self._url(modulo="defunciones")).json()["data"]
        sin = {s["modulo"]: s for s in d["sin_atribuir"]}
        self.assertEqual(sin["defunciones"]["total"], 2)
        self.assertEqual(sin["defunciones"]["sin_atribuir"], 2)

    def test_respeta_el_alcance_del_centro(self):
        self._nac("P-HCB", date(2023, 5, 2), transcrito_por=self.u_trans_hcb,
                  transcrito_en=timezone.make_aware(datetime(2023, 5, 2, 9, 0)))
        self._nac("P-CAB", date(2023, 5, 3), organizacion=self.org_cabudare,
                  transcrito_por=self.u_trans_hcb,
                  transcrito_en=timezone.make_aware(datetime(2023, 5, 3, 9, 0)))
        self.login(self.u_trans_hcb)
        d = self.client.get(self._url()).json()["data"]
        self.assertEqual(d["total"]["transcritos"], 1)
        self.assertEqual(len(d["filas"]), 1)

    def test_filtra_por_usuario(self):
        self._nac("P-1", date(2023, 5, 2), transcrito_por=self.u_trans_hcb,
                  transcrito_en=timezone.make_aware(datetime(2023, 5, 2, 9, 0)))
        self._nac("P-2", date(2023, 5, 2), transcrito_por=self.u_dire_hcb,
                  transcrito_en=timezone.make_aware(datetime(2023, 5, 2, 9, 0)))
        self.login(self.u_admin)
        d = self.client.get(self._url(usuario="dire_hcb")).json()["data"]
        self.assertEqual([f["usuario"] for f in d["filas"]], ["dire_hcb"])

    def test_csv_lleva_bom_y_cabecera(self):
        self._nac("P-CSV", date(2023, 5, 2), transcrito_por=self.u_trans_hcb,
                  transcrito_en=timezone.make_aware(datetime(2023, 5, 2, 9, 0)))
        self.login(self.u_admin)
        r = self.client.get(self._url(formato="csv"))
        self.assertEqual(r.status_code, 200)
        texto = r.content.decode("utf-8")
        self.assertTrue(texto.startswith("\ufeff"))
        cabecera = texto.lstrip("\ufeff").splitlines()[0]
        self.assertIn("transcritos", cabecera)
        self.assertIn("dias_trabajados", cabecera)

    def test_periodo_invalido_devuelve_400(self):
        self.login(self.u_admin)
        r = self.client.get(self._url(agrupar="trimestre"))
        self.assertEqual(r.status_code, 400)

    # -- §46: resumen por usuario y módulo ----------------------------------
    def _ficha(self, codigo, fecha, subtipo="", **extra):
        datos = dict(
            codigo_notificacion=codigo, nombre_evento="Dengue", fecha_notificacion=fecha,
            fecha_evento=fecha, paciente_nombres="Pac", paciente_apellidos="Uno",
            organizacion=self.org_hcb, subtipo_legacy=subtipo, **extra,
        )
        return FichaVigilancia.objects.create(**datos)

    def test_resumen_agrupa_una_fila_por_persona(self):
        self._nac("R-1", date(2023, 5, 2), transcrito_por=self.u_trans_hcb,
                  transcrito_en=timezone.make_aware(datetime(2023, 5, 2, 9, 0)))
        self._def("R-2", date(2023, 5, 3), transcrito_por=self.u_trans_hcb,
                  transcrito_en=timezone.make_aware(datetime(2023, 5, 3, 9, 0)))
        self.login(self.u_admin)
        d = self.client.get(self._url(modulo="", agrupar="mes")).json()["data"]
        fila = {r["usuario"]: r for r in d["resumen_usuarios"]}["trans_hcb"]
        self.assertEqual((fila["nacimientos"], fila["defunciones"]), (1, 1))
        self.assertEqual(fila["transcritos"], 2)
        self.assertEqual(fila["dias_trabajados"], 2)
        # Una sola fila por persona, aunque haya varios módulos y periodos.
        self.assertEqual(len([r for r in d["resumen_usuarios"] if r["usuario"] == "trans_hcb"]), 1)

    def test_resumen_separa_mm_mi_y_violentas(self):
        for i, subtipo in enumerate(("MM", "MI", "MI", "VIOLENTA", "")):
            self._ficha(f"F-{i}", date(2023, 5, 2), subtipo=subtipo,
                        transcrito_por=self.u_trans_hcb,
                        transcrito_en=timezone.make_aware(datetime(2023, 5, 2, 9, 0)))
        self.login(self.u_admin)
        d = self.client.get(self._url(modulo="", agrupar="mes")).json()["data"]
        fila = {r["usuario"]: r for r in d["resumen_usuarios"]}["trans_hcb"]
        self.assertEqual((fila["mm"], fila["mi"], fila["violentas"]), (1, 2, 1))
        # «fichas» suma MM + MI + violentas + las que no tienen subtipo.
        self.assertEqual(fila["fichas"], 5)
        self.assertEqual(fila["transcritos"], 5)
        # El filtro por módulo devuelve solo el subtipo pedido.
        solo_mi = self.client.get(self._url(modulo="mi", agrupar="mes")).json()["data"]
        self.assertEqual(solo_mi["total"]["transcritos"], 2)
        self.assertEqual(solo_mi["total"]["anulaciones"], 0)

    def test_resumen_marca_estado_activo_y_cesante(self):
        self._nac("E-1", date(2023, 5, 2), transcrito_por=self.u_trans_hcb,
                  transcrito_en=timezone.make_aware(datetime(2023, 5, 2, 9, 0)))
        self._nac("E-2", date(2023, 5, 2), transcrito_por=self.u_cod_hcb,
                  transcrito_en=timezone.make_aware(datetime(2023, 5, 2, 9, 0)))
        User = get_user_model()
        User.objects.filter(pk=self.u_cod_hcb.pk).update(is_active=False)
        self.login(self.u_admin)
        d = self.client.get(self._url(modulo="", agrupar="mes")).json()["data"]
        estados = {r["usuario"]: r["estado"] for r in d["resumen_usuarios"]}
        self.assertEqual(estados["trans_hcb"], "ACTIVO")
        self.assertEqual(estados["cod_hcb"], "CESANTE")

    def test_resumen_ordena_activos_primero_y_por_persona(self):
        # Lo que pidió la oficina: activos arriba y, dentro del grupo, alfabético por persona
        # (sin que las tildes cambien el sitio).
        User = get_user_model()
        casos = [("zulema", "Zulema", True), ("angel", "Ángel", True),
                 ("beatriz", "Beatriz", False), ("ana", "Ana", True)]
        for login, nombre, activo in casos:
            u = User.objects.create_user(username=login, password="clave.test.123", first_name=nombre)
            User.objects.filter(pk=u.pk).update(is_active=activo)
            self._nac(f"O-{login}", date(2023, 5, 2), transcrito_por=u,
                      transcrito_en=timezone.make_aware(datetime(2023, 5, 2, 9, 0)))
        self.login(self.u_admin)
        d = self.client.get(self._url(modulo="", agrupar="mes")).json()["data"]
        # «Ana» va antes que «Ángel» (a-n-a < a-n-g) y la tilde no manda «Ángel» al final,
        # que es lo que haría el orden por byte.
        self.assertEqual(
            [(r["nombre"], r["estado"]) for r in d["resumen_usuarios"]],
            [("Ana", "ACTIVO"), ("Ángel", "ACTIVO"), ("Zulema", "ACTIVO"), ("Beatriz", "CESANTE")],
        )
        # El CSV de resumen respeta el mismo orden: la cesante queda al final.
        csv_resumen = self.client.get(self._url(formato="csv", resumen=1)).content.decode("utf-8")
        lineas = [l for l in csv_resumen.lstrip("\ufeff").splitlines() if l.strip()]
        self.assertIn("Beatriz", lineas[-1])
        self.assertIn("Ana", lineas[1])

    def test_resumen_trae_ultima_actividad(self):
        for dia in (2, 9):
            self._nac(f"U-{dia}", date(2023, 5, dia), transcrito_por=self.u_trans_hcb,
                      transcrito_en=timezone.make_aware(datetime(2023, 5, dia, 9, 0)))
        self.login(self.u_admin)
        d = self.client.get(self._url(modulo="", agrupar="mes")).json()["data"]
        fila = {r["usuario"]: r for r in d["resumen_usuarios"]}["trans_hcb"]
        self.assertEqual(fila["ultima_actividad"], "2023-05-09")

    def test_csv_resumen_lleva_bom_y_columnas_de_modulo(self):
        self._nac("CS-1", date(2023, 5, 2), transcrito_por=self.u_trans_hcb,
                  transcrito_en=timezone.make_aware(datetime(2023, 5, 2, 9, 0)))
        self.login(self.u_admin)
        r = self.client.get(self._url(formato="csv", resumen=1))
        self.assertEqual(r.status_code, 200)
        texto = r.content.decode("utf-8")
        self.assertTrue(texto.startswith("\ufeff"))
        cabecera = texto.lstrip("\ufeff").splitlines()[0]
        for columna in ("nacimientos", "defunciones", "mm", "mi", "violentas", "vigilancia",
                        "vacunacion", "anulaciones", "ultima_actividad"):
            self.assertIn(columna, cabecera)
        self.assertIn("trans_hcb", texto)

    def test_modulos_vivos_del_legacy_no_rompen_sin_espejo(self):
        # En sqlite no existe el esquema `sismai`: los módulos leídos en vivo devuelven
        # vacío en vez de romper el reporte (en producción sí traen datos).
        self.login(self.u_admin)
        for modulo in ("vigilancia", "vacunacion", "anulaciones"):
            r = self.client.get(self._url(modulo=modulo))
            self.assertEqual(r.status_code, 200)
            self.assertEqual(r.json()["data"]["filas"], [])
        # El mapa de ESTATUS viaja confirmado con su evidencia.
        d = self.client.get(self._url()).json()["data"]
        self.assertTrue(d["estado_fuente"]["confirmado"])
        self.assertEqual(d["estado_fuente"]["mapa"], {"1": "ACTIVO", "2": "CESANTE"})
