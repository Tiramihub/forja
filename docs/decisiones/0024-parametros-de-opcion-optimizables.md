# ADR-0024 — Parámetros de opción optimizables (grafo 1.1)

Fecha: 2026-10-29 · Estado: aceptada (pregunta 6 del plan de la Fase 2)

**Contexto.**
- El Auto-Pro de StratOS (ADR-0019) optimiza exclusiones de días, horas y lados.
- Los días y las horas son números, pero el lado es una opción (`direccion`: largo, corto
  o ambos).
- En el grafo 1.0 solo los parámetros numéricos pueden ser optimizables.

**Decisión.**
- El grafo pasa a la versión **1.1**.
- Un parámetro de opción admite `optimizable` y `candidatos`, por ejemplo
  `{"valor": "largo", "optimizable": true, "candidatos": ["largo", "corto", "ambos"]}`.
- **Reglas de validación (G10):**
  - un optimizable necesita al menos dos candidatos;
  - todos los candidatos son opciones válidas del catálogo;
  - el `valor` está entre ellos;
  - los candidatos no se repiten.
- **Migración.** El migrador lleva un grafo 1.0 a 1.1 sin cambiar nada más que
  `schema_version`: un 1.0 no tiene opciones optimizables.
- **Hashes.** Igual que en los numéricos:
  - los candidatos entran en los dos hashes;
  - el `valor` de un optimizable entra en `hash_logica`, pero no en `hash_familia`.

  Así, las variantes de lado de una misma estrategia son de la misma familia y suman a su N.

**Consecuencias.**
- Se actualizan §5 de la spec, `docs/grafo.md`, el esquema Pydantic, el validador, los
  hashes y el migrador.
- El optimizador trata cada opción como una dimensión discreta, sin orden: en la meseta,
  su vecino es cualquier otro candidato.
