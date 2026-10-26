# ADR-0002 — Python 3.14 en un entorno uv

Fecha: 2026-10-26 · Estado: aceptada

**Contexto.** La especificación original pide Python 3.12. El PC tiene Python 3.14.7 y
`uv` instalados. En PyPI hay ruedas para 3.14 en Windows de numba 0.68, polars 2.1,
duckdb 2.0 y pyarrow 26 (comprobado con `pip index versions` el 2026-10-26).

**Decisión.** Python 3.14, con las versiones fijadas en `pyproject.toml` y `uv.lock`. Si
alguna dependencia deja de tener ruedas para 3.14, se baja a 3.13 con un ADR nuevo, nunca
en silencio.

**Consecuencias.** La Fase 0 comprueba que `uv sync` instala todo y que una función `@njit`
trivial compila.
