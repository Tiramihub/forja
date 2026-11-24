# Los números del paso 2 de la fase 18 (sin medir ninguna estrategia)

Fecha de ejecución: 2026-11-23. Generado por `docs/spot18/numeros.py` (versión 1); datos en `numeros.json`.

Registro de pruebas leído en solo lectura, **hasta el id 220372** (220372 filas): el registro crece, así que el recuento es de ese id hacia atrás. Solo se consultan activo, temporalidad, `desde`, `hasta`, `tipo`, `cuenta_seleccion` y `params_json`; nunca `metricas_json` ni resultados. Del almacén solo se leen barras anteriores al corte del holdout de cada activo. No se ha escrito nada en el registro ni en `D:\Cerebro`.

## Criterios

- **Lo ya mirado:** una prueba cuenta si su intervalo se solapa con el tramo de confirmación [2018-01-01, corte del holdout), en cualquier temporalidad y de cualquier tipo (backtest, referencia al azar, quantlab, optimización...). `hasta` del registro es **exclusivo** (las barras terminan en `hasta` o antes): una prueba que acaba el 2018-01-01 no mira 2018, así que el criterio es `hasta` > 2018-01-01. (El guion de la fase 17 comparaba con `>=`; con los datos de hoy habría contado como «mirada» todo el descubrimiento de la fase 17, que acaba justo el 2018-01-01. Aquí se informa de cuántas pruebas se descartan por eso.) Sel = `cuenta_seleccion=1`; cal = calibración (`0`).
- **Familias:** cada prueba se asigna a una de las cinco familias de las 7 hipótesis solo con su tipo y sus parámetros (`familia_f18` en `numeros.py`), por tipo de regla y no por ventana: *momento* (H1 y H2), *cruce_ema* (H3), *ruptura* (H4 y H5), *cambio_mes* (H6) y *rsi_corto* (H7). Lo que no encaja exactamente va a «sin familia», con el motivo (IA, mezcla de familias, otra regla identificada, sin identificar). No se adivina. Aparte se cuentan las pruebas con **los mismos parámetros numéricos** de la hipótesis (EMA 50/200; canal de 55 o de 20 barras como entrada; RSI(2) con SMA(200); ROC de 252 o 63 solo en D1).
- **Coste frente al ATR en D1:** por barra D1 (día del bróker, 17:00 de Nueva York), coste de ida y vuelta = diferencial de la primera M1 del día (`ask_open - open`, o el `spread` en puntos si no hay ask) + comisión de la ficha con `coste_operacion` del motor para un lote (ya con ADR-0064: la comisión por lote está en USD y se convierte a la divisa de beneficio; en EURGBP con la apertura D1 de GBPUSD y en EURJPY con 1 / la de USDJPY). Se divide la **mediana** del coste entre la **mediana** del ATR(14) en D1 (media simple del rango verdadero, como MT5). Sin swap. Solo barras D1 que terminan antes del corte. Advertencia: la apertura del día del bróker cae en el rollover, cuando el diferencial es más ancho que a mitad de sesión; el coste de una entrada a la apertura de D1 es ese, y es el que cobra el motor.
- **Inicio fiable:** el criterio de la versión 2: densidad anual = barras M15 distintas del año natural; referencia = mediana de los años completos; la primera fecha es el 1 de enero del primer año desde el que todos los años hasta el anterior al del corte llegan al 95 % de la referencia.

## 1. Lo ya mirado desde 2018, por activo y familia

Formato: `sel / cal`. «Total» = pruebas del activo que miran 2018 o después.

| Activo | Corte | momento | cruce_ema | ruptura | cambio_mes | rsi_corto | sin_familia | Total | Sin fechas | Acaban el 2018-01-01 |
|---|---|---|---|---|---|---|---|---|---|---|
| EURUSD | 2023-10-21 | 0 | 13 / 2 | 0 | 0 | 0 | 5 / 54 | 74 | 0 | 3864 |
| GBPUSD | 2023-10-21 | 0 | 0 | 0 | 0 | 0 | 0 / 55 | 55 | 0 | 5062 |
| USDJPY | 2023-08-22 | 0 | 0 | 0 | 0 | 0 | 6 / 48 | 54 | 0 | 3862 |
| USDCHF | 2022-02-25 | 0 | 0 | 0 | 0 | 0 | 0 / 61 | 61 | 0 | 6268 |
| USDCAD | 2022-03-15 | 0 | 0 | 0 | 0 | 0 | 0 / 54 | 54 | 0 | 5064 |
| AUDUSD | 2022-03-13 | 0 | 0 | 0 | 0 | 0 | 0 / 24 | 24 | 0 | 6270 |
| NZDUSD | 2022-03-15 | 0 | 0 | 0 | 0 | 0 / 7 | 0 / 61 | 68 | 0 | 3868 |
| EURGBP | 2022-03-15 | 0 | 0 | 0 | 0 | 0 | 0 / 58 | 58 | 0 | 0 |
| EURJPY | 2022-03-15 | 0 | 0 | 0 | 0 | 0 | 0 / 23 | 23 | 0 | 0 |
| XAUUSD | 2024-01-04 | 0 | 1 / 0 | 0 | 0 | 0 | 43 / 58 | 102 | 0 | 3862 |
| ES | 2024-01-04 | 0 | 0 | 0 | 26 / 0 | 31 / 10 | 718 / 59 | 844 | 0 | 0 |
| NQ | 2024-01-04 | 0 | 0 | 0 | 26 / 0 | 30 / 10 | 715 / 53 | 834 | 0 | 0 |
| USA30.IDX | 2024-03-29 | 0 | 0 | 0 | 0 | 7 / 10 | 47 / 53 | 117 | 0 | 0 |
| GDAXI | 2024-01-04 | 0 | 0 | 0 | 26 / 0 | 31 / 12 | 715 / 49 | 833 | 0 | 0 |
| EUS.IDX | 2024-05-12 | 0 | 0 | 0 | 26 / 0 | 30 / 10 | 651 / 42 | 759 | 0 | 0 |
| CHE.IDX | 2023-10-28 | 0 | 0 | 0 | 26 / 0 | 31 / 10 | 612 / 0 | 679 | 0 | 0 |
| FRA.IDX | 2023-10-28 | 0 | 0 | 0 | 26 / 0 | 30 / 10 | 614 / 2 | 682 | 0 | 0 |
| GBR.IDX | 2023-11-02 | 0 | 0 | 0 | 0 | 0 | 6 / 5 | 11 | 0 | 0 |

**Sin familia: 4891 de 5332 pruebas** que miran 2018 o después, sumando los 18 activos. Por motivo: ia 4, mezcla 1, otra_regla 4748, sin_identificar 138.

### Parejas (activo, familia) ya miradas

«Ya mirada» = con pruebas de **selección** desde 2018 (§4 del plan). Las que solo tienen calibración se listan aparte. «En el universo de» dice qué hipótesis usaría esa pareja (H1-H5 en divisas y oro; H6-H7 en índices); lo demás es descriptivo.

| Activo | Familia | Sel / cal | Por temporalidad | En el universo de |
|---|---|---|---|---|
| EURUSD | cruce_ema | 13 / 2 | H1: 15 | H3 |
| XAUUSD | cruce_ema | 1 / 0 | H1: 1 | H3 |
| ES | cambio_mes | 26 / 0 | D1: 6, H1: 10, H4: 10 | H6 |
| ES | rsi_corto | 31 / 10 | D1: 21, H1: 10, H4: 10 | H7 |
| NQ | cambio_mes | 26 / 0 | D1: 6, H1: 10, H4: 10 | H6 |
| NQ | rsi_corto | 30 / 10 | D1: 20, H1: 10, H4: 10 | H7 |
| USA30.IDX | rsi_corto | 7 / 10 | D1: 17 | H7 |
| GDAXI | cambio_mes | 26 / 0 | D1: 6, H1: 10, H4: 10 | H6 |
| GDAXI | rsi_corto | 31 / 12 | D1: 21, H1: 12, H4: 10 | H7 |
| EUS.IDX | cambio_mes | 26 / 0 | D1: 6, H1: 10, H4: 10 | H6 |
| EUS.IDX | rsi_corto | 30 / 10 | D1: 20, H1: 10, H4: 10 | H7 |
| CHE.IDX | cambio_mes | 26 / 0 | D1: 6, H1: 10, H4: 10 | H6 |
| CHE.IDX | rsi_corto | 31 / 10 | D1: 21, H1: 10, H4: 10 | H7 |
| FRA.IDX | cambio_mes | 26 / 0 | D1: 6, H1: 10, H4: 10 | H6 |
| FRA.IDX | rsi_corto | 30 / 10 | D1: 20, H1: 10, H4: 10 | H7 |

Parejas con pruebas **solo de calibración**: 1: NZDUSD/rsi_corto (7).

Hay **15** parejas ya miradas de las 90 posibles (18 activos por 5 familias); **15** de ellas están en el universo de alguna hipótesis (de 46 parejas activo-familia dentro del universo: 10 activos por 3 familias y 8 por 2).

### Pareja activo-hipótesis ya mirada (dentro del universo)

| Hipótesis | Familia | Activos ya mirados (sel) | Con los mismos parámetros (sel / cal) |
|---|---|---|---|
| H1 Momento de 252 días | momento | (ninguno) | (ninguno) |
| H2 Momento de 63 días | momento | (ninguno) | (ninguno) |
| H3 Cruce EMA 50/200 | cruce_ema | EURUSD, XAUUSD | (ninguno) |
| H4 Ruptura 55/20 | ruptura | (ninguno) | (ninguno) |
| H5 Ruptura 20/10 | ruptura | (ninguno) | (ninguno) |
| H6 Cambio de mes en índices | cambio_mes | ES, NQ, GDAXI, EUS.IDX, CHE.IDX, FRA.IDX | (ninguno) |
| H7 RSI(2) con SMA(200) en índices | rsi_corto | ES, NQ, USA30.IDX, GDAXI, EUS.IDX, CHE.IDX, FRA.IDX | (ninguno) |

**Qué significa:** de las 5.332 pruebas que miran 2018 o después en los 18 activos, 4.891 (el 92 %) quedan sin familia, casi todas campañas quantlab de hora, sesión, racha, vela o mes concreto y la calibración de otras reglas; lo mirado por familia es una cota inferior. Las pruebas de la fase 17 (unas 38.100 entre EURUSD, GBPUSD, USDJPY, USDCHF, USDCAD, AUDUSD, NZDUSD y XAUUSD) acaban el 2018-01-01 y no cuentan: no miraron el tramo. Hay 15 parejas activo-familia ya miradas, todas dentro del universo de una hipótesis: H3 (cruce de medias) en EURUSD (13 de selección, todas en H1, con otras medias que 50/200) y en XAUUSD (1); H6 en ES, NQ, GDAXI, EUS.IDX, CHE.IDX y FRA.IDX (26 de selección cada uno, campañas quantlab de «primeros/últimos 5 días del mes»); H7 en ES, NQ, USA30.IDX, GDAXI, EUS.IDX, CHE.IDX y FRA.IDX (de 7 a 31 de selección, «RSI > 70» o «RSI < 30» sueltos, no RSI(2) con SMA(200)). Ninguna prueba tiene los mismos parámetros que una hipótesis, y H1, H2, H4 y H5 no tienen nada desde 2018 en ningún activo. NZDUSD tiene 7 pruebas de RSI solo de calibración. Queda por decidir si la regla de §4 se aplica tal cual: esas pruebas de índices son contrastes de condición (quantlab), no la regla publicada.

## 2. El coste frente al ATR en D1

Los 18 activos, mediana del coste de ida y vuelta entre mediana del ATR(14) en D1, solo con barras anteriores al corte. Unidades: pips en divisas, unidades de precio en oro e índices (1 dólar o 1 punto).

### Todo el tramo previo al corte

| Activo | Barras D1 | Diferencial mediano | Comisión mediana | Coste i/v | ATR14 mediano | **Coste / ATR** |
|---|---|---|---|---|---|---|
| EURUSD | 5319 | 0.00017 | 6e-05 | 2.300 pips | 99.250 pips | **0.0232** |
| GBPUSD | 5319 | 0.0004 | 6e-05 | 4.600 pips | 124.579 pips | **0.0369** |
| USDJPY | 5275 | 0.022 | 0.00652668 | 2.855 pips | 87.679 pips | **0.0326** |
| USDCHF | 4888 | 0.00039 | 5.94384e-05 | 4.496 pips | 89.575 pips | **0.0502** |
| USDCAD | 4835 | 0.00034 | 7.2624e-05 | 4.112 pips | 91.907 pips | **0.0447** |
| AUDUSD | 4831 | 0.00027 | 6e-05 | 3.300 pips | 80.357 pips | **0.0411** |
| NZDUSD | 4834 | 0.0005 | 6e-05 | 5.600 pips | 78.654 pips | **0.0712** |
| EURGBP | 4835 | 0.00035 | 3.83252e-05 | 3.903 pips | 56.486 pips | **0.0691** |
| EURJPY | 4835 | 0.036 | 0.00647496 | 4.212 pips | 111.643 pips | **0.0377** |
| XAUUSD | 5345 | 0.562 | 0.0628499 | 0.625 u. | 17.115 u. | **0.0365** |
| ES | 3080 | 0.539 | 0.129908 | 0.699 u. | 26.518 u. | **0.0264** |
| NQ | 3064 | 2.3855 | 0.324761 | 2.870 u. | 85.078 u. | **0.0337** |
| USA30.IDX | 2693 | 4.31 | 1.26697 | 5.376 u. | 290.517 u. | **0.0185** |
| GDAXI | 2619 | 6.541 | 0.616248 | 7.146 u. | 182.441 u. | **0.0392** |
| EUS.IDX | 2531 | 2.07 | 0.174823 | 2.249 u. | 51.413 u. | **0.0437** |
| CHE.IDX | 2961 | 4.06 | 0.450998 | 4.503 u. | 105.239 u. | **0.0428** |
| FRA.IDX | 3014 | 1.062 | 0.253107 | 1.333 u. | 69.649 u. | **0.0191** |
| GBR.IDX | 3008 | 3.993 | 0.345997 | 4.304 u. | 79.664 u. | **0.0540** |

### Últimos 3 años previos al corte

| Activo | Barras D1 | Diferencial mediano | Comisión mediana | Coste i/v | ATR14 mediano | **Coste / ATR** |
|---|---|---|---|---|---|---|
| EURUSD | 781 | 0.00032 | 6e-05 | 3.800 pips | 75.243 pips | **0.0505** |
| GBPUSD | 781 | 0.00056 | 6e-05 | 6.200 pips | 100.343 pips | **0.0618** |
| USDJPY | 780 | 0.045 | 0.00692835 | 5.224 pips | 77.146 pips | **0.0677** |
| USDCHF | 781 | 0.00052 | 5.57706e-05 | 5.737 pips | 56.050 pips | **0.1024** |
| USDCAD | 779 | 0.00047 | 7.8561e-05 | 5.490 pips | 78.721 pips | **0.0697** |
| AUDUSD | 780 | 0.00043 | 6e-05 | 4.900 pips | 61.854 pips | **0.0792** |
| NZDUSD | 779 | 0.00066 | 6e-05 | 7.200 pips | 60.057 pips | **0.1199** |
| EURGBP | 779 | 0.00065 | 4.57582e-05 | 6.962 pips | 52.750 pips | **0.1320** |
| EURJPY | 779 | 0.053 | 0.0065238 | 5.940 pips | 76.743 pips | **0.0774** |
| XAUUSD | 774 | 1.289 | 0.0917813 | 1.384 u. | 23.905 u. | **0.0579** |
| ES | 775 | 0.66 | 0.210402 | 0.871 u. | 60.430 u. | **0.0144** |
| NQ | 775 | 3.442 | 0.691137 | 4.108 u. | 266.109 u. | **0.0154** |
| USA30.IDX | 776 | 5.474 | 1.70546 | 7.170 u. | 418.772 u. | **0.0171** |
| GDAXI | 773 | 7.436 | 0.762883 | 8.169 u. | 208.176 u. | **0.0392** |
| EUS.IDX | 770 | 2.962 | 0.20852 | 3.163 u. | 57.261 u. | **0.0552** |
| CHE.IDX | 758 | 4.762 | 0.558942 | 5.311 u. | 129.596 u. | **0.0410** |
| FRA.IDX | 772 | 2.001 | 0.330842 | 2.327 u. | 94.204 u. | **0.0247** |
| GBR.IDX | 768 | 6.052 | 0.365581 | 6.433 u. | 89.323 u. | **0.0720** |

Conversión de la comisión por lote a la divisa de beneficio: EURUSD: ninguna (gana en USD); GBPUSD: ninguna (gana en USD); USDJPY: 1 / apertura propia; USDCHF: 1 / apertura propia; USDCAD: 1 / apertura propia; AUDUSD: ninguna (gana en USD); NZDUSD: ninguna (gana en USD); EURGBP: apertura D1 de GBPUSD; EURJPY: apertura D1 de USDJPY; XAUUSD: ninguna (gana en USD); ES: ninguna (gana en USD); NQ: ninguna (gana en USD); USA30.IDX: ninguna (gana en USD); GDAXI: no interviene (comisión porcentual); EUS.IDX: no interviene (comisión porcentual); CHE.IDX: no interviene (comisión porcentual); FRA.IDX: no interviene (comisión porcentual); GBR.IDX: no interviene (comisión porcentual).

**Qué significa:** en D1 el coste entre el ATR es de 0,019 a 0,071 con todo el tramo previo (divisas de 0,023 en EURUSD a 0,071 en NZDUSD; oro 0,037; índices de 0,018 en USA30.IDX a 0,054 en GBR.IDX), aproximadamente la mitad o menos que en H1 en la fase 17 (0,067 a 0,154 en los ocho activos de entonces). En los últimos 3 años previos al corte sube en divisas (0,051 en EURUSD a 0,132 en EURGBP; USDCHF 0,102 y NZDUSD 0,120) porque el ATR diario bajó más que el diferencial, y baja en ES, NQ y USA30.IDX (0,014 a 0,017). Los 18 tienen ficha y corte registrado; los ocho índices ya tienen corte (de 2023-10-28 a 2024-05-12), así que no hace falta fijarlo con `asegurar_corte`. El diferencial es el de la apertura del día del bróker (rollover), el que cobraría el motor. El filtro del plan (coste por debajo del 15 % de la ganancia bruta) es otra medida y se evalúa con las operaciones.

## 3. El inicio fiable de cada activo

| Activo | Dataset (id, base) | Datos del dataset | Inicio fiable | Corte del holdout | Años de descubrimiento (a 2018) | Años de confirmación (2018 al corte) |
|---|---|---|---|---|---|---|
| EURUSD | c6b78483425d139f (M1) | 2003-05-04 a 2026-10-29 | 2004-01-01 | 2023-10-21 | 14.00 | 5.80 |
| GBPUSD | ec23b405818c12bc (M1) | 2003-05-04 a 2026-10-29 | 2004-01-01 | 2023-10-21 | 14.00 | 5.80 |
| USDJPY | aeb492f6ab14fb4b (M1) | 2003-05-04 a 2026-10-29 | 2004-01-01 | 2023-08-22 | 14.00 | 5.64 |
| USDCHF | 1a10d96d04a7a491 (M1) | 2003-05-04 a 2026-11-08 | 2004-01-01 | 2022-02-25 | 14.00 | 4.15 |
| USDCAD | 5cc61c211e40425f (M1) | 2003-08-03 a 2026-11-08 | 2004-01-01 | 2022-03-15 | 14.00 | 4.20 |
| AUDUSD | ea825ca4ebff069b (M1) | 2003-08-03 a 2026-11-06 | 2008-01-01 | 2022-03-13 | 10.00 | 4.20 |
| NZDUSD | 1536b4d6c43e7eea (M1) | 2003-08-03 a 2026-11-08 | 2004-01-01 | 2022-03-15 | 14.00 | 4.20 |
| EURGBP | fa61053c0459cbca (M1) | 2003-08-03 a 2026-11-08 | 2004-01-01 | 2022-03-15 | 14.00 | 4.20 |
| EURJPY | 9052069e7f484bc7 (M1) | 2003-08-03 a 2026-11-08 | 2004-01-01 | 2022-03-15 | 14.00 | 4.20 |
| XAUUSD | 2389404e8cf598c6 (M1) | 2003-05-05 a 2026-10-29 | 2004-01-01 | 2024-01-04 | 14.00 | 6.01 |
| ES | ed4dda82b824f1fb (M1) | 2011-09-19 a 2026-10-29 | 2018-01-01 | 2024-01-04 | 0.00 | 6.01 |
| NQ | 3c17305c23e44ef9 (M1) | 2011-09-19 a 2026-10-29 | 2018-01-01 | 2024-01-04 | 0.00 | 6.01 |
| USA30.IDX | 4f101c9c6e7d1c9d (M1) | 2013-09-30 a 2026-11-12 | 2019-01-01 | 2024-03-29 | -1.00 | 6.24 |
| GDAXI | be9e6ab995bdc5cc (M1) | 2013-09-30 a 2026-10-29 | 2019-01-01 | 2024-01-04 | -1.00 | 6.01 |
| EUS.IDX | 397aa8c2ad552bb7 (M1) | 2014-06-02 a 2026-11-06 | 2015-01-01 | 2024-05-12 | 3.00 | 6.36 |
| CHE.IDX | b26c6558d3d388d1 (M1) | 2011-09-19 a 2026-11-06 | 2016-01-01 | 2023-10-28 | 2.00 | 5.82 |
| FRA.IDX | c5260a9883bc475d (M1) | 2011-09-19 a 2026-11-06 | 2014-01-01 | 2023-10-28 | 4.00 | 5.82 |
| GBR.IDX | c902c9de0a399919 (M1) | 2011-09-19 a 2026-11-12 | 2018-01-01 | 2023-11-02 | 0.00 | 5.83 |

Densidad anual de barras M15 frente a la mediana de los años completos:

- EURUSD: 2003 0.66, 2004 1.01, 2005 1.00, 2006 1.00, 2007 1.00, 2008 1.01, 2009 1.00, 2010 1.00, 2011 1.00, 2012 1.00, 2013 1.00, 2014 1.00, 2015 1.00, 2016 1.00, 2017 1.00, 2018 1.00, 2019 1.00, 2020 1.00, 2021 1.00, 2022 1.00
- GBPUSD: 2003 0.66, 2004 1.01, 2005 1.00, 2006 1.00, 2007 1.00, 2008 1.01, 2009 1.00, 2010 1.00, 2011 1.00, 2012 1.00, 2013 1.00, 2014 1.00, 2015 1.00, 2016 1.00, 2017 1.00, 2018 1.00, 2019 1.00, 2020 1.00, 2021 1.00, 2022 1.00
- USDJPY: 2003 0.66, 2004 1.01, 2005 1.00, 2006 1.00, 2007 1.00, 2008 1.01, 2009 1.00, 2010 1.00, 2011 1.00, 2012 1.00, 2013 1.00, 2014 1.00, 2015 1.00, 2016 1.00, 2017 1.00, 2018 1.00, 2019 1.00, 2020 1.00, 2021 1.00, 2022 1.00
- USDCHF: 2003 0.66, 2004 1.01, 2005 1.00, 2006 1.00, 2007 1.00, 2008 1.01, 2009 1.00, 2010 1.00, 2011 1.00, 2012 1.00, 2013 1.00, 2014 1.00, 2015 1.00, 2016 1.00, 2017 1.00, 2018 1.00, 2019 1.00, 2020 1.00, 2021 1.00
- USDCAD: 2003 0.41, 2004 1.00, 2005 1.00, 2006 1.00, 2007 1.00, 2008 1.01, 2009 1.00, 2010 1.00, 2011 1.00, 2012 1.00, 2013 1.00, 2014 1.00, 2015 1.00, 2016 1.00, 2017 1.00, 2018 1.00, 2019 1.00, 2020 1.00, 2021 1.00
- AUDUSD: 2003 0.41, 2004 1.01, 2005 1.00, 2006 1.00, 2007 0.94, 2008 0.97, 2009 0.97, 2010 0.99, 2011 1.00, 2012 1.00, 2013 1.00, 2014 1.00, 2015 1.00, 2016 1.00, 2017 1.00, 2018 1.00, 2019 1.00, 2020 1.00, 2021 1.00
- NZDUSD: 2003 0.41, 2004 1.00, 2005 1.00, 2006 1.00, 2007 1.00, 2008 1.01, 2009 1.00, 2010 1.00, 2011 1.00, 2012 1.00, 2013 1.00, 2014 1.00, 2015 1.00, 2016 1.00, 2017 1.00, 2018 1.00, 2019 1.00, 2020 1.00, 2021 1.00
- EURGBP: 2003 0.41, 2004 1.01, 2005 1.00, 2006 1.00, 2007 1.00, 2008 1.01, 2009 1.00, 2010 1.00, 2011 1.00, 2012 1.00, 2013 1.00, 2014 1.00, 2015 1.00, 2016 1.00, 2017 1.00, 2018 1.00, 2019 1.00, 2020 1.00, 2021 1.00
- EURJPY: 2003 0.41, 2004 1.01, 2005 1.00, 2006 1.00, 2007 1.00, 2008 1.01, 2009 1.00, 2010 1.00, 2011 1.00, 2012 1.00, 2013 1.00, 2014 1.00, 2015 1.00, 2016 1.00, 2017 1.00, 2018 1.00, 2019 1.00, 2020 1.00, 2021 1.00
- XAUUSD: 2003 0.62, 2004 1.01, 2005 1.04, 2006 1.05, 2007 1.05, 2008 1.05, 2009 1.05, 2010 1.05, 2011 1.04, 2012 1.04, 2013 1.00, 2014 0.99, 2015 1.00, 2016 1.00, 2017 0.99, 2018 1.00, 2019 1.00, 2020 1.00, 2021 1.00, 2022 1.00, 2023 0.99
- ES: 2011 0.01, 2012 0.35, 2013 0.73, 2014 1.02, 2015 0.79, 2016 0.70, 2017 0.69, 2018 0.98, 2019 1.09, 2020 1.09, 2021 1.09, 2022 1.09, 2023 1.08
- NQ: 2011 0.01, 2012 0.31, 2013 0.68, 2014 1.03, 2015 0.80, 2016 0.70, 2017 0.69, 2018 0.97, 2019 1.09, 2020 1.08, 2021 1.09, 2022 1.09, 2023 1.08
- USA30.IDX: 2013 0.19, 2014 0.98, 2015 0.76, 2016 0.66, 2017 0.65, 2018 0.92, 2019 1.03, 2020 1.03, 2021 1.03, 2022 1.03, 2023 1.02
- GDAXI: 2013 0.22, 2014 0.98, 2015 0.69, 2016 0.65, 2017 0.64, 2018 0.90, 2019 1.03, 2020 1.03, 2021 1.03, 2022 1.03, 2023 1.02
- EUS.IDX: 2014 0.58, 2015 1.00, 2016 1.01, 2017 1.00, 2018 1.00, 2019 0.99, 2020 1.01, 2021 1.02, 2022 1.01, 2023 1.00
- CHE.IDX: 2011 0.01, 2012 0.62, 2013 0.81, 2014 0.99, 2015 0.84, 2016 1.02, 2017 0.99, 2018 1.00, 2019 1.00, 2020 1.01, 2021 1.02, 2022 1.02
- FRA.IDX: 2011 0.01, 2012 0.61, 2013 0.83, 2014 0.99, 2015 1.00, 2016 1.01, 2017 1.00, 2018 0.99, 2019 1.00, 2020 1.00, 2021 1.01, 2022 1.01
- GBR.IDX: 2011 0.01, 2012 0.44, 2013 0.78, 2014 1.09, 2015 0.77, 2016 0.71, 2017 0.71, 2018 1.00, 2019 1.12, 2020 1.11, 2021 1.12, 2022 1.13

**Qué significa:** con el criterio mecánico de densidad (95 %), ocho divisas y el oro empiezan en 2004 (EURUSD, GBPUSD, USDJPY, USDCHF, USDCAD, NZDUSD, EURGBP, EURJPY y XAUUSD: 14 años de descubrimiento hasta 2018) y AUDUSD en 2008 (10 años). El oro sale en 2004, no 2006. En los índices el descubrimiento es mucho menor que los «unos 4 años» del plan: FRA.IDX 4 años (2014), EUS.IDX 3 (2015), CHE.IDX 2 (2016), ES, NQ y GBR.IDX 0 (empiezan en 2018) y USA30.IDX y GDAXI empiezan en 2019, después de la fecha de partición. La confirmación de 2018 al corte dura entre 4,15 y 4,2 años en USDCHF, USDCAD, AUDUSD, NZDUSD, EURGBP y EURJPY (cortes de 2022), 5,6 a 5,8 en EURUSD, GBPUSD, USDJPY y 5,8 a 6,4 en el oro y los índices.

## 4. Qué admite FXIFY

No consta en el repo qué instrumentos admite FXIFY. Se han leído `docs/fondeo/empresas/fxify.json`, `docs/fondeo/empresas/respuestas/2026-11-17.md` y las capturas de `docs/fondeo/empresas/capturas/` (el programa Two Phase, MT5, EA con revisión previa; el soporte pide indicar «pares» en la revisión del EA, pero no da una lista). Las demás referencias a FXIFY de `docs/fondeo/` (`lectura-f1a.md`, `empresas.md`) tratan de países, cobros y tamaños. La lista de «41 instrumentos (28 pares, oro, plata, 9 índices y energías, 2 cripto)» de `capturas/video-2026-11-17.md` es de **FundingPips**, no de FXIFY. Tampoco hay costes de FXIFY por instrumento. Ninguno de los 18 consta como admitido ni como no admitido: «no consta». No se ha entrado en ninguna web. Para cumplir el plan (comprobar el perfil de FXIFY antes del registro previo) hace falta que Adrián abra su lista de instrumentos o se la pida al soporte.

| Activo | Consta en el repo |
|---|---|
| EURUSD | no consta |
| GBPUSD | no consta |
| USDJPY | no consta |
| USDCHF | no consta |
| USDCAD | no consta |
| AUDUSD | no consta |
| NZDUSD | no consta |
| EURGBP | no consta |
| EURJPY | no consta |
| XAUUSD | no consta |
| ES | no consta |
| NQ | no consta |
| USA30.IDX | no consta |
| GDAXI | no consta |
| EUS.IDX | no consta |
| CHE.IDX | no consta |
| FRA.IDX | no consta |
| GBR.IDX | no consta |

## Lo que esto cambia para la fase 18

- H6 y H7 nacen casi todas «ya miradas»: según la regla de §4 (pruebas de selección desde 2018), 6 de los 8 índices lo están en H6 y 7 de 8 en H7; solo USA30.IDX y GBR.IDX quedarían limpios en H6 y solo GBR.IDX en H7. Con esa regla, P1-a de H6 y H7 se juzgaría con una cartera de uno o dos índices. Antes del registro previo hay que decidir si esas pruebas quantlab cuentan (no son la regla publicada).
- H1 a H5 están casi limpias: H1, H2, H4 y H5 no tienen pruebas desde 2018 en ningún activo; H3 solo está mirada en EURUSD y XAUUSD (quedan 8 de 10).
- El descubrimiento de los índices es más corto que lo escrito en el plan: 0 años en ES, NQ y GBR.IDX, 2 a 4 en CHE.IDX, EUS.IDX y FRA.IDX, y USA30.IDX y GDAXI empiezan en 2019. Con el criterio de densidad actual, la partición en 2018 no deja descubrimiento en la mayoría; hay que decidir otro corte o aflojar la densidad, y avisar en el informe.
- El coste en D1 es del orden de la mitad que en H1 (de 0,02 a 0,07 del ATR con todo el tramo), pero en los últimos 3 años sube en divisas (EURGBP 0,132, NZDUSD 0,120, USDCHF 0,102): el umbral del 15 % de la ganancia bruta puede ser exigente en esas.
- Duración de la confirmación: unos 4,2 años en seis divisas (cortes de 2022) y entre 5,6 y 6,4 en el resto; la tabla de potencia debe usar la duración de cada activo. AUDUSD empieza en 2008 y el oro en 2004 con el criterio mecánico (el registro previo debe fijar el inicio).
- Nada de lo leído en el repo dice qué instrumentos admite FXIFY: los 18 quedan «no consta» hasta que Adrián aporte la lista o la respuesta del soporte.

Resultados sobre datos pasados.
