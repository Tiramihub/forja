# Campaña binaria del banco de reglas

Contrato 4 (tasa base por hora, sin huecos, sin barras anómalas, un solo lado por regla; la tasa base se estratifica por hora y por el signo de la barra de la señal), pago del 80,0 %, vencimientos 1, 3, 5. Huella `60f124b4a7df72cd`. Activos: 29.

## El embudo

| Etapa | Número |
|---|---|
| Ficheros de fuentes leídos | 235 |
| Fichas válidas | 227 |
| Fichas montables | 24 |
| Reglas montables (un grafo por lado) | 39 |
| Combinaciones de la matriz | 5481 |
| Pruebas medidas (matriz con 1500 contratos o más) | 4390 |
| Hipótesis (q < 0,05 y estables en tercios) | 20 |
| Confirmadas | 0 |
| Contaminadas por la fecha de publicación | 20 |
| Candidatas | 0 |
| Solo seguimiento | 20 |

## Candidatas

Ninguna regla es candidata.

## Solo seguimiento

- iamshakibulislam__gbp-usd-forex-trading-mean-rever.pattern-trader-mq4.96cc9a7e.01.corto en EURCHF M5 a 5 barras (publicada el 2022-08-20; tramo posterior: 0 contratos)
- iamshakibulislam__gbp-usd-forex-trading-mean-rever.pattern-trader-mq4.96cc9a7e.01.corto en GBPAUD M5 a 1 barras (publicada el 2022-08-20; tramo posterior: 22 contratos)
- iamshakibulislam__gbp-usd-forex-trading-mean-rever.pattern-trader-mq4.96cc9a7e.01.corto en NZDCAD M5 a 1 barras (publicada el 2022-08-20; tramo posterior: 19 contratos)
- iamshakibulislam__gbp-usd-forex-trading-mean-rever.pattern-trader-mq4.96cc9a7e.01.corto en NZDCAD M5 a 3 barras (publicada el 2022-08-20; tramo posterior: 18 contratos)
- iamshakibulislam__gbp-usd-forex-trading-mean-rever.pattern-trader-mq4.96cc9a7e.01.corto en NZDCAD M5 a 5 barras (publicada el 2022-08-20; tramo posterior: 18 contratos)
- iamshakibulislam__gbp-usd-forex-trading-mean-rever.pattern-trader-mq4.96cc9a7e.01.largo en AUDNZD M5 a 3 barras (publicada el 2022-08-20; tramo posterior: 57 contratos)
- iamshakibulislam__gbp-usd-forex-trading-mean-rever.pattern-trader-mq4.96cc9a7e.01.largo en AUDNZD M5 a 5 barras (publicada el 2022-08-20; tramo posterior: 53 contratos)
- iamshakibulislam__gbp-usd-forex-trading-mean-rever.pattern-trader-mq4.96cc9a7e.01.largo en EURCHF M5 a 3 barras (publicada el 2022-08-20; tramo posterior: 0 contratos)
- iamshakibulislam__gbp-usd-forex-trading-mean-rever.pattern-trader-mq4.96cc9a7e.01.largo en EURNZD M5 a 1 barras (publicada el 2022-08-20; tramo posterior: 13 contratos)
- iamshakibulislam__gbp-usd-forex-trading-mean-rever.pattern-trader-mq4.96cc9a7e.01.largo en EURNZD M5 a 3 barras (publicada el 2022-08-20; tramo posterior: 13 contratos)
- iamshakibulislam__gbp-usd-forex-trading-mean-rever.pattern-trader-mq4.96cc9a7e.01.largo en GBPAUD M5 a 1 barras (publicada el 2022-08-20; tramo posterior: 22 contratos)
- iamshakibulislam__gbp-usd-forex-trading-mean-rever.pattern-trader-mq4.96cc9a7e.01.largo en GBPNZD M5 a 3 barras (publicada el 2022-08-20; tramo posterior: 12 contratos)
- iamshakibulislam__gbp-usd-forex-trading-mean-rever.pattern-trader-mq4.96cc9a7e.01.largo en GBPNZD M5 a 5 barras (publicada el 2022-08-20; tramo posterior: 11 contratos)
- iamshakibulislam__gbp-usd-forex-trading-mean-rever.pattern-trader-mq4.96cc9a7e.01.largo en NZDCHF M5 a 1 barras (publicada el 2022-08-20; tramo posterior: 12 contratos)
- santiago-cruzlopez__MQL5.1-expert-advisors-ea-011-rsi-v2-ea-mq5.de8878e2.01.corto en GBPAUD M5 a 1 barras (publicada el 2025-04-16; tramo posterior: 0 contratos)
- santiago-cruzlopez__MQL5.1-expert-advisors-ea-011-rsi-v2-ea-mq5.de8878e2.01.corto en NZDCAD M5 a 3 barras (publicada el 2025-04-16; tramo posterior: 0 contratos)
- santiago-cruzlopez__MQL5.1-expert-advisors-ea-011-rsi-v2-ea-mq5.de8878e2.01.corto en NZDUSD M5 a 3 barras (publicada el 2025-04-16; tramo posterior: 0 contratos)
- santiago-cruzlopez__MQL5.1-expert-advisors-ea-011-rsi-v2-ea-mq5.de8878e2.01.corto en NZDUSD M5 a 5 barras (publicada el 2025-04-16; tramo posterior: 0 contratos)
- santiago-cruzlopez__MQL5.1-expert-advisors-ea-011-rsi-v2-ea-mq5.de8878e2.01.largo en EURNZD M5 a 3 barras (publicada el 2025-04-16; tramo posterior: 0 contratos)
- santiago-cruzlopez__MQL5.1-expert-advisors-ea-011-rsi-v2-ea-mq5.de8878e2.01.largo en EURNZD M5 a 5 barras (publicada el 2025-04-16; tramo posterior: 0 contratos)

Una confirmación en un tramo que la regla pudo ver al publicarse no cuenta (contaminada) y no entra en la corrección de las demás. Entonces la candidata necesita las tres a la vez: 300 contratos o más del tramo posterior a su fecha, una binomial a una cola de ese tramo con p menor que 0,05 entre m (las contaminadas con tramo posterior medible de toda la campaña) y que su confirmación contaminada no la contradiga (acierto por encima de lo exigido). Las candidatas no son resultados: pasan al examen del holdout (con permiso, con el umbral dividido entre las examinadas) y al seguimiento.

Las reglas se evalúan al cierre de la barra y entran en la apertura de la siguiente; una regla que la fuente decide dentro de la barra es una regla derivada, no la original.

## Calibración

**Señales al azar**, con la misma frecuencia por hora que cada regla (20 semillas): 0 de 20 pasadas tienen alguna hipótesis confirmada o candidata (criterio: como mucho 1; se cumple).

| Semilla | Hipótesis | Confirmadas | Candidatas |
|---|---|---|---|
| 0 | 0 | 0 | 0 |
| 1 | 0 | 0 | 0 |
| 2 | 0 | 0 | 0 |
| 3 | 0 | 0 | 0 |
| 4 | 0 | 0 | 0 |
| 5 | 0 | 0 | 0 |
| 6 | 0 | 0 | 0 |
| 7 | 0 | 0 | 0 |
| 8 | 0 | 0 | 0 |
| 9 | 0 | 0 | 0 |
| 10 | 0 | 0 | 0 |
| 11 | 0 | 0 | 0 |
| 12 | 0 | 0 | 0 |
| 13 | 0 | 0 | 0 |
| 14 | 0 | 0 | 0 |
| 15 | 0 | 0 | 0 |
| 16 | 0 | 0 | 0 |
| 17 | 0 | 0 | 0 |
| 18 | 0 | 0 | 0 |
| 19 | 0 | 0 | 0 |

**Ventaja plantada** en AUDCAD M5 (copia en memoria) en la entrada de las barras de las 10:00 del servidor, vencimiento 1, 10 repeticiones por celda; la prueba se corrige como si la matriz de 4390 pruebas estuviera entera. Detección de la cadena entera (descubrimiento y confirmación):

| Acierto plantado | Acierto medido | Contratos (descubrimiento) | Detectada |
|---|---|---|---|
| 55,0 % | 53,7 % | 1500 | 0 de 10 |
| 55,0 % | 54,3 % | 7094 | 0 de 10 |
| 55,0 % | 54,4 % | 24791 | 0 de 10 |
| 58,0 % | 56,5 % | 1500 | 0 de 10 |
| 58,0 % | 57,0 % | 7094 | 0 de 10 |
| 58,0 % | 57,1 % | 24791 | 1 de 10 |
| 60,0 % | 58,7 % | 1500 | 0 de 10 |
| 60,0 % | 58,6 % | 7094 | 6 de 10 |
| 60,0 % | 58,7 % | 24791 | 10 de 10 |
| 65,0 % | 63,0 % | 1500 | 10 de 10 |
| 65,0 % | 63,2 % | 7094 | 10 de 10 |
| 65,0 % | 63,2 % | 24791 | 10 de 10 |

Resultados sobre datos pasados.
