import { describe, expect, it } from "vitest"

import {
  claseEstado,
  completitudLocal,
  errorPartoMultiple,
  etiquetaEstado,
  validarCierreNacimiento,
} from "./nacimiento"

const formBase = {
  registro_numero: "NC-2026-0001",
  fecha_evento: "2026-03-01",
  sexo: "F",
  madre_nombres: "Ana",
  madre_apellidos: "Pérez",
  madre_cedula: "V-12345678",
  madre_edad: 28,
}

describe("estado del registro EV-25", () => {
  it("rotula los cuatro estados y devuelve Borrador por defecto", () => {
    expect(etiquetaEstado("CODIFICADO")).toBe("Codificado")
    expect(etiquetaEstado("EN_CODIFICACION")).toBe("En codificación")
    expect(etiquetaEstado("")).toBe("Borrador")
    expect(claseEstado("COMPLETO")).toBe("estado-completo")
    expect(claseEstado(undefined)).toBe("estado-borrador")
  })
})

describe("cierre del EV-25", () => {
  it("exige la identificación mínima y nunca el CIE", () => {
    const errores = validarCierreNacimiento({
      ...formBase,
      madre_cedula: "",
      peso_gramos: "",
      cie10: null,
      cie11: null,
    })
    expect(errores.madre_cedula).toBeTruthy()
    expect(errores.cie).toBeUndefined()
  })

  it("acepta el mínimo completo sin CIE", () => {
    expect(validarCierreNacimiento(formBase)).toEqual({})
  })

  it("valida los rangos del recién nacido y de la madre", () => {
    const errores = validarCierreNacimiento({
      ...formBase,
      peso_gramos: 9000,
      talla_cm: 80,
      edad_gestacional_semanas: 60,
      apgar_1m: 12,
      madre_edad: 70,
    })
    expect(errores.peso_gramos).toBeTruthy()
    expect(errores.talla_cm).toBeTruthy()
    expect(errores.edad_gestacional_semanas).toBeTruthy()
    expect(errores.apgar_1m).toBeTruthy()
    expect(errores.madre_edad).toBeTruthy()
  })

  it("no permite fechas anteriores al nacimiento", () => {
    const errores = validarCierreNacimiento({
      ...formBase,
      fecha_registro: "2026-02-01",
      fecha_emision: "2026-01-01",
    })
    expect(errores.fecha_registro).toBeTruthy()
    expect(errores.fecha_emision).toBeTruthy()
  })
})

describe("parto múltiple", () => {
  it("un embarazo único no admite número gemelar mayor que 1", () => {
    expect(errorPartoMultiple({ tipo_embarazo: "UNICO", numero_gemelar: 2 })).toBeTruthy()
    expect(errorPartoMultiple({ tipo_embarazo: "UNICO", numero_gemelar: 1 })).toBe("")
    expect(errorPartoMultiple({ tipo_embarazo: "UNICO", numero_gemelar: "" })).toBe("")
  })

  it("un embarazo gemelar exige número entre 2 y el máximo del tipo", () => {
    expect(errorPartoMultiple({ tipo_embarazo: "GEMELAR", numero_gemelar: "" })).toBeTruthy()
    expect(errorPartoMultiple({ tipo_embarazo: "GEMELAR", numero_gemelar: 3 })).toBeTruthy()
    expect(errorPartoMultiple({ tipo_embarazo: "GEMELAR", numero_gemelar: 2 })).toBe("")
    expect(errorPartoMultiple({ tipo_embarazo: "TRIPLE", numero_gemelar: 3 })).toBe("")
  })

  it("el cierre reporta el error del parto múltiple", () => {
    const errores = validarCierreNacimiento({ ...formBase, tipo_embarazo: "GEMELAR", numero_gemelar: "" })
    expect(errores.numero_gemelar).toBeTruthy()
  })
})

describe("completitud EV-25", () => {
  it("calcula los cinco controles sin contar el CIE", () => {
    const lleno = {
      ...formBase,
      nino_nombres: "Anne",
      peso_gramos: 3200,
      edad_gestacional_semanas: 39,
      sitio_nacimiento: "ESTABLECIMIENTO",
      establecimiento: "Hospital Central",
      certificador_nombres: "Dra. Pérez",
      cie10: null,
      cie11: null,
    }
    expect(completitudLocal(lleno)).toMatchObject({ completos: 5, total: 5, porcentaje: 100 })
    expect(completitudLocal({})).toMatchObject({ completos: 0, total: 5, porcentaje: 0 })
  })

  it("la residencia del padre no es obligatoria para completar", () => {
    const conPadreVacio = {
      ...formBase,
      nino_nombres: "Anne",
      peso_gramos: 3200,
      edad_gestacional_semanas: 39,
      sitio_nacimiento: "DOMICILIO",
      estado: "Lara",
      registrador_civil_nombres: "Luis Rojas",
    }
    expect(completitudLocal(conPadreVacio).completos).toBe(5)
  })
})
