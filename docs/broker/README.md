# El historial del bróker de binarias (fase 11, ADR-0057)

`forja broker importar <historial.csv> --mapa <mapa.json>` compara las operaciones que exportas
de tu bróker con el M1 de Dukascopy. Forja solo lee el fichero: nunca se conecta al bróker.

El mapa dice cómo se llama cada campo en tu CSV (`mapa-ejemplo.json` es un punto de partida):

| Campo | Qué es |
|---|---|
| `apertura` | Fecha y hora de entrada (con `formato_fecha` y `zona`, p. ej. `Europe/Madrid`) |
| `cierre` o `duracion` | Hora de vencimiento, o la duración (`unidad_duracion`: `s` o `min`) |
| `activo` | `EUR/USD`, `AUD/NZD (OTC)`… (los OTC no tienen referencia y van aparte) |
| `direccion` | `call`/`put`, `up`/`down`, `arriba`/`abajo`… (listas `largo` y `corto` si hace falta) |
| `importe` | Lo apostado |
| `beneficio` o `pago` | El beneficio neto (o lo cobrado, con `"beneficio_bruto": true`), o el pago en % |
| `precio_entrada`, `precio_cierre` | Opcionales: para medir la desviación de la cotización |
| `resultado` | Opcional: `win`/`loss`/`draw`… (listas `gana`, `pierde` y `empate`) |

`separador` y `decimal` (`,` para los CSV en español) completan el mapa. Si me pasas unas filas
de tu historial, el mapa de tu bróker sale de ahí.
