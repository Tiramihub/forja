# ADR-0003 — El holdout se cuenta por activo, no solo por estrategia

Fecha: 2026-10-26 · Estado: aceptada

**Contexto.** La especificación permite abrir el holdout "una vez por estrategia
candidata". Pero si se abre el mismo 20 % final de XAUUSD para 10 candidatas y se queda la
que mejor sale, ese tramo deja de ser una prueba limpia: la selección se hizo sobre él.

**Decisión.**
- Cada apertura del holdout se registra con activo, timeframe, tramo, estrategia y fecha.
- El veredicto muestra cuántas aperturas lleva ese tramo y lo trata como prueba múltiple:
  el número de aperturas entra en el Deflated Sharpe del examen final.
- **A partir de 5 aperturas** en el mismo tramo, el reporte avisa de que el holdout está
  gastado. Recomienda esperar a datos nuevos (los posteriores a la última fecha del
  dataset) como examen limpio.
- La fecha de corte del holdout se fija por activo al registrar su primer dataset, y no se
  mueve cuando llegan datos nuevos. Los datos posteriores forman un tramo "fresco" aparte.

**Consecuencias.** El registro de pruebas necesita una tabla de aperturas del holdout desde
la Fase 0.
