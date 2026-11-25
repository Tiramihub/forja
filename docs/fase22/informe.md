# Fase 22: la CRT del oro en D1, medida

2026-11-25. Registro previo: `registro-previo.md` (commit `209ef43`; principal en `6b8018c`), antes de
la medida. Datos: XAUUSD de Dukascopy, de 2004-01-01 a 2018-01-01, base M1, D1 cortado a las 17:00
de Nueva York, lotes exactos y riesgo del 1 %. Script `medir_crt.py`, resultado `crt.json`. Gemelos:
2.000 sorteos, semilla `[20261125, 22]`.

## Lo que dice el autor (Jack's Backtesting, 2026-11-19)

Factor de beneficio de 1,40 en 10,5 años, acierto del 52-54 %, beneficio/riesgo medio de 1,5, unas 12
operaciones al año y 6 años positivos de 11. Es la mejor de unas 49.700 variantes.

## Lo que da

### B, la principal (stop detrás del barrido)

| | Operaciones | Factor | Media en R | Acierto | Benef./riesgo | Años positivos | Percentil frente a los gemelos |
|---|---|---|---|---|---|---|---|
| **Con costes** | 169 | **0,79** | **−0,12** | 43 % | 1,08 | 5 de 14 | 95 (p = 0,05) |
| — largos | 63 | 1,27 | +0,14 | 52 % | 1,16 | 9 de 14 | 97 (p = 0,03) |
| — cortos | 106 | 0,58 | −0,28 | 37 % | 1,02 | 2 de 14 | 71 (p = 0,29) |
| Sin costes | 197 | 1,24 | +0,13 | 49 % | 1,30 | 8 de 14 | 97 (p = 0,04) |
| — largos | 84 | 1,85 | +0,37 | 57 % | 1,40 | 10 de 14 | 99,7 (p = 0,004) |
| — cortos | 113 | 0,90 | −0,05 | 43 % | 1,20 | 6 de 14 | 60 (p = 0,40) |

- Peor drawdown con el 1 % por operación: 23 % con costes (13 % sin costes). Racha máxima de 8 pérdidas.
- **Descartes con costes:**
  - 136 entradas con el objetivo detrás de la entrada (la apertura ya había pasado la mitad de la vela 1);
  - 163 por debajo del beneficio/riesgo mínimo de 0,5;
  - 1 por máximo de posiciones.
- 16 operaciones tuvieron algún día que tocó el stop y el objetivo a la vez; la base M1 decide cuál fue
  primero.
- **Los gemelos** (entradas al azar del mismo trimestre y día de la semana, con los mismos stops,
  objetivos, duración y lado) pierden más: factor medio de 0,64 con costes y de 0,97 sin costes.

### A, la secundaria (stop en el extremo de la vela 1)

| | Operaciones | Factor | Media en R | Acierto | Años positivos | Percentil frente a los gemelos |
|---|---|---|---|---|---|---|
| Con costes | 220 | 0,34 | −0,61 | 21 % | 1 de 14 | 30 |
| Sin costes | 246 | 0,96 | −0,01 | 31 % | 7 de 14 | 79 |

Con el stop en la vela 1 el riesgo es diminuto (el cierre de la vela 2 queda casi encima) y el ruido
lo salta: pierde incluso antes de costes.

## Veredicto

- **Lo que dice se reproduce a medias antes de costes.** En la principal, factor de 1,24 frente a su
  1,40, acierto del 49 % frente a su 52-54 %, y mejor que el azar (percentil 97). Todo en años que él
  no usó.
- **Con costes pierde:** factor de 0,79 y −0,12 R por operación.
  - El stop es pequeño: una mediana de 4,2 $, un 0,4 % del precio.
  - El diferencial de la apertura del día (0,51 $ de mediana frente a 0,39 $ en el resto) más el
    deslizamiento se comen unos 0,24 R por operación. La comisión y la financiación, solo 0,02 R.
- **El umbral registrado no se cumple** (factor > 1 con costes y por encima del percentil 95 de los
  gemelos en los dos lados). **No se propone seguimiento.**
- **Una observación, no un hallazgo:** los largos solos sí aguantan con costes (factor 1,27, percentil
  97 de sus gemelos, 63 operaciones). Pero el reparto por lado se mira después de medir, en un oro que
  triplicó su precio de 2004 a 2011. Para tomarlo en serio haría falta registrarlo como hipótesis nueva
  y medirlo en datos que nadie haya mirado.

Resultados sobre datos pasados.
