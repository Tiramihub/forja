# Diagnóstico de la fase 14

Qué le pasa a cada una de las 26 parejas de estrategia y activo cuando se miden con la medida válida. Sale de `docs/fondeo/remedida-fase14.json` (`scripts/remedir_fase14.py`): las medidas son con lotes exactos (fase 14, ADR-0060) y no se abrió ningún holdout.

## 1. Una fila por pareja

| Estrategia | Activo | Operaciones | Sharpe entrenamiento | Sharpe prueba | PF total | Veredicto | Primera capa que falla | Cuánto le faltó |
|---|---|---|---|---|---|---|---|---|
| orb-indices-eeuu | USA30.IDX | 2602 | -0,03 | -1,10 | 0,95 | rechazado | embudo | Rendimiento fuera de muestra: Sharpe del tramo de prueba -1,10 (mínimo 0,5). |
| orb-indices-eeuu | NQ | 2945 | -0,61 | 0,91 | 0,94 | rechazado | embudo | Riesgo: Drawdown máximo 70,2 % (máximo 35 %). |
| orb-indices-eeuu | ES | 3009 | -0,69 | 0,27 | 0,92 | rechazado | embudo | Rendimiento fuera de muestra: Sharpe del tramo de prueba 0,27 (mínimo 0,5). |
| orb-indices-europa | GDAXI | 2609 | 0,11 | 0,88 | 1,04 | rechazado | embudo | Costes: Profit factor con costes 1,04 (mínimo 1,2). |
| orb-indices-europa | EUS.IDX | 2537 | -2,50 | -1,66 | 0,67 | rechazado | embudo | Rendimiento fuera de muestra: Sharpe del tramo de prueba -1,66 (mínimo 0,5). |
| rsi2-indices | ES | 54 | 0,27 | 0,80 | 1,65 | rechazado | embudo | Tamaño de muestra: 15 operaciones fuera de muestra (mínimo 30) y 54 en total (mínimo 100). No le gana a entrar cada día a las 1 h del mismo lado (t = 0,26, hace falta 2; diferencia fuera de muestra 0,125 R): lo que ga... |
| rsi2-indices | NQ | 50 | 0,47 | 0,28 | 1,74 | rechazado | embudo | Rendimiento fuera de muestra: Sharpe del tramo de prueba 0,28 (mínimo 0,5). No le gana a entrar cada día a las 1 h del mismo lado (t = 0,18, hace falta 2; diferencia fuera de muestra -0,002 R): lo que gana parece la d... |
| rsi2-indices | USA30.IDX | 49 | 0,23 | 0,10 | 1,33 | rechazado | embudo | Rendimiento fuera de muestra: Sharpe del tramo de prueba 0,10 (mínimo 0,5). No le gana a entrar cada día a las 1 h del mismo lado (t = -0,10, hace falta 2; diferencia fuera de muestra 0,006 R): lo que gana parece la d... |
| rsi2-indices | GDAXI | 103 | -0,23 | -0,03 | 0,83 | rechazado | embudo | Rendimiento fuera de muestra: Sharpe del tramo de prueba -0,03 (mínimo 0,5). No le gana a entrar cada día a las 1 h del mismo lado (t = -0,62, hace falta 2; diferencia fuera de muestra 0,051 R): lo que gana parece la... |
| rsi2-indices | EUS.IDX | 83 | -0,07 | -0,36 | 0,86 | rechazado | embudo | Rendimiento fuera de muestra: Sharpe del tramo de prueba -0,36 (mínimo 0,5). No le gana a entrar cada día a las 9 h del mismo lado (t = -0,18, hace falta 2; diferencia fuera de muestra -0,048 R): lo que gana parece la... |
| rsi2-indices | FRA.IDX | 124 | -0,25 | 0,30 | 0,91 | rechazado | embudo | Rendimiento fuera de muestra: Sharpe del tramo de prueba 0,30 (mínimo 0,5). No le gana a entrar cada día a las 9 h del mismo lado (t = -0,28, hace falta 2; diferencia fuera de muestra 0,047 R): lo que gana parece la d... |
| rsi2-indices | CHE.IDX | 90 | -0,10 | -0,47 | 0,83 | rechazado | embudo | Rendimiento fuera de muestra: Sharpe del tramo de prueba -0,47 (mínimo 0,5). No le gana a entrar cada día a las 9 h del mismo lado (t = 0,03, hace falta 2; diferencia fuera de muestra 0,035 R): lo que gana parece la d... |
| rango-asiatico-oro | XAUUSD | 7530 | -1,59 | -1,63 | 0,46 | rechazado | embudo | Rendimiento fuera de muestra: Sharpe del tramo de prueba -1,63 (mínimo 0,5). |
| deriva-nocturna | ES | 2185 | -1,05 | -1,05 | 0,77 | rechazado | embudo | Rendimiento fuera de muestra: Sharpe del tramo de prueba -1,05 (mínimo 0,5). No le gana a entrar en cada barra del mismo lado (t = -1,18, hace falta 2; diferencia fuera de muestra -0,026 R): lo que gana parece la deri... |
| deriva-nocturna | NQ | 2110 | -0,16 | -0,31 | 0,94 | rechazado | embudo | Rendimiento fuera de muestra: Sharpe del tramo de prueba -0,31 (mínimo 0,5). No le gana a entrar en cada barra del mismo lado (t = 0,89, hace falta 2; diferencia fuera de muestra 0,001 R): lo que gana parece la deriva... |
| deriva-nocturna | USA30.IDX | 2079 | -0,37 | -1,28 | 0,89 | rechazado | embudo | Rendimiento fuera de muestra: Sharpe del tramo de prueba -1,28 (mínimo 0,5). No le gana a entrar en cada barra del mismo lado (t = 0,44, hace falta 2; diferencia fuera de muestra -0,013 R): lo que gana parece la deriv... |
| cambio-de-mes | ES | 144 | -0,16 | 0,35 | 0,96 | rechazado | embudo | Rendimiento fuera de muestra: Sharpe del tramo de prueba 0,35 (mínimo 0,5). No le gana a entrar en cada barra del mismo lado (t = -0,86, hace falta 2; diferencia fuera de muestra 0,039 R): lo que gana parece la deriva... |
| cambio-de-mes | NQ | 142 | -0,02 | 0,19 | 1,02 | rechazado | embudo | Rendimiento fuera de muestra: Sharpe del tramo de prueba 0,19 (mínimo 0,5). No le gana a entrar en cada barra del mismo lado (t = -1,02, hace falta 2; diferencia fuera de muestra 0,019 R): lo que gana parece la deriva... |
| cambio-de-mes | USA30.IDX | 125 | -0,27 | 0,27 | 0,89 | rechazado | embudo | Rendimiento fuera de muestra: Sharpe del tramo de prueba 0,27 (mínimo 0,5). No le gana a entrar en cada barra del mismo lado (t = -1,12, hace falta 2; diferencia fuera de muestra 0,040 R): lo que gana parece la deriva... |
| cambio-de-mes | GDAXI | 123 | -0,34 | -0,08 | 0,79 | rechazado | embudo | Rendimiento fuera de muestra: Sharpe del tramo de prueba -0,08 (mínimo 0,5). No le gana a entrar en cada barra del mismo lado (t = -0,86, hace falta 2; diferencia fuera de muestra 0,024 R): lo que gana parece la deriv... |
| 78343-lunes-ibs | ES | 108 | 0,54 | 0,57 | 1,79 | rechazado | embudo | Tamaño de muestra: 28 operaciones fuera de muestra (mínimo 30) y 108 en total (mínimo 100). No le gana a entrar cada día a las 1 h del mismo lado (t = 1,68, hace falta 2; diferencia fuera de muestra 0,031 R): lo que g... |
| 78343-lunes-ibs | GBR.IDX | 104 | 0,08 | -0,29 | 1,04 | rechazado | embudo | Rendimiento fuera de muestra: Sharpe del tramo de prueba -0,29 (mínimo 0,5). No le gana a entrar cada día a las 1 h del mismo lado (t = 0,67, hace falta 2; diferencia fuera de muestra -0,001 R): lo que gana parece la... |
| 78293-ruptura-londres | XAUUSD | 4710 | -3,83 | -2,59 | 0,37 | rechazado | embudo | Rendimiento fuera de muestra: Sharpe del tramo de prueba -2,59 (mínimo 0,5). |
| 68082-falsa-ruptura | XAUUSD | 12122 | -6,18 | -4,97 | 0,41 | rechazado | embudo | Rendimiento fuera de muestra: Sharpe del tramo de prueba -4,97 (mínimo 0,5). |
| 68082-falsa-ruptura | ES | 8729 | -6,36 | -4,44 | 0,64 | rechazado | embudo | Rendimiento fuera de muestra: Sharpe del tramo de prueba -4,44 (mínimo 0,5). |
| 74135-cruce-ema | EURUSD | 4663 | -0,36 | 0,13 | 0,95 | rechazado | embudo | Rendimiento fuera de muestra: Sharpe del tramo de prueba 0,13 (mínimo 0,5). |

## 2. Qué mata a cada una

Parejas por motivo de la validación (una pareja puede tener varios):

- `rendimiento_oos`: 22
- `deriva_del_activo`: 16
- `muestra`: 6
- `costes`: 1
- `riesgo`: 1

Parejas por causa principal (prioridad: coste, muestra, ventaja, riesgo):

- coste: 1
- falta de muestra: 6
- sin ventaja fuera de muestra: 18
- riesgo: 1
- fragilidad: 0
- sin causa de rechazo: 0

Por estrategia, la causa que domina:

- orb-indices-eeuu: sin ventaja fuera de muestra (2 de 3)
- orb-indices-europa: coste (1 de 2)
- rsi2-indices: falta de muestra (5 de 7)
- rango-asiatico-oro: sin ventaja fuera de muestra (1 de 1)
- deriva-nocturna: sin ventaja fuera de muestra (3 de 3)
- cambio-de-mes: sin ventaja fuera de muestra (4 de 4)
- 78343-lunes-ibs: falta de muestra (1 de 2)
- 78293-ruptura-londres: sin ventaja fuera de muestra (1 de 1)
- 68082-falsa-ruptura: sin ventaja fuera de muestra (2 de 2)
- 74135-cruce-ema: sin ventaja fuera de muestra (1 de 1)

Por activo, la causa que domina:

- USA30.IDX: sin ventaja fuera de muestra (3 de 4)
- NQ: sin ventaja fuera de muestra (2 de 4)
- ES: sin ventaja fuera de muestra (4 de 6)
- GDAXI: sin ventaja fuera de muestra (2 de 3)
- EUS.IDX: falta de muestra (1 de 2)
- FRA.IDX: sin ventaja fuera de muestra (1 de 1)
- CHE.IDX: falta de muestra (1 de 1)
- XAUUSD: sin ventaja fuera de muestra (3 de 3)
- GBR.IDX: sin ventaja fuera de muestra (1 de 1)
- EURUSD: sin ventaja fuera de muestra (1 de 1)

## 3. Parejas con ventaja

Ninguna pareja tiene ventaja con la medida válida.

## 4. El caso del oro

Densidad de XAUUSD M1 (dataset 2389404e8cf598c6) y resultado de rango-asiatico-oro por año. Referencia de año lleno: 354.134 barras (mediana de 2015 a 2022).

| Dato | 2003 | 2004 | 2005 | 2006 | 2007 | 2008 | 2009 | 2010 | 2011 | 2012 | 2013 | 2014 | 2015 | 2016 | 2017 | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Barras M1 | 104.012 | 211.241 | 277.720 | 331.969 | 345.607 | 362.006 | 362.057 | 364.242 | 362.590 | 362.146 | 352.307 | 351.440 | 353.763 | 354.364 | 352.788 | 353.923 | 353.290 | 355.495 | 354.346 | 354.633 | 352.969 | 355.892 | 354.415 | 294.324 |
| Días con barras | 198 | 314 | 312 | 313 | 313 | 314 | 313 | 313 | 311 | 313 | 311 | 311 | 311 | 310 | 309 | 312 | 312 | 312 | 310 | 310 | 309 | 313 | 312 | 258 |
| Mediana barras/día | 562 | 797 | 1.006 | 1.285 | 1.314 | 1.390 | 1.397 | 1.408 | 1.405 | 1.407 | 1.375 | 1.376 | 1.380 | 1.380 | 1.380 | 1.379 | 1.374 | 1.380 | 1.380 | 1.380 | 1.379 | 1.380 | 1.380 | 1.380 |
| % de lleno | 29,4 | 59,6 | 78,4 | 93,7 | 97,6 | 102,2 | 102,2 | 102,9 | 102,4 | 102,3 | 99,5 | 99,2 | 99,9 | 100,1 | 99,6 | 99,9 | 99,8 | 100,4 | 100,1 | 100,1 | 99,7 | 100,5 | 100,1 | 83,1 |
| Spread mediano | 0,410 | 0,410 | 0,460 | 0,460 | 0,460 | 0,478 | 0,492 | 0,506 | 0,414 | 0,364 | 0,351 | 0,284 | 0,311 | 0,304 | 0,241 | 0,239 | 0,294 | 0,397 | 0,354 | 0,368 | 0,330 | 0,380 | 0,580 | 0,676 |
| Rango mediano | 0,549 | 0,633 | 0,669 | 0,721 | 0,377 | 0,356 | 0,340 | 0,338 | 0,377 | 0,356 | 0,346 | 0,231 | 0,224 | 0,291 | 0,210 | 0,207 | 0,220 | 0,520 | 0,390 | 0,435 | 0,370 | 0,550 | 1,050 | 1,970 |
| Spread/rango | 0,777 | 0,704 | 0,672 | 0,620 | 1,168 | 1,283 | 1,367 | 1,483 | 1,138 | 1,025 | 1,008 | 1,232 | 1,339 | 1,066 | 1,144 | 1,150 | 1,304 | 0,820 | 0,894 | 0,838 | 0,889 | 0,694 | 0,562 | 0,335 |

| Dato | 2003 | 2004 | 2005 | 2006 | 2007 | 2008 | 2009 | 2010 | 2011 | 2012 | 2013 | 2014 | 2015 | 2016 | 2017 | 2018 | 2019 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Operaciones | 571 | 426 | 7 | 6 | 63 | 17 | 25 | 16 | 0 | 0 | 0 | 4 | 0 | 0 | 2 | 1 | 1 |
| Neto | -9.137,40 | -607,89 | -6,70 | -8,17 | -66,11 | -15,65 | -23,27 | -11,30 | 0 | 0 | 0 | -2,69 | 0 | 0 | -1,40 | -0,70 | -0,69 |
| % ganadoras | 5,8 | 8,9 | 14,3 | 0,0 | 0,0 | 0,0 | 0,0 | 0,0 | - | - | - | 0,0 | - | - | 0,0 | 0,0 | 0,0 |
| R media | -0,901 | -0,743 | -0,783 | -1,143 | -1,205 | -1,515 | -1,445 | -1,523 | - | - | - | -1,237 | - | - | -1,201 | -1,222 | -1,208 |
| Mediana dist_stop | 1,153 | 1,399 | 1,231 | 1,191 | 0,881 | 0,311 | 0,332 | 0,321 | - | - | - | 0,538 | - | - | 0,581 | 0,575 | 0,568 |
| Cierre de cuenta | 862,60 | 254,72 | 248,02 | 239,85 | 173,74 | 158,09 | 134,82 | 123,52 | 123,52 | 123,52 | 123,52 | 120,83 | 120,83 | 120,83 | 119,44 | 118,73 | 118,05 |

Las tablas son de la medida antigua (lotes reales, cuenta de 10 000), repetida con un registro temporal hasta el 17/02/2022.

**Lo que dicen.** La medida antigua solo midió 2003 y 2004: 997 de las 1139 operaciones, y la cuenta pasa de 10 000 a 255. Son los dos años con peores datos (el 29 % y el 60 % de las barras de un año lleno), pero la pérdida no parece venir de ahí: el stop es normal (de 1,15 a 1,40) y el diferencial (0,41) se come un tercio de cada stop. Con una entrada tras otra en la misma ventana (571 operaciones en ocho meses de 2003) y un 6 % de ganadoras, la regla pierde por su coste y por reentrar.

**Lo que no dicen.** De 2005 en adelante la cuenta ya no puede abrir el lote mínimo salvo cuando el stop sale anormalmente corto (0,31 en 2008-2010, menos que el diferencial). Esas 142 operaciones son un artefacto de la ruina, no una medida de la regla: 8920 entradas se quedaron fuera. La medida con lotes exactos (fase 14) es la que mide todos los años.

**Inicio fiable de los datos.** La densidad del M1 llega al 94 % en 2006 y al 98 % en 2007; 2003-2005 están por debajo del 80 %. Sin comprobar: si los huecos de esos años son cierres reales del mercado o barras que faltan.

Resultados sobre datos pasados.
