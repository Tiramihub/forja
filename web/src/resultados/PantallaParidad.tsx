import type { Carpeta } from "./datos";
import { Provisional } from "./Provisional";

/** Pantalla de paridad. Provisional: la sustituye la suya en el paso 6 del plan de la Fase 4. */
export function PantallaParidad({ carpeta }: { carpeta: Carpeta }) {
  return <Provisional carpeta={carpeta} principal="paridad.json" />;
}
