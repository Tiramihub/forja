# ADR-0008 — Datos de la fase 1: Dukascopy existente; mercados oro, índices y forex

Fecha: 2026-10-26 · Estado: aceptada

**Contexto.** La especificación prefiere los datos del broker, pero todavía no hay broker
elegido: Adrián vive en República Dominicana y las opciones con MT5 están por decidir. El
vault ya tiene históricos de Dukascopy con bid y ask:

| Carpeta | Contenido | Resolución | Periodo |
|---|---|---|---|
| `data_m15/` | 28 pares de forex | M15 | 2010-2026 |
| `data_m15_otros/` | Oro, plata y 12 índices CFD | M15 | 2013-2026 |
| `data_idx/` | ES y NQ CFD | M1 | 2013-2026 |

**Decisión.**
- La fase 1 importa estos ficheros al formato canónico como fuente "dukascopy", con solo
  lectura sobre el vault.
- Mercados prioritarios: XAUUSD, índices (ES, NQ, GDAXI) y EURUSD, GBPUSD y USDJPY.
- El script MQL5 de exportación del broker se escribe en la fase 1, pero la paridad con
  datos del broker espera a tener una cuenta demo.

**Consecuencias.** Mientras no haya M1 de forex y oro, el modelo intrabarra en esos
activos es M15 con "stop primero". Es un sesgo conocido y cuantificado en la nota 87 del
vault (T12), y se marca en los reportes.

**Corrección (2026-10-28, plan de la Fase 1).** Lo comprobado en los ficheros:

| Carpeta | Desde | Excepciones |
|---|---|---|
| `data_m15/` (forex) | 2012 | AUDUSD tiene datos desde 2010, y EURJPY y USDJPY desde 2011. Los ficheros de 2010-2011 del resto solo tienen la cabecera |
| `data_m15_otros/` (oro e índices) | 2013 | XAGUSD empieza en 2014 y AEX en 2017 |
| `data_idx/` (ES y NQ, M1) | 2013-01 | — |

Dukascopy rellena los festivos con barras planas de volumen 0. Se eliminan al importar y se
registran en `calidad.json`.
