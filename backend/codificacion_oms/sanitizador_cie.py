"""Limpieza y sanitización de códigos CIE antes de consultar el motor OMS.

El legacy SISMAI tiene códigos escritos a mano con errores frecuentes de
transcripción (§52 y §60 de PENDIENTES.md): el punto se teclea como espacio
(`5C70 0`), se omite el punto (`CB410Z`, `5C700`), se confunden `O`/`0` e
`I`/`1`, hay caracteres invisibles o marcas tipográficas, y los clústeres de
postcoordinación usan `/` y `&`.

Este módulo **nunca modifica el dato de origen**: recibe un valor crudo, lo
devuelve intacto en `valor_crudo` y produce una copia normalizada y clasificada
para auditoría. No consulta base de datos ni red; las validaciones contra el
catálogo son opcionales (conjuntos de códigos que el llamador puede pasar).

Clasificaciones resultantes:

- ``CIE11_VALIDO``: código/clúster CIE-11 sintácticamente válido sin corregir.
- ``CIE11_CORREGIDO_SINTAXIS``: válido tras corregir espacio→punto, punto
  faltante, `O/0`, `I/1`, marcas o caracteres inválidos.
- ``CIE10_DETECTADO``: tiene estructura CIE-10 (letra + dígitos + punto + dígito).
- ``TEXTO_LIBRE``: diagnóstico/descripción, no un código.
- ``INVALIDO_REQUIERE_REVISION_HUMANA``: intento de código no resoluble o
  código que no está en el catálogo cuando se pasó el catálogo.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from typing import Iterable

CIE11_VALIDO = "CIE11_VALIDO"
CIE11_CORREGIDO_SINTAXIS = "CIE11_CORREGIDO_SINTAXIS"
CIE10_DETECTADO = "CIE10_DETECTADO"
TEXTO_LIBRE = "TEXTO_LIBRE"
INVALIDO_REQUIERE_REVISION_HUMANA = "INVALIDO_REQUIERE_REVISION_HUMANA"

CLASIFICACIONES = (
    CIE11_VALIDO,
    CIE11_CORREGIDO_SINTAXIS,
    CIE10_DETECTADO,
    TEXTO_LIBRE,
    INVALIDO_REQUIERE_REVISION_HUMANA,
)

# Errores que implican corrección sintáctica (no simple limpieza de mayúsculas).
_ERRORES_CORRECCION = {
    "ESPACIO_COMO_PUNTO",
    "PUNTO_FALTANTE",
    "O_POR_CERO",
    "I_POR_UNO",
    "MARCA_TIPOGRAFICA",
    "CARACTER_INVALIDO",
    "CONECTOR_NORMALIZADO",
}

# Caracteres invisibles de ancho cero: se eliminan sin dejar espacio.
_INVISIBLES_RE = re.compile(r"[\u200b-\u200f\u202a-\u202e\u2060\ufeff]")
# Marcas tipográficas que acompañan al código en el legacy.
_MARCAS = "\u0086†‡*"
# CIE-10: letra + 2 dígitos, opcionalmente . + 1-2 dígitos o .X (p. ej. A09,
# J18.9, C61.X del legacy para «no especificado»).
_CIE10_RE = re.compile(r"^[A-Z][0-9]{2}(\.[0-9]{1,2}|\.X)?$")
# CIE-10 compacto: J189 -> J18.9.
_CIE10_COMPACTA_RE = re.compile(r"^[A-Z][0-9]{3}$")
# CIE-11: tallos reales del catálogo local (37.211 códigos):
# 4 caracteres (AA99, 9A99, AA9A, 9A9A) con sufijo opcional de 1-2 caracteres;
# códigos numéricos de 7-10 dígitos; y códigos de extensión sin punto que
# empiezan por X (XE002, XA0060, XA0A05, XA0AC1).
_TALLO_4 = (
    r"(?:[A-HJ-NP-Z]{2}[0-9]{2}"
    r"|[0-9][A-HJ-NP-Z][0-9]{2}"
    r"|[A-HJ-NP-Z]{2}[0-9][A-HJ-NP-Z]"
    r"|[0-9][A-HJ-NP-Z][0-9][A-HJ-NP-Z])"
)
_CIE11_PIEZA_RE = re.compile(rf"^{_TALLO_4}\.[0-9A-HJ-NP-Z]{{1,2}}$")
_CIE11_SIN_PUNTO_RE = re.compile(rf"^(?:{_TALLO_4}|[0-9]{{7,10}})$")
_CIE11_EXTENSION_SIN_PUNTO_RE = re.compile(r"^X[A-HJ-NP-Z][0-9][0-9A-HJ-NP-Z]{2}[0-9]?$")


@dataclass(frozen=True)
class ResultadoSanitizacion:
    valor_crudo: str
    valor_limpio: str
    codigo_normalizado: str
    clasificacion: str
    version_detectada: str | None = None
    errores: tuple[str, ...] = ()
    piezas: tuple[dict, ...] = field(default_factory=tuple)

    @property
    def requiere_revision_humana(self) -> bool:
        return self.clasificacion == INVALIDO_REQUIERE_REVISION_HUMANA

    def como_dict(self) -> dict:
        return {
            "valor_crudo": self.valor_crudo,
            "valor_limpio": self.valor_limpio,
            "codigo_normalizado": self.codigo_normalizado,
            "clasificacion": self.clasificacion,
            "version_detectada": self.version_detectada,
            "errores": list(self.errores),
            "piezas": list(self.piezas),
        }


def _agregar_error(errores: list[str], codigo: str) -> None:
    if codigo not in errores:
        errores.append(codigo)


def _limpiar_base(valor: str, errores: list[str]) -> str:
    """Normaliza Unicode, invisibles, espacios, mayúsculas y marcas tipográficas."""
    texto = unicodedata.normalize("NFKC", valor)
    if texto != valor:
        _agregar_error(errores, "NORMALIZACION_UNICODE")
    sin_invisibles = _INVISIBLES_RE.sub("", texto)
    if sin_invisibles != texto:
        _agregar_error(errores, "CARACTERES_INVISIBLES")
    texto = sin_invisibles.replace("\u00a0", " ")
    texto = re.sub(r"\s+", " ", texto).strip()
    if texto != valor:
        _agregar_error(errores, "ESPACIOS_NORMALIZADOS")
    mayusculas = texto.upper()
    if mayusculas != texto:
        _agregar_error(errores, "MINUSCULAS_NORMALIZADAS")
    texto = mayusculas
    for marca in _MARCAS:
        if marca in texto:
            texto = texto.replace(marca, "")
            _agregar_error(errores, "MARCA_TIPOGRAFICA")
    return texto.strip()


def _parece_texto_libre(texto: str) -> bool:
    """Heurística para no confundir diagnósticos/descripciones con códigos."""
    if not texto:
        return False
    # Cualquier palabra puramente alfabética de 3+ letras delata texto libre;
    # los sufijos de código son de una letra (p. ej. BA00 Z) o conectores.
    for token in re.split(r"[\s/&]+", texto):
        if token and token.isalpha() and len(token) >= 3:
            return True
    if len(texto) > 30 and sum(c.isalpha() for c in texto) > 10:
        return True
    return False


def _es_cie10(pieza: str) -> bool:
    return bool(_CIE10_RE.match(pieza))


def _es_cie11(pieza: str) -> bool:
    if "." in pieza:
        return bool(_CIE11_PIEZA_RE.match(pieza))
    if _CIE11_EXTENSION_SIN_PUNTO_RE.match(pieza):
        return True
    return bool(_CIE11_SIN_PUNTO_RE.match(pieza))


def _normalizar_pieza(pieza: str, errores: list[str]) -> tuple[str | None, str | None]:
    """Devuelve ``(codigo_normalizado, sistema)`` o ``(None, None)`` si no resuelve."""
    pieza = pieza.strip()
    if not pieza:
        return None, None

    # Espacio que representa el punto decimal: `5C70 0`, `CA40 Z`, `J18 9`.
    if " " in pieza:
        tokens = pieza.split()
        if len(tokens) != 2:
            return None, None
        candidato = f"{tokens[0]}.{tokens[1]}"
        if _es_cie10(candidato) or _es_cie11(candidato):
            pieza = candidato
            _agregar_error(errores, "ESPACIO_COMO_PUNTO")
        else:
            return None, None

    # CIE-10 exacto (respetando I/O iniciales válidos como I10, O80).
    if _es_cie10(pieza):
        if pieza.endswith(".X"):
            # Convención del legacy para «no especificado»; se acepta como
            # CIE-10, pero queda registrada para auditoría de transcripción.
            _agregar_error(errores, "SUFIJO_X_LEGACY")
        return pieza, "CIE10"
    if _CIE10_COMPACTA_RE.match(pieza):
        # J189 -> J18.9 (no tocar antes de probar CIE-10 exacto).
        candidato = f"{pieza[:3]}.{pieza[3]}"
        if _es_cie10(candidato):
            _agregar_error(errores, "PUNTO_FALTANTE")
            return candidato, "CIE10"

    # A partir de aquí solo puede ser CIE-11: I/O no existen en su alfabeto.
    original = pieza
    if "O" in pieza:
        pieza = pieza.replace("O", "0")
        _agregar_error(errores, "O_POR_CERO")
    if "I" in pieza:
        pieza = pieza.replace("I", "1")
        _agregar_error(errores, "I_POR_UNO")

    # Punto omitido en códigos compactos de 5-6 caracteres: BA41Z, 5C700,
    # CB410Z, 2B70Z. Los códigos de extensión sin punto empiezan por X
    # (XE002, XA0060) y ya son válidos tal cual.
    if "." not in pieza and 5 <= len(pieza) <= 6 and not pieza.startswith("X"):
        candidato = f"{pieza[:4]}.{pieza[4:]}"
        if _es_cie11(candidato):
            pieza = candidato
            _agregar_error(errores, "PUNTO_FALTANTE")

    if _es_cie11(pieza):
        return pieza, "CIE11"

    # Si quedó igual que el original y tiene pinta de código truncado/inválido,
    # no se fuerza una corrección dudosa.
    _ = original
    return None, None


def _normalizar_cluster(texto: str, errores: list[str]) -> tuple[str | None, str | None, list[dict]]:
    """Normaliza un código o clúster CIE-11 con conectores `/` y `&`."""
    sin_espacios_conector = re.sub(r"\s*([/&])\s*", r"\1", texto)
    if sin_espacios_conector != texto:
        _agregar_error(errores, "CONECTOR_NORMALIZADO")
    texto = sin_espacios_conector

    if re.search(r"^[/&]|[/&]$|[/&]{2,}", texto):
        _agregar_error(errores, "CONECTOR_INVALIDO")
        return None, None, []

    partes = re.split(r"([/&])", texto)
    piezas_resultado: list[dict] = []
    sistemas: set[str] = set()
    conector_anterior = ""
    for parte in partes:
        if parte in ("/", "&"):
            conector_anterior = parte
            continue
        codigo, sistema = _normalizar_pieza(parte, errores)
        if not codigo or not sistema:
            return None, None, []
        piezas_resultado.append(
            {"codigo": codigo, "sistema": sistema, "conector_anterior": conector_anterior}
        )
        sistemas.add(sistema)
        conector_anterior = ""

    if not piezas_resultado:
        return None, None, []
    if len(sistemas) > 1:
        _agregar_error(errores, "CLUSTER_MIXTO_CIE10_CIE11")
        return None, None, []

    sistema = next(iter(sistemas))
    if sistema == "CIE10" and len(piezas_resultado) > 1:
        _agregar_error(errores, "CLUSTER_CIE10_NO_SOPORTADO")
        return None, None, []

    # Reconstruir conservando los conectores originales entre piezas.
    reconstruido = ""
    for i, pieza in enumerate(piezas_resultado):
        if i > 0:
            # El conector está en el token anterior de `partes`; se toma de la pieza.
            reconstruido += pieza["conector_anterior"]
        reconstruido += pieza["codigo"]
    return reconstruido, sistema, piezas_resultado


def sanitizar_codigo(
    valor,
    *,
    catalogo_cie11: Iterable[str] | None = None,
    catalogo_cie10: Iterable[str] | None = None,
) -> ResultadoSanitizacion:
    """Limpia y clasifica un código CIE del legacy sin modificar el valor crudo.

    ``catalogo_cie11`` / ``catalogo_cie10`` son opcionales: si se pasan (conjuntos
    o listas de códigos), se exige que el código normalizado exista en ellos. Si
    no se pasan, la clasificación es puramente sintáctica (el motor DORIS/API
    resolverá la existencia real en la Fase 3).
    """
    crudo = "" if valor is None else str(valor)
    errores: list[str] = []

    limpio = _limpiar_base(crudo, errores)
    if not limpio:
        _agregar_error(errores, "VACIO")
        return ResultadoSanitizacion(
            valor_crudo=crudo,
            valor_limpio="",
            codigo_normalizado="",
            clasificacion=INVALIDO_REQUIERE_REVISION_HUMANA,
            errores=tuple(errores),
        )

    if _parece_texto_libre(limpio):
        _agregar_error(errores, "TEXTO_LIBRE")
        return ResultadoSanitizacion(
            valor_crudo=crudo,
            valor_limpio=limpio,
            codigo_normalizado="",
            clasificacion=TEXTO_LIBRE,
            errores=tuple(errores),
        )

    # Quitar caracteres inválidos residuales antes de intentar el código.
    antes = limpio
    limpio = re.sub(r"[^A-Z0-9./&\s]", "", limpio)
    if limpio != antes:
        _agregar_error(errores, "CARACTER_INVALIDO")
        limpio = re.sub(r"\s+", " ", limpio).strip()
    if not limpio:
        _agregar_error(errores, "CARACTER_INVALIDO")
        return ResultadoSanitizacion(
            valor_crudo=crudo,
            valor_limpio="",
            codigo_normalizado="",
            clasificacion=INVALIDO_REQUIERE_REVISION_HUMANA,
            errores=tuple(errores),
        )

    normalizado, sistema, piezas = _normalizar_cluster(limpio, errores)
    if not normalizado or not sistema:
        if "CONECTOR_INVALIDO" not in errores:
            _agregar_error(errores, "CODIGO_NO_RECONOCIDO")
        return ResultadoSanitizacion(
            valor_crudo=crudo,
            valor_limpio=limpio,
            codigo_normalizado="",
            clasificacion=INVALIDO_REQUIERE_REVISION_HUMANA,
            errores=tuple(errores),
        )

    # Validación opcional contra catálogo local (se usará en Fase 3).
    if sistema == "CIE11" and catalogo_cie11 is not None:
        catalogo = set(catalogo_cie11)
        faltantes = [p["codigo"] for p in piezas if p["codigo"] not in catalogo]
        if faltantes:
            _agregar_error(errores, "NO_EN_CATALOGO_CIE11")
            return ResultadoSanitizacion(
                valor_crudo=crudo,
                valor_limpio=limpio,
                codigo_normalizado=normalizado,
                clasificacion=INVALIDO_REQUIERE_REVISION_HUMANA,
                version_detectada="CIE11",
                errores=tuple(errores),
                piezas=tuple(piezas),
            )
    if sistema == "CIE10" and catalogo_cie10 is not None:
        catalogo = set(catalogo_cie10)
        if normalizado not in catalogo:
            _agregar_error(errores, "NO_EN_CATALOGO_CIE10")
            return ResultadoSanitizacion(
                valor_crudo=crudo,
                valor_limpio=limpio,
                codigo_normalizado=normalizado,
                clasificacion=INVALIDO_REQUIERE_REVISION_HUMANA,
                version_detectada="CIE10",
                errores=tuple(errores),
                piezas=tuple(piezas),
            )

    if sistema == "CIE10":
        return ResultadoSanitizacion(
            valor_crudo=crudo,
            valor_limpio=limpio,
            codigo_normalizado=normalizado,
            clasificacion=CIE10_DETECTADO,
            version_detectada="CIE10",
            errores=tuple(errores),
            piezas=tuple(piezas),
        )

    corregido = any(e in _ERRORES_CORRECCION for e in errores)
    clasificacion = CIE11_CORREGIDO_SINTAXIS if corregido else CIE11_VALIDO
    return ResultadoSanitizacion(
        valor_crudo=crudo,
        valor_limpio=limpio,
        codigo_normalizado=normalizado,
        clasificacion=clasificacion,
        version_detectada="CIE11",
        errores=tuple(errores),
        piezas=tuple(piezas),
    )


def clasificar_codigo(valor, **kwargs) -> str:
    """Atajo que devuelve solo la clasificación."""
    return sanitizar_codigo(valor, **kwargs).clasificacion
