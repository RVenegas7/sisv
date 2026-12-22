"""Cliente HTTP del contenedor local ICD-API de la OMS (Fase 3).

Usa **solo la biblioteca estándar** (`urllib.request`) para no añadir dependencias
a la imagen Docker. La URL base sale de `settings.ICD_API_URL` y apunta al alias
interno `icd-api` de la red `sisv_net` (por defecto ``http://icd-api:80``).

Operaciones principales:

- **Mortalidad:** `procesar_doris(...)` arma el certificado de defunción en el
  formato de intercambio de DORIS (Parte I líneas a-d, Parte II, sexo y edad ISO
  8601) y lo envía a ``POST /icd/release/11/{release}/doris``. Devuelve la causa
  básica, el clúster poscoordinado y el desglose de reglas SP/M.
- **Morbilidad:** `validar_codigo_cie11(...)` / `validar_entidad(...)` validan
  contra la release activa; `autocodificar_texto(...)` usa ``/autocode``;
  `mapear_cie10(...)` consulta el cross-walk local `MapeoCIE`; y
  `resolver_morbilidad(...)` encadena sanitización, validación, mapeo CIE-10 y
  autocode de texto libre.
- **Resiliencia:** timeouts, reintentos básicos ante errores transitorios y
  excepciones propias para que el comando ETL marque el registro como
  ``ERROR_API`` sin detener el lote.
"""

from __future__ import annotations

import json
import logging
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime
from typing import Any

from django.conf import settings

logger = logging.getLogger(__name__)

UMBRAL_AUTOCODE_POR_DEFECTO = 0.5


class OmsError(Exception):
    """Error base del cliente ICD-API."""


class OmsConexionError(OmsError):
    """No se pudo conectar con el contenedor OMS."""


class OmsTimeoutError(OmsConexionError):
    """La petición al contenedor OMS agotó el tiempo de espera."""


class OmsRespuestaError(OmsError):
    """El contenedor OMS respondió con un error HTTP o JSON inválido."""

    def __init__(self, mensaje: str, *, status: int | None = None, url: str = ""):
        super().__init__(mensaje)
        self.status = status
        self.url = url


class OmsRecursoNoEncontrado(OmsError):
    """El recurso/código consultado no existe en la release activa (HTTP 404)."""

    def __init__(self, mensaje: str, *, url: str = ""):
        super().__init__(mensaje)
        self.url = url


def formatear_edad_iso(edad: Any, unidad: str = "ANIOS") -> str:
    """Convierte edad + unidad del legacy a duración ISO 8601 para DORIS.

    Ejemplos: ``(65, "ANIOS") -> "P65Y"``, ``(6, "MESES") -> "P6M"``,
    ``(15, "DIAS") -> "P15D"``, ``(0, "HORAS") -> "PT0H"``.
    """
    if edad is None or str(edad).strip() == "":
        return ""
    try:
        n = int(edad)
    except (TypeError, ValueError):
        return ""
    if n < 0:
        return ""
    u = (unidad or "ANIOS").strip().upper()
    if u in {"ANIOS", "AÑOS", "ANIO", "AÑO", "Y", "YEARS", "YEAR"}:
        return f"P{n}Y"
    if u in {"MESES", "MES", "M", "MONTHS", "MONTH"}:
        return f"P{n}M"
    if u in {"DIAS", "DÍAS", "DIA", "DÍA", "D", "DAYS", "DAY"}:
        return f"P{n}D"
    if u in {"HORAS", "HORA", "H", "HOURS", "HOUR"}:
        return f"PT{n}H"
    return f"P{n}Y"


def calcular_edad_iso_desde_fechas(
    fecha_nacimiento: date | datetime | str | None,
    fecha_evento: date | datetime | str | None,
) -> str:
    """Edad ISO aproximada cuando el legacy no trae `edad`/`edad_unidad`."""
    if not fecha_nacimiento or not fecha_evento:
        return ""
    try:
        nac = _a_fecha(fecha_nacimiento)
        evt = _a_fecha(fecha_evento)
        if not nac or not evt or evt < nac:
            return ""
        dias = (evt - nac).days
        if dias < 31:
            return f"P{dias}D"
        if dias < 365:
            return f"P{dias // 30}M"
        return f"P{dias // 365}Y"
    except Exception:  # noqa: BLE001 - fechas sucias del legacy no deben romper
        return ""


def _a_fecha(valor: Any) -> date | None:
    if isinstance(valor, datetime):
        return valor.date()
    if isinstance(valor, date):
        return valor
    if isinstance(valor, str):
        texto = valor.strip()
        if not texto:
            return None
        try:
            return date.fromisoformat(texto[:10])
        except ValueError:
            return None
    return None


def _fecha_iso(valor: Any) -> str:
    fecha = _a_fecha(valor)
    return fecha.isoformat() if fecha else ""


def mapear_sexo_doris(sexo: Any) -> int:
    """Sexo DORIS: 1 masculino, 2 femenino, 9 desconocido."""
    valor = (str(sexo) if sexo is not None else "").strip().upper()
    if valor in {"M", "MASCULINO", "MALE", "1"}:
        return 1
    if valor in {"F", "FEMENINO", "FEMALE", "2"}:
        return 2
    return 9


def _condicion_doris(condicion: dict[str, Any]) -> dict[str, Any]:
    item: dict[str, Any] = {}
    texto = (condicion.get("texto") or condicion.get("Text") or "").strip()
    codigo = (condicion.get("codigo") or condicion.get("Code") or "").strip()
    intervalo = (condicion.get("intervalo") or condicion.get("Interval") or "").strip()
    if texto:
        item["Text"] = texto
    if codigo:
        item["Code"] = codigo
    if intervalo:
        item["Interval"] = intervalo
    return item


def construir_certificado_doris(
    *,
    clave: str,
    parte_i: dict[str, list[dict[str, Any]]] | None = None,
    parte_ii: list[dict[str, Any]] | None = None,
    sexo: str = "",
    edad: Any = None,
    unidad_edad: str = "",
    fecha_nacimiento: date | datetime | str | None = None,
    fecha_evento: date | datetime | str | None = None,
    intervalos: dict[str, str] | None = None,
    version_menor: str | None = None,
) -> dict[str, Any]:
    """Arma el JSON de certificado de defunción que espera DORIS.

    ``parte_i`` es un diccionario con líneas ``a``..``d`` y listas de
    condiciones ``{"codigo": ..., "texto": ...}``. ``parte_ii`` es la lista de
    condiciones de la Parte II (líneas 1-4 del EV-14).
    """
    administrativo: dict[str, Any] = {"Sex": mapear_sexo_doris(sexo)}
    edad_iso = formatear_edad_iso(edad, unidad_edad)
    if not edad_iso:
        edad_iso = calcular_edad_iso_desde_fechas(fecha_nacimiento, fecha_evento)
    if edad_iso:
        administrativo["EstimatedAge"] = edad_iso
    fecha_nac = _fecha_iso(fecha_nacimiento)
    if fecha_nac:
        administrativo["DateBirth"] = fecha_nac
    fecha_def = _fecha_iso(fecha_evento)
    if fecha_def:
        administrativo["DateDeath"] = fecha_def

    parte1: list[dict[str, Any]] = []
    for linea in ("a", "b", "c", "d"):
        condiciones = (parte_i or {}).get(linea) or []
        salida: list[dict[str, Any]] = []
        for cond in condiciones:
            item = _condicion_doris(cond)
            if not item.get("Interval") and intervalos and intervalos.get(linea):
                item["Interval"] = intervalos[linea]
            if item:
                salida.append(item)
        if salida:
            parte1.append({"Conditions": salida})

    condiciones_ii = [
        item for item in (_condicion_doris(c) for c in (parte_ii or [])) if item
    ]

    release = str(
        version_menor
        or getattr(settings, "ICD_API_RELEASE", "2024-01")
    )
    menor = release.split("-")[0] if "-" in release else release[:4]

    return {
        "CertificateKey": str(clave or ""),
        "Issuer": "SISV",
        "ICDVersion": "ICD11",
        "ICDMinorVersion": menor,
        "AdministrativeData": administrativo,
        "Part1": parte1,
        "Part2": {"Conditions": condiciones_ii},
    }


_RE_REGLA = re.compile(r"^(SP\d+|M\d+)$")


def parsear_reglas_doris(reporte: str = "", reporte_tabular: str = "") -> list[dict[str, Any]]:
    """Extrae el desglose de reglas SP/M del reporte de DORIS.

    `tabularReport` trae una fila por regla separada por ``;``:
    ``SP3;True;;BA41.Z;...;SP3: texto``. Si no viene, se cae al `report`.
    """
    reglas: list[dict[str, Any]] = []
    for linea in (reporte_tabular or "").splitlines():
        texto = linea.strip()
        if not texto:
            continue
        columnas = texto.split(";")
        regla = columnas[0].strip() if columnas else ""
        if not _RE_REGLA.match(regla):
            continue
        aplicada = len(columnas) > 1 and columnas[1].strip().lower() == "true"
        detalle = ""
        for col in reversed(columnas):
            if col.strip().startswith(f"{regla}:"):
                detalle = col.strip()
                break
        reglas.append(
            {
                "regla": regla,
                "aplicada": aplicada,
                "detalle": detalle,
                "columnas": [c.strip() for c in columnas],
            }
        )
    if reglas:
        return reglas
    for linea in (reporte or "").splitlines():
        texto = linea.strip()
        m = re.match(r"^(SP\d+|M\d+):\s*(.*)$", texto)
        if not m:
            continue
        detalle_regla = m.group(2)
        reglas.append(
            {
                "regla": m.group(1),
                "aplicada": "no aplicable" not in detalle_regla.lower()
                and "no es aplicable" not in detalle_regla.lower(),
                "detalle": texto,
                "columnas": [],
            }
        )
    return reglas


class OmsIcdService:
    """Cliente del ICD-API local de la OMS."""

    def __init__(
        self,
        base_url: str | None = None,
        release: str | None = None,
        linearizacion: str | None = None,
        idioma: str | None = None,
        timeout: float | None = None,
        reintentos: int | None = None,
        pausa_reintento: float = 0.5,
    ):
        self.base_url = (
            base_url or getattr(settings, "ICD_API_URL", "http://icd-api:80")
        ).rstrip("/")
        self.release = release or getattr(settings, "ICD_API_RELEASE", "2024-01")
        self.linearizacion = linearizacion or getattr(
            settings, "ICD_API_LINEARIZATION", "mms"
        )
        self.idioma = idioma or getattr(settings, "ICD_API_LANGUAGE", "es")
        self.timeout = float(
            timeout if timeout is not None else getattr(settings, "ICD_API_TIMEOUT", 15)
        )
        self.reintentos = int(
            reintentos
            if reintentos is not None
            else getattr(settings, "ICD_API_REINTENTOS", 2)
        )
        self.pausa_reintento = float(pausa_reintento)
        self._cache_codeinfo: dict[str, dict[str, Any]] = {}
        self._cache_autocode: dict[tuple, dict[str, Any]] = {}
        self._cache_mapeo: dict[str, dict[str, Any] | None] = {}

    # --- Construcción de URLs y peticiones ---------------------------------
    def _url_doris(self) -> str:
        release = urllib.parse.quote(str(self.release), safe="")
        return f"{self.base_url}/icd/release/11/{release}/doris"

    def _url_autocode(self) -> str:
        release = urllib.parse.quote(str(self.release), safe="")
        lin = urllib.parse.quote(str(self.linearizacion), safe="")
        return f"{self.base_url}/icd/release/11/{release}/{lin}/autocode"

    def _url_codeinfo(self, codigo: str) -> str:
        release = urllib.parse.quote(str(self.release), safe="")
        lin = urllib.parse.quote(str(self.linearizacion), safe="")
        code = urllib.parse.quote(str(codigo), safe="")
        return f"{self.base_url}/icd/release/11/{release}/{lin}/codeinfo/{code}"

    def _url_entidad(self, id_entidad: str) -> str:
        ident = urllib.parse.quote(str(id_entidad), safe="")
        return f"{self.base_url}/icd/entity/{ident}"

    def _headers(self, *, json_body: bool = False) -> dict[str, str]:
        headers = {
            "API-Version": "v2",
            "Accept-Language": self.idioma,
            "Accept": "application/json",
            "User-Agent": "SISV-codificacion-OMS/1.0",
            "Connection": "close",
        }
        if json_body:
            headers["Content-Type"] = "application/json"
        return headers

    def _request_json(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
    ) -> Any:
        url = path
        if params:
            limpios = {k: v for k, v in params.items() if v is not None and v != ""}
            if limpios:
                url = f"{url}?{urllib.parse.urlencode(limpios)}"
        data = None
        if body is not None:
            data = json.dumps(body, ensure_ascii=False).encode("utf-8")
        headers = self._headers(json_body=body is not None)

        intentos = max(1, self.reintentos + 1)
        ultimo_error: Exception | None = None
        for intento in range(1, intentos + 1):
            try:
                req = urllib.request.Request(
                    url, data=data, headers=headers, method=method.upper()
                )
                with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                    crudo = resp.read().decode("utf-8")
                if not crudo.strip():
                    return {}
                try:
                    return json.loads(crudo)
                except json.JSONDecodeError as exc:
                    raise OmsRespuestaError(
                        f"Respuesta JSON inválida de {url}: {exc}", url=url
                    ) from exc
            except urllib.error.HTTPError as exc:
                status = exc.code
                detalle = ""
                try:
                    detalle = exc.read().decode("utf-8", errors="replace")[:1000]
                except Exception:  # noqa: BLE001
                    detalle = ""
                if status == 404:
                    raise OmsRecursoNoEncontrado(
                        detalle or "Recurso no encontrado en ICD-API", url=url
                    ) from exc
                if status in {429, 500, 502, 503, 504} and intento < intentos:
                    ultimo_error = exc
                    time.sleep(self.pausa_reintento * intento)
                    continue
                raise OmsRespuestaError(
                    f"ICD-API respondió HTTP {status} en {url}: {detalle}",
                    status=status,
                    url=url,
                ) from exc
            except (urllib.error.URLError, TimeoutError, OSError) as exc:
                ultimo_error = exc
                motivo = getattr(exc, "reason", exc)
                if intento < intentos:
                    time.sleep(self.pausa_reintento * intento)
                    continue
                mensaje = f"No se pudo conectar con ICD-API ({url}): {motivo}"
                if (
                    isinstance(exc, TimeoutError)
                    or isinstance(motivo, TimeoutError)
                    or "timed out" in str(motivo).lower()
                ):
                    raise OmsTimeoutError(mensaje) from exc
                raise OmsConexionError(mensaje) from exc
        raise OmsConexionError(
            f"No se pudo conectar con ICD-API ({url}): {ultimo_error}"
        )

    # --- Mortalidad: DORIS ------------------------------------------------
    def procesar_doris(
        self,
        *,
        clave: str,
        parte_i: dict[str, list[dict[str, Any]]] | None = None,
        parte_ii: list[dict[str, Any]] | None = None,
        sexo: str = "",
        edad: Any = None,
        unidad_edad: str = "",
        fecha_nacimiento: date | datetime | str | None = None,
        fecha_evento: date | datetime | str | None = None,
        intervalos: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        """Envía un certificado de defunción a DORIS y normaliza la respuesta."""
        certificado = construir_certificado_doris(
            clave=clave,
            parte_i=parte_i,
            parte_ii=parte_ii,
            sexo=sexo,
            edad=edad,
            unidad_edad=unidad_edad,
            fecha_nacimiento=fecha_nacimiento,
            fecha_evento=fecha_evento,
            intervalos=intervalos,
            version_menor=self.release,
        )
        return self.procesar_certificado_doris(certificado)

    def procesar_certificado_doris(self, certificado: dict[str, Any]) -> dict[str, Any]:
        """Envía un certificado ya armado a `POST /icd/release/11/{release}/doris`."""
        crudo = self._request_json("POST", self._url_doris(), body=certificado)
        return self._interpretar_doris(crudo, certificado)

    @staticmethod
    def _interpretar_doris(
        crudo: Any, certificado: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        if not isinstance(crudo, dict):
            crudo = {"valor": crudo}
        reporte = crudo.get("report") or ""
        reporte_tabular = crudo.get("tabularReport") or ""
        reglas = parsear_reglas_doris(reporte, reporte_tabular)
        codigo = crudo.get("code") or ""
        tallo = crudo.get("stemCode") or codigo
        uri = crudo.get("uri") or crudo.get("stemURI") or ""
        rechazado = bool(crudo.get("reject"))
        error = crudo.get("error") or ""
        ok = (not rechazado) and bool(codigo or tallo)
        return {
            "ok": ok,
            "rechazado": rechazado,
            "causa_basica_codigo": codigo,
            "causa_basica_tallo": tallo,
            "causa_basica_uri": uri,
            "error": error,
            "warning": crudo.get("warning") or "",
            "reglas_sp_m": reglas,
            "reporte": reporte,
            "reporte_tabular": reporte_tabular,
            "respuesta_cruda": crudo,
            "certificado_enviado": certificado or {},
        }

    # --- Morbilidad: validación, autocode y mapeo CIE-10 ------------------
    def validar_codigo_cie11(self, codigo: str) -> dict[str, Any]:
        """Valida un código/clúster CIE-11 contra la release activa (`codeinfo`)."""
        code = (codigo or "").strip()
        if not code:
            return {
                "valido": False,
                "codigo": "",
                "error": "Código vacío",
                "http_status": None,
                "respuesta": None,
            }
        if code in self._cache_codeinfo:
            return self._cache_codeinfo[code]
        try:
            crudo = self._request_json("GET", self._url_codeinfo(code))
        except OmsRecursoNoEncontrado as exc:
            resultado = {
                "valido": False,
                "codigo": code,
                "error": str(exc),
                "http_status": 404,
                "respuesta": None,
            }
            self._cache_codeinfo[code] = resultado
            return resultado
        resultado = {
            "valido": True,
            "codigo": (crudo.get("code") if isinstance(crudo, dict) else "") or code,
            "codigo_solicitado": code,
            "stem_code": (crudo.get("stemCode") if isinstance(crudo, dict) else "") or "",
            "stem_id": (crudo.get("stemId") if isinstance(crudo, dict) else "") or "",
            "simplified_code": (
                crudo.get("simplifiedCode") if isinstance(crudo, dict) else ""
            )
            or "",
            "http_status": 200,
            "respuesta": crudo,
        }
        self._cache_codeinfo[code] = resultado
        return resultado

    def obtener_entidad(self, identificador: str) -> dict[str, Any]:
        """Obtiene una entidad del componente fundacional por URI o id."""
        ident = str(identificador or "").strip()
        m = re.search(r"/icd/entity/([^/?#]+)", ident)
        if m:
            ident = m.group(1)
        if not ident:
            raise OmsRespuestaError("Identificador de entidad vacío")
        crudo = self._request_json(
            "GET", self._url_entidad(ident), params={"releaseId": self.release}
        )
        return crudo if isinstance(crudo, dict) else {"valor": crudo}

    def validar_entidad(self, codigo_o_uri: str) -> dict[str, Any]:
        """Valida un código de la release o una URI de entidad fundacional."""
        valor = str(codigo_o_uri or "").strip()
        if not valor:
            return {"valido": False, "error": "Identificador vacío", "respuesta": None}
        if valor.startswith("http://") or valor.startswith("https://"):
            try:
                crudo = self.obtener_entidad(valor)
            except OmsRecursoNoEncontrado as exc:
                return {
                    "valido": False,
                    "identificador": valor,
                    "error": str(exc),
                    "http_status": 404,
                    "respuesta": None,
                }
            return {
                "valido": True,
                "identificador": valor,
                "http_status": 200,
                "respuesta": crudo,
            }
        resultado = self.validar_codigo_cie11(valor)
        resultado.setdefault("identificador", valor)
        return resultado

    def autocodificar_texto(
        self,
        texto: str,
        *,
        match_threshold: float | None = None,
        subtrees_filter: str | None = None,
    ) -> dict[str, Any]:
        """Resuelve texto libre con `GET .../{linearization}/autocode`."""
        search = (texto or "").strip()
        if not search:
            return {
                "codigo": "",
                "titulo": "",
                "match_score": 0.0,
                "match_level": None,
                "respuesta": None,
            }
        clave = (search, match_threshold, subtrees_filter)
        if clave in self._cache_autocode:
            return self._cache_autocode[clave]
        params: dict[str, Any] = {"searchText": search}
        if match_threshold is not None:
            params["matchThreshold"] = match_threshold
        if subtrees_filter:
            params["subtreesFilter"] = subtrees_filter
        crudo = self._request_json("GET", self._url_autocode(), params=params)
        if not isinstance(crudo, dict):
            crudo = {"valor": crudo}
        resultado = {
            "codigo": crudo.get("theCode") or "",
            "titulo": crudo.get("matchingText") or "",
            "match_score": crudo.get("matchScore") or 0.0,
            "match_level": crudo.get("matchLevel"),
            "foundation_uri": crudo.get("foundationURI") or "",
            "linearization_uri": crudo.get("linearizationURI") or "",
            "respuesta": crudo,
        }
        self._cache_autocode[clave] = resultado
        return resultado

    def mapear_cie10(self, codigo_cie10: str) -> dict[str, Any] | None:
        """Busca el cross-walk local CIE-10 → CIE-11 (`MapeoCIE`).

        Prueba el código exacto y variantes del legacy como ``C61.X`` → ``C61``
        o ``I11.0`` → ``I11``. Prioriza equivalencias EXA > PAR > INE.
        """
        from catalogos.models import CIE10, MapeoCIE

        original = (codigo_cie10 or "").strip().upper()
        if not original:
            return None
        if original in self._cache_mapeo:
            return self._cache_mapeo[original]

        variantes: list[str] = []

        def agregar(valor: str) -> None:
            if valor and valor not in variantes:
                variantes.append(valor)

        agregar(original)
        if original.endswith(".X"):
            agregar(original[:-2])
        if original.endswith("X") and len(original) > 3:
            agregar(original[:-1])
        if "." in original:
            agregar(original.split(".", 1)[0])

        prioridad = {"EXA": 0, "PAR": 1, "INE": 2}
        for variante in variantes:
            c10 = CIE10.objects.filter(codigo=variante).first()
            if not c10:
                continue
            mapeos = list(
                MapeoCIE.objects.filter(cie10=c10).select_related("cie11")
            )
            if not mapeos:
                continue
            mapeos.sort(key=lambda m: (prioridad.get(m.tipo, 9), m.cie11.codigo))
            elegido = mapeos[0]
            resultado = {
                "codigo": elegido.cie11.codigo,
                "titulo": elegido.cie11.titulo,
                "tipo": elegido.tipo,
                "codigo_cie10": original,
                "codigo_catalogo_cie10": c10.codigo,
                "candidatos": [
                    {
                        "codigo": m.cie11.codigo,
                        "titulo": m.cie11.titulo,
                        "tipo": m.tipo,
                    }
                    for m in mapeos
                ],
            }
            self._cache_mapeo[original] = resultado
            return resultado
        self._cache_mapeo[original] = None
        return None

    @staticmethod
    def _titulo_local_cie11(codigo: str) -> str:
        from catalogos.models import CIE11

        code = (codigo or "").strip()
        if not code:
            return ""
        return (
            CIE11.objects.filter(codigo=code).values_list("titulo", flat=True).first()
            or ""
        )

    def resolver_morbilidad(
        self,
        *,
        codigo: str = "",
        texto: str = "",
        match_threshold: float | None = UMBRAL_AUTOCODE_POR_DEFECTO,
    ) -> dict[str, Any]:
        """Resuelve un código o texto de morbilidad contra la release activa.

        Orden: sanitiza → si es CIE-11 valida con `codeinfo`; si es CIE-10 busca
        en `MapeoCIE` y valida el equivalente; si no hay código válido (o es
        texto libre) usa `/autocode`. Devuelve siempre un diccionario con
        ``codigo`` (vacío si no se resolvió) y la evidencia de cada paso.
        """
        from codificacion_oms import sanitizador_cie as sc

        crudo = (codigo or "").strip()
        sanitizacion = sc.sanitizar_codigo(crudo) if crudo else None
        clasificacion = sanitizacion.clasificacion if sanitizacion else sc.TEXTO_LIBRE
        resultado: dict[str, Any] = {
            "codigo_crudo": crudo,
            "codigo_sanitizado": sanitizacion.codigo_normalizado if sanitizacion else "",
            "clasificacion_sanitizacion": clasificacion,
            "errores_sanitizacion": list(sanitizacion.errores) if sanitizacion else [],
            "codigo": "",
            "titulo": "",
            "fuente": "",
            "validacion": None,
            "mapeo": None,
            "autocode": None,
            "piezas": list(sanitizacion.piezas) if sanitizacion else [],
            "no_resuelto": None,
        }

        if sanitizacion and clasificacion in (
            sc.CIE11_VALIDO,
            sc.CIE11_CORREGIDO_SINTAXIS,
        ):
            if len(sanitizacion.piezas) > 1:
                # Clúster poscoordinado (`/` y `&`): validar cada pieza contra la
                # release activa y conservar el clúster completo como resultado.
                validaciones = []
                todas_validas = True
                titulos = []
                for pieza in sanitizacion.piezas:
                    v = self.validar_codigo_cie11(pieza["codigo"])
                    validaciones.append(v)
                    if not v.get("valido"):
                        todas_validas = False
                    titulos.append(
                        self._titulo_local_cie11(pieza["codigo"]) or pieza["codigo"]
                    )
                resultado["validacion"] = validaciones
                if todas_validas:
                    resultado["codigo"] = sanitizacion.codigo_normalizado
                    resultado["titulo"] = " + ".join(titulos)
                    resultado["fuente"] = "CODEINFO"
                    return resultado
            else:
                validacion = self.validar_codigo_cie11(sanitizacion.codigo_normalizado)
                resultado["validacion"] = validacion
                if validacion.get("valido"):
                    resultado["codigo"] = (
                        validacion.get("codigo") or sanitizacion.codigo_normalizado
                    )
                    resultado["titulo"] = (
                        self._titulo_local_cie11(resultado["codigo"])
                        or sanitizacion.codigo_normalizado
                    )
                    resultado["fuente"] = "CODEINFO"
                    return resultado
        elif sanitizacion and clasificacion == sc.CIE10_DETECTADO:
            mapeo = self.mapear_cie10(sanitizacion.codigo_normalizado)
            resultado["mapeo"] = mapeo
            if mapeo:
                validacion = self.validar_codigo_cie11(mapeo["codigo"])
                resultado["validacion"] = validacion
                if validacion.get("valido"):
                    resultado["codigo"] = mapeo["codigo"]
                    resultado["titulo"] = (
                        mapeo.get("titulo")
                        or self._titulo_local_cie11(mapeo["codigo"])
                    )
                    resultado["fuente"] = "MAPEO_CIE10"
                    return resultado

        if (texto or "").strip():
            auto = self.autocodificar_texto(texto, match_threshold=match_threshold)
            resultado["autocode"] = auto
            score = float(auto.get("match_score") or 0)
            if auto.get("codigo") and (
                match_threshold is None or score >= float(match_threshold)
            ):
                resultado["codigo"] = auto["codigo"]
                resultado["titulo"] = (
                    auto.get("titulo")
                    or self._titulo_local_cie11(auto["codigo"])
                )
                resultado["fuente"] = "AUTOCODE"
                return resultado

        codigo_norm = (
            (sanitizacion.codigo_normalizado if sanitizacion else "")
            or crudo
            or (texto or "").strip()[:120]
        )
        resultado["no_resuelto"] = {
            "codigo_crudo": crudo,
            "codigo_normalizado": codigo_norm[:120],
            "texto": (texto or "").strip()[:500],
            "errores": resultado["errores_sanitizacion"],
            "clasificacion": clasificacion,
        }
        return resultado
