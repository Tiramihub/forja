import type { Carpeta } from "./datos";
import { Provisional } from "./Provisional";

/** Pantalla de exportación. Provisional: la sustituye la suya en el paso 6 del plan de la Fase 4. */
export function PantallaExportacion({ carpeta }: { carpeta: Carpeta }) {
  return <Provisional carpeta={carpeta} principal="" />;
}
