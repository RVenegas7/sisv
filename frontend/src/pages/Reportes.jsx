import { useEffect, useState } from "react"
import {
  exportarReporteSemanalMMI,
  exportarReportes,
  obtenerReporteComparativo,
  obtenerReporteSemanalMMI,
  obtenerReportes,
  obtenerResidentesOtrosEstados,
} from "../api/sisv"
import { Boton, Campo, Input, Select } from "../components/ui"

const MODULOS = [
  ["", "Todos los módulos"],
  ["nacimientos", "Nacimientos"],
  ["defunciones", "Defunciones"],
  ["fichas", "Fichas de vigilancia"],
  ["consolidados", "Consolidados semanales (ENO)"],
]
const MODULO_LABEL = { nacimientos: "Nacimientos", defunciones: "Defunciones", fichas: "Vigilancia" }
const TIPO_ENO = { MORBILIDAD: "Morbilidad (EPI-12)", MORTALIDAD: "Mortalidad (EPI-14)" }
const ESTADO_ENO = { BORRADOR: "Borrador", ENVIADO: "Enviado", CERRADO: "Cerrado" }
const ORIGEN_ENO = { PROPIO: "Propio", CONSOLIDADO_SUPERIOR: "Consolidado de superiores" }
// El anexo rotula la edad con la unidad del certificado: H=horas, D=días, M=meses,
// A=años. Los neonatos suelen venir en horas («0 H», «1 H»), no en años.
const UNIDAD_EDAD = { H: "horas", D: "días", M: "meses", A: "años" }
const edadTexto = (d) =>
  d.edad === null || d.edad === undefined || d.edad === ""
    ? "—"
    : `${d.edad} ${UNIDAD_EDAD[d.unidad_edad] || d.unidad_edad || ""}`.trim()

export default function Reportes() {
  const [filtros, setFiltros] = useState({ modulo: "", desde: "", hasta: "", estado: "" })
  const [datos, setDatos] = useState(null)
  const [cargando, setCargando] = useState(false)
  const [aviso, setAviso] = useState("")
  const [anios, setAnios] = useState({ anio1: "", anio2: "" })
  const [comparativo, setComparativo] = useState(null)
  const [cargandoComparativo, setCargandoComparativo] = useState(false)
  const [verResidentes, setVerResidentes] = useState(false)
  const [datosResidentes, setDatosResidentes] = useState(null)
  const [cargandoResidentes, setCargandoResidentes] = useState(false)
  const [semanaFiltros, setSemanaFiltros] = useState({ anio: new Date().getFullYear(), semana: "" })
  const [semanal, setSemanal] = useState(null)
  const [cargandoSemanal, setCargandoSemanal] = useState(false)

  async function correrSemanal() {
    setCargandoSemanal(true)
    setAviso("")
    try {
      const d = await obtenerReporteSemanalMMI(semanaFiltros)
      setSemanal(d)
    } catch (e) {
      setAviso(e.message)
      setSemanal(null)
    } finally {
      setCargandoSemanal(false)
    }
  }

  async function exportarSemanal() {
    try {
      const blob = await exportarReporteSemanalMMI(semanaFiltros)
      const url = URL.createObjectURL(blob)
      const enlace = document.createElement("a")
      enlace.href = url
      enlace.download = `anexo_mmi_${semanaFiltros.anio}_${semanaFiltros.semana}.csv`
      enlace.click()
      URL.revokeObjectURL(url)
    } catch {
      setAviso("No se pudo exportar el anexo semanal.")
    }
  }

  async function cargarResidentes(mostrar) {
    setVerResidentes(mostrar)
    if (!mostrar) {
      setDatosResidentes(null)
      return
    }
    setCargandoResidentes(true)
    try {
      const params = Object.fromEntries(
        Object.entries(filtros).filter(([k, v]) => v && (k === "desde" || k === "hasta")),
      )
      const d = await obtenerResidentesOtrosEstados(params)
      setDatosResidentes(d)
    } catch {
      setDatosResidentes(null)
    } finally {
      setCargandoResidentes(false)
    }
  }

  async function correr() {
    setCargando(true)
    try {
      const params = Object.fromEntries(Object.entries(filtros).filter(([, v]) => v))
      const d = await obtenerReportes(params)
      setDatos(d)
    } catch {
      setDatos(null)
    } finally {
      setCargando(false)
    }
  }

  async function exportarCsv() {
    try {
      const params = Object.fromEntries(Object.entries(filtros).filter(([, v]) => v))
      const blob = await exportarReportes(params)
      const url = URL.createObjectURL(blob)
      const enlace = document.createElement("a")
      enlace.href = url
      enlace.download = `reporte_sisv_${new Date().toISOString().slice(0, 10)}.csv`
      enlace.click()
      URL.revokeObjectURL(url)
    } catch {
      setAviso("No se pudo exportar el reporte.")
    }
  }

  useEffect(() => {
    correr()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  const anioActual = new Date().getFullYear()
  const anosComparativos = Array.from({ length: 12 }, (_, i) => anioActual - 8 + i)

  async function correrComparativo() {
    setCargandoComparativo(true)
    try {
      const a1 = Number(anios.anio1) || anioActual
      const a2 = Number(anios.anio2) || anioActual - 1
      const d = await obtenerReporteComparativo({ anio1: a1, anio2: a2 })
      setComparativo(d)
    } catch (e) {
      setAviso(e.message)
      setComparativo(null)
    } finally {
      setCargandoComparativo(false)
    }
  }

  const tieneDatos =
    datos &&
    (Object.keys(datos.totales).length > 0 ||
      (datos.consolidados_semanales && Object.keys(datos.consolidados_semanales).length > 0))

  return (
    <div className="pagina">
      <header className="cabecera-pagina">
        <h1>Reportes</h1>
        <p>Consulte y exporte los registros del sistema según módulo, rango de fechas o estado.</p>
      </header>

      <form
        className="filtros"
        onSubmit={(e) => {
          e.preventDefault()
          correr()
        }}
      >
        <Campo label="Módulo">
          <Select opciones={MODULOS} value={filtros.modulo} onChange={(e) => setFiltros({ ...filtros, modulo: e.target.value })} />
        </Campo>
        <Campo label="Desde">
          <Input type="date" value={filtros.desde} onChange={(e) => setFiltros({ ...filtros, desde: e.target.value })} />
        </Campo>
        <Campo label="Hasta">
          <Input type="date" value={filtros.hasta} onChange={(e) => setFiltros({ ...filtros, hasta: e.target.value })} />
        </Campo>
        <Campo label="Estado">
          <Input value={filtros.estado} placeholder="Ej. Táchira" onChange={(e) => setFiltros({ ...filtros, estado: e.target.value })} />
        </Campo>
        <div className="filtro-action">
          <Boton>Cargar reporte</Boton>
          <button type="button" className="boton" onClick={exportarCsv}>
            Exportar CSV
          </button>
          <label className="chk-residentes">
            <input
              type="checkbox"
              checked={verResidentes}
              onChange={(e) => cargarResidentes(e.target.checked)}
            />
            Residentes de otros estados (evento en Lara)
          </label>
        </div>
      </form>

      {aviso && <div className="aviso aviso-error">{aviso}</div>}

      {cargando && <div className="aviso aviso-info">Generando reporte…</div>}

      {datos && !cargando && !tieneDatos && (
        <div className="aviso aviso-info">Sin registros para los criterios seleccionados.</div>
      )}

      {datos && tieneDatos && (
        <>
          <section className="lista">
            <h2>Totales por módulo</h2>
            <table>
              <thead>
                <tr>
                  <th>Módulo</th>
                  <th>Registros</th>
                </tr>
              </thead>
              <tbody>
                {Object.entries(datos.totales).map(([m, n]) => (
                  <tr key={m}>
                    <td>{MODULO_LABEL[m]}</td>
                    <td>{n}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </section>

          <section className="lista">
            <h2>Registros por estado (centro/evento)</h2>
            {Object.entries(datos.por_estado).map(([m, estados]) => (
              <details key={m} open>
                <summary>{MODULO_LABEL[m]}</summary>
                <table>
                  <thead>
                    <tr>
                      <th>Estado</th>
                      <th>Cantidad</th>
                    </tr>
                  </thead>
                  <tbody>
                    {Object.entries(estados).map(([e, n]) => (
                      <tr key={e}>
                        <td>{e}</td>
                        <td>{n}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </details>
            ))}
          </section>

          {verResidentes && (
            <section className="lista">
              <h2>Nacidos/fallecidos en {datosResidentes?.estado_evento || "el estado"} con residencia en otro estado</h2>
              {cargandoResidentes && <div className="aviso aviso-info">Generando…</div>}
              {datosResidentes &&
                ["nacimientos", "defunciones"].map((m) => (
                  <details key={m} open>
                    <summary>{MODULO_LABEL[m]}</summary>
                    {Object.keys(datosResidentes[m]).length === 0 ? (
                      <p className="ayuda">Sin residentes de otros estados con los criterios seleccionados.</p>
                    ) : (
                      <table>
                        <thead>
                          <tr>
                            <th>Estado de residencia</th>
                            <th>Cantidad</th>
                          </tr>
                        </thead>
                        <tbody>
                          {Object.entries(datosResidentes[m]).map(([e, n]) => (
                            <tr key={e}>
                              <td>{e}</td>
                              <td>{n}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    )}
                  </details>
                ))}
            </section>
          )}

          {datos.consolidados_semanales && Object.keys(datos.consolidados_semanales).length > 0 && (
            <section className="lista">
              <h2>Consolidados semanales (ENO)</h2>
              <p className="ayuda">
                Resumen de los consolidados SIS-04/EPI-12 (morbilidad) y EPI-14 (mortalidad) en el alcance.
              </p>
              <table>
                <thead>
                  <tr>
                    <th>Consolidados</th>
                    <th>Casos acumulados</th>
                    <th>Por tipo</th>
                    <th>Por estado</th>
                    <th>Por origen</th>
                  </tr>
                </thead>
                <tbody>
                  <tr>
                    <td>{datos.consolidados_semanales.total}</td>
                    <td>{datos.consolidados_semanales.casos}</td>
                    <td>
                      {Object.entries(datos.consolidados_semanales.por_tipo).map(([t, n]) => (
                        <div key={t}>{TIPO_ENO[t] || t}: {n}</div>
                      ))}
                    </td>
                    <td>
                      {Object.entries(datos.consolidados_semanales.por_estado).map(([e, n]) => (
                        <div key={e}>{ESTADO_ENO[e] || e}: {n}</div>
                      ))}
                    </td>
                    <td>
                      {Object.entries(datos.consolidados_semanales.por_origen).map(([o, n]) => (
                        <div key={o}>{ORIGEN_ENO[o] || o}: {n}</div>
                      ))}
                    </td>
                  </tr>
                </tbody>
              </table>
            </section>
          )}

          {datos.por_capitulo_cie11 && (
            <section className="lista">
              <h2>Por capítulo CIE-11 (histórico unificado)</h2>
              <p className="ayuda">
                Los registros CIE-10 históricos se agrupan según su equivalencia CIE-11 (cross-walk); los sin
                equivalencia aparecen por separado.
              </p>
              {Object.entries(datos.por_capitulo_cie11).map(([m, capitulos]) => (
                <details key={m} open>
                  <summary>{MODULO_LABEL[m]}</summary>
                  <table>
                    <thead>
                      <tr>
                        <th>Capítulo</th>
                        <th>Cantidad</th>
                      </tr>
                    </thead>
                    <tbody>
                      {Object.entries(capitulos).map(([c, n]) => (
                        <tr key={c}>
                          <td>{c}</td>
                          <td>{n}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </details>
              ))}
            </section>
          )}
        </>
      )}

      <section className="lista">
        <h2>Registro semanal de mortalidad materna e infantil</h2>
        <p className="ayuda">
          Anexo del telegrama por establecimiento y semana epidemiológica (domingo a sábado). Se
          genera con los certificados de nacimiento/defunción y con el registro de investigación de
          muerte materna (MM). La marca * en MM indica que ese establecimiento cayó al conteo del
          certificado porque el registro de investigación no estaba disponible.
        </p>
        <form
          className="filtros"
          onSubmit={(e) => {
            e.preventDefault()
            correrSemanal()
          }}
        >
          <Campo label="Año">
            <Select
              opciones={anosComparativos.map((a) => [String(a), String(a)])}
              value={semanaFiltros.anio}
              onChange={(e) => setSemanaFiltros({ ...semanaFiltros, anio: e.target.value })}
            />
          </Campo>
          <Campo label="Semana">
            <Input
              type="number"
              min="1"
              max="53"
              value={semanaFiltros.semana}
              onChange={(e) => setSemanaFiltros({ ...semanaFiltros, semana: e.target.value })}
            />
          </Campo>
          <div className="filtro-action">
            <Boton>Generar</Boton>
            <button
              type="button"
              className="boton"
              onClick={exportarSemanal}
              disabled={!semanaFiltros.semana}
            >
              Exportar CSV
            </button>
          </div>
        </form>

        {cargandoSemanal && <div className="aviso aviso-info">Generando anexo…</div>}

        {semanal && !cargandoSemanal && (
          <>
            <p className="ayuda">
              Semana {semanal.semana} de {semanal.anio}: del {semanal.desde} al {semanal.hasta}.{" "}
              {semanal.nota_partos_abortos}
            </p>
            <table>
              <thead>
                <tr>
                  <th>Establecimiento</th>
                  <th>Nac. vivos</th>
                  <th>Nac. muertos</th>
                  <th>MM</th>
                  <th>MN (0-30 d)</th>
                  <th>Infantil &lt;1 año</th>
                  <th>1-4 años</th>
                </tr>
              </thead>
              <tbody>
                {semanal.centros.map((c) => (
                  <tr key={c.organizacion_id || "sin-centro"}>
                    <td>{c.organizacion_nombre}</td>
                    <td>{c.nacidos_vivos}</td>
                    <td>{c.nacidos_muertos}</td>
                    <td>
                      {c.muertes_maternas}
                      {c.mm_fuente === "CERTIFICADO" ? " *" : ""}
                    </td>
                    <td>{c.muertes_neonatales}</td>
                    <td>{c.muertes_infantiles}</td>
                    <td>{c.muertes_1_4}</td>
                  </tr>
                ))}
                <tr>
                  <td>
                    <strong>Total</strong>
                  </td>
                  <td>{semanal.totales.nacidos_vivos}</td>
                  <td>{semanal.totales.nacidos_muertos}</td>
                  <td>{semanal.totales.muertes_maternas}</td>
                  <td>{semanal.totales.muertes_neonatales}</td>
                  <td>{semanal.totales.muertes_infantiles}</td>
                  <td>{semanal.totales.muertes_1_4}</td>
                </tr>
              </tbody>
            </table>

            {semanal.centros.some((c) => c.detalle_materna.length > 0) && (
              <details>
                <summary>Muertes maternas (detalle)</summary>
                <table>
                  <thead>
                    <tr>
                      <th>Establecimiento</th>
                      <th>Cédula</th>
                      <th>Nombres y apellidos</th>
                      <th>Edad</th>
                      <th>Fecha</th>
                      <th>Residencia</th>
                    </tr>
                  </thead>
                  <tbody>
                    {semanal.centros.flatMap((c) =>
                      c.detalle_materna.map((d, i) => (
                        <tr key={`${c.organizacion_id}-m-${i}`}>
                          <td>{c.organizacion_nombre}</td>
                          <td>
                            {d.nacionalidad}-{d.cedula}
                          </td>
                          <td>
                            {d.apellidos}, {d.nombres}
                          </td>
                          <td>{edadTexto(d)}</td>
                          <td>{d.fecha}</td>
                          <td>{d.residencia}</td>
                        </tr>
                      )),
                    )}
                  </tbody>
                </table>
              </details>
            )}

            {semanal.centros.some((c) => c.detalle_infantil.length > 0) && (
              <details>
                <summary>Mortalidad infantil y de 1 a 4 años (detalle)</summary>
                <table>
                  <thead>
                    <tr>
                      <th>Establecimiento</th>
                      <th>Nombres y apellidos</th>
                      <th>Sexo</th>
                      <th>Edad</th>
                      <th>Fecha</th>
                      <th>Residencia</th>
                    </tr>
                  </thead>
                  <tbody>
                    {semanal.centros.flatMap((c) =>
                      c.detalle_infantil.map((d, i) => (
                        <tr key={`${c.organizacion_id}-i-${i}`}>
                          <td>{c.organizacion_nombre}</td>
                          <td>
                            {d.apellidos}, {d.nombres}
                          </td>
                          <td>{d.sexo}</td>
                          <td>{edadTexto(d)}</td>
                          <td>{d.fecha}</td>
                          <td>{d.residencia}</td>
                        </tr>
                      )),
                    )}
                  </tbody>
                </table>
              </details>
            )}

            {semanal.centros.some((c) => c.detalle_fetal.length > 0) && (
              <details>
                <summary>Muertes fetales (detalle)</summary>
                <p className="ayuda">
                  Certificados de muerte fetal (mortinato) de la semana. Se cuentan como
                  nacidos muertos y no como mortalidad neonatal.
                </p>
                <table>
                  <thead>
                    <tr>
                      <th>Establecimiento</th>
                      <th>Nombres y apellidos</th>
                      <th>Sexo</th>
                      <th>Fecha</th>
                      <th>Residencia</th>
                    </tr>
                  </thead>
                  <tbody>
                    {semanal.centros.flatMap((c) =>
                      c.detalle_fetal.map((d, i) => (
                        <tr key={`${c.organizacion_id}-f-${i}`}>
                          <td>{c.organizacion_nombre}</td>
                          <td>
                            {d.apellidos}, {d.nombres}
                          </td>
                          <td>{d.sexo}</td>
                          <td>{d.fecha}</td>
                          <td>{d.residencia}</td>
                        </tr>
                      )),
                    )}
                  </tbody>
                </table>
              </details>
            )}
          </>
        )}
      </section>

      <section className="lista comparativo">
        <h2>Comparativo anual por semana epidemiológica</h2>
        <p className="ayuda">
Compara dos años para ver la tendencia semanal de nacimientos, defunciones, muertes maternas
            (MM, embarazo o puerperio), muertes neonatales (MN, 0-30 días de vida inclusive) y vigilancia
            materno-infantil (MMI, lotes LEGACY-MMI/LEGACY-VIOLENTA).
        </p>
        <form
          className="filtros"
          onSubmit={(e) => {
            e.preventDefault()
            correrComparativo()
          }}
        >
          <Campo label="Año 1">
            <Select
              opciones={anosComparativos.map((a) => [String(a), String(a)])}
              value={anios.anio1}
              onChange={(e) => setAnios({ ...anios, anio1: e.target.value })}
            />
          </Campo>
          <Campo label="Año 2">
            <Select
              opciones={anosComparativos.map((a) => [String(a), String(a)])}
              value={anios.anio2}
              onChange={(e) => setAnios({ ...anios, anio2: e.target.value })}
            />
          </Campo>
          <div className="filtro-action">
            <Boton>Comparar</Boton>
          </div>
        </form>

        {cargandoComparativo && <div className="aviso aviso-info">Calculando comparativo…</div>}

        {comparativo && !cargandoComparativo && (
          <>
            <div className="resumen-anios">
              <span>
                <strong>{comparativo.anio1}</strong>
              </span>
              <span>vs</span>
              <span>
                <strong>{comparativo.anio2}</strong>
              </span>
            </div>
            {comparativo.series.map((s) => (
              <details key={s.clave} open={["muertes_maternas", "muertes_neonatales"].includes(s.clave)}>
                <summary>
                  {s.rotulo} · {comparativo.anio1}: {comparativo.totales[s.clave][comparativo.anio1]} ·{" "}
                  {comparativo.anio2}: {comparativo.totales[s.clave][comparativo.anio2]}
                </summary>
                <GraficoLineas
                  serie={s}
                  anio1={comparativo.anio1}
                  anio2={comparativo.anio2}
                  semanas={comparativo.semanas}
                />
              </details>
            ))}
          </>
        )}
      </section>
    </div>
  )
}

function GraficoLineas({ serie, anio1, anio2, semanas }) {
  const W = 900
  const H = 220
  const M = 32
  const colores = { anio1: "#1f5fa6", anio2: "#c24a2d" }

  const datos1 = semanas.map((s) => Number(serie.anio1[s]) || 0)
  const datos2 = semanas.map((s) => Number(serie.anio2[s]) || 0)
  const maximo = Math.max(1, ...datos1, ...datos2)
  const pasoX = (W - M * 2) / Math.max(1, semanas.length - 1)

  function ptos(datos) {
    return semanas
      .map((s, i) => {
        const x = M + i * pasoX
        const y = H - M - (datos[i] / maximo) * (H - M * 2)
        return `${x},${y}`
      })
      .join(" ")
  }

  const etiquetas = semanas.filter((_, i) => i % 10 === 0)

  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="grafico-svg" role="img" aria-label={`${serie.rotulo}: evolución semanal`}>
      <line x1={M} y1={H - M} x2={W - M} y2={H - M} stroke="#666" strokeWidth="1" />
      <line x1={M} y1={M} x2={M} y2={H - M} stroke="#666" strokeWidth="1" />
      {etiquetas.map((s) => {
        const x = M + (semanas.indexOf(s) === -1 ? 0 : semanas.indexOf(s)) * pasoX
        return (
          <g key={`tic-${s}`}>
            <line x1={x} y1={H - M} x2={x} y2={H - M + 5} stroke="#666" strokeWidth="1" />
            <text x={x} y={H - M + 16} textAnchor="middle" fontSize="9" fill="#555">
              S{s}
            </text>
          </g>
        )
      })}
      <polyline points={ptos(datos1)} fill="none" stroke={colores.anio1} strokeWidth="2" />
      <polyline
        points={ptos(datos2)}
        fill="none"
        stroke={colores.anio2}
        strokeWidth="2"
        strokeDasharray="6 4"
      />
      <g className="leyenda">
        <circle cx={M + 10} cy={10} r={4} fill={colores.anio1} />
        <text x={M + 20} y={14} fontSize="11">
          {anio1}
        </text>
        <circle cx={M + 70} cy={10} r={4} fill={colores.anio2} />
        <text x={M + 80} y={14} fontSize="11">
          {anio2}
        </text>
      </g>
    </svg>
  )
}