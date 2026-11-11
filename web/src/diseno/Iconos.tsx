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
  | "alerta"
  | "base"
  | "niveles"
  | "ramas"
  | "embudo"
  | "diana"
  | "ojo"
  | "deshacer"
  | "rehacer"
  | "guardar"
  | "disponer"
  | "historial"
  | "abrir"
  | "descargar"
  | "sol"
  | "luna"
  | "grupo"
  | "nota"
  | "chispa";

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
  base: (
    <path d="M4 6c0-1.7 3.6-3 8-3s8 1.3 8 3-3.6 3-8 3-8-1.3-8-3zM4 6v12c0 1.7 3.6 3 8 3s8-1.3 8-3V6M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3" />
  ),
  niveles: <path d="M3 6h18M3 18h18M6 15l4-5 4 3 4-6" />,
  ramas: <path d="M6 4v6a4 4 0 004 4h8M6 20v-6M15 11l3 3-3 3" />,
  embudo: <path d="M3 5h18l-7 8v6l-4 2v-8z" />,
  diana: <path d="M12 3a9 9 0 110 18 9 9 0 010-18zM12 8a4 4 0 110 8 4 4 0 010-8zM12 12h.01" />,
  ojo: <path d="M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12zM12 9a3 3 0 110 6 3 3 0 010-6z" />,
  deshacer: <path d="M9 14L4 9l5-5M4 9h11a5 5 0 010 10h-3" />,
  rehacer: <path d="M15 14l5-5-5-5M20 9H9a5 5 0 000 10h3" />,
  guardar: <path d="M5 3h11l3 3v15H5zM8 3v5h7V3M8 21v-7h8v7" />,
  disponer: <path d="M3 4h6v6H3zM15 4h6v6h-6zM9 14h6v6H9zM6 10v2h12v-2M12 12v2" />,
  historial: <path d="M3 12a9 9 0 103-6.7M3 4v4h4M12 7v5l3 2" />,
  abrir: <path d="M3 7h6l2 2h10v10H3zM12 17v-5M9.5 14.5L12 12l2.5 2.5" />,
  descargar: <path d="M12 4v11M7 10l5 5 5-5M5 20h14" />,
  sol: (
    <path d="M12 8a4 4 0 110 8 4 4 0 010-8zM12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4" />
  ),
  luna: <path d="M20 14.5A8 8 0 019.5 4 8 8 0 1020 14.5z" />,
  grupo: <path d="M3 3h7v7H3zM14 3h7v7h-7zM8.5 14h7v7h-7zM2 2h20v20H2z" />,
  nota: <path d="M5 3h14v12l-6 6H5zM13 21v-6h6M8 8h8M8 12h5" />,
  chispa: <path d="M12 3l2 6 6 2-6 2-2 6-2-6-6-2 6-2zM19 3v4M17 5h4M5 17v4M3 19h4" />,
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
