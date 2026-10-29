# ADR-0020 — GenomeLab como investigación, sin camuflaje ante las prop firms

Fecha: 2026-10-28 · Estado: aceptada (D5 de `docs/contraste-stratos.md`)

**Contexto.** StratOS presenta su Genoma Lab también como una forma de crear variantes
α/β/γ de un bot "para que las prop firms no detecten la misma estrategia". Esa finalidad
sirve para engañar a la firma, y suele violar sus condiciones.

**Decisión.**
- GenomeLab se mantiene como en §12: variantes de estructura y parámetros con penalización
  de complejidad. Cada individuo cuenta en la N, y los ganadores pasan por la suite y el
  holdout.
- Las variantes α/β/γ se generan como **familias de investigación**.
- Forja no tiene ninguna función pensada para ocultar a una firma que dos cuentas operan la
  misma estrategia.

**Consecuencias.** Ninguna sobre el resto del alcance.
