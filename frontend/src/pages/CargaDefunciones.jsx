import { useEffect, useState } from "react"
import { actualizarDefuncion, crearDefuncion, eliminarDefuncion, listarDefunciones, obtenerConfiguracion } from "../api/sisv"
import SeccionCIE from "../components/SeccionCIE"
import SelectTerritorial from "../components/SelectTerritorial"
import CentroSelector from "../components/CentroSelector"
import { Boton, Campo, Input, Seccion, Select, TextArea } from "../components/ui"
import { SELECCION_CIE_VACIA, seleccionDesdeRegistro, useVersionCIE, validarCIE } from "../utils/cie"
import {
  ESTADOS_CIERRE,
  ESTADOS_REGISTRO,
  claseEstado,
  completitudLocal,
  etiquetaEstado,
  lineasDesdeRegistro,
  lineasVacias,
  payloadLineas,
  seccionesVisibles,
  sincronizarPlanos,
  validarCierreDefuncion,
} from "../utils/defuncion"
import { numeroRegistro, numeroVisible, tieneAmbosNumeros } from "../utils/numero"

const VACIO = {
  registro_numero: "",
  lote_id: "",
  fecha_evento: "",
  hora_defuncion: "",
  fallecido_nombres: "",
  fallecido_apellidos: "",
  fallecido_cedula: "",
  sexo: "",
  fecha_nacimiento: "",
  lugar_defuncion: "ESTABLECIMIENTO",
  establecimiento: "",
  estado: "",
  municipio: "",
  parroquia: "",
  comunidad: "",
  organizacion: null,
  causa_directa: "",
  embarazo_o_puerperio: false,
  autopsia: false,
  embalsamado: false,
  certificador_nombres: "",
  certificador_cedula: "",

  nacionalidad: "",
  segundo_apellido: "",
  segundo_nombre: "",
  edad_ignorada: false,
  lugar_nacimiento: "",
  nacimiento_exterior: false,
  estado_civil: "",
  profesion: "",
  ocupacion_lugar_trabajo: "",
  sabe_leer_escribir: "",
  residencia_habitual: "",
  asistencia_medica: "",

  es_muerte_fetal: false,
  peso_nacer_gramos: "",
  edad_gestacional_semanas: "",
  tipo_embarazo: "",
  tipo_parto: "",
  asistencia_parto: "",
  madre_apellidos: "",
  madre_nombres: "",
  madre_cedula: "",
  madre_numero_gestas: "",
  madre_fecha_ultima_gesta: "",
  madre_embarazada: "",
  madre_puerperio: "",

  manera_de_morir: "",
  fecha_hecho_violento: "",
  hora_hecho_violento: "",
  descripcion_hecho_violento: "",

  causa_antecedentes: "",
  otros_estados_patologicos: "",
  diagnostico_examen_cadaver: false,
  diagnostico_examen_laboratorio: false,
  diagnostico_historia_clinica: false,
  diagnostico_interrogatorio_familiar: false,
  cirugia: false,
  fecha_ultima_cirugia: "",
  descripcion_cirugia: "",
  intervalo_enf_muerte: "",
  correo_contacto: "",
  matricula_mpps: "",

  registro_civil_nombre: "",
  folio_defuncion: "",
  numero_acta_defuncion: "",
  numero_certificado: "",
  fecha_registro: "",
  declarante_nombres: "",
  declarante_cedula: "",
  declarante_nacionalidad: "",
  registrador_civil_nombres: "",
  registrador_civil_cedula: "",
  registrador_civil_nacionalidad: "",
  registro_civil_entidad: "",
  padre_fallecido_nombres: "",
  padre_fallecido_cedula: "",
  gaceta: "",
  resolucion: "",

  etnia: "",
  edad: "",
  edad_unidad: "",
  nacimiento_entidad: "",
  nacimiento_pais: "",
  sitio_ocurrencia: "",
  area_ocurrencia: "",
  codigo_comunidad: "",
  ubicacion_geografica: "",
  partida_tomo: "",
  partida_folio: "",
  partida_libro: "",
  partida_acta: "",

  fertil_numero_gestas: "",
  fertil_fecha_ultima_gesta: "",
  fertil_estaba_embarazada: "",
  fertil_puerperio: "",
  fertil_contribuyo_muerte: "",
  fertil_nacidos_vivos: "",
  fertil_nacidos_fallecidos: "",
  fertil_muertes_fetales: "",
  fertil_abortos: "",

  causa_descrita_medico: "",
  causa_aplicando_reglas: "",
  causa_primera_parte: "",
  causa_segunda_parte: "",
  diagnostico_otro: "",
  direccion_medico: "",
  telefono_medico: "",
  cargo_medico: "",
  tipo_certificacion: "",

  destino_cadaver: "",
  numero_permiso: "",
}

const ANIO_ACTUAL = new Date().getFullYear()
const ANIOS_DISPONIBLES = Array.from({ length: ANIO_ACTUAL - 2018 }, (_, i) => ANIO_ACTUAL - i)

const REQUERIDOS = ["registro_numero", "fecha_evento", "fallecido_nombres", "fallecido_apellidos", "sexo"]

const OPCIONES = {
  SEXO: [
    ["F", "Femenino"],
    ["M", "Masculino"],
    ["I", "Indeterminado"],
  ],
  LUGAR: [
    ["ESTABLECIMIENTO", "Establecimiento de salud"],
    ["DOMICILIO", "Domicilio"],
    ["VIA_PUBLICA", "Vía pública"],
    ["OTRO", "Otro"],
  ],
  NACIONALIDAD: [
    ["", "—"],
    ["V", "Venezolana"],
    ["E", "Extranjera"],
    ["P", "Pasaporte"],
    ["I", "Ignorado"],
    ["O", "Otra"],
  ],
  ESTADO_CIVIL: [
    ["", "—"],
    ["SOLTERO", "Soltero(a)"],
    ["CASADO", "Casado(a)"],
    ["VIUDO", "Viudo(a)"],
    ["DIVORCIADO", "Divorciado(a)"],
    ["UNIDO", "Unido(a)"],
    ["SEPARADO", "Separado(a)"],
  ],
  SI_NO_IGNORADO: [
    ["", "—"],
    ["SI", "Sí"],
    ["NO", "No"],
    ["IGNORADO", "Ignorado"],
  ],
  TIPO_EMBARAZO: [
    ["", "—"],
    ["UNICO", "Único"],
    ["MULTIPLE", "Múltiple"],
  ],
  TIPO_PARTO: [
    ["", "—"],
    ["VAGINAL", "Vaginal"],
    ["CESAREA", "Cesárea"],
    ["INSTRUMENTAL", "Instrumental"],
    ["OTRO", "Otro"],
  ],
  PERIODO_PUERPERIO: [
    ["", "—"],
    ["NIUNA", "No corresponde"],
    ["DENTRO42D", "Dentro de 42 días"],
    ["DENTRO12M", "Dentro de 12 meses"],
    ["IGNORADO", "Ignorado"],
  ],
  MANERA_DE_MORIR: [
    ["", "—"],
    ["ENFERMEDAD", "Enfermedad"],
    ["ACCIDENTE", "Accidente"],
    ["AGRESION", "Agresión"],
    ["AUTOINFLIGIDA", "Autoinfligida"],
    ["NO_DETERMINADA", "No determinada"],
    ["ESTUDIO_FORENSE", "Estudio forense"],
  ],
  EDAD_UNIDAD: [
    ["", "—"],
    ["ANIOS", "Años"],
    ["MESES", "Meses"],
    ["DIAS", "Días"],
  ],
  AREA_OCURRENCIA: [
    ["", "—"],
    ["RESIDENCIAL", "Residencial"],
    ["DEPORTE", "Área de deporte y atletismo"],
    ["COMERCIO", "Comercio y áreas de servicio"],
    ["ESCUELAS", "Instalación o área pública / escuelas"],
    ["CALLES", "Calles o carreteras"],
    ["GRANJA", "Granja"],
    ["INDUSTRIAL", "Área industrial o de construcción"],
    ["OTRO", "Otro"],
  ],
  TIPO_CERTIFICACION: [
    ["", "—"],
    ["MEDICA", "Médica"],
    ["NO_MEDICA", "No médica"],
    ["OTRO", "Otra"],
  ],
  DESTINO_CADAVER: [
    ["", "—"],
    ["INHUMACION", "Inhumación"],
    ["CREMACION", "Cremación"],
  ],
}

function validar(form, cieVersion, cieSeleccion, lineas, destino = "BORRADOR") {
  const errores = {}
  for (const campo of REQUERIDOS) {
    if (!String(form[campo] ?? "").trim()) {
      errores[campo] = "Campo obligatorio"
    }
  }
  const errorCie = validarCIE(cieVersion, cieSeleccion)
  if (errorCie) errores.cie = errorCie
  if (ESTADOS_CIERRE.includes(destino)) {
    Object.assign(errores, validarCierreDefuncion(form, lineas))
  }
  return errores
}

function mostrarCIE(r) {
  if (r.cie10_detalle) return `${r.cie10_detalle.codigo} (CIE-10)`
  if (r.cie11_detalle) return `${r.cie11_detalle.codigo} (CIE-11)`
  return "—"
}

// Editor de las líneas del EV-14: Parte I (a–d) y Parte II (1–4). El texto plano
// de la cabecera se sincroniza al guardar para no romper reportes ni importaciones.
function EditorCausas({ lineas, cambiarLinea, errores }) {
  const grupos = [
    ["I", "Parte I — cadena causal (a, b, c, d)", ["a", "b", "c", "d"]],
    ["II", "Parte II — otros estados patológicos (1 a 4)", ["1", "2", "3", "4"]],
  ]
  return (
    <>
      {grupos.map(([parte, titulo, numeros]) => (
        <div key={parte} className="lineas-causa bloque-completo">
          <h3 className="subseccion">{titulo}</h3>
          {numeros.map((numero) => {
            const linea = lineas.find((l) => l.parte === parte && l.linea === numero)
            if (!linea) return null
            const error = parte === "I" && numero === "a" ? errores.causa_directa : undefined
            return (
              <div key={`${parte}-${numero}`} className="linea-causa">
                <div className="linea-cabecera">
                  <span className="linea-etiqueta">{parte}-{numero}</span>
                  {linea.es_causa_basica && <span className="etiqueta basica">Causa básica confirmada</span>}
                </div>
                <Campo label={`Causa (línea ${numero})`} htmlFor={`causa-${parte}-${numero}`} error={error}>
                  <TextArea
                    id={`causa-${parte}-${numero}`}
                    rows={2}
                    value={linea.texto_medico}
                    error={error}
                    onChange={(e) => cambiarLinea(parte, numero, "texto_medico", e.target.value)}
                    placeholder={parte === "I" && numero === "a" ? "Causa inmediata" : ""}
                  />
                </Campo>
                <Campo label="Código CIE / clúster (opcional)" htmlFor={`cluster-${parte}-${numero}`}>
                  <Input
                    id={`cluster-${parte}-${numero}`}
                    value={linea.codigo_cluster}
                    onChange={(e) => cambiarLinea(parte, numero, "codigo_cluster", e.target.value)}
                    placeholder="5C70.0, 5A11/BA41.Z…"
                  />
                </Campo>
              </div>
            )
          })}
        </div>
      ))}
    </>
  )
}

export default function CargaDefunciones({ usuario }) {
  const permisos = usuario?.permisos || {}
  const [form, setForm] = useState(VACIO)
  const [lineas, setLineas] = useState(lineasVacias)
  const [estadoRegistro, setEstadoRegistro] = useState("BORRADOR")
  const secciones = seccionesVisibles(form)
  const sexoFemenino = form.sexo === "F"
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
  const [soloPendientes, setSoloPendientes] = useState(false)
  const [soloSospechosos, setSoloSospechosos] = useState(false)
  const [q, setQ] = useState("")
  const [estadoFiltro, setEstadoFiltro] = useState("")
  const [editandoId, setEditandoId] = useState(null)

  const completitud = completitudLocal(form, lineas)

  async function cargarLista(pagina = 1, opciones = {}) {
    const {
      anio = anioLista,
      pendientes = soloPendientes,
      sospechosos = soloSospechosos,
      q: texto = q,
      estado: estadoSel = estadoFiltro,
    } = opciones
    try {
      const resp = await listarDefunciones({
        pagina,
        por_pagina: 100,
        anio,
        ...(pendientes ? { pendientes: 1 } : {}),
        ...(sospechosos ? { sospechosos: 1 } : {}),
        ...(texto.trim() ? { q: texto.trim() } : {}),
        ...(estadoSel ? { estado_registro: estadoSel } : {}),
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

  function cambiarLinea(parte, linea, campo, valor) {
    setLineas((actual) =>
      actual.map((l) =>
        l.parte === parte && l.linea === linea ? { ...l, [campo]: valor } : l,
      ),
    )
  }

  function cancelarEdicion() {
    setEditandoId(null)
    setForm(VACIO)
    setLineas(lineasVacias())
    setEstadoRegistro("BORRADOR")
    setErrores({})
    setEstado({ tipo: "", texto: "" })
    setCieSeleccion(SELECCION_CIE_VACIA)
    setCieVersion("CIE11")
    setVersionManual(false)
  }

  async function cargarEdicion(reg) {
    const formCargado = { ...VACIO, ...reg }
    setForm(formCargado)
    setLineas(lineasDesdeRegistro(reg))
    setEstadoRegistro(reg.estado_registro || "BORRADOR")
    setEditandoId(reg.id)
    setErrores({})
    setEstado({ tipo: "info", texto: `Editando certificado #${reg.id}.` })
    setCieVersion(reg.version_cie || "CIE11")
    setVersionManual(true)
    setCieSeleccion(await seleccionDesdeRegistro(reg))
    window.scrollTo({ top: 0, behavior: "smooth" })
  }

  async function borrar(reg) {
    if (!window.confirm(`¿Eliminar el certificado #${reg.id} (${numeroVisible(reg)})?`)) return
    try {
      await eliminarDefuncion(reg.id)
      if (lista.length === 1 && paginacion?.pagina > 1) {
        await cargarLista(paginacion.pagina - 1)
      } else {
        await cargarLista(paginacion?.pagina || 1)
      }
      setEstado({ tipo: "ok", texto: `Certificado #${reg.id} eliminado.` })
    } catch (err) {
      setEstado({ tipo: "error", texto: err.message })
    }
  }

  async function enviar(e, destino = "BORRADOR") {
    if (e?.preventDefault) e.preventDefault()
    // Un certificado ya codificado no vuelve a borrador al editar sus líneas.
    const destinoFinal = estadoRegistro === "CODIFICADO" ? "CODIFICADO" : destino
    const erroresForm = validar(form, cieVersion, cieSeleccion, lineas, destinoFinal)
    setErrores(erroresForm)
    if (Object.keys(erroresForm).length) {
      setEstado({ tipo: "error", texto: "Corrija los campos marcados en rojo." })
      return
    }
    setEstado({ tipo: "info", texto: destinoFinal === "BORRADOR" ? "Guardando borrador…" : "Enviando a codificación…" })
    try {
      const payload = {
        ...form,
        ...sincronizarPlanos(lineas, form),
        causas_detalle: payloadLineas(lineas),
        estado_registro: destinoFinal,
        version_cie: cieVersion,
        organizacion:
          usuario?.organizacion?.nivel === "CENTRO" ? usuario.organizacion.id : form.organizacion ?? null,
        cie10: cieVersion === "CIE10" ? cieSeleccion.cie10.id : null,
        cie11: cieVersion === "CIE11" ? cieSeleccion.cie11.id : null,
        cie10_detalle: cieVersion === "CIE10" ? cieSeleccion.cie10 : null,
        cie11_detalle: cieVersion === "CIE11" ? cieSeleccion.cie11 : null,
      }
      if (editandoId) {
        await actualizarDefuncion(editandoId, payload)
        setEstado({ tipo: "ok", texto: `Certificado #${editandoId} guardado como ${etiquetaEstado(destinoFinal).toLowerCase()}.` })
      } else {
        const creado = await crearDefuncion(payload)
        setEstado({ tipo: "ok", texto: `Certificado creado: ${numeroVisible(creado)} #${creado.id}` })
      }
      setLista(await cargarLista(paginacion?.pagina || 1))
      cancelarEdicion()
    } catch (err) {
      setEstado({ tipo: "error", texto: err.message })
    }
  }

  return (
    <div className="pagina">
      <header className="cabecera-pagina">
        <h1>Registro de Defunciones</h1>
        <p>Certificado de Defunción (EV-14) - SISV. La causa básica se clasifica contra CIE-10 (histórico) o CIE-11 (actual) según la fecha.</p>
        <div className="barra-estado-ev14">
          <span className={`etiqueta ${claseEstado(estadoRegistro)}`}>{etiquetaEstado(estadoRegistro)}</span>
          <span className="ayuda">
            Completitud EV-14: <strong>{completitud.completos}/{completitud.total}</strong> ({completitud.porcentaje} %)
          </span>
          <span className="barra-completitud" aria-hidden="true">
            <span style={{ width: `${completitud.porcentaje}%` }} />
          </span>
        </div>
      </header>

      {estado.tipo && (
        <div className={`aviso aviso-${estado.tipo}`} role="status">
          {estado.texto}
        </div>
      )}

      {editandoId && (
        <div className="aviso aviso-editando">
          Editando el certificado de defunción <strong>#{editandoId}</strong>.
          <button type="button" className="btn-mini" onClick={cancelarEdicion}>
            Cancelar edición
          </button>
        </div>
      )}

      <form className="formulario" onSubmit={(e) => enviar(e, "BORRADOR")} noValidate>
        {!permisos.puede_escribir && (
          <div className="aviso aviso-info">
            Su rol (<strong>{usuario?.rol_label}</strong>) es de solo lectura: no está habilitada la carga de certificados.
          </div>
        )}
        <fieldset disabled={!permisos.puede_escribir}>
        <Seccion titulo="1. Certificado de defunción">
          <Campo label="Nº de certificado" htmlFor="registro_numero" error={errores.registro_numero}>
            <Input
              id="registro_numero"
              value={form.registro_numero}
              error={errores.registro_numero}
              onChange={(e) => cambiar("registro_numero", e.target.value)}
              placeholder="DEF-YYYY-XXXXXX"
            />
          </Campo>
          <Campo label="Lote de carga (opcional)" htmlFor="lote_id">
            <Input id="lote_id" value={form.lote_id} onChange={(e) => cambiar("lote_id", e.target.value)} />
          </Campo>
          <Campo label="Fecha de defunción" htmlFor="fecha_evento" error={errores.fecha_evento}>
            <Input
              id="fecha_evento"
              type="date"
              value={form.fecha_evento}
              error={errores.fecha_evento}
              onChange={(e) => cambiar("fecha_evento", e.target.value)}
            />
          </Campo>
          <Campo label="Hora" htmlFor="hora_defuncion">
            <Input id="hora_defuncion" type="time" value={form.hora_defuncion} onChange={(e) => cambiar("hora_defuncion", e.target.value)} />
          </Campo>
          <Campo label="Lugar de defunción" htmlFor="lugar_defuncion">
            <Select id="lugar_defuncion" opciones={OPCIONES.LUGAR} value={form.lugar_defuncion} onChange={(e) => cambiar("lugar_defuncion", e.target.value)} />
          </Campo>
          <Campo label="Establecimiento" htmlFor="establecimiento">
            <Input id="establecimiento" value={form.establecimiento} onChange={(e) => cambiar("establecimiento", e.target.value)} />
          </Campo>
          <SelectTerritorial
            valor={{ estado: form.estado, municipio: form.municipio, parroquia: form.parroquia, comunidad: form.comunidad }}
            onChange={(t) => setForm((f) => ({ ...f, ...t }))}
          />
          <Campo label="Sitio donde ocurrió la muerte" htmlFor="sitio_ocurrencia">
            <Input id="sitio_ocurrencia" value={form.sitio_ocurrencia} onChange={(e) => cambiar("sitio_ocurrencia", e.target.value)} placeholder="Hospital, clínica, calle…" />
          </Campo>
          <Campo label="Área donde ocurrió" htmlFor="area_ocurrencia">
            <Select id="area_ocurrencia" opciones={OPCIONES.AREA_OCURRENCIA} value={form.area_ocurrencia} onChange={(e) => cambiar("area_ocurrencia", e.target.value)} />
          </Campo>
          <Campo label="Código de la comunidad" htmlFor="codigo_comunidad">
            <Input id="codigo_comunidad" value={form.codigo_comunidad} onChange={(e) => cambiar("codigo_comunidad", e.target.value)} />
          </Campo>
          <Campo label="Ubicación geográfica" htmlFor="ubicacion_geografica">
            <Input id="ubicacion_geografica" value={form.ubicacion_geografica} onChange={(e) => cambiar("ubicacion_geografica", e.target.value)} />
          </Campo>
          <h3 className="subseccion">Datos de la partida de nacimiento (si no está cedulado)</h3>
          <Campo label="Tomo" htmlFor="partida_tomo">
            <Input id="partida_tomo" value={form.partida_tomo} onChange={(e) => cambiar("partida_tomo", e.target.value)} />
          </Campo>
          <Campo label="Folio" htmlFor="partida_folio">
            <Input id="partida_folio" value={form.partida_folio} onChange={(e) => cambiar("partida_folio", e.target.value)} />
          </Campo>
          <Campo label="Libro" htmlFor="partida_libro">
            <Input id="partida_libro" value={form.partida_libro} onChange={(e) => cambiar("partida_libro", e.target.value)} />
          </Campo>
          <Campo label="Acta" htmlFor="partida_acta">
            <Input id="partida_acta" value={form.partida_acta} onChange={(e) => cambiar("partida_acta", e.target.value)} />
          </Campo>
        </Seccion>

        <Seccion titulo="2. Sección I — Identificación del fallecido(a)">
          <Campo label="Primer nombre" htmlFor="fallecido_nombres" error={errores.fallecido_nombres}>
            <Input id="fallecido_nombres" value={form.fallecido_nombres} error={errores.fallecido_nombres} onChange={(e) => cambiar("fallecido_nombres", e.target.value)} />
          </Campo>
          <Campo label="Segundo nombre" htmlFor="segundo_nombre">
            <Input id="segundo_nombre" value={form.segundo_nombre} onChange={(e) => cambiar("segundo_nombre", e.target.value)} />
          </Campo>
          <Campo label="Primer apellido" htmlFor="fallecido_apellidos" error={errores.fallecido_apellidos}>
            <Input id="fallecido_apellidos" value={form.fallecido_apellidos} error={errores.fallecido_apellidos} onChange={(e) => cambiar("fallecido_apellidos", e.target.value)} />
          </Campo>
          <Campo label="Segundo apellido" htmlFor="segundo_apellido">
            <Input id="segundo_apellido" value={form.segundo_apellido} onChange={(e) => cambiar("segundo_apellido", e.target.value)} />
          </Campo>
          <Campo label="Nacionalidad" htmlFor="nacionalidad">
            <Select id="nacionalidad" opciones={OPCIONES.NACIONALIDAD} value={form.nacionalidad} onChange={(e) => cambiar("nacionalidad", e.target.value)} />
          </Campo>
          <Campo label="Cédula / documento (opcional)" htmlFor="fallecido_cedula">
            <Input id="fallecido_cedula" value={form.fallecido_cedula} onChange={(e) => cambiar("fallecido_cedula", e.target.value)} placeholder="V-12345678" />
          </Campo>
          <Campo label="Sexo" htmlFor="sexo" error={errores.sexo}>
            <Select id="sexo" opciones={OPCIONES.SEXO} value={form.sexo} onChange={(e) => cambiar("sexo", e.target.value)} />
          </Campo>
          <Campo label="Etnia" htmlFor="etnia">
            <Input id="etnia" value={form.etnia} onChange={(e) => cambiar("etnia", e.target.value)} />
          </Campo>
          <Campo label="Fecha de nacimiento" htmlFor="fecha_nacimiento">
            <Input id="fecha_nacimiento" type="date" value={form.fecha_nacimiento} onChange={(e) => cambiar("fecha_nacimiento", e.target.value)} />
          </Campo>
          <label className="checkbox">
            <input type="checkbox" checked={form.edad_ignorada} onChange={(e) => cambiar("edad_ignorada", e.target.checked)} />
            Edad ignorada
          </label>
          <Campo label="Edad" htmlFor="edad">
            <Input id="edad" type="number" min="0" value={form.edad} disabled={form.edad_ignorada} onChange={(e) => cambiar("edad", e.target.value)} />
          </Campo>
          <Campo label="Unidad de la edad" htmlFor="edad_unidad">
            <Select id="edad_unidad" opciones={OPCIONES.EDAD_UNIDAD} value={form.edad_unidad} disabled={form.edad_ignorada} onChange={(e) => cambiar("edad_unidad", e.target.value)} />
          </Campo>
          <Campo label="Lugar de nacimiento" htmlFor="lugar_nacimiento">
            <Input id="lugar_nacimiento" value={form.lugar_nacimiento} onChange={(e) => cambiar("lugar_nacimiento", e.target.value)} />
          </Campo>
          <label className="checkbox">
            <input type="checkbox" checked={form.nacimiento_exterior} onChange={(e) => cambiar("nacimiento_exterior", e.target.checked)} />
            Nacimiento en el exterior
          </label>
          <Campo label="Entidad federal de nacimiento" htmlFor="nacimiento_entidad">
            <Input id="nacimiento_entidad" value={form.nacimiento_entidad} disabled={form.nacimiento_exterior} onChange={(e) => cambiar("nacimiento_entidad", e.target.value)} />
          </Campo>
          <Campo label="País de nacimiento (exterior)" htmlFor="nacimiento_pais">
            <Input id="nacimiento_pais" value={form.nacimiento_pais} disabled={!form.nacimiento_exterior} onChange={(e) => cambiar("nacimiento_pais", e.target.value)} />
          </Campo>
          <Campo label="Estado civil" htmlFor="estado_civil">
            <Select id="estado_civil" opciones={OPCIONES.ESTADO_CIVIL} value={form.estado_civil} onChange={(e) => cambiar("estado_civil", e.target.value)} />
          </Campo>
          <Campo label="Profesión" htmlFor="profesion">
            <Input id="profesion" value={form.profesion} onChange={(e) => cambiar("profesion", e.target.value)} />
          </Campo>
          <Campo label="Ocupación y lugar de trabajo" htmlFor="ocupacion_lugar_trabajo">
            <Input id="ocupacion_lugar_trabajo" value={form.ocupacion_lugar_trabajo} onChange={(e) => cambiar("ocupacion_lugar_trabajo", e.target.value)} />
          </Campo>
          <Campo label="Sabe leer y escribir" htmlFor="sabe_leer_escribir">
            <Select id="sabe_leer_escribir" opciones={OPCIONES.SI_NO_IGNORADO} value={form.sabe_leer_escribir} onChange={(e) => cambiar("sabe_leer_escribir", e.target.value)} />
          </Campo>
          <Campo label="Dirección de residencia habitual" htmlFor="residencia_habitual">
            <Input id="residencia_habitual" value={form.residencia_habitual} onChange={(e) => cambiar("residencia_habitual", e.target.value)} />
          </Campo>
          <Campo label="Asistencia médica" htmlFor="asistencia_medica">
            <Select id="asistencia_medica" opciones={OPCIONES.SI_NO_IGNORADO} value={form.asistencia_medica} onChange={(e) => cambiar("asistencia_medica", e.target.value)} />
          </Campo>
          <CentroSelector usuario={usuario} value={form.organizacion} onChange={(v) => cambiar("organizacion", v)} />
        </Seccion>

        <Seccion titulo="3. Sección II — Menores de un año, muerte fetal y datos de la madre">
          <label className="checkbox">
            <input type="checkbox" checked={form.es_muerte_fetal} onChange={(e) => cambiar("es_muerte_fetal", e.target.checked)} />
            Es muerte fetal
          </label>
          {!secciones.menores && (
            <p className="ayuda subseccion">
              Se habilita para menores de un año o muerte fetal. Con la edad o la fecha de nacimiento cargada se
              activa solo; si aún no hay edad, puede completarse igual.
            </p>
          )}
          <fieldset className="subbloque" disabled={!secciones.menores}>
          <Campo label="Peso al nacer (g)" htmlFor="peso_nacer_gramos">
            <Input id="peso_nacer_gramos" type="number" min="0" value={form.peso_nacer_gramos} onChange={(e) => cambiar("peso_nacer_gramos", e.target.value)} />
          </Campo>
          <Campo label="Semanas de gestación" htmlFor="edad_gestacional_semanas">
            <Input id="edad_gestacional_semanas" type="number" min="0" max="45" value={form.edad_gestacional_semanas} onChange={(e) => cambiar("edad_gestacional_semanas", e.target.value)} />
          </Campo>
          <Campo label="Tipo de embarazo" htmlFor="tipo_embarazo">
            <Select id="tipo_embarazo" opciones={OPCIONES.TIPO_EMBARAZO} value={form.tipo_embarazo} onChange={(e) => cambiar("tipo_embarazo", e.target.value)} />
          </Campo>
          <Campo label="Tipo de parto" htmlFor="tipo_parto">
            <Select id="tipo_parto" opciones={OPCIONES.TIPO_PARTO} value={form.tipo_parto} onChange={(e) => cambiar("tipo_parto", e.target.value)} />
          </Campo>
          <Campo label="Asistencia del parto" htmlFor="asistencia_parto">
            <Input id="asistencia_parto" value={form.asistencia_parto} onChange={(e) => cambiar("asistencia_parto", e.target.value)} placeholder="Médico, enfermera, partera…" />
          </Campo>
          <fieldset className="subbloque" disabled={!sexoFemenino}>
            <h3 className="subseccion">Datos de la madre {sexoFemenino ? "" : "(solo sexo femenino)"}</h3>
            <Campo label="Apellidos de la madre" htmlFor="madre_apellidos">
              <Input id="madre_apellidos" value={form.madre_apellidos} onChange={(e) => cambiar("madre_apellidos", e.target.value)} />
            </Campo>
            <Campo label="Nombres de la madre" htmlFor="madre_nombres">
              <Input id="madre_nombres" value={form.madre_nombres} onChange={(e) => cambiar("madre_nombres", e.target.value)} />
            </Campo>
            <Campo label="Cédula de la madre" htmlFor="madre_cedula">
              <Input id="madre_cedula" value={form.madre_cedula} onChange={(e) => cambiar("madre_cedula", e.target.value)} />
            </Campo>
            <Campo label="Número de gestas" htmlFor="madre_numero_gestas">
              <Input id="madre_numero_gestas" type="number" min="0" value={form.madre_numero_gestas} onChange={(e) => cambiar("madre_numero_gestas", e.target.value)} />
            </Campo>
            <Campo label="Fecha de la última gesta" htmlFor="madre_fecha_ultima_gesta">
              <Input id="madre_fecha_ultima_gesta" type="date" value={form.madre_fecha_ultima_gesta} onChange={(e) => cambiar("madre_fecha_ultima_gesta", e.target.value)} />
            </Campo>
            <Campo label="Estaba embarazada" htmlFor="madre_embarazada">
              <Select id="madre_embarazada" opciones={OPCIONES.SI_NO_IGNORADO} value={form.madre_embarazada} onChange={(e) => cambiar("madre_embarazada", e.target.value)} />
            </Campo>
            <Campo label="En puerperio de" htmlFor="madre_puerperio">
              <Select id="madre_puerperio" opciones={OPCIONES.PERIODO_PUERPERIO} value={form.madre_puerperio} onChange={(e) => cambiar("madre_puerperio", e.target.value)} />
            </Campo>
          </fieldset>
          </fieldset>
        </Seccion>

        <Seccion titulo="3.b Sección III-IV — Muerte en mujeres en edad fértil (solo sexo femenino)">
          <fieldset className="subbloque" disabled={!secciones.fertil}>
            {!secciones.fertil && (
              <p className="ayuda subseccion">
                Solo se diligencia para sexo femenino en edad fértil (10 a 49 años); con sexo masculino o
                edad fuera de ese rango queda deshabilitado.
              </p>
            )}
            <Campo label="Nº de gestas tenidas" htmlFor="fertil_numero_gestas">
              <Input id="fertil_numero_gestas" type="number" min="0" value={form.fertil_numero_gestas} onChange={(e) => cambiar("fertil_numero_gestas", e.target.value)} />
            </Campo>
            <Campo label="Fecha de la última gesta" htmlFor="fertil_fecha_ultima_gesta">
              <Input id="fertil_fecha_ultima_gesta" type="date" value={form.fertil_fecha_ultima_gesta} onChange={(e) => cambiar("fertil_fecha_ultima_gesta", e.target.value)} />
            </Campo>
            <Campo label="Estaba embarazada" htmlFor="fertil_estaba_embarazada">
              <Select id="fertil_estaba_embarazada" opciones={OPCIONES.SI_NO_IGNORADO} value={form.fertil_estaba_embarazada} onChange={(e) => cambiar("fertil_estaba_embarazada", e.target.value)} />
            </Campo>
            <Campo label="En puerperio de" htmlFor="fertil_puerperio">
              <Select id="fertil_puerperio" opciones={OPCIONES.PERIODO_PUERPERIO} value={form.fertil_puerperio} onChange={(e) => cambiar("fertil_puerperio", e.target.value)} />
            </Campo>
            <Campo label="La gestación contribuyó a la muerte" htmlFor="fertil_contribuyo_muerte">
              <Select id="fertil_contribuyo_muerte" opciones={OPCIONES.SI_NO_IGNORADO} value={form.fertil_contribuyo_muerte} onChange={(e) => cambiar("fertil_contribuyo_muerte", e.target.value)} />
            </Campo>
            <h3 className="subseccion">Historia obstétrica</h3>
            <Campo label="Nacidos vivos" htmlFor="fertil_nacidos_vivos">
              <Input id="fertil_nacidos_vivos" type="number" min="0" value={form.fertil_nacidos_vivos} onChange={(e) => cambiar("fertil_nacidos_vivos", e.target.value)} />
            </Campo>
            <Campo label="Nacidos vivos fallecidos" htmlFor="fertil_nacidos_fallecidos">
              <Input id="fertil_nacidos_fallecidos" type="number" min="0" value={form.fertil_nacidos_fallecidos} onChange={(e) => cambiar("fertil_nacidos_fallecidos", e.target.value)} />
            </Campo>
            <Campo label="Muertes fetales" htmlFor="fertil_muertes_fetales">
              <Input id="fertil_muertes_fetales" type="number" min="0" value={form.fertil_muertes_fetales} onChange={(e) => cambiar("fertil_muertes_fetales", e.target.value)} />
            </Campo>
            <Campo label="Abortos" htmlFor="fertil_abortos">
              <Input id="fertil_abortos" type="number" min="0" value={form.fertil_abortos} onChange={(e) => cambiar("fertil_abortos", e.target.value)} />
            </Campo>
          </fieldset>
        </Seccion>

        <Seccion titulo="4. Sección V — Muerte violenta">
          <Campo label="Manera de morir" htmlFor="manera_de_morir">
            <Select id="manera_de_morir" opciones={OPCIONES.MANERA_DE_MORIR} value={form.manera_de_morir} onChange={(e) => cambiar("manera_de_morir", e.target.value)} />
          </Campo>
          <fieldset className="subbloque" disabled={!secciones.violenta}>
            {!secciones.violenta && (
              <p className="ayuda subseccion">
                Se habilita cuando la manera de morir es accidente, agresión, autoinfligida, no determinada
                o estudio forense.
              </p>
            )}
            <Campo label="Fecha del hecho violento" htmlFor="fecha_hecho_violento">
              <Input id="fecha_hecho_violento" type="date" value={form.fecha_hecho_violento} onChange={(e) => cambiar("fecha_hecho_violento", e.target.value)} />
            </Campo>
            <Campo label="Hora del hecho violento" htmlFor="hora_hecho_violento">
              <Input id="hora_hecho_violento" type="time" value={form.hora_hecho_violento} onChange={(e) => cambiar("hora_hecho_violento", e.target.value)} />
            </Campo>
            <Campo label="Breve descripción del hecho violento" htmlFor="descripcion_hecho_violento">
              <Input id="descripcion_hecho_violento" value={form.descripcion_hecho_violento} onChange={(e) => cambiar("descripcion_hecho_violento", e.target.value)} />
            </Campo>
          </fieldset>
        </Seccion>

        <Seccion titulo="5. Sección VI — Certificación médica">
          <EditorCausas lineas={lineas} cambiarLinea={cambiarLinea} errores={errores} />
          <p className="ayuda bloque-completo">
            En la parte I se anota la cadena causal: de la causa inmediata (a) a la causa fundamental (d).
            En la parte II, los otros estados patológicos que contribuyeron al desenlace.
          </p>
          <h3 className="subseccion">Causa de muerte (como la describe el médico)</h3>
          <div className="grid-causas">
            <Campo label="Causa descrita por el médico" htmlFor="causa_descrita_medico">
              <TextArea id="causa_descrita_medico" value={form.causa_descrita_medico} onChange={(e) => cambiar("causa_descrita_medico", e.target.value)} />
            </Campo>
            <Campo label="Causa aplicando las reglas de clasificación" htmlFor="causa_aplicando_reglas">
              <TextArea id="causa_aplicando_reglas" value={form.causa_aplicando_reglas} onChange={(e) => cambiar("causa_aplicando_reglas", e.target.value)} />
            </Campo>
            <Campo label="Causa — primera parte" htmlFor="causa_primera_parte">
              <TextArea id="causa_primera_parte" value={form.causa_primera_parte} onChange={(e) => cambiar("causa_primera_parte", e.target.value)} />
            </Campo>
            <Campo label="Causa — segunda parte" htmlFor="causa_segunda_parte">
              <TextArea id="causa_segunda_parte" value={form.causa_segunda_parte} onChange={(e) => cambiar("causa_segunda_parte", e.target.value)} />
            </Campo>
            <Campo label="Intervalo entre inicio y muerte" htmlFor="intervalo_enf_muerte">
              <Input id="intervalo_enf_muerte" value={form.intervalo_enf_muerte} onChange={(e) => cambiar("intervalo_enf_muerte", e.target.value)} placeholder="Ej.: años, meses, días, horas" />
            </Campo>
          </div>
          <div className="grupo-check">
            <label className="checkbox">
              <input type="checkbox" checked={form.embarazo_o_puerperio} disabled={!sexoFemenino} onChange={(e) => cambiar("embarazo_o_puerperio", e.target.checked)} />
              Defunción materna (embarazo/puerperio){sexoFemenino ? "" : " — solo sexo femenino"}
            </label>
            <label className="checkbox">
              <input type="checkbox" checked={form.autopsia} onChange={(e) => cambiar("autopsia", e.target.checked)} />
              Se realizó autopsia
            </label>
            <label className="checkbox">
              <input type="checkbox" checked={form.embalsamado} onChange={(e) => cambiar("embalsamado", e.target.checked)} />
              Embalsamado
            </label>
          </div>
          <h3 className="subseccion">Diagnóstico confirmado por</h3>
          <div className="grupo-check">
            <label className="checkbox">
              <input type="checkbox" checked={form.diagnostico_examen_cadaver} onChange={(e) => cambiar("diagnostico_examen_cadaver", e.target.checked)} />
              Examen del cadáver
            </label>
            <label className="checkbox">
              <input type="checkbox" checked={form.diagnostico_examen_laboratorio} onChange={(e) => cambiar("diagnostico_examen_laboratorio", e.target.checked)} />
              Examen de laboratorio
            </label>
            <label className="checkbox">
              <input type="checkbox" checked={form.diagnostico_historia_clinica} onChange={(e) => cambiar("diagnostico_historia_clinica", e.target.checked)} />
              Historia clínica
            </label>
            <label className="checkbox">
              <input type="checkbox" checked={form.diagnostico_interrogatorio_familiar} onChange={(e) => cambiar("diagnostico_interrogatorio_familiar", e.target.checked)} />
              Interrogatorio familiar o testigo
            </label>
          </div>
          <Campo label="Si es otro medio, indique" htmlFor="diagnostico_otro">
            <Input id="diagnostico_otro" value={form.diagnostico_otro} onChange={(e) => cambiar("diagnostico_otro", e.target.value)} />
          </Campo>
          <h3 className="subseccion">Cirugía</h3>
          <label className="checkbox bloque-completo">
            <input type="checkbox" checked={form.cirugia} onChange={(e) => cambiar("cirugia", e.target.checked)} />
            Tuvo alguna cirugía
          </label>
          <div className="grid-causas">
            <Campo label="Fecha de la última cirugía" htmlFor="fecha_ultima_cirugia">
              <Input id="fecha_ultima_cirugia" type="date" value={form.fecha_ultima_cirugia} onChange={(e) => cambiar("fecha_ultima_cirugia", e.target.value)} />
            </Campo>
            <Campo label="Breve descripción de la cirugía" htmlFor="descripcion_cirugia">
              <Input id="descripcion_cirugia" value={form.descripcion_cirugia} onChange={(e) => cambiar("descripcion_cirugia", e.target.value)} />
            </Campo>
          </div>
        </Seccion>

        <Seccion titulo="6. Médico certificador">
          <Campo label="Apellidos y nombres del médico responsable" htmlFor="certificador_nombres">
            <Input id="certificador_nombres" value={form.certificador_nombres} onChange={(e) => cambiar("certificador_nombres", e.target.value)} />
          </Campo>
          <Campo label="Cédula" htmlFor="certificador_cedula">
            <Input id="certificador_cedula" value={form.certificador_cedula} onChange={(e) => cambiar("certificador_cedula", e.target.value)} />
          </Campo>
          <Campo label="Matrícula MPPS" htmlFor="matricula_mpps">
            <Input id="matricula_mpps" value={form.matricula_mpps} onChange={(e) => cambiar("matricula_mpps", e.target.value)} />
          </Campo>
          <Campo label="Cargo del médico" htmlFor="cargo_medico">
            <Input id="cargo_medico" value={form.cargo_medico} onChange={(e) => cambiar("cargo_medico", e.target.value)} />
          </Campo>
          <Campo label="Tipo de certificación" htmlFor="tipo_certificacion">
            <Select id="tipo_certificacion" opciones={OPCIONES.TIPO_CERTIFICACION} value={form.tipo_certificacion} onChange={(e) => cambiar("tipo_certificacion", e.target.value)} />
          </Campo>
          <Campo label="Teléfono del médico" htmlFor="telefono_medico">
            <Input id="telefono_medico" value={form.telefono_medico} onChange={(e) => cambiar("telefono_medico", e.target.value)} />
          </Campo>
          <Campo label="Dirección del médico" htmlFor="direccion_medico">
            <Input id="direccion_medico" value={form.direccion_medico} onChange={(e) => cambiar("direccion_medico", e.target.value)} />
          </Campo>
          <Campo label="Correo electrónico de contacto" htmlFor="correo_contacto">
            <Input id="correo_contacto" type="email" value={form.correo_contacto} onChange={(e) => cambiar("correo_contacto", e.target.value)} />
          </Campo>
          <h3 className="subseccion">Destino del cadáver</h3>
          <Campo label="Destino del cadáver" htmlFor="destino_cadaver">
            <Select id="destino_cadaver" opciones={OPCIONES.DESTINO_CADAVER} value={form.destino_cadaver} onChange={(e) => cambiar("destino_cadaver", e.target.value)} />
          </Campo>
          <Campo label="Nº de permiso de inhumación" htmlFor="numero_permiso">
            <Input id="numero_permiso" value={form.numero_permiso} onChange={(e) => cambiar("numero_permiso", e.target.value)} />
          </Campo>
        </Seccion>

        <Seccion titulo="7. Sección VII — Registro civil">
          <Campo label="Nombre del registro civil" htmlFor="registro_civil_nombre">
            <Input id="registro_civil_nombre" value={form.registro_civil_nombre} onChange={(e) => cambiar("registro_civil_nombre", e.target.value)} />
          </Campo>
          <Campo label="Entidad del registro civil" htmlFor="registro_civil_entidad">
            <Input id="registro_civil_entidad" value={form.registro_civil_entidad} onChange={(e) => cambiar("registro_civil_entidad", e.target.value)} />
          </Campo>
          <Campo label="Nº del certificado físico (MSDS)" htmlFor="numero_certificado">
            <Input id="numero_certificado" value={form.numero_certificado} onChange={(e) => cambiar("numero_certificado", e.target.value)} />
          </Campo>
          <Campo label="Número del acta de defunción" htmlFor="numero_acta_defuncion">
            <Input id="numero_acta_defuncion" value={form.numero_acta_defuncion} onChange={(e) => cambiar("numero_acta_defuncion", e.target.value)} />
          </Campo>
          <Campo label="Folio del acta" htmlFor="folio_defuncion">
            <Input id="folio_defuncion" value={form.folio_defuncion} onChange={(e) => cambiar("folio_defuncion", e.target.value)} />
          </Campo>
          <Campo label="Fecha de registro" htmlFor="fecha_registro">
            <Input id="fecha_registro" type="date" value={form.fecha_registro} onChange={(e) => cambiar("fecha_registro", e.target.value)} />
          </Campo>
          <Campo label="Declarante (apellidos y nombres)" htmlFor="declarante_nombres">
            <Input id="declarante_nombres" value={form.declarante_nombres} onChange={(e) => cambiar("declarante_nombres", e.target.value)} />
          </Campo>
          <Campo label="Cédula del declarante" htmlFor="declarante_cedula">
            <Input id="declarante_cedula" value={form.declarante_cedula} onChange={(e) => cambiar("declarante_cedula", e.target.value)} />
          </Campo>
          <Campo label="Tipo de documento del declarante" htmlFor="declarante_nacionalidad">
            <Select id="declarante_nacionalidad" opciones={OPCIONES.NACIONALIDAD} value={form.declarante_nacionalidad} onChange={(e) => cambiar("declarante_nacionalidad", e.target.value)} />
          </Campo>
          <Campo label="Registrador civil (apellidos y nombres)" htmlFor="registrador_civil_nombres">
            <Input id="registrador_civil_nombres" value={form.registrador_civil_nombres} onChange={(e) => cambiar("registrador_civil_nombres", e.target.value)} />
          </Campo>
          <Campo label="Cédula del registrador civil" htmlFor="registrador_civil_cedula">
            <Input id="registrador_civil_cedula" value={form.registrador_civil_cedula} onChange={(e) => cambiar("registrador_civil_cedula", e.target.value)} />
          </Campo>
          <Campo label="Tipo de documento del registrador civil" htmlFor="registrador_civil_nacionalidad">
            <Select id="registrador_civil_nacionalidad" opciones={OPCIONES.NACIONALIDAD} value={form.registrador_civil_nacionalidad} onChange={(e) => cambiar("registrador_civil_nacionalidad", e.target.value)} />
          </Campo>
          <h3 className="subseccion">Padre del fallecido (si aplica)</h3>
          <Campo label="Padre del fallecido (apellidos y nombres)" htmlFor="padre_fallecido_nombres">
            <Input id="padre_fallecido_nombres" value={form.padre_fallecido_nombres} onChange={(e) => cambiar("padre_fallecido_nombres", e.target.value)} />
          </Campo>
          <Campo label="Documento del padre del fallecido" htmlFor="padre_fallecido_cedula">
            <Input id="padre_fallecido_cedula" value={form.padre_fallecido_cedula} onChange={(e) => cambiar("padre_fallecido_cedula", e.target.value)} />
          </Campo>
          <Campo label="Gaceta" htmlFor="gaceta">
            <Input id="gaceta" value={form.gaceta} onChange={(e) => cambiar("gaceta", e.target.value)} />
          </Campo>
          <Campo label="Resolución" htmlFor="resolucion">
            <Input id="resolucion" value={form.resolucion} onChange={(e) => cambiar("resolucion", e.target.value)} />
          </Campo>
        </Seccion>

        <SeccionCIE
          titulo="8. Clasificación CIE (causa básica de defunción)"
          etiqueta="Causa de defunción"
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
          <Boton type="submit" disabled={!permisos.puede_escribir}>
            Guardar borrador
          </Boton>
          <Boton
            type="button"
            disabled={!permisos.puede_escribir || estadoRegistro === "CODIFICADO"}
            onClick={(e) => enviar(e, "EN_CODIFICACION")}
          >
            Guardar y enviar a codificación
          </Boton>
          <span className="ayuda">
            El borrador permite avanzar por partes; enviar a codificación exige los campos clave y la causa I-a.
          </span>
        </div>
      </form>

      <section className="lista">
        <div className="cabecera-lista">
          <h2>Certificados registrados</h2>
          <div className="selector-anio">
            <label className="caja">
              <input
                type="checkbox"
                checked={soloPendientes}
                onChange={(e) => {
                  const v = e.target.checked
                  setSoloPendientes(v)
                  cargarLista(1, { pendientes: v })
                }}
              />
              Solo pendientes de codificación ({paginacion?.total ?? lista.length})
            </label>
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
            <label htmlFor="anio-defunciones">Año</label>
            <select
              id="anio-defunciones"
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

        <div className="buscador-defunciones">
          <Campo label="Buscar por Nº de impreso/certificado, correlativo, cédula o nombres" htmlFor="def-q">
            <Input
              id="def-q"
              value={q}
              onChange={(e) => setQ(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter") {
                  e.preventDefault()
                  cargarLista(1)
                }
              }}
              placeholder="5143453, DEF-2026-000003, V-12345678, Pérez…"
            />
          </Campo>
          <Campo label="Estado del registro" htmlFor="def-estado">
            <select
              id="def-estado"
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
          <Boton type="button" onClick={() => cargarLista(1)}>
            Buscar
          </Boton>
        </div>

        <table>
          <thead>
            <tr>
              <th>Nº certificado</th>
              <th>Fecha</th>
              <th>Fallecido</th>
              <th>Sexo</th>
              <th>Lugar</th>
              <th>Municipio</th>
              <th>CIE</th>
              <th>Centro</th>
              <th>Estado EV-14</th>
              <th>Codificación</th>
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
                <td>{r.fallecido_nombres} {r.fallecido_apellidos}</td>
                <td>{r.sexo}</td>
                <td>{r.lugar_defuncion}</td>
                <td>{r.municipio || "—"}</td>
                <td>{mostrarCIE(r)}</td>
                <td>{r.organizacion_nombre || "—"}</td>
                <td>
                  <span className={`etiqueta ${claseEstado(r.estado_registro)}`}>
                    {etiquetaEstado(r.estado_registro)}
                  </span>
                  {r.completitud && (
                    <span className="ref-secundaria">{r.completitud.porcentaje} % completo</span>
                  )}
                </td>
                <td>
                  {r.codificacion_pendiente ? <span className="etiqueta">Pendiente</span> : <span>OK</span>}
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