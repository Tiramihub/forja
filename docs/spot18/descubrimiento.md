# Descubrimiento de la campaña spot en D1 (fase 18)

Matriz `7228b955e7cbd688`, descubrimiento `a6f07da928bd2dbf`. Solo el tramo de descubrimiento de cada activo (hasta el 2017-12-31): ninguna cifra sale de la confirmación.

## El embudo (filtros del plan §4, acumulados)

| Filtro | Carteras que quedan |
|---|---|
| Las de la matriz | 7 |
| Sharpe > 0.3 en las dos mitades | 1 |
| q de BH < 0.1 (sobre las 7) | 0 |
| Coste < 15% de la ganancia bruta | 0 |
| En positivo con el diferencial ×1,5 (candidatas) | 0 |

Con Sharpe real 0 se espera, a lo sumo, una candidata de siete por azar. Los índices (H6, H7) tienen unos cuatro años de descubrimiento: su potencia es muy baja.

## Las siete carteras

Adrián elige **una** (`forja spot-campana elegir H3`) o ninguna (`elegir ninguna`).

| Hipótesis | Cand. | Miembros | Oper. | Sharpe | Mitad A | Mitad B | p | p sin ya mirada | q BH | Coste % bruta | +×1,5 | Comprar y mantener (Sharpe) | Stops | No pasa |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| H7 Reversión corta en índices | no | 8/8 | 308 | 0,49 | 0,37 | 0,58 | 0,654 | 0,228 | 0,763 | 36 % | sí | 0,66 | 0 | q_bh, coste |
| H2 Momento de 3 meses | no | 10/10 | 432 | 0,29 | 0,43 | 0,15 | 0,060 | 0,060 | 0,418 | 27 % | sí | 0,24 | 1 | sharpe_mitades, q_bh, coste |
| H1 Momento de 12 meses | no | 10/10 | 192 | 0,06 | 0,05 | 0,06 | 0,410 | 0,410 | 0,717 | 58 % | sí | 0,18 | 0 | sharpe_mitades, q_bh, coste |
| H3 Cruce lento | no | 10/10 | 208 | 0,10 | 0,20 | 0,01 | 0,284 | 0,363 | 0,717 | 53 % | sí | 0,18 | 1 | sharpe_mitades, q_bh, coste |
| H4 Ruptura de 55 días | no | 10/10 | 482 | 0,02 | 0,04 | -0,01 | 0,386 | 0,386 | 0,717 | 87 % | sí | 0,26 | 1 | sharpe_mitades, q_bh, coste |
| H5 Ruptura de 20 días | no | 10/10 | 1085 | -0,22 | -0,04 | -0,41 | 0,636 | 0,636 | 0,763 | — | no | 0,24 | 0 | sharpe_mitades, q_bh, coste, spread_x15 |
| H6 Cambio de mes en índices | no | 8/8 | 471 | -0,29 | 0,05 | -0,56 | 0,943 | 0,927 | 0,943 | — | no | 0,67 | 0 | sharpe_mitades, q_bh, coste, spread_x15 |

## Miembros «ya mirada» (la puerta P1-a se juzga sin ellos)

- H3: EURUSD|cruce_ema H3 50-200|ambos|regla, XAUUSD|cruce_ema H3 50-200|ambos|regla
- H6: CHE.IDX|calendario_mes H6 -1a3|largo|regla, ES|calendario_mes H6 -1a3|largo|regla, EUS.IDX|calendario_mes H6 -1a3|largo|regla, FRA.IDX|calendario_mes H6 -1a3|largo|regla, GDAXI|calendario_mes H6 -1a3|largo|regla, NQ|calendario_mes H6 -1a3|largo|regla
- H7: CHE.IDX|rsi H7 rsi2-10|largo|regla, ES|rsi H7 rsi2-10|largo|regla, EUS.IDX|rsi H7 rsi2-10|largo|regla, FRA.IDX|rsi H7 rsi2-10|largo|regla, GDAXI|rsi H7 rsi2-10|largo|regla, NQ|rsi H7 rsi2-10|largo|regla, USA30.IDX|rsi H7 rsi2-10|largo|regla

## Descubrimiento de los índices (decisión de Adrián)

- H6: datos anteriores al inicio fiable (poco fiables): ES|calendario_mes H6 -1a3|largo|regla, NQ|calendario_mes H6 -1a3|largo|regla, USA30.IDX|calendario_mes H6 -1a3|largo|regla, GDAXI|calendario_mes H6 -1a3|largo|regla, EUS.IDX|calendario_mes H6 -1a3|largo|regla, CHE.IDX|calendario_mes H6 -1a3|largo|regla, FRA.IDX|calendario_mes H6 -1a3|largo|regla, GBR.IDX|calendario_mes H6 -1a3|largo|regla
- H7: datos anteriores al inicio fiable (poco fiables): ES|rsi H7 rsi2-10|largo|regla, NQ|rsi H7 rsi2-10|largo|regla, USA30.IDX|rsi H7 rsi2-10|largo|regla, GDAXI|rsi H7 rsi2-10|largo|regla, EUS.IDX|rsi H7 rsi2-10|largo|regla, CHE.IDX|rsi H7 rsi2-10|largo|regla, FRA.IDX|rsi H7 rsi2-10|largo|regla, GBR.IDX|rsi H7 rsi2-10|largo|regla

Resultados sobre datos pasados.
