import type { Carpeta } from "./datos";
import { Provisional } from "./Provisional";

/** Pantalla de validación y examen. Provisional: la sustituye la suya en el paso 6 del plan de la Fase 4. */
export function PantallaValidacion({ carpeta }: { carpeta: Carpeta }) {
  return <Provisional carpeta={carpeta} principal="informe.json" />;
}
