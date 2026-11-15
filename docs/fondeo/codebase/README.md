# EA de la MQL5 Code Base, medidos con Forja

El 2026-11-13 se descargaron 15 EA de la [MQL5 Code Base](https://www.mql5.com/en/code/mt5/experts)
entre los mejor valorados y los más recientes. **No se compilan ni se ejecutan**: los `.mq5` están
fuera del repositorio (`D:/forja_salidas/codebase/`) como datos no fiables. El importador de Forja
solo entendió uno a medias, así que se leyó el código de cada uno y se volvió a escribir su regla
como grafo de Forja (`scripts/estrategias_codebase.py`, que genera los `.json` de esta carpeta).

Cada medida es `forja fondeo <grafo> --data <activo> --perfil docs/fondeo/perfiles/ftmo-2-step-100k.json`:
la validación completa y, si pasa, el challenge de FTMO 2-Step 100K. Cada una cuenta en la N del
registro de pruebas. Ningún holdout se abrió.

## Reconstruidos

| EA | Grafo | Regla | Lo que cambia respecto al EA |
|---|---|---|---|
| 78343 Monday Dip Weekly Exit | [`78343-lunes-ibs`](78343-lunes-ibs.json) (D1) | Lunes que cierra por debajo del viernes con IBS = (C−L)/(H−L) ≤ 0,25: compra a la apertura del martes, sale al cierre del miércoles (o de la primera barra posterior), stop del 10 % | Nada de fondo. El EA trabaja con lotes fijos; aquí el riesgo lo ajusta `forja fondeo` |
| 78293 London Breakout | [`78293-ruptura-londres`](78293-ruptura-londres.json) (M15) | Rango de 0:00 a 7:00 del servidor; órdenes stop en sus bordes de 7:00 a 11:00, una entrada al día; objetivo 1,5 R; cierre a las 20:00 | El stop del EA está al otro lado del rango (y se salta el día si pasa de 3 ATR de H1); Forja no tiene stop a un nivel y lo pone a 2 ATR. Sin el colchón de 10 puntos (0,10 $ en el oro, menos que el diferencial) |
| 68082 DataTrader H4 Breakout | [`68082-falsa-ruptura`](68082-falsa-ruptura.json) (M5) | Rango de las 4 primeras horas del día de Nueva York (7:00 a 11:00 del servidor); compra cuando una barra cierra de vuelta por encima del mínimo, vende cuando cierra de vuelta por debajo del máximo; objetivo 2 R | El stop del EA es el extremo de la salida del rango; aquí, 2 ATR. El EA no abre una segunda posición si ya hay una; aquí la compra y la venta son órdenes separadas |
| 74135 EMA Cross EA | [`74135-cruce-ema`](74135-cruce-ema.json) (H1) | Cruce de las EMA de 9 y 21 al cierre; stop de 300 puntos y objetivo de 600 | El EA no dice activo ni marco; se mide en el EURUSD H1 (30 y 60 pips) |

## No reconstruidos, y por qué

| EA | Por qué no |
|---|---|
| 71521 Hon-APS | Lee el libro de órdenes (`MarketBookGet`): Forja no tiene profundidad de mercado |
| 77220 Zeta Burst | Opera tick a tick; Forja trabaja con barras cerradas |
| 78259 Crabel ORB Gold | Órdenes a la apertura de la sesión ± un desplazamiento (el «stretch» de 10 días o 0,25 ATR diarios). Forja no tiene nodo para el precio de apertura de una sesión ni ATR diario dentro de un grafo intradía. Candidato a nodo nuevo |
| 78308 Gold Fractal Breakout | Hasta 3 órdenes pendientes por lado sobre fractales, trailing por porcentaje y una salida de «rescate»: varias posiciones a la vez y reglas de gestión que Forja no expresa |
| 70465 VR RSI Robot | Siempre en el mercado (cierra y gira), sin stop, con RSI de H1 y de D1 a la vez |
| 70916 MA Cross 100/200 | Siempre en el mercado (gira en cada cruce), sin stop por defecto. Es un cruce de medias como el del 74135, que sí se mide (con stop) |
| 48137 Indices Tester | Compra a la 1:30 y cierra a las 23:30 sin stop: es estar comprado en el índice cada día, y lo que mide es la deriva del activo, justo lo que el control de beta (ADR-0005) separa de una ventaja |
| 68125 Playground | Scalping sobre huecos de valor razonable (FVG) con una librería aparte que no viene en el fichero |
| 68704 Daily Price Action | 1237 líneas de patrones de velas con muchos filtros discrecionales; no hay una regla única que reproducir con fidelidad |
| 69651 Impulse Continuation Engine | 2122 líneas con filtros «adaptativos» que cambian solos; no hay una regla fija |
| 70796 OHLCMTF Scalper | Señales de M5 confirmadas en H1 con órdenes límite que caducan; Forja no tiene barras de otro marco dentro de un grafo |

## Resultados (2026-11-13)

Esta medida se hizo con lotes reales y una cuenta de 10 000. Las filas de `78343-lunes-ibs` en GBR.IDX (sin operaciones: todas las entradas perdidas por el lote mínimo) y de `78293-ruptura-londres` en XAUUSD (2184 rechazos por lote mínimo, según `docs/revision-plan-2026-11-14.md`) quedan como **medida no válida**. La variante `78343-lunes-ibs-riesgo1` ya no hace falta con lotes exactos: fue un apaño del lote mínimo. Su grafo se queda en la carpeta como registro.

| Grafo | Activo | Veredicto | Por qué cae |
|---|---|---|---|
| `78343-lunes-ibs` | ES | rechazada | 28 operaciones fuera de muestra (mínimo 30) y 108 en total; no le gana a entrar a la misma hora cada día del mismo lado (t = 1,68, hace falta 2): lo que gana es la deriva del índice |
| `78343-lunes-ibs` | GBR.IDX | sin operaciones | Con el 0,5 % de una cuenta de 10 000 y el stop del 10 % del FTSE, el lote sale por debajo del mínimo (0,1). No dice nada de la regla |
| `78343-lunes-ibs-riesgo1` | GBR.IDX | rechazada | La misma regla al 1 % para que haya lote: Sharpe fuera de muestra -0,36, deriva del activo (t = 0,95) y 81 operaciones |
| `78293-ruptura-londres` | XAUUSD | rechazada | Sharpe fuera de muestra -1,44 |
| `68082-falsa-ruptura` | XAUUSD | rechazada | Sharpe fuera de muestra -1,15 |
| `68082-falsa-ruptura` | ES | rechazada | 3453 operaciones y la cuenta se pierde (drawdown del 99,8 %); el Sharpe fuera de muestra ni se puede calcular |
| `74135-cruce-ema` | EURUSD | rechazada | Sharpe fuera de muestra 0,13 (mínimo 0,5) |

**Ninguna llega a la simulación del challenge**: la validación las para antes. Son 7 pruebas más en
la N del registro. Ningún holdout abierto.

**Lo que dice, sin rodeos:** en esta muestra, estar entre los mejor valorados de la Code Base no
dice nada de la ventaja. Lo que enseña cada autor es su propia prueba, con el activo, el periodo y los
parámetros que eligió; aquí se miden con costes, fuera de muestra y contra la deriva del activo, con
la misma vara que la fase 13, y ninguno sobrevive. La única regla con algo detrás (el lunes bajista con IBS bajo) gana lo mismo que estar comprado en
el índice. Las dos rupturas del oro coinciden con lo que ya mostró la fase 13 con el rango asiático.

Si se quiere seguir por aquí, lo único que falta por medir con sentido es la ORB de Crabel (78259),
y necesita un nodo nuevo (el precio de apertura de una sesión), con su plan, sus pruebas y su
plantilla MQL.

## Medida repetida (fase 14, 2026-11-15)

Las seis parejas, con lotes exactos (`docs/plan-fase-14.md`, ADR-0060). Detalle en [`docs/fondeo/diagnostico.md`](../diagnostico.md).

| Grafo | Activo | Operaciones | Sharpe de la prueba | Veredicto | Por qué cae |
|---|---|---|---|---|---|
| `78343-lunes-ibs` | ES | 108 | 0,57 | rechazado | Tamaño de muestra: 28 operaciones fuera de muestra (mínimo 30) y 108 en total (mínimo 100) |
| `78343-lunes-ibs` | GBR.IDX | 104 | -0,29 | rechazado | Rendimiento fuera de muestra: Sharpe del tramo de prueba -0,29 (mínimo 0,5) |
| `78293-ruptura-londres` | XAUUSD | 4710 | -2,59 | rechazado | Rendimiento fuera de muestra: Sharpe del tramo de prueba -2,59 (mínimo 0,5) |
| `68082-falsa-ruptura` | XAUUSD | 12122 | -4,97 | rechazado | Rendimiento fuera de muestra: Sharpe del tramo de prueba -4,97 (mínimo 0,5) |
| `68082-falsa-ruptura` | ES | 8729 | -4,44 | rechazado | Rendimiento fuera de muestra: Sharpe del tramo de prueba -4,44 (mínimo 0,5) |
| `74135-cruce-ema` | EURUSD | 4663 | 0,13 | rechazado | Rendimiento fuera de muestra: Sharpe del tramo de prueba 0,13 (mínimo 0,5) |

Las seis siguen rechazadas. Solo la falsa ruptura en el oro tiene descartes por lote (876 episodios). Ningún holdout abierto.

Resultados sobre datos pasados.
