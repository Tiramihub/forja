# ADR-0015 — Qué suma a N, holdout en tiempo de calendario e identidad de una prueba

Fecha: 2026-10-26 · Estado: aceptada

**Contexto.** La especificación pide registrar toda prueba y corregir el veredicto por su
número, pero no decía qué cuenta ni cómo se mide el 20 % del holdout.

**Decisión** (preguntas 4 y 5 del plan de la Fase 0, aprobadas por Adrián):
- **N.** Al número de pruebas N suma toda prueba de **selección** distinta: un backtest
  con otros parámetros, una combinación optimizada, una variante genética o una idea
  probada a mano.
  - No suman las repeticiones exactas, ni las pruebas de robustez (sensibilidad,
    Monte Carlo, azar), ni la paridad.
  - Las que no suman se registran igual, para el reporte.
- **Holdout.** El 20 % se mide en **tiempo de calendario**, no en barras. Se calcula sobre
  el dataset con el que se registra el activo por primera vez y se congela; no se mueve
  cuando llegan datos nuevos.
- **Identidad de una prueba.** Además de lo que pedía el plan (hash de lógica, parámetros,
  dataset, símbolo, timeframe, tramo, costes, versión del motor y semilla), entran el
  **tipo** y el **periodo** (desde/hasta). Así, dos pruebas distintas que solo se
  diferenciaban en eso ya no se cuentan como una sola.
- Una prueba en el tramo holdout solo se registra si la estrategia tiene una apertura
  libre en ese activo, y queda ligada a ella.

**Consecuencias.**
- El registro distingue `cuenta_seleccion` por prueba.
- Una ejecución en el holdout sin su apertura no se puede anotar.
- Detalle en `docs/registro.md`.
