"""Pruebas EV-25 Fase E: estado, borrador/cierre, búsqueda y parto múltiple.

El EV-25 no codifica causa de muerte; el CIE del recién nacido sigue la regla
general del sistema (catálogo según la fecha del evento). Lo que se prueba aquí es
que el cierre exige la identificación mínima, que el borrador es laxo, que la
búsqueda cubre cédulas/nombres de padre y niño, y que el parto múltiple es coherente.
"""

from tests_sisv import SISVBase

from registros.models import Nacimiento


class NacimientoEV25EstadoTests(SISVBase):
    def _post(self, uid="N-EST", **extra):
        datos = self.datos_nacimiento(uid, fecha="2026-05-01", **extra)
        return self.client.post(
            "/api/registros/nacimientos/", datos, content_type="application/json"
        )

    def test_estado_por_defecto_es_borrador(self):
        self.login(self.u_trans_hcb)
        r = self._post()
        self.assertEqual(r.status_code, 201, r.content)
        d = r.json()["data"]
        self.assertEqual(d["estado_registro"], "BORRADOR")
        self.assertEqual(d["completitud"]["total"], 5)

    def test_borrador_no_exige_identificacion_completa(self):
        self.login(self.u_trans_hcb)
        datos = self.datos_nacimiento("N-BORR", fecha="2026-05-01")
        datos.pop("sexo")  # el modelo tiene default; el cierre sí lo exige
        r = self.client.post("/api/registros/nacimientos/", datos, content_type="application/json")
        self.assertEqual(r.status_code, 201, r.content)
        self.assertEqual(r.json()["data"]["estado_registro"], "BORRADOR")

        cierre = dict(datos, registro_numero="N-BORR-CIERRE", estado_registro="EN_CODIFICACION")
        r = self.client.post("/api/registros/nacimientos/", cierre, content_type="application/json")
        self.assertEqual(r.status_code, 400, r.content)
        self.assertIn("sexo", r.json()["errors"])

    def test_cierre_exige_identificacion_minima(self):
        self.login(self.u_trans_hcb)
        r = self._post(estado_registro="EN_CODIFICACION", madre_cedula="")
        self.assertEqual(r.status_code, 400, r.content)
        self.assertIn("madre_cedula", r.json()["errors"])

    def test_cierre_con_identificacion_minima(self):
        self.login(self.u_trans_hcb)
        r = self._post(
            estado_registro="EN_CODIFICACION",
            nino_nombres="Anne",
            peso_gramos=3200,
            edad_gestacional_semanas=39,
            sitio_nacimiento="ESTABLECIMIENTO",
            establecimiento="Hospital Central",
            certificador_nombres="Dra. Pérez",
        )
        self.assertEqual(r.status_code, 201, r.content)
        d = r.json()["data"]
        self.assertEqual(d["estado_registro"], "EN_CODIFICACION")
        self.assertEqual(d["completitud"]["completos"], 5)

    def test_completitud_cuenta_cinco_controles(self):
        self.login(self.u_trans_hcb)
        r = self._post(
            nino_nombres="Anne",
            peso_gramos=3200,
            edad_gestacional_semanas=39,
            sitio_nacimiento="DOMICILIO",
            estado="Lara",
            registrador_civil_nombres="Luis Rojas",
        )
        self.assertEqual(r.status_code, 201, r.content)
        c = r.json()["data"]["completitud"]
        self.assertEqual(c["completos"], 5)
        self.assertEqual(c["porcentaje"], 100)
        self.assertEqual(
            set(c["detalle"]),
            {"identificacion", "nacimiento", "madre", "ocurrencia", "certificacion"},
        )

    def test_rangos_del_recien_nacido(self):
        self.login(self.u_trans_hcb)
        r = self._post(
            peso_gramos=9000,
            talla_cm="80",
            edad_gestacional_semanas=60,
            apgar_1m=12,
            madre_edad=70,
        )
        self.assertEqual(r.status_code, 400, r.content)
        errores = r.json()["errors"]
        for campo in ("peso_gramos", "talla_cm", "edad_gestacional_semanas", "apgar_1m", "madre_edad"):
            self.assertIn(campo, errores)

    def test_fechas_incoherentes(self):
        self.login(self.u_trans_hcb)
        r = self._post(fecha_registro="2026-04-01", fecha_emision="2026-03-01")
        self.assertEqual(r.status_code, 400, r.content)
        errores = r.json()["errors"]
        self.assertIn("fecha_registro", errores)
        self.assertIn("fecha_emision", errores)

    def test_parto_unico_no_admite_gemelar(self):
        self.login(self.u_trans_hcb)
        r = self._post(tipo_embarazo="UNICO", numero_gemelar=2)
        self.assertEqual(r.status_code, 400, r.content)
        self.assertIn("numero_gemelar", r.json()["errors"])

    def test_parto_gemelar_exige_numero(self):
        self.login(self.u_trans_hcb)
        r = self._post(tipo_embarazo="GEMELAR")
        self.assertEqual(r.status_code, 400, r.content)
        self.assertIn("numero_gemelar", r.json()["errors"])

    def test_parto_gemelar_valido(self):
        self.login(self.u_trans_hcb)
        r = self._post(tipo_embarazo="GEMELAR", numero_gemelar=2)
        self.assertEqual(r.status_code, 201, r.content)
        self.assertEqual(r.json()["data"]["numero_gemelar"], 2)

    def test_certificador_cargo_y_padre_no_declarado(self):
        self.login(self.u_trans_hcb)
        r = self._post(
            certificador_nombres="Dr. José Mora",
            certificador_cargo="Director",
            certificador_matricula_mpps="MSDS-123",
            padre_no_declarado=True,
        )
        self.assertEqual(r.status_code, 201, r.content)
        d = r.json()["data"]
        self.assertEqual(d["certificador_cargo"], "Director")
        self.assertTrue(d["padre_no_declarado"])

    def test_busqueda_por_cedulas_nombres_e_historia(self):
        self.login(self.u_trans_hcb)
        r = self._post(
            uid="N-BUSCAR",
            numero_historia_clinica="HC-2026-777",
            nino_apellidos="Rojas",
            padre_nombres="Luis",
            padre_apellidos="Rojas",
            padre_cedula="V-99887766",
            madre_cedula="V-12345678",
        )
        self.assertEqual(r.status_code, 201, r.content)
        for termino in ("V-99887766", "99887766", "Rojas", "HC-2026-777", "12345678"):
            encontrados = self.client.get("/api/registros/nacimientos/", {"q": termino})
            self.assertEqual(encontrados.status_code, 200, encontrados.content)
            self.assertEqual(encontrados.json()["count"], 1, f"sin resultado para {termino}")

    def test_filtro_por_estado_registro(self):
        self.login(self.u_trans_hcb)
        self._post(uid="N-BORR")
        self._post(uid="N-ENV", estado_registro="EN_CODIFICACION")
        r = self.client.get("/api/registros/nacimientos/", {"estado_registro": "EN_CODIFICACION"})
        self.assertEqual(r.status_code, 200, r.content)
        numeros = {x["registro_numero"] for x in r.json()["data"]}
        self.assertEqual(numeros, {"N-ENV"})

    def test_patch_de_codificacion_no_revalida_cierre(self):
        """La bandeja de codificación hace PATCH sin estado: no debe exigir el cierre."""
        self.login(self.u_trans_hcb)
        creado = self._post(uid="N-COD").json()["data"]
        Nacimiento.objects.filter(pk=creado["id"]).update(madre_cedula="", madre_edad=0)
        r = self.client.patch(
            f"/api/registros/nacimientos/{creado['id']}/",
            {"cie11": self.cie11_categoria.pk},
            content_type="application/json",
        )
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(r.json()["data"]["cie11"], self.cie11_categoria.pk)

    def test_patch_no_revalida_el_historico(self):
        """Editar un campo no revalida los rangos de los valores legacy no tocados."""
        self.login(self.u_trans_hcb)
        creado = self._post(uid="N-LEGACY").json()["data"]
        nacimiento = Nacimiento.objects.get(pk=creado["id"])
        # Un valor histórico fuera de rango no debe bloquear un PATCH que no lo toca.
        Nacimiento.objects.filter(pk=nacimiento.pk).update(peso_gramos=9000)
        r = self.client.patch(
            f"/api/registros/nacimientos/{nacimiento.pk}/",
            {"nino_nombres": "Anne"},
            content_type="application/json",
        )
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(r.json()["data"]["nino_nombres"], "Anne")
