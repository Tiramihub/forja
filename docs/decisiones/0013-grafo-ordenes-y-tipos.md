# ADR-0013 — Grafo v1: puerto ORDEN, referencias con puerto y PRECIO como subtipo de SERIE

Fecha: 2026-10-26 · Estado: aceptada

**Contexto.** En el ejemplo de §5, `stop` y `riesgo` no estaban conectados a la orden, y
el esquema no decía cómo referenciar un nodo con varias salidas. Además, la regla G05 del
plan de la Fase 0 ("PRECIO acepta SERIE") admitía dos lecturas.

**Decisión** (preguntas 1 y 2 del plan de la Fase 0, aprobadas por Adrián):
- Nuevo tipo de puerto **ORDEN**. La orden lo expone, y cada salida y el riesgo lo reciben
  como entrada: `"entradas": {"orden": "entrada"}`. Una orden puede tener varias salidas y
  exactamente un riesgo (G08).
- **Referencias:** `"nodo.puerto"`; `"nodo"` a secas da la salida por defecto, la primera
  del catálogo.
- **G05: PRECIO es un subtipo de SERIE.** Una entrada SERIE admite SERIE o PRECIO. Una
  entrada PRECIO solo admite PRECIO, de modo que un oscilador nunca alimenta un precio de
  stop.
- **G00:** los errores de estructura (esquema Pydantic, JSON roto, versión sin migración)
  salen con su propio código, para que G01-G11 queden para las reglas de grafo.

**Consecuencias.**
- El ejemplo de §5 valida con tipos naturales: `ema.serie ← precio.close`.
- Un stop en un nivel de precio necesita una salida PRECIO, no una SERIE genérica.
- Detalle en `docs/grafo.md`.
