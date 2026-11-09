# ADR-0042: el foco de Forja es encontrar las mejores ventajas

**Fecha:** 2026-11-09. **Estado:** aceptada (Adrián, 2026-11-09). Cambia el tono de §1 y la regla
de CLAUDE.md sobre la rentabilidad.

**Contexto.**
- La spec presentaba Forja como una plataforma cuyo valor era «rechazar ventajas falsas» y repetía
  «no promete rentabilidad» en cada pantalla, reporte y comando.
- Adrián: el trading no tiene la rentabilidad asegurada y eso ya se sabe; repetirlo en todas partes
  hace la herramienta pesimista. Lo que busca es **encontrar los mejores números**.

**Decisión.**
- **El objetivo de Forja es encontrar ventajas y elegir las mejores.** La validación sigue igual de
  exigente porque es lo que hace que unos buenos números sean de fiar, no un fin en sí misma.
- Los mensajes hablan de lo que se ha encontrado y de cuánto aguanta, con un tono constructivo.
  Un veredicto que no pasa dice qué le falta, no solo que se rechaza.
- **Nada presenta un resultado pasado como garantía**, pero el aviso es una sola nota discreta
  («Resultados sobre datos pasados»), en el pie de las pantallas y de los reportes. No se repite en
  cada comando ni en cada panel.
- Las reglas de rigor no cambian: sin lookahead, holdout, costes por defecto, registro de pruebas,
  control de beta y corrección por la N.

**Consecuencias.**
- Se reescriben los textos de la interfaz, del CLI y de los reportes, y sus pruebas.
- CLAUDE.md cambia la regla «Forja nunca promete rentabilidad» por la de este ADR.
