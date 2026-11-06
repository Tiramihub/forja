import type { Carpeta } from "./datos";
import { Provisional } from "./Provisional";

/** Pantalla de backtest. Provisional: la sustituye la suya en el paso 6 del plan de la Fase 4. */
export function PantallaBacktest({ carpeta }: { carpeta: Carpeta }) {
  return <Provisional carpeta={carpeta} principal="metricas.json" />;
}
