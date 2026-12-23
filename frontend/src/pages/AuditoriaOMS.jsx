import { useEffect, useMemo, useState } from "react"
import {
  actualizarNoResueltoOMS,
  listarNoResueltosOMS,
  listarResultadosOMS,
  obtenerResultadoOMS,
  reprocesarResultadoOMS,
  resumenAuditoriaOMS,
} from "../api/sisv"

const ESTADOS = [
  ["", "Todos los estados"],
  ["VALIDADO_AUTOMATICO", "Validado automático"],
  ["DISCREPANCIA", "Discrepancia"],
  ["REQUIERE_REVISION_HUMANA", "Requiere revisión humana"],
  ["ERROR_API", "Error de API"],
  ["PENDIENTE", "Pendiente"],
]

const CLASIFICACIONES = [
  ["", "Todas las clasificaciones"],
  ["CIE11_VALIDO", "CIE-11 válido"],
  ["CIE11_CORREGIDO_SINTAXIS", "CIE-11 corregido en sintaxis"],
  ["CIE10_DETECTADO", "CIE-10 detectado"],
  ["TEXTO_LIBRE", "Texto libre"],
  ["INVALIDO_REQUIERE_REVISION_HUMANA", "Inválido: requiere revisión"],
]

const MODULOS = [
  ["", "Todos los módulos"],
  ["DEFUNCION", "Defunción"],
  ["FICHA", "Ficha de vigilancia"],
  ["NACIMIENTO", "Nacimiento"],
]

const ESTADOS_NO_RESUELTO = [
  ["PENDIENTE", "Pendiente"],
  ["CORREGIDO", "Corregido"],
  ["DESCARTADO", "Descartado"],
]

const CLASE_ESTADO = {
  VALIDADO_AUTOMATICO: "fiable",
  DISCREPANCIA: "revisar",
  REQUIERE_REVISION_HUMANA: "revision",
  ERROR_API: "error",
  PENDIENTE: "pendiente",
}

function fmtNumero(n) {
  return Number(n || 0).toLocaleString("es-VE")
}

function fechaCorta(valor) {
  if (!valor) return "—"
  const d = new Date(valor)
  if (Number.isNaN(d.getTime())) return String(valor)
  return d.toLocaleString("es-VE", {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  })
}

function codigoOMSRuta(detalle) {
  if (!detalle) return "—"
  return detalle.codigo_cie11_doris || detalle.causa_basica_doris || "—"
}

function manualLegacy(detalle) {
  if (!detalle) return "—"
  const manual = detalle.manual_legacy || {}
  return (
    manual.codigo_cie11 ||
    manual.cie11 ||
    manual.codigo_cie10 ||
    manual.cie10 ||
    manual.cie10_legacy ||
    manual.codigo_original ||
    "—"
  )
}

function JsonBloque({ valor, titulo }) {
  if (!valor || (Array.isArray(valor) && valor.length === 0)) return null
  return (
    <details className="oms-json">
      <summary>{titulo}</summary>
      <pre>{JSON.stringify(valor, null, 2)}</pre>
    </details>
  )
}

function ModalDetalle({ detalle, onCerrar, onReprocesar, reprocesando, aviso }) {
  const [codigo, setCodigo] = useState("")
  useEffect(() => {
    setCodigo("")
  }, [detalle?.id])

  if (!detalle) return null
  const manual = detalle.manual_legacy || {}
  const oms = detalle.resultado_oms || {}
  const comparacion = detalle.comparacion || {}
  const snapshot = detalle.datos_origen_json || {}
  const causas = Array.isArray(snapshot.causas) ? snapshot.causas : []
  const reglas = Array.isArray(detalle.reglas_sp_m) ? detalle.reglas_sp_m : []
  const errores = Array.isArray(detalle.errores_transcripcion)
    ? detalle.errores_transcripcion
    : []

  return (
    <div className="modal-fondo" role="presentation" onClick={onCerrar}>
      <div
        className="modal-caja oms-modal"
        role="dialog"
        aria-modal="true"
        aria-label="Detalle de auditoría OMS"
        onClick={(e) => e.stopPropagation()}
      >
        <header className="modal-cabecera">
          <div>
            <h2>
              {detalle.objeto_clave} · {detalle.modulo_label}
            </h2>
            <p className="ayuda" style={{ margin: 0 }}>
              Lote #{detalle.lote} · {detalle.registro_numero || "sin número"} ·{" "}
              {detalle.organizacion?.nombre || "sin organización"} · procesado{" "}
              {fechaCorta(detalle.procesado_en)}
            </p>
          </div>
          <button type="button" className="btn-mini" onClick={onCerrar}>
            Cerrar
          </button>
        </header>

        {aviso.texto && (
          <div className={`aviso aviso-${aviso.tipo || "info"}`} role="status">
            {aviso.texto}
          </div>
        )}

        <div className="oms-comparacion">
          <span className={`etiqueta ${CLASE_ESTADO[detalle.estado_validacion] || ""}`}>
            {detalle.estado_validacion_label}
          </span>
          {comparacion.discrepancia ? (
            <span className="etiqueta revisar">Discrepancia con la manual</span>
          ) : comparacion.coincide ? (
            <span className="etiqueta fiable">Coincide con la manual</span>
          ) : null}
          {detalle.tiene_errores_transcripcion && (
            <span className="etiqueta revision">Error de transcripción detectado</span>
          )}
          <span className="ayuda">
            Clasificación: {detalle.clasificacion_sanitizacion_label || "—"}
          </span>
        </div>

        <div className="oms-lado-a-lado">
          <section className="oms-panel">
            <h3>Codificación Manual Legacy</h3>
            <dl className="oms-datos">
              <div>
                <dt>Código original legacy</dt>
                <dd>{manual.codigo_original || "—"}</dd>
              </div>
              <div>
                <dt>CIE-10 legacy</dt>
                <dd>{manual.cie10_legacy || "—"}</dd>
              </div>
              <div>
                <dt>CIE-10 en catálogo</dt>
                <dd>{manual.cie10 || "—"}</dd>
              </div>
              <div>
                <dt>CIE-11 manual</dt>
                <dd>{manual.cie11 || manual.codigo_cie11 || "—"}</dd>
              </div>
              <div>
                <dt>Fuente manual</dt>
                <dd>{manual.fuente || "—"}</dd>
              </div>
              <div>
                <dt>Causa básica (cluster)</dt>
                <dd>{manual.causa_basica_cluster || "—"}</dd>
              </div>
            </dl>
            {causas.length > 0 && (
              <div className="oms-subseccion">
                <h4>Causas del certificado</h4>
                <div className="table-envoltura">
                  <table className="tabla-dash oms-tabla-mini">
                    <thead>
                      <tr>
                        <th>Parte</th>
                        <th>Línea</th>
                        <th>Código</th>
                        <th>Texto médico</th>
                      </tr>
                    </thead>
                    <tbody>
                      {causas.map((c, i) => (
                        <tr key={`${c.parte}-${c.linea}-${c.orden}-${i}`}>
                          <td>{c.parte}</td>
                          <td>{c.linea}</td>
                          <td>
                            <code>{c.codigo_cluster || "—"}</code>
                          </td>
                          <td>{c.texto_medico || "—"}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            )}
          </section>

          <section className="oms-panel">
            <h3>Resultado Automatizado OMS (DORIS)</h3>
            <dl className="oms-datos">
              <div>
                <dt>Código CIE-11 DORIS</dt>
                <dd>
                  <strong>{oms.codigo || "—"}</strong>
                </dd>
              </div>
              <div>
                <dt>Título DORIS</dt>
                <dd>{oms.titulo || "—"}</dd>
              </div>
              <div>
                <dt>Causa básica DORIS</dt>
                <dd>{oms.causa_basica_codigo || "—"}</dd>
              </div>
              <div>
                <dt>Título causa básica</dt>
                <dd>{oms.causa_basica_titulo || "—"}</dd>
              </div>
              <div>
                <dt>Código saneado antes de API</dt>
                <dd>{detalle.codigo_normalizado_pre_api || "—"}</dd>
              </div>
              <div>
                <dt>Coincidencia manual</dt>
                <dd>
                  {comparacion.coincide === true
                    ? "Sí"
                    : comparacion.coincide === false
                      ? "No"
                      : "No comparable"}
                </dd>
              </div>
            </dl>
            {comparacion.doris_error && (
              <div className="aviso aviso-error" role="status">
                {comparacion.doris_error}
              </div>
            )}
            {comparacion.motivo && (
              <p className="ayuda">Motivo: {comparacion.motivo}</p>
            )}
          </section>
        </div>

        <section className="oms-bloque">
          <h3>Errores tipográficos / transcripción detectados</h3>
          {errores.length === 0 ? (
            <p className="ayuda">No se detectaron errores de transcripción en este registro.</p>
          ) : (
            <div className="table-envoltura">
              <table className="tabla-dash oms-tabla-mini">
                <thead>
                  <tr>
                    <th>Parte</th>
                    <th>Línea</th>
                    <th>Código crudo</th>
                    <th>Código saneado</th>
                    <th>Errores</th>
                    <th>Resuelto</th>
                  </tr>
                </thead>
                <tbody>
                  {errores.map((e, i) => (
                    <tr key={`${e.codigo_crudo}-${i}`}>
                      <td>{e.parte || "—"}</td>
                      <td>{e.linea || "—"}</td>
                      <td>
                        <code>{e.codigo_crudo || "—"}</code>
                      </td>
                      <td>
                        <code>{e.codigo_sanitizado || "—"}</code>
                      </td>
                      <td>
                        {(e.errores || []).map((err) => (
                          <span key={err} className="etiqueta revisar">
                            {err}
                          </span>
                        ))}
                      </td>
                      <td>
                        {e.resuelto || "—"}{" "}
                        {e.fuente && <small className="ayuda">({e.fuente})</small>}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>

        <section className="oms-bloque">
          <h3>Reglas OMS SP1–SP8 / M1–M12 aplicadas por DORIS</h3>
          {reglas.length === 0 ? (
            <p className="ayuda">DORIS no devolvió desglose de reglas para este registro.</p>
          ) : (
            <ol className="oms-reglas">
              {reglas.map((r, i) => (
                <li key={`${r.regla}-${i}`} className={r.aplicada ? "aplicada" : ""}>
                  <span className={`etiqueta ${r.aplicada ? "fiable" : "pendiente"}`}>
                    {r.regla}
                  </span>
                  <span className="oms-regla-texto">{r.detalle || "—"}</span>
                  <span className="ayuda">
                    {r.aplicada ? "aplicada" : "no aplicable"}
                  </span>
                </li>
              ))}
            </ol>
          )}
        </section>

        <section className="oms-bloque">
          <h3>Reprocesar contra sisv_icd_api</h3>
          <p className="ayuda">
            Vuelve a evaluar este registro contra DORIS/autocode. Puede indicar un código
            corregido para probar la corrección sin modificar el dato legacy original.
          </p>
          <div className="oms-reproceso">
            <input
              type="text"
              placeholder="Código corregido (opcional), p. ej. BA41.Z"
              value={codigo}
              onChange={(e) => setCodigo(e.target.value)}
            />
            <button
              type="button"
              className="boton"
              disabled={reprocesando}
              onClick={() => onReprocesar(detalle.id, codigo.trim())}
            >
              {reprocesando ? "Reprocesando…" : "Reprocesar"}
            </button>
          </div>
        </section>

        <JsonBloque valor={detalle.respuesta_api_json} titulo="Respuesta completa de la API OMS" />
        <JsonBloque valor={snapshot} titulo="Snapshot del dato origen (legacy)" />
      </div>
    </div>
  )
}

export default function AuditoriaOMS() {
  const [tab, setTab] = useState("resultados")
  const [resumen, setResumen] = useState(null)
  const [cargandoResumen, setCargandoResumen] = useState(true)

  const [filtros, setFiltros] = useState({
    estadoValidacion: "",
    clasificacion: "",
    modulo: "",
    q: "",
    discrepancia: false,
    erroresTranscripcion: false,
    revisionHumana: false,
  })
  const [pagina, setPagina] = useState(1)
  const [resultados, setResultados] = useState({ items: [], count: 0, pagination: {} })
  const [cargandoResultados, setCargandoResultados] = useState(true)
  const [error, setError] = useState("")
  const [aviso, setAviso] = useState({ tipo: "", texto: "" })
  const [detalle, setDetalle] = useState(null)
  const [reprocesando, setReprocesando] = useState(false)
  const [avisoModal, setAvisoModal] = useState({ tipo: "", texto: "" })

  const [filtrosNoResueltos, setFiltrosNoResueltos] = useState({ estado: "PENDIENTE", q: "" })
  const [paginaNoResueltos, setPaginaNoResueltos] = useState(1)
  const [noResueltos, setNoResueltos] = useState({ items: [], count: 0, pagination: {} })
  const [cargandoNoResueltos, setCargandoNoResueltos] = useState(false)
  const [sugerencias, setSugerencias] = useState({})
  const [guardandoNoResuelto, setGuardandoNoResuelto] = useState(null)

  const paramsResultados = useMemo(() => {
    const params = { pagina, por_pagina: 25 }
    if (filtros.estadoValidacion) params.estado_validacion = filtros.estadoValidacion
    if (filtros.clasificacion) params.clasificacion_sanitizacion = filtros.clasificacion
    if (filtros.modulo) params.modulo = filtros.modulo
    if (filtros.q.trim()) params.q = filtros.q.trim()
    if (filtros.discrepancia) params.discrepancia = 1
    if (filtros.erroresTranscripcion) params.errores_transcripcion = 1
    if (filtros.revisionHumana) params.revision_humana = 1
    return params
  }, [filtros, pagina])

  const paramsNoResueltos = useMemo(() => {
    const params = { pagina: paginaNoResueltos, por_pagina: 25 }
    if (filtrosNoResueltos.estado) params.estado = filtrosNoResueltos.estado
    if (filtrosNoResueltos.q.trim()) params.q = filtrosNoResueltos.q.trim()
    return params
  }, [filtrosNoResueltos, paginaNoResueltos])

  async function cargarResumen() {
    setCargandoResumen(true)
    try {
      setResumen(await resumenAuditoriaOMS())
    } catch (err) {
      setError(err.message)
    } finally {
      setCargandoResumen(false)
    }
  }

  async function cargarResultados() {
    setCargandoResultados(true)
    setError("")
    try {
      setResultados(await listarResultadosOMS(paramsResultados))
    } catch (err) {
      setError(err.message)
      setResultados({ items: [], count: 0, pagination: {} })
    } finally {
      setCargandoResultados(false)
    }
  }

  async function cargarNoResueltos() {
    setCargandoNoResueltos(true)
    setError("")
    try {
      setNoResueltos(await listarNoResueltosOMS(paramsNoResueltos))
    } catch (err) {
      setError(err.message)
      setNoResueltos({ items: [], count: 0, pagination: {} })
    } finally {
      setCargandoNoResueltos(false)
    }
  }

  useEffect(() => {
    cargarResumen()
  }, [])

  useEffect(() => {
    cargarResultados()
  }, [paramsResultados])

  useEffect(() => {
    if (tab === "no-resueltos") cargarNoResueltos()
  }, [tab, paramsNoResueltos])

  function cambiarFiltro(campo, valor) {
    setFiltros((f) => ({ ...f, [campo]: valor }))
    setPagina(1)
  }

  function aplicarRapido(tipo) {
    setPagina(1)
    if (tipo === "todos") {
      setFiltros({
        estadoValidacion: "",
        clasificacion: "",
        modulo: "",
        q: "",
        discrepancia: false,
        erroresTranscripcion: false,
        revisionHumana: false,
      })
    } else if (tipo === "discrepancias") {
      setFiltros((f) => ({
        ...f,
        estadoValidacion: "",
        discrepancia: true,
        erroresTranscripcion: false,
        revisionHumana: false,
      }))
    } else if (tipo === "transcripcion") {
      setFiltros((f) => ({
        ...f,
        estadoValidacion: "",
        discrepancia: false,
        erroresTranscripcion: true,
        revisionHumana: false,
      }))
    } else if (tipo === "revision") {
      setFiltros((f) => ({
        ...f,
        estadoValidacion: "",
        discrepancia: false,
        erroresTranscripcion: false,
        revisionHumana: true,
      }))
    }
  }

  async function abrirDetalle(id) {
    setAvisoModal({ tipo: "", texto: "" })
    try {
      setDetalle(await obtenerResultadoOMS(id))
    } catch (err) {
      setError(err.message)
    }
  }

  async function reprocesar(id, codigo) {
    setReprocesando(true)
    setAvisoModal({ tipo: "", texto: "" })
    try {
      const payload = codigo ? { codigo } : {}
      const data = await reprocesarResultadoOMS(id, payload)
      setDetalle(data.resultado)
      setAvisoModal({
        tipo: "ok",
        texto: `Reprocesado en el lote #${data.lote.id}. Resultado vigente: ${
          codigoOMSRuta(data.resultado) || "—"
        }.`,
      })
      await Promise.all([cargarResumen(), cargarResultados()])
    } catch (err) {
      setAvisoModal({ tipo: "error", texto: err.message })
    } finally {
      setReprocesando(false)
    }
  }

  async function guardarNoResuelto(item, payload) {
    setGuardandoNoResuelto(item.id)
    setAviso({ tipo: "", texto: "" })
    try {
      const actualizado = await actualizarNoResueltoOMS(item.id, payload)
      setAviso({
        tipo: "ok",
        texto: `Código ${actualizado.codigo_normalizado} actualizado (${actualizado.estado_label}).`,
      })
      await Promise.all([cargarNoResueltos(), cargarResumen()])
    } catch (err) {
      setAviso({ tipo: "error", texto: err.message })
    } finally {
      setGuardandoNoResuelto(null)
    }
  }

  const kpis = resumen || {}
  const pag = resultados.pagination || {}
  const pagNR = noResueltos.pagination || {}
  const filtroRapidoActivo =
    filtros.discrepancia
      ? "discrepancias"
      : filtros.erroresTranscripcion
        ? "transcripcion"
        : filtros.revisionHumana
          ? "revision"
          : "todos"

  return (
    <div className="pagina">
      <header className="cabecera-pagina">
        <h1>Auditoría de codificación OMS</h1>
        <p>
          Revisión no intrusiva de la codificación automatizada (DORIS/autocode) frente a la
          codificación manual del legacy. Solo lee las tablas nuevas de auditoría; no modifica
          los registros operativos ni el espejo del legacy.
        </p>
      </header>

      {error && (
        <div className="aviso aviso-error" role="status">
          {error}
        </div>
      )}

      <div className="tarjetas oms-kpis">
        <div className="tarjeta">
          <span>Total procesados</span>
          <strong>{cargandoResumen ? "…" : fmtNumero(kpis.total_procesados)}</strong>
          <small>Resultados vigentes · {fmtNumero(kpis.total_lotes)} lotes</small>
        </div>
        <div className="tarjeta">
          <span>Validados automáticos</span>
          <strong>{cargandoResumen ? "…" : fmtNumero(kpis.validados_automaticos)}</strong>
          <small>Sin observaciones</small>
        </div>
        <div className="tarjeta">
          <span>Discrepancias detectadas</span>
          <strong>{cargandoResumen ? "…" : fmtNumero(kpis.discrepancias_detectadas)}</strong>
          <small>Difieren de la codificación manual</small>
        </div>
        <div className="tarjeta">
          <span>Errores de transcripción corregidos</span>
          <strong>{cargandoResumen ? "…" : fmtNumero(kpis.errores_transcripcion_corregidos)}</strong>
          <small>Sufijo .X, espacio, sintaxis</small>
        </div>
        <div className="tarjeta">
          <span>Códigos no resueltos</span>
          <strong>{cargandoResumen ? "…" : fmtNumero(kpis.codigos_no_resueltos)}</strong>
          <small>{fmtNumero(kpis.codigos_no_resueltos_pendientes)} pendientes de revisión</small>
        </div>
      </div>

      <div className="oms-tabs" role="tablist">
        <button
          type="button"
          role="tab"
          aria-selected={tab === "resultados"}
          className={`btn-mini ${tab === "resultados" ? "activo" : ""}`}
          onClick={() => setTab("resultados")}
        >
          Resultados ({fmtNumero(kpis.total_procesados)})
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={tab === "no-resueltos"}
          className={`btn-mini ${tab === "no-resueltos" ? "activo" : ""}`}
          onClick={() => setTab("no-resueltos")}
        >
          Códigos no resueltos ({fmtNumero(kpis.codigos_no_resueltos)})
        </button>
      </div>

      {tab === "resultados" && (
        <>
          <div className="oms-filtros-rapidos">
            <span className="ayuda">Filtros rápidos:</span>
            <button
              type="button"
              className={`btn-mini ${filtroRapidoActivo === "todos" ? "activo" : ""}`}
              onClick={() => aplicarRapido("todos")}
            >
              Todos
            </button>
            <button
              type="button"
              className={`btn-mini ${filtroRapidoActivo === "discrepancias" ? "activo" : ""}`}
              onClick={() => aplicarRapido("discrepancias")}
            >
              Discrepancias
            </button>
            <button
              type="button"
              className={`btn-mini ${filtroRapidoActivo === "transcripcion" ? "activo" : ""}`}
              onClick={() => aplicarRapido("transcripcion")}
            >
              Errores de transcripción
            </button>
            <button
              type="button"
              className={`btn-mini ${filtroRapidoActivo === "revision" ? "activo" : ""}`}
              onClick={() => aplicarRapido("revision")}
            >
              Pendientes de revisión humana
            </button>
          </div>

          <div className="filtros">
            <label className="campo">
              <span>Estado de validación</span>
              <select
                value={filtros.estadoValidacion}
                onChange={(e) => cambiarFiltro("estadoValidacion", e.target.value)}
              >
                {ESTADOS.map(([valor, rotulo]) => (
                  <option key={valor} value={valor}>
                    {rotulo}
                  </option>
                ))}
              </select>
            </label>
            <label className="campo">
              <span>Clasificación de sanitización</span>
              <select
                value={filtros.clasificacion}
                onChange={(e) => cambiarFiltro("clasificacion", e.target.value)}
              >
                {CLASIFICACIONES.map(([valor, rotulo]) => (
                  <option key={valor} value={valor}>
                    {rotulo}
                  </option>
                ))}
              </select>
            </label>
            <label className="campo">
              <span>Módulo</span>
              <select
                value={filtros.modulo}
                onChange={(e) => cambiarFiltro("modulo", e.target.value)}
              >
                {MODULOS.map(([valor, rotulo]) => (
                  <option key={valor} value={valor}>
                    {rotulo}
                  </option>
                ))}
              </select>
            </label>
            <label className="campo">
              <span>Buscar por código o ID de registro</span>
              <input
                type="search"
                placeholder="p. ej. BA41.Z, defuncion:192070"
                value={filtros.q}
                onChange={(e) => cambiarFiltro("q", e.target.value)}
              />
            </label>
            <div className="filtro-action">
              <button type="button" className="btn-mini" onClick={cargarResultados}>
                Actualizar
              </button>
            </div>
          </div>

          <div className="lista">
            <div className="cabecera-lista">
              <h2>Resultados de auditoría</h2>
              <span className="ayuda">
                {fmtNumero(resultados.count)} registros vigentes
              </span>
            </div>
            {cargandoResultados ? (
              <p className="ayuda">Cargando resultados…</p>
            ) : resultados.items.length === 0 ? (
              <p className="sin-resultados">No hay resultados para los filtros seleccionados.</p>
            ) : (
              <div className="tabla-scroll">
                <table>
                  <thead>
                    <tr>
                      <th>Registro</th>
                      <th>Módulo</th>
                      <th>Manual legacy</th>
                      <th>Resultado OMS (DORIS)</th>
                      <th>Clasificación</th>
                      <th>Estado</th>
                      <th>Alertas</th>
                      <th></th>
                    </tr>
                  </thead>
                  <tbody>
                    {resultados.items.map((r) => (
                      <tr key={r.id}>
                        <td>
                          <strong>{r.objeto_clave}</strong>
                          <br />
                          <small className="ayuda">{r.registro_numero || "—"}</small>
                        </td>
                        <td>{r.modulo_label}</td>
                        <td>
                          <code>{manualLegacy(r)}</code>
                        </td>
                        <td>
                          <code>{codigoOMSRuta(r)}</code>
                          {r.titulo_cie11_doris && (
                            <>
                              <br />
                              <small className="ayuda">{r.titulo_cie11_doris}</small>
                            </>
                          )}
                        </td>
                        <td>
                          <small>{r.clasificacion_sanitizacion_label || "—"}</small>
                        </td>
                        <td>
                          <span
                            className={`etiqueta ${CLASE_ESTADO[r.estado_validacion] || ""}`}
                          >
                            {r.estado_validacion_label}
                          </span>
                        </td>
                        <td>
                          {r.discrepancia && (
                            <span className="etiqueta revisar" title="Discrepancia con la manual">
                              Discrepancia
                            </span>
                          )}
                          {r.tiene_errores_transcripcion && (
                            <span
                              className="etiqueta revision"
                              title="Error de transcripción detectado"
                            >
                              Transcripción
                            </span>
                          )}
                          {!r.discrepancia && !r.tiene_errores_transcripcion && (
                            <span className="ayuda">—</span>
                          )}
                        </td>
                        <td>
                          <button
                            type="button"
                            className="btn-mini"
                            onClick={() => abrirDetalle(r.id)}
                          >
                            Ver detalle
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
            <div className="paginacion">
              <button
                type="button"
                className="btn-mini"
                disabled={pagina <= 1}
                onClick={() => setPagina((p) => Math.max(1, p - 1))}
              >
                ← Anterior
              </button>
              <span>
                Página {pag.pagina || 1} de {pag.paginas || 1} · {fmtNumero(resultados.count)}{" "}
                registros
              </span>
              <button
                type="button"
                className="btn-mini"
                disabled={pagina >= (pag.paginas || 1)}
                onClick={() => setPagina((p) => p + 1)}
              >
                Siguiente →
              </button>
            </div>
          </div>
        </>
      )}

      {tab === "no-resueltos" && (
        <>
          {aviso.texto && (
            <div className={`aviso aviso-${aviso.tipo || "info"}`} role="status">
              {aviso.texto}
            </div>
          )}
          <div className="filtros">
            <label className="campo">
              <span>Estado</span>
              <select
                value={filtrosNoResueltos.estado}
                onChange={(e) => {
                  setFiltrosNoResueltos((f) => ({ ...f, estado: e.target.value }))
                  setPaginaNoResueltos(1)
                }}
              >
                <option value="">Todos</option>
                {ESTADOS_NO_RESUELTO.map(([valor, rotulo]) => (
                  <option key={valor} value={valor}>
                    {rotulo}
                  </option>
                ))}
              </select>
            </label>
            <label className="campo">
              <span>Buscar código o texto</span>
              <input
                type="search"
                placeholder="p. ej. MH16"
                value={filtrosNoResueltos.q}
                onChange={(e) => {
                  setFiltrosNoResueltos((f) => ({ ...f, q: e.target.value }))
                  setPaginaNoResueltos(1)
                }}
              />
            </label>
            <div className="filtro-action">
              <button type="button" className="btn-mini" onClick={cargarNoResueltos}>
                Actualizar
              </button>
            </div>
          </div>

          <div className="lista">
            <div className="cabecera-lista">
              <h2>Códigos CIE-11 no resueltos</h2>
              <span className="ayuda">{fmtNumero(noResueltos.count)} códigos</span>
            </div>
            <p className="ayuda">
              Códigos truncados o inválidos que DORIS/autocode no pudieron resolver (p. ej.
              códigos a los que falta un dígito). Asigne una corrección manual para que el
              codificador la revise; no se modifica el dato legacy.
            </p>
            {cargandoNoResueltos ? (
              <p className="ayuda">Cargando códigos no resueltos…</p>
            ) : noResueltos.items.length === 0 ? (
              <p className="sin-resultados">No hay códigos no resueltos con estos filtros.</p>
            ) : (
              <div className="tabla-scroll">
                <table>
                  <thead>
                    <tr>
                      <th>Código normalizado</th>
                      <th>Crudo</th>
                      <th>Frecuencia</th>
                      <th>Ejemplos</th>
                      <th>Estado</th>
                      <th>Corrección manual</th>
                      <th></th>
                    </tr>
                  </thead>
                  <tbody>
                    {noResueltos.items.map((item) => {
                      const valor =
                        sugerencias[item.id] ?? item.sugerencia_correccion ?? ""
                      const ejemplos = Array.isArray(item.ejemplos_json)
                        ? item.ejemplos_json
                        : []
                      return (
                        <tr key={item.id}>
                          <td>
                            <code>{item.codigo_normalizado}</code>
                          </td>
                          <td>
                            <code>{item.codigo_crudo}</code>
                          </td>
                          <td>{fmtNumero(item.frecuencia)}</td>
                          <td>
                            {ejemplos.length === 0 ? (
                              "—"
                            ) : (
                              <small className="ayuda">
                                {ejemplos
                                  .slice(0, 3)
                                  .map((e) => e.clave || e.registro || "—")
                                  .join(", ")}
                              </small>
                            )}
                          </td>
                          <td>
                            <span className="etiqueta">{item.estado_label}</span>
                          </td>
                          <td>
                            <input
                              type="text"
                              placeholder="Código CIE-11 corregido"
                              value={valor}
                              onChange={(e) =>
                                setSugerencias((s) => ({ ...s, [item.id]: e.target.value }))
                              }
                            />
                          </td>
                          <td>
                            <div className="oms-acciones">
                              <button
                                type="button"
                                className="btn-mini"
                                disabled={
                                  guardandoNoResuelto === item.id || !String(valor).trim()
                                }
                                onClick={() =>
                                  guardarNoResuelto(item, {
                                    sugerencia_correccion: String(valor).trim(),
                                    estado: "CORREGIDO",
                                  })
                                }
                              >
                                Guardar corrección
                              </button>
                              <button
                                type="button"
                                className="btn-mini"
                                disabled={guardandoNoResuelto === item.id}
                                onClick={() =>
                                  guardarNoResuelto(item, { estado: "DESCARTADO" })
                                }
                              >
                                Descartar
                              </button>
                              {item.estado !== "PENDIENTE" && (
                                <button
                                  type="button"
                                  className="btn-mini"
                                  disabled={guardandoNoResuelto === item.id}
                                  onClick={() =>
                                    guardarNoResuelto(item, { estado: "PENDIENTE" })
                                  }
                                >
                                  Reabrir
                                </button>
                              )}
                            </div>
                          </td>
                        </tr>
                      )
                    })}
                  </tbody>
                </table>
              </div>
            )}
            <div className="paginacion">
              <button
                type="button"
                className="btn-mini"
                disabled={paginaNoResueltos <= 1}
                onClick={() => setPaginaNoResueltos((p) => Math.max(1, p - 1))}
              >
                ← Anterior
              </button>
              <span>
                Página {pagNR.pagina || 1} de {pagNR.paginas || 1} ·{" "}
                {fmtNumero(noResueltos.count)} códigos
              </span>
              <button
                type="button"
                className="btn-mini"
                disabled={paginaNoResueltos >= (pagNR.paginas || 1)}
                onClick={() => setPaginaNoResueltos((p) => p + 1)}
              >
                Siguiente →
              </button>
            </div>
          </div>
        </>
      )}

      {detalle && (
        <ModalDetalle
          detalle={detalle}
          onCerrar={() => setDetalle(null)}
          onReprocesar={reprocesar}
          reprocesando={reprocesando}
          aviso={avisoModal}
        />
      )}
    </div>
  )
}
