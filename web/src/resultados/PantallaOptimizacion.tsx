import type { Carpeta } from "./datos";
import { Provisional } from "./Provisional";

/** Pantalla de optimización y Auto-Pro. Provisional: la sustituye la suya en el paso 6 del plan de la Fase 4. */
export function PantallaOptimizacion({ carpeta }: { carpeta: Carpeta }) {
  return <Provisional carpeta={carpeta} principal="resultados.json" />;
}
