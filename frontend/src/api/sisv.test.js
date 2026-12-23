import { beforeEach, describe, expect, it, vi } from "vitest"

import {
  actualizarNoResueltoOMS,
  exportarProductividad, exportarReportes, iniciarSesion, listarNacimientos, listarNoResueltosOMS,
  listarResultadosOMS, productividad, reprocesarResultadoOMS, resumenAuditoriaOMS,
  sesionActual,
} from "./sisv"

const { apiMock, setCsrfMock } = vi.hoisted(() => ({
  apiMock: {},
  setCsrfMock: vi.fn(),
}))
vi.mock("./axios", () => {
  const crearCliente = (overrides) => {
    const cliente = {
      get: vi.fn(),
      post: vi.fn(),
      put: vi.fn(),
      patch: vi.fn(),
      delete: vi.fn(),
      ...overrides,
    }
    cliente.get.mockResolvedValue({ data: { data: [], count: 0, pagination: {} } })
    return cliente
  }
  apiMock.cliente = crearCliente()
  return { default: apiMock.cliente, setCsrf: setCsrfMock }
})

beforeEach(() => {
  apiMock.cliente.get.mockResolvedValue({ data: { data: [], count: 0, pagination: {} } })
  for (const m of ["post", "put", "patch", "delete"]) {
    apiMock.cliente[m].mockClear()
    apiMock.cliente[m].mockResolvedValue({ data: { data: {} } })
  }
})

describe("iniciarSesion", () => {
  it("envía credenciales y guarda el token CSRF", async () => {
    apiMock.cliente.get.mockImplementation((url) => {
      if (url === "/auth/csrf/") return Promise.resolve({ data: { data: { csrf: "tok-123" } } })
      return Promise.resolve({ data: { data: { ok: 1 } } })
    })
    apiMock.cliente.post.mockResolvedValue({ data: { data: { username: "admin" } } })
    const usuario = await iniciarSesion("admin", "secreta")
    expect(apiMock.cliente.post).toHaveBeenCalledWith("/auth/login/", { username: "admin", password: "secreta" })
    expect(usuario.username).toBe("admin")
    expect(setCsrfMock).toHaveBeenCalledWith("tok-123")
  })
})

describe("sesionActual y listados", () => {
  it("sesionActual devuelve el perfil", async () => {
    apiMock.cliente.get.mockResolvedValue({ data: { data: { username: "admin", rol: "DIRECTOR" } } })
    const perfil = await sesionActual()
    expect(apiMock.cliente.get).toHaveBeenCalledWith("/auth/me/")
    expect(perfil.rol).toBe("DIRECTOR")
  })

  it("listarNacimientos expone items, count y pagination", async () => {
    apiMock.cliente.get.mockResolvedValue({
      data: { data: [{ id: 1 }], count: 7, pagination: { pagina: 1, total: 7 } },
    })
    const resultado = await listarNacimientos({ anio: 2026 })
    expect(apiMock.cliente.get).toHaveBeenCalledWith("/registros/nacimientos/", { params: { anio: 2026 } })
    expect(resultado).toEqual({ items: [{ id: 1 }], count: 7, pagination: { pagina: 1, total: 7 } })
  })
})

describe("exportaciones", () => {
  it("exportarReportes solicita blob", async () => {
    await exportarReportes({ modulo: "nacimientos" })
    expect(apiMock.cliente.get).toHaveBeenCalledWith("/registros/reportes/exportar/", {
      params: { modulo: "nacimientos" },
      responseType: "blob",
      timeout: 120000,
    })
  })

  it("productividad pide el reporte con sus filtros", async () => {
    apiMock.cliente.get.mockResolvedValue({ data: { data: { filas: [], total: {} } } })
    const datos = await productividad({ desde: "2026-01-01", hasta: "2026-12-31", agrupar: "mes" })
    expect(apiMock.cliente.get).toHaveBeenCalledWith("/registros/productividad/", {
      params: { desde: "2026-01-01", hasta: "2026-12-31", agrupar: "mes" },
    })
    expect(datos).toEqual({ filas: [], total: {} })
  })

  it("exportarProductividad pide CSV como blob", async () => {
    await exportarProductividad({ modulo: "nacimientos" })
    expect(apiMock.cliente.get).toHaveBeenCalledWith("/registros/productividad/", {
      params: { modulo: "nacimientos", formato: "csv" },
      responseType: "blob",
      timeout: 120000,
    })
  })
})

describe("auditoría OMS (Fase 4)", () => {
  it("resumenAuditoriaOMS devuelve los KPIs", async () => {
    apiMock.cliente.get.mockResolvedValue({ data: { data: { total_procesados: 200 } } })
    const datos = await resumenAuditoriaOMS()
    expect(apiMock.cliente.get).toHaveBeenCalledWith("/codificacion-oms/resumen/")
    expect(datos.total_procesados).toBe(200)
  })

  it("listarResultadosOMS envía filtros y expone paginación", async () => {
    apiMock.cliente.get.mockResolvedValue({
      data: { data: [{ id: 9 }], count: 1, pagination: { pagina: 1, paginas: 1 } },
    })
    const r = await listarResultadosOMS({ estado_validacion: "DISCREPANCIA", q: "CA40" })
    expect(apiMock.cliente.get).toHaveBeenCalledWith("/codificacion-oms/resultados/", {
      params: { estado_validacion: "DISCREPANCIA", q: "CA40" },
    })
    expect(r).toEqual({ items: [{ id: 9 }], count: 1, pagination: { pagina: 1, paginas: 1 } })
  })

  it("reprocesarResultadoOMS hace POST al endpoint individual", async () => {
    apiMock.cliente.post.mockResolvedValue({ data: { data: { resultado: { id: 10 } } } })
    const r = await reprocesarResultadoOMS(9, { codigo: "BA41.Z" })
    expect(apiMock.cliente.post).toHaveBeenCalledWith(
      "/codificacion-oms/resultados/9/reprocesar/",
      { codigo: "BA41.Z" },
    )
    expect(r.resultado.id).toBe(10)
  })

  it("listarNoResueltosOMS y actualizarNoResueltoOMS usan su ruta", async () => {
    apiMock.cliente.get.mockResolvedValue({ data: { data: [], count: 0, pagination: {} } })
    await listarNoResueltosOMS({ estado: "PENDIENTE" })
    expect(apiMock.cliente.get).toHaveBeenCalledWith("/codificacion-oms/no-resueltos/", {
      params: { estado: "PENDIENTE" },
    })
    apiMock.cliente.patch.mockResolvedValue({ data: { data: { id: 3, estado: "CORREGIDO" } } })
    const r = await actualizarNoResueltoOMS(3, { sugerencia_correccion: "MH16.0" })
    expect(apiMock.cliente.patch).toHaveBeenCalledWith(
      "/codificacion-oms/no-resueltos/3/",
      { sugerencia_correccion: "MH16.0" },
    )
    expect(r.estado).toBe("CORREGIDO")
  })
})