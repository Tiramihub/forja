# Porcentaje de acierto de las 26 parejas de fondeo

Medido el 2026-11-16 con `forja backtest` (lotes exactos, costes activos, todo el tramo anterior al holdout; ningún holdout abierto). Las 26 están **rechazadas** por la validación (`docs/fondeo/diagnostico.md`): el acierto solo no decide nada, cuenta junto con cuánto se gana y se pierde por operación.

| Estrategia | Activo | Operaciones | Acierto | Ganancia media / pérdida media | Profit factor | Resultado medio por operación (en R) |
|---|---|---|---|---|---|---|
| orb-indices-eeuu | USA30.IDX | 2667 | 29,2 % | 2,11 | 0,87 | -0,067 |
| orb-indices-eeuu | NQ | 3027 | 28,8 % | 2,15 | 0,87 | -0,067 |
| orb-indices-eeuu | ES | 3060 | 26,1 % | 2,32 | 0,82 | -0,121 |
| orb-indices-europa | GDAXI | 2609 | 23,4 % | 3,40 | 1,04 | 0,045 |
| orb-indices-europa | EUS.IDX | 2535 | 14,9 % | 2,99 | 0,52 | -0,419 |
| rsi2-indices | ES | 102 | 74,5 % | 0,47 | 1,39 | 0,063 |
| rsi2-indices | NQ | 100 | 71,0 % | 0,63 | 1,53 | 0,084 |
| rsi2-indices | USA30.IDX | 93 | 69,9 % | 0,74 | 1,71 | 0,096 |
| rsi2-indices | GDAXI | 67 | 65,7 % | 0,45 | 0,86 | -0,027 |
| rsi2-indices | EUS.IDX | 61 | 68,9 % | 0,49 | 1,08 | 0,016 |
| rsi2-indices | FRA.IDX | 87 | 66,7 % | 0,50 | 1,00 | 0,000 |
| rsi2-indices | CHE.IDX | 90 | 63,3 % | 0,48 | 0,83 | -0,038 |
| rango-asiatico-oro | XAUUSD | 10363 | 11,7 % | 1,09 | 0,14 | -0,373 |
| deriva-nocturna | ES | 2185 | 44,5 % | 0,96 | 0,77 | -0,093 |
| deriva-nocturna | NQ | 2110 | 48,5 % | 1,00 | 0,94 | -0,020 |
| deriva-nocturna | USA30.IDX | 2079 | 46,2 % | 1,04 | 0,89 | -0,041 |
| cambio-de-mes | ES | 144 | 51,4 % | 0,92 | 0,98 | -0,004 |
| cambio-de-mes | NQ | 142 | 50,0 % | 1,03 | 1,03 | 0,005 |
| cambio-de-mes | USA30.IDX | 125 | 50,4 % | 0,89 | 0,91 | -0,016 |
| cambio-de-mes | GDAXI | 123 | 45,5 % | 0,95 | 0,79 | -0,041 |
| 78343-lunes-ibs | ES | 108 | 56,5 % | 1,38 | 1,79 | 0,036 |
| 78343-lunes-ibs | GBR.IDX | 104 | 51,0 % | 1,00 | 1,04 | 0,002 |
| 78293-ruptura-londres | XAUUSD | 4710 | 31,7 % | 0,81 | 0,37 | -0,273 |
| 68082-falsa-ruptura | XAUUSD | 12122 | 25,2 % | 1,22 | 0,41 | -0,325 |
| 68082-falsa-ruptura | ES | 8729 | 26,1 % | 1,82 | 0,64 | -0,316 |
| 74135-cruce-ema | EURUSD | 4663 | 33,5 % | 1,89 | 0,95 | -0,023 |

El número de operaciones puede diferir del de `diagnostico.md` en alguna pareja: aquí es un backtest de todo el tramo y allí la suma de los tramos de la validación.

Resultados sobre datos pasados.
