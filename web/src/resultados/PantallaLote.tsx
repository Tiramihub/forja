import type { Carpeta } from "./datos";
import { Provisional } from "./Provisional";

/** Pantalla de la validación en lote. Provisional: la sustituye la suya en el paso 6 del plan de la Fase 4. */
export function PantallaLote({ carpeta }: { carpeta: Carpeta }) {
  return <Provisional carpeta={carpeta} principal="lote.json" />;
}
