import { acotar } from "./geometria";

interface Props {
  /** Fracción de 0 a 1. */
  valor: number;
  etiqueta: string;
}

export function BarraProgreso({ valor, etiqueta }: Props) {
  const pct = Math.round(acotar(valor) * 100);
  return (
    <div className="progreso">
      <div className="progreso-texto">
        <span>{etiqueta}</span>
        <span className="cifras">{pct} %</span>
      </div>
      <div
        className="progreso-pista"
        role="progressbar"
        aria-label={etiqueta}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={pct}
      >
        <div className="progreso-relleno" style={{ width: `${pct}%` }} />
      </div>
    </div>
  );
}
