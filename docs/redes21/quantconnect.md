# Fase 21, paso 0: las 8 fichas de QuantConnect (Strategy Library)

2026-11-24. Fuente: `QuantConnect/Tutorials` (Apache-2.0), carpeta `04 Strategy Library/` (02, 04, 05, 08, 16, 17,
102 y 118), clon parcial leído como texto; no se ejecutó nada. Los backtests de cada tutorial son iframes externos
que no están en el clon. Convención aplicada: `docs/redes21/convenciones.md`. Fichas:
`docs/redes21/fichas/quantconnect/<NN>-<nombre>.json`.

**Resultado: 0 de 8 montables, 0 pruebas.**

## Tabla

| # | Estrategia | Montable | Motivo corto | Activo | Temporalidad | Fecha (último commit / primero) | Lo que dice |
|---|---|---|---|---|---|---|---|
| 02 | Reversión y momentum en divisas | no | Regresión OLS y ranking entre 4 pares (sin nodo) | EURUSD, GBPUSD, USDCAD, USDJPY | D1, rebalanceo mensual | 2022-06-15 / 2018-06-04 | 11 % anual, Sharpe 0,8, drawdown 11 % |
| 04 | Dynamic Breakout II | no | Periodo N variable cada día; lecturas dobles (media, ventana) | EURUSD, GBPUSD | D1 | 2022-06-15 / 2018-06-04 | EURUSD: 2,3 % anual, Sharpe 0,31, DD ~14 % (20 % en el resumen); GBPUSD: negativo, DD ~19 % |
| 05 | Dual Thrust | no | SPY no está en el almacén (ES no vale); un nivel frente a dos | SPY | Horaria, decisión diaria | 2019-02-25 / 2018-06-04 | SPY 2004-2017: Sharpe -0,37, DD 65,7 % |
| 08 | Momentum con filtro Hodrick-Prescott | no | Sin nodo HP; señal ambigua (signo o pendiente); 3 pares no están | 7 pares (USDCAD, EURUSD, USDCHF, EURGBP, CADUSD, USDNOK, USDZAR) | D1 | 2022-06-15 / 2018-06-04 | Sharpe 0,05-0,38; anual 0,04-3,3 %; DD 8-30 % (2011-2017) |
| 16 | Anomalía nocturna | no | SPY no está; entrada al cierre y salida a la apertura no caben en el motor | SPY | Diaria | 2022-06-15 / 2018-06-21 | sin cifra (comisiones ~25 % del capital en 20 años anulan el retorno) |
| 17 | Momentum de divisas | no | Ranking de 15 pares, 3 largos y 3 cortos (sin nodo); universo y frecuencia sin declarar | 15 pares sin nombrar | No declarada | 2022-06-15 / 2018-06-21 | sin cifra (2006-2018) |
| 102 | Semana de vencimiento de opciones | no | OEF no está; festivo del vencimiento no se expresa; hora sin declarar | OEF | Minuto, regla diaria | 2022-06-15 / 2018-08-08 | sin cifra propia |
| 118 | Momentum de series temporales | no | Futuros de materias primas no declarados ni en el almacén; pesos por volatilidad inversa entre activos | Futuros CME/ICE/CBOT | D1, mensual | 2019-06-03 / 2019-05-15 | sin cifra |

## Recuento

- **Montables: 0 de 8.** **Pruebas que suman: 0.**
- **Piezas que faltan, por veces:**

| Veces | Pieza |
|---|---|
| 3 | Activo que el almacén no tiene (SPY en 05 y 16, OEF en 102; en 08 y 118 también faltan algunos) |
| 3 | Cartera de varios activos a la vez (02, 17, 118) |
| 2 | Ranking entre activos, sección cruzada (02, 17) |
| 1 | Regresión por mínimos cuadrados entrenada fuera de la prueba (02) |
| 1 | Periodo adaptativo que cambia cada día (04) |
| 1 | Filtro de Hodrick-Prescott (08) |
| 1 | Pesos por volatilidad inversa entre activos (118) |
| 1 | Entrada al cierre y salida a la apertura siguiente (16) |
| 1 | Calendario de vencimiento con la regla del festivo (102) |

- **Ambigüedades que bloquean (convención 1):** 04 (media simple o exponencial, ventana de volatilidad), 05 (un nivel
  o dos), 08 (señal por cambio de signo o por pendiente; 3 o 5 años de historia), 102 (hora de entrada y de salida),
  y 17 y 118 por piezas sin declarar (convención 2).
- **Si se aceptara sustituir SPY por ES** (la convención no lo permite), 05 y 16 seguirían bloqueadas: 05 por la
  ambigüedad del nivel y 16 por la ejecución al cierre.

## Lookahead

- **08 (Hodrick-Prescott): no en esta implementación,** porque recalcula el filtro cada día con datos hasta hoy.
  El propio texto advierte que la tendencia pasada cambia con cada dato nuevo; una versión calculada una sola vez
  sobre toda la serie sí miraría el futuro.
- **16 (nocturna):** no mira el futuro, pero exige comprar al cierre de t, que el motor no hace (ejecuta en la
  apertura de t+1).
- Las demás: ninguno visible; el instante en que 04 compara el ask con el máximo de N jornadas no queda claro.

## Otros hallazgos

- Contradicciones dentro de los textos: 04 da dos drawdowns para EURUSD (20 % y unos 14 %), 05 dice en el resumen que
  «superó al mercado» y en la conclusión da Sharpe -0,37 y drawdown de 65,7 %, 02 habla de logaritmos y el código usa
  el cierre sin logaritmo, 08 dice 3 años de historia y el código usa 5.
- Tres de las ocho (16, 17, 102) son notas cortas de Quantpedia sin cifra de rendimiento; la 118 también.
