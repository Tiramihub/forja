import {
  Background,
  Controls,
  MiniMap,
  ReactFlow,
  useReactFlow,
  type Connection,
  type EdgeChange,
  type IsValidConnection,
  type NodeChange,
  type NodeTypes,
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import { useCallback, useEffect, useMemo, useState, type DragEvent } from "react";
import type { Catalogo } from "./catalogo";
import {
  anadirNodo,
  borrarNodos,
  borrarNota,
  cambiarGrupo,
  cambiarNota,
  conectar,
  desagrupar,
  desconectar,
  mover,
  plegar,
  puedeConectar,
} from "./edicion";
import { MacroNodo, MarcoGrupo, NotaSuelta } from "./ElementosLienzo";
import {
  aVista,
  esDelLienzo,
  esFuente,
  esGrupo,
  esNota,
  nodoDeVista,
  grupoDeVista,
  PREFIJO_NOTA,
  type CableVista,
  type Marca,
  type NodoVista,
} from "./flujo";
import type { ErrorGrafo, Grafo } from "./modelo";
import { AccionesContexto, NodoLienzo } from "./NodoLienzo";
import { colorCalor, nivelCalor, textoPct } from "./senales";
import { ARRASTRE_TIPO } from "./Paleta";

const TIPOS: NodeTypes = {
  forja: NodoLienzo,
  grupo: MarcoGrupo,
  macro: MacroNodo,
  nota: NotaSuelta,
};

export interface EstadoFuentes {
  posiciones: Record<string, [number, number]>;
  sueltas: string[];
}

interface Props {
  grafo: Grafo;
  catalogo: Catalogo;
  errores: ErrorGrafo[];
  marcas?: Record<string, Marca>;
  soloLectura: boolean;
  oscuro: boolean;
  seleccion: Set<string>;
  fuentes: EstadoFuentes;
  onFuentes: (f: (e: EstadoFuentes) => EstadoFuentes) => void;
  onSeleccion: (s: Set<string>) => void;
  /** Cada edición pasa por aquí y es un paso de deshacer. */
  onEditar: (f: (g: Grafo) => Grafo) => void;
  onAviso: (texto: string) => void;
  /** Cada vez que cambia, el lienzo encuadra todo el grafo (tras abrirlo o autodisponerlo). */
  encuadre: number;
  /** Flow Heatmap: % de barras con la señal encendida por `nodo.entrada`; null, apagado. */
  calor?: Record<string, number> | null;
}

type Medidas = Record<string, { width: number; height: number }>;

/** El lienzo de React Flow. Lo que dibuja sale del grafo en cada render (`aVista`); solo guarda
 * aparte lo que React Flow necesita y no es del grafo: medidas, arrastre en curso y selección. */
export function LienzoFlujo(props: Props) {
  const { grafo, catalogo, errores, marcas, soloLectura, oscuro, seleccion, fuentes } = props;
  const { onFuentes, onSeleccion, onEditar, onAviso, encuadre, calor } = props;
  const rf = useReactFlow();
  useEffect(() => {
    if (encuadre === 0) return;
    // Tras un cambio de tamaño del lienzo, React Flow lo mide en el siguiente cuadro.
    const t = setTimeout(() => void rf.fitView({ padding: 0.15, duration: 200 }), 60);
    return () => clearTimeout(t);
  }, [encuadre, rf]);
  const [medidas, setMedidas] = useState<Medidas>({});
  const [arrastre, setArrastre] = useState<Map<string, [number, number]>>(new Map());
  const [cablesElegidos, setCablesElegidos] = useState<Set<string>>(new Set());

  const vista = useMemo(
    () =>
      aVista(grafo, catalogo, {
        errores,
        marcas,
        soloLectura,
        posFuentes: fuentes.posiciones,
        fuentesSueltas: fuentes.sueltas,
      }),
    [grafo, catalogo, errores, marcas, soloLectura, fuentes],
  );
  const nodos: NodoVista[] = useMemo(
    () =>
      vista.nodos.map((n) => {
        const p = arrastre.get(n.id);
        return {
          ...n,
          position: p ? { x: p[0], y: p[1] } : n.position,
          measured: medidas[n.id],
          selected: seleccion.has(n.id),
        };
      }),
    [vista, arrastre, medidas, seleccion],
  );
  const cables: CableVista[] = useMemo(
    () =>
      vista.cables.map((c) => {
        const base = {
          ...c,
          selected: cablesElegidos.has(c.id),
          className: errores.some((e) => e.nodo === c.target && e.codigo === "G05")
            ? "cable-error"
            : undefined,
        };
        if (!calor) return base;
        const pct =
          calor[`${c.data?.destino ?? c.target}.${c.data?.entrada ?? c.targetHandle ?? ""}`];
        if (pct === undefined) return { ...base, style: { ...c.style, opacity: 0.2 } };
        const tipo = c.data?.tipo === "evento" ? "evento" : "senal";
        return {
          ...base,
          className: "cable-calor",
          style: { stroke: colorCalor(pct, tipo), strokeWidth: 2 + 3 * nivelCalor(pct, tipo) },
          label: textoPct(pct),
          labelShowBg: true,
          labelBgPadding: [4, 2] as [number, number],
          labelBgBorderRadius: 4,
        };
      }),
    [vista, cablesElegidos, errores, calor],
  );

  const alCambiarNodos = useCallback(
    (cambios: NodeChange<NodoVista>[]) => {
      const nuevasMedidas: Medidas = {};
      let elegidos: Set<string> | null = null;
      const moviendo = new Map<string, [number, number]>();
      const soltados = new Map<string, [number, number]>();
      for (const c of cambios) {
        if (c.type === "dimensions" && c.dimensions) nuevasMedidas[c.id] = c.dimensions;
        if (c.type === "select") {
          elegidos ??= new Set(seleccion);
          if (c.selected) elegidos.add(c.id);
          else elegidos.delete(c.id);
        }
        if (c.type === "position" && c.position) {
          (c.dragging ? moviendo : soltados).set(c.id, [c.position.x, c.position.y]);
        }
        if (c.type === "position" && !c.position && c.dragging === false) {
          const p = arrastre.get(c.id);
          if (p) soltados.set(c.id, p);
        }
      }
      if (Object.keys(nuevasMedidas).length) setMedidas((m) => ({ ...m, ...nuevasMedidas }));
      if (elegidos) onSeleccion(elegidos);
      if (moviendo.size) setArrastre((a) => new Map([...a, ...moviendo]));
      if (soltados.size) {
        const delGrafo = new Map<string, [number, number]>();
        const deFuentes: Record<string, [number, number]> = {};
        const delLienzo: [string, [number, number]][] = [];
        for (const [id, p] of soltados) {
          if (esFuente(id)) deFuentes[nodoDeVista(id)] = p;
          else if (esDelLienzo(id)) delLienzo.push([id, p]);
          else delGrafo.set(id, p);
        }
        if (Object.keys(deFuentes).length) {
          onFuentes((f) => ({ ...f, posiciones: { ...f.posiciones, ...deFuentes } }));
        }
        if (delGrafo.size || delLienzo.length) {
          onEditar((g) => {
            let r = mover(g, delGrafo);
            for (const [id, p] of delLienzo) {
              const pos: [number, number] = [Math.round(p[0]), Math.round(p[1])];
              if (esGrupo(id)) r = cambiarGrupo(r, grupoDeVista(id), { posicion: pos });
              else r = cambiarNota(r, id.slice(PREFIJO_NOTA.length), { posicion: pos });
            }
            return r;
          });
        }
        setArrastre((a) => {
          const resto = new Map(a);
          for (const id of soltados.keys()) resto.delete(id);
          return resto;
        });
      }
    },
    [arrastre, seleccion, onSeleccion, onEditar, onFuentes],
  );

  const alCambiarCables = useCallback((cambios: EdgeChange<CableVista>[]) => {
    setCablesElegidos((actual) => {
      let s: Set<string> | null = null;
      for (const c of cambios) {
        if (c.type !== "select") continue;
        s ??= new Set(actual);
        if (c.selected) s.add(c.id);
        else s.delete(c.id);
      }
      return s ?? actual;
    });
  }, []);

  const alBorrar = useCallback(
    ({ nodes, edges }: { nodes: NodoVista[]; edges: CableVista[] }) => {
      const ids = nodes.filter((n) => !esFuente(n.id) && !esDelLienzo(n.id)).map((n) => n.id);
      const sueltas = nodes.filter((n) => esFuente(n.id)).map((n) => nodoDeVista(n.id));
      // Borrar un grupo lo deshace (sus nodos se quedan); borrar una nota la quita.
      const deshechos = nodes.filter((n) => esGrupo(n.id)).map((n) => grupoDeVista(n.id));
      const notasFuera = nodes
        .filter((n) => esNota(n.id))
        .map((n) => n.id.slice(PREFIJO_NOTA.length));
      if (sueltas.length) {
        onFuentes((f) => ({ ...f, sueltas: f.sueltas.filter((s) => !sueltas.includes(s)) }));
      }
      onEditar((g) => {
        let r = g;
        for (const c of edges) if (c.data) r = desconectar(r, c.data.destino, c.data.entrada);
        for (const gid of deshechos) r = desagrupar(r, gid);
        for (const nid of notasFuera) r = borrarNota(r, nid);
        return ids.length ? borrarNodos(r, ids) : r;
      });
      onSeleccion(new Set());
    },
    [onEditar, onFuentes, onSeleccion],
  );

  const conexion = (c: Connection | CableVista) => ({
    origen: nodoDeVista(c.source),
    puerto: c.sourceHandle ?? "",
    destino: c.target,
    entrada: c.targetHandle ?? "",
  });

  const esValida: IsValidConnection<CableVista> = useCallback(
    (c) => !soloLectura && puedeConectar(grafo, catalogo, conexion(c)).ok,
    [grafo, catalogo, soloLectura],
  );

  const alConectar = useCallback(
    (c: Connection) => {
      const x = conexion(c);
      const v = puedeConectar(grafo, catalogo, x);
      if (!v.ok) {
        onAviso(v.motivo);
        return;
      }
      onEditar((g) => conectar(g, x.destino, x.entrada, x.origen, x.puerto));
    },
    [grafo, catalogo, onEditar, onAviso],
  );

  const alSoltar = useCallback(
    (e: DragEvent) => {
      const tipo = e.dataTransfer.getData(ARRASTRE_TIPO);
      const tn = tipo && catalogo.buscar(tipo);
      if (!tn || soloLectura) return;
      e.preventDefault();
      const p = rf.screenToFlowPosition({ x: e.clientX, y: e.clientY });
      if (tn.categoria === "fuente") {
        const nombre = tn.tipo.split(".")[1] ?? "";
        onFuentes((f) => ({
          posiciones: { ...f.posiciones, [nombre]: [Math.round(p.x), Math.round(p.y)] },
          sueltas: f.sueltas.includes(nombre) ? f.sueltas : [...f.sueltas, nombre],
        }));
        return;
      }
      const r = anadirNodo(grafo, tn, catalogo, [p.x, p.y]);
      onEditar(() => r.grafo);
      onSeleccion(new Set([r.id]));
    },
    [grafo, catalogo, soloLectura, rf, onEditar, onFuentes, onSeleccion],
  );

  const acciones = useMemo(
    () => ({
      info: (id: string) => onSeleccion(new Set([id])),
      borrar: (id: string) => {
        onEditar((g) => borrarNodos(g, [id]));
        onSeleccion(new Set());
      },
      plegar: (grupo: string, plegado: boolean) => onEditar((g) => plegar(g, grupo, plegado)),
      escribirNota: (nota: string, texto: string) =>
        onEditar((g) => cambiarNota(g, nota, { texto })),
    }),
    [onEditar, onSeleccion],
  );

  return (
    <AccionesContexto.Provider value={acciones}>
      <div
        className="lienzo-flujo"
        onDragOver={(e) => {
          if (e.dataTransfer.types.includes(ARRASTRE_TIPO)) {
            e.preventDefault();
            e.dataTransfer.dropEffect = "copy";
          }
        }}
        onDrop={alSoltar}
      >
        <ReactFlow<NodoVista, CableVista>
          nodes={nodos}
          edges={cables}
          nodeTypes={TIPOS}
          onNodesChange={alCambiarNodos}
          onEdgesChange={alCambiarCables}
          onDelete={alBorrar}
          onConnect={alConectar}
          isValidConnection={esValida}
          nodesConnectable={!soloLectura}
          deleteKeyCode={soloLectura ? null : ["Delete", "Backspace"]}
          colorMode={oscuro ? "dark" : "light"}
          fitView
          minZoom={0.2}
          maxZoom={2}
          proOptions={{ hideAttribution: false }}
        >
          <Background gap={24} />
          <Controls showInteractive={false} />
          <MiniMap
            style={{ width: 150, height: 100 }}
            pannable
            zoomable
            nodeColor="var(--panel-2)"
            nodeStrokeColor="var(--borde)"
            maskColor="color-mix(in srgb, var(--fondo) 55%, transparent)"
            bgColor="var(--panel)"
          />
        </ReactFlow>
      </div>
    </AccionesContexto.Provider>
  );
}
