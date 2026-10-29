# ADR-0023 — Catálogo amplio de mercados, en paralelo a la fase 2

Fecha: 2026-10-28 · Estado: aceptada (D8 de `docs/contraste-stratos.md`)

**Contexto.** StratOS trae 544 mercados ya limpios, de M1 a D1:
- 66 pares de forex;
- 30 materias primas;
- unas 100 cripto;
- 11 índices;
- más de 100 acciones de EE. UU. y acciones europeas.

El ADR-0008 limita la fase 1 a los prioritarios: oro, índices y forex mayores.

**Decisión.**
- **Fase 1.** Sigue con los mercados prioritarios del ADR-0008, para no frenar el motor.
- **Tarea de datos en paralelo a la fase 2.** Se descarga el catálogo amplio:
  - Dukascopy para forex, metales, materias primas, índices y CFD de acciones;
  - Binance para cripto.

  Los mercados que Dukascopy no tenga se cubren con yfinance en D1.
- **Todo pasa por el mismo camino.** Formato canónico, reporte de calidad y dataset
  inmutable (`docs/datos.md`), con su ficha de símbolo.
- **Todo de la máquina.** El objetivo es llegar a un catálogo comparable al de StratOS, con
  todos los mercados en todos los timeframes, como en el plan Power AI y sin límites de
  plan.

**Consecuencias.**
- El catálogo de datos (§4) necesita reanudación de descargas y gestión del disco.
- Los datos van en `data_store/`, fuera de git.
