import type { CSSProperties } from "react";
import { colorTipo, ETIQUETA_TIPO, type TipoPuerto } from "./tipos";

interface Props {
  tipo: TipoPuerto;
  /** Con cable conectado el puerto va relleno; libre, solo con borde. */
  conectado?: boolean;
}

export function Puerto({ tipo, conectado = false }: Props) {
  const estilo = { "--color-puerto": colorTipo(tipo) } as CSSProperties;
  return (
    <span
      className={`puerto${conectado ? " puerto-conectado" : ""}`}
      style={estilo}
      title={`${ETIQUETA_TIPO[tipo]}${conectado ? " (conectado)" : ""}`}
      data-tipo={tipo}
    />
  );
}
