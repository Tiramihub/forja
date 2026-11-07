import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useRef, useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { Aviso, InsigniaVeredicto, Tabla, type Columna } from "../diseno";
import { api } from "../lienzo/api";
import { comoVeredicto, gestion, type Importacion, type ResumenEstrategia } from "./api";
import { fechaCorta, porActividad, rutaResultado } from "./logica";
import { Navegacion, Pie } from "./Navegacion";
import "./gestion.css";

const TIPO: Record<string, string> = {
  backtest: "Backtest",
  optimizacion: "Optimización",
  validacion: "Validación",
  lote: "Lote",
  estres: "Estrés",
  exportacion: "Exportación",
  paridad: "Paridad",
};

const COLUMNAS: Columna<ResumenEstrategia>[] = [
  {
    clave: "nombre",
    titulo: "Estrategia",
    celda: (e) => <Link to={`/lienzo/${e.id}`}>{e.nombre}</Link>,
  },
  {
    clave: "version",
    titulo: "Versión",
    celda: (e) =>
      e.ultima_version ? (
        <span title={e.ultima_version.comentario || undefined}>
          v{e.ultima_version.numero}
          <span className="gestion-suave"> de {e.versiones}</span>
        </span>
      ) : (
        <span className="gestion-suave">sin guardar</span>
      ),
  },
  {
    clave: "pruebas",
    titulo: "Pruebas (N)",
    numerica: true,
    celda: (e) => (
      <span title="Pruebas registradas de la familia de la última versión (principio 9)">
        {e.pruebas ?? "—"}
      </span>
    ),
  },
  {
    clave: "validacion",
    titulo: "Validación",
    celda: (e) => {
      if (!e.validacion) return <span className="gestion-suave">sin validar</span>;
      const v = comoVeredicto(e.validacion.veredicto);
      return (
        <Link to={rutaResultado(e.validacion.carpeta)} className="gestion-validacion">
          {v ? <InsigniaVeredicto veredicto={v} /> : (e.validacion.veredicto ?? "—")}
          {e.validacion.simbolo && <span className="gestion-suave">{e.validacion.simbolo}</span>}
          {e.validacion.examen && (
            <span className="gestion-suave">examen: {e.validacion.examen}</span>
          )}
        </Link>
      );
    },
  },
  {
    clave: "ultimo",
    titulo: "Último resultado",
    celda: (e) =>
      e.ultimo_resultado ? (
        <Link to={rutaResultado(e.ultimo_resultado.carpeta)}>
          {TIPO[e.ultimo_resultado.tipo] ?? e.ultimo_resultado.tipo}
        </Link>
      ) : (
        <span className="gestion-suave">—</span>
      ),
  },
  {
    clave: "actividad",
    titulo: "Última actividad",
    celda: (e) => <span className="cifras">{fechaCorta(e.ultima_actividad)}</span>,
  },
];

function Importar({ alImportar }: { alImportar: (i: Importacion) => void }) {
  const fichero = useRef<HTMLInputElement>(null);
  const [elegido, setElegido] = useState<File | null>(null);
  const [nombre, setNombre] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [ocupado, setOcupado] = useState(false);
  const enviar = async (e: FormEvent) => {
    e.preventDefault();
    if (!elegido) return;
    setError(null);
    setOcupado(true);
    try {
      alImportar(await gestion.importar(elegido, nombre.trim() || undefined));
      setNombre("");
      setElegido(null);
      if (fichero.current) fichero.current.value = "";
    } catch (x) {
      setError(x instanceof Error ? x.message : String(x));
    } finally {
      setOcupado(false);
    }
  };
  return (
    <form className="gestion-form" onSubmit={(e) => void enviar(e)}>
      <label className="herramienta">
        <input
          ref={fichero}
          type="file"
          className="gestion-oculto"
          accept=".zip,application/zip"
          aria-label="ZIP del proyecto"
          onChange={(e) => setElegido(e.target.files?.[0] ?? null)}
        />
        {elegido ? elegido.name : "Elegir ZIP…"}
      </label>
      <input
        className="prop-campo"
        placeholder="Nombre (si ya existe)"
        aria-label="Nombre del proyecto importado"
        value={nombre}
        onChange={(e) => setNombre(e.target.value)}
      />
      <button
        type="submit"
        className="herramienta herramienta-principal"
        disabled={ocupado || !elegido}
      >
        {ocupado ? "Importando…" : "Importar"}
      </button>
      {error && <Aviso nivel="error">{error}</Aviso>}
    </form>
  );
}

/** `/proyectos`: cada proyecto con sus estrategias, su estado de validación, sus pruebas y su
 * última actividad; exportar e importar en ZIP. */
export function PaginaProyectos() {
  const cliente = useQueryClient();
  const resumen = useQuery({ queryKey: ["proyectos", "resumen"], queryFn: gestion.resumen });
  const [nuevo, setNuevo] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [importado, setImportado] = useState<Importacion | null>(null);

  const crear = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      await api.crearProyecto(nuevo.trim());
      setNuevo("");
      await cliente.invalidateQueries({ queryKey: ["proyectos"] });
    } catch (x) {
      setError(x instanceof Error ? x.message : String(x));
    }
  };

  return (
    <div className="gestion">
      <Navegacion titulo="Proyectos" />
      {resumen.isError && (
        <Aviso nivel="error" titulo="Sin conexión con la API">
          Arranca Forja con <code>uv run forja web</code>.
        </Aviso>
      )}
      {error && <Aviso nivel="error">{error}</Aviso>}
      {importado && (
        <Aviso nivel="info" titulo={`Importado: ${importado.proyecto.nombre}`}>
          {importado.estrategias} estrategias, {importado.versiones} versiones,{" "}
          {importado.resultados_copiados.length} resultados copiados
          {importado.resultados_existentes.length > 0 &&
            ` (${importado.resultados_existentes.length} ya estaban)`}
          . {importado.aviso}
        </Aviso>
      )}
      <section className="panel gestion-acciones">
        <form className="gestion-form" onSubmit={(e) => void crear(e)}>
          <input
            className="prop-campo"
            placeholder="Proyecto nuevo"
            aria-label="Nombre del proyecto nuevo"
            value={nuevo}
            onChange={(e) => setNuevo(e.target.value)}
          />
          <button
            type="submit"
            className="herramienta herramienta-principal"
            disabled={!nuevo.trim()}
          >
            Crear
          </button>
        </form>
        <Importar
          alImportar={(i) => {
            setImportado(i);
            void cliente.invalidateQueries({ queryKey: ["proyectos"] });
          }}
        />
      </section>
      {resumen.data?.length === 0 && (
        <p className="gestion-suave">Aún no hay proyectos: crea uno o importa un ZIP.</p>
      )}
      {resumen.data?.map((p) => (
        <section key={p.id} className="panel" aria-label={`Proyecto ${p.nombre}`}>
          <div className="gestion-proyecto">
            <h2 className="panel-titulo">{p.nombre}</h2>
            <span className="gestion-suave">creado {fechaCorta(p.creado)}</span>
            <div className="gestion-zip">
              <a className="herramienta" href={gestion.urlZip(p.id, false)} download>
                Exportar ZIP
              </a>
              <a
                className="herramienta"
                href={gestion.urlZip(p.id, true)}
                download
                title="Con las carpetas enteras de sus resultados: puede ocupar mucho"
              >
                ZIP con resultados
              </a>
              <Link className="herramienta" to="/lienzo">
                Nueva estrategia
              </Link>
            </div>
          </div>
          <Tabla
            columnas={COLUMNAS}
            filas={porActividad(p.estrategias)}
            vacio="Este proyecto aún no tiene estrategias."
          />
        </section>
      ))}
      <p className="gestion-suave">
        La N es la del registro de este almacén: las pruebas no viajan en el ZIP. Una validación se
        liga a la versión cuya lógica se lanzó.
      </p>
      <Pie />
    </div>
  );
}
