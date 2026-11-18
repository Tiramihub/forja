# Los números de las fases 16 y 17 (sin medir ninguna estrategia)

Fecha de ejecución: 2026-11-17. Generado por `docs/objetivo-1m/referencia/numeros.py` (versión 2); datos en `numeros.json`.

Registro de pruebas leído en solo lectura, **hasta el id 170251** (170251 filas): el registro crece, así que el recuento es de ese id hacia atrás. Solo se consultan activo, temporalidad, `desde`, `hasta`, `tipo` y `cuenta_seleccion`; nunca `metricas_json` ni resultados. Del almacén solo se leen barras anteriores al corte del holdout de cada activo.

## Criterios

- **Número 1:** una prueba cuenta para una fecha candidata si su intervalo [`desde`, `hasta`] se solapa con [candidata, corte del holdout), sea cual sea su tramo (incluidos los de tramo completo). Cuenta para el activo en cualquier temporalidad; se da el desglose por temporalidad y por `tipo`. Sel = `cuenta_seleccion=1`; cal = calibración (`0`). Las pruebas sin `desde` o `hasta` se cuentan aparte («sin fechas»). Candidatas: 2015-01-01, 2018-01-01, 2020-01-01 y corte menos dos años.
- **Número 2:** dataset = el que usaría `forja backtest` por defecto (el más reciente que contiene el símbolo, `elegir_dataset`). Criterio de «datos completos» (mecánico, sin mirar precios): densidad anual = barras M15 distintas del año natural; referencia = mediana de los años naturales completos (estrictamente entre el primero con datos y el del corte); la primera fecha completa es el 1 de enero del primer año desde el que **todos** los años hasta el anterior al del corte llegan al 95% de la referencia. Años = (corte − esa fecha) / 365,25. Confirmación supuesta en la tabla de potencia: 7.6.
- **Número 3:** por barra, coste de ida y vuelta = diferencial (`ask_open − open`, o el `spread` en puntos si no hay ask) + comisión de la ficha calculada con `coste_operacion` del motor (un lote, en unidades de precio). Se divide la **mediana** del coste entre la **mediana** del ATR de 14 (media simple del rango verdadero, como MT5) de la misma temporalidad. Barras M15 y H1 remuestreadas de M1 con el calendario de la ficha, solo las que terminan antes del corte. No incluye swap. Pips solo en divisas (pip = 10 puntos de la ficha); en oro e índices, unidades de precio (1 dólar / 1 punto de índice).

## Número 1. Lo ya mirado (pruebas que evaluaron días posteriores a la fecha candidata)

Formato: `sel / cal`. «Total» suma todas las temporalidades del activo.

### EURUSD

Corte del holdout: 2023-10-21T14:42:00Z. Pruebas del activo en el registro: 5948; sin fechas: 0 sel / 0 cal; fechas ilegibles: 0.

| Candidata | Total | D1 | H1 | H4 | M15 | M5 |
|---|---|---|---|---|---|---|
| 2015-01-01 | 2652 / 3296 | 122 / 0 | 377 / 42 | 263 / 14 | 945 / 1620 | 945 / 1620 |
| 2018-01-01 | 18 / 56 | 0 / 0 | 17 / 42 | 1 / 14 | 0 / 0 | 0 / 0 |
| 2020-01-01 | 18 / 56 | 0 / 0 | 17 / 42 | 1 / 14 | 0 / 0 | 0 / 0 |
| 2021-10-21 | 18 / 56 | 0 / 0 | 17 / 42 | 1 / 14 | 0 / 0 | 0 / 0 |

Desglose por `tipo` (sel / cal) para cada candidata:

| Candidata | azar | backtest | propfirm | quantlab |
|---|---|---|---|---|
| 2015-01-01 | 0 / 4 | 10 / 6 | 8 / 0 | 2634 / 3286 |
| 2018-01-01 | 0 / 4 | 10 / 6 | 8 / 0 | 0 / 46 |
| 2020-01-01 | 0 / 4 | 10 / 6 | 8 / 0 | 0 / 46 |
| 2021-10-21 | 0 / 4 | 10 / 6 | 8 / 0 | 0 / 46 |

### GBPUSD

Corte del holdout: 2023-10-21T14:42:00Z. Pruebas del activo en el registro: 5929; sin fechas: 0 sel / 0 cal; fechas ilegibles: 0.

| Candidata | Total | D1 | H1 | H4 | M15 | M5 |
|---|---|---|---|---|---|---|
| 2015-01-01 | 2634 / 3295 | 122 / 1 | 360 / 41 | 262 / 13 | 945 / 1620 | 945 / 1620 |
| 2018-01-01 | 0 / 55 | 0 / 1 | 0 / 41 | 0 / 13 | 0 / 0 | 0 / 0 |
| 2020-01-01 | 0 / 55 | 0 / 1 | 0 / 41 | 0 / 13 | 0 / 0 | 0 / 0 |
| 2021-10-21 | 0 / 55 | 0 / 1 | 0 / 41 | 0 / 13 | 0 / 0 | 0 / 0 |

Desglose por `tipo` (sel / cal) para cada candidata:

| Candidata | quantlab |
|---|---|
| 2015-01-01 | 2634 / 3295 |
| 2018-01-01 | 0 / 55 |
| 2020-01-01 | 0 / 55 |
| 2021-10-21 | 0 / 55 |

### USDJPY

Corte del holdout: 2023-08-22T19:12:00Z. Pruebas del activo en el registro: 5889; sin fechas: 0 sel / 0 cal; fechas ilegibles: 0.

| Candidata | Total | D1 | H1 | H4 | M15 | M5 |
|---|---|---|---|---|---|---|
| 2015-01-01 | 2641 / 3248 | 122 / 0 | 365 / 42 | 266 / 6 | 943 / 1580 | 945 / 1620 |
| 2018-01-01 | 6 / 48 | 0 / 0 | 5 / 42 | 1 / 6 | 0 / 0 | 0 / 0 |
| 2020-01-01 | 6 / 48 | 0 / 0 | 5 / 42 | 1 / 6 | 0 / 0 | 0 / 0 |
| 2021-08-22 | 6 / 48 | 0 / 0 | 5 / 42 | 1 / 6 | 0 / 0 | 0 / 0 |

Desglose por `tipo` (sel / cal) para cada candidata:

| Candidata | azar | backtest | quantlab |
|---|---|---|---|
| 2015-01-01 | 0 / 6 | 6 / 6 | 2635 / 3236 |
| 2018-01-01 | 0 / 6 | 6 / 6 | 0 / 36 |
| 2020-01-01 | 0 / 6 | 6 / 6 | 0 / 36 |
| 2021-08-22 | 0 / 6 | 6 / 6 | 0 / 36 |

### USDCHF

Corte del holdout: 2022-02-25T04:11:12Z. Pruebas del activo en el registro: 5893; sin fechas: 0 sel / 0 cal; fechas ilegibles: 0.

| Candidata | Total | D1 | H1 | H4 | M15 | M5 |
|---|---|---|---|---|---|---|
| 2015-01-01 | 0 / 61 | 0 / 0 | 0 / 36 | 0 / 25 | 0 / 0 | 0 / 0 |
| 2018-01-01 | 0 / 61 | 0 / 0 | 0 / 36 | 0 / 25 | 0 / 0 | 0 / 0 |
| 2020-01-01 | 0 / 61 | 0 / 0 | 0 / 36 | 0 / 25 | 0 / 0 | 0 / 0 |
| 2020-02-25 | 0 / 61 | 0 / 0 | 0 / 36 | 0 / 25 | 0 / 0 | 0 / 0 |

Desglose por `tipo` (sel / cal) para cada candidata:

| Candidata | quantlab |
|---|---|
| 2015-01-01 | 0 / 61 |
| 2018-01-01 | 0 / 61 |
| 2020-01-01 | 0 / 61 |
| 2020-02-25 | 0 / 61 |

### USDCAD

Corte del holdout: 2022-03-15T08:59:12Z. Pruebas del activo en el registro: 5750; sin fechas: 0 sel / 0 cal; fechas ilegibles: 0.

| Candidata | Total | D1 | H1 | H4 | M15 | M5 |
|---|---|---|---|---|---|---|
| 2015-01-01 | 0 / 54 | 0 / 0 | 0 / 37 | 0 / 17 | 0 / 0 | 0 / 0 |
| 2018-01-01 | 0 / 54 | 0 / 0 | 0 / 37 | 0 / 17 | 0 / 0 | 0 / 0 |
| 2020-01-01 | 0 / 54 | 0 / 0 | 0 / 37 | 0 / 17 | 0 / 0 | 0 / 0 |
| 2020-03-15 | 0 / 54 | 0 / 0 | 0 / 37 | 0 / 17 | 0 / 0 | 0 / 0 |

Desglose por `tipo` (sel / cal) para cada candidata:

| Candidata | quantlab |
|---|---|
| 2015-01-01 | 0 / 54 |
| 2018-01-01 | 0 / 54 |
| 2020-01-01 | 0 / 54 |
| 2020-03-15 | 0 / 54 |

### AUDUSD

Corte del holdout: 2022-03-13T16:59:12Z. Pruebas del activo en el registro: 5627; sin fechas: 0 sel / 0 cal; fechas ilegibles: 0.

| Candidata | Total | D1 | H1 | H4 | M15 | M5 |
|---|---|---|---|---|---|---|
| 2015-01-01 | 0 / 24 | 0 / 0 | 0 / 20 | 0 / 4 | 0 / 0 | 0 / 0 |
| 2018-01-01 | 0 / 24 | 0 / 0 | 0 / 20 | 0 / 4 | 0 / 0 | 0 / 0 |
| 2020-01-01 | 0 / 24 | 0 / 0 | 0 / 20 | 0 / 4 | 0 / 0 | 0 / 0 |
| 2020-03-13 | 0 / 24 | 0 / 0 | 0 / 20 | 0 / 4 | 0 / 0 | 0 / 0 |

Desglose por `tipo` (sel / cal) para cada candidata:

| Candidata | quantlab |
|---|---|
| 2015-01-01 | 0 / 24 |
| 2018-01-01 | 0 / 24 |
| 2020-01-01 | 0 / 24 |
| 2020-03-13 | 0 / 24 |

### NZDUSD

Corte del holdout: 2022-03-15T08:59:12Z. Pruebas del activo en el registro: 5715; sin fechas: 0 sel / 0 cal; fechas ilegibles: 0.

| Candidata | Total | D1 | H1 | H4 | M15 | M5 |
|---|---|---|---|---|---|---|
| 2015-01-01 | 0 / 68 | 0 / 0 | 0 / 51 | 0 / 13 | 0 / 0 | 0 / 4 |
| 2018-01-01 | 0 / 68 | 0 / 0 | 0 / 51 | 0 / 13 | 0 / 0 | 0 / 4 |
| 2020-01-01 | 0 / 68 | 0 / 0 | 0 / 51 | 0 / 13 | 0 / 0 | 0 / 4 |
| 2020-03-15 | 0 / 68 | 0 / 0 | 0 / 51 | 0 / 13 | 0 / 0 | 0 / 4 |

Desglose por `tipo` (sel / cal) para cada candidata:

| Candidata | quantlab |
|---|---|
| 2015-01-01 | 0 / 68 |
| 2018-01-01 | 0 / 68 |
| 2020-01-01 | 0 / 68 |
| 2020-03-15 | 0 / 68 |

### XAUUSD

Corte del holdout: 2024-01-04T04:36:00Z. Pruebas del activo en el registro: 5913; sin fechas: 0 sel / 0 cal; fechas ilegibles: 0.

| Candidata | Total | D1 | H1 | H4 | M15 | M5 |
|---|---|---|---|---|---|---|
| 2015-01-01 | 2675 / 3238 | 121 / 0 | 366 / 17 | 263 / 7 | 977 / 1592 | 948 / 1622 |
| 2018-01-01 | 44 / 58 | 0 / 0 | 6 / 17 | 0 / 7 | 35 / 32 | 3 / 2 |
| 2020-01-01 | 14 / 58 | 0 / 0 | 6 / 17 | 0 / 7 | 5 / 32 | 3 / 2 |
| 2022-01-04 | 14 / 58 | 0 / 0 | 6 / 17 | 0 / 7 | 5 / 32 | 3 / 2 |

Desglose por `tipo` (sel / cal) para cada candidata:

| Candidata | backtest | optimizacion | quantlab |
|---|---|---|---|
| 2015-01-01 | 13 / 34 | 30 / 0 | 2632 / 3204 |
| 2018-01-01 | 13 / 34 | 30 / 0 | 1 / 24 |
| 2020-01-01 | 13 / 34 | 0 / 0 | 1 / 24 |
| 2022-01-04 | 13 / 34 | 0 / 0 | 1 / 24 |

### ES

Corte del holdout: 2024-01-04T01:08:48Z. Pruebas del activo en el registro: 844; sin fechas: 0 sel / 0 cal; fechas ilegibles: 0.

| Candidata | Total | D1 | H1 | H4 | M15 | M5 |
|---|---|---|---|---|---|---|
| 2015-01-01 | 775 / 69 | 121 / 24 | 355 / 0 | 255 / 0 | 3 / 4 | 41 / 41 |
| 2018-01-01 | 775 / 69 | 121 / 24 | 355 / 0 | 255 / 0 | 3 / 4 | 41 / 41 |
| 2020-01-01 | 61 / 69 | 17 / 24 | 0 / 0 | 0 / 0 | 3 / 4 | 41 / 41 |
| 2022-01-04 | 13 / 69 | 5 / 24 | 0 / 0 | 0 / 0 | 3 / 4 | 5 / 41 |

Desglose por `tipo` (sel / cal) para cada candidata:

| Candidata | azar | backtest | optimizacion | quantlab |
|---|---|---|---|---|
| 2015-01-01 | 0 / 8 | 13 / 61 | 48 / 0 | 714 / 0 |
| 2018-01-01 | 0 / 8 | 13 / 61 | 48 / 0 | 714 / 0 |
| 2020-01-01 | 0 / 8 | 13 / 61 | 48 / 0 | 0 / 0 |
| 2022-01-04 | 0 / 8 | 13 / 61 | 0 / 0 | 0 / 0 |

### NQ

Corte del holdout: 2024-01-04T01:08:48Z. Pruebas del activo en el registro: 834; sin fechas: 0 sel / 0 cal; fechas ilegibles: 0.

| Candidata | Total | D1 | H1 | H4 | M15 | M5 |
|---|---|---|---|---|---|---|
| 2015-01-01 | 771 / 63 | 116 / 20 | 355 / 0 | 258 / 0 | 3 / 4 | 39 / 39 |
| 2018-01-01 | 771 / 63 | 116 / 20 | 355 / 0 | 258 / 0 | 3 / 4 | 39 / 39 |
| 2020-01-01 | 56 / 63 | 14 / 20 | 0 / 0 | 0 / 0 | 3 / 4 | 39 / 39 |
| 2022-01-04 | 8 / 63 | 2 / 20 | 0 / 0 | 0 / 0 | 3 / 4 | 3 / 39 |

Desglose por `tipo` (sel / cal) para cada candidata:

| Candidata | azar | backtest | optimizacion | quantlab |
|---|---|---|---|---|
| 2015-01-01 | 0 / 6 | 8 / 57 | 48 / 0 | 715 / 0 |
| 2018-01-01 | 0 / 6 | 8 / 57 | 48 / 0 | 715 / 0 |
| 2020-01-01 | 0 / 6 | 8 / 57 | 48 / 0 | 0 / 0 |
| 2022-01-04 | 0 / 6 | 8 / 57 | 0 / 0 | 0 / 0 |

### USA30.IDX

Corte del holdout: 2024-03-29T17:06:00Z. Pruebas del activo en el registro: 117; sin fechas: 0 sel / 0 cal; fechas ilegibles: 0.

| Candidata | Total | D1 | M15 | M5 |
|---|---|---|---|---|
| 2015-01-01 | 54 / 63 | 14 / 20 | 3 / 4 | 37 / 39 |
| 2018-01-01 | 54 / 63 | 14 / 20 | 3 / 4 | 37 / 39 |
| 2020-01-01 | 54 / 63 | 14 / 20 | 3 / 4 | 37 / 39 |
| 2022-03-29 | 6 / 63 | 2 / 20 | 3 / 4 | 1 / 39 |

Desglose por `tipo` (sel / cal) para cada candidata:

| Candidata | azar | backtest | optimizacion |
|---|---|---|---|
| 2015-01-01 | 0 / 6 | 6 / 57 | 48 / 0 |
| 2018-01-01 | 0 / 6 | 6 / 57 | 48 / 0 |
| 2020-01-01 | 0 / 6 | 6 / 57 | 48 / 0 |
| 2022-03-29 | 0 / 6 | 6 / 57 | 0 / 0 |

**Qué significa:** en divisas (EURUSD, USDJPY, GBPUSD) lo ya mirado termina casi todo en agosto de 2015 (las campañas quantlab, unas 2.650 pruebas de selección por activo); de 2018 al corte solo quedan 18, 6 y 0 pruebas de selección (todas en H1), así que ahí hay unos 5,5 años (2018 a finales de 2023) casi sin mirar, pero 2015-2018 está gastado. En oro hay 44 pruebas de selección desde 2018 y 14 desde 2020. En índices (ES, NQ) la fecha de 2018 no sirve (unas 775 de selección, H1 y H4 hasta 2019-02): desde 2020 quedan 61 y 56 y desde 2022, 13 y 8; en USA30.IDX, 54 desde 2020 y 6 desde 2022. Para la fase 17, el tramo limpio empieza en 2018 para divisas, en 2020 para oro e índices (con unas 14 a 61 pruebas de selección que descontar por activo), y en 2022 si se quiere casi sin descontar. El solape es una cota superior: una prueba de tramo completo cuenta aunque no usara todo ese tramo.

## Número 2. Cuántos datos hay

| Activo | Dataset por defecto (id, base) | Datos del dataset | Primera fecha completa | Corte del holdout | Años hasta el corte | Frente a 7,6 |
|---|---|---|---|---|---|---|
| EURUSD | c6b78483425d139f (M1) | 2003-05-04 a 2026-10-29 | 2004-01-01 | 2023-10-21 | 19.80 | 12.20 |
| GBPUSD | ec23b405818c12bc (M1) | 2003-05-04 a 2026-10-29 | 2004-01-01 | 2023-10-21 | 19.80 | 12.20 |
| USDJPY | aeb492f6ab14fb4b (M1) | 2003-05-04 a 2026-10-29 | 2004-01-01 | 2023-08-22 | 19.64 | 12.04 |
| USDCHF | 1a10d96d04a7a491 (M1) | 2003-05-04 a 2026-11-08 | 2004-01-01 | 2022-02-25 | 18.15 | 10.55 |
| USDCAD | 5cc61c211e40425f (M1) | 2003-08-03 a 2026-11-08 | 2004-01-01 | 2022-03-15 | 18.20 | 10.60 |
| AUDUSD | ea825ca4ebff069b (M1) | 2003-08-03 a 2026-11-06 | 2008-01-01 | 2022-03-13 | 14.20 | 6.60 |
| NZDUSD | 1536b4d6c43e7eea (M1) | 2003-08-03 a 2026-11-08 | 2004-01-01 | 2022-03-15 | 18.20 | 10.60 |
| XAUUSD | 2389404e8cf598c6 (M1) | 2003-05-05 a 2026-10-29 | 2004-01-01 | 2024-01-04 | 20.01 | 12.41 |
| ES | ed4dda82b824f1fb (M1) | 2011-09-19 a 2026-10-29 | 2018-01-01 | 2024-01-04 | 6.01 | -1.59 |
| NQ | 3c17305c23e44ef9 (M1) | 2011-09-19 a 2026-10-29 | 2018-01-01 | 2024-01-04 | 6.01 | -1.59 |
| USA30.IDX | 4f101c9c6e7d1c9d (M1) | 2013-09-30 a 2026-11-12 | 2019-01-01 | 2024-03-29 | 5.24 | -2.36 |

Densidad anual de barras M15 frente a la mediana de los años completos (los años por debajo de 95% marcan el inicio de los datos completos):

- EURUSD: 2003 0.66, 2004 1.01, 2005 1.00, 2006 1.00, 2007 1.00, 2008 1.01, 2009 1.00, 2010 1.00, 2011 1.00, 2012 1.00, 2013 1.00, 2014 1.00, 2015 1.00, 2016 1.00, 2017 1.00, 2018 1.00, 2019 1.00, 2020 1.00, 2021 1.00, 2022 1.00
- GBPUSD: 2003 0.66, 2004 1.01, 2005 1.00, 2006 1.00, 2007 1.00, 2008 1.01, 2009 1.00, 2010 1.00, 2011 1.00, 2012 1.00, 2013 1.00, 2014 1.00, 2015 1.00, 2016 1.00, 2017 1.00, 2018 1.00, 2019 1.00, 2020 1.00, 2021 1.00, 2022 1.00
- USDJPY: 2003 0.66, 2004 1.01, 2005 1.00, 2006 1.00, 2007 1.00, 2008 1.01, 2009 1.00, 2010 1.00, 2011 1.00, 2012 1.00, 2013 1.00, 2014 1.00, 2015 1.00, 2016 1.00, 2017 1.00, 2018 1.00, 2019 1.00, 2020 1.00, 2021 1.00, 2022 1.00
- USDCHF: 2003 0.66, 2004 1.01, 2005 1.00, 2006 1.00, 2007 1.00, 2008 1.01, 2009 1.00, 2010 1.00, 2011 1.00, 2012 1.00, 2013 1.00, 2014 1.00, 2015 1.00, 2016 1.00, 2017 1.00, 2018 1.00, 2019 1.00, 2020 1.00, 2021 1.00
- USDCAD: 2003 0.41, 2004 1.00, 2005 1.00, 2006 1.00, 2007 1.00, 2008 1.01, 2009 1.00, 2010 1.00, 2011 1.00, 2012 1.00, 2013 1.00, 2014 1.00, 2015 1.00, 2016 1.00, 2017 1.00, 2018 1.00, 2019 1.00, 2020 1.00, 2021 1.00
- AUDUSD: 2003 0.41, 2004 1.01, 2005 1.00, 2006 1.00, 2007 0.94, 2008 0.97, 2009 0.97, 2010 0.99, 2011 1.00, 2012 1.00, 2013 1.00, 2014 1.00, 2015 1.00, 2016 1.00, 2017 1.00, 2018 1.00, 2019 1.00, 2020 1.00, 2021 1.00
- NZDUSD: 2003 0.41, 2004 1.00, 2005 1.00, 2006 1.00, 2007 1.00, 2008 1.01, 2009 1.00, 2010 1.00, 2011 1.00, 2012 1.00, 2013 1.00, 2014 1.00, 2015 1.00, 2016 1.00, 2017 1.00, 2018 1.00, 2019 1.00, 2020 1.00, 2021 1.00
- XAUUSD: 2003 0.62, 2004 1.01, 2005 1.04, 2006 1.05, 2007 1.05, 2008 1.05, 2009 1.05, 2010 1.05, 2011 1.04, 2012 1.04, 2013 1.00, 2014 0.99, 2015 1.00, 2016 1.00, 2017 0.99, 2018 1.00, 2019 1.00, 2020 1.00, 2021 1.00, 2022 1.00, 2023 0.99
- ES: 2011 0.01, 2012 0.35, 2013 0.73, 2014 1.02, 2015 0.79, 2016 0.70, 2017 0.69, 2018 0.98, 2019 1.09, 2020 1.09, 2021 1.09, 2022 1.09, 2023 1.08
- NQ: 2011 0.01, 2012 0.31, 2013 0.68, 2014 1.03, 2015 0.80, 2016 0.70, 2017 0.69, 2018 0.97, 2019 1.09, 2020 1.08, 2021 1.09, 2022 1.09, 2023 1.08
- USA30.IDX: 2013 0.19, 2014 0.98, 2015 0.76, 2016 0.66, 2017 0.65, 2018 0.92, 2019 1.03, 2020 1.03, 2021 1.03, 2022 1.03, 2023 1.02

**Qué significa:** no faltan datos en divisas ni en oro (casi 20 años completos desde 2004 hasta el corte, muy por encima de los 7,6 supuestos): el límite ahí es lo ya mirado, no los datos. En índices sí faltan: los años 2012-2017 tienen entre el 20 % y el 80 % de la densidad normal, así que los datos completos empiezan en 2018 (ES, NQ: 6,0 años) y 2019 (USA30.IDX: 5,2 años), entre 1,6 y 2,4 años menos que la tabla de potencia. Con esa confirmación más corta, el Sharpe real visible sube en torno a un 12 % (ES, NQ) y un 20 % (USA30.IDX) sobre lo que dice la tabla (proporcional a la raíz de 7,6 entre los años disponibles), y el tramo de 2018 en adelante coincide con la zona de lo ya mirado.

## Número 3. Lo que cuesta operar

Coste = mediana del (diferencial + comisión de la ficha) de ida y vuelta; ATR = mediana del ATR de 14. Columna «Comisión de la empresa (F1)» vacía hasta que esté verificada.

### Todo el tramo previo al corte

| Activo | TF | Barras | Diferencial mediano | Comisión mediana | Coste i/v (precio) | Coste i/v (unidad) | ATR14 mediano (precio) | ATR14 (unidad) | Coste / ATR | Comisión de la empresa (F1) |
|---|---|---|---|---|---|---|---|---|---|---|
| EURUSD | M15 | 511237 | 5e-05 | 6e-05 | 0.00011 | 1.100 pips | 0.000895 | 8.950 pips | **0.123** | |
| EURUSD | H1 | 127815 | 6e-05 | 6e-05 | 0.00012 | 1.200 pips | 0.00179143 | 17.914 pips | **0.067** | |
| GBPUSD | M15 | 511218 | 0.00012 | 6e-05 | 0.00018 | 1.800 pips | 0.00106786 | 10.679 pips | **0.169** | |
| GBPUSD | H1 | 127811 | 0.00012 | 6e-05 | 0.00018 | 1.800 pips | 0.00223857 | 22.386 pips | **0.080** | |
| USDJPY | M15 | 507091 | 0.007 | 0.00652932 | 0.0135994 | 1.360 pips | 0.0789286 | 7.893 pips | **0.172** | |
| USDJPY | H1 | 126777 | 0.007 | 0.00652908 | 0.0136627 | 1.366 pips | 0.163357 | 16.336 pips | **0.084** | |
| USDCHF | M15 | 469746 | 0.00014 | 5.94624e-05 | 0.000195454 | 1.955 pips | 0.000771429 | 7.714 pips | **0.253** | |
| USDCHF | H1 | 117449 | 0.00014 | 5.94624e-05 | 0.000191519 | 1.915 pips | 0.00158643 | 15.864 pips | **0.121** | |
| USDCAD | M15 | 464723 | 0.00014 | 7.26828e-05 | 0.000209969 | 2.100 pips | 0.000809286 | 8.093 pips | **0.259** | |
| USDCAD | H1 | 116198 | 0.00014 | 7.26843e-05 | 0.000211532 | 2.115 pips | 0.00170786 | 17.079 pips | **0.124** | |
| AUDUSD | M15 | 461026 | 0.00012 | 6e-05 | 0.00018 | 1.800 pips | 0.000868571 | 8.686 pips | **0.207** | |
| AUDUSD | H1 | 115346 | 0.00012 | 6e-05 | 0.00018 | 1.800 pips | 0.00169714 | 16.971 pips | **0.106** | |
| NZDUSD | M15 | 464565 | 0.00018 | 6e-05 | 0.00024 | 2.400 pips | 0.000782857 | 7.829 pips | **0.307** | |
| NZDUSD | H1 | 116167 | 0.00018 | 6e-05 | 0.00024 | 2.400 pips | 0.00156286 | 15.629 pips | **0.154** | |
| XAUUSD | M15 | 496609 | 0.366 | 0.062776 | 0.430329 | 0.430 u. | 1.40807 | 1.408 u. | **0.306** | |
| XAUUSD | H1 | 124767 | 0.37 | 0.0627265 | 0.432948 | 0.433 u. | 2.99507 | 2.995 u. | **0.145** | |
| ES | M15 | 224976 | 0.481 | 0.140383 | 0.643543 | 0.644 u. | 2.77243 | 2.772 u. | **0.232** | |
| ES | H1 | 58973 | 0.474 | 0.139733 | 0.638685 | 0.639 u. | 5.82929 | 5.829 u. | **0.110** | |
| NQ | M15 | 223195 | 2.204 | 0.369158 | 2.39256 | 2.393 u. | 9.20971 | 9.210 u. | **0.260** | |
| NQ | H1 | 58335 | 2.183 | 0.367178 | 2.37303 | 2.373 u. | 19.9859 | 19.986 u. | **0.119** | |
| USA30.IDX | M15 | 212069 | 3.284 | 1.3049 | 4.65325 | 4.653 u. | 24.7171 | 24.717 u. | **0.188** | |
| USA30.IDX | H1 | 54984 | 3.2 | 1.30393 | 4.55834 | 4.558 u. | 53.4039 | 53.404 u. | **0.085** | |

### Últimos 3 años previos al corte

| Activo | TF | Barras | Diferencial mediano | Comisión mediana | Coste i/v (precio) | Coste i/v (unidad) | ATR14 mediano (precio) | ATR14 (unidad) | Coste / ATR | Comisión de la empresa (F1) |
|---|---|---|---|---|---|---|---|---|---|---|
| EURUSD | M15 | 74943 | 3e-05 | 6e-05 | 9e-05 | 0.900 pips | 0.000636429 | 6.364 pips | **0.141** | |
| EURUSD | H1 | 18736 | 3e-05 | 6e-05 | 9e-05 | 0.900 pips | 0.00136357 | 13.636 pips | **0.066** | |
| GBPUSD | M15 | 74936 | 9e-05 | 6e-05 | 0.00015 | 1.500 pips | 0.000890714 | 8.907 pips | **0.168** | |
| GBPUSD | H1 | 18734 | 9e-05 | 6e-05 | 0.00015 | 1.500 pips | 0.00188357 | 18.836 pips | **0.080** | |
| USDJPY | M15 | 74910 | 0.005 | 0.00693252 | 0.0120809 | 1.208 pips | 0.0703571 | 7.036 pips | **0.172** | |
| USDJPY | H1 | 18728 | 0.005 | 0.0069327 | 0.0121795 | 1.218 pips | 0.148857 | 14.886 pips | **0.082** | |
| USDCHF | M15 | 74942 | 0.0001 | 5.57898e-05 | 0.000153334 | 1.533 pips | 0.000475714 | 4.757 pips | **0.322** | |
| USDCHF | H1 | 18739 | 0.0001 | 5.57904e-05 | 0.000153426 | 1.534 pips | 0.00102571 | 10.257 pips | **0.150** | |
| USDCAD | M15 | 74762 | 0.00011 | 7.85742e-05 | 0.000190429 | 1.904 pips | 0.000661429 | 6.614 pips | **0.288** | |
| USDCAD | H1 | 18691 | 0.00011 | 7.8576e-05 | 0.000190546 | 1.905 pips | 0.00142071 | 14.207 pips | **0.134** | |
| AUDUSD | M15 | 74779 | 0.0001 | 6e-05 | 0.00016 | 1.600 pips | 0.000530714 | 5.307 pips | **0.301** | |
| AUDUSD | H1 | 18696 | 0.0001 | 6e-05 | 0.00016 | 1.600 pips | 0.00112429 | 11.243 pips | **0.142** | |
| NZDUSD | M15 | 74760 | 0.00011 | 6e-05 | 0.00017 | 1.700 pips | 0.000515714 | 5.157 pips | **0.330** | |
| NZDUSD | H1 | 18691 | 0.00011 | 6e-05 | 0.00017 | 1.700 pips | 0.00110714 | 11.071 pips | **0.154** | |
| XAUUSD | M15 | 71003 | 0.347 | 0.0917768 | 0.439542 | 0.440 u. | 1.90779 | 1.908 u. | **0.230** | |
| XAUUSD | H1 | 17757 | 0.35 | 0.0917749 | 0.443128 | 0.443 u. | 4.24729 | 4.247 u. | **0.104** | |
| ES | M15 | 68698 | 0.517 | 0.210462 | 0.726506 | 0.727 u. | 4.65879 | 4.659 u. | **0.156** | |
| ES | H1 | 17743 | 0.517 | 0.210462 | 0.726525 | 0.727 u. | 10.1361 | 10.136 u. | **0.072** | |
| NQ | M15 | 68700 | 3.224 | 0.690756 | 3.89523 | 3.895 u. | 20.2124 | 20.212 u. | **0.193** | |
| NQ | H1 | 17744 | 3.194 | 0.690807 | 3.86932 | 3.869 u. | 45.4096 | 45.410 u. | **0.085** | |
| USA30.IDX | M15 | 68714 | 3.962 | 1.7061 | 5.66098 | 5.661 u. | 33.9266 | 33.927 u. | **0.167** | |
| USA30.IDX | H1 | 17748 | 3.962 | 1.70603 | 5.64337 | 5.643 u. | 73.0386 | 73.039 u. | **0.077** | |

**Qué significa:** operar en H1 cuesta aproximadamente la mitad que en M15 respecto al movimiento en todos los activos (coste entre ATR de 0,03 a 0,15 en H1 frente a 0,07 a 0,31 en M15). Los más baratos son EURUSD y GBPUSD (USDJPY ya con la comisión de 6 USD que corrige ADR-0064: 0,084 en H1 y 0,172 en M15, no los 0,043 y 0,089 de la versión 1); los más caros son el oro en M15 (0,31 en todo el tramo, 0,23 en los últimos 3 años) y el NQ en M15 (0,26 y 0,19). Los índices y el oro se abarataron frente a su movimiento en los últimos 3 años porque el ATR creció más que el coste, mientras que EURUSD en M15 se encareció (0,123 a 0,141) porque el ATR bajó. Para la fase 17: M15 solo en divisas con stops de varios ATR, y H1 como temporalidad por defecto en oro e índices; las comisiones de ES, NQ y USA30.IDX (0,005 % heredado del oro) y la de las divisas son provisionales hasta que esté verificada la de la empresa (F1). (Texto de la versión 1, 7 activos; los cuatro pares añadidos en la versión 2 y el antes/después de la comisión están en el número 3 bis.)

## Número 3 bis (versión 2). Coste frente al ATR en H1, antes y después de la comisión corregida

Los 8 activos de la fase 17, solo barras anteriores al corte del holdout. «Antes» = la comisión por lote cobrada tal cual en la divisa de beneficio (como hacía el motor antes de ADR-0064); «después» = en la divisa de la cuenta, con `coste_operacion` ya corregido. El diferencial y el ATR son los mismos. Se marca con `*` el activo donde la cifra cambia.

### Todo el tramo previo al corte (H1)

| Activo | Divisa de beneficio | Coste/ATR antes | Coste/ATR después | Cambio | Cambio relativo |
|---|---|---|---|---|---|
| EURUSD | USD | 0.0670 | **0.0670** | +0.0000 | 0 % |
| GBPUSD | USD | 0.0804 | **0.0804** | +0.0000 | 0 % |
| USDJPY * | JPY | 0.0432 | **0.0836** | +0.0404 | +94 % |
| USDCHF * | CHF | 0.1261 | **0.1207** | -0.0053 | -4 % |
| USDCAD * | CAD | 0.1171 | **0.1239** | +0.0068 | +6 % |
| AUDUSD | USD | 0.1061 | **0.1061** | +0.0000 | 0 % |
| NZDUSD | USD | 0.1536 | **0.1536** | +0.0000 | 0 % |
| XAUUSD | USD | 0.1446 | **0.1446** | +0.0000 | 0 % |

### Últimos 3 años previos al corte (H1)

| Activo | Divisa de beneficio | Coste/ATR antes | Coste/ATR después | Cambio | Cambio relativo |
|---|---|---|---|---|---|
| EURUSD | USD | 0.0660 | **0.0660** | +0.0000 | 0 % |
| GBPUSD | USD | 0.0796 | **0.0796** | +0.0000 | 0 % |
| USDJPY * | JPY | 0.0340 | **0.0818** | +0.0478 | +141 % |
| USDCHF * | CHF | 0.1560 | **0.1496** | -0.0064 | -4 % |
| USDCAD * | CAD | 0.1197 | **0.1341** | +0.0145 | +12 % |
| AUDUSD | USD | 0.1423 | **0.1423** | +0.0000 | 0 % |
| NZDUSD | USD | 0.1535 | **0.1535** | +0.0000 | 0 % |
| XAUUSD | USD | 0.1043 | **0.1043** | +0.0000 | 0 % |

## Número 4 (versión 2). Lo ya mirado desde 2018, por activo y familia

Pruebas del registro (hasta el id 170251) cuyo intervalo se solapa con el tramo de confirmación [2018-01-01, corte del holdout) de cada activo, sea cual sea su temporalidad o su tipo. Cada prueba se asigna a una de las 7 familias del plan (§2) **solo con su tipo y sus parámetros** (`params_json`, nunca métricas ni resultados; la regla está en `familia_de` de `numeros.py`). Lo que no encaja exactamente va a «sin familia»: no se adivina. Formato: `sel / cal` (selección / calibración). Es una cota superior: una prueba de tramo completo cuenta aunque no usara todo ese tramo. Las pruebas sin fechas no se pueden colocar en el tramo y se cuentan aparte.

| Activo | Corte | cruce_medias | ruptura_canal | momento_roc | reversion_bollinger | rsi | barra_grande | rango_asiatico | sin_familia | Total en tramo | Sin fechas |
|---|---|---|---|---|---|---|---|---|---|---|---|
| EURUSD | 2023-10-21 | 14 / 2 | 0 | 0 | 0 | 0 | 0 / 1 | 0 | 4 / 53 | 74 | 0 |
| GBPUSD | 2023-10-21 | 0 | 0 | 0 | 0 | 0 | 0 / 1 | 0 | 0 / 54 | 55 | 0 |
| USDJPY | 2023-08-22 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 6 / 48 | 54 | 0 |
| USDCHF | 2022-02-25 | 0 | 0 | 0 | 0 | 0 | 0 / 6 | 0 | 0 / 55 | 61 | 0 |
| USDCAD | 2022-03-15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 / 54 | 54 | 0 |
| AUDUSD | 2022-03-13 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 / 24 | 24 | 0 |
| NZDUSD | 2022-03-15 | 0 | 0 | 0 | 0 | 0 / 7 | 0 / 3 | 0 | 0 / 58 | 68 | 0 |
| XAUUSD | 2024-01-04 | 1 / 0 | 0 | 0 | 0 | 0 | 0 | 25 / 21 | 18 / 37 | 102 | 0 |

**Sin familia: 411 de 492 pruebas** en el tramo, sumando los 8 activos.

### Parejas (activo, familia) ya miradas

Listadas, sin decidir nada: el informe no excluye ninguna. Qué haría falta decidir está al final de esta sección.

| Activo | Familia | Pruebas (sel / cal) | Por temporalidad |
|---|---|---|---|
| EURUSD | cruce_medias | 14 / 2 | H1: 16 |
| EURUSD | barra_grande | 0 / 1 | H1: 1 |
| GBPUSD | barra_grande | 0 / 1 | D1: 1 |
| USDCHF | barra_grande | 0 / 6 | H4: 6 |
| NZDUSD | rsi | 0 / 7 | H1: 3, M5: 4 |
| NZDUSD | barra_grande | 0 / 3 | H1: 3 |
| XAUUSD | cruce_medias | 1 / 0 | H1: 1 |
| XAUUSD | rango_asiatico | 25 / 21 | M15: 46 |

Hay **8** parejas ya miradas de las 56 posibles (8 activos por 7 familias).

**Qué significa y qué hay que decidir:** de las 56 parejas (activo, familia) hay 8 con pruebas que ya miraron el tramo de confirmación: EURUSD con cruce de medias (16 pruebas, todas en H1, 14 de selección) y con barra grande (1), GBPUSD con barra grande (1, D1), USDCHF con barra grande (6, H4), NZDUSD con RSI (7: H1 y M5) y con barra grande (3, H1), XAUUSD con cruce de medias (1) y con rango asiático (46, todas en M15). Las otras 48 no tienen ninguna prueba asignable, aunque cada activo tiene entre 24 y 102 pruebas en el tramo: 411 de las 492 (el 84 %) quedaron sin familia, sobre todo campañas quantlab de hora del día, sesión, racha de barras y vela, y pruebas con nodos de IA, que no son ninguna de las 7 familias. Esa clasificación es por tipo y parámetros, no por el grafo: una prueba sin familia podría ser en la práctica una de las 7 (cota inferior de lo ya mirado por familia). Dos matices de lo ya mirado: el rango asiático del oro de esas 46 pruebas es una ruptura de apertura en M15 con rango de 00-02 h a 07-08 h, parecida pero no igual a la regla de H1 del plan (rango 02-09 h, barras de 09 a 12 h), y lo de cruce de medias de EURUSD son dos parejas de medias ((5, 13) y (9, 21)) con sus gestiones de riesgo. A decidir por Adrián, no por este informe: (a) si una pareja con pruebas se excluye de la campaña, se reparte con otro tramo o se mide igualmente y se descuenta el mirado en el control de error; (b) si cuentan igual las pruebas de calibración (cal) que las de selección (sel): hay parejas con solo cal (barra grande en GBPUSD, USDCHF, NZDUSD y EURUSD; RSI en NZDUSD); (c) si «sin familia» exige antes mirar los grafos enlazados. Cada pareja excluida quita 2 lados por 2 salidas por sus variantes de las 416 combinaciones.

## Lo que esto cambia para la fase 17

- La comisión corregida solo mueve tres de los ocho activos en H1: USDJPY sube de 0,043 a 0,084 (+94 %) y USDCAD de 0,117 a 0,124 (+6 %), y USDCHF baja de 0,126 a 0,121 (-4 %); EURUSD, GBPUSD, AUDUSD, NZDUSD y XAUUSD no cambian (ya ganan en USD). Los ocho quedan entre 0,067 (EURUSD) y 0,154 (NZDUSD) de coste entre ATR en H1; el filtro de coste del plan (menos del 15 % de la ganancia bruta media) es otra medida y se evalúa con las operaciones.
- USDJPY pasa de parecer el más barato de los ocho a ser el tercero, justo detrás de EURUSD y GBPUSD y antes de AUDUSD, USDCHF, USDCAD, XAUUSD y NZDUSD. Cualquier cifra de USDJPY de las fases 16 a 17 anterior a ADR-0064 está subestimada en coste.
- Los datos completos al 95 % de densidad empiezan en 2004 en siete activos y en 2008 en AUDUSD (14,2 años hasta el corte). El plan fija «divisas 2004» y «oro 2006» por activo; con el criterio mecánico, AUDUSD no llega a 2004 y XAUUSD sale en 2004, no 2006. El registro previo debe fijar el inicio fiable de AUDUSD (a decidir, no cambiado aquí).
- De las 56 parejas, 8 ya tienen pruebas en el tramo de confirmación (lista arriba), concentradas en EURUSD (cruce de medias) y en el oro (rango asiático, 46 pruebas en M15). Las 48 restantes están sin pruebas asignables a su familia. No se ha excluido ninguna: falta la decisión de Adrián sobre qué hacer con las 8 y con las pruebas de calibración.
- La clasificación es por parámetros, y 411 de 492 pruebas quedaron sin familia: lo mirado por familia es una cota inferior. Si Adrián quiere cerrar esa duda, hay que enlazar cada prueba con su grafo (hash de lógica) antes del registro previo.

Resultados sobre datos pasados.
