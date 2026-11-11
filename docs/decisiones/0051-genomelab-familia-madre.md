# ADR-0051: GenomeLab cuenta en la familia de la base y sus ganadores la heredan

**Fecha:** 2026-11-11. **Estado:** aceptada (plan de la fase 7, §1; concreta ADR-0015 y ADR-0027).

**Contexto.**
- §12 y el plan de la fase 7 piden que cada individuo de GenomeLab cuente en el registro y que eso
  endurezca el Deflated Sharpe de los ganadores.
- La familia de una prueba es la estructura del grafo (ADR-0027). Un ganador de GenomeLab suele
  tener otra estructura (otra media, un filtro más, otra salida), así que su familia sería nueva y
  al validarlo su N empezaría casi de cero, aunque salga de cientos de pruebas.

**Decisión.**
- **Cada individuo es una prueba de selección en la familia de la base** (`tipo = "genoma"`), con
  su propia familia en los parámetros (`genoma.familia`). La N de la base sube con cada uno.
- **La familia madre.** El registro guarda enlaces `hija → madre` (tabla `familia_madre`). GenomeLab
  enlaza la familia de cada ganador con la de la base. `contar` y `retornos_seleccion` suman las
  pruebas de la familia y de todas sus madres, de cualquier generación y sin dar vueltas: al validar
  un ganador, su N cuenta toda la búsqueda de la que salió.
- Enlazar es idempotente, y una familia consigo misma no se enlaza.

**Consecuencias.**
- La N de un ganador nunca es menor que el número de individuos de su búsqueda (lo comprueba
  `tests/unit/test_genoma_flujo.py`).
- El diseñador multi-régimen usa el mismo mecanismo: la búsqueda enlaza con la familia de cada
  candidata, y la estrategia elegida con la búsqueda.
