import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useMemo, useState, type FormEvent } from "react";
import { Link, useLocation, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { Aviso, Logo, useTema } from "../diseno";
import { api, type Diferencia, type Version } from "../lienzo/api";
import { Navegacion } from "../gestion/Navegacion";
import { Catalogo } from "../lienzo/catalogo";
import { Editor } from "../lienzo/Editor";
import { BotLegendario } from "../lienzo/BotLegendario";
import type { Marca } from "../lienzo/flujo";
import { grafoVacio, idDeNombre, type Grafo } from "../lienzo/modelo";
import "../lienzo/lienzo.css";

function useCatalogo() {
  return useQuery({
    queryKey: ["catalogo"],
    queryFn: async () => {
      const [tipos, puertos] = await Promise.all([api.catalogo(), api.puertos()]);
      return new Catalogo(tipos, puertos.compatibles);
    },
    staleTime: Infinity,
  });
}

function fecha(iso: string): string {
  return iso.replace("T", " ").replace(/\+00:00$/, " UTC");
}

/** `/lienzo`: elegir o crear un proyecto y una estrategia. */
export function ElegirEstrategia() {
  useTema();
  const navegar = useNavigate();
  const cliente = useQueryClient();
  const proyectos = useQuery({ queryKey: ["proyectos"], queryFn: api.proyectos });
  const [proyecto, setProyecto] = useState<number | null>(null);
  const elegido = proyecto ?? proyectos.data?.[0]?.id ?? null;
  const estrategias = useQuery({
    queryKey: ["estrategias", elegido],
    queryFn: () => api.estrategias(elegido ?? 0),
    enabled: elegido !== null,
  });
  const [nuevoProyecto, setNuevoProyecto] = useState("");
  const [nuevaEstrategia, setNuevaEstrategia] = useState("");
  const [error, setError] = useState<string | null>(null);

  const crearProyecto = async (e: FormEvent) => {
    e.preventDefault();
    try {
      const p = await api.crearProyecto(nuevoProyecto.trim());
      setNuevoProyecto("");
      setProyecto(p.id);
      await cliente.invalidateQueries({ queryKey: ["proyectos"] });
    } catch (x) {
      setError(x instanceof Error ? x.message : String(x));
    }
  };
  const crearEstrategia = async (e: FormEvent) => {
    e.preventDefault();
    if (elegido === null) return;
    try {
      const s = await api.crearEstrategia(elegido, nuevaEstrategia.trim());
      navegar(`/lienzo/${s.id}`);
    } catch (x) {
      setError(x instanceof Error ? x.message : String(x));
    }
  };

  return (
    <div className="elegir">
      <Navegacion titulo="Lienzo" />
      {proyectos.isError && (
        <Aviso nivel="error" titulo="Sin conexión con la API">
          Arranca Forja con <code>uv run forja web</code>.
        </Aviso>
      )}
      {error && <Aviso nivel="error">{error}</Aviso>}
      <div className="elegir-columnas">
        <section className="panel">
          <h2 className="panel-titulo">Proyectos</h2>
          <ul className="elegir-lista">
            {proyectos.data?.map((p) => (
              <li key={p.id}>
                <button
                  type="button"
                  className={`paleta-flujo${p.id === elegido ? " paleta-flujo-actual" : ""}`}
                  onClick={() => setProyecto(p.id)}
                >
                  {p.nombre}
                </button>
              </li>
            ))}
          </ul>
          <form onSubmit={crearProyecto} className="elegir-form">
            <input
              className="prop-campo"
              aria-label="Nombre del proyecto nuevo"
              placeholder="Proyecto nuevo"
              value={nuevoProyecto}
              onChange={(e) => setNuevoProyecto(e.target.value)}
            />
            <button
              type="submit"
              className="herramienta herramienta-principal"
              disabled={!nuevoProyecto.trim()}
            >
              Crear
            </button>
          </form>
        </section>
        <section className="panel">
          <h2 className="panel-titulo">Estrategias</h2>
          {elegido === null ? (
            <p className="paleta-nota">Crea un proyecto para empezar.</p>
          ) : (
            <>
              <ul className="elegir-lista">
                {estrategias.data?.map((s) => (
                  <li key={s.id}>
                    <Link className="paleta-flujo" to={`/lienzo/${s.id}`}>
                      {s.nombre}
                    </Link>
                  </li>
                ))}
                {estrategias.data?.length === 0 && (
                  <li className="paleta-nota">Este proyecto aún no tiene estrategias.</li>
                )}
              </ul>
              <form onSubmit={crearEstrategia} className="elegir-form">
                <input
                  className="prop-campo"
                  aria-label="Nombre de la estrategia nueva"
                  placeholder="Estrategia nueva"
                  value={nuevaEstrategia}
                  onChange={(e) => setNuevaEstrategia(e.target.value)}
                />
                <button
                  type="submit"
                  className="herramienta herramienta-principal"
                  disabled={!nuevaEstrategia.trim()}
                >
                  Crear
                </button>
              </form>
            </>
          )}
        </section>
      </div>
      <BotLegendario proyecto={elegido} />
      <p className="editor-pie-aviso">
        Resultados sobre datos pasados.
      </p>
    </div>
  );
}

function marcasDe(d: Diferencia | undefined): Record<string, Marca> {
  const m: Record<string, Marca> = {};
  for (const c of d?.cambiados ?? []) if (c.nodo) m[c.nodo] = "cambiado";
  for (const id of d?.anadidos ?? []) m[id] = "anadido";
  return m;
}

function Versiones({
  versiones,
  actual,
  ultima,
  estrategia,
  diferencia,
}: {
  versiones: Version[];
  actual: number | null;
  ultima: number | null;
  estrategia: number;
  diferencia: Diferencia | undefined;
}) {
  return (
    <section className="versiones" aria-label="Historial de versiones">
      <h3 className="prop-titulo">Versiones</h3>
      {!versiones.length && <p className="paleta-nota">Aún no hay versiones guardadas.</p>}
      {actual !== null && actual !== ultima && diferencia && (
        <div className="versiones-diferencia">
          <p className="prop-ayuda">
            Cambios de la v{actual} sobre la anterior:{" "}
            <span className="marca-anadido">añadidos</span> y{" "}
            <span className="marca-cambiado">cambiados</span> en el lienzo.
          </p>
          {diferencia.quitados.length > 0 && (
            <p className="prop-ayuda">Quitados: {diferencia.quitados.join(", ")}</p>
          )}
          <ul className="prop-errores">
            {diferencia.cambiados.map((c, i) => (
              <li key={i}>
                <b>{c.nodo ?? "grafo"}</b> {c.campo}: {JSON.stringify(c.antes)} →{" "}
                {JSON.stringify(c.despues)}
              </li>
            ))}
          </ul>
        </div>
      )}
      <ol className="versiones-lista">
        {[...versiones].reverse().map((v) => (
          <li key={v.numero} className={v.numero === actual ? "versiones-actual" : undefined}>
            <Link
              to={
                v.numero === ultima
                  ? `/lienzo/${estrategia}`
                  : `/lienzo/${estrategia}?v=${v.numero}`
              }
            >
              <b>v{v.numero}</b>
              {v.numero === ultima && <span className="paleta-marca">última</span>}
            </Link>
            <span className="versiones-comentario">{v.comentario || "Sin comentario"}</span>
            <span className="versiones-meta cifras">
              {fecha(v.creada)} · {v.hash.slice(0, 10)}
            </span>
          </li>
        ))}
      </ol>
    </section>
  );
}

/** `/lienzo/:estrategia`: el editor de la última versión, o una anterior en solo lectura. */
export function PaginaLienzo() {
  const { estrategia: param } = useParams();
  const id = Number(param);
  const [busqueda] = useSearchParams();
  const ubicacion = useLocation();
  const restaurar = (ubicacion.state as { restaurar?: Grafo } | null)?.restaurar;
  const navegar = useNavigate();
  const cliente = useQueryClient();
  const [verVersiones, setVerVersiones] = useState(false);

  const catalogo = useCatalogo();
  const estrategia = useQuery({ queryKey: ["estrategia", id], queryFn: () => api.estrategia(id) });
  const versiones = useQuery({ queryKey: ["versiones", id], queryFn: () => api.versiones(id) });
  const hermanas = useQuery({
    queryKey: ["estrategias", estrategia.data?.proyecto_id],
    queryFn: () => api.estrategias(estrategia.data?.proyecto_id ?? 0),
    enabled: estrategia.data !== undefined,
  });
  const ultima = versiones.data?.at(-1)?.numero ?? null;
  const pedida = busqueda.get("v") ? Number(busqueda.get("v")) : null;
  const numero = pedida ?? ultima;
  const soloLectura = pedida !== null && pedida !== ultima;
  const grafo = useQuery({
    queryKey: ["version", id, numero],
    queryFn: () => api.version(id, numero ?? 0),
    enabled: numero !== null,
    staleTime: Infinity,
  });
  const ultimoGrafo = useQuery({
    queryKey: ["version", id, ultima],
    queryFn: () => api.version(id, ultima ?? 0),
    enabled: ultima !== null,
    staleTime: Infinity,
  });
  const diferencia = useQuery({
    queryKey: ["diferencia", id, numero],
    queryFn: () => api.diferencia(id, (numero ?? 1) - 1, numero ?? 1),
    enabled: numero !== null && numero > 1,
    staleTime: Infinity,
  });
  const marcas = useMemo(
    () => (soloLectura ? marcasDe(diferencia.data) : undefined),
    [soloLectura, diferencia.data],
  );

  const error = catalogo.error ?? estrategia.error ?? versiones.error ?? grafo.error;
  if (error) {
    return (
      <div className="elegir">
        <Aviso nivel="error" titulo="No se puede abrir el lienzo">
          {error instanceof Error ? error.message : String(error)}
        </Aviso>
        <Link to="/lienzo">Volver a las estrategias</Link>
      </div>
    );
  }
  const listo =
    catalogo.data &&
    estrategia.data &&
    versiones.data &&
    (numero === null || (grafo.data && (ultima === null || ultimoGrafo.data)));
  if (!listo) return <div className="elegir">Cargando el lienzo…</div>;

  const e = estrategia.data;
  const inicial =
    (!soloLectura && restaurar) ||
    (numero === null ? grafoVacio(idDeNombre(e.nombre), e.nombre) : (grafo.data as Grafo));
  const version = versiones.data.find((v) => v.numero === numero) ?? null;

  const guardar = async (g: Grafo, comentario: string) => {
    const v = await api.guardar(id, g, comentario);
    cliente.setQueryData(["version", id, v.numero], g);
    await cliente.invalidateQueries({ queryKey: ["versiones", id] });
    navegar(`/lienzo/${id}`, { replace: true, state: null });
  };

  return (
    <Editor
      // La última versión no se vuelve a montar al guardar: así se conserva el deshacer.
      key={`${id}-${soloLectura ? `v${numero}` : "ultima"}-${restaurar ? "r" : ""}`}
      inicial={inicial}
      catalogo={catalogo.data}
      soloLectura={soloLectura}
      marcas={marcas}
      guardado={soloLectura ? null : (ultimoGrafo.data ?? null)}
      version={version && { numero: version.numero, hash: version.hash }}
      estrategiaId={id}
      flujos={(hermanas.data ?? [e]).map((s) => ({
        id: s.id,
        nombre: s.nombre,
        actual: s.id === id,
      }))}
      verLateral={verVersiones || soloLectura}
      onAlternarLateral={() => setVerVersiones((v) => !v)}
      onAbrirFlujo={(otra) => navegar(`/lienzo/${otra}`)}
      onGuardar={guardar}
      cabecera={
        <div className="editor-titulo">
          <Link to="/lienzo" aria-label="Volver a las estrategias">
            <Logo />
          </Link>
          <span className="editor-nombre">{e.nombre}</span>
          {soloLectura && (
            <>
              <Link className="herramienta" to={`/lienzo/${id}`}>
                Volver a la última
              </Link>
              <button
                type="button"
                className="herramienta"
                onClick={() => navegar(`/lienzo/${id}`, { state: { restaurar: grafo.data } })}
              >
                Restaurar como nueva
              </button>
            </>
          )}
        </div>
      }
      lateral={
        <Versiones
          versiones={versiones.data}
          actual={numero}
          ultima={ultima}
          estrategia={id}
          diferencia={diferencia.data}
        />
      }
    />
  );
}
