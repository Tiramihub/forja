# ADR-0001 — Repositorio propio en D:\forja

Fecha: 2026-10-26 · Estado: aceptada

**Contexto.** El vault (`D:\Cerebro`) es un Obsidian con reglas propias, y su `.gitignore`
prohíbe CSV y binarios. Forja necesita su código, sus pruebas y sus datos de prueba
pequeños.

**Decisión.** Repositorio git propio en `D:\forja`, rama `main`, fuera del vault, como
`D:\trading-bo`.
- Los datos pesados van en `data_store/`, fuera de git.
- El remoto será un repositorio privado de GitHub (cuenta `Tiramihub`) cuando Adrián lo
  pida. Hasta entonces, la integración continua se escribe y se prueba en local.

**Consecuencias.** El vault solo guarda notas sobre Forja (decisiones de investigación y
resultados), no su código.
