import type { ReactNode } from "react";

export type NombreIcono =
  | "tendencia"
  | "balanza"
  | "puerta"
  | "calculadora"
  | "escudo"
  | "martillo"
  | "info"
  | "cerrar"
  | "alerta";

const TRAZOS: Record<NombreIcono, ReactNode> = {
  tendencia: <path d="M3 17l6-6 4 4 8-8M15 7h6v6" />,
  balanza: <path d="M12 3v18M5 7h14M5 7l-3 7a3 3 0 006 0zM19 7l-3 7a3 3 0 006 0zM8 21h8" />,
  puerta: <path d="M6 3h8v18H6zM14 5l5 2v12l-5 2M10 12h.01" />,
  calculadora: (
    <path d="M6 3h12v18H6zM9 7h6M9 12h.01M12 12h.01M15 12h.01M9 16h.01M12 16h.01M15 16h.01" />
  ),
  escudo: <path d="M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6zM9 9l6 6M15 9l-6 6" />,
  martillo: <path d="M14 4l6 6-3 3-6-6zM12 9l-8 8 3 3 8-8" />,
  info: <path d="M12 8h.01M11 12h1v5h1" />,
  cerrar: <path d="M7 7l10 10M17 7L7 17" />,
  alerta: <path d="M12 4l9 16H3zM12 10v4M12 17h.01" />,
};

interface Props {
  nombre: NombreIcono;
  tamano?: number;
}

export function Icono({ nombre, tamano = 24 }: Props) {
  return (
    <svg
      width={tamano}
      height={tamano}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={1.8}
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      {TRAZOS[nombre]}
    </svg>
  );
}
