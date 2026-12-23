import { useEffect, useState } from "react"
import { NavLink, Navigate, Route, Routes } from "react-router-dom"
import { cerrarSesion, obtenerCsrf, sesionActual } from "./api/sisv"
import { setCsrf } from "./api/axios"
import CargaNacimientos from "./pages/CargaNacimientos"
import CargaDefunciones from "./pages/CargaDefunciones"
import CargaFichasVigilancia from "./pages/CargaFichasVigilancia"
import Vigilancia from "./pages/Vigilancia"
import Epi15 from "./pages/Epi15"
import Codificacion from "./pages/Codificacion"
import Tablero from "./pages/Tablero"
import Reportes from "./pages/Reportes"
import Mapeos from "./pages/Mapeos"
import Configuracion from "./pages/Configuracion"
import Seguridad from "./pages/Seguridad"
import Asic from "./pages/Asic"
import Despacho from "./pages/Despacho"
import Registradores from "./pages/Registradores"
import RegistroMMMN from "./pages/RegistroMMMN"
import Productividad from "./pages/Productividad"
import ConsultaCertificados from "./pages/ConsultaCertificados"
import AuditoriaOMS from "./pages/AuditoriaOMS"
import Login from "./pages/Login"

const NAVEGACION = [
  { enlace: "/", rotulo: "Tablero", fin: true },
  {
    grupo: "Registros",
    items: [
      { enlace: "/nacimientos", rotulo: "Nacimientos" },
      { enlace: "/defunciones", rotulo: "Defunciones" },
      { enlace: "/registros/mm", rotulo: "Muerte Materna (MM)" },
      { enlace: "/registros/mi", rotulo: "Muerte Infantil (MI)" },
      { enlace: "/codificacion", rotulo: "Codificación" },
      { enlace: "/codificacion/auditoria-oms", rotulo: "Auditoría OMS" },
      { enlace: "/productividad", rotulo: "Productividad por usuario" },
    ],
  },
  {
    grupo: "Vigilancia",
    items: [
      { enlace: "/vigilancia", rotulo: "Consolidado semanal", exacto: true },
      { enlace: "/vigilancia/fichas", rotulo: "Fichas de vigilancia" },
      { enlace: "/vigilancia/epi15", rotulo: "Consolidado EPI-15" },
    ],
  },
  { enlace: "/reportes", rotulo: "Reportes" },
  {
    grupo: "Certificados",
    items: [
      { enlace: "/consulta", rotulo: "Consulta de certificados" },
      { enlace: "/despacho", rotulo: "Despacho de certificados" },
      { enlace: "/registradores", rotulo: "Registradores civiles" },
    ],
  },
  {
    grupo: "Catálogos clínicos",
    items: [
      { enlace: "/mapeos", rotulo: "Mapeos CIE-10 ↔ CIE-11" },
    ],
  },
  {
    grupo: "Sistema",
    items: [
      { enlace: "/asic", rotulo: "ASIC y comunidades" },
      { enlace: "/configuracion", rotulo: "Configuración" },
      { enlace: "/seguridad", rotulo: "Seguridad" },
    ],
  },
]

function Credencial({ usuario, onSalir }) {
  const org = usuario.organizacion
  return (
    <div className="credencial">
      <div className="datos">
        <strong>{usuario.nombre}</strong>
        <span>
          {usuario.rol_label || "Sin rol"} · {org ? org.nombre : "Sin organización"}
        </span>
      </div>
      <button type="button" className="btn-mini" onClick={onSalir}>
        Salir
      </button>
    </div>
  )
}

export default function App() {
  const [cargandoSesion, setCargandoSesion] = useState(true)
  const [usuario, setUsuario] = useState(null)
  const [menuAbierto, setMenuAbierto] = useState(false)

  function cerrarMenu() {
    setMenuAbierto(false)
  }

  useEffect(() => {
    async function cargarSesion() {
      try {
        const u = await sesionActual()
        try {
          setCsrf(await obtenerCsrf())
        } catch {
          /* sin CSRF solo fallan los métodos no-GET; se reintenta al navegar */
        }
        setUsuario(u)
      } catch {
        setUsuario(null)
      } finally {
        setCargandoSesion(false)
      }
    }
    cargarSesion()
  }, [])

  useEffect(() => {
    function sinSesion() {
      setUsuario(null)
    }
    window.addEventListener("sisv:no-sesion", sinSesion)
    return () => window.removeEventListener("sisv:no-sesion", sinSesion)
  }, [])

  async function salir() {
    try {
      await cerrarSesion()
    } catch {
      /* sin importar el backend, se cierra localmente */
    }
    setUsuario(null)
  }

  if (cargandoSesion) return <div className="login-pagina"><p>Cargando sesión…</p></div>
  if (!usuario) return <Login onLogin={setUsuario} />

  const esMulticentro = ["REGIONAL", "GOBERNACION", "MINISTERIO"].includes(usuario.organizacion?.nivel)

  return (
    <div className={`app ${menuAbierto ? "menu-abierto" : ""}`}>
      <header className="barra-movil">
        <button
          type="button"
          className="menu-boton"
          aria-label={menuAbierto ? "Cerrar menú" : "Abrir menú"}
          aria-expanded={menuAbierto}
          onClick={() => setMenuAbierto((v) => !v)}
        >
          {menuAbierto ? "✕" : "☰"}
        </button>
        <span className="marca-movil">SISV · Sistema Integral de Salud</span>
      </header>
      {menuAbierto && <div className="menu-backdrop" onClick={cerrarMenu} />}
      <aside className="panel-lateral">
        <div className="marca">
          <span className="logo">SISV</span>
          <span className="subtitulo">Sistema Integral de Salud</span>
        </div>
        <Credencial usuario={usuario} onSalir={salir} />
        <nav className="menu">
          {NAVEGACION.map((item, i) =>
            item.grupo ? (
              <div className="grupo-menu" key={`${item.grupo}-${i}`}>
                <span className="cabecera-grupo">{item.grupo}</span>
                {item.items.map((sub) => (
                  <NavLink key={sub.enlace} to={sub.enlace} end={sub.exacto} onClick={cerrarMenu}>
                    {sub.rotulo}
                  </NavLink>
                ))}
              </div>
            ) : (
              <NavLink key={item.enlace} to={item.enlace} onClick={cerrarMenu}>
                {item.rotulo}
              </NavLink>
            )
          )}
        </nav>
        <a className="api-enlace" href="/api/" target="_blank" rel="noreferrer" onClick={cerrarMenu}>
          Documentación API
        </a>
      </aside>

      <main className="contenido">
        <Routes>
          <Route path="/" element={<Tablero />} />
          <Route path="/nacimientos" element={<CargaNacimientos usuario={usuario} multicentro={esMulticentro} />} />
          <Route path="/defunciones" element={<CargaDefunciones usuario={usuario} multicentro={esMulticentro} />} />
          <Route path="/registros/mm" element={<RegistroMMMN tipo="MM" />} />
          <Route path="/registros/mi" element={<RegistroMMMN tipo="MI" />} />
          {/* Alias heredado: el módulo se llamaba MN (0–30 días) y pasó a MI (Muerte Infantil). */}
          <Route path="/registros/mn" element={<RegistroMMMN tipo="MI" />} />
          <Route path="/codificacion" element={<Codificacion usuario={usuario} />} />
          <Route path="/codificacion/auditoria-oms" element={<AuditoriaOMS />} />
          <Route path="/consulta" element={<ConsultaCertificados />} />
          <Route path="/productividad" element={<Productividad />} />
          <Route path="/vigilancia" element={<Vigilancia usuario={usuario} />} />
          <Route path="/vigilancia/epi15" element={<Epi15 usuario={usuario} />} />
          <Route path="/vigilancia/fichas" element={<CargaFichasVigilancia usuario={usuario} multicentro={esMulticentro} />} />
          <Route path="/reportes" element={<Reportes />} />
          <Route path="/despacho" element={<Despacho usuario={usuario} />} />
          <Route path="/registradores" element={<Registradores usuario={usuario} />} />
          <Route path="/mapeos" element={<Mapeos />} />
          <Route path="/configuracion" element={<Configuracion usuario={usuario} />} />
          <Route path="/seguridad" element={<Seguridad usuario={usuario} />} />
          <Route path="/asic" element={<Asic usuario={usuario} />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
        <footer className="firma-app">Desarrollado por Rafael Venegas</footer>
      </main>
    </div>
  )
}