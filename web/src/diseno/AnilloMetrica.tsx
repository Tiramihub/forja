import { acotar } from "./geometria";

interface Props {
  /** Fracción de 0 a 1. */
  valor: number;
  etiqueta: string;
  /** Texto del centro; por defecto, el porcentaje. */
  texto?: string;
  tamano?: number;
}

const RADIO = 40;
export const CIRCUNFERENCIA = 2 * Math.PI * RADIO;

/** Desplazamiento del trazo para que el anillo muestre `valor`. */
export function desplazamientoAnillo(valor: number): number {
  return CIRCUNFERENCIA * (1 - acotar(valor));
}

export function AnilloMetrica({ valor, etiqueta, texto, tamano = 96 }: Props) {
  const fraccion = acotar(valor);
  return (
    <figure className="anillo" style={{ width: tamano }}>
      <svg
        width={tamano}
        height={tamano}
        viewBox="0 0 100 100"
        role="img"
        aria-label={`${etiqueta}: ${Math.round(fraccion * 100)} %`}
      >
        <circle cx="50" cy="50" r={RADIO} className="anillo-fondo" />
        <circle
          cx="50"
          cy="50"
          r={RADIO}
          className="anillo-valor"
          strokeDasharray={CIRCUNFERENCIA}
          strokeDashoffset={desplazamientoAnillo(valor)}
          transform="rotate(-90 50 50)"
        />
        <text x="50" y="55" textAnchor="middle" className="anillo-texto cifras">
          {texto ?? `${Math.round(fraccion * 100)} %`}
        </text>
      </svg>
      <figcaption className="anillo-etiqueta">{etiqueta}</figcaption>
    </figure>
  );
}
