/** Lo que el lienzo dibuja y no es un nodo del grafo (ADR-0039): el marco de un grupo abierto,
 * el macro-nodo de un grupo plegado y las notas sueltas. */
import { Handle, Position, type Node, type NodeProps } from "@xyflow/react";
import { memo, useContext, useState, type CSSProperties } from "react";
import { colorTipo, ETIQUETA_TIPO, Icono } from "../diseno";
import type { DatosGrupo, DatosNota } from "./flujo";
import { AccionesContexto, altoCuadro } from "./NodoLienzo";

export const MarcoGrupo = memo(function MarcoGrupo({
  data,
  selected,
}: NodeProps<Node<DatosGrupo, "grupo">>) {
  const acciones = useContext(AccionesContexto);
  return (
    <div className={`lienzo-grupo${selected ? " lienzo-grupo-elegido" : ""}`}>
      <div className="lienzo-grupo-titulo">
        <Icono nombre="grupo" tamano={14} />
        <span>{data.grupo.nombre}</span>
        {!data.soloLectura && (
          <button
            type="button"
            className="prop-enlace nodrag"
            title="Plegar el grupo en un macro-nodo"
            onClick={() => acciones.plegar?.(data.grupo.id, true)}
          >
            plegar
          </button>
        )}
      </div>
    </div>
  );
});

function estilo(tipo: string): CSSProperties {
  return { "--color-puerto": colorTipo(tipo as never) } as CSSProperties;
}

export const MacroNodo = memo(function MacroNodo({
  data,
  selected,
}: NodeProps<Node<DatosGrupo, "macro">>) {
  const acciones = useContext(AccionesContexto);
  const { grupo, entradas, salidas } = data;
  return (
    <div className={`lienzo-macro${selected ? " lienzo-macro-elegido" : ""}`}>
      <div
        className="lienzo-macro-cuadro"
        style={{ minHeight: altoCuadro(Math.max(entradas.length, salidas.length)) }}
      >
        <div className="nodo-puertos nodo-entradas">
          {entradas.map((p) => (
            <Handle
              key={p.handle}
              id={p.handle}
              type="target"
              position={Position.Left}
              className="puerto lienzo-puerto puerto-conectado"
              style={estilo(p.tipo)}
              title={`Entrada ${p.etiqueta}: ${ETIQUETA_TIPO[p.tipo]}`}
              isConnectable={false}
            />
          ))}
        </div>
        <span className="nodo-icono">
          <Icono nombre="grupo" tamano={30} />
        </span>
        <div className="nodo-puertos nodo-salidas">
          {salidas.map((p) => (
            <Handle
              key={p.handle}
              id={p.handle}
              type="source"
              position={Position.Right}
              className="puerto lienzo-puerto puerto-conectado"
              style={estilo(p.tipo)}
              title={`Salida ${p.etiqueta}: ${ETIQUETA_TIPO[p.tipo]}`}
              isConnectable={false}
            />
          ))}
        </div>
      </div>
      <div className="lienzo-macro-nombre">
        <b>{grupo.nombre}</b>
        <span>{grupo.nodos.length} nodos</span>
        {!data.soloLectura && (
          <button
            type="button"
            className="prop-enlace nodrag"
            title="Desplegar el grupo"
            onClick={() => acciones.plegar?.(grupo.id, false)}
          >
            desplegar
          </button>
        )}
      </div>
    </div>
  );
});

export const NotaSuelta = memo(function NotaSuelta({
  data,
  selected,
}: NodeProps<Node<DatosNota, "nota">>) {
  const acciones = useContext(AccionesContexto);
  const [texto, setTexto] = useState(data.nota.texto);
  return (
    <div className={`lienzo-nota${selected ? " lienzo-nota-elegida" : ""}`}>
      <Icono nombre="nota" tamano={14} />
      <textarea
        className="nodrag nowheel"
        aria-label="Nota del lienzo"
        placeholder="Escribe una nota…"
        // Una nota recién puesta se escribe sin tener que pinchar en ella.
        autoFocus={!data.soloLectura && data.nota.texto === ""}
        value={texto}
        readOnly={data.soloLectura}
        onChange={(e) => setTexto(e.target.value)}
        onBlur={() => texto !== data.nota.texto && acciones.escribirNota?.(data.nota.id, texto)}
      />
    </div>
  );
});
