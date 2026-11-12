# ADR-0054: la fase 9, del hallazgo a la estrategia

**Fecha:** 2026-11-12. **Estado:** aceptada (plan de la fase 9, aprobado con todas las propuestas).

**Contexto.**
- Forja tiene la radiografía de mercado (ADR-0019), el Quant Lab, «Recrear como EA», la validación
  y el examen, pero cada pieza se lanza a mano y activo por activo. La búsqueda de ventajas
  (ADR-0042) apenas ha empezado: el registro tiene 18 pruebas.
- Probar combinaciones de indicadores a ciegas multiplica las pruebas y el sesgo de selección.
  Buscar primero dónde se comporta raro el mercado, y construir después, reduce los grados de
  libertad.
- La radiografía corrige por comparaciones múltiples dentro de un activo; mirar decenas de activos
  con la corrección por separado deja pasar falsos hallazgos.

**Decisión.**
- Se añade la **fase 9** a §15: la **campaña**, que encadena radiografía, confirmación, costes,
  plantillas y validación sobre muchos activos y temporalidades.
- El tramo anterior al corte del holdout se parte por tiempo en **descubrimiento** (60 %) y
  **confirmación** (40 %). La radiografía solo ve el descubrimiento. Cada hipótesis se anota en el
  registro antes de medirse, una sola vez, en la confirmación.
- **Benjamini-Hochberg sobre toda la campaña** (q < 0,05), además de la estabilidad en tercios, y
  otra vez sobre las hipótesis confirmadas.
- Una hipótesis pasa a estrategia solo si su ventaja en la confirmación cubre 1,5 veces el coste de
  ida y vuelta. La estrategia es una plantilla con los parámetros del patrón congelados, salida por
  tiempo al horizonte medido y stop de 2 ATR.
- La campaña **no abre el holdout**: deja candidatas al examen, que se lanza aparte.
- Nodo nuevo `filtro.calendario` (mes y día del mes).

**Consecuencias.**
- §15 gana la fase 9.
- Todo lo que mira la campaña cuenta en el registro: los patrones, las hipótesis y las estrategias.
- La validación de cada estrategia ve también el tramo de descubrimiento; la prueba limpia es la
  confirmación, y el holdout sigue intacto para el examen.
