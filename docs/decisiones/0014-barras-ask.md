# ADR-0014 — Barras ask opcionales en el formato canónico

Fecha: 2026-10-26 · Estado: aceptada

**Contexto.** La especificación (§4) pide `spread` en las barras y bid/ask solo cuando hay
ticks. Dukascopy da barras ask completas. Son más precisas que un spread por barra, porque
el spread varía dentro de la barra.

**Decisión** (pregunta 3 del plan de la Fase 0, aprobada por Adrián):
- El esquema Arrow fijo añade cuatro columnas anulables: `ask_open`, `ask_high`,
  `ask_low` y `ask_close`. En cada barra vienen las cuatro o ninguna.
- `open`/`high`/`low`/`close` son siempre **bid**.
- El motor usa ask si existe; si no, bid + `spread`; si no hay ninguno de los dos, el
  modelo de spread configurado.

**Consecuencias.**
- El hash del contenido incluye las columnas ask, con su byte de validez.
- Un dataset con ask y el mismo sin ask son datasets distintos.
- Detalle en `docs/datos.md`.
