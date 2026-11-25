# Fase 22: registro previo de la CRT del oro en D1

2026-11-25. Se commitea **antes** de la primera medida (`docs/plan-fase-22.md`, §2). Fija las dos
lecturas, la regla para elegir la principal y todo lo que se publica.

## Las dos lecturas (grafos con su hash)

- **A:** `docs/redes21/grafos/crt-oro-d1-a.json`, con el stop en el extremo de la vela 1 (la regla que
  dicta el autor).
- **B:** `docs/redes21/grafos/crt-oro-d1-b.json`, con el stop en el extremo del barrido, la vela 2
  (sus ejemplos en vivo).
- Lo demás es igual: doji (cuerpo ≤ 40 % del rango), barrido estricto sin tocar el otro extremo, cierre
  estrictamente dentro, entrada en la apertura siguiente en contra del barrido, objetivo en la mitad
  de la vela 1, `guardian.rr_minimo` 0,5, salida a las 3 barras, riesgo del 1 %.
- Los hashes (`hash_logica`) se anotan abajo, con el cálculo de la principal.

## La regla para elegir la principal (escrita antes de calcular nada)

Con las señales de 2004-01-01 a 2018-01-01 y **sin mirar ningún resultado** (nada posterior a la
barra de la señal):

1. Para cada señal, el beneficio/riesgo planeado en la señal: la distancia del cierre de la vela 2 al
   objetivo dividida por la distancia del cierre de la vela 2 al stop. Solo cuentan las señales con
   las dos distancias positivas y un planeado ≥ 0,5 (las que el filtro dejaría pasar).
2. **Principal:** la lectura cuya media de beneficio/riesgo planeado esté más cerca de 1,5 (el que da
   el autor), en distancia relativa. Si las dos quedan a menos de un 5 % la una de la otra, decide la
   más cercana a 12 señales al año.
3. La otra es la secundaria. Las dos se miden y se publican.

## Lo que se mide y se publica

- Datos: XAUUSD de Dukascopy, de 2004-01-01 a 2018-01-01, base M1, corte del día a las 17:00 de
  Nueva York. El holdout no se toca.
- Costes de la ficha; lotes exactos (ADR-0060); con costes y sin costes.
- Por lectura y por lado: operaciones, factor de beneficio, media en R, acierto, beneficio/riesgo
  medio, años positivos, peor drawdown al 1 %, racha de pérdidas, descartes por motivo y barras que
  tocan el stop y el objetivo.
- Referencia: los gemelos de la suite (ADR-0005) con su semilla, pagando el coste medio en R de la
  regla; su media en R, su factor de beneficio y el percentil de la regla.
- **Umbral para proponer a Adrián el seguimiento hacia delante** (decisión 5): en la principal, factor
  de beneficio con costes por encima de 1 **y** media en R por encima del percentil 95 de sus gemelos,
  en los dos lados por separado.
- Todo va al registro como descriptivo (`cuenta_seleccion` = falso).

Resultados sobre datos pasados.

## La principal (calculada el 2026-11-25, antes de medir; `principal.py`, `principal.json`)

| Lectura | `hash_logica` | Señales al año que pasan el filtro | Beneficio/riesgo planeado medio |
|---|---|---|---|
| A (vela 1) | `8cce0fe6badb…` | 18,9 | 11,4 |
| **B (barrido)** | `f031a033b808…` | **14,8** | **1,41** |

- **Principal: B.** Su beneficio/riesgo planeado (1,41) queda a un 6 % del 1,5 que da el autor; el de
  la A (11,4) queda muy lejos.
- Con el stop en la vela 1, el cierre de la vela 2 suele quedar casi encima del stop, así que el
  riesgo planeado es diminuto. No cuadra con lo que el autor cuenta de su propia regla.
- **Secundaria: A,** que se mide y se publica igual.
