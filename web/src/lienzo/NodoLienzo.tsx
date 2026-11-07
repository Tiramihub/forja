import { Handle, Position, type NodeProps } from "@xyflow/react";
import { createContext, memo, useContext, type CSSProperties } from "react";
import { colorTipo, ETIQUETA_TIPO, Icono, type TipoPuerto } from "../diseno";
import { iconoDe, nombreCorto } from "./catalogo";
import { idVista, type NodoForja, type PuertoVista } from "./flujo";

export interface AccionesNodo {
  /** Recibe el id de la vista (las fuentes llevan el prefijo `fuente:`). */
  info: (idVista: string) => void;
  borrar: (id: string) => void;
  /** Grupos y notas del lienzo (ADR-0039). */
  plegar?: (grupo: string, plegado: boolean) => void;
  escribirNota?: (nota: string, texto: string) => void;
}

/** Los botones de información y borrar de cada nodo llaman al editor por aquí. */
export const AccionesContexto = createContext<AccionesNodo>({ info: () => {}, borrar: () => {} });

/** Alto del cuadro del nodo para que quepan sus puertos (12 px cada uno y 10 entre ellos). */
export function altoCuadro(puertos: number): number {
  return Math.max(78, puertos * 22 + 14);
}

function estiloPuerto(tipo: TipoPuerto): CSSProperties {
  return { "--color-puerto": colorTipo(tipo) } as CSSProperties;
}

function titulo(p: PuertoVista, lado: "entrada" | "salida"): string {
  const extra = p.opcional ? ", opcional" : "";
  return `${lado === "entrada" ? "Entrada" : "Salida"} ${p.nombre}: ${ETIQUETA_TIPO[p.tipo]}${extra}`;
}

/** Un nodo del lienzo: la tarjeta del sistema de diseño con los puertos de React Flow. */
export const NodoLienzo = memo(function NodoLienzo({ data, selected }: NodeProps<NodoForja>) {
  const { tipo, nodo, entradas, salidas, errores, marca } = data;
  const acciones = useContext(AccionesContexto);
  const fuente = nodo === null;
  const alto = altoCuadro(Math.max(entradas.length, salidas.length));
  const clases = [
    "nodo-envoltorio",
    "lienzo-nodo",
    selected ? "lienzo-nodo-elegido" : "",
    errores.length ? "lienzo-nodo-error" : "",
    marca ? `lienzo-nodo-${marca}` : "",
    fuente ? "lienzo-nodo-fuente" : "",
  ]
    .filter(Boolean)
    .join(" ");
  return (
    <div className={clases} data-nodo={data.id} title={errores.map((e) => e.mensaje).join("\n")}>
      <div className="nodo" style={{ height: alto }}>
        <div className="nodo-puertos nodo-entradas">
          {entradas.map((p) => (
            <Handle
              key={p.nombre}
              id={p.nombre}
              type="target"
              position={Position.Left}
              className={`puerto lienzo-puerto${p.conectado ? " puerto-conectado" : ""}${p.opcional ? " lienzo-puerto-opcional" : ""}`}
              style={estiloPuerto(p.tipo)}
              title={titulo(p, "entrada")}
              data-tipo={p.tipo}
            />
          ))}
        </div>
        <span className="nodo-icono">
          <Icono nombre={iconoDe(tipo.categoria)} tamano={34} />
        </span>
        <div className="nodo-puertos nodo-salidas">
          {salidas.map((p) => (
            <Handle
              key={p.nombre}
              id={p.nombre}
              type="source"
              position={Position.Right}
              className={`puerto lienzo-puerto${p.conectado ? " puerto-conectado" : ""}`}
              style={estiloPuerto(p.tipo)}
              title={titulo(p, "salida")}
              data-tipo={p.tipo}
            />
          ))}
        </div>
        <div className="nodo-botones">
          <button
            type="button"
            className="boton-redondo nodrag"
            aria-label={`Información de ${data.id}`}
            onClick={() => acciones.info(idVista(data.id, fuente))}
          >
            <Icono nombre="info" tamano={14} />
          </button>
          {!fuente && !data.soloLectura && (
            <button
              type="button"
              className="boton-redondo boton-borrar nodrag"
              aria-label={`Borrar ${data.id}`}
              onClick={() => acciones.borrar(data.id)}
            >
              <Icono nombre="cerrar" tamano={14} />
            </button>
          )}
        </div>
        {errores.length > 0 && (
          <span className="lienzo-nodo-aviso" aria-label={`${errores.length} errores`}>
            {errores.length}
          </span>
        )}
      </div>
      <div className="nodo-titulo">{data.id}</div>
      <div className="nodo-subtitulo">{fuente ? "fuente" : nombreCorto(tipo.tipo)}</div>
      {nodo?.nota && <div className="lienzo-nota">{nodo.nota}</div>}
    </div>
  );
});
