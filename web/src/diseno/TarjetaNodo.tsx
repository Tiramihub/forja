import type { CSSProperties } from "react";
import { Icono, type NombreIcono } from "./Iconos";
import { Puerto } from "./Puerto";
import type { TipoPuerto } from "./tipos";

interface Props {
  titulo: string;
  subtitulo: string;
  icono: NombreIcono;
  entradas?: TipoPuerto[];
  salidas?: TipoPuerto[];
  onInfo?: () => void;
  onBorrar?: () => void;
  style?: CSSProperties;
}

/** Tarjeta de nodo: icono grande, información, borrar y puertos de color. */
export function TarjetaNodo({
  titulo,
  subtitulo,
  icono,
  entradas = [],
  salidas = [],
  onInfo,
  onBorrar,
  style,
}: Props) {
  return (
    <div className="nodo-envoltorio" style={style}>
      <div className="nodo">
        <div className="nodo-puertos nodo-entradas">
          {entradas.map((t, i) => (
            <Puerto key={i} tipo={t} conectado={i === 0} />
          ))}
        </div>
        <span className="nodo-icono">
          <Icono nombre={icono} tamano={34} />
        </span>
        <div className="nodo-puertos nodo-salidas">
          {salidas.map((t, i) => (
            <Puerto key={i} tipo={t} conectado />
          ))}
        </div>
        <div className="nodo-botones">
          <button
            type="button"
            className="boton-redondo"
            aria-label={`Información de ${titulo}`}
            onClick={onInfo}
          >
            <Icono nombre="info" tamano={14} />
          </button>
          <button
            type="button"
            className="boton-redondo boton-borrar"
            aria-label={`Borrar ${titulo}`}
            onClick={onBorrar}
          >
            <Icono nombre="cerrar" tamano={14} />
          </button>
        </div>
      </div>
      <div className="nodo-titulo">{titulo}</div>
      <div className="nodo-subtitulo">{subtitulo}</div>
    </div>
  );
}
