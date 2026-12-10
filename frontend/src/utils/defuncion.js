// Reglas EV-14 que la UI necesita para el borrador, la completitud y el cierre.
// Son funciones puras (sin React) para poder probarlas con vitest y para que la
// validación del formulario no dependa de que el backend responda.

export const LINEAS_I = ["a", "b", "c", "d"]
export const LINEAS_II = ["1", "2", "3", "4"]

export const ESTADOS_REGISTRO = [
  ["BORRADOR", "Borrador"],
  ["COMPLETO", "Completo"],
  ["EN_CODIFICACION", "En codificación"],
  ["CODIFICADO", "Codificado"],
]

export const ESTADOS_CIERRE = ["COMPLETO", "EN_CODIFICACION", "CODIFICADO"]

const ETIQUETA_ESTADO = Object.fromEntries(ESTADOS_REGISTRO)

export function etiquetaEstado(estado) {
  return ETIQUETA_ESTADO[estado] || "Borrador"
}

export function claseEstado(estado) {
  return `estado-${(estado || "BORRADOR").toLowerCase()}`
}

// La sección V (muerte violenta) solo aplica cuando la manera de morir no es
// "enfermedad": son los mismos valores que el modelo del backend.
export const MANERAS_VIOLENTAS = [
  "ACCIDENTE",
  "AGRESION",
  "AUTOINFLIGIDA",
  "NO_DETERMINADA",
  "ESTUDIO_FORENSE",
]

const DIAS_POR_UNIDAD = { DIAS: 1, MESES: 30, ANIOS: 365 }

function numero(valor) {
  if (valor === "" || valor === null || valor === undefined) return null
  const n = Number(valor)
  return Number.isFinite(n) ? n : null
}

export function lineasVacias() {
  const fila = (parte, linea) => ({
    parte,
    linea,
    orden_en_linea: 1,
    texto_medico: "",
    codigo_cluster: "",
    sistema_cie: "",
  })
  return [...LINEAS_I.map((l) => fila("I", l)), ...LINEAS_II.map((l) => fila("II", l))]
}

// Carga las líneas guardadas sobre la plantilla fija a/b/c/d y 1/2/3/4, para que
// el formulario siempre tenga las ocho filas del EV-14 aunque falten en la data.
// Si el certificado solo tiene los textos planos (legacy), se vuelcan ahí para que
// se puedan editar sin perderlos.
export function lineasDesdeRegistro(registro) {
  const lineas = lineasVacias()
  const guardadas = registro?.causas_detalle || []
  for (const guardada of guardadas) {
    const parte = String(guardada.parte || "").toUpperCase()
    const linea = String(guardada.linea || "").toLowerCase()
    const destino = lineas.find(
      (l) => l.parte === parte && l.linea === linea && l.orden_en_linea === (guardada.orden_en_linea || 1),
    )
    if (!destino) continue
    destino.id = guardada.id
    destino.texto_medico = guardada.texto_medico || ""
    destino.codigo_cluster = guardada.codigo_cluster || ""
    destino.sistema_cie = guardada.sistema_cie || ""
    destino.es_causa_basica = Boolean(guardada.es_causa_basica)
    destino.origen_dato = guardada.origen_dato || ""
  }
  const sinContenido = (parte, cadenas) =>
    cadenas.every((linea) => !lineaTieneContenido(lineas.find((l) => l.parte === parte && l.linea === linea)))
  const volcar = (parte, linea, valor) => {
    const destino = lineas.find((l) => l.parte === parte && l.linea === linea)
    if (destino && !lineaTieneContenido(destino)) destino.texto_medico = valor || ""
  }
  if (registro?.causa_directa && sinContenido("I", ["a"])) volcar("I", "a", registro.causa_directa)
  if (registro?.causa_antecedentes && sinContenido("I", ["b", "c", "d"])) volcar("I", "b", registro.causa_antecedentes)
  if (registro?.otros_estados_patologicos && sinContenido("II", LINEAS_II)) {
    volcar("II", "1", registro.otros_estados_patologicos)
  }
  return lineas
}

export function lineaTieneContenido(linea) {
  return Boolean((linea.texto_medico || "").trim() || (linea.codigo_cluster || "").trim())
}

export function lineasConContenido(lineas = []) {
  return lineas.filter(lineaTieneContenido)
}

// La cabecera plana (compatibilidad) se deriva de las líneas: la «causa directa»
// es la I-a y los antecedentes son b/c/d. Si la línea está vacía se conserva lo
// que ya tenía el certificado: nunca se borra un texto legacy por no tener filas.
export function sincronizarPlanos(lineas = [], form = {}) {
  const texto = (parte, linea) =>
    (lineas.find((l) => l.parte === parte && l.linea === linea)?.texto_medico || "").trim()
  const parteI = LINEAS_I.filter((l) => l !== "a").map((l) => texto("I", l)).filter(Boolean)
  const parteII = LINEAS_II.map((l) => texto("II", l)).filter(Boolean)
  return {
    causa_directa: texto("I", "a") || form.causa_directa || "",
    causa_antecedentes: parteI.join(" · ") || form.causa_antecedentes || "",
    otros_estados_patologicos: parteII.join(" · ") || form.otros_estados_patologicos || "",
  }
}

export function payloadLineas(lineas = []) {
  return lineasConContenido(lineas).map((l) => ({
    parte: l.parte,
    linea: l.linea,
    orden_en_linea: l.orden_en_linea || 1,
    texto_medico: l.texto_medico || "",
    codigo_cluster: l.codigo_cluster || "",
    ...(l.sistema_cie ? { sistema_cie: l.sistema_cie } : {}),
    origen_dato: "MANUAL",
  }))
}

// Días de vida: manda la edad declarada; las fechas son el respaldo (§44).
export function diasDeVida(form = {}) {
  const edad = numero(form.edad)
  if (edad !== null && !form.edad_ignorada) {
    const unidad = form.edad_unidad || "ANIOS"
    return edad * (DIAS_POR_UNIDAD[unidad] || 365)
  }
  const nacimiento = form.fecha_nacimiento
  const evento = form.fecha_evento
  if (!nacimiento || !evento) return null
  const n = new Date(`${nacimiento}T00:00:00`)
  const e = new Date(`${evento}T00:00:00`)
  if (Number.isNaN(n.getTime()) || Number.isNaN(e.getTime())) return null
  return Math.round((e - n) / 86400000)
}

export function esMenorDeUnAnio(form = {}) {
  const dias = diasDeVida(form)
  return dias !== null && dias < 365
}

export function seccionesVisibles(form = {}) {
  const dias = diasDeVida(form)
  const femenina = form.sexo === "F"
  const edadAnios = dias === null ? null : dias / 365
  return {
    // Si la edad es desconocida se deja habilitado: no se bloquea la captura.
    menores: form.es_muerte_fetal || dias === null || dias < 365,
    madre: femenina,
    fertil: femenina && (edadAnios === null || (edadAnios >= 10 && edadAnios < 50)),
    violenta: MANERAS_VIOLENTAS.includes(form.manera_de_morir),
  }
}

export const REQUERIDOS_CIERRE = [
  ["numero_certificado", "Nº de la planilla impresa"],
  ["fecha_evento", "Fecha de defunción"],
  ["fallecido_nombres", "Nombres del fallecido"],
  ["fallecido_apellidos", "Apellidos del fallecido"],
  ["sexo", "Sexo"],
]

// Validación de cierre EV-14 (la del borrador es solo de campos mínimos).
export function validarCierreDefuncion(form = {}, lineas = []) {
  const errores = {}
  for (const [campo, etiqueta] of REQUERIDOS_CIERRE) {
    if (!String(form[campo] ?? "").trim()) errores[campo] = `${etiqueta} es obligatorio para cerrar el registro.`
  }
  if (form.fecha_nacimiento && form.fecha_evento && form.fecha_nacimiento > form.fecha_evento) {
    errores.fecha_nacimiento = "La fecha de nacimiento no puede ser posterior a la fecha de defunción."
  }
  const causaA = lineas.find((l) => l.parte === "I" && l.linea === "a")
  if (!lineaTieneContenido(causaA || {}) && !String(form.causa_directa || "").trim()) {
    errores.causa_directa = "Debe registrar al menos la causa de la Parte I, línea a."
  }
  const peso = numero(form.peso_nacer_gramos)
  if (peso !== null && (peso < 0 || peso > 7000)) {
    errores.peso_nacer_gramos = "El peso al nacer debe estar entre 0 y 7000 g."
  }
  const semanas = numero(form.edad_gestacional_semanas)
  if (semanas !== null && (semanas < 0 || semanas > 45)) {
    errores.edad_gestacional_semanas = "Las semanas de gestación deben estar entre 0 y 45."
  }
  if (form.sexo && form.sexo !== "F" && ["SI", "NO", "IGNORADO"].includes(form.fertil_estaba_embarazada)) {
    errores.fertil_estaba_embarazada = "La sección de edad fértil solo aplica a sexo femenino."
  }
  return errores
}

// Mismo indicador de completitud que calcula el backend, para pintarlo sin esperar
// la respuesta al guardar el borrador.
export function completitudLocal(form = {}, lineas = []) {
  const causaA = lineas.find((l) => l.parte === "I" && l.linea === "a")
  const checks = {
    identificacion: Boolean(
      (form.numero_certificado || form.registro_numero) && form.fecha_evento && form.fallecido_nombres && form.fallecido_apellidos,
    ),
    fallecido: Boolean(form.sexo && (form.fecha_nacimiento || (form.edad !== "" && form.edad !== undefined && form.edad !== null))),
    ocurrencia: Boolean(form.lugar_defuncion || form.establecimiento || form.estado),
    causa: Boolean((form.causa_directa || "").trim() || lineaTieneContenido(causaA || {})),
    certificador: Boolean((form.certificador_nombres || "").trim() || (form.certificador_cedula || "").trim()),
  }
  const completos = Object.values(checks).filter(Boolean).length
  const total = Object.keys(checks).length
  return { completos, total, porcentaje: Math.round((completos * 100) / total), detalle: checks }
}
