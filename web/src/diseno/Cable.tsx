import { rutaCable, type Punto } from "./geometria";
import { colorTipo, type TipoPuerto } from "./tipos";

interface Props {
  desde: Punto;
  hasta: Punto;
  tipo: TipoPuerto;
}

/** Cable curvo coloreado por tipo; va dentro de un <svg>. */
export function Cable({ desde, hasta, tipo }: Props) {
  return (
    <path
      className="cable"
      d={rutaCable(desde, hasta)}
      stroke={colorTipo(tipo)}
      data-tipo={tipo}
    />
  );
}
