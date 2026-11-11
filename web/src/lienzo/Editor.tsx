import { ReactFlowProvider, useReactFlow } from "@xyflow/react";
import { useQuery } from "@tanstack/react-query";
import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { Aviso, Icono, useTema, type NombreIcono } from "../diseno";
import { api, ErrorApi } from "./api";
import type { Catalogo } from "./catalogo";
import { disponer } from "./disposicion";
import { agrupar, anadirNodo, anadirNota, copiar, ErrorEdicion, mover, pegar } from "./edicion";
import {
  esDelLienzo,
  esFuente,
  esGrupo,
  grupoDeVista,
  PREFIJO_GRUPO,
  PREFIJO_NOTA,
  type Marca,
} from "./flujo";
import { aplicar, deshacer, iniciar, rehacer, sustituir, type Historial } from "./historial";
import { LienzoFlujo, type EstadoFuentes } from "./LienzoFlujo";
import { canonico, type ErrorGrafo, type Grafo, type NodoGrafo, type TipoNodo } from "./modelo";
import { Copiloto, type VistaCopiloto } from "./Copiloto";
import { Indicadores } from "./Indicadores";
import { Paleta, type FlujoProyecto } from "./Paleta";
import { PanelSenales, useSenales, type Pestana } from "./PanelSenales";
import { mapaCalor } from "./senales";
import { Propiedades } from "./Propiedades";
import { Trabajos } from "./Trabajos";

type EstadoValidacion = "validando" | "valido" | "invalido" | "sin-api";

interface Resultado {
  grafo: Grafo | null;
  errores: ErrorGrafo[];
  estado: Exclude<EstadoValidacion, "validando">;
}

/** G01-G12 en la API en cada cambio, con una pausa corta para no pedir en cada tecla. Mientras
 * valida, se siguen viendo los errores de antes. */
export function useValidacion(grafo: Grafo): { errores: ErrorGrafo[]; estado: EstadoValidacion } {
  const [r, setR] = useState<Resultado>({ grafo: null, errores: [], estado: "valido" });
  useEffect(() => {
    const control = new AbortController();
    const espera = setTimeout(() => {
      api
        .validar(grafo, control.signal)
        .then((v) => setR({ grafo, errores: v.errores, estado: v.valido ? "valido" : "invalido" }))
        .catch((e: unknown) => {
          if (!(e instanceof DOMException && e.name === "AbortError")) {
            setR((x) => ({ ...x, grafo, estado: "sin-api" }));
          }
        });
    }, 250);
    return () => {
      clearTimeout(espera);
      control.abort();
    };
  }, [grafo]);
  return { errores: r.errores, estado: r.grafo === grafo ? r.estado : "validando" };
}

function Boton({
  icono,
  texto,
  atajo,
  onClick,
  desactivado,
  principal,
}: {
  icono: NombreIcono;
  texto: string;
  atajo?: string;
  onClick: () => void;
  desactivado?: boolean;
  principal?: boolean;
}) {
  return (
    <button
      type="button"
      className={`herramienta${principal ? " herramienta-principal" : ""}`}
      onClick={onClick}
      disabled={desactivado}
      title={atajo ? `${texto} (${atajo})` : texto}
      aria-label={texto}
    >
      <Icono nombre={icono} tamano={16} />
      {principal && <span>{texto}</span>}
    </button>
  );
}

export interface Guardado {
  numero: number;
  hash: string;
}

interface Props {
  inicial: Grafo;
  catalogo: Catalogo;
  soloLectura: boolean;
  marcas?: Record<string, Marca>;
  /** El grafo de la última versión guardada; null si aún no hay ninguna. */
  guardado: Grafo | null;
  version: Guardado | null;
  flujos: FlujoProyecto[];
  /** La estrategia guardada: sus trabajos corren sobre sus versiones. */
  estrategiaId: number;
  cabecera: ReactNode;
  lateral?: ReactNode;
  verLateral: boolean;
  onAlternarLateral: () => void;
  onAbrirFlujo: (id: number) => void;
  onGuardar: (grafo: Grafo, comentario: string) => Promise<void>;
}

function esCampoDeTexto(t: EventTarget | null): boolean {
  const e = t as HTMLElement | null;
  return !!e && (e.isContentEditable || ["INPUT", "TEXTAREA", "SELECT"].includes(e.tagName));
}

function faltanPosiciones(g: Grafo): boolean {
  return g.nodos.some((n) => !n.posicion);
}

/** El editor: paleta, lienzo y propiedades, con deshacer, atajos, autodisposición y guardado. */
export function Editor(props: Props) {
  return (
    <ReactFlowProvider>
      <EditorInterno {...props} />
    </ReactFlowProvider>
  );
}

function EditorInterno(props: Props) {
  const { catalogo, soloLectura, marcas, guardado, version, flujos } = props;
  const rf = useReactFlow();
  const zonaLienzo = useRef<HTMLElement>(null);
  const [tema, alternarTema] = useTema();
  const [h, setH] = useState<Historial>(() => iniciar(props.inicial));
  const grafo = h.presente;
  const [seleccion, setSeleccion] = useState<Set<string>>(new Set());
  const [fuentes, setFuentes] = useState<EstadoFuentes>({ posiciones: {}, sueltas: [] });
  const [aviso, setAviso] = useState<{ nivel: "info" | "error"; texto: string } | null>(null);
  const [comentario, setComentario] = useState("");
  const [guardando, setGuardando] = useState(false);
  const [encuadre, setEncuadre] = useState(0);
  const [verTrabajos, setVerTrabajos] = useState(false);
  const [verCopiloto, setVerCopiloto] = useState(false);
  const [vistaCopiloto, setVistaCopiloto] = useState<VistaCopiloto | null>(null);
  const [erroresGuardar, setErroresGuardar] = useState<ErrorGrafo[]>([]);
  const portapapeles = useRef<NodoGrafo[]>([]);
  const fichero = useRef<HTMLInputElement>(null);
  const { errores, estado } = useValidacion(grafo);
  // Válido, o validando sin errores pendientes: no se apaga el panel de señales en cada tecla.
  const valido = estado === "valido" || (estado === "validando" && errores.length === 0);
  const [panel, setPanel] = useState<Pestana | null>(null);
  const [simboloElegido, setSimbolo] = useState<string | null>(null);
  const [ventana, setVentana] = useState(500);
  const simbolos = useQuery({
    queryKey: ["simbolos"],
    queryFn: api.simbolos,
    enabled: panel !== null,
    staleTime: 60_000,
  });
  const simbolo = useMemo(() => {
    const conFicha = (simbolos.data ?? []).filter((s) => s.ficha).map((s) => s.simbolo);
    if (simboloElegido && conFicha.includes(simboloElegido)) return simboloElegido;
    const porDefecto = grafo.simbolo_por_defecto?.toUpperCase();
    if (porDefecto && conFicha.includes(porDefecto)) return porDefecto;
    return conFicha[0] ?? null;
  }, [simbolos.data, simboloElegido, grafo.simbolo_por_defecto]);
  const senales = useSenales({ grafo, valido, simbolo, ventana, pestana: panel });
  const calor = useMemo(
    () => (panel === "calor" && valido && senales.flujo ? mapaCalor(senales.flujo) : null),
    [panel, valido, senales.flujo],
  );

  const editar = useCallback(
    (f: (g: Grafo) => Grafo) => {
      if (soloLectura) return;
      setH((x) => aplicar(x, f(x.presente)));
    },
    [soloLectura],
  );
  const avisar = useCallback((texto: string) => setAviso({ nivel: "error", texto }), []);

  const autodisponer = useCallback(
    async (comoPaso: boolean) => {
      const d = await disponer(h.presente, catalogo, fuentes.sueltas);
      setFuentes((f) => ({ ...f, posiciones: { ...f.posiciones, ...d.fuentes } }));
      if (comoPaso) editar((g) => mover(g, d.nodos));
      else setH((x) => sustituir(x, mover(x.presente, d.nodos)));
      setEncuadre((n) => n + 1);
    },
    [h.presente, catalogo, fuentes.sueltas, editar],
  );

  // Un grafo sin posiciones (escrito a mano o por el CLI) se dispone al abrirlo, sin dejar paso.
  const dispuesto = useRef(false);
  useEffect(() => {
    if (dispuesto.current || !faltanPosiciones(props.inicial)) return;
    dispuesto.current = true;
    void disponer(props.inicial, catalogo).then((d) => {
      setFuentes((f) => ({ ...f, posiciones: { ...d.fuentes, ...f.posiciones } }));
      setH((x) => (x.presente === props.inicial ? sustituir(x, mover(x.presente, d.nodos)) : x));
      setEncuadre((n) => n + 1);
    });
  }, [props.inicial, catalogo]);

  const elegido = useMemo(() => (seleccion.size === 1 ? [...seleccion][0] : null), [seleccion]);
  const sinGuardar = useMemo(
    () => !soloLectura && (guardado === null || canonico(grafo) !== canonico(guardado)),
    [grafo, guardado, soloLectura],
  );

  const anadir = useCallback(
    (tn: TipoNodo) => {
      if (tn.categoria === "fuente") {
        const nombre = tn.tipo.split(".")[1] ?? "";
        setFuentes((f) => ({
          ...f,
          sueltas: f.sueltas.includes(nombre) ? f.sueltas : [...f.sueltas, nombre],
        }));
        return;
      }
      // En el centro de lo que se ve, un poco desplazado si ya hay otro nodo justo ahí.
      const caja = zonaLienzo.current?.getBoundingClientRect();
      const centro = caja
        ? rf.screenToFlowPosition({ x: caja.left + caja.width / 2, y: caja.top + caja.height / 2 })
        : { x: 0, y: 0 };
      let pos: [number, number] = [centro.x - 56, centro.y - 60];
      while (
        grafo.nodos.some(
          (n) => n.posicion?.[0] === Math.round(pos[0]) && n.posicion?.[1] === Math.round(pos[1]),
        )
      ) {
        pos = [pos[0] + 30, pos[1] + 30];
      }
      const r = anadirNodo(grafo, tn, catalogo, pos);
      editar(() => r.grafo);
      setSeleccion(new Set([r.id]));
    },
    [grafo, catalogo, editar, rf],
  );

  // Grupos (macro-nodos) y notas sueltas del lienzo (ADR-0039): solo vista.
  const agruparSeleccion = useCallback(() => {
    if (soloLectura) return false;
    const ids = [...seleccion].filter((id) => !esFuente(id) && !esDelLienzo(id));
    try {
      const r = agrupar(grafo, ids);
      editar(() => r.grafo);
      setSeleccion(new Set([`${PREFIJO_GRUPO}${r.id}`]));
      return true;
    } catch (e) {
      if (e instanceof ErrorEdicion) avisar(e.message);
      return false;
    }
  }, [grafo, seleccion, soloLectura, editar, avisar]);

  const nuevaNota = useCallback(() => {
    if (soloLectura) return;
    const caja = zonaLienzo.current?.getBoundingClientRect();
    const centro = caja
      ? rf.screenToFlowPosition({ x: caja.left + caja.width / 2, y: caja.top + caja.height / 2 })
      : { x: 0, y: 0 };
    const r = anadirNota(grafo, [centro.x - 80, centro.y - 40]);
    editar(() => r.grafo);
    setSeleccion(new Set([`${PREFIJO_NOTA}${r.id}`]));
  }, [grafo, soloLectura, editar, rf]);

  const copiarSeleccion = useCallback(() => {
    const ids = [...seleccion].filter((id) => !esFuente(id) && !esDelLienzo(id));
    if (!ids.length) return false;
    portapapeles.current = copiar(grafo, ids);
    setAviso({ nivel: "info", texto: `${ids.length} nodos copiados` });
    return true;
  }, [grafo, seleccion]);

  const pegarPortapapeles = useCallback(() => {
    if (!portapapeles.current.length || soloLectura) return;
    const r = pegar(grafo, portapapeles.current, catalogo);
    editar(() => r.grafo);
    setSeleccion(new Set(r.ids));
  }, [grafo, catalogo, editar, soloLectura]);

  const guardar = useCallback(async () => {
    if (soloLectura || guardando) return;
    setGuardando(true);
    setErroresGuardar([]);
    try {
      await props.onGuardar(grafo, comentario.trim());
      setComentario("");
      setAviso({ nivel: "info", texto: "Versión guardada" });
    } catch (e) {
      if (e instanceof ErrorApi && e.errores.length) {
        setErroresGuardar(e.errores);
        setAviso({ nivel: "error", texto: "No se guarda un grafo con errores (G01-G12)" });
      } else {
        setAviso({ nivel: "error", texto: e instanceof Error ? e.message : String(e) });
      }
    } finally {
      setGuardando(false);
    }
  }, [soloLectura, guardando, props, grafo, comentario]);

  /** Un .mq5/.mq4 (§11): la vuelta completa o los patrones; si no sale nada, el Copilot. */
  const abrirEa = useCallback(async (f: File): Promise<{ grafo: Grafo; nota: string } | null> => {
    const bytes = new Uint8Array(await f.arrayBuffer());
    const utf16 = bytes.length > 1 && bytes[0] === 0xff && bytes[1] === 0xfe;
    const codigo = new TextDecoder(utf16 ? "utf-16le" : "utf-8").decode(bytes);
    const r = await api.importarEa(codigo, f.name);
    const dudas = r.no_entendido.map((x) => `línea ${x.numero}: ${x.motivo}`);
    if (r.grafo) {
      const nota = [...r.avisos, ...dudas].join(" · ");
      return { grafo: r.grafo, nota: `${f.name} importado (${r.origen}). ${nota}` };
    }
    setAviso({ nivel: "info", texto: `${f.name}: no se entiende por patrones; se lo pido al Copilot…` });
    const c = await api.importarEaCopiloto(codigo, f.name);
    if (!c.grafo) {
      avisar(`${f.name}: el Copilot no consiguió un grafo válido. ${c.errores.join("; ")}`);
      return null;
    }
    return { grafo: c.grafo, nota: `${f.name} propuesto por el Copilot. ${c.avisos.join(" · ")}` };
  }, [avisar]);

  const abrirFichero = useCallback(
    async (f: File) => {
      try {
        let nuevo: Grafo;
        let nota = `${f.name} abierto: guárdalo para crear una versión`;
        if (/\.mq[45]$/i.test(f.name)) {
          const ea = await abrirEa(f);
          if (!ea) return;
          nuevo = ea.grafo;
          nota = ea.nota;
        } else {
          const r = await api.abrir(JSON.parse(await f.text()));
          if (!r.grafo) {
            avisar(`${f.name}: ${r.errores.map((e) => e.mensaje).join("; ")}`);
            return;
          }
          nuevo = r.grafo;
        }
        const d = faltanPosiciones(nuevo) ? await disponer(nuevo, catalogo) : null;
        editar(() => (d ? mover(nuevo, d.nodos) : nuevo));
        if (d) setFuentes({ posiciones: d.fuentes, sueltas: [] });
        setEncuadre((n) => n + 1);
        setSeleccion(new Set());
        setAviso({ nivel: "info", texto: nota });
      } catch (e) {
        avisar(`${f.name}: ${e instanceof Error ? e.message : String(e)}`);
      }
    },
    [catalogo, editar, avisar, abrirEa],
  );

  const descargar = useCallback(() => {
    const blob = new Blob([JSON.stringify(grafo, null, 2) + "\n"], { type: "application/json" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = `${grafo.id}.json`;
    a.click();
    URL.revokeObjectURL(a.href);
  }, [grafo]);

  useEffect(() => {
    const tecla = (e: KeyboardEvent) => {
      if (esCampoDeTexto(e.target)) return;
      const ctrl = e.ctrlKey || e.metaKey;
      const k = e.key.toLowerCase();
      if (ctrl && k === "z" && !e.shiftKey) setH(deshacer);
      else if (ctrl && (k === "y" || (k === "z" && e.shiftKey))) setH(rehacer);
      else if (ctrl && k === "s") void guardar();
      else if (ctrl && k === "c") {
        if (!copiarSeleccion()) return;
      } else if (ctrl && k === "v") pegarPortapapeles();
      else if (ctrl && k === "d") {
        if (copiarSeleccion()) pegarPortapapeles();
      } else if (ctrl && k === "g") {
        if (!agruparSeleccion()) return;
      } else if (ctrl && k === "a") {
        setSeleccion(new Set(grafo.nodos.map((n) => n.id)));
      } else if (e.shiftKey && k === "l" && !soloLectura) void autodisponer(true);
      else if (k === "escape") setSeleccion(new Set());
      else return;
      e.preventDefault();
    };
    window.addEventListener("keydown", tecla);
    return () => window.removeEventListener("keydown", tecla);
  }, [
    guardar,
    copiarSeleccion,
    pegarPortapapeles,
    agruparSeleccion,
    autodisponer,
    grafo,
    soloLectura,
  ]);

  useEffect(() => {
    if (!aviso) return;
    const t = setTimeout(() => setAviso(null), aviso.nivel === "error" ? 6000 : 2500);
    return () => clearTimeout(t);
  }, [aviso]);

  // Aviso al cerrar la pestaña con cambios sin guardar.
  useEffect(() => {
    if (!sinGuardar) return;
    const antes = (e: BeforeUnloadEvent) => e.preventDefault();
    window.addEventListener("beforeunload", antes);
    return () => window.removeEventListener("beforeunload", antes);
  }, [sinGuardar]);

  const textoValidacion: Record<EstadoValidacion, string> = {
    validando: "Validando…",
    valido: "Válido (G01-G12)",
    invalido: `${errores.length} ${errores.length === 1 ? "error" : "errores"}`,
    "sin-api": "Sin conexión con la API",
  };
  const todosLosErrores = erroresGuardar.length && estado !== "valido" ? erroresGuardar : errores;

  return (
    <div className="editor" data-solo-lectura={soloLectura || undefined}>
      <header className="editor-barra">
        {props.cabecera}
        <div className="editor-herramientas" role="toolbar" aria-label="Herramientas del lienzo">
          <Boton
            icono="deshacer"
            texto="Deshacer"
            atajo="Ctrl+Z"
            onClick={() => setH(deshacer)}
            desactivado={!h.pasado.length}
          />
          <Boton
            icono="rehacer"
            texto="Rehacer"
            atajo="Ctrl+Y"
            onClick={() => setH(rehacer)}
            desactivado={!h.futuro.length}
          />
          <Boton
            icono="disponer"
            texto="Autodisponer"
            atajo="Mayús+L"
            onClick={() => void autodisponer(true)}
            desactivado={soloLectura || !grafo.nodos.length}
          />
          <Boton
            icono="grupo"
            texto="Agrupar los nodos elegidos en un macro-nodo"
            atajo="Ctrl+G"
            onClick={agruparSeleccion}
            desactivado={
              soloLectura ||
              [...seleccion].filter((id) => !esFuente(id) && !esDelLienzo(id)).length < 2
            }
          />
          <Boton
            icono="nota"
            texto="Nota suelta en el lienzo"
            onClick={nuevaNota}
            desactivado={soloLectura}
          />
          <Boton
            icono="abrir"
            texto="Abrir un grafo JSON o un EA (.mq5, .mq4)"
            onClick={() => fichero.current?.click()}
            desactivado={soloLectura}
          />
          <Boton icono="descargar" texto="Descargar el grafo JSON" onClick={descargar} />
          <Boton
            icono="tendencia"
            texto="Señales y Flow Heatmap"
            onClick={() => {
              setPanel((p) => (p === null ? "vista" : null));
              setEncuadre((n) => n + 1);
            }}
          />
          <Boton
            icono="chispa"
            texto="Copilot: pide cambios, explicaciones o el siguiente paso"
            onClick={() => {
              setVerTrabajos(false);
              setVerCopiloto((v) => !v);
            }}
          />
          <Boton
            icono="martillo"
            texto="Trabajos: backtest, optimizar, validar, exportar"
            onClick={() => {
              setVerCopiloto(false);
              setVerTrabajos((v) => !v);
            }}
          />
          <Boton
            icono="historial"
            texto="Historial de versiones"
            onClick={() => {
              setVerTrabajos(false);
              props.onAlternarLateral();
            }}
          />
          <Boton
            icono={tema === "oscuro" ? "sol" : "luna"}
            texto={tema === "oscuro" ? "Tema claro" : "Tema oscuro"}
            onClick={alternarTema}
          />
          <input
            ref={fichero}
            type="file"
            accept="application/json,.json,.mq5,.mq4"
            hidden
            onChange={(e) => {
              const f = e.target.files?.[0];
              if (f) void abrirFichero(f);
              e.target.value = "";
            }}
          />
        </div>
        <Indicadores
          grafo={grafo}
          simbolo={simbolo ?? grafo.simbolo_por_defecto ?? null}
          onElegir={(id) => setSeleccion(new Set([id]))}
        />
        <div className="editor-guardar">
          <span
            className={`editor-estado${sinGuardar ? " editor-estado-pendiente" : ""}`}
            role="status"
          >
            {soloLectura
              ? `Solo lectura · v${version?.numero ?? "?"}`
              : sinGuardar
                ? "Sin guardar"
                : `Guardado · v${version?.numero}`}
          </span>
          {!soloLectura && (
            <>
              <input
                className="prop-campo editor-comentario"
                placeholder="Comentario de la versión"
                aria-label="Comentario de la versión"
                value={comentario}
                onChange={(e) => setComentario(e.target.value)}
                onKeyDown={(e) => e.key === "Enter" && void guardar()}
              />
              <Boton
                icono="guardar"
                texto={guardando ? "Guardando…" : "Guardar versión"}
                atajo="Ctrl+S"
                principal
                onClick={() => void guardar()}
                desactivado={guardando || !sinGuardar || estado === "invalido"}
              />
            </>
          )}
        </div>
      </header>
      <div className="editor-cuerpo">
        <Paleta
          catalogo={catalogo}
          flujos={flujos}
          soloLectura={soloLectura}
          onAnadir={anadir}
          onAbrirFlujo={props.onAbrirFlujo}
        />
        <main className="editor-lienzo" aria-label="Lienzo" ref={zonaLienzo}>
          <LienzoFlujo
            grafo={vistaCopiloto?.grafo ?? grafo}
            catalogo={catalogo}
            errores={vistaCopiloto ? [] : errores}
            marcas={vistaCopiloto?.marcas ?? marcas}
            soloLectura={soloLectura || vistaCopiloto !== null}
            oscuro={tema === "oscuro"}
            seleccion={seleccion}
            fuentes={fuentes}
            onFuentes={setFuentes}
            onSeleccion={setSeleccion}
            onEditar={editar}
            onAviso={avisar}
            encuadre={encuadre}
            calor={calor}
          />
          {!grafo.nodos.length && (
            <p className="editor-vacio">
              Arrastra nodos desde la paleta o pulsa sobre ellos para empezar.
            </p>
          )}
          {aviso && (
            <div className="editor-aviso">
              <Aviso nivel={aviso.nivel}>{aviso.texto}</Aviso>
            </div>
          )}
          {panel !== null && (
            <PanelSenales
              grafo={grafo}
              valido={valido}
              pestana={panel}
              simbolos={simbolos.data}
              simbolo={simbolo}
              ventana={ventana}
              senales={senales}
              tema={tema}
              onPestana={setPanel}
              onSimbolo={setSimbolo}
              onVentana={setVentana}
              onCerrar={() => {
                setPanel(null);
                setEncuadre((n) => n + 1);
              }}
              onElegir={(id) => setSeleccion(new Set([id]))}
            />
          )}
        </main>
        <aside className="editor-propiedades" aria-label="Propiedades">
          {verCopiloto ? (
            <Copiloto
              grafo={grafo}
              soloLectura={soloLectura}
              onVista={setVistaCopiloto}
              onAceptar={(g) => {
                const vacio = !grafo.nodos.length;
                editar(() => g);
                if (vacio) setEncuadre((n) => n + 1);
              }}
            />
          ) : verTrabajos ? (
            <Trabajos
              estrategia={props.estrategiaId}
              version={version?.numero ?? null}
              sinGuardar={sinGuardar}
              simboloPorDefecto={grafo.simbolo_por_defecto ?? null}
              timeframe={grafo.timeframe}
              grafo={grafo}
            />
          ) : props.verLateral && props.lateral ? (
            props.lateral
          ) : (
            <Propiedades
              key={elegido ?? ""}
              grafo={grafo}
              catalogo={catalogo}
              elegido={
                elegido &&
                (esFuente(elegido) ||
                  grafo.nodos.some((n) => n.id === elegido) ||
                  (esGrupo(elegido) &&
                    (grafo.lienzo?.grupos ?? []).some((g) => g.id === grupoDeVista(elegido))))
                  ? elegido
                  : null
              }
              errores={todosLosErrores}
              soloLectura={soloLectura}
              onCambiar={(g) => editar(() => g)}
              onElegir={(id) => setSeleccion(id === null ? new Set() : new Set([id]))}
            />
          )}
        </aside>
      </div>
      <footer className="editor-pie">
        <span className={`editor-validacion editor-validacion-${estado}`}>
          {textoValidacion[estado]}
        </span>
        <span>
          {grafo.nodos.length} nodos · {grafo.timeframe}
          {grafo.simbolo_por_defecto ? ` · ${grafo.simbolo_por_defecto}` : ""}
        </span>
        {version && (
          <span className="cifras" title={version.hash}>
            v{version.numero} · {version.hash.slice(0, 10)}
          </span>
        )}
        <span className="editor-pie-aviso">
          Resultados sobre datos pasados.
        </span>
      </footer>
    </div>
  );
}
