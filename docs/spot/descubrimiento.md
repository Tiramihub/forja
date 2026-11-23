# Descubrimiento de la campaña spot (fase 17)

Matriz `dcec564a7c21e1f2`, descubrimiento `b34adf3d8508d787`. Solo el tramo de descubrimiento de cada activo (hasta el 2017-12-31): ninguna cifra de este informe sale de la confirmación.

## El embudo (filtros del plan §3, acumulados)

| Filtro | Combinaciones que quedan |
|---|---|
| Las de la matriz | 416 |
| Más de 150 operaciones | 388 |
| Sharpe > 0.3 en las dos mitades | 0 |
| q de BH < 0.1 (sobre las 416) | 0 |
| Coste < 15% de la ganancia bruta | 0 |
| En positivo con el diferencial ×1,5 (candidatas) | 0 |

Con Sharpe real 0 se esperan unas 2 o 3 candidatas de 416 por azar.

## Propuesta mecánica (§4, con las «ya mirada» marcadas)

Ninguna: no hay candidatas que pasen la regla del §4.

## Propuesta mecánica sin las «ya mirada»

Ninguna: no hay candidatas que pasen la regla del §4.

## Todas las combinaciones (por mínimo de los Sharpe de las mitades, de mayor a menor)

Adrián puede elegir cualquiera, sea candidata o no: `forja spot-campana elegir` avisa de lo que no cumpla. «Ya mirada»: la pareja activo-familia tiene pruebas desde 2018; su confirmación es descriptiva.

| Id | Cand. | Ya mirada | Oper. | Sharpe | Mitad A | Mitad B | p azar | p diaria | q BH | Coste % bruta | +×1,5 | No pasa |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| EURUSD|rsi rsi14-30|corto|tiempo | no | no | 123 | 0,63 | 0,52 | 0,73 | 0,015 | 0,005 | 0,195 | 12 % | sí | operaciones, q_bh |
| EURUSD|momento N24|largo|tiempo | no | no | 2184 | 0,31 | 0,27 | 0,34 | 0,003 | 0,097 | 0,453 | 82 % | sí | q_bh, coste, sharpe_mitades |
| EURUSD|bollinger k2.0|largo|tiempo | no | no | 2293 | 0,28 | 0,30 | 0,26 | 0,004 | 0,117 | 0,461 | 81 % | sí | q_bh, coste, sharpe_mitades |
| EURUSD|cruce_ema 50-200|corto|tiempo | no | sí | 244 | 0,29 | 0,38 | 0,22 | 0,072 | 0,022 | 0,399 | 43 % | sí | q_bh, coste, sharpe_mitades |
| XAUUSD|canal N55|corto|stop_objetivo | no | no | 829 | 0,19 | 0,19 | 0,19 | 0,002 | 0,001 | 0,119 | 87 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| XAUUSD|canal N55|corto|tiempo | no | no | 674 | 0,37 | 0,18 | 0,51 | 0,004 | 0,001 | 0,128 | 72 % | sí | q_bh, coste, sharpe_mitades |
| USDCHF|rsi rsi14-30|corto|tiempo | no | no | 120 | 0,42 | 0,60 | 0,16 | 0,039 | 0,024 | 0,324 | 29 % | sí | operaciones, q_bh, coste, sharpe_mitades |
| USDCAD|rsi rsi14-30|corto|tiempo | no | no | 139 | 0,23 | 0,33 | 0,15 | 0,097 | 0,001 | 0,453 | 62 % | sí | operaciones, q_bh, coste, sharpe_mitades |
| EURUSD|momento N120|largo|stop_objetivo | no | no | 885 | 0,27 | 0,14 | 0,39 | 0,013 | 0,084 | 0,411 | 69 % | sí | q_bh, coste, sharpe_mitades |
| AUDUSD|cruce_ema 50-200|corto|tiempo | no | no | 193 | 0,22 | 0,14 | 0,29 | 0,064 | 0,002 | 0,399 | 53 % | sí | q_bh, coste, sharpe_mitades |
| EURUSD|momento N24|largo|stop_objetivo | no | no | 1994 | 0,14 | 0,14 | 0,15 | 0,012 | 0,071 | 0,399 | 92 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDJPY|momento N120|largo|tiempo | no | no | 972 | 0,24 | 0,38 | 0,10 | 0,007 | 0,025 | 0,297 | 77 % | sí | q_bh, coste, sharpe_mitades |
| AUDUSD|cruce_ema 10-50|largo|stop_objetivo | no | no | 720 | 0,19 | 0,28 | 0,10 | 0,011 | 0,001 | 0,190 | 80 % | sí | q_bh, coste, sharpe_mitades |
| USDCHF|bollinger k2.5|corto|tiempo | no | no | 1496 | 0,10 | 0,10 | 0,09 | 0,017 | 0,068 | 0,399 | 99 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| AUDUSD|cruce_ema 50-200|largo|stop_objetivo | no | no | 193 | 0,14 | 0,19 | 0,09 | 0,131 | 0,003 | 0,461 | 78 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| GBPUSD|momento N120|corto|tiempo | no | no | 941 | 0,35 | 0,63 | 0,07 | 0,006 | 0,001 | 0,147 | 62 % | sí | q_bh, coste, sharpe_mitades |
| EURUSD|momento N120|corto|tiempo | no | no | 907 | 0,08 | 0,10 | 0,07 | 0,076 | 0,003 | 0,405 | 92 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| EURUSD|momento N120|largo|tiempo | no | no | 906 | 0,30 | 0,53 | 0,06 | 0,008 | 0,171 | 0,507 | 63 % | sí | q_bh, coste, sharpe_mitades |
| AUDUSD|cruce_ema 50-200|largo|tiempo | no | no | 193 | 0,28 | 0,44 | 0,06 | 0,070 | 0,006 | 0,399 | 56 % | sí | q_bh, coste, sharpe_mitades |
| USDCAD|cruce_ema 50-200|largo|tiempo | no | no | 269 | 0,19 | 0,04 | 0,34 | 0,028 | 0,001 | 0,312 | 68 % | sí | q_bh, coste, sharpe_mitades |
| GBPUSD|momento N24|corto|tiempo | no | no | 2172 | 0,14 | 0,03 | 0,24 | 0,006 | 0,001 | 0,147 | 95 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| GBPUSD|cruce_ema 10-50|corto|tiempo | no | no | 1018 | 0,04 | 0,02 | 0,06 | 0,065 | 0,001 | 0,399 | 103 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| EURUSD|bollinger k2.5|largo|tiempo | no | no | 1439 | 0,28 | 0,53 | 0,02 | 0,013 | 0,172 | 0,507 | 67 % | sí | q_bh, coste, sharpe_mitades |
| EURUSD|rango_asiatico 02-09_09-12|corto|tiempo | no | no | 1169 | 0,20 | 0,01 | 0,34 | 0,111 | 0,087 | 0,461 | 80 % | sí | q_bh, coste, sharpe_mitades |
| EURUSD|rsi rsi14-30|corto|stop_objetivo | no | no | 123 | 0,27 | 0,01 | 0,52 | 0,080 | 0,001 | 0,410 | 15 % | sí | operaciones, q_bh, sharpe_mitades |
| AUDUSD|momento N120|largo|tiempo | no | no | 728 | 0,02 | -0,00 | 0,04 | 0,037 | 0,001 | 0,320 | 106 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDCAD|cruce_ema 50-200|largo|stop_objetivo | no | no | 269 | 0,31 | -0,00 | 0,62 | 0,005 | 0,001 | 0,147 | 55 % | sí | q_bh, coste, sharpe_mitades |
| GBPUSD|rsi rsi14-30|largo|tiempo | no | no | 142 | 0,03 | 0,07 | -0,01 | 0,489 | 0,030 | 0,799 | 92 % | no | operaciones, q_bh, coste, spread_x15, sharpe_mitades |
| USDJPY|momento N120|corto|tiempo | no | no | 984 | 0,16 | -0,01 | 0,34 | 0,036 | 0,001 | 0,318 | 85 % | sí | q_bh, coste, sharpe_mitades |
| EURUSD|cruce_ema 50-200|largo|stop_objetivo | no | sí | 244 | 0,00 | 0,02 | -0,02 | 0,352 | 0,002 | 0,659 | 116 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| GBPUSD|bollinger k2.5|largo|tiempo | no | no | 1578 | -0,01 | -0,02 | -0,01 | 0,079 | 0,027 | 0,410 | 117 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| AUDUSD|rsi rsi14-30|largo|tiempo | no | no | 87 | 0,07 | -0,02 | 0,16 | 0,275 | 0,018 | 0,618 | 75 % | no | operaciones, q_bh, coste, spread_x15, sharpe_mitades |
| GBPUSD|rango_asiatico 02-09_09-12|corto|tiempo | no | no | 1412 | 0,06 | 0,15 | -0,02 | 0,158 | 0,086 | 0,501 | 102 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| XAUUSD|cruce_ema 50-200|corto|stop_objetivo | no | sí | 197 | 0,11 | -0,02 | 0,24 | 0,046 | 0,001 | 0,354 | 77 % | sí | q_bh, coste, sharpe_mitades |
| USDJPY|cruce_ema 10-50|corto|stop_objetivo | no | no | 1014 | 0,09 | 0,21 | -0,02 | 0,015 | 0,001 | 0,195 | 94 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| GBPUSD|barra_grande 2.5atr|largo|tiempo | no | sí | 1423 | 0,06 | -0,03 | 0,15 | 0,124 | 0,055 | 0,461 | 104 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| EURUSD|cruce_ema 20-100|largo|stop_objetivo | no | sí | 555 | 0,04 | 0,12 | -0,04 | 0,188 | 0,097 | 0,526 | 100 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDJPY|momento N120|largo|stop_objetivo | no | no | 914 | -0,02 | -0,01 | -0,04 | 0,032 | 0,015 | 0,312 | 121 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| EURUSD|rsi rsi14-30|largo|stop_objetivo | no | no | 151 | 0,23 | -0,04 | 0,48 | 0,189 | 0,314 | 0,639 | 35 % | sí | q_bh, coste, sharpe_mitades |
| GBPUSD|rsi rsi14-30|corto|tiempo | no | no | 152 | 0,06 | -0,05 | 0,18 | 0,311 | 0,007 | 0,637 | 73 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| AUDUSD|cruce_ema 50-200|corto|stop_objetivo | no | no | 193 | 0,23 | 0,53 | -0,05 | 0,063 | 0,001 | 0,399 | 55 % | sí | q_bh, coste, sharpe_mitades |
| AUDUSD|cruce_ema 10-50|corto|stop_objetivo | no | no | 753 | -0,04 | -0,03 | -0,05 | 0,032 | 0,001 | 0,312 | 127 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDJPY|bollinger k2.0|corto|tiempo | no | no | 2191 | -0,01 | 0,04 | -0,06 | 0,003 | 0,011 | 0,190 | 111 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| EURUSD|rsi rsi14-30|largo|tiempo | no | no | 151 | 0,35 | -0,07 | 0,68 | 0,064 | 0,293 | 0,628 | 28 % | sí | q_bh, coste, sharpe_mitades |
| GBPUSD|canal N20|corto|tiempo | no | no | 1729 | 0,02 | 0,13 | -0,08 | 0,068 | 0,001 | 0,399 | 108 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDJPY|cruce_ema 20-100|corto|stop_objetivo | no | no | 532 | 0,08 | -0,12 | 0,28 | 0,127 | 0,001 | 0,461 | 91 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDCAD|cruce_ema 20-100|corto|tiempo | no | no | 524 | 0,01 | -0,12 | 0,14 | 0,033 | 0,001 | 0,312 | 107 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| EURUSD|bollinger k2.5|largo|stop_objetivo | no | no | 1379 | -0,07 | -0,12 | -0,02 | 0,208 | 0,641 | 0,923 | 318 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| GBPUSD|cruce_ema 20-100|corto|tiempo | no | no | 560 | 0,03 | 0,19 | -0,13 | 0,163 | 0,005 | 0,506 | 103 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| EURUSD|canal N55|corto|tiempo | no | no | 949 | -0,05 | -0,13 | 0,02 | 0,266 | 0,002 | 0,606 | 152 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| GBPUSD|canal N55|corto|tiempo | no | no | 988 | 0,06 | 0,27 | -0,14 | 0,256 | 0,001 | 0,600 | 100 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| XAUUSD|rango_asiatico 02-09_09-12|corto|tiempo | no | sí | 802 | 0,24 | -0,14 | 0,53 | 0,035 | 0,027 | 0,316 | 89 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| AUDUSD|cruce_ema 20-100|corto|tiempo | no | no | 408 | -0,05 | 0,06 | -0,16 | 0,150 | 0,001 | 0,491 | 139 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| GBPUSD|canal N20|largo|tiempo | no | no | 1676 | 0,18 | 0,53 | -0,16 | 0,017 | 0,005 | 0,214 | 89 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDCHF|rsi rsi14-30|largo|tiempo | no | no | 123 | -0,13 | -0,07 | -0,17 | 0,438 | 0,001 | 0,746 | 453 % | no | operaciones, q_bh, coste, spread_x15, sharpe_mitades |
| USDJPY|cruce_ema 20-100|corto|tiempo | no | no | 535 | -0,12 | -0,06 | -0,17 | 0,298 | 0,014 | 0,628 | 214 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| EURUSD|momento N120|corto|stop_objetivo | no | no | 874 | -0,15 | -0,13 | -0,17 | 0,186 | 0,002 | 0,526 | 342 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDJPY|cruce_ema 50-200|corto|tiempo | no | no | 276 | 0,01 | 0,18 | -0,17 | 0,257 | 0,003 | 0,600 | 111 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| NZDUSD|momento N120|largo|stop_objetivo | no | no | 901 | -0,06 | -0,17 | 0,05 | 0,011 | 0,001 | 0,190 | 114 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDCHF|barra_grande 2.5atr|corto|tiempo | no | sí | 1218 | -0,17 | -0,17 | -0,17 | 0,231 | 0,265 | 0,606 | 249 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| GBPUSD|bollinger k2.0|largo|tiempo | no | no | 2410 | 0,13 | 0,42 | -0,17 | 0,006 | 0,004 | 0,147 | 96 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDJPY|cruce_ema 50-200|corto|stop_objetivo | no | no | 276 | -0,03 | -0,18 | 0,10 | 0,267 | 0,001 | 0,606 | 146 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDCAD|rsi rsi14-30|corto|stop_objetivo | no | no | 138 | 0,06 | 0,26 | -0,18 | 0,226 | 0,001 | 0,569 | 88 % | sí | operaciones, q_bh, coste, sharpe_mitades |
| EURUSD|momento N24|corto|tiempo | no | no | 2211 | -0,06 | -0,18 | 0,04 | 0,007 | 0,002 | 0,153 | 138 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDCHF|canal N55|corto|tiempo | no | no | 910 | 0,02 | 0,20 | -0,18 | 0,127 | 0,043 | 0,461 | 107 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| EURUSD|cruce_ema 20-100|corto|tiempo | no | sí | 561 | -0,03 | -0,19 | 0,11 | 0,280 | 0,006 | 0,622 | 138 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| NZDUSD|cruce_ema 50-200|corto|tiempo | no | no | 264 | 0,06 | 0,29 | -0,19 | 0,030 | 0,001 | 0,312 | 93 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| EURUSD|bollinger k2.0|largo|stop_objetivo | no | no | 2091 | -0,11 | -0,19 | -0,03 | 0,179 | 0,749 | 0,964 | 142 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| EURUSD|bollinger k2.0|corto|tiempo | no | no | 2342 | -0,17 | -0,14 | -0,19 | 0,021 | 0,034 | 0,314 | 206 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDCHF|momento N120|corto|tiempo | no | no | 904 | 0,02 | 0,24 | -0,19 | 0,023 | 0,046 | 0,354 | 106 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| XAUUSD|cruce_ema 20-100|corto|stop_objetivo | no | sí | 438 | -0,12 | -0,19 | -0,05 | 0,067 | 0,001 | 0,399 | 134 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| EURUSD|canal N20|corto|tiempo | no | no | 1670 | -0,11 | -0,19 | -0,03 | 0,120 | 0,002 | 0,461 | 195 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDJPY|rsi rsi14-30|largo|stop_objetivo | no | no | 148 | -0,20 | -0,19 | -0,20 | 0,633 | 0,011 | 0,915 | 597 % | no | operaciones, q_bh, coste, spread_x15, sharpe_mitades |
| EURUSD|rsi rsi2-10|largo|tiempo | no | no | 1446 | -0,09 | 0,02 | -0,20 | 0,589 | 0,131 | 0,882 | 246 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| EURUSD|canal N20|largo|tiempo | no | no | 1674 | -0,17 | -0,20 | -0,14 | 0,574 | 0,628 | 0,911 | 252 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDJPY|rango_asiatico 02-09_09-12|largo|stop_objetivo | no | no | 887 | 0,06 | -0,22 | 0,34 | 0,149 | 0,001 | 0,491 | 98 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| GBPUSD|momento N120|largo|tiempo | no | no | 942 | -0,12 | -0,24 | 0,01 | 0,229 | 0,031 | 0,570 | 178 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDCHF|rsi rsi2-10|corto|tiempo | no | no | 1427 | -0,11 | 0,01 | -0,24 | 0,205 | 0,017 | 0,545 | 119 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| EURUSD|cruce_ema 10-50|corto|tiempo | no | sí | 1072 | -0,16 | -0,25 | -0,09 | 0,162 | 0,002 | 0,506 | 355 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| EURUSD|cruce_ema 20-100|corto|stop_objetivo | no | sí | 557 | -0,16 | -0,25 | -0,08 | 0,293 | 0,001 | 0,628 | 290 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDJPY|bollinger k2.5|corto|tiempo | no | no | 1226 | -0,19 | -0,12 | -0,25 | 0,105 | 0,026 | 0,461 | 210 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDCAD|momento N120|corto|tiempo | no | no | 984 | -0,14 | -0,01 | -0,25 | 0,014 | 0,001 | 0,195 | 128 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDCAD|cruce_ema 20-100|corto|stop_objetivo | no | no | 520 | -0,13 | -0,02 | -0,25 | 0,117 | 0,001 | 0,461 | 168 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| GBPUSD|rsi rsi14-30|largo|stop_objetivo | no | no | 142 | 0,01 | -0,26 | 0,28 | 0,406 | 0,031 | 0,721 | 115 % | no | operaciones, q_bh, coste, spread_x15, sharpe_mitades |
| NZDUSD|cruce_ema 50-200|largo|tiempo | no | no | 262 | -0,10 | 0,08 | -0,26 | 0,133 | 0,001 | 0,461 | 124 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| XAUUSD|cruce_ema 50-200|largo|tiempo | no | sí | 197 | -0,09 | 0,09 | -0,26 | 0,252 | 0,009 | 0,600 | 133 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDJPY|canal N55|corto|tiempo | no | no | 890 | -0,20 | -0,27 | -0,14 | 0,439 | 0,007 | 0,746 | 537 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDCAD|cruce_ema 20-100|largo|tiempo | no | no | 533 | -0,20 | -0,14 | -0,27 | 0,196 | 0,001 | 0,532 | 180 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| EURUSD|cruce_ema 50-200|corto|stop_objetivo | no | sí | 244 | 0,02 | 0,31 | -0,27 | 0,172 | 0,025 | 0,507 | 104 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDJPY|cruce_ema 20-100|largo|tiempo | no | no | 533 | -0,17 | -0,28 | -0,07 | 0,417 | 0,103 | 0,727 | 349 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDCAD|cruce_ema 20-100|largo|stop_objetivo | no | no | 528 | -0,25 | -0,22 | -0,28 | 0,190 | 0,001 | 0,526 | 193 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| AUDUSD|rsi rsi14-30|corto|stop_objetivo | no | no | 74 | -0,24 | -0,28 | -0,20 | 0,617 | 0,001 | 0,904 | — | no | operaciones, q_bh, coste, spread_x15, sharpe_mitades |
| AUDUSD|momento N120|largo|stop_objetivo | no | no | 699 | -0,23 | -0,19 | -0,28 | 0,278 | 0,001 | 0,621 | 276 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDCAD|rsi rsi14-30|largo|stop_objetivo | no | no | 102 | -0,22 | -0,15 | -0,28 | 0,595 | 0,001 | 0,885 | — | no | operaciones, q_bh, coste, spread_x15, sharpe_mitades |
| USDCAD|momento N120|corto|stop_objetivo | no | no | 938 | -0,20 | -0,10 | -0,29 | 0,053 | 0,001 | 0,380 | 139 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| XAUUSD|canal N55|largo|tiempo | no | no | 849 | 0,23 | 0,68 | -0,29 | 0,002 | 0,001 | 0,119 | 93 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDJPY|cruce_ema 10-50|corto|tiempo | no | no | 1061 | -0,05 | 0,18 | -0,29 | 0,067 | 0,002 | 0,399 | 115 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| AUDUSD|bollinger k2.0|largo|tiempo | no | no | 1596 | -0,16 | -0,07 | -0,29 | 0,054 | 0,123 | 0,461 | 146 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| GBPUSD|canal N55|largo|tiempo | no | no | 977 | -0,19 | -0,07 | -0,29 | 0,567 | 0,168 | 0,865 | 383 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDCHF|momento N120|largo|stop_objetivo | no | no | 918 | -0,22 | -0,14 | -0,29 | 0,072 | 0,001 | 0,399 | 161 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| XAUUSD|momento N120|corto|tiempo | no | no | 694 | 0,10 | -0,30 | 0,41 | 0,043 | 0,001 | 0,350 | 96 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| GBPUSD|cruce_ema 20-100|largo|tiempo | no | no | 565 | -0,13 | 0,03 | -0,30 | 0,377 | 0,152 | 0,687 | 397 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| EURUSD|cruce_ema 20-100|largo|tiempo | no | sí | 558 | -0,04 | 0,23 | -0,30 | 0,286 | 0,532 | 0,836 | 159 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDJPY|rango_asiatico 02-09_09-12|largo|tiempo | no | no | 885 | 0,06 | -0,30 | 0,40 | 0,253 | 0,013 | 0,600 | 100 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDCHF|cruce_ema 50-200|largo|tiempo | no | no | 271 | -0,10 | -0,30 | 0,10 | 0,226 | 0,001 | 0,569 | 197 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| GBPUSD|cruce_ema 10-50|largo|tiempo | no | no | 1036 | -0,01 | 0,28 | -0,30 | 0,130 | 0,085 | 0,461 | 119 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| NZDUSD|cruce_ema 10-50|largo|stop_objetivo | no | no | 999 | -0,18 | -0,05 | -0,30 | 0,009 | 0,001 | 0,178 | 122 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDJPY|bollinger k2.0|corto|stop_objetivo | no | no | 2009 | -0,26 | -0,22 | -0,30 | 0,067 | 0,005 | 0,399 | 180 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| EURUSD|barra_grande 2.5atr|largo|tiempo | no | sí | 1114 | 0,02 | 0,40 | -0,31 | 0,156 | 0,172 | 0,507 | 118 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| NZDUSD|cruce_ema 50-200|corto|stop_objetivo | no | no | 264 | -0,13 | 0,06 | -0,31 | 0,077 | 0,001 | 0,405 | 141 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| GBPUSD|cruce_ema 50-200|largo|stop_objetivo | no | no | 284 | -0,28 | -0,31 | -0,24 | 0,558 | 0,308 | 0,854 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| GBPUSD|cruce_ema 50-200|corto|tiempo | no | no | 286 | 0,02 | 0,30 | -0,31 | 0,219 | 0,128 | 0,561 | 104 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDCHF|canal N55|corto|stop_objetivo | no | no | 1042 | -0,27 | -0,31 | -0,22 | 0,292 | 0,073 | 0,628 | 211 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDCHF|cruce_ema 50-200|corto|stop_objetivo | no | no | 266 | -0,12 | 0,07 | -0,33 | 0,210 | 0,002 | 0,552 | 3281 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| AUDUSD|cruce_ema 20-100|corto|stop_objetivo | no | no | 402 | 0,11 | 0,55 | -0,34 | 0,058 | 0,001 | 0,395 | 85 % | sí | q_bh, coste, sharpe_mitades |
| EURUSD|canal N55|corto|stop_objetivo | no | no | 1048 | -0,27 | -0,34 | -0,21 | 0,383 | 0,001 | 0,689 | 1227 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDJPY|cruce_ema 20-100|largo|stop_objetivo | no | no | 530 | -0,19 | -0,34 | -0,04 | 0,244 | 0,022 | 0,600 | 592 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| EURUSD|cruce_ema 50-200|largo|tiempo | no | sí | 244 | -0,19 | -0,34 | -0,05 | 0,734 | 0,344 | 0,954 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| GBPUSD|cruce_ema 50-200|largo|tiempo | no | no | 284 | -0,13 | -0,34 | 0,08 | 0,509 | 0,115 | 0,817 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| NZDUSD|cruce_ema 20-100|corto|tiempo | no | no | 551 | -0,34 | -0,34 | -0,34 | 0,048 | 0,001 | 0,356 | 553 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDCHF|bollinger k2.5|largo|tiempo | no | no | 1536 | -0,29 | -0,34 | -0,23 | 0,015 | 0,001 | 0,195 | 186 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| EURUSD|rango_asiatico 02-09_09-12|corto|stop_objetivo | no | no | 1192 | -0,19 | -0,34 | -0,06 | 0,445 | 0,645 | 0,924 | 225 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| NZDUSD|cruce_ema 20-100|largo|stop_objetivo | no | no | 542 | -0,17 | -0,35 | -0,00 | 0,089 | 0,001 | 0,430 | 144 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| AUDUSD|bollinger k2.5|largo|tiempo | no | no | 839 | -0,26 | -0,35 | -0,13 | 0,328 | 0,103 | 0,646 | 347 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| GBPUSD|cruce_ema 10-50|largo|stop_objetivo | no | no | 1003 | -0,06 | 0,23 | -0,35 | 0,062 | 0,131 | 0,461 | 124 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| AUDUSD|rsi rsi14-30|corto|tiempo | no | no | 74 | -0,12 | -0,36 | 0,06 | 0,522 | 0,002 | 0,826 | 1432 % | no | operaciones, q_bh, coste, spread_x15, sharpe_mitades |
| GBPUSD|rsi rsi14-30|corto|stop_objetivo | no | no | 152 | -0,32 | -0,36 | -0,28 | 0,736 | 0,001 | 0,954 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| GBPUSD|momento N120|largo|stop_objetivo | no | no | 926 | -0,08 | -0,37 | 0,20 | 0,119 | 0,029 | 0,461 | 155 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| AUDUSD|momento N24|largo|stop_objetivo | no | no | 1426 | -0,30 | -0,23 | -0,37 | 0,083 | 0,012 | 0,411 | 168 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| NZDUSD|momento N120|largo|tiempo | no | no | 932 | -0,06 | -0,37 | 0,20 | 0,007 | 0,001 | 0,153 | 109 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDCAD|cruce_ema 50-200|corto|stop_objetivo | no | no | 271 | 0,01 | 0,40 | -0,37 | 0,116 | 0,001 | 0,461 | 104 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| GBPUSD|cruce_ema 20-100|largo|stop_objetivo | no | no | 564 | -0,07 | 0,21 | -0,38 | 0,160 | 0,269 | 0,608 | 187 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDCHF|bollinger k2.0|corto|tiempo | no | no | 2357 | -0,21 | 0,04 | -0,38 | 0,035 | 0,218 | 0,561 | 129 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| XAUUSD|cruce_ema 20-100|corto|tiempo | no | sí | 440 | -0,30 | -0,39 | -0,21 | 0,351 | 0,005 | 0,659 | 297 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| GBPUSD|cruce_ema 50-200|corto|stop_objetivo | no | no | 286 | -0,07 | 0,22 | -0,39 | 0,265 | 0,001 | 0,606 | 151 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDJPY|momento N120|corto|stop_objetivo | no | no | 954 | -0,14 | -0,39 | 0,11 | 0,169 | 0,001 | 0,507 | 311 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| AUDUSD|cruce_ema 10-50|corto|tiempo | no | no | 771 | -0,05 | 0,29 | -0,39 | 0,038 | 0,002 | 0,322 | 128 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| EURUSD|cruce_ema 10-50|largo|stop_objetivo | no | sí | 1023 | -0,06 | 0,28 | -0,39 | 0,123 | 0,194 | 0,532 | 129 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| NZDUSD|momento N24|largo|stop_objetivo | no | no | 1909 | -0,32 | -0,24 | -0,40 | 0,003 | 0,001 | 0,125 | 119 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| NZDUSD|cruce_ema 10-50|corto|tiempo | no | no | 1054 | -0,40 | -0,39 | -0,41 | 0,002 | 0,001 | 0,119 | 165 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDCHF|rsi rsi14-30|largo|stop_objetivo | no | no | 123 | -0,31 | -0,41 | -0,23 | 0,650 | 0,001 | 0,924 | — | no | operaciones, q_bh, coste, spread_x15, sharpe_mitades |
| XAUUSD|cruce_ema 50-200|largo|stop_objetivo | no | sí | 197 | -0,27 | -0,14 | -0,41 | 0,323 | 0,001 | 0,645 | 192 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDJPY|cruce_ema 10-50|largo|tiempo | no | no | 1049 | 0,13 | -0,42 | 0,63 | 0,026 | 0,120 | 0,461 | 88 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| GBPUSD|bollinger k2.0|corto|tiempo | no | no | 2388 | -0,30 | -0,18 | -0,42 | 0,150 | 0,298 | 0,628 | 180 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| EURUSD|rsi rsi2-10|largo|stop_objetivo | no | no | 1374 | -0,35 | -0,28 | -0,42 | 0,744 | 0,004 | 0,962 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| XAUUSD|momento N120|corto|stop_objetivo | no | no | 696 | -0,30 | -0,43 | -0,19 | 0,111 | 0,001 | 0,461 | 181 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDCHF|rsi rsi14-30|corto|stop_objetivo | no | no | 120 | 0,05 | 0,48 | -0,43 | 0,212 | 0,085 | 0,553 | 79 % | no | operaciones, q_bh, coste, spread_x15, sharpe_mitades |
| NZDUSD|rango_asiatico 02-09_09-12|corto|tiempo | no | no | 791 | -0,29 | -0,16 | -0,43 | 0,015 | 0,001 | 0,195 | 199 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDJPY|rsi rsi2-10|corto|tiempo | no | no | 1383 | -0,28 | -0,12 | -0,43 | 0,727 | 0,058 | 0,954 | 460 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDJPY|canal N55|corto|stop_objetivo | no | no | 1046 | -0,40 | -0,44 | -0,36 | 0,548 | 0,001 | 0,848 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| XAUUSD|canal N20|corto|tiempo | no | no | 1294 | 0,05 | -0,44 | 0,46 | 0,003 | 0,001 | 0,125 | 103 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDCAD|rsi rsi2-10|corto|stop_objetivo | no | no | 1412 | -0,45 | -0,45 | -0,45 | 0,121 | 0,001 | 0,461 | 198 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| GBPUSD|rsi rsi2-10|largo|tiempo | no | no | 1425 | -0,41 | -0,45 | -0,38 | 0,845 | 0,312 | 0,999 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDJPY|rsi rsi14-30|largo|tiempo | no | no | 148 | -0,27 | -0,11 | -0,45 | 0,806 | 0,040 | 0,977 | — | no | operaciones, q_bh, coste, spread_x15, sharpe_mitades |
| GBPUSD|cruce_ema 10-50|corto|stop_objetivo | no | no | 992 | -0,26 | -0,45 | -0,07 | 0,284 | 0,001 | 0,626 | 329 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| EURUSD|cruce_ema 10-50|corto|stop_objetivo | no | sí | 1028 | -0,40 | -0,35 | -0,46 | 0,418 | 0,001 | 0,727 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| XAUUSD|bollinger k2.5|largo|tiempo | no | no | 1239 | -0,39 | -0,30 | -0,46 | 0,178 | 0,085 | 0,519 | 135 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| AUDUSD|rsi rsi14-30|largo|stop_objetivo | no | no | 87 | -0,11 | 0,18 | -0,47 | 0,462 | 0,001 | 0,776 | — | no | operaciones, q_bh, coste, spread_x15, sharpe_mitades |
| NZDUSD|cruce_ema 20-100|largo|tiempo | no | no | 543 | -0,21 | -0,47 | 0,01 | 0,133 | 0,001 | 0,461 | 147 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| EURUSD|canal N55|largo|tiempo | no | no | 971 | -0,44 | -0,47 | -0,42 | 0,968 | 0,740 | 1,000 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDCAD|cruce_ema 50-200|corto|tiempo | no | no | 271 | -0,13 | 0,22 | -0,47 | 0,153 | 0,001 | 0,497 | 191 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| XAUUSD|cruce_ema 10-50|corto|tiempo | no | sí | 861 | -0,24 | -0,48 | 0,01 | 0,143 | 0,002 | 0,479 | 165 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| XAUUSD|rango_asiatico 02-09_09-12|largo|tiempo | no | sí | 884 | -0,19 | 0,05 | -0,48 | 0,015 | 0,001 | 0,195 | 112 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| EURUSD|rsi rsi2-10|corto|tiempo | no | no | 1427 | -0,41 | -0,32 | -0,49 | 0,940 | 0,304 | 1,000 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| GBPUSD|bollinger k2.0|largo|stop_objetivo | no | no | 2232 | -0,40 | -0,32 | -0,49 | 0,302 | 0,209 | 0,628 | 272 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| EURUSD|barra_grande 2.5atr|largo|stop_objetivo | no | sí | 1106 | -0,33 | -0,49 | -0,21 | 0,520 | 0,059 | 0,826 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDCHF|cruce_ema 50-200|corto|tiempo | no | no | 267 | -0,08 | 0,27 | -0,50 | 0,310 | 0,038 | 0,637 | 174 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| EURUSD|bollinger k2.5|corto|tiempo | no | no | 1486 | -0,14 | -0,50 | 0,21 | 0,055 | 0,016 | 0,387 | 305 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| AUDUSD|rsi rsi2-10|largo|tiempo | no | no | 1080 | -0,33 | -0,22 | -0,52 | 0,510 | 0,158 | 0,817 | 2831 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| GBPUSD|rsi rsi2-10|corto|tiempo | no | no | 1475 | -0,51 | -0,52 | -0,49 | 0,928 | 0,387 | 1,000 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDCAD|rsi rsi14-30|largo|tiempo | no | no | 102 | -0,45 | -0,37 | -0,52 | 0,876 | 0,001 | 1,000 | — | no | operaciones, q_bh, coste, spread_x15, sharpe_mitades |
| AUDUSD|momento N24|largo|tiempo | no | no | 1566 | -0,06 | 0,42 | -0,53 | 0,002 | 0,009 | 0,178 | 119 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDCHF|bollinger k2.5|corto|stop_objetivo | no | no | 1450 | -0,33 | -0,14 | -0,53 | 0,120 | 0,327 | 0,646 | 246 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| GBPUSD|canal N20|largo|stop_objetivo | no | no | 1885 | -0,09 | 0,33 | -0,53 | 0,009 | 0,254 | 0,600 | 124 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDCHF|cruce_ema 20-100|corto|stop_objetivo | no | no | 560 | -0,24 | 0,04 | -0,53 | 0,171 | 0,002 | 0,507 | 372 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| EURUSD|barra_grande 2.5atr|corto|tiempo | no | sí | 1153 | -0,19 | -0,54 | 0,04 | 0,349 | 0,039 | 0,659 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDCAD|rsi rsi2-10|corto|tiempo | no | no | 1486 | -0,41 | -0,55 | -0,28 | 0,108 | 0,002 | 0,461 | 187 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| AUDUSD|cruce_ema 10-50|largo|tiempo | no | no | 762 | -0,22 | 0,15 | -0,55 | 0,137 | 0,042 | 0,471 | 246 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| NZDUSD|cruce_ema 20-100|corto|stop_objetivo | no | no | 543 | -0,49 | -0,55 | -0,44 | 0,125 | 0,001 | 0,461 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDCHF|bollinger k2.5|largo|stop_objetivo | no | no | 1455 | -0,54 | -0,55 | -0,54 | 0,180 | 0,001 | 0,519 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDCHF|momento N120|corto|stop_objetivo | no | no | 880 | -0,27 | -0,56 | 0,02 | 0,161 | 0,101 | 0,506 | 676 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| XAUUSD|canal N20|largo|stop_objetivo | no | no | 1601 | -0,29 | -0,05 | -0,56 | 0,001 | 0,001 | 0,119 | 109 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| XAUUSD|canal N55|largo|stop_objetivo | no | no | 970 | -0,31 | -0,10 | -0,56 | 0,012 | 0,001 | 0,195 | 118 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDJPY|rango_asiatico 02-09_09-12|corto|stop_objetivo | no | no | 915 | -0,25 | -0,56 | 0,08 | 0,123 | 0,001 | 0,461 | 354 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| EURUSD|canal N20|corto|stop_objetivo | no | no | 1836 | -0,42 | -0,28 | -0,56 | 0,288 | 0,001 | 0,627 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| AUDUSD|bollinger k2.5|corto|tiempo | no | no | 792 | -0,41 | -0,22 | -0,58 | 0,255 | 0,022 | 0,600 | 386 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| XAUUSD|rsi rsi2-10|largo|tiempo | no | no | 1294 | -0,35 | -0,13 | -0,58 | 0,220 | 0,075 | 0,561 | 124 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| XAUUSD|canal N20|largo|tiempo | no | no | 1422 | 0,07 | 0,62 | -0,58 | 0,001 | 0,001 | 0,119 | 100 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| GBPUSD|momento N24|largo|tiempo | no | no | 2168 | -0,08 | 0,39 | -0,58 | 0,033 | 0,010 | 0,312 | 122 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDCHF|momento N120|largo|tiempo | no | no | 920 | -0,36 | -0,12 | -0,59 | 0,139 | 0,001 | 0,473 | 316 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| EURUSD|bollinger k2.0|corto|stop_objetivo | no | no | 2127 | -0,47 | -0,59 | -0,34 | 0,255 | 0,006 | 0,600 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| NZDUSD|cruce_ema 10-50|largo|tiempo | no | no | 1048 | -0,60 | -0,59 | -0,60 | 0,179 | 0,001 | 0,519 | 315 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| AUDUSD|barra_grande 2.5atr|corto|tiempo | no | no | 472 | -0,44 | -0,25 | -0,62 | 0,429 | 0,022 | 0,742 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDJPY|canal N55|largo|tiempo | no | no | 981 | 0,12 | -0,62 | 0,71 | 0,249 | 0,105 | 0,600 | 90 % | sí | q_bh, coste, sharpe_mitades |
| XAUUSD|momento N24|corto|tiempo | no | no | 1767 | -0,04 | -0,62 | 0,45 | 0,002 | 0,002 | 0,119 | 109 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| AUDUSD|bollinger k2.5|corto|stop_objetivo | no | no | 760 | -0,50 | -0,37 | -0,63 | 0,431 | 0,001 | 0,742 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| GBPUSD|momento N24|largo|stop_objetivo | no | no | 2018 | -0,23 | 0,17 | -0,63 | 0,054 | 0,102 | 0,461 | 162 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| NZDUSD|rsi rsi14-30|corto|stop_objetivo | no | sí | 107 | -0,52 | -0,40 | -0,64 | 0,786 | 0,001 | 0,971 | — | no | operaciones, q_bh, coste, spread_x15, sharpe_mitades |
| GBPUSD|momento N24|corto|stop_objetivo | no | no | 2027 | -0,41 | -0,64 | -0,17 | 0,172 | 0,001 | 0,507 | 395 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDJPY|rsi rsi14-30|corto|tiempo | no | no | 117 | -0,44 | -0,16 | -0,65 | 0,944 | 0,142 | 1,000 | — | no | operaciones, q_bh, coste, spread_x15, sharpe_mitades |
| GBPUSD|cruce_ema 20-100|corto|stop_objetivo | no | no | 554 | -0,21 | 0,19 | -0,65 | 0,306 | 0,001 | 0,633 | 5460 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDJPY|cruce_ema 50-200|largo|tiempo | no | no | 278 | -0,62 | -0,65 | -0,59 | 0,933 | 0,429 | 1,000 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| EURUSD|canal N55|largo|stop_objetivo | no | no | 1075 | -0,55 | -0,44 | -0,65 | 0,903 | 0,829 | 1,000 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDJPY|canal N20|largo|tiempo | no | no | 1638 | -0,07 | -0,66 | 0,43 | 0,207 | 0,244 | 0,600 | 125 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDCHF|canal N20|corto|tiempo | no | no | 1662 | -0,36 | -0,09 | -0,66 | 0,286 | 0,346 | 0,659 | 220 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDCHF|canal N20|corto|stop_objetivo | no | no | 1857 | -0,60 | -0,54 | -0,66 | 0,382 | 0,491 | 0,799 | 304 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| NZDUSD|canal N55|corto|tiempo | no | no | 913 | -0,50 | -0,34 | -0,67 | 0,070 | 0,001 | 0,399 | 208 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| AUDUSD|rango_asiatico 02-09_09-12|corto|tiempo | no | no | 597 | -0,43 | -0,67 | -0,20 | 0,408 | 0,011 | 0,722 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDJPY|canal N20|largo|stop_objetivo | no | no | 1832 | -0,27 | -0,67 | 0,11 | 0,121 | 0,040 | 0,461 | 174 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| EURUSD|cruce_ema 10-50|largo|tiempo | no | sí | 1063 | -0,22 | 0,23 | -0,67 | 0,576 | 0,433 | 0,875 | 442 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| AUDUSD|rango_asiatico 02-09_09-12|corto|stop_objetivo | no | no | 594 | -0,63 | -0,58 | -0,68 | 0,619 | 0,001 | 0,904 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| XAUUSD|bollinger k2.0|largo|tiempo | no | no | 1947 | -0,51 | -0,32 | -0,68 | 0,075 | 0,034 | 0,405 | 125 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| GBPUSD|bollinger k2.5|largo|stop_objetivo | no | no | 1513 | -0,35 | -0,69 | -0,01 | 0,364 | 0,154 | 0,671 | 267 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| EURUSD|momento N24|corto|stop_objetivo | no | no | 2061 | -0,69 | -0,69 | -0,69 | 0,754 | 0,172 | 0,964 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| AUDUSD|cruce_ema 20-100|largo|stop_objetivo | no | no | 403 | -0,47 | -0,23 | -0,70 | 0,659 | 0,002 | 0,927 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| XAUUSD|rsi rsi14-30|largo|tiempo | no | no | 138 | -0,35 | 0,02 | -0,70 | 0,675 | 0,018 | 0,931 | — | no | operaciones, q_bh, coste, spread_x15, sharpe_mitades |
| GBPUSD|momento N120|corto|stop_objetivo | no | no | 920 | -0,40 | -0,11 | -0,70 | 0,492 | 0,001 | 0,799 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDJPY|bollinger k2.5|largo|stop_objetivo | no | no | 1227 | -0,67 | -0,70 | -0,63 | 0,809 | 0,126 | 0,977 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| GBPUSD|barra_grande 2.5atr|corto|tiempo | no | sí | 1372 | -0,66 | -0,60 | -0,71 | 0,893 | 0,466 | 1,000 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| NZDUSD|rango_asiatico 02-09_09-12|corto|stop_objetivo | no | no | 792 | -0,48 | -0,71 | -0,27 | 0,056 | 0,001 | 0,388 | 1382 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| NZDUSD|cruce_ema 50-200|largo|stop_objetivo | no | no | 262 | -0,35 | 0,03 | -0,71 | 0,415 | 0,001 | 0,727 | 552 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| AUDUSD|rsi rsi2-10|largo|stop_objetivo | no | no | 1038 | -0,63 | -0,55 | -0,71 | 0,758 | 0,110 | 0,964 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDJPY|rsi rsi2-10|corto|stop_objetivo | no | no | 1242 | -0,61 | -0,71 | -0,51 | 0,965 | 0,001 | 1,000 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDJPY|momento N24|largo|tiempo | no | no | 2224 | -0,34 | -0,72 | -0,01 | 0,210 | 0,358 | 0,664 | 186 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| XAUUSD|rango_asiatico 02-09_09-12|corto|stop_objetivo | no | sí | 823 | -0,39 | -0,72 | -0,11 | 0,206 | 0,001 | 0,545 | 153 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| AUDUSD|rango_asiatico 02-09_09-12|largo|tiempo | no | no | 717 | -0,70 | -0,72 | -0,69 | 0,848 | 0,132 | 1,000 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| GBPUSD|canal N55|largo|stop_objetivo | no | no | 1086 | -0,50 | -0,29 | -0,72 | 0,622 | 0,465 | 0,905 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| NZDUSD|rsi rsi14-30|largo|stop_objetivo | no | sí | 127 | -0,59 | -0,48 | -0,72 | 0,924 | 0,001 | 1,000 | — | no | operaciones, q_bh, coste, spread_x15, sharpe_mitades |
| XAUUSD|cruce_ema 20-100|largo|stop_objetivo | no | sí | 436 | -0,28 | 0,17 | -0,72 | 0,112 | 0,001 | 0,461 | 147 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDCAD|bollinger k2.5|corto|tiempo | no | no | 1472 | -0,58 | -0,72 | -0,45 | 0,248 | 0,075 | 0,600 | 596 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDJPY|momento N24|largo|stop_objetivo | no | no | 1962 | -0,49 | -0,73 | -0,26 | 0,245 | 0,354 | 0,660 | 1029 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| GBPUSD|rsi rsi2-10|largo|stop_objetivo | no | no | 1375 | -0,50 | -0,73 | -0,28 | 0,547 | 0,345 | 0,848 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDCAD|bollinger k2.5|corto|stop_objetivo | no | no | 1394 | -0,65 | -0,73 | -0,57 | 0,379 | 0,049 | 0,687 | 727 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDJPY|rango_asiatico 02-09_09-12|corto|tiempo | no | no | 914 | -0,63 | -0,54 | -0,73 | 0,896 | 0,280 | 1,000 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| GBPUSD|canal N55|corto|stop_objetivo | no | no | 1121 | -0,46 | -0,20 | -0,73 | 0,705 | 0,001 | 0,946 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| AUDUSD|momento N24|corto|tiempo | no | no | 1587 | -0,31 | 0,10 | -0,73 | 0,017 | 0,018 | 0,220 | 180 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| EURUSD|rsi rsi2-10|corto|stop_objetivo | no | no | 1328 | -0,63 | -0,52 | -0,73 | 0,956 | 0,501 | 1,000 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDCHF|momento N24|largo|tiempo | no | no | 2298 | -0,64 | -0,53 | -0,73 | 0,081 | 0,001 | 0,411 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| AUDUSD|bollinger k2.0|corto|tiempo | no | no | 1590 | -0,36 | -0,74 | -0,00 | 0,031 | 0,029 | 0,312 | 176 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| XAUUSD|barra_grande 2.5atr|largo|tiempo | no | no | 1144 | -0,72 | -0,70 | -0,74 | 0,674 | 0,104 | 0,931 | 257 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDCHF|cruce_ema 50-200|largo|stop_objetivo | no | no | 267 | -0,32 | -0,74 | 0,09 | 0,485 | 0,001 | 0,797 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| EURUSD|canal N20|largo|stop_objetivo | no | no | 1854 | -0,43 | -0,12 | -0,74 | 0,719 | 0,893 | 1,000 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| AUDUSD|barra_grande 2.5atr|largo|tiempo | no | no | 495 | -0,38 | -0,03 | -0,74 | 0,470 | 0,037 | 0,784 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDCHF|bollinger k2.0|largo|tiempo | no | no | 2357 | -0,70 | -0,75 | -0,66 | 0,077 | 0,021 | 0,405 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDJPY|momento N24|corto|stop_objetivo | no | no | 1966 | -0,40 | -0,06 | -0,75 | 0,206 | 0,004 | 0,545 | 205 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| AUDUSD|canal N20|corto|tiempo | no | no | 1196 | -0,36 | 0,01 | -0,75 | 0,105 | 0,028 | 0,461 | 249 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| NZDUSD|rsi rsi2-10|largo|stop_objetivo | no | sí | 1434 | -0,74 | -0,75 | -0,72 | 0,517 | 0,001 | 0,825 | 197 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDCHF|rango_asiatico 02-09_09-12|corto|tiempo | no | no | 1295 | -0,70 | -0,64 | -0,76 | 0,836 | 0,216 | 0,993 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| GBPUSD|canal N20|corto|stop_objetivo | no | no | 1960 | -0,72 | -0,68 | -0,76 | 0,686 | 0,016 | 0,933 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| NZDUSD|rsi rsi14-30|largo|tiempo | no | sí | 127 | -0,50 | -0,30 | -0,76 | 0,810 | 0,001 | 0,977 | — | no | operaciones, q_bh, coste, spread_x15, sharpe_mitades |
| AUDUSD|barra_grande 2.5atr|largo|stop_objetivo | no | no | 499 | -0,52 | -0,77 | -0,34 | 0,680 | 0,001 | 0,931 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDJPY|cruce_ema 10-50|largo|stop_objetivo | no | no | 995 | -0,16 | -0,77 | 0,46 | 0,129 | 0,029 | 0,461 | 171 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| AUDUSD|rsi rsi2-10|corto|tiempo | no | no | 982 | -0,66 | -0,55 | -0,77 | 0,731 | 0,047 | 0,954 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDJPY|rsi rsi14-30|corto|stop_objetivo | no | no | 116 | -0,55 | -0,29 | -0,78 | 0,963 | 0,002 | 1,000 | — | no | operaciones, q_bh, coste, spread_x15, sharpe_mitades |
| USDCHF|cruce_ema 10-50|largo|stop_objetivo | no | no | 1051 | -0,76 | -0,78 | -0,74 | 0,712 | 0,001 | 0,947 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDJPY|canal N20|corto|tiempo | no | no | 1578 | -0,15 | 0,47 | -0,78 | 0,145 | 0,008 | 0,482 | 157 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| GBPUSD|bollinger k2.5|corto|tiempo | no | no | 1535 | -0,48 | -0,79 | -0,20 | 0,610 | 0,048 | 0,900 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDCHF|cruce_ema 20-100|corto|tiempo | no | no | 564 | -0,23 | 0,22 | -0,79 | 0,229 | 0,023 | 0,570 | 362 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| GBPUSD|rango_asiatico 02-09_09-12|corto|stop_objetivo | no | no | 1451 | -0,52 | -0,24 | -0,79 | 0,653 | 0,004 | 0,924 | 1592 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDJPY|canal N55|largo|stop_objetivo | no | no | 1133 | -0,20 | -0,79 | 0,35 | 0,315 | 0,023 | 0,639 | 185 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDCHF|rsi rsi2-10|corto|stop_objetivo | no | no | 1325 | -0,36 | -0,79 | 0,08 | 0,190 | 0,001 | 0,526 | 180 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| XAUUSD|cruce_ema 50-200|corto|tiempo | no | sí | 197 | -0,15 | 0,35 | -0,80 | 0,333 | 0,023 | 0,653 | 269 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| XAUUSD|rsi rsi14-30|largo|stop_objetivo | no | no | 138 | -0,50 | -0,22 | -0,80 | 0,760 | 0,001 | 0,964 | — | no | operaciones, q_bh, coste, spread_x15, sharpe_mitades |
| USDCHF|rsi rsi2-10|largo|tiempo | no | no | 1450 | -0,57 | -0,80 | -0,36 | 0,586 | 0,001 | 0,881 | 638 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDCAD|cruce_ema 10-50|largo|tiempo | no | no | 1066 | -0,61 | -0,80 | -0,43 | 0,323 | 0,001 | 0,645 | 5883 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDJPY|bollinger k2.5|corto|stop_objetivo | no | no | 1187 | -0,37 | 0,07 | -0,81 | 0,339 | 0,002 | 0,658 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDJPY|barra_grande 2.5atr|corto|tiempo | no | no | 724 | -0,33 | 0,10 | -0,81 | 0,458 | 0,019 | 0,774 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDCHF|cruce_ema 10-50|corto|tiempo | no | no | 1106 | -0,26 | 0,21 | -0,81 | 0,174 | 0,318 | 0,642 | 268 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| AUDUSD|canal N20|corto|stop_objetivo | no | no | 1361 | -0,78 | -0,82 | -0,74 | 0,585 | 0,030 | 0,881 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| NZDUSD|cruce_ema 10-50|corto|stop_objetivo | no | no | 1015 | -0,58 | -0,83 | -0,34 | 0,051 | 0,001 | 0,372 | 3111 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDCHF|bollinger k2.0|largo|stop_objetivo | no | no | 2137 | -0,76 | -0,68 | -0,84 | 0,376 | 0,001 | 0,687 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| AUDUSD|cruce_ema 20-100|largo|tiempo | no | no | 409 | -0,32 | 0,23 | -0,86 | 0,394 | 0,001 | 0,703 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| NZDUSD|canal N55|corto|stop_objetivo | no | no | 1022 | -0,74 | -0,86 | -0,63 | 0,286 | 0,001 | 0,626 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| NZDUSD|rsi rsi14-30|corto|tiempo | no | sí | 107 | -0,66 | -0,87 | -0,47 | 0,893 | 0,001 | 1,000 | — | no | operaciones, q_bh, coste, spread_x15, sharpe_mitades |
| USDJPY|bollinger k2.0|largo|tiempo | no | no | 2297 | -0,74 | -0,87 | -0,62 | 0,801 | 0,764 | 0,977 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| GBPUSD|barra_grande 2.5atr|largo|stop_objetivo | no | sí | 1441 | -0,63 | -0,87 | -0,44 | 0,682 | 0,033 | 0,931 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDCHF|barra_grande 2.5atr|largo|tiempo | no | sí | 1343 | -0,72 | -0,87 | -0,61 | 0,463 | 0,003 | 0,776 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDCAD|bollinger k2.5|largo|tiempo | no | no | 1428 | -0,31 | -0,87 | 0,21 | 0,013 | 0,002 | 0,195 | 219 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| NZDUSD|momento N24|largo|tiempo | no | no | 2194 | -0,70 | -0,88 | -0,54 | 0,004 | 0,001 | 0,128 | 140 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| XAUUSD|cruce_ema 10-50|largo|stop_objetivo | no | sí | 823 | -0,48 | -0,06 | -0,90 | 0,061 | 0,001 | 0,399 | 224 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| AUDUSD|bollinger k2.0|largo|stop_objetivo | no | no | 1484 | -0,58 | -0,91 | -0,24 | 0,302 | 0,082 | 0,628 | 1172 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| GBPUSD|bollinger k2.0|corto|stop_objetivo | no | no | 2188 | -0,69 | -0,91 | -0,48 | 0,659 | 0,041 | 0,927 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDJPY|momento N24|corto|tiempo | no | no | 2221 | -0,29 | 0,30 | -0,91 | 0,130 | 0,213 | 0,553 | 151 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| XAUUSD|rsi rsi14-30|corto|stop_objetivo | no | no | 110 | 0,06 | -0,92 | 0,88 | 0,195 | 0,001 | 0,532 | 86 % | no | operaciones, q_bh, coste, spread_x15, sharpe_mitades |
| USDCHF|bollinger k2.0|corto|stop_objetivo | no | no | 2155 | -0,58 | -0,23 | -0,92 | 0,249 | 0,777 | 0,970 | 370 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDJPY|bollinger k2.5|largo|tiempo | no | no | 1287 | -0,52 | -0,92 | -0,14 | 0,673 | 0,369 | 0,931 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDCAD|barra_grande 2.5atr|corto|tiempo | no | no | 1158 | -0,66 | -0,35 | -0,93 | 0,484 | 0,005 | 0,797 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDCAD|canal N55|largo|tiempo | no | no | 943 | -0,64 | -0,93 | -0,39 | 0,776 | 0,058 | 0,970 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| EURUSD|barra_grande 2.5atr|corto|stop_objetivo | no | sí | 1170 | -0,37 | -0,93 | 0,05 | 0,528 | 0,001 | 0,833 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| AUDUSD|momento N24|corto|stop_objetivo | no | no | 1492 | -0,91 | -0,87 | -0,94 | 0,693 | 0,019 | 0,939 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDCHF|rango_asiatico 02-09_09-12|largo|tiempo | no | no | 1315 | -0,72 | -0,45 | -0,94 | 0,614 | 0,037 | 0,903 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| XAUUSD|momento N24|largo|stop_objetivo | no | no | 1626 | -0,35 | 0,24 | -0,94 | 0,001 | 0,001 | 0,119 | 114 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| XAUUSD|momento N120|largo|tiempo | no | no | 704 | -0,29 | 0,40 | -0,94 | 0,185 | 0,005 | 0,526 | 157 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| EURUSD|bollinger k2.5|corto|stop_objetivo | no | no | 1402 | -0,63 | -0,95 | -0,31 | 0,731 | 0,008 | 0,954 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| EURUSD|rango_asiatico 02-09_09-12|largo|tiempo | no | no | 1280 | -0,46 | -0,95 | -0,06 | 0,891 | 0,621 | 1,000 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| XAUUSD|rsi rsi2-10|corto|tiempo | no | no | 1135 | -0,34 | -0,95 | 0,14 | 0,473 | 0,064 | 0,786 | 256 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| AUDUSD|rsi rsi2-10|corto|stop_objetivo | no | no | 932 | -0,85 | -0,95 | -0,76 | 0,921 | 0,017 | 1,000 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDJPY|cruce_ema 50-200|largo|stop_objetivo | no | no | 278 | -0,94 | -0,92 | -0,95 | 0,996 | 0,338 | 1,000 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDCHF|barra_grande 2.5atr|corto|stop_objetivo | no | sí | 1228 | -0,75 | -0,51 | -0,95 | 0,665 | 0,131 | 0,931 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| AUDUSD|momento N120|corto|tiempo | no | no | 742 | -0,38 | 0,15 | -0,96 | 0,343 | 0,012 | 0,659 | 1159 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| NZDUSD|momento N120|corto|tiempo | no | no | 962 | -0,66 | -0,96 | -0,38 | 0,125 | 0,001 | 0,461 | 1116 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| AUDUSD|barra_grande 2.5atr|corto|stop_objetivo | no | no | 469 | -0,88 | -0,79 | -0,96 | 0,919 | 0,009 | 1,000 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDCAD|cruce_ema 10-50|largo|stop_objetivo | no | no | 1024 | -0,78 | -0,96 | -0,59 | 0,708 | 0,001 | 0,947 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| AUDUSD|bollinger k2.0|corto|stop_objetivo | no | no | 1502 | -0,84 | -0,96 | -0,72 | 0,551 | 0,009 | 0,850 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| GBPUSD|rango_asiatico 02-09_09-12|largo|tiempo | no | no | 1392 | -0,48 | 0,06 | -0,96 | 0,943 | 0,897 | 1,000 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| XAUUSD|rsi rsi14-30|corto|tiempo | no | no | 110 | -0,37 | -0,97 | 0,17 | 0,803 | 0,005 | 0,977 | — | no | operaciones, q_bh, coste, spread_x15, sharpe_mitades |
| USDCAD|bollinger k2.5|largo|stop_objetivo | no | no | 1350 | -0,48 | -0,98 | 0,05 | 0,122 | 0,001 | 0,461 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDCAD|canal N55|largo|stop_objetivo | no | no | 1058 | -0,64 | -0,99 | -0,34 | 0,483 | 0,001 | 0,797 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| AUDUSD|momento N120|corto|stop_objetivo | no | no | 738 | -0,54 | -0,12 | -0,99 | 0,502 | 0,001 | 0,813 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDJPY|barra_grande 2.5atr|largo|tiempo | no | no | 911 | -0,82 | -0,99 | -0,69 | 0,990 | 0,222 | 1,000 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDCHF|cruce_ema 10-50|largo|tiempo | no | no | 1110 | -0,61 | -1,00 | -0,29 | 0,432 | 0,001 | 0,742 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDJPY|barra_grande 2.5atr|largo|stop_objetivo | no | no | 889 | -0,97 | -0,94 | -1,00 | 0,994 | 0,076 | 1,000 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDCHF|cruce_ema 10-50|corto|stop_objetivo | no | no | 1060 | -0,55 | -0,12 | -1,01 | 0,365 | 0,101 | 0,671 | 1843 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| GBPUSD|barra_grande 2.5atr|corto|stop_objetivo | no | sí | 1387 | -0,80 | -1,01 | -0,62 | 0,891 | 0,549 | 1,000 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDCAD|bollinger k2.0|corto|tiempo | no | no | 2386 | -0,78 | -0,54 | -1,01 | 0,100 | 0,031 | 0,461 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| XAUUSD|cruce_ema 20-100|largo|tiempo | no | sí | 438 | -0,33 | 0,34 | -1,03 | 0,297 | 0,021 | 0,628 | 219 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDCHF|momento N24|corto|tiempo | no | no | 2228 | -0,49 | 0,01 | -1,03 | 0,226 | 0,548 | 0,848 | 217 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| AUDUSD|canal N55|corto|tiempo | no | no | 695 | -0,56 | -0,10 | -1,04 | 0,782 | 0,047 | 0,970 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDCHF|cruce_ema 20-100|largo|stop_objetivo | no | no | 564 | -0,46 | -1,05 | 0,15 | 0,507 | 0,001 | 0,817 | 5007 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDCHF|rango_asiatico 02-09_09-12|corto|stop_objetivo | no | no | 1304 | -0,98 | -1,05 | -0,92 | 0,794 | 0,001 | 0,974 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDCAD|momento N120|largo|tiempo | no | no | 986 | -0,75 | -1,06 | -0,48 | 0,680 | 0,108 | 0,931 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| AUDUSD|canal N55|corto|stop_objetivo | no | no | 794 | -0,79 | -0,51 | -1,07 | 0,820 | 0,007 | 0,981 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| GBPUSD|bollinger k2.5|corto|stop_objetivo | no | no | 1465 | -0,69 | -1,07 | -0,32 | 0,715 | 0,001 | 0,948 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| NZDUSD|barra_grande 2.5atr|largo|stop_objetivo | no | sí | 556 | -1,04 | -1,02 | -1,08 | 0,947 | 0,001 | 1,000 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDCAD|barra_grande 2.5atr|corto|stop_objetivo | no | no | 1137 | -0,71 | -0,30 | -1,08 | 0,608 | 0,001 | 0,900 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| AUDUSD|rango_asiatico 02-09_09-12|largo|stop_objetivo | no | no | 725 | -0,79 | -0,52 | -1,08 | 0,861 | 0,048 | 1,000 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDCAD|canal N55|corto|tiempo | no | no | 968 | -0,85 | -0,62 | -1,09 | 0,948 | 0,005 | 1,000 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| NZDUSD|canal N20|corto|tiempo | no | no | 1598 | -0,86 | -0,63 | -1,09 | 0,033 | 0,001 | 0,312 | 383 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| NZDUSD|barra_grande 2.5atr|corto|stop_objetivo | no | sí | 591 | -0,52 | -1,10 | -0,13 | 0,326 | 0,001 | 0,646 | 127817 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDCAD|bollinger k2.0|largo|tiempo | no | no | 2330 | -0,57 | -1,10 | -0,07 | 0,004 | 0,001 | 0,128 | 257 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| XAUUSD|canal N20|corto|stop_objetivo | no | no | 1539 | -0,59 | -1,10 | -0,11 | 0,046 | 0,001 | 0,354 | 197 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDJPY|barra_grande 2.5atr|corto|stop_objetivo | no | no | 711 | -0,58 | 0,01 | -1,10 | 0,854 | 0,001 | 1,000 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| XAUUSD|momento N120|largo|stop_objetivo | no | no | 676 | -0,51 | 0,13 | -1,10 | 0,206 | 0,001 | 0,545 | 282 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| NZDUSD|rsi rsi2-10|largo|tiempo | no | sí | 1506 | -1,01 | -1,11 | -0,92 | 0,733 | 0,001 | 0,954 | 5121 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDCAD|canal N55|corto|stop_objetivo | no | no | 1038 | -0,95 | -0,80 | -1,11 | 0,927 | 0,001 | 1,000 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDJPY|bollinger k2.0|largo|stop_objetivo | no | no | 2112 | -1,03 | -1,11 | -0,94 | 0,969 | 0,876 | 1,000 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDCAD|bollinger k2.0|corto|stop_objetivo | no | no | 2133 | -0,76 | -0,40 | -1,12 | 0,267 | 0,055 | 0,606 | 1533 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDCAD|canal N20|largo|tiempo | no | no | 1736 | -0,95 | -1,12 | -0,81 | 0,754 | 0,230 | 0,964 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| XAUUSD|cruce_ema 10-50|largo|tiempo | no | sí | 862 | -0,38 | 0,29 | -1,13 | 0,119 | 0,012 | 0,461 | 143 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDCHF|rango_asiatico 02-09_09-12|largo|stop_objetivo | no | no | 1339 | -0,88 | -0,61 | -1,13 | 0,783 | 0,131 | 0,970 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| XAUUSD|momento N24|largo|tiempo | no | no | 1795 | -0,36 | 0,34 | -1,13 | 0,001 | 0,003 | 0,125 | 107 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDCHF|rsi rsi2-10|largo|stop_objetivo | no | no | 1366 | -0,84 | -1,13 | -0,57 | 0,922 | 0,034 | 1,000 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| AUDUSD|bollinger k2.5|largo|stop_objetivo | no | no | 812 | -0,65 | -1,13 | -0,18 | 0,755 | 0,067 | 0,964 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDCHF|canal N55|largo|stop_objetivo | no | no | 1038 | -0,70 | -1,15 | -0,24 | 0,675 | 0,001 | 0,931 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDCHF|momento N24|largo|stop_objetivo | no | no | 2050 | -0,98 | -0,80 | -1,16 | 0,593 | 0,001 | 0,885 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| EURUSD|rango_asiatico 02-09_09-12|largo|stop_objetivo | no | no | 1304 | -0,52 | -1,16 | 0,08 | 0,337 | 0,001 | 0,658 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| XAUUSD|rsi rsi2-10|corto|stop_objetivo | no | no | 1004 | -0,66 | -1,16 | -0,20 | 0,650 | 0,140 | 0,924 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDCHF|cruce_ema 20-100|largo|tiempo | no | no | 570 | -0,66 | -1,16 | -0,18 | 0,780 | 0,001 | 0,970 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDCAD|rsi rsi2-10|largo|tiempo | no | no | 1408 | -0,72 | -1,16 | -0,33 | 0,557 | 0,004 | 0,854 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| NZDUSD|canal N55|largo|stop_objetivo | no | no | 1090 | -0,89 | -1,17 | -0,60 | 0,547 | 0,001 | 0,848 | 1837 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDCAD|rsi rsi2-10|largo|stop_objetivo | no | no | 1320 | -0,77 | -1,18 | -0,38 | 0,720 | 0,002 | 0,951 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDCAD|barra_grande 2.5atr|largo|tiempo | no | no | 1137 | -0,63 | -1,18 | -0,17 | 0,413 | 0,039 | 0,727 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDCHF|canal N20|largo|tiempo | no | no | 1709 | -0,62 | -1,19 | -0,13 | 0,301 | 0,001 | 0,628 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDCHF|momento N24|corto|stop_objetivo | no | no | 2040 | -0,83 | -0,47 | -1,19 | 0,470 | 0,919 | 1,000 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDJPY|canal N20|corto|stop_objetivo | no | no | 1807 | -0,40 | 0,35 | -1,20 | 0,286 | 0,001 | 0,626 | 309 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| XAUUSD|barra_grande 2.5atr|largo|stop_objetivo | no | no | 1131 | -1,18 | -1,16 | -1,20 | 0,823 | 0,001 | 0,981 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| XAUUSD|rsi rsi2-10|largo|stop_objetivo | no | no | 1219 | -0,57 | 0,02 | -1,20 | 0,047 | 0,001 | 0,355 | 169 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| NZDUSD|canal N55|largo|tiempo | no | no | 1004 | -1,03 | -1,21 | -0,86 | 0,921 | 0,001 | 1,000 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| GBPUSD|rango_asiatico 02-09_09-12|largo|stop_objetivo | no | no | 1437 | -0,84 | -0,45 | -1,23 | 0,823 | 0,093 | 0,981 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| NZDUSD|barra_grande 2.5atr|corto|tiempo | no | sí | 592 | -0,48 | -1,23 | -0,03 | 0,158 | 0,001 | 0,501 | 496 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| NZDUSD|canal N20|corto|stop_objetivo | no | no | 1760 | -1,04 | -1,24 | -0,86 | 0,140 | 0,001 | 0,473 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDCHF|barra_grande 2.5atr|largo|stop_objetivo | no | sí | 1343 | -0,88 | -1,24 | -0,58 | 0,710 | 0,001 | 0,947 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| NZDUSD|rango_asiatico 02-09_09-12|largo|stop_objetivo | no | no | 1017 | -0,77 | -1,24 | -0,26 | 0,346 | 0,001 | 0,659 | 610 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| NZDUSD|canal N20|largo|stop_objetivo | no | no | 1819 | -0,80 | -1,25 | -0,37 | 0,084 | 0,001 | 0,411 | 158 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| XAUUSD|cruce_ema 10-50|corto|stop_objetivo | no | sí | 832 | -0,64 | -1,27 | -0,03 | 0,349 | 0,001 | 0,659 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| GBPUSD|rsi rsi2-10|corto|stop_objetivo | no | no | 1439 | -0,69 | -1,29 | -0,14 | 0,908 | 0,065 | 1,000 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDCAD|momento N120|largo|stop_objetivo | no | no | 966 | -1,06 | -1,30 | -0,83 | 0,969 | 0,053 | 1,000 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDCHF|canal N20|largo|stop_objetivo | no | no | 1859 | -1,03 | -1,31 | -0,76 | 0,681 | 0,001 | 0,931 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| XAUUSD|rango_asiatico 02-09_09-12|largo|stop_objetivo | no | sí | 902 | -0,91 | -1,32 | -0,44 | 0,094 | 0,001 | 0,449 | 552 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| AUDUSD|canal N20|largo|tiempo | no | no | 1243 | -0,83 | -0,29 | -1,34 | 0,771 | 0,078 | 0,970 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| NZDUSD|bollinger k2.5|largo|stop_objetivo | no | no | 1113 | -1,14 | -1,34 | -0,95 | 0,906 | 0,001 | 1,000 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| NZDUSD|momento N120|corto|stop_objetivo | no | no | 928 | -0,99 | -1,36 | -0,64 | 0,704 | 0,001 | 0,946 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| NZDUSD|canal N20|largo|tiempo | no | no | 1694 | -0,91 | -1,37 | -0,51 | 0,190 | 0,003 | 0,526 | 261 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDCAD|barra_grande 2.5atr|largo|stop_objetivo | no | no | 1134 | -0,92 | -1,38 | -0,52 | 0,876 | 0,031 | 1,000 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDCAD|canal N20|corto|tiempo | no | no | 1732 | -1,21 | -1,02 | -1,40 | 0,980 | 0,131 | 1,000 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDCAD|bollinger k2.0|largo|stop_objetivo | no | no | 2103 | -0,82 | -1,41 | -0,20 | 0,352 | 0,001 | 0,659 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDCAD|canal N20|largo|stop_objetivo | no | no | 1923 | -1,13 | -1,41 | -0,86 | 0,781 | 0,091 | 0,970 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDJPY|rsi rsi2-10|largo|stop_objetivo | no | no | 1378 | -0,84 | -1,43 | -0,27 | 0,987 | 0,335 | 1,000 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDCAD|momento N24|corto|tiempo | no | no | 2258 | -1,07 | -0,68 | -1,43 | 0,652 | 0,170 | 0,924 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDCAD|cruce_ema 10-50|corto|tiempo | no | no | 1076 | -1,14 | -1,44 | -0,86 | 0,930 | 0,092 | 1,000 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| NZDUSD|barra_grande 2.5atr|largo|tiempo | no | sí | 554 | -1,33 | -1,22 | -1,44 | 0,996 | 0,002 | 1,000 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| XAUUSD|momento N24|corto|stop_objetivo | no | no | 1659 | -0,64 | -1,44 | 0,17 | 0,032 | 0,001 | 0,312 | 448 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| XAUUSD|bollinger k2.0|largo|stop_objetivo | no | no | 1773 | -1,03 | -0,57 | -1,46 | 0,392 | 0,032 | 0,702 | 507 % | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDCHF|canal N55|largo|tiempo | no | no | 965 | -0,85 | -1,48 | -0,31 | 0,921 | 0,001 | 1,000 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDCAD|rango_asiatico 02-09_09-12|largo|tiempo | no | no | 1205 | -1,18 | -1,49 | -0,89 | 0,939 | 0,001 | 1,000 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDCAD|momento N24|largo|tiempo | no | no | 2249 | -0,92 | -1,52 | -0,35 | 0,206 | 0,380 | 0,687 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDCAD|momento N24|corto|stop_objetivo | no | no | 2023 | -1,08 | -0,63 | -1,54 | 0,796 | 0,037 | 0,974 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDCAD|cruce_ema 10-50|corto|stop_objetivo | no | no | 1035 | -1,04 | -1,56 | -0,52 | 0,914 | 0,001 | 1,000 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDCAD|momento N24|largo|stop_objetivo | no | no | 2040 | -1,31 | -1,57 | -1,05 | 0,950 | 0,497 | 1,000 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| AUDUSD|canal N55|largo|tiempo | no | no | 737 | -0,97 | -0,36 | -1,57 | 0,988 | 0,068 | 1,000 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| XAUUSD|bollinger k2.5|largo|stop_objetivo | no | no | 1168 | -1,12 | -0,64 | -1,59 | 0,838 | 0,341 | 0,993 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| NZDUSD|rango_asiatico 02-09_09-12|largo|tiempo | no | no | 1065 | -0,88 | -1,59 | -0,22 | 0,699 | 0,001 | 0,945 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| NZDUSD|rsi rsi2-10|corto|stop_objetivo | no | sí | 1280 | -1,28 | -1,62 | -0,98 | 0,962 | 0,001 | 1,000 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDCAD|canal N20|corto|stop_objetivo | no | no | 1850 | -1,34 | -1,07 | -1,62 | 0,970 | 0,122 | 1,000 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| NZDUSD|bollinger k2.0|largo|stop_objetivo | no | no | 2002 | -1,25 | -1,65 | -0,85 | 0,823 | 0,001 | 0,981 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDCAD|rango_asiatico 02-09_09-12|corto|tiempo | no | no | 1222 | -1,37 | -1,66 | -1,11 | 0,986 | 0,042 | 1,000 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDJPY|rsi rsi2-10|largo|tiempo | no | no | 1496 | -0,97 | -1,68 | -0,37 | 1,000 | 0,742 | 1,000 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| XAUUSD|barra_grande 2.5atr|corto|tiempo | no | no | 1050 | -1,31 | -1,73 | -0,94 | 0,999 | 0,212 | 1,000 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDCAD|rango_asiatico 02-09_09-12|largo|stop_objetivo | no | no | 1221 | -1,34 | -1,75 | -0,94 | 0,976 | 0,001 | 1,000 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| USDCAD|rango_asiatico 02-09_09-12|corto|stop_objetivo | no | no | 1241 | -1,42 | -1,76 | -1,08 | 0,957 | 0,003 | 1,000 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| NZDUSD|momento N24|corto|tiempo | no | no | 2221 | -1,42 | -1,78 | -1,06 | 0,156 | 0,001 | 0,501 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| NZDUSD|bollinger k2.5|largo|tiempo | no | no | 1151 | -1,48 | -1,78 | -1,18 | 0,981 | 0,001 | 1,000 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| AUDUSD|canal N20|largo|stop_objetivo | no | no | 1366 | -1,14 | -0,49 | -1,84 | 0,980 | 0,429 | 1,000 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| NZDUSD|rsi rsi2-10|corto|tiempo | no | sí | 1368 | -1,27 | -1,87 | -0,72 | 0,937 | 0,001 | 1,000 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| AUDUSD|canal N55|largo|stop_objetivo | no | no | 827 | -1,11 | -0,39 | -1,87 | 0,994 | 0,093 | 1,000 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| NZDUSD|bollinger k2.0|largo|tiempo | no | no | 2179 | -1,41 | -1,97 | -0,89 | 0,794 | 0,011 | 0,974 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| XAUUSD|barra_grande 2.5atr|corto|stop_objetivo | no | no | 1049 | -1,54 | -2,04 | -1,10 | 0,997 | 0,046 | 1,000 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| XAUUSD|bollinger k2.5|corto|tiempo | no | no | 1199 | -0,97 | -2,06 | 0,11 | 0,768 | 0,004 | 0,970 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| NZDUSD|bollinger k2.5|corto|stop_objetivo | no | no | 1119 | -1,42 | -2,08 | -0,81 | 0,976 | 0,001 | 1,000 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| NZDUSD|bollinger k2.5|corto|tiempo | no | no | 1177 | -1,21 | -2,12 | -0,43 | 0,580 | 0,001 | 0,878 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| XAUUSD|bollinger k2.0|corto|tiempo | no | no | 1948 | -1,38 | -2,20 | -0,57 | 0,970 | 0,318 | 1,000 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| NZDUSD|momento N24|corto|stop_objetivo | no | no | 2039 | -1,70 | -2,25 | -1,18 | 0,878 | 0,001 | 1,000 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| XAUUSD|bollinger k2.5|corto|stop_objetivo | no | no | 1142 | -1,24 | -2,25 | -0,19 | 0,906 | 0,001 | 1,000 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| XAUUSD|bollinger k2.0|corto|stop_objetivo | no | no | 1753 | -1,47 | -2,27 | -0,61 | 0,969 | 0,001 | 1,000 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| NZDUSD|bollinger k2.0|corto|stop_objetivo | no | no | 2121 | -1,78 | -2,51 | -1,04 | 0,970 | 0,001 | 1,000 | — | no | q_bh, coste, spread_x15, sharpe_mitades |
| NZDUSD|bollinger k2.0|corto|tiempo | no | no | 2314 | -1,62 | -2,60 | -0,73 | 0,440 | 0,001 | 0,746 | — | no | q_bh, coste, spread_x15, sharpe_mitades |

Resultados sobre datos pasados.
