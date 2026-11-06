import type { Carpeta } from "./datos";
import { Provisional } from "./Provisional";

/** Pantalla de estrés (Vision Lab). Provisional: la sustituye la suya en el paso 6 del plan de la Fase 4. */
export function PantallaEstres({ carpeta }: { carpeta: Carpeta }) {
  return <Provisional carpeta={carpeta} principal="estres.json" />;
}
