import { useEffect, useState } from "react"
import { actualizarNacimiento, crearNacimiento, eliminarNacimiento, listarNacimientos, obtenerConfiguracion, obtenerDashboard } from "../api/sisv"
import SeccionCIE from "../components/SeccionCIE"
import SelectTerritorial from "../components/SelectTerritorial"
import CentroSelector from "../components/CentroSelector"
import { Boton, Campo, Input, Seccion, Select } from "../components/ui"
import { SELECCION_CIE_VACIA, seleccionDesdeRegistro, useVersionCIE, validarCIE } from "../utils/cie"
import {
  ESTADOS_CIERRE,
  ESTADOS_REGISTRO,
  claseEstado,
  completitudLocal,
  errorPartoMultiple,
  etiquetaEstado,
  validarCierreNacimiento,
} from "../utils/nacimiento"
import { numeroRegistro, numeroVisible, tieneAmbosNumeros } from "../utils/numero"

const VACIO = {
  registro_numero: "",
  estado_registro: "BORRADOR",
  fecha_evento: "",
  hora_nacimiento: "",
  sexo: "",
  peso_gramos: "",
  talla_cm: "",
  edad_gestacional_semanas: "",
  tipo_parto: "VAGINAL",
  tipo_embarazo: "UNICO",
  numero_gemelar: "",
  persona_atendio_parto: "",
  nombre_persona_atendio: "",
  sitio_nacimiento: "ESTABLECIMIENTO",
  establecimiento: "",
  estado: "Lara",
  municipio: "",
  parroquia: "",
  comunidad: "",
  organizacion: null,
  nacido_vivo: true,
  apgar_1m: "",
  apgar_5m: "",
  nino_nombres: "",
  nino_apellidos: "",
  numero_historia_clinica: "",
  madre_nombres: "",
  madre_apellidos: "",
  madre_cedula: "",
  madre_edad: "",
  madre_ocupacion: "",
  madre_estado_civil: "SOLTERA",
  madre_nacionalidad: "V",
  madre_pasaporte: "",
  madre_residencia: "V",
  madre_residencia_pais: "",
  madre_residencia_direccion: "",
  madre_estado: "",
  madre_municipio: "",
  madre_parroquia: "",
  madre_comunidad: "",
  madre_parroquia_id: "",
  madre_comunidad_id: "",
  padre_nombres: "",
  padre_apellidos: "",
  padre_cedula: "",
  padre_ocupacion: "",
  padre_nacionalidad: "V",
  padre_pasaporte: "",
  padre_residencia: "V",
  padre_residencia_pais: "",
  padre_residencia_direccion: "",
  padre_estado: "",
  padre_municipio: "",
  padre_parroquia: "",
  padre_comunidad: "",
  padre_parroquia_id: "",
  padre_comunidad_id: "",
  padre_no_declarado: false,
  libro: "",
  folio: "",
  acta: "",
  fecha_registro: "",
  registro_civil_nombre: "",
  registrador_civil_nombres: "",
  registrador_civil_cedula: "",
  fecha_emision: "",
  numero_planilla: "",
  tipo_numero_certificado: "",
  certificador_nombres: "",
  certificador_cedula: "",
  certificador_cargo: "",
  certificador_matricula_mpps: "",
  director_establecimiento: "",
}

const ANIO_ACTUAL = new Date().getFullYear()
const ANIOS_DISPONIBLES = Array.from({ length: ANIO_ACTUAL - 2018 }, (_, i) => ANIO_ACTUAL - i)

const OPCIONES = {
  // El certificado EV-25 pide Masculino / Femenino / Hermafrodita / Sin información.
  SEXO: [
    ["F", "Femenino"],
    ["M", "Masculino"],
    ["I", "Hermafrodita"],
    ["N", "Sin información"],
  ],
  NACIONALIDAD: [
    ["V", "Venezolana"],
    ["E", "Extranjera"],
    ["P", "Pasaporte"],
    ["I", "Sin información"],
    ["O", "Otra identificación"],
  ],
  RESIDENCIA: [
    ["V", "Venezuela"],
    ["E", "Exterior"],
    ["I", "Sin información"],
  ],
  TIPO_NUMERO_CERTIFICADO: [
    ["COMPLETO", "Completo"],
    ["HISTORICO", "Histórico"],
  ],
  TIPO_PARTO: [
    ["VAGINAL", "Vaginal"],
    ["CESAREA", "Cesárea"],
    ["INSTRUMENTAL", "Instrumental"],
    ["OTRO", "Otro"],
  ],
  TIPO_EMBARAZO: [
    ["UNICO", "Único"],
    ["GEMELAR", "Gemelar"],
    ["TRIPLE", "Triple"],
    ["MULTIPLE", "Múltiple"],
  ],
  SITIO: [
    ["ESTABLECIMIENTO", "Establecimiento de salud"],
    ["DOMICILIO", "Domicilio"],
    ["VIA_PUBLICA", "Vía pública"],
    ["OTRO", "Otro"],
  ],
  PERSONA_ATENDIO: [
    ["MEDICO", "Médico"],
    ["ENFERMERA", "Enfermera"],
    ["PARTERA", "Partera"],
    ["COMADRONA", "Comadrona"],
    ["OTRO", "Otro"],
  ],
  ESTADO_CIVIL: [
    ["SOLTERA", "Soltera"],
    ["CASADA", "Casada"],
    ["DIVORCIADA", "Divorciada"],
    ["VIUDA", "Viuda"],
    ["UNION_LIBRE", "Unión libre"],
  ],
}

const REQUERIDOS = [
  "registro_numero",
  "fecha_evento",
  "sexo",
  "madre_nombres",
  "madre_apellidos",
  "madre_cedula",
  "madre_edad",
]

/** El API devuelve el territorio de residencia con los cuatro niveles; la cascada lo lee por nombre. */
function territorioDesde(ubicacion) {
  return {
    estado: ubicacion?.estado?.nombre || "",
    municipio: ubicacion?.municipio?.nombre || "",
    parroquia: ubicacion?.parroquia?.nombre || "",
    comunidad: ubicacion?.comunidad?.nombre || "",
  }
}

/**
 * Deduce la nacionalidad del certificado desde el prefijo de la cédula.
 * V → Venezolana, E → Extranjera, P → Pasaporte; solo dígitos se toman como V.
 * Devuelve null cuando no se puede inferir (deja la selección del operario).
 */
function nacionalidadDesdeCedula(valor) {
  const texto = String(valor || "").trim().toUpperCase()
  if (!texto) return null
  const primera = texto[0]
  if (primera === "V") return "V"
  if (primera === "E") return "E"
  if (primera === "P") return "P"
  if (/^\d/.test(texto)) return "V"
  return null
}

function validar(form, cieVersion, cieSeleccion, destino = "BORRADOR") {
  const errores = {}
  for (const campo of REQUERIDOS) {
    if (!String(form[campo] ?? "").trim()) {
      errores[campo] = "Campo obligatorio"
    }
  }
  const errorCie = validarCIE(cieVersion, cieSeleccion)
  if (errorCie) errores.cie = errorCie
  if (ESTADOS_CIERRE.includes(destino)) {
    Object.assign(errores, validarCierreNacimiento(form))
  }
  return errores
}

export default function CargaNacimientos({ usuario }) {
  const permisos = usuario?.permisos || {}
  const [form, setForm] = useState(VACIO)
  const {
    version: cieVersion,
    setVersion: setCieVersion,
    versionManual,
    setVersionManual,
    seleccion: cieSeleccion,
    setSeleccion: setCieSeleccion,
  } = useVersionCIE(form.fecha_evento)
  const [errores, setErrores] = useState({})
  const [estado, setEstado] = useState({ tipo: "", texto: "" })
  const [lista, setLista] = useState([])
  const [paginacion, setPaginacion] = useState(null)
  const [anioLista, setAnioLista] = useState(ANIO_ACTUAL)
  const [soloSospechosos, setSoloSospechosos] = useState(false)
  const [estadoFiltro, setEstadoFiltro] = useState("")
  const [q, setQ] = useState("")
  const [stats, setStats] = useState(null)
  const [editandoId, setEditandoId] = useState(null)

  async function cargarLista(pagina = 1, extra = {}) {
    const opciones = { anio: anioLista, sospechosos: soloSospechosos, estado: estadoFiltro, q, ...extra }
    try {
      const resp = await listarNacimientos({
        pagina,
        por_pagina: 100,
        anio: opciones.anio,
        ...(opciones.q?.trim() ? { q: opciones.q.trim() } : {}),
        ...(opciones.estado ? { estado_registro: opciones.estado } : {}),
        ...(opciones.sospechosos ? { sospechosos: 1 } : {}),
      })
      setLista(resp.items)
      setPaginacion(resp.pagination)
      return resp.items
    } catch {
      setLista([])
      setPaginacion(null)
      return []
    }
  }

  useEffect(() => {
    cargarLista()
    obtenerDashboard()
      .then((d) => setStats({ total: d.totales.nacimientos, nacidos_vivos: d.nacimientos_salud.nacidos_vivos, por_sexo: d.nacimientos_salud.por_sexo, por_tipo_parto: d.nacimientos_salud.por_tipo_parto }))
      .catch(() => setStats(null))
    obtenerConfiguracion()
      .then((cfg) => {
        if (cfg.estado || cfg.municipio || cfg.parroquia || cfg.establecimiento) {
          setForm((f) => ({
            ...f,
            estado: cfg.estado || "",
            municipio: cfg.municipio || "",
            parroquia: cfg.parroquia || "",
            establecimiento: cfg.establecimiento || "",
          }))
        }
        if (cfg.organizacion_activa) {
          setForm((f) => ({ ...f, organizacion: cfg.organizacion_activa }))
        }
      })
      .catch(() => {})
  }, [])

  function cambiar(campo, valor) {
    setForm((f) => ({ ...f, [campo]: valor }))
  }

  /** Al teclear la cédula, ajusta la nacionalidad si el prefijo la delata (V/E/P). */
  function cambiarCedula(campo, campoNacionalidad, valor) {
    setForm((f) => {
      const nac = nacionalidadDesdeCedula(valor)
      return { ...f, [campo]: valor, ...(nac ? { [campoNacionalidad]: nac } : {}) }
    })
  }

  function cancelarEdicion() {
    setEditandoId(null)
    setForm(VACIO)
    setErrores({})
    setEstado({ tipo: "", texto: "" })
    setCieSeleccion(SELECCION_CIE_VACIA)
    setCieVersion("CIE11")
    setVersionManual(false)
  }

  async function cargarEdicion(reg) {
    const madre = territorioDesde(reg.madre_residencia_territorio)
    const padre = territorioDesde(reg.padre_residencia_territorio)
    setForm({
      ...VACIO,
      ...reg,
      // Los certificados del legacy pueden venir sin nacionalidad ni residencia;
      // el formulario arranca con los valores por defecto del EV-25 (Venezuela).
      madre_nacionalidad: reg.madre_nacionalidad || "V",
      padre_nacionalidad: reg.padre_nacionalidad || "V",
      madre_residencia: reg.madre_residencia || "V",
      padre_residencia: reg.padre_residencia || "V",
      madre_estado: madre.estado,
      madre_municipio: madre.municipio,
      madre_parroquia: madre.parroquia,
      madre_comunidad: madre.comunidad,
      madre_parroquia_id: reg.madre_residencia_parroquia ? String(reg.madre_residencia_parroquia) : "",
      madre_comunidad_id: reg.madre_residencia_comunidad ? String(reg.madre_residencia_comunidad) : "",
      padre_estado: padre.estado,
      padre_municipio: padre.municipio,
      padre_parroquia: padre.parroquia,
      padre_comunidad: padre.comunidad,
      padre_parroquia_id: reg.padre_residencia_parroquia ? String(reg.padre_residencia_parroquia) : "",
      padre_comunidad_id: reg.padre_residencia_comunidad ? String(reg.padre_residencia_comunidad) : "",
    })
    setEditandoId(reg.id)
    setErrores({})
    setEstado({ tipo: "info", texto: `Editando registro #${reg.id}.` })
    setCieVersion(reg.version_cie || "CIE11")
    setVersionManual(true)
    setCieSeleccion(await seleccionDesdeRegistro(reg))
    window.scrollTo({ top: 0, behavior: "smooth" })
  }

  async function borrar(reg) {
    if (!window.confirm(`¿Eliminar el registro de nacimiento #${reg.id} (${numeroVisible(reg)})?`)) return
    try {
      await eliminarNacimiento(reg.id)
      if (lista.length === 1 && paginacion?.pagina > 1) {
        await cargarLista(paginacion.pagina - 1)
      } else {
        await cargarLista(paginacion?.pagina || 1)
      }
      obtenerDashboard()
        .then((d) => setStats({ total: d.totales.nacimientos, nacidos_vivos: d.nacimientos_salud.nacidos_vivos, por_sexo: d.nacimientos_salud.por_sexo, por_tipo_parto: d.nacimientos_salud.por_tipo_parto }))
        .catch(() => null)
      setEstado({ tipo: "ok", texto: `Registro #${reg.id} eliminado.` })
    } catch (err) {
      setEstado({ tipo: "error", texto: err.message })
    }
  }

  async function enviar(e, destino = "BORRADOR") {
    if (e?.preventDefault) e.preventDefault()
    // Un certificado ya codificado no vuelve a borrador al editar sus datos.
    const destinoFinal = form.estado_registro === "CODIFICADO" ? "CODIFICADO" : destino
    const erroresForm = validar(form, cieVersion, cieSeleccion, destinoFinal)
    setErrores(erroresForm)
    if (Object.keys(erroresForm).length) {
      setEstado({ tipo: "error", texto: "Corrija los campos marcados en rojo." })
      return
    }
    setEstado({
      tipo: "info",
      texto: destinoFinal === "BORRADOR" ? "Guardando borrador…" : "Enviando a codificación…",
    })
    try {
      const payload = {
        ...form,
        estado_registro: destinoFinal,
        peso_gramos: Number(form.peso_gramos) || null,
        talla_cm: Number(form.talla_cm) || null,
        edad_gestacional_semanas: Number(form.edad_gestacional_semanas) || null,
        madre_edad: Number(form.madre_edad),
        folio: Number(form.folio) || null,
        acta: Number(form.acta) || null,
        // El territorio de la madre y del padre son FKs; la cascada deja los ids aquí.
        madre_residencia_parroquia: form.madre_parroquia_id || null,
        madre_residencia_comunidad: form.madre_comunidad_id || null,
        padre_residencia_parroquia: form.padre_parroquia_id || null,
        padre_residencia_comunidad: form.padre_comunidad_id || null,
        version_cie: cieVersion,
        organizacion:
          usuario?.organizacion?.nivel === "CENTRO" ? usuario.organizacion.id : form.organizacion ?? null,
        cie10: cieVersion === "CIE10" ? cieSeleccion.cie10.id : null,
        cie11: cieVersion === "CIE11" ? (cieSeleccion.subgrupo ?? cieSeleccion.cie11).id : null,
        cie10_detalle: cieVersion === "CIE10" ? cieSeleccion.cie10 : null,
        cie11_detalle: cieVersion === "CIE11" ? cieSeleccion.cie11 : null,
      }
      if (editandoId) {
        await actualizarNacimiento(editandoId, payload)
        setEstado({ tipo: "ok", texto: `Registro #${editandoId} guardado como ${etiquetaEstado(destinoFinal).toLowerCase()}.` })
      } else {
        const creado = await crearNacimiento(payload)
        setEstado({ tipo: "ok", texto: `Registro creado: ${numeroVisible(creado)} #${creado.id} (${etiquetaEstado(destinoFinal).toLowerCase()}).` })
      }
      const nuevaLista = await cargarLista(paginacion?.pagina || 1)
      setLista(nuevaLista)
      obtenerDashboard()
        .then((d) => setStats({ total: d.totales.nacimientos, nacidos_vivos: d.nacimientos_salud.nacidos_vivos, por_sexo: d.nacimientos_salud.por_sexo, por_tipo_parto: d.nacimientos_salud.por_tipo_parto }))
        .catch(() => null)
      cancelarEdicion()
    } catch (err) {
      setEstado({ tipo: "error", texto: err.message })
    }
  }

  const observaciones = (col, rotulo) =>
    `${rotulo}: ${col ? `${col} ` : ""} ${stats ? Object.entries(stats[col]).map(([k, v]) => `${k}: ${v}`).join(", ") : ""}`

  const completitud = completitudLocal(form)

  /** Bloque de residencia habitual que comparten madre y padre en el certificado. */
  function ResidenciaHabitual({ quien, titulo }) {
    const prefijo = `${quien}_`
    const esExtranjero = form[`${prefijo}residencia`] === "E"
    return (
      <>
        <Campo label="Residencia habitual" htmlFor={`${prefijo}residencia`}>
          <Select
            id={`${prefijo}residencia`}
            opciones={OPCIONES.RESIDENCIA}
            value={form[`${prefijo}residencia`]}
            onChange={(e) => cambiar(`${prefijo}residencia`, e.target.value)}
          />
        </Campo>
        {esExtranjero && (
          <Campo label="País" htmlFor={`${prefijo}residencia_pais`}>
            <Input
              id={`${prefijo}residencia_pais`}
              value={form[`${prefijo}residencia_pais`]}
              onChange={(e) => cambiar(`${prefijo}residencia_pais`, e.target.value)}
            />
          </Campo>
        )}
        <Campo label={`Dirección${esExtranjero ? " en el exterior" : ""}`} htmlFor={`${prefijo}residencia_direccion`}>
          <Input
            id={`${prefijo}residencia_direccion`}
            value={form[`${prefijo}residencia_direccion`]}
            onChange={(e) => cambiar(`${prefijo}residencia_direccion`, e.target.value)}
          />
        </Campo>
        {!esExtranjero && (
          <>
<p className="ayuda" style={{ gridColumn: "1 / -1" }}>
                {titulo}: el código y la comunidad salen del árbol geográfico.
              </p>
            <SelectTerritorial
              destino={quien}
              comunidadComoLista
              valor={{
                estado: form[`${prefijo}estado`],
                municipio: form[`${prefijo}municipio`],
                parroquia: form[`${prefijo}parroquia`],
                comunidad: form[`${prefijo}comunidad`],
              }}
              onChange={(t) => setForm((f) => ({ ...f, ...t }))}
            />
          </>
        )}
      </>
    )
  }

  return (
    <div className="pagina">
      <header className="cabecera-pagina">
        <h1>Registro de Nacimientos</h1>
        <p>Certificado de Nacimiento EV-25. Los códigos CIE se validan contra el catálogo según la fecha del evento.</p>
      </header>

      {stats && (
        <div className="stats">
          <span><b>{stats.total}</b> registros</span>
          <span title={observaciones("por_sexo", "Por sexo")}><b>{stats.nacidos_vivos}</b> nacidos vivos</span>
        </div>
      )}

      {estado.tipo && (
        <div className={`aviso aviso-${estado.tipo}`} role="status">
          {estado.texto}
        </div>
      )}

      {editandoId && (
        <div className="aviso aviso-editando">
          Editando el registro de nacimiento <strong>#{editandoId}</strong>.
          <button type="button" className="btn-mini" onClick={cancelarEdicion}>
            Cancelar edición
          </button>
        </div>
      )}

      <form className="formulario" onSubmit={(e) => enviar(e, "BORRADOR")} noValidate>
        {!permisos.puede_escribir && (
          <div className="aviso aviso-info">
            Su rol (<strong>{usuario?.rol_label}</strong>) es de solo lectura: no está habilitada la carga de registros.
          </div>
        )}
        <div className="barra-estado-ev14">
          <span className={`etiqueta ${claseEstado(form.estado_registro)}`}>{etiquetaEstado(form.estado_registro)}</span>
          <span>
            Completitud EV-25: <strong>{completitud.completos}/{completitud.total}</strong> ({completitud.porcentaje} %)
          </span>
          <span className="barra-completitud" aria-hidden="true">
            <span style={{ width: `${completitud.porcentaje}%` }} />
          </span>
        </div>
        <fieldset disabled={!permisos.puede_escribir}>
        <Seccion titulo="Cabecera del certificado">
          <Campo label="Nº de la planilla impresa" htmlFor="numero_planilla">
            <Input id="numero_planilla" value={form.numero_planilla} onChange={(e) => cambiar("numero_planilla", e.target.value)} />
          </Campo>
          <Campo label="Nº correlativo" htmlFor="registro_numero" error={errores.registro_numero}>
            <Input
              id="registro_numero"
              value={form.registro_numero}
              error={errores.registro_numero}
              onChange={(e) => cambiar("registro_numero", e.target.value)}
              placeholder="NC-YYYY-XXXXXX"
            />
          </Campo>
          <Campo label="Fecha de emisión" htmlFor="fecha_emision">
            <Input id="fecha_emision" type="date" value={form.fecha_emision} onChange={(e) => cambiar("fecha_emision", e.target.value)} />
          </Campo>
          <Campo label="Tipo del nº en el certificado" htmlFor="tipo_numero_certificado">
            <Select
              id="tipo_numero_certificado"
              opciones={OPCIONES.TIPO_NUMERO_CERTIFICADO}
              value={form.tipo_numero_certificado}
              onChange={(e) => cambiar("tipo_numero_certificado", e.target.value)}
            />
          </Campo>
          <div className="grid-pares">
            <Campo label="Establecimiento" htmlFor="establecimiento">
              <Input id="establecimiento" value={form.establecimiento} onChange={(e) => cambiar("establecimiento", e.target.value)} />
            </Campo>
            <CentroSelector usuario={usuario} value={form.organizacion} onChange={(v) => cambiar("organizacion", v)} />
          </div>
          <SelectTerritorial
            valor={{ estado: form.estado, municipio: form.municipio, parroquia: form.parroquia, comunidad: form.comunidad }}
            onChange={(t) => setForm((f) => ({ ...f, ...t }))}
          />
        </Seccion>

        <Seccion titulo="Sección I. Datos del nacimiento">
          <Campo label="Nombres del niño(a)" htmlFor="nino_nombres">
            <Input id="nino_nombres" value={form.nino_nombres} onChange={(e) => cambiar("nino_nombres", e.target.value)} placeholder="Sin información" />
          </Campo>
          <Campo label="Apellidos del niño(a)" htmlFor="nino_apellidos">
            <Input id="nino_apellidos" value={form.nino_apellidos} onChange={(e) => cambiar("nino_apellidos", e.target.value)} placeholder="Sin información" />
          </Campo>
          <Campo label="Sexo" htmlFor="sexo" error={errores.sexo}>
            <Select id="sexo" opciones={OPCIONES.SEXO} value={form.sexo} onChange={(e) => cambiar("sexo", e.target.value)} />
          </Campo>
          <Campo label="Fecha de nacimiento" htmlFor="fecha_evento" error={errores.fecha_evento}>
            <Input
              id="fecha_evento"
              type="date"
              value={form.fecha_evento}
              error={errores.fecha_evento}
              onChange={(e) => cambiar("fecha_evento", e.target.value)}
            />
          </Campo>
          <Campo label="Hora de nacimiento" htmlFor="hora_nacimiento">
            <Input id="hora_nacimiento" type="time" value={form.hora_nacimiento} onChange={(e) => cambiar("hora_nacimiento", e.target.value)} />
          </Campo>
          <Campo label="Semana de gestación" htmlFor="edad_gestacional_semanas">
            <Input id="edad_gestacional_semanas" type="number" min="20" max="44" value={form.edad_gestacional_semanas} onChange={(e) => cambiar("edad_gestacional_semanas", e.target.value)} />
          </Campo>
          <Campo label="Peso al nacer (gramos)" htmlFor="peso_gramos">
            <Input id="peso_gramos" type="number" min="200" max="8000" value={form.peso_gramos} onChange={(e) => cambiar("peso_gramos", e.target.value)} />
          </Campo>
          <Campo label="Talla (cms)" htmlFor="talla_cm">
            <Input id="talla_cm" type="number" step="0.1" value={form.talla_cm} onChange={(e) => cambiar("talla_cm", e.target.value)} />
          </Campo>
          <Campo label="Nº de historia clínica" htmlFor="numero_historia_clinica">
            <Input id="numero_historia_clinica" value={form.numero_historia_clinica} onChange={(e) => cambiar("numero_historia_clinica", e.target.value)} placeholder="Sin información" />
          </Campo>
          <Campo label="Tipo de parto" htmlFor="tipo_parto">
            <Select id="tipo_parto" opciones={OPCIONES.TIPO_PARTO} value={form.tipo_parto} onChange={(e) => cambiar("tipo_parto", e.target.value)} />
          </Campo>
          <Campo label="Tipo de embarazo" htmlFor="tipo_embarazo">
            <Select id="tipo_embarazo" opciones={OPCIONES.TIPO_EMBARAZO} value={form.tipo_embarazo} onChange={(e) => cambiar("tipo_embarazo", e.target.value)} />
          </Campo>
          <Campo label="Nº gemelar" htmlFor="numero_gemelar" error={errorPartoMultiple(form)}>
            <Input id="numero_gemelar" type="number" min="1" max="4" value={form.numero_gemelar} error={errorPartoMultiple(form)} onChange={(e) => cambiar("numero_gemelar", e.target.value)} />
          </Campo>
          <p className="ayuda" style={{ gridColumn: "1 / -1" }}>
            Único no lleva número gemelar; gemelar, triple y múltiple lo exigen (2, 3 o hasta 4).
          </p>
          <Campo label="Persona que atendió el parto" htmlFor="persona_atendio_parto">
            <Select id="persona_atendio_parto" opciones={OPCIONES.PERSONA_ATENDIO} value={form.persona_atendio_parto} onChange={(e) => cambiar("persona_atendio_parto", e.target.value)} />
          </Campo>
          <Campo label="Apellidos y nombres de quien atendió el parto" htmlFor="nombre_persona_atendio">
            <Input id="nombre_persona_atendio" value={form.nombre_persona_atendio} onChange={(e) => cambiar("nombre_persona_atendio", e.target.value)} placeholder="Sin información" />
          </Campo>
          <Campo label="Sitio del nacimiento" htmlFor="sitio_nacimiento">
            <Select id="sitio_nacimiento" opciones={OPCIONES.SITIO} value={form.sitio_nacimiento} onChange={(e) => cambiar("sitio_nacimiento", e.target.value)} />
          </Campo>
          <Campo label="Apgar 1 min" htmlFor="apgar_1m">
            <Input id="apgar_1m" type="number" min="0" max="10" value={form.apgar_1m} disabled={!form.nacido_vivo} onChange={(e) => cambiar("apgar_1m", e.target.value)} />
          </Campo>
          <Campo label="Apgar 5 min" htmlFor="apgar_5m">
            <Input id="apgar_5m" type="number" min="0" max="10" value={form.apgar_5m} disabled={!form.nacido_vivo} onChange={(e) => cambiar("apgar_5m", e.target.value)} />
          </Campo>
          <label className="checkbox">
            <input type="checkbox" checked={form.nacido_vivo} onChange={(e) => cambiar("nacido_vivo", e.target.checked)} />
            Nacido vivo
          </label>
        </Seccion>

        <Seccion titulo="Sección II. Datos de la madre">
          <Campo label="Nombres" htmlFor="madre_nombres" error={errores.madre_nombres}>
            <Input id="madre_nombres" value={form.madre_nombres} error={errores.madre_nombres} onChange={(e) => cambiar("madre_nombres", e.target.value)} />
          </Campo>
          <Campo label="Apellidos" htmlFor="madre_apellidos" error={errores.madre_apellidos}>
            <Input id="madre_apellidos" value={form.madre_apellidos} error={errores.madre_apellidos} onChange={(e) => cambiar("madre_apellidos", e.target.value)} />
          </Campo>
          <Campo label="Cédula" htmlFor="madre_cedula" error={errores.madre_cedula}>
            <Input id="madre_cedula" value={form.madre_cedula} error={errores.madre_cedula} onChange={(e) => cambiarCedula("madre_cedula", "madre_nacionalidad", e.target.value)} placeholder="V-12345678" />
          </Campo>
          <Campo label="Edad" htmlFor="madre_edad" error={errores.madre_edad}>
            <Input id="madre_edad" type="number" min="10" max="60" value={form.madre_edad} error={errores.madre_edad} onChange={(e) => cambiar("madre_edad", e.target.value)} />
          </Campo>
          <Campo label="Ocupación" htmlFor="madre_ocupacion">
            <Input id="madre_ocupacion" value={form.madre_ocupacion} onChange={(e) => cambiar("madre_ocupacion", e.target.value)} placeholder="Sin información" />
          </Campo>
          <Campo label="Estado civil" htmlFor="madre_estado_civil">
            <Select id="madre_estado_civil" opciones={OPCIONES.ESTADO_CIVIL} value={form.madre_estado_civil} onChange={(e) => cambiar("madre_estado_civil", e.target.value)} />
          </Campo>
          <Campo label="Nacionalidad" htmlFor="madre_nacionalidad">
            <Select id="madre_nacionalidad" opciones={OPCIONES.NACIONALIDAD} value={form.madre_nacionalidad} onChange={(e) => cambiar("madre_nacionalidad", e.target.value)} />
          </Campo>
          <Campo label="Nº de pasaporte u otra identificación" htmlFor="madre_pasaporte">
            <Input id="madre_pasaporte" value={form.madre_pasaporte} onChange={(e) => cambiar("madre_pasaporte", e.target.value)} />
          </Campo>
          <ResidenciaHabitual quien="madre" titulo="Residencia habitual de la madre" />
        </Seccion>

        <Seccion titulo="Sección III. Datos del padre (opcional)">
          <label className="checkbox" style={{ gridColumn: "1 / -1" }}>
            <input
              type="checkbox"
              checked={form.padre_no_declarado}
              onChange={(e) => cambiar("padre_no_declarado", e.target.checked)}
            />
            Padre no declarado (se registra el certificado sin los datos del padre)
          </label>
          <fieldset className="subbloque" disabled={form.padre_no_declarado}>
            <Campo label="Nombres" htmlFor="padre_nombres">
              <Input id="padre_nombres" value={form.padre_nombres} onChange={(e) => cambiar("padre_nombres", e.target.value)} />
            </Campo>
            <Campo label="Apellidos" htmlFor="padre_apellidos">
              <Input id="padre_apellidos" value={form.padre_apellidos} onChange={(e) => cambiar("padre_apellidos", e.target.value)} />
            </Campo>
            <Campo label="Cédula" htmlFor="padre_cedula">
              <Input id="padre_cedula" value={form.padre_cedula} onChange={(e) => cambiarCedula("padre_cedula", "padre_nacionalidad", e.target.value)} placeholder="V-12345678" />
            </Campo>
            <Campo label="Ocupación" htmlFor="padre_ocupacion">
              <Input id="padre_ocupacion" value={form.padre_ocupacion} onChange={(e) => cambiar("padre_ocupacion", e.target.value)} placeholder="Sin información" />
            </Campo>
            <Campo label="Nacionalidad" htmlFor="padre_nacionalidad">
              <Select id="padre_nacionalidad" opciones={OPCIONES.NACIONALIDAD} value={form.padre_nacionalidad} onChange={(e) => cambiar("padre_nacionalidad", e.target.value)} />
            </Campo>
            <Campo label="Nº de pasaporte u otra identificación" htmlFor="padre_pasaporte">
              <Input id="padre_pasaporte" value={form.padre_pasaporte} onChange={(e) => cambiar("padre_pasaporte", e.target.value)} />
            </Campo>
            <ResidenciaHabitual quien="padre" titulo="Residencia habitual del padre" />
          </fieldset>
        </Seccion>

        <Seccion titulo="Sección IV. Registro civil">
          <Campo label="Libro" htmlFor="libro">
            <Input id="libro" value={form.libro} onChange={(e) => cambiar("libro", e.target.value)} />
          </Campo>
          <Campo label="Folio" htmlFor="folio">
            <Input id="folio" type="number" value={form.folio} onChange={(e) => cambiar("folio", e.target.value)} />
          </Campo>
          <Campo label="Acta" htmlFor="acta">
            <Input id="acta" type="number" value={form.acta} onChange={(e) => cambiar("acta", e.target.value)} />
          </Campo>
          <Campo label="Fecha de inscripción" htmlFor="fecha_registro">
            <Input id="fecha_registro" type="date" value={form.fecha_registro} onChange={(e) => cambiar("fecha_registro", e.target.value)} />
          </Campo>
          <Campo label="Nombre del registro civil" htmlFor="registro_civil_nombre">
            <Input id="registro_civil_nombre" value={form.registro_civil_nombre} onChange={(e) => cambiar("registro_civil_nombre", e.target.value)} />
          </Campo>
          <Campo label="Apellidos y nombres del registrador civil" htmlFor="registrador_civil_nombres">
            <Input id="registrador_civil_nombres" value={form.registrador_civil_nombres} onChange={(e) => cambiar("registrador_civil_nombres", e.target.value)} />
          </Campo>
          <Campo label="Cédula del registrador civil" htmlFor="registrador_civil_cedula">
            <Input id="registrador_civil_cedula" value={form.registrador_civil_cedula} onChange={(e) => cambiar("registrador_civil_cedula", e.target.value)} />
          </Campo>
        </Seccion>

        <Seccion titulo="Responsable de la certificación">
          <Campo label="Nombre" htmlFor="certificador_nombres">
            <Input id="certificador_nombres" value={form.certificador_nombres} onChange={(e) => cambiar("certificador_nombres", e.target.value)} />
          </Campo>
          <Campo label="Cédula" htmlFor="certificador_cedula">
            <Input id="certificador_cedula" value={form.certificador_cedula} onChange={(e) => cambiar("certificador_cedula", e.target.value)} />
          </Campo>
          <Campo label="Cargo" htmlFor="certificador_cargo">
            <Input id="certificador_cargo" value={form.certificador_cargo} onChange={(e) => cambiar("certificador_cargo", e.target.value)} />
          </Campo>
          <Campo label="Nº MSDS" htmlFor="certificador_matricula_mpps">
            <Input id="certificador_matricula_mpps" value={form.certificador_matricula_mpps} onChange={(e) => cambiar("certificador_matricula_mpps", e.target.value)} />
          </Campo>
          <Campo label="Director del establecimiento" htmlFor="director_establecimiento">
            <Input id="director_establecimiento" value={form.director_establecimiento} onChange={(e) => cambiar("director_establecimiento", e.target.value)} />
          </Campo>
        </Seccion>

        <SeccionCIE
          titulo="Clasificación CIE (morbilidad o condición del recién nacido)"
          etiqueta="Diagnóstico / Condición"
          fechaEvento={form.fecha_evento}
          version={cieVersion}
          setVersion={setCieVersion}
          versionManual={versionManual}
          setVersionManual={setVersionManual}
          seleccion={cieSeleccion}
          setSeleccion={setCieSeleccion}
          error={errores.cie}
        />

        </fieldset>

        <div className="pie-form">
          <Boton type="button" disabled={!permisos.puede_escribir} onClick={(e) => enviar(e, "BORRADOR")}>
            Guardar borrador
          </Boton>
          <Boton type="button" disabled={!permisos.puede_escribir} onClick={(e) => enviar(e, "EN_CODIFICACION")}>
            Guardar y enviar a codificación
          </Boton>
          <span className="ayuda">
            El borrador permite avanzar por partes; enviar a codificación exige la identificación mínima del EV-25.
            El CIE del recién nacido no es una causa de muerte: se valida contra el catálogo según la fecha.
          </span>
        </div>
      </form>

      <section className="lista">
        <div className="cabecera-lista">
          <h2>Registros ({paginacion?.total ?? lista.length})</h2>
          <div className="selector-anio">
            <label className="caja">
              <input
                type="checkbox"
                checked={soloSospechosos}
                onChange={(e) => {
                  const v = e.target.checked
                  setSoloSospechosos(v)
                  cargarLista(1, { sospechosos: v })
                }}
              />
              Solo con datos sospechosos
            </label>
            <label htmlFor="anio-nacimientos">Año</label>
            <select
              id="anio-nacimientos"
              value={anioLista}
              onChange={(e) => {
                const v = e.target.value === "todos" ? "todos" : Number(e.target.value)
                setAnioLista(v)
                cargarLista(1, { anio: v })
              }}
            >
              {ANIOS_DISPONIBLES.map((a) => (
                <option key={a} value={a}>
                  {a}
                </option>
              ))}
              <option value="todos">Todos los años</option>
            </select>
          </div>
        </div>

        <div className="buscador-nacimientos">
          <Campo label="Buscar por Nº de planilla/registro, cédula o nombres" htmlFor="nac-q">
            <Input
              id="nac-q"
              value={q}
              onChange={(e) => setQ(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter") {
                  e.preventDefault()
                  cargarLista(1, { q: e.currentTarget.value })
                }
              }}
              placeholder="PL-0001, NC-2026-000003, V-12345678, Pérez…"
            />
          </Campo>
          <Campo label="Estado del registro" htmlFor="nac-estado">
            <select
              id="nac-estado"
              value={estadoFiltro}
              onChange={(e) => {
                setEstadoFiltro(e.target.value)
                cargarLista(1, { estado: e.target.value })
              }}
            >
              <option value="">Todos</option>
              {ESTADOS_REGISTRO.map(([valor, rotulo]) => (
                <option key={valor} value={valor}>
                  {rotulo}
                </option>
              ))}
            </select>
          </Campo>
          <Boton type="button" onClick={() => cargarLista(1, { q })}>
            Buscar
          </Boton>
        </div>

        <table>
          <thead>
            <tr>
              <th>Nº planilla</th>
              <th>Fecha</th>
              <th>Niño(a)</th>
              <th>Sexo</th>
              <th>Peso</th>
              <th>Parto</th>
              <th>Madre (cédula)</th>
              <th>Estado</th>
              <th>Centro</th>
              <th>CIE</th>
              <th>Acciones</th>
            </tr>
          </thead>
          <tbody>
            {lista.map((r) => (
              <tr key={r.id}>
                <td>
                  {numeroVisible(r)}
                  {tieneAmbosNumeros(r) && (
                    <span className="ref-secundaria">{numeroRegistro(r)}</span>
                  )}
                </td>
                <td>{r.fecha_evento}</td>
                <td>
                  {[r.nino_nombres, r.nino_apellidos].filter(Boolean).join(" ") || "—"}
                </td>
                <td>{r.sexo_label || r.sexo}</td>
                <td>{r.peso_gramos ? `${r.peso_gramos} g` : "—"}</td>
                <td>{r.tipo_parto_label || r.tipo_parto}</td>
                <td>{r.madre_cedula}</td>
                <td>
                  <span className={`etiqueta ${claseEstado(r.estado_registro)}`}>{etiquetaEstado(r.estado_registro)}</span>
                </td>
                <td>{r.organizacion_nombre || "—"}</td>
                <td>
                  {r.cie10_detalle
                    ? `${r.cie10_detalle.codigo} (CIE-10)`
                    : r.cie11_detalle
                      ? `${r.cie11_detalle.codigo} (CIE-11)`
                      : "—"}
                </td>
                <td className="acciones">
                  {permisos.puede_editar && (
                    <button type="button" className="btn-mini" onClick={() => cargarEdicion(r)}>
                      Editar
                    </button>
                  )}
                  {permisos.puede_eliminar && (
                    <button type="button" className="btn-mini peligro" onClick={() => borrar(r)}>
                      Eliminar
                    </button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        {paginacion && (
          <div className="paginacion">
            <button
              type="button"
              className="btn-mini"
              disabled={paginacion.pagina <= 1}
              onClick={() => cargarLista(paginacion.pagina - 1)}
            >
              ‹ Anterior
            </button>
            <span>
              Página {paginacion.pagina} de {paginacion.paginas}
            </span>
            <button
              type="button"
              className="btn-mini"
              disabled={paginacion.pagina >= paginacion.paginas}
              onClick={() => cargarLista(paginacion.pagina + 1)}
            >
              Siguiente ›
            </button>
          </div>
        )}
      </section>
    </div>
  )
}