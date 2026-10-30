# Resultado de la descarga del catálogo

## Prioridad 1 (7 mercados, M1, Dukascopy, sin `--desde`/`--hasta`)

Fecha: 2026-10-30. Comando: `uv run forja datos descargar --todos --prioridad 1`. Código de salida 0.
Verificación: `Almacen.verificar` 14/14 datasets OK (incluye los 7 M15 previos).

| Símbolo | Dataset | Barras | Desde | Hasta | Cobertura % | Días sin datos | Días por ticks | Huecos largos | Alertas |
|---|---|---|---|---|---|---|---|---|---|
| EURUSD | c6b78483425d139f | 8769863 | 2003-05-04T21:00Z | 2026-10-29T23:59Z | 99.51 | 5 | 0 | 0 | ninguna |
| GBPUSD | ec23b405818c12bc | 8773770 | 2003-05-04T21:00Z | 2026-10-29T23:59Z | 99.56 | 6 | 0 | 0 | ninguna |
| USDJPY | aeb492f6ab14fb4b | 8775627 | 2003-05-04T21:00Z | 2026-10-29T23:59Z | 99.58 | 6 | 0 | 0 | ninguna |
| ES | ed4dda82b824f1fb | 4119072 | 2011-09-19T06:31Z | 2026-10-29T23:59Z | 74.80 | 396 | 0 | 5 | ninguna |
| GDAXI | be9e6ab995bdc5cc | 3928682 | 2013-09-30T15:13Z | 2026-10-29T23:59Z | 81.13 | 266 | 0 | 11 | ninguna |
| NQ | 3c17305c23e44ef9 | 4258055 | 2011-09-19T13:30Z | 2026-10-29T23:59Z | 77.65 | 409 | 0 | 13 | ninguna |
| XAUUSD | 2389404e8cf598c6 | 7977539 | 2003-05-05T00:01Z | 2026-10-29T23:59Z | 90.98 | 40 | 0 | 0 | ninguna |

Mercados guardados: 7 de 7.
Mercados parados: ninguno.
GB usados: unos 2.6 GB en `data_store/` (todo el almacén, incluidos los M15 previos). Disco libre tras la descarga: 1592 GB.

Nota: ES, NQ y GDAXI tienen cobertura entre 75 % y 81 % y muchos días sin datos (en torno al 8 % a 10 % en ES y NQ, y 6 % en GDAXI). Por debajo del umbral de parada del manual (cobertura < 50 %, o más del 30 % de días sin datos), así que no se paró. Se anota aquí para revisarlo antes de usarlos.
