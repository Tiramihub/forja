/** La operación (plan de la fase 7, §5): sesiones de papel, EAs de la demo con su watchdog,
 * deriva, semáforo, interruptor y alertas. El semáforo solo propone: nada cambia una cuenta. */
import { ErrorApi } from "../lienzo/api";

export type Color = "verde" | "amarillo" | "rojo" | "sin_datos";

export interface Deriva {
  operaciones: number;
  acumulado: number;
  banda: [number, number, number, number, number] | null;
  fuera: "abajo" | "arriba" | null;
  color: Color;
  motivos: string[];
}

export interface OperacionPapel {
  orden: string;
  direccion: number;
  lotes: number;
  precio_entrada: number;
  precio_salida: number;
  motivo: string;
  neto: number;
  r: number | null;
  entrada: string;
  salida: string;
}

export interface EstadoPapel {
  hasta: string;
  barras: number;
  balance: number;
  equity: number;
  cerradas: OperacionPapel[];
  abiertas: OperacionPapel[];
  equity_curva: [number, number][];
  operaciones: number;
  color: Color;
  deriva: Deriva | null;
  propuesta: string;
  actualizado: string;
}

export interface SesionPapel {
  id: string;
  nombre: string;
  simbolo: string;
  fuente: string;
  capital: number;
  validacion: string | null;
  desde: string;
  creada: string;
  parada: boolean;
  /** El proceso del papel dejó de escribir (la API se reinició, el PC se apagó). */
  sin_actualizar?: boolean;
  estado: Partial<EstadoPapel> | null;
}

export interface Vigilancia {
  ea_id: string;
  simbolo: string;
  desde: string;
  hasta: string;
  alerta: boolean;
  color: Color | null;
  propuesta: string | null;
  deriva: Deriva | null;
  coincidencia: number | null;
  netos_reales: number[];
  avisos: string[];
  parado: boolean | null;
  carpeta: string;
}

export interface Alerta {
  momento: string;
  nivel: "info" | "aviso" | "alerta";
  origen: string;
  texto: string;
}

async function pedir<T>(ruta: string, metodo = "GET", cuerpo?: unknown): Promise<T> {
  const r = await fetch(ruta, {
    method: metodo,
    headers: cuerpo === undefined ? undefined : { "Content-Type": "application/json" },
    body: cuerpo === undefined ? undefined : JSON.stringify(cuerpo),
  });
  if (!r.ok) {
    let detalle: unknown = undefined;
    try {
      detalle = ((await r.json()) as { detail?: unknown }).detail;
    } catch {
      /* sin cuerpo JSON */
    }
    throw new ErrorApi(r.status, detalle);
  }
  return (await r.json()) as T;
}

export const apiVivo = {
  sesiones: () => pedir<SesionPapel[]>("/api/vivo/sesiones"),
  sesion: (id: string) => pedir<SesionPapel>(`/api/vivo/sesiones/${id}`),
  nueva: (p: {
    estrategia: number;
    numero: number;
    simbolo: string;
    capital: number;
    validacion: string | null;
  }) => pedir<{ sesion: string }>("/api/vivo/sesiones", "POST", p),
  parar: (id: string) => pedir<SesionPapel>(`/api/vivo/sesiones/${id}/parar`, "POST"),
  reanudar: (id: string) => pedir<{ sesion: string }>(`/api/vivo/sesiones/${id}/reanudar`, "POST"),
  vigilancias: () => pedir<Vigilancia[]>("/api/vivo/vigilancias"),
  pararEa: (id: string) =>
    pedir<{ parado: boolean }>(`/api/vivo/ea/${encodeURIComponent(id)}/parar`, "POST"),
  reanudarEa: (id: string) =>
    pedir<{ parado: boolean }>(`/api/vivo/ea/${encodeURIComponent(id)}/reanudar`, "POST"),
  alertas: () => pedir<Alerta[]>("/api/vivo/alertas"),
};

export const NOMBRE_COLOR: Record<Color, string> = {
  verde: "Verde",
  amarillo: "Amarillo",
  rojo: "Rojo",
  sin_datos: "Sin datos",
};

/** La curva real (beneficio acumulado por operación) y la banda del abanico en cada punto, para
 * dibujarlas juntas. Sin abanico, solo la curva. */
export function curvaAcumulada(netos: number[]): number[] {
  const out: number[] = [];
  let s = 0;
  for (const n of netos) {
    s += n;
    out.push(Math.round(s * 100) / 100);
  }
  return out;
}

/** Los símbolos en que tiene sentido el papel propio: cripto de Binance. */
export function esCripto(simbolo: string): boolean {
  return /USDT$|BUSD$|USDC$/.test(simbolo.toUpperCase());
}

/** Si el botón de la sesión la reanuda (parada, o con el proceso muerto) o la para. */
export function seReanuda(s: SesionPapel): boolean {
  return s.parada || Boolean(s.sin_actualizar);
}

/** El texto corto del estado de una sesión. */
export function estadoSesion(s: SesionPapel): string {
  if (s.parada) return "Detenida (interruptor)";
  if (s.sin_actualizar) return "Sin actualizar: el papel no está corriendo";
  if (!s.estado) return "Esperando la primera barra";
  return `Hasta ${(s.estado.hasta ?? "").slice(0, 16).replace("T", " ")}`;
}
