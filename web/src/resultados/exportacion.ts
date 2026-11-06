/** Lógica de la pantalla de exportación: qué hay en `resultados/ea-<hash>/`. */
import type { Carpeta } from "./datos";

type Fichero = Carpeta["ficheros"][number];

export interface FicherosEa {
  codigo: Fichero | null;
  compilado: Fichero | null;
  registro: Fichero | null;
}

/** El código (`.mq5` o `.mq4`), el compilado (`.ex5`) y el registro de compilación (`.log`). */
export function ficherosEa(ficheros: Fichero[]): FicherosEa {
  const con = (...ext: string[]) =>
    ficheros.find((f) => ext.some((e) => f.nombre.toLowerCase().endsWith(e))) ?? null;
  return { codigo: con(".mq5", ".mq4"), compilado: con(".ex5"), registro: con(".log") };
}

export function lenguajeDe(nombre: string): "MQL4" | "MQL5" {
  return nombre.toLowerCase().endsWith(".mq4") ? "MQL4" : "MQL5";
}
