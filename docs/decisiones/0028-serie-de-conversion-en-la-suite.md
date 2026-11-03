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
- **Dónde se usa.** En todos los flujos: `forja backtest`, `optimizar`, `autopro`, `validar`,
  `validar-lote`, `examen` y `estres`, y cada activo del multiactivo con su propia conversión.
- **Se puede rehacer (añadido el 2026-11-02).** El manifiesto y el informe guardan el par y su
  dataset (`conversion`), y `verificar()` comprueba que siguen en el almacén.
  - La clave de la carpeta de resultados los incluye, solo si hay conversión. Los activos
    en USD conservan sus carpetas.
  - El examen y la reproducibilidad del Auto-Pro usan el dataset guardado, no el más reciente.
- **El holdout (añadido el 2026-11-02).**
  - **Vision Lab.** Sus caminos caen después del corte, así que solo usa los tipos de cambio
    anteriores al corte del activo: en las fechas simuladas se queda el último conocido.
  - **El holdout del propio par.** Un activo que empieza más tarde que el par (GDAXI desde
    2013, EURUSD desde 2011) tiene su corte después que el del par. Sus tramos usan tipos de
    cambio de dentro del holdout del EURUSD. Se acepta: esos valores solo pasan el beneficio
    a la divisa de la cuenta y no intervienen en ninguna señal ni en la selección, y sin ellos
    el beneficio estaría mal medido.

**Consecuencias.**
- GDAXI, ES y NQ se validan en el almacén. Los umbrales y el resto de la suite no cambian.
- **Límite.** La identidad de una prueba en el registro no incluye el dataset del par. La
  misma prueba repetida con otro dataset del par cuenta como repetición. No cambia la N de
  forma apreciable, y el manifiesto dice cuál se usó.
