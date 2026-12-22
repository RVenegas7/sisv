"""Pruebas del módulo de limpieza y sanitización CIE (Fase 2).

Cubren los errores reales del legacy (§52/§60): espacio por punto, punto
faltante, O/0, I/1, invisibles, marcas, postcoordinación `/` y `&`, CIE-10,
texto libre, códigos inválidos y validación opcional contra catálogo.
"""

from django.test import SimpleTestCase

from codificacion_oms.sanitizador_cie import (
    CIE10_DETECTADO,
    CIE11_CORREGIDO_SINTAXIS,
    CIE11_VALIDO,
    INVALIDO_REQUIERE_REVISION_HUMANA,
    TEXTO_LIBRE,
    clasificar_codigo,
    sanitizar_codigo,
)


class SanitizadorCie11Tests(SimpleTestCase):
    def test_cie11_valido_sin_cambios(self):
        r = sanitizar_codigo("5C70.0")
        self.assertEqual(r.codigo_normalizado, "5C70.0")
        self.assertEqual(r.clasificacion, CIE11_VALIDO)
        self.assertEqual(r.version_detectada, "CIE11")
        self.assertFalse(r.errores)

    def test_punto_faltante_con_letra_final(self):
        r = sanitizar_codigo("2B70Z")
        self.assertEqual(r.codigo_normalizado, "2B70.Z")
        self.assertEqual(r.clasificacion, CIE11_CORREGIDO_SINTAXIS)
        self.assertIn("PUNTO_FALTANTE", r.errores)

    def test_cie11_extension_sin_punto_es_valida(self):
        for valor in ("XE002", "XA0060", "XA0A05", "XA0AC1"):
            r = sanitizar_codigo(valor)
            self.assertEqual(r.codigo_normalizado, valor)
            self.assertEqual(r.clasificacion, CIE11_VALIDO)
            self.assertFalse(r.errores)

    def test_espacio_por_punto(self):
        r = sanitizar_codigo("5C70 0")
        self.assertEqual(r.valor_crudo, "5C70 0")  # el crudo no se toca
        self.assertEqual(r.codigo_normalizado, "5C70.0")
        self.assertEqual(r.clasificacion, CIE11_CORREGIDO_SINTAXIS)
        self.assertIn("ESPACIO_COMO_PUNTO", r.errores)

    def test_punto_faltante_cinco_y_seis_caracteres(self):
        r5 = sanitizar_codigo("5C700")
        self.assertEqual(r5.codigo_normalizado, "5C70.0")
        self.assertEqual(r5.clasificacion, CIE11_CORREGIDO_SINTAXIS)
        self.assertIn("PUNTO_FALTANTE", r5.errores)

        r6 = sanitizar_codigo("CB410Z")
        self.assertEqual(r6.codigo_normalizado, "CB41.0Z")
        self.assertEqual(r6.clasificacion, CIE11_CORREGIDO_SINTAXIS)

        r_letra = sanitizar_codigo("BA41Z")
        self.assertEqual(r_letra.codigo_normalizado, "BA41.Z")

    def test_confusion_o_cero_e_i_uno(self):
        r_o = sanitizar_codigo("BA0O")
        self.assertEqual(r_o.codigo_normalizado, "BA00")
        self.assertEqual(r_o.clasificacion, CIE11_CORREGIDO_SINTAXIS)
        self.assertIn("O_POR_CERO", r_o.errores)

        r_i = sanitizar_codigo("1G4I")
        self.assertEqual(r_i.codigo_normalizado, "1G41")
        self.assertIn("I_POR_UNO", r_i.errores)

        r_i2 = sanitizar_codigo("8BIZ")
        self.assertEqual(r_i2.codigo_normalizado, "8B1Z")
        self.assertEqual(r_i2.clasificacion, CIE11_CORREGIDO_SINTAXIS)

    def test_limpieza_de_espacios_invisibles_y_mayusculas(self):
        r = sanitizar_codigo("  \u200b5c70\u200b0  ")
        self.assertEqual(r.codigo_normalizado, "5C70.0")
        self.assertEqual(r.clasificacion, CIE11_CORREGIDO_SINTAXIS)
        self.assertIn("CARACTERES_INVISIBLES", r.errores)

    def test_minusculas_y_espacios_externos_no_son_correccion_sintactica(self):
        r = sanitizar_codigo(" 5c70.0 ")
        self.assertEqual(r.codigo_normalizado, "5C70.0")
        self.assertEqual(r.clasificacion, CIE11_VALIDO)
        self.assertIn("MINUSCULAS_NORMALIZADAS", r.errores)

    def test_marca_tipografica(self):
        r = sanitizar_codigo("J18.9†")
        self.assertEqual(r.codigo_normalizado, "J18.9")
        self.assertEqual(r.clasificacion, CIE10_DETECTADO)
        self.assertIn("MARCA_TIPOGRAFICA", r.errores)

    def test_caracter_invalido_residual(self):
        r = sanitizar_codigo("5C70.0?")
        self.assertEqual(r.codigo_normalizado, "5C70.0")
        self.assertEqual(r.clasificacion, CIE11_CORREGIDO_SINTAXIS)
        self.assertIn("CARACTER_INVALIDO", r.errores)

    def test_postcoordinacion_valida_sin_cambios(self):
        for valor in ("5A11/BA41.Z", "CA40.Z&XB22", "3A9Z&XS25", "XK9J/XS25"):
            r = sanitizar_codigo(valor)
            self.assertEqual(r.codigo_normalizado, valor)
            self.assertEqual(r.clasificacion, CIE11_VALIDO)
            self.assertEqual(r.version_detectada, "CIE11")

    def test_postcoordinacion_con_espacios_y_punto_por_espacio(self):
        r = sanitizar_codigo("CA40 Z & XK9J")
        self.assertEqual(r.codigo_normalizado, "CA40.Z&XK9J")
        self.assertEqual(r.clasificacion, CIE11_CORREGIDO_SINTAXIS)
        self.assertIn("ESPACIO_COMO_PUNTO", r.errores)
        self.assertIn("CONECTOR_NORMALIZADO", r.errores)

        r2 = sanitizar_codigo("8B00 Z/8B22 Y")
        self.assertEqual(r2.codigo_normalizado, "8B00.Z/8B22.Y")
        self.assertEqual(r2.clasificacion, CIE11_CORREGIDO_SINTAXIS)

    def test_conectores_invalidos(self):
        for valor in ("5C70.0/", "/5C70.0", "5C70.0&&BA00.Z", "5C70.0&"):
            r = sanitizar_codigo(valor)
            self.assertEqual(r.clasificacion, INVALIDO_REQUIERE_REVISION_HUMANA)
            self.assertIn("CONECTOR_INVALIDO", r.errores)

    def test_cie11_que_no_esta_en_catalogo_opcional(self):
        r = sanitizar_codigo("MH16", catalogo_cie11={"MH16.0", "5C70.0"})
        self.assertEqual(r.clasificacion, INVALIDO_REQUIERE_REVISION_HUMANA)
        self.assertIn("NO_EN_CATALOGO_CIE11", r.errores)

        r_ok = sanitizar_codigo("5C70.0", catalogo_cie11={"5C70.0"})
        self.assertEqual(r_ok.clasificacion, CIE11_VALIDO)


class SanitizadorCie10Tests(SimpleTestCase):
    def test_cie10_detectado(self):
        for valor in ("A09", "J18.9", "I10", "O80.0", "C85.9"):
            r = sanitizar_codigo(valor)
            self.assertEqual(r.codigo_normalizado, valor)
            self.assertEqual(r.clasificacion, CIE10_DETECTADO)
            self.assertEqual(r.version_detectada, "CIE10")

    def test_cie10_con_espacio_por_punto(self):
        r = sanitizar_codigo("J18 9")
        self.assertEqual(r.codigo_normalizado, "J18.9")
        self.assertEqual(r.clasificacion, CIE10_DETECTADO)
        self.assertIn("ESPACIO_COMO_PUNTO", r.errores)

    def test_cie10_compacto(self):
        r = sanitizar_codigo("J189")
        self.assertEqual(r.codigo_normalizado, "J18.9")
        self.assertEqual(r.clasificacion, CIE10_DETECTADO)
        self.assertIn("PUNTO_FALTANTE", r.errores)

    def test_cie10_no_convierte_i_ni_o_iniciales(self):
        # I10 y O80.0 son CIE-10 válidos; no deben convertirse a 110 / 080.0.
        self.assertEqual(sanitizar_codigo("I10").codigo_normalizado, "I10")
        self.assertEqual(sanitizar_codigo("O80.0").codigo_normalizado, "O80.0")

    def test_cie10_legacy_con_sufijo_x(self):
        # El legacy usa .X para «no especificado» (C61.X, I10.X, P95.X).
        for valor in ("C61.X", "I10.X", "P95.X"):
            r = sanitizar_codigo(valor)
            self.assertEqual(r.codigo_normalizado, valor)
            self.assertEqual(r.clasificacion, CIE10_DETECTADO)
            self.assertEqual(r.version_detectada, "CIE10")

    def test_cie10_catalogo_opcional(self):
        r = sanitizar_codigo("A09", catalogo_cie10={"A09", "J18.9"})
        self.assertEqual(r.clasificacion, CIE10_DETECTADO)
        r_mal = sanitizar_codigo("Z99.9", catalogo_cie10={"A09"})
        self.assertEqual(r_mal.clasificacion, INVALIDO_REQUIERE_REVISION_HUMANA)
        self.assertIn("NO_EN_CATALOGO_CIE10", r_mal.errores)


class SanitizadorTextoEInvalidosTests(SimpleTestCase):
    def test_texto_libre(self):
        for valor in (
            "DIABETES MELLITUS TIPO 2",
            "INSUFICIENCIA CARDIACA CONGESTIVA",
            "1 MES",
            "2 AÑOS",
            "SEPSIS",
        ):
            r = sanitizar_codigo(valor)
            self.assertEqual(r.clasificacion, TEXTO_LIBRE, valor)
            self.assertEqual(r.codigo_normalizado, "")

    def test_vacio_y_none(self):
        for valor in ("", "   ", "\u200b", None):
            r = sanitizar_codigo(valor)
            self.assertEqual(r.clasificacion, INVALIDO_REQUIERE_REVISION_HUMANA)
            self.assertIn("VACIO", r.errores)

    def test_codigo_invalido_o_truncado(self):
        for valor in ("ZZZ.9", "ABC1.2", "12345678901", "5C70.000", "01", "&", "///"):
            r = sanitizar_codigo(valor)
            self.assertEqual(r.clasificacion, INVALIDO_REQUIERE_REVISION_HUMANA, valor)

    def test_cluster_mixto_cie10_cie11_es_invalido(self):
        r = sanitizar_codigo("J18.9/5C70.0")
        self.assertEqual(r.clasificacion, INVALIDO_REQUIERE_REVISION_HUMANA)
        self.assertIn("CLUSTER_MIXTO_CIE10_CIE11", r.errores)

    def test_atajo_clasificar_codigo(self):
        self.assertEqual(clasificar_codigo("5C70 0"), CIE11_CORREGIDO_SINTAXIS)
        self.assertEqual(clasificar_codigo("J18.9"), CIE10_DETECTADO)
        self.assertEqual(clasificar_codigo("DIABETES MELLITUS"), TEXTO_LIBRE)

    def test_como_dict_es_serializable(self):
        d = sanitizar_codigo("5C70 0").como_dict()
        self.assertEqual(d["valor_crudo"], "5C70 0")
        self.assertEqual(d["codigo_normalizado"], "5C70.0")
        self.assertIsInstance(d["errores"], list)
        self.assertIsInstance(d["piezas"], list)
