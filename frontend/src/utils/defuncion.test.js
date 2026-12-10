import { describe, expect, it } from "vitest"

import {
  completitudLocal,
  diasDeVida,
  esMenorDeUnAnio,
  lineasDesdeRegistro,
  lineasVacias,
  payloadLineas,
  seccionesVisibles,
  sincronizarPlanos,
  validarCierreDefuncion,
} from "./defuncion"

describe("líneas EV-14", () => {
  it("arma las ocho filas del certificado (Parte I a-d y Parte II 1-4)", () => {
    const lineas = lineasVacias()
    expect(lineas).toHaveLength(8)
    expect(lineas.map((l) => `${l.parte}-${l.linea}`)).toEqual([
      "I-a", "I-b", "I-c", "I-d", "II-1", "II-2", "II-3", "II-4",
    ])
  })

  it("carga las líneas guardadas sobre la plantilla", () => {
    const lineas = lineasDesdeRegistro({
      causas_detalle: [
        { id: 1, parte: "I", linea: "a", orden_en_linea: 1, texto_medico: "Infarto", codigo_cluster: "BA41.Z", es_causa_basica: true },
        { id: 2, parte: "II", linea: "1", orden_en_linea: 1, texto_medico: "Diabetes" },
      ],
    })
    expect(lineas.find((l) => l.parte === "I" && l.linea === "a").codigo_cluster).toBe("BA41.Z")
    expect(lineas.find((l) => l.parte === "II" && l.linea === "1").texto_medico).toBe("Diabetes")
    expect(lineas.find((l) => l.parte === "I" && l.linea === "a").es_causa_basica).toBe(true)
  })

  it("vuelca los textos planos legacy cuando no hay filas", () => {
    const lineas = lineasDesdeRegistro({
      causa_directa: "Hospitalizado",
      causa_antecedentes: "Hipertensión",
      otros_estados_patologicos: "Anemia",
    })
    expect(lineas.find((l) => l.parte === "I" && l.linea === "a").texto_medico).toBe("Hospitalizado")
    expect(lineas.find((l) => l.parte === "I" && l.linea === "b").texto_medico).toBe("Hipertensión")
    expect(lineas.find((l) => l.parte === "II" && l.linea === "1").texto_medico).toBe("Anemia")
  })

  it("sincroniza la cabecera plana desde las líneas", () => {
    const lineas = lineasVacias().map((l) => {
      if (l.parte === "I" && l.linea === "a") return { ...l, texto_medico: "Choque" }
      if (l.parte === "I" && l.linea === "b") return { ...l, texto_medico: "Sepsis" }
      if (l.parte === "II" && l.linea === "2") return { ...l, texto_medico: "Asma" }
      return l
    })
    expect(sincronizarPlanos(lineas)).toEqual({
      causa_directa: "Choque",
      causa_antecedentes: "Sepsis",
      otros_estados_patologicos: "Asma",
    })
  })

  it("no borra el texto legacy de la cabecera si la línea está vacía", () => {
    expect(sincronizarPlanos(lineasVacias(), { causa_directa: "Vieja", causa_antecedentes: "Ante" })).toEqual({
      causa_directa: "Vieja",
      causa_antecedentes: "Ante",
      otros_estados_patologicos: "",
    })
  })

  it("envía solo las líneas con contenido y sin campos vacíos", () => {
    const lineas = lineasVacias()
    lineas[0].texto_medico = "  "
    lineas[1].codigo_cluster = "CA40.0"
    expect(payloadLineas(lineas)).toEqual([
      {
        parte: "I",
        linea: "b",
        orden_en_linea: 1,
        texto_medico: "",
        codigo_cluster: "CA40.0",
        origen_dato: "MANUAL",
      },
    ])
  })
})

describe("edad y secciones condicionales", () => {
  it("la edad declarada manda sobre las fechas", () => {
    expect(
      diasDeVida({ edad: 2, edad_unidad: "DIAS", fecha_nacimiento: "2020-01-01", fecha_evento: "2023-01-01" }),
    ).toBe(2)
  })

  it("usa las fechas cuando no hay edad declarada", () => {
    expect(diasDeVida({ fecha_nacimiento: "2023-01-01", fecha_evento: "2023-01-31" })).toBe(30)
  })

  it("detecta menores de un año y muerte fetal", () => {
    expect(esMenorDeUnAnio({ edad: 11, edad_unidad: "MESES" })).toBe(true)
    expect(esMenorDeUnAnio({ edad: 3, edad_unidad: "ANIOS" })).toBe(false)
    expect(seccionesVisibles({ edad: 3, edad_unidad: "ANIOS" }).menores).toBe(false)
    expect(seccionesVisibles({ edad: 3, edad_unidad: "ANIOS", es_muerte_fetal: true }).menores).toBe(true)
  })

  it("la sección de edad fértil solo aplica a mujeres de 10 a 49 años", () => {
    expect(seccionesVisibles({ sexo: "F", edad: 30, edad_unidad: "ANIOS" }).fertil).toBe(true)
    expect(seccionesVisibles({ sexo: "F", edad: 8, edad_unidad: "ANIOS" }).fertil).toBe(false)
    expect(seccionesVisibles({ sexo: "F", edad: 55, edad_unidad: "ANIOS" }).fertil).toBe(false)
    expect(seccionesVisibles({ sexo: "M", edad: 30, edad_unidad: "ANIOS" }).fertil).toBe(false)
  })

  it("habilita la muerte violenta solo para maneras no naturales", () => {
    expect(seccionesVisibles({ manera_de_morir: "ENFERMEDAD" }).violenta).toBe(false)
    expect(seccionesVisibles({ manera_de_morir: "ACCIDENTE" }).violenta).toBe(true)
    expect(seccionesVisibles({ manera_de_morir: "AGRESION" }).violenta).toBe(true)
  })
})

describe("validación de cierre y completitud", () => {
  const formBase = {
    registro_numero: "DEF-2026-000001",
    numero_certificado: "5143453",
    fecha_evento: "2023-06-01",
    fallecido_nombres: "Pedro",
    fallecido_apellidos: "Gómez",
    sexo: "M",
  }

  it("exige los campos mínimos al cerrar", () => {
    // El Nº correlativo lo asigna el backend: al cerrar se pide la planilla impresa.
    const errores = validarCierreDefuncion(
      { ...formBase, registro_numero: "", numero_certificado: "" },
      lineasVacias(),
    )
    expect(errores.numero_certificado).toMatch(/obligatorio/i)
    expect(errores.registro_numero).toBeUndefined()
  })

  it("exige la causa de la Parte I línea a (texto o clúster)", () => {
    expect(validarCierreDefuncion(formBase, lineasVacias()).causa_directa).toMatch(/Parte I/)
    const lineas = lineasVacias()
    lineas.find((l) => l.parte === "I" && l.linea === "a").codigo_cluster = "5A11/BA41.Z"
    expect(validarCierreDefuncion(formBase, lineas).causa_directa).toBeUndefined()
  })

  it("valida rangos clínicos y coherencia de fechas", () => {
    const lineas = lineasVacias()
    lineas[0].texto_medico = "Choque"
    const errores = validarCierreDefuncion(
      { ...formBase, peso_nacer_gramos: 9000, edad_gestacional_semanas: 60, fecha_nacimiento: "2024-01-01" },
      lineas,
    )
    expect(errores.peso_nacer_gramos).toBeTruthy()
    expect(errores.edad_gestacional_semanas).toBeTruthy()
    expect(errores.fecha_nacimiento).toBeTruthy()
  })

  it("no permite edad fértil en sexo no femenino", () => {
    const lineas = lineasVacias()
    lineas[0].texto_medico = "Choque"
    const errores = validarCierreDefuncion({ ...formBase, fertil_estaba_embarazada: "SI" }, lineas)
    expect(errores.fertil_estaba_embarazada).toBeTruthy()
  })

  it("calcula la completitud igual que el backend (5 controles)", () => {
    const lleno = {
      ...formBase,
      fecha_nacimiento: "1980-01-01",
      establecimiento: "Hospital Central",
      certificador_nombres: "Dra. Pérez",
    }
    const lineas = lineasVacias()
    lineas[0].texto_medico = "Choque"
    expect(completitudLocal(lleno, lineas)).toMatchObject({ completos: 5, total: 5, porcentaje: 100 })
    expect(completitudLocal({}, lineasVacias())).toMatchObject({ completos: 0, total: 5, porcentaje: 0 })
  })
})
