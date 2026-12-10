"""Pruebas EV-14 Fase F: líneas de causa, clúster confirmado, estado y búsqueda.

Cubren lo que la Fase A-D dejó en el backend y que la Fase E conecta desde la UI:
la persistencia de la Parte I (a-d) y la Parte II (1-4), la conservación del
clúster confirmado al editar, la unicidad de la causa básica, el borrador laxo
frente al cierre estricto y la búsqueda por impreso/correlativo/cédula/nombres.
"""

from django.db import IntegrityError, transaction

from tests_sisv import SISVBase

from registros.models import Defuncion, DefuncionCausa


class DefuncionCausasEV14Tests(SISVBase):
    def _post(self, **extra):
        datos = {
            "registro_numero": "D-CAUSAS",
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

    def _lineas(self):
        return [
            {"parte": "I", "linea": "a", "orden_en_linea": 1, "texto_medico": "Choque séptico"},
            {"parte": "I", "linea": "b", "orden_en_linea": 1, "texto_medico": "Neumonía"},
            {"parte": "II", "linea": "1", "orden_en_linea": 1, "texto_medico": "Diabetes mellitus"},
        ]

    def test_asigna_correlativo_si_no_viene(self):
        """El Nº correlativo no se pide: el backend lo asigna al crear."""
        self.login(self.u_trans_hcb)
        r = self._post(registro_numero="")
        self.assertEqual(r.status_code, 201, r.content)
        self.assertRegex(r.json()["data"]["registro_numero"], r"^DEF-2023-\d{6}$")

    def test_crea_y_expone_lineas_ev14(self):
        self.login(self.u_trans_hcb)
        r = self._post(causas_detalle=self._lineas())
        self.assertEqual(r.status_code, 201, r.content)
        d = r.json()["data"]
        self.assertEqual(d["estado_registro"], "BORRADOR")
        self.assertEqual(len(d["causas_detalle"]), 3)
        parejas = {(c["parte"], c["linea"]) for c in d["causas_detalle"]}
        self.assertEqual(parejas, {("I", "a"), ("I", "b"), ("II", "1")})
        self.assertEqual(d["completitud"]["total"], 5)

    def test_estructura_de_linea_invalida(self):
        self.login(self.u_trans_hcb)
        r = self._post(causas_detalle=[{"parte": "III", "linea": "a", "texto_medico": "X"}])
        self.assertEqual(r.status_code, 400, r.content)
        self.assertIn("causas_detalle", r.json()["errors"])

    def test_linea_repetida(self):
        self.login(self.u_trans_hcb)
        linea = {"parte": "I", "linea": "a", "orden_en_linea": 1, "texto_medico": "Uno"}
        r = self._post(causas_detalle=[linea, dict(linea, texto_medico="Dos")])
        self.assertEqual(r.status_code, 400, r.content)

    def test_borrador_no_exige_causa_pero_cierre_si(self):
        self.login(self.u_trans_hcb)
        borrador = self._post(estado_registro="BORRADOR")
        self.assertEqual(borrador.status_code, 201, borrador.content)
        cierre = self._post(registro_numero="D-CIERRE", estado_registro="EN_CODIFICACION")
        self.assertEqual(cierre.status_code, 400, cierre.content)
        self.assertIn("causa_directa", cierre.json()["errors"])

    def test_cierre_con_causa_por_linea(self):
        self.login(self.u_trans_hcb)
        r = self._post(estado_registro="EN_CODIFICACION", causas_detalle=self._lineas())
        self.assertEqual(r.status_code, 201, r.content)
        self.assertEqual(r.json()["data"]["estado_registro"], "EN_CODIFICACION")

    def test_confirmacion_conserva_cluster_y_tallo(self):
        self.login(self.u_trans_hcb)
        creada = self._post(causas_detalle=self._lineas())
        self.assertEqual(creada.status_code, 201, creada.content)
        self.login(self.u_cod_hcb)
        r = self.client.post(
            "/api/registros/consulta/confirmar/",
            {
                "modulo": "defunciones",
                "numero": "D-CAUSAS",
                "codigo": "CA40/BA41.Z",
                "version_cie": "CIE11",
            },
            content_type="application/json",
        )
        self.assertEqual(r.status_code, 200, r.content)
        d = r.json()["data"]
        self.assertEqual(d["causa_basica_cluster"], "CA40/BA41.Z")
        self.assertEqual(d["cie11_detalle"]["codigo"], "CA40")
        basica = DefuncionCausa.objects.get(defuncion_id=d["id"], es_causa_basica=True)
        self.assertEqual((basica.parte, basica.linea), ("I", "a"))
        self.assertEqual(basica.codigo_cluster, "CA40/BA41.Z")
        self.assertEqual(basica.cie11_tallo.codigo, "CA40")
        self.assertTrue(d["causas_detalle"][0]["es_causa_basica"])

    def test_editar_lineas_no_degrada_la_basica(self):
        self.login(self.u_trans_hcb)
        creada = self._post(causas_detalle=self._lineas()).json()["data"]
        self.login(self.u_cod_hcb)
        self.client.post(
            "/api/registros/consulta/confirmar/",
            {"modulo": "defunciones", "numero": "D-CAUSAS", "codigo": "CA40", "version_cie": "CIE11"},
            content_type="application/json",
        )
        self.login(self.u_trans_hcb)
        r = self.client.patch(
            f"/api/registros/defunciones/{creada['id']}/",
            {
                "causas_detalle": [
                    {"parte": "I", "linea": "a", "orden_en_linea": 1, "texto_medico": "Choque corregido"},
                    {"parte": "II", "linea": "2", "orden_en_linea": 1, "texto_medico": "Hipertensión"},
                ]
            },
            content_type="application/json",
        )
        self.assertEqual(r.status_code, 200, r.content)
        defuncion = Defuncion.objects.get(pk=creada["id"])
        self.assertEqual(defuncion.causa_basica_cluster, "CA40")
        basica = defuncion.causas_detalle.get(es_causa_basica=True)
        self.assertEqual(basica.texto_medico, "Choque corregido")
        self.assertEqual(basica.codigo_cluster, "CA40")
        self.assertEqual(
            defuncion.causas_detalle.filter(parte="II", linea="2").count(), 1
        )
        # Las líneas no confirmadas que el formulario ya no trae se reemplazan.
        self.assertFalse(defuncion.causas_detalle.filter(parte="I", linea="b").exists())
        self.assertEqual(defuncion.causas_detalle.count(), 2)

    def test_unicidad_de_causa_basica(self):
        self.login(self.u_trans_hcb)
        creada = self._post(causas_detalle=self._lineas()).json()["data"]
        defuncion = Defuncion.objects.get(pk=creada["id"])
        DefuncionCausa.objects.filter(defuncion=defuncion).update(es_causa_basica=False)
        DefuncionCausa.objects.create(
            defuncion=defuncion, parte="I", linea="c", orden_en_linea=1,
            sistema_cie="CIE11", es_causa_basica=True,
        )
        with self.assertRaises(IntegrityError), transaction.atomic():
            DefuncionCausa.objects.create(
                defuncion=defuncion, parte="I", linea="d", orden_en_linea=1,
                sistema_cie="CIE11", es_causa_basica=True,
            )

    def test_busqueda_por_impreso_correlativo_cedula_y_nombres(self):
        self.login(self.u_trans_hcb)
        self._post(
            registro_numero="DEF-2026-000777",
            numero_certificado="5143453",
            fallecido_cedula="V-87654321",
            fallecido_nombres="María",
            fallecido_apellidos="Rodríguez",
        )
        for termino in ("5143453", "DEF-2026-000777", "87654321", "Rodríguez"):
            r = self.client.get("/api/registros/defunciones/", {"q": termino})
            self.assertEqual(r.status_code, 200, r.content)
            self.assertEqual(r.json()["count"], 1, f"sin resultado para {termino}")

    def test_filtro_por_estado_registro(self):
        self.login(self.u_trans_hcb)
        self._post(registro_numero="D-BORR")
        self._post(registro_numero="D-ENV", estado_registro="EN_CODIFICACION", causas_detalle=self._lineas())
        r = self.client.get("/api/registros/defunciones/", {"estado_registro": "EN_CODIFICACION"})
        self.assertEqual(r.status_code, 200, r.content)
        numeros = {x["registro_numero"] for x in r.json()["data"]}
        self.assertEqual(numeros, {"D-ENV"})
