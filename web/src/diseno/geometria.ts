export interface Punto {
  x: number;
  y: number;
}

/** Ruta SVG de un cable curvo (Bézier cúbica) de una salida a una entrada. */
export function rutaCable(desde: Punto, hasta: Punto): string {
  const dx = Math.abs(hasta.x - desde.x);
  const holgura = Math.max(40, dx / 2);
  const c1 = { x: desde.x + holgura, y: desde.y };
  const c2 = { x: hasta.x - holgura, y: hasta.y };
  return `M ${desde.x} ${desde.y} C ${c1.x} ${c1.y}, ${c2.x} ${c2.y}, ${hasta.x} ${hasta.y}`;
}

/** Limita un valor a [min, max]; lo no numérico cuenta como min. */
export function acotar(valor: number, min = 0, max = 1): number {
  if (Number.isNaN(valor)) return min;
  return Math.min(max, Math.max(min, valor));
}
