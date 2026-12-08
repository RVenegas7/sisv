// Reglas EV-25 que la UI necesita para el borrador, la completitud y el cierre.
// Son funciones puras (sin React) para probarlas con vitest: la validación no
// depende de que el backend responda. El CIE del recién nacido NO cuenta aquí:
// es la condición/morbilidad del RN, no una causa de muerte.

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

// Mismo mínimo que ya exige la captura; el cierre solo agrega coherencia.
export const REQUERIDOS_CIERRE = [
  ["registro_numero", "Nº de registro"],
  ["fecha_evento", "Fecha de nacimiento"],
  ["sexo", "Sexo"],
  ["madre_nombres", "Nombres de la madre"],
  ["madre_apellidos", "Apellidos de la madre"],
  ["madre_cedula", "Cédula de la madre"],
  ["madre_edad", "Edad de la madre"],
]

const MAXIMO_GEMELAR = { GEMELAR: 2, TRIPLE: 3, MULTIPLE: 4 }

function numero(valor) {
  if (valor === "" || valor === null || valor === undefined) return null
  const n = Number(valor)
  return Number.isFinite(n) ? n : null
}

function rango(errores, campo, etiqueta, valor, minimo, maximo) {
  const n = numero(valor)
  if (n !== null && (n < minimo || n > maximo)) {
    errores[campo] = `${etiqueta} debe estar entre ${minimo} y ${maximo}.`
  }
}

/**
 * Regla del parto múltiple: UNICO no admite gemelos y GEMELAR/TRIPLE/MULTIPLE
 * los exige. Devuelve el mensaje de error o "" si es coherente.
 */
export function errorPartoMultiple(form = {}) {
  const tipo = String(form.tipo_embarazo || "").trim().toUpperCase()
  const gemelar = numero(form.numero_gemelar)
  if (tipo === "UNICO") {
    if (gemelar !== null && gemelar !== 1) {
      return "Un embarazo único no puede tener número gemelar mayor que 1."
    }
    return ""
  }
  const maximo = MAXIMO_GEMELAR[tipo]
  if (!maximo) return ""
  if (gemelar === null) return "Indique el número gemelar del parto múltiple."
  if (gemelar < 2 || gemelar > maximo) {
    return `El número gemelar debe estar entre 2 y ${maximo} para un embarazo ${tipo.toLowerCase()}.`
  }
  return ""
}

// Validación de cierre: identificación mínima + rangos + fechas + parto múltiple.
// En borrador la UI solo exige los mínimos de siempre y deja pasar lo demás.
export function validarCierreNacimiento(form = {}) {
  const errores = {}
  for (const [campo, etiqueta] of REQUERIDOS_CIERRE) {
    if (!String(form[campo] ?? "").trim()) {
      errores[campo] = `${etiqueta} es obligatorio para cerrar el registro.`
    }
  }
  rango(errores, "peso_gramos", "El peso al nacer", form.peso_gramos, 200, 8000)
  rango(errores, "talla_cm", "La talla", form.talla_cm, 20, 70)
  rango(errores, "edad_gestacional_semanas", "La semana de gestación", form.edad_gestacional_semanas, 20, 44)
  rango(errores, "apgar_1m", "El Apgar de 1 minuto", form.apgar_1m, 0, 10)
  rango(errores, "apgar_5m", "El Apgar de 5 minutos", form.apgar_5m, 0, 10)
  rango(errores, "madre_edad", "La edad de la madre", form.madre_edad, 10, 60)
  rango(errores, "folio", "El folio", form.folio, 1, 1000000000)
  rango(errores, "acta", "El acta", form.acta, 1, 1000000000)

  const parto = errorPartoMultiple(form)
  if (parto) errores.numero_gemelar = parto

  if (form.fecha_evento && form.fecha_registro && form.fecha_registro < form.fecha_evento) {
    errores.fecha_registro = "La fecha de inscripción no puede ser anterior a la fecha de nacimiento."
  }
  if (form.fecha_evento && form.fecha_emision && form.fecha_emision < form.fecha_evento) {
    errores.fecha_emision = "La fecha de emisión no puede ser anterior a la fecha de nacimiento."
  }
  return errores
}

// Mismo indicador de completitud que calcula el backend (5 controles).
export function completitudLocal(form = {}) {
  const checks = {
    identificacion: Boolean(
      form.registro_numero && form.fecha_evento && (form.nino_nombres || form.madre_nombres),
    ),
    nacimiento: Boolean(form.sexo && form.peso_gramos && form.edad_gestacional_semanas),
    madre: Boolean(form.madre_nombres && form.madre_apellidos && form.madre_cedula && form.madre_edad),
    ocurrencia: Boolean(form.sitio_nacimiento && (form.establecimiento || form.estado)),
    certificacion: Boolean(
      (form.certificador_nombres || "").trim() ||
        (form.certificador_cedula || "").trim() ||
        (form.registrador_civil_nombres || "").trim(),
    ),
  }
  const completos = Object.values(checks).filter(Boolean).length
  const total = Object.keys(checks).length
  return { completos, total, porcentaje: Math.round((completos * 100) / total), detalle: checks }
}
