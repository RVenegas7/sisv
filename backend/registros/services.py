import datetime
import logging
from collections import Counter

from django.conf import settings
from django.db import connection

from vigilancia.services import semana_epidemiologica

logger = logging.getLogger(__name__)

# El registro de investigación de muerte materna es `RENGLON_CASOSMM` enlazado a
# `CASOS_MMI` por ID de persona (`HCASOSMMI` → `CASOS_MMI."ID"`, 748 de 748 enlazan).
# El establecimiento sale por `CASOS_MMI."HDOCUMENTO"` → `DOCUMENTO."HORIGEN"`, igual
# que la conciliación neonatal, así que **el MM sí es atribuible a un centro**: las 748
# filas se reparten en 19 establecimientos, todas dentro del árbol Lara.
#
# ⚠ `HCASOSMMI` es el ID de la persona, no un contador: `SUM(HCASOSMMI)` da
# 658.439.440.845. Y la fecha de la muerte está en `CASOS_MMI."FECHAOCURRENCIA"`, no en
# `RENGLON_CASOSMM."PERIODOOCURRENCIA"`, que viene nula en las 749 filas.
SQL_MM_LEGADO = """
    SELECT c."FECHAOCURRENCIA"::date, d."HORIGEN"::bigint, count(DISTINCT r."HCASOSMMI")
    FROM sismai."RENGLON_CASOSMM" r
    JOIN sismai."CASOS_MMI" c ON c."ID" = r."HCASOSMMI"
    JOIN sismai."DOCUMENTO" d ON d."ID" = c."HDOCUMENTO"
    WHERE c."FECHAOCURRENCIA" >= %s AND c."FECHAOCURRENCIA" <= %s
    GROUP BY 1, 2
"""

# Detalle caso a caso de las muertes maternas del registro de investigación, para el
# anexo semanal. `DISTINCT ON (c."ID")` porque `RENGLON_CASOSMM` tiene una fila por
# (persona, causa) y aquí se quiere una por persona: es la misma deduplicación que
# `count(DISTINCT r."HCASOSMMI")` del conteo.
SQL_MM_DETALLE = """
    SELECT DISTINCT ON (c."ID")
           c."ID"::bigint, c."FECHAOCURRENCIA"::date, d."HORIGEN"::bigint,
           c."NACIONALIDAD", c."CEDULA", c."NOMBRE", c."APELLIDO",
           c."EDAD", c."UNIDAD_EDAD", c."HSEXO",
           c."HRESIDENCIA_PAIS", g."DES_REGION", g."NOMBRELARGO"
    FROM sismai."RENGLON_CASOSMM" r
    JOIN sismai."CASOS_MMI" c ON c."ID" = r."HCASOSMMI"
    JOIN sismai."DOCUMENTO" d ON d."ID" = c."HDOCUMENTO"
    LEFT JOIN sismai."ORG_GEOGRAFICA" g ON g."NUM_REGION" = c."HRESIDENCIA"
    WHERE c."FECHAOCURRENCIA" >= %s AND c."FECHAOCURRENCIA" <= %s
    ORDER BY c."ID"
"""

SQL_NOMBRES_ESTABLECIMIENTO = 'SELECT "ID"::bigint, "NOMBRE" FROM sismai."ESTABLECIMIENTO"'


def _resolver_organizaciones():
    """Mapa `nombre normalizado de establecimiento legacy` → `id de organización`.

    Reusa la normalización del ETL (`conciliacion.services.normalizar_centro`), que
    quita tildes, paréntesis y mayúsculas. Normalizar distinto aquí mediría un
    error que la propia función inventaría.
    """
    from conciliacion.services import normalizar_centro
    from seguridad.models import Organizacion

    with connection.cursor() as cur:
        cur.execute(SQL_NOMBRES_ESTABLECIMIENTO)
        nombres = {int(a): (b or "").strip() for a, b in cur.fetchall()}
    org_por_nombre = {
        normalizar_centro(n): i
        for n, i in Organizacion.objects.filter(activo=True).values_list("nombre", "id")
    }
    return {est_id: org_por_nombre.get(normalizar_centro(nombre))
            for est_id, nombre in nombres.items()}


def muerte_materna_por_organizacion(fecha_desde, fecha_hasta, organizaciones=None):
    """Muertes maternas del registro de investigación por organización y semana.

    Devuelve ``{org_id: {semana: cantidad}}`` o ``None`` si la fuente legacy no está
    disponible, para que el tablero caiga al conteo de certificados en vez de mostrar
    un cero que parece "no hubo muertes" cuando en realidad no se pudo leer.

    Los establecimientos legacy que no resuelven a organización propia se agrupan en
    `organizaciones=None` (clave `0`), que es el mismo agregado regional que usa la
    conciliación neonatal: no se pierden, se ven aparte.
    """
    if not fecha_desde or not fecha_hasta:
        return None
    try:
        with connection.cursor() as cur:
            cur.execute(SQL_MM_LEGADO, [fecha_desde, fecha_hasta])
            filas = cur.fetchall()
        org_de_establecimiento = _resolver_organizaciones()
    except Exception:  # noqa: BLE001 - la fuente legacy puede no existir (sqlite, espejo parcial)
        logger.warning("No se pudo leer sismai.RENGLON_CASOSMM: se usa el conteo de certificados.",
                       exc_info=True)
        return None

    if organizaciones is not None:
        organizaciones = set(organizaciones)

    por_org = {}
    for fecha, est_id, cantidad in filas:
        if not fecha or est_id is None:
            continue
        org_id = org_de_establecimiento.get(int(est_id)) or 0
        if organizaciones is not None and org_id not in organizaciones:
            continue
        semana = semana_epidemiologica(fecha)[1]
        por_org.setdefault(org_id, Counter())[semana] += int(cantidad or 0)
    return {org: {int(se): n for se, n in c.items()} for org, c in por_org.items()}


def muerte_materna_por_semana(fecha_desde, fecha_hasta, organizaciones=None):
    """Muertes maternas del registro de investigación, por semana epidemiológica.

    Suma todas las organizaciones. Devuelve `None` si la fuente legacy no está
    disponible (ver `muerte_materna_por_organizacion`).
    """
    por_org = muerte_materna_por_organizacion(fecha_desde, fecha_hasta, organizaciones)
    if por_org is None:
        return None
    total = Counter()
    for por_semana_org in por_org.values():
        total.update(por_semana_org)
    return {int(se): n for se, n in total.items()}


def muerte_materna_detalle(fecha_desde, fecha_hasta, organizaciones=None):
    """Casos de muerte materna del registro de investigación, uno por persona.

    Devuelve una lista de dicts con los campos que pide el anexo (identificación, edad,
    residencia y ocurrencia), ordenada por organización y fecha. ``None`` si la fuente
    legacy no está disponible, igual que `muerte_materna_por_organizacion`, para no
    confundir "no se pudo leer" con "no hubo casos".
    """
    if not fecha_desde or not fecha_hasta:
        return None
    try:
        with connection.cursor() as cur:
            cur.execute(SQL_MM_DETALLE, [fecha_desde, fecha_hasta])
            filas = cur.fetchall()
        org_de_establecimiento = _resolver_organizaciones()
    except Exception:  # noqa: BLE001 - la fuente legacy puede no existir (sqlite, espejo parcial)
        logger.warning("No se pudo leer el detalle de sismai.RENGLON_CASOSMM.", exc_info=True)
        return None

    if organizaciones is not None:
        organizaciones = set(organizaciones)

    detalle = []
    for (cid, fecha, est_id, nacion, cedula, nombres, apellidos, edad,
         unidad, sexo, pais, residencia, ubicacion) in filas:
        org_id = org_de_establecimiento.get(int(est_id)) if est_id is not None else None
        org_id = org_id or 0
        if organizaciones is not None and org_id not in organizaciones:
            continue
        detalle.append({
            "legacy_id": int(cid),
            "organizacion_id": org_id,
            "fecha": fecha.isoformat() if fecha else "",
            "nacionalidad": (nacion or "").strip(),
            "cedula": (cedula or "").strip(),
            "nombres": (nombres or "").strip(),
            "apellidos": (apellidos or "").strip(),
            "edad": int(edad) if edad not in (None, "") else None,
            # La unidad del registro MM no es fiable: 49 de las 749 filas traen
            # D/M/H con edades de 15 a 49 (p. ej. «21 D» para una mujer de 21
            # años), porque el formulario legacy arrastra la unidad de otro
            # campo. Todo caso de RENGLON_CASOSMM es una mujer en edad
            # reproductiva (§21.4), así que se informa siempre en años.
            "unidad_edad": "A",
            "sexo": int(sexo) if sexo not in (None, "") else None,
            "residencia": (residencia or "").strip(),
            "residencia_ubicacion": (ubicacion or "").strip(),
            "residencia_pais": int(pais) if pais not in (None, "") else None,
        })
    detalle.sort(key=lambda x: (x["organizacion_id"], x["fecha"]))
    return detalle


def dividir_nombre_compuesto(valor):
    """Divide un nombre del legacy en ``(nombres, apellidos)``.

    El legacy guardaba «apellidos + nombres» en un solo campo. Dos formatos:

    - con coma: ``«APELLIDOS, NOMBRES»`` (lo único inequívoco);
    - sin coma: ``«APELLIDOS APELLIDOS NOMBRES NOMBRES»``, que se resuelve por el
      número de palabras (misma heurística que ``registradores.services.dividir_nombre``):
      1 palabra → solo nombre; 2-3 → la primera es el apellido y el resto nombres;
      4 o más → las dos primeras son apellidos y el resto nombres.

    Es una heurística para datos capturados así, no una regla del certificado: por eso
    el comando que la usa solo rellena **campos vacíos** y deja corregirlos a mano.
    """
    texto = (valor or "").strip()
    if not texto:
        return "", ""
    if "," in texto:
        apellidos, _, nombres = texto.partition(",")
        return nombres.strip(), apellidos.strip()
    tokens = texto.split()
    if len(tokens) == 1:
        return tokens[0], ""
    if len(tokens) <= 3:
        return " ".join(tokens[1:]), tokens[0]
    return " ".join(tokens[2:]), " ".join(tokens[:2])


def siguiente_registro_numero(modelo, prefijo, fecha=None):
    """Siguiente correlativo ``PREFIJO-AAAA-NNNNNN`` para un certificado.

    El número de registro es interno (clave del legacy o correlativo de SISV) y el
    transcriptor ya no lo digita: se asigna al crear el registro. Toma el año de la
    fecha del evento y continúa la serie más alta de ese año.
    """
    anio = getattr(fecha, "year", None) or datetime.date.today().year
    base = f"{prefijo}-{anio}-"
    maximo = 0
    for valor in (
        modelo.objects.filter(registro_numero__startswith=base)
        .values_list("registro_numero", flat=True)
    ):
        cola = str(valor).rsplit("-", 1)[-1]
        if cola.isdigit():
            maximo = max(maximo, int(cola))
    candidato = f"{base}{maximo + 1:06d}"
    while modelo.objects.filter(registro_numero=candidato).exists():
        maximo += 1
        candidato = f"{base}{maximo + 1:06d}"
    return candidato


def version_cie_por_fecha(fecha_evento):
    if fecha_evento is None:
        return "CIE11"
    if isinstance(fecha_evento, str):
        fecha_evento = datetime.date.fromisoformat(fecha_evento)
    return "CIE10" if fecha_evento < settings.FECHA_CORTE_CIE11 else "CIE11"


def validar_seleccion_cie(version, cie10, cie11, fecha_evento):
    errores = {}
    version_esperada = version_cie_por_fecha(fecha_evento)
    if version != version_esperada:
        errores["version_cie"] = f"La fecha del evento exige la versión {version_esperada}."
    if version == "CIE10":
        if not cie10:
            errores["cie10"] = "Código CIE-10 obligatorio para eventos históricos."
        if cie11:
            errores["cie11"] = "No usar CIE-11 en eventos anteriores a la fecha de corte."
    if version == "CIE11":
        if not cie11:
            errores["cie11"] = "Código CIE-11 obligatorio para eventos actuales."
        elif getattr(cie11, "nivel", None) and cie11.requiere_subgrupo and cie11.nivel == 3:
            errores["cie11"] = "Esta categoría CIE-11 exige seleccionar un subgrupo obligatorio."
        if cie10 and version == "CIE11":
            errores["cie10"] = "Use el catálogo CIE-11 para este evento."
    return errores


# Días que representa cada unidad de edad del certificado (las horas van aparte,
# porque se truncan al día antes de comparar contra los cortes del anexo).
DIAS_POR_UNIDAD = {"DIAS": 1, "MESES": 30, "ANIOS": 365}


def dias_de_vida(edad=None, unidad="", fecha_evento=None, fecha_nacimiento=None):
    """Días de vida del fallecido, **prefiriendo la edad declarada en el certificado**.

    El certificado legacy guarda la edad del fallecido en ``EDAD`` + ``TIPOEDAD``
    (``A`` años, ``M`` meses, ``D`` días, ``H`` horas; los recién nacidos se anotan en
    horas). Esa es la fuente primaria porque ``FECHA_N`` a veces viene mal: el
    certificado **4957244** (Jacob Alexander Cantillo Castillo, 20 minutos de vida,
    Hospital Central de Barquisimeto) trae ``FECHA_N = 2025-01-10`` para una muerte del
    ``2026-01-10``, así que derivar la edad solo de las fechas lo convertía en «1 año»
    y lo sacaba de la mortalidad infantil (PENDIENTES.md §44).

    Las fechas quedan como respaldo para los certificados sin edad declarada. Devuelve
    ``None`` cuando no hay ni edad ni fechas utilizables.

    Es la **única** regla de edad de mortalidad infantil: la usan el tablero, el anexo
    semanal, el módulo MM/MI y la conciliación neonatal, para que no haya dos criterios.
    """
    if edad is not None and unidad in ("HORAS", *DIAS_POR_UNIDAD) and edad >= 0:
        if unidad == "HORAS":
            return edad // 24
        return edad * DIAS_POR_UNIDAD[unidad]
    if fecha_evento and fecha_nacimiento:
        dias = (fecha_evento - fecha_nacimiento).days
        return dias if dias >= 0 else None
    return None

def validar_defuncion_ev14(datos, *, para_cerrar=False):
    """Valida coherencia EV-14. En borrador es laxa; al cerrar/envío a codificación es estricta."""
    errores = {}

    def get(campo, default=""):
        if isinstance(datos, dict):
            return datos.get(campo, default)
        return getattr(datos, campo, default)

    fecha_evento = get("fecha_evento", None)
    fecha_nacimiento = get("fecha_nacimiento", None)
    if fecha_evento and fecha_nacimiento and fecha_nacimiento > fecha_evento:
        errores["fecha_nacimiento"] = "La fecha de nacimiento no puede ser posterior a la fecha de defunción."

    sexo = (get("sexo") or "").strip()
    if get("fertil_estaba_embarazada") in ("SI", "NO", "IGNORADO") and sexo and sexo != "F":
        errores["fertil_estaba_embarazada"] = "La sección de edad fértil solo aplica a sexo femenino."

    if para_cerrar:
        for campo, etiqueta in (
            ("registro_numero", "Nº de certificado"),
            ("fecha_evento", "Fecha de defunción"),
            ("fallecido_nombres", "Nombres del fallecido"),
            ("fallecido_apellidos", "Apellidos del fallecido"),
            ("sexo", "Sexo"),
        ):
            if not get(campo):
                errores.setdefault(campo, f"{etiqueta} es obligatorio para cerrar el registro.")
        # Al menos causa Parte I línea a (texto o estructura por línea).
        causa_a = (get("causa_directa") or "").strip()
        causas = get("causas_detalle", None)
        tiene_a = bool(causa_a)
        if not tiene_a and causas:
            for c in causas:
                parte = c.get("parte") if isinstance(c, dict) else getattr(c, "parte", "")
                linea = c.get("linea") if isinstance(c, dict) else getattr(c, "linea", "")
                texto = c.get("texto_medico") if isinstance(c, dict) else getattr(c, "texto_medico", "")
                cluster = c.get("codigo_cluster") if isinstance(c, dict) else getattr(c, "codigo_cluster", "")
                if parte == "I" and str(linea).lower() == "a" and ((texto or "").strip() or (cluster or "").strip()):
                    tiene_a = True
                    break
        if not tiene_a:
            errores.setdefault("causa_directa", "Debe registrar al menos la causa de la Parte I, línea a.")
    return errores


def validar_nacimiento_ev25(datos, *, instancia=None, para_cerrar=False):
    """Valida coherencia del EV-25 sin revalidar el histórico.

    El borrador es laxo; al cerrar se exige la identificación mínima (nunca el CIE:
    el EV-25 no codifica causa de muerte, solo la condición del recién nacido).
    Los rangos y la coherencia de fechas se revisan **solo sobre los campos que
    vienen en la petición**, para que editar un registro legacy no lo rechace por
    valores históricos que no se están tocando.
    """
    errores = {}
    datos = datos if isinstance(datos, dict) else {}

    def get(campo, default=None):
        if campo in datos:
            return datos[campo]
        if instancia is not None:
            return getattr(instancia, campo, default)
        return default

    def entero(campo, etiqueta, minimo, maximo):
        if campo not in datos:
            return None
        valor = datos.get(campo)
        if valor in (None, ""):
            return None
        try:
            numero = int(valor)
        except (TypeError, ValueError):
            errores[campo] = f"{etiqueta} debe ser un número entero."
            return None
        if numero < minimo or numero > maximo:
            errores[campo] = f"{etiqueta} debe estar entre {minimo} y {maximo}."
            return None
        return numero

    entero("peso_gramos", "El peso al nacer", 200, 8000)
    entero("edad_gestacional_semanas", "La semana de gestación", 20, 44)
    entero("apgar_1m", "El Apgar de 1 minuto", 0, 10)
    entero("apgar_5m", "El Apgar de 5 minutos", 0, 10)
    entero("madre_edad", "La edad de la madre", 10, 60)
    entero("folio", "El folio", 1, 10**9)
    entero("acta", "El acta", 1, 10**9)

    if "talla_cm" in datos and datos.get("talla_cm") not in (None, ""):
        try:
            talla = float(datos.get("talla_cm"))
        except (TypeError, ValueError):
            errores["talla_cm"] = "La talla debe ser un número."
        else:
            if talla < 20 or talla > 70:
                errores["talla_cm"] = "La talla debe estar entre 20 y 70 cm."

    # Parto múltiple: UNICO no admite gemelos y GEMELAR/TRIPLE/MULTIPLE los exige.
    if "tipo_embarazo" in datos or "numero_gemelar" in datos:
        tipo = (get("tipo_embarazo") or "").strip().upper()
        gemelar = entero("numero_gemelar", "El número gemelar", 1, 4)
        if tipo == "UNICO" and gemelar not in (None, 1):
            errores["numero_gemelar"] = "Un embarazo único no puede tener número gemelar mayor que 1."
        elif tipo in ("GEMELAR", "TRIPLE", "MULTIPLE"):
            if gemelar is None:
                errores.setdefault("numero_gemelar", "Indique el número gemelar del parto múltiple.")
            else:
                maximo = {"GEMELAR": 2, "TRIPLE": 3, "MULTIPLE": 4}[tipo]
                if gemelar < 2 or gemelar > maximo:
                    errores["numero_gemelar"] = (
                        f"El número gemelar debe estar entre 2 y {maximo} para un embarazo {tipo.lower()}."
                    )

    fecha_evento = get("fecha_evento")
    if "fecha_evento" in datos and fecha_evento:
        if fecha_evento > datetime.date.today():
            errores["fecha_evento"] = "La fecha de nacimiento no puede ser futura."
    for campo, etiqueta in (("fecha_registro", "La fecha de inscripción"), ("fecha_emision", "La fecha de emisión")):
        if campo in datos and datos.get(campo) and fecha_evento and datos.get(campo) < fecha_evento:
            errores[campo] = f"{etiqueta} no puede ser anterior a la fecha de nacimiento."

    if para_cerrar:
        for campo, etiqueta in (
            ("registro_numero", "Nº de registro"),
            ("fecha_evento", "Fecha de nacimiento"),
            ("sexo", "Sexo"),
            ("madre_nombres", "Nombres de la madre"),
            ("madre_apellidos", "Apellidos de la madre"),
            ("madre_cedula", "Cédula de la madre"),
            ("madre_edad", "Edad de la madre"),
        ):
            if not get(campo):
                errores.setdefault(campo, f"{etiqueta} es obligatorio para cerrar el registro.")
    return errores


def confirmar_causa_defuncion(defuncion, *, version, codigo_input, usuario=None,
                              parte="I", linea="a", orden_en_linea=1, texto_medico="",
                              origen="MANUAL"):
    """Confirma la causa básica de una defunción (transaccional, sin pérdida de cluster)."""
    from django.db import transaction

    from registros.codificacion import cie_por_codigo, normalizar_cluster_cie
    from registros.models import DefuncionCausa

    version = (version or defuncion.version_cie or "CIE11").strip().upper()
    codigo_input = (codigo_input or "").strip()
    cie_obj = cie_por_codigo(version, codigo_input)
    if cie_obj is None:
        raise ValueError(f"Código {version} no encontrado en el catálogo: {codigo_input}")

    nuevo_cie10 = cie_obj if version == "CIE10" else None
    nuevo_cie11 = cie_obj if version == "CIE11" else None
    errores = validar_seleccion_cie(version, nuevo_cie10, nuevo_cie11, defuncion.fecha_evento)
    if errores:
        raise ValueError("; ".join(errores.values()))

    cluster = normalizar_cluster_cie(codigo_input) or (codigo_input[:120] if codigo_input else "")
    # Si el normalizador lo redujo por completo pero el código es simple, conservar.
    if not cluster:
        cluster = codigo_input[:120]

    with transaction.atomic():
        DefuncionCausa.objects.filter(defuncion=defuncion, es_causa_basica=True).exclude(
            parte=parte, linea=linea, orden_en_linea=orden_en_linea,
        ).update(es_causa_basica=False)

        causa, _ = DefuncionCausa.objects.update_or_create(
            defuncion=defuncion, parte=parte, linea=linea, orden_en_linea=orden_en_linea,
            defaults={
                "texto_medico": texto_medico or (defuncion.causa_directa or ""),
                "sistema_cie": version,
                "cie10_tallo": nuevo_cie10,
                "cie11_tallo": nuevo_cie11,
                "codigo_cluster": cluster[:120],
                "es_causa_basica": True,
                "origen_dato": origen,
            },
        )

        defuncion.version_cie = version
        defuncion.cie10 = nuevo_cie10
        defuncion.cie11 = nuevo_cie11
        defuncion.causa_basica_cluster = cluster[:120]
        defuncion.causa_basica_linea = causa
        defuncion.estado_registro = "CODIFICADO"
        defuncion.confirmar_codificacion(usuario)
        defuncion.save()
    return causa
