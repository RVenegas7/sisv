"""Pruebas de las reglas de normalización del comando `importar_codificacion_legacy` (§52).

La parte que no necesita PostgreSQL es la lectura de los códigos del legacy: allí el
formato es sucio (punto escrito como espacio, diagnósticos separados con `/`,
postcoordinación con `&` y duraciones en el campo del código).
"""

from django.test import SimpleTestCase

from registros.management.commands.importar_codificacion_legacy import (
    candidatos_codigo,
    elegir_basica,
    intervalo_fila_a,
    normalizar_codigo_legacy,
    resolver_con_fallback,
)


class NormalizarCodigoLegacyTests(SimpleTestCase):
    def test_quita_marcas_tipograficas_y_espacios(self):
        self.assertEqual(normalizar_codigo_legacy(" A09 "), "A09")
        self.assertEqual(normalizar_codigo_legacy("J18.9†"), "J18.9")
        self.assertEqual(normalizar_codigo_legacy("N18.5‡"), "N18.5")

    def test_codigo_vacio(self):
        self.assertEqual(normalizar_codigo_legacy(None), "")
        self.assertEqual(normalizar_codigo_legacy("   "), "")


class CandidatosCodigoTests(SimpleTestCase):
    """`CAUSA3` y `INTERVALO` traen más de un diagnóstico y formatos variados."""

    def test_punto_escrito_como_espacio(self):
        self.assertEqual(candidatos_codigo("BA00 Z"), ["BA00.Z"])
        self.assertEqual(candidatos_codigo("2A60 31"), ["2A60.31"])

    def test_diagnosticos_multiples_se_conservan_como_cluster(self):
        # '/' es nomenclatura CIE-11: no se descarta el segundo código.
        self.assertEqual(candidatos_codigo("5A11/BA41.Z"), ["5A11/BA41.Z", "5A11", "BA41.Z"])

    def test_postcoordinacion_se_conserva_completa(self):
        # '&' es postcoordinación CIE-11: se conserva el cluster completo.
        self.assertEqual(candidatos_codigo("CA40.Z&XB22"), ["CA40.Z&XB22", "CA40.Z", "XB22"])
        self.assertEqual(candidatos_codigo("CA40 Z & XK9J"), ["CA40.Z&XK9J", "CA40.Z", "XK9J"])

    def test_cie11_compacto_sin_punto(self):
        self.assertEqual(candidatos_codigo("BA41Z"), ["BA41.Z"])
        self.assertEqual(candidatos_codigo("BA00Z"), ["BA00.Z"])

    def test_duraciones_no_son_codigos(self):
        self.assertEqual(candidatos_codigo("1.HORA"), [])
        self.assertEqual(candidatos_codigo("24.HORAS"), [])
        self.assertEqual(candidatos_codigo("2.DIAS"), [])
        self.assertEqual(candidatos_codigo("10 AÑOS"), [])
        self.assertEqual(candidatos_codigo("3 MESES"), [])

    def test_codigos_simples_y_minusculas(self):
        self.assertEqual(candidatos_codigo("a09"), ["A09"])
        self.assertEqual(candidatos_codigo("j18.9"), ["J18.9"])
        self.assertEqual(candidatos_codigo(""), [])
        self.assertEqual(candidatos_codigo(None), [])

    def test_no_duplica(self):
        self.assertEqual(candidatos_codigo("A09/A09"), ["A09"])


class ResolverConFallbackTests(SimpleTestCase):
    def setUp(self):
        self.catalogo = {
            "E11.9": ("E11.9", "Diabetes mellitus tipo 2 sin complicaciones"),
            "E11": ("E11", "Diabetes mellitus tipo 2"),
        }

    def test_codigo_exacto(self):
        self.assertEqual(resolver_con_fallback("E11.9", self.catalogo)[0], "E11.9")

    def test_sin_subcodigo_prueba_el_tallo(self):
        catalogo = {"E11": ("E11", "Diabetes mellitus tipo 2")}
        self.assertEqual(resolver_con_fallback("E11.9", catalogo)[0], "E11")

    def test_codigo_desconocido(self):
        self.assertIsNone(resolver_con_fallback("ZZZ.9", self.catalogo))


class ElegirBasicaTests(SimpleTestCase):
    """Solo vale el `INTERVALO` de la fila a; las demás causas no son la básica."""

    def setUp(self):
        self.catalogo = {
            "E11.9": ("E11.9", "Diabetes mellitus tipo 2 sin complicaciones"),
            "I10": ("I10", "Hipertensión esencial"),
            "A09": ("A09", "Diarrea y gastroenteritis"),
        }

    def _resolver(self, codigo):
        return self.catalogo.get(codigo)

    def test_usa_intervalo_de_la_fila_a(self):
        filas = [
            {"orden": "b", "causa1": "Hipertensión", "causa2": "", "causa3": "I10", "intervalo": ""},
            {"orden": "a", "causa1": "Diabetes", "causa2": "", "causa3": "E11.9", "intervalo": "E11.9"},
        ]
        basica, candidatos, texto = elegir_basica(filas, self._resolver)
        self.assertEqual(basica["codigo"], "E11.9")
        self.assertEqual(basica["fuente"], "INTERVALO_A")
        self.assertIn("Diabetes", texto)
        # Los antecedentes quedan como candidatos para revisarlos.
        self.assertTrue(any(c["codigo"] == "I10" for c in candidatos))

    def test_sin_intervalo_no_usa_la_causa_de_la_fila_a(self):
        """La fila a sin INTERVALO no sirve: su CAUSA3 es la causa inmediata."""
        filas = [
            {"orden": "a", "causa1": "Paro cardíaco", "causa2": "", "causa3": "MG40.0", "intervalo": ""},
            {"orden": "b", "causa1": "Diarrea", "causa2": "", "causa3": "A09", "intervalo": ""},
        ]
        basica, candidatos, _texto = elegir_basica(filas, self.catalogo.get)
        self.assertIsNone(basica)
        # Los códigos del certificado quedan como candidatos para revisarlos.
        self.assertTrue(any(c["codigo"] == "A09" for c in candidatos))

    def test_intervalo_que_es_duracion_no_es_codigo(self):
        filas = [
            {"orden": "a", "causa1": "Diabetes", "causa2": "", "causa3": "E11.9", "intervalo": "1.HORA"},
        ]
        basica, candidatos, _texto = elegir_basica(filas, self.catalogo.get)
        self.assertIsNone(basica)
        self.assertEqual(candidatos[0]["codigo"], "E11.9")

    def test_sin_ningun_codigo(self):
        filas = [
            {"orden": "a", "causa1": "Texto", "causa2": "", "causa3": "", "intervalo": "24.HORAS"},
        ]
        basica, candidatos, texto = elegir_basica(filas, self._resolver)
        self.assertIsNone(basica)
        self.assertEqual(candidatos, [])
        self.assertEqual(texto, "Texto")

    def test_sin_filas_no_estalla(self):
        basica, candidatos, _texto = elegir_basica([], self._resolver)
        self.assertIsNone(basica)
        self.assertEqual(candidatos, [])

    def test_cluster_se_conserva_y_resuelve_por_tallo(self):
        """La nomenclatura CIE-11 permite '/' y '&': se conserva el cluster completo.

        Si el cluster no existe como código de catálogo, se resuelve por el tallo para
        no perder la sugerencia, pero el cluster queda en el resultado.
        """
        filas = [
            {"orden": "a", "causa1": "Diabetes e IAM", "causa2": "", "causa3": "",
             "intervalo": "5A11/BA41.Z"},
        ]
        # Solo el tallo existe en catálogo (como pasa en la realidad).
        catalogo = {"5A11": ("5A11", "Diabetes mellitus tipo 2")}
        basica, _candidatos, _texto = elegir_basica(filas, catalogo.get)
        self.assertEqual(basica["codigo"], "5A11")
        self.assertEqual(basica["cluster"], "5A11/BA41.Z")
        self.assertEqual(basica["codigo_catalogo"], "5A11")


class IntervaloFilaATests(SimpleTestCase):
    """El CSV enseña el código crudo del legacy: el `INTERVALO` de la fila `a`."""

    def test_devuelve_el_valor_crudo_de_la_fila_a(self):
        filas = [
            {"orden": "b", "intervalo": "NO"},
            {"orden": "a", "intervalo": " 5A11/BD54 "},
        ]
        self.assertEqual(intervalo_fila_a(filas), "5A11/BD54")

    def test_sin_fila_a_o_vacia(self):
        self.assertEqual(intervalo_fila_a([{"orden": "b", "intervalo": "X"}]), "")
        self.assertEqual(intervalo_fila_a([{"orden": "a", "intervalo": "   "}]), "")
        self.assertEqual(intervalo_fila_a([]), "")

    def test_normaliza_espacios_multiples(self):
        self.assertEqual(
            intervalo_fila_a([{"orden": "A", "intervalo": "CA40  Z   &  XK9J"}]),
            "CA40 Z & XK9J",
        )
