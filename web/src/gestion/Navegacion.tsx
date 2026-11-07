import { Link, NavLink } from "react-router-dom";
import { Logo, useTema } from "../diseno";
import "../lienzo/lienzo.css";
import "./gestion.css";

const SECCIONES: [string, string][] = [
  ["/proyectos", "Proyectos"],
  ["/lienzo", "Lienzo"],
  ["/biblioteca", "Biblioteca"],
  ["/blueprint", "Blueprint"],
  ["/datos", "Datos"],
  ["/ajustes", "Ajustes"],
];

/** La barra común de las pantallas de gestión: logo, secciones y tema. */
export function Navegacion({ titulo }: { titulo: string }) {
  const [tema, alternar] = useTema();
  return (
    <header className="nav">
      <Link to="/proyectos" aria-label="Forja: proyectos">
        <Logo />
      </Link>
      <h1 className="nav-titulo">{titulo}</h1>
      <nav className="nav-secciones" aria-label="Secciones">
        {SECCIONES.map(([ruta, nombre]) => (
          <NavLink
            key={ruta}
            to={ruta}
            className={({ isActive }) => `nav-enlace${isActive ? " nav-enlace-activo" : ""}`}
          >
            {nombre}
          </NavLink>
        ))}
      </nav>
      <button type="button" className="herramienta" onClick={alternar}>
        {tema === "oscuro" ? "Tema claro" : "Tema oscuro"}
      </button>
    </header>
  );
}

/** El pie de todas: nada de esto promete rentabilidad. */
export function Pie() {
  return (
    <footer className="gestion-pie">
      Simulación sobre datos pasados: Forja no promete rentabilidad.
    </footer>
  );
}
