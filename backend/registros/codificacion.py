"""Utilidades de codificación CIE para registros (resolución y normalización)."""

import re

from catalogos.models import CIE10, CIE11

_RE_INTERVALO = re.compile(
    r"^[0-9]+\.(HORA|HORAS|DIA|DIAS|SEMANA|SEMANAS|MES|MESES|MINUTO|MINUTOS|ANO|ANOS|AÑO|AÑOS)$"
)


def _normalizar_pieza_codigo(parte):
    """Normaliza una pieza de código CIE-11 (o CIE-10) escrita por la oficina."""
    parte = (parte or "").strip().upper()
    parte = re.sub(r"\s+", " ", parte).strip().replace(" ", ".")
    parte = re.sub(r"[^A-Z0-9.]", "", parte)
    parte = re.sub(r"\.{2,}", ".", parte).strip(".")
    # CIE-11 compacto: a veces se omite el punto (BA41Z -> BA41.Z).
    if "." not in parte and re.fullmatch(r"[A-Z0-9]{5}", parte):
        parte = f"{parte[:4]}.{parte[4]}"
    return parte


def normalizar_cluster_cie(valor):
    """Normaliza un código/cluster CIE tal como lo escribió la oficina.

    Conserva clusters con '/' y '&' (nomenclatura CIE-11). Convierte espacio→punto.
    Devuelve '' cuando no hay valor utilizable.
    """
    texto = " ".join((valor or "").strip().upper().split())
    if not texto or _RE_INTERVALO.match(texto.replace(" ", ".")):
        return ""
    piezas = re.split(r"([/&])", texto)
    salida = []
    for pieza in piezas:
        if pieza in ("/", "&"):
            if salida and salida[-1] not in ("/", "&"):
                salida.append(pieza)
            continue
        normalizada = _normalizar_pieza_codigo(pieza)
        if normalizada:
            salida.append(normalizada)
    while salida and salida[-1] in ("/", "&"):
        salida.pop()
    codigos = [p for p in salida if p not in ("/", "&")]
    if codigos and len(set(codigos)) == 1 and len(codigos) > 1:
        return codigos[0]
    return "".join(salida)


def cie_por_codigo(version, codigo):
    """Resuelve el objeto CIE de un código del catálogo (subgrupo preferido en CIE-11).

    Acepta clusters CIE-11 con '/' o '&': si el cluster completo no está en el catálogo,
    resuelve por el tallo (primer código) para no bloquear la confirmación. El cluster
    completo se conserva por separado en la sugerencia/cabecera.
    """
    codigo = (codigo or "").strip()
    if not codigo:
        return None
    if version == "CIE10":
        obj = CIE10.objects.filter(codigo__iexact=codigo).first()
        if obj or not any(sep in codigo for sep in ("/", "&")):
            return obj
        tallo = re.split(r"[&/]", codigo, maxsplit=1)[0].strip()
        return CIE10.objects.filter(codigo__iexact=tallo).first() if tallo else None
    obj = CIE11.objects.filter(codigo__iexact=codigo).order_by("-nivel").first()
    if obj or not any(sep in codigo for sep in ("/", "&")):
        return obj
    tallo = re.split(r"[&/]", codigo, maxsplit=1)[0].strip()
    return CIE11.objects.filter(codigo__iexact=tallo).order_by("-nivel").first() if tallo else None


# Alias de compatibilidad.
_cie_por_codigo = cie_por_codigo
