# ADR-0028 — La serie de conversión viaja con el contexto de la suite

Fecha: 2026-10-30 · Estado: aceptada (Adrián: «lo decides tú», calibración local de la Fase 2)

**Contexto.**
- §4 y `docs/motor.md` piden convertir el beneficio a la divisa de la cuenta con la serie
  del par a la misma hora. El motor ya aceptaba una serie, pero ningún flujo se la daba.
- Con un activo que no gana en USD ni se convierte solo (GDAXI gana en EUR), la validación
  se detenía con `ErrorMercado`.
- **Caso de la calibración.** La prueba de las 500 al azar sobre los 7 mercados reales
  falló en la estrategia 5 de 500, la primera de GDAXI. Solo se habían validado 4.

**Decisión.**
- **`SerieConversion` (`core/engine/mercado.py`).** Los instantes y los valores del par,
  aparte de la serie base. Al construir el mercado se alinea con el último valor conocido
  en cada barra base: nunca uno posterior (sin lookahead). Falla si la serie empieza
  después de la base.
- **De dónde sale.** `serie_conversion` (`core/flujos/backtest.py`) usa la apertura del
  par del almacén: `EURUSD` para EUR, o la inversa de `USDEUR`. Cada uno en su timeframe
  base. Si el par no está, error claro. Si la ficha ya gana en USD o el propio símbolo
  convierte, no devuelve nada.
- **Por dónde viaja.** Un campo opcional `conversion` en `Contexto`, `Tarea`, `Activo`,
  `validar` y `examen`. Sin él, todo se comporta como antes.
- **Dónde se usa.** `forja backtest`, `forja validar` y `forja examen`, y cada activo del
  multiactivo con su propia conversión.

**Consecuencias.**
- GDAXI, ES y NQ se validan en el almacén. Los umbrales y el resto de la suite no cambian.
- **Pendiente.** Los flujos de `forja optimizar`, `forja estres` y Auto-Pro no pasan la
  serie todavía: un activo en EUR sigue fallando ahí con el mismo error.
- La clave de caché de la validación no incluye la serie de conversión. Cambiar el par sin
  cambiar el dataset del activo no cambia la clave.
