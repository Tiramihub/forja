# ADR-0012 — Determinismo bit a bit en la misma plataforma

Fecha: 2026-10-26 · Estado: aceptada

**Contexto.** La especificación pide resultados idénticos bit a bit. Entre el PC (x86) y las
instancias Ampere de Oracle (ARM), el orden de las operaciones en coma flotante, las
librerías matemáticas y Numba pueden dar diferencias en el último bit.

**Decisión.**
- En la misma plataforma, el resultado es idéntico bit a bit.
- Entre plataformas, se exige una diferencia relativa menor de 1e-9 en las métricas y las
  mismas operaciones (entrada, salida y dirección).
- Numba se usa sin `fastmath`.
- Los números aleatorios salen de `numpy.random.Generator(PCG64)` con la semilla
  registrada; nunca del estado global.

**Consecuencias.** El manifiesto registra la plataforma: sistema, arquitectura y versiones
de numpy y numba.
