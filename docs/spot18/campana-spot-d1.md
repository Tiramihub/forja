# Campaña spot en D1 (fase 18)

Matriz `7228b955e7cbd688`: 7 carteras (una por hipótesis, hasta 10 miembros) y 66 combinaciones en 18 activos; 15 «ya mirada» (numeros: leido), 16 con descubrimiento poco fiable y 0 sin descubrimiento. La confirmación llega hasta el corte del holdout, que no se abre.

## Tramos de cada activo

| Activo | Primer dato | Inicio fiable | Descubrimiento | Confirmación desde | Nota |
|---|---|---|---|---|---|
| EURUSD | 2003-05-04 | 2004-01-01 | 2004-01-01 a 2018-01-01 | 2018-01-01 |  |
| GBPUSD | 2003-05-04 | 2004-01-01 | 2004-01-01 a 2018-01-01 | 2018-01-01 |  |
| USDJPY | 2003-05-04 | 2004-01-01 | 2004-01-01 a 2018-01-01 | 2018-01-01 |  |
| USDCHF | 2003-05-04 | 2004-01-01 | 2004-01-01 a 2018-01-01 | 2018-01-01 |  |
| USDCAD | 2003-08-03 | 2004-01-01 | 2004-01-01 a 2018-01-01 | 2018-01-01 |  |
| AUDUSD | 2003-08-03 | 2008-01-01 | 2008-01-01 a 2018-01-01 | 2018-01-01 |  |
| NZDUSD | 2003-08-03 | 2004-01-01 | 2004-01-01 a 2018-01-01 | 2018-01-01 |  |
| EURGBP | 2003-08-03 | 2004-01-01 | 2004-01-01 a 2018-01-01 | 2018-01-01 |  |
| EURJPY | 2003-08-03 | 2004-01-01 | 2004-01-01 a 2018-01-01 | 2018-01-01 |  |
| XAUUSD | 2003-05-05 | 2004-01-01 | 2004-01-01 a 2018-01-01 | 2018-01-01 |  |
| ES | 2011-09-19 | 2018-01-01 | 2011-09-19 a 2018-01-01 | 2018-01-01 | poco fiable |
| NQ | 2011-09-19 | 2018-01-01 | 2011-09-19 a 2018-01-01 | 2018-01-01 | poco fiable |
| USA30.IDX | 2013-09-30 | 2019-01-01 | 2013-09-30 a 2018-01-01 | 2019-01-01 | poco fiable |
| GDAXI | 2013-09-30 | 2019-01-01 | 2013-09-30 a 2018-01-01 | 2019-01-01 | poco fiable |
| EUS.IDX | 2014-06-02 | 2015-01-01 | 2014-06-02 a 2018-01-01 | 2018-01-01 | poco fiable |
| CHE.IDX | 2011-09-19 | 2016-01-01 | 2011-09-19 a 2018-01-01 | 2018-01-01 | poco fiable |
| FRA.IDX | 2011-09-19 | 2014-01-01 | 2011-09-19 a 2018-01-01 | 2018-01-01 | poco fiable |
| GBR.IDX | 2011-09-19 | 2018-01-01 | 2011-09-19 a 2018-01-01 | 2018-01-01 | poco fiable |

## Parámetros del registro previo

| Parámetro | Valor |
|---|---|
| Temporalidad | D1 |
| Bloque del contraste | 20 días hábiles |
| Umbral de coste | 15,0 % de la ganancia bruta |
| Riesgo base por miembro | 1.0 % (stop del tamaño de 50 ATR(20)) |
| Volatilidad diaria de la cartera | 1,5 % |
| Límite al dólar | 3 posiciones netas |
| Cuenta | 5000, lotes «ficha» |
| Perfil de la empresa | fxify Two Phase Classic 5000 |
| Puertas | p < 0.01 con y sin swap; escalera ≥ 20,0 %; auditoría con Sharpe > 2.0 |
| Semilla base | 20261123 |

## Tiempos

20 combinaciones medidas: 19,3 s de media por combinación. Calibración estimada: 70,7 h (secuencial).

## Calibración (no mira la confirmación)

**Intento 1**, 200 semillas: pasa.

| Hipótesis | Rechazo a 0,01 | Rechazo a 0,05 | KS p | Pasa | Efecto 0,5 | Efecto 0,8 | Efecto 1,2 | Nota |
|---|---|---|---|---|---|---|---|---|
| H1 | 0,0 % | 2,5 % | 0,015 | sí | 10,0 % | 36,5 % | 78,5 % |  |
| H2 | 0,5 % | 4,5 % | 0,027 | sí | 14,5 % | 35,0 % | 77,0 % |  |
| H3 | 0,0 % | 2,5 % | 0,029 | sí | 9,0 % | 30,0 % | 65,0 % |  |
| H4 | 0,0 % | 4,0 % | 0,838 | sí | 18,5 % | 53,0 % | 87,0 % |  |
| H5 | 0,0 % | 4,0 % | 0,079 | sí | 15,0 % | 39,0 % | 79,0 % |  |
| H6 | 0,0 % | 0,0 % | 0,000 | sí | 0,0 % | 0,0 % | 0,0 % | ruido: pocos datos |
| H7 | 0,0 % | 0,0 % | 0,000 | sí | 0,0 % | 0,0 % | 0,0 % | ruido: pocos datos |

Estado: pasa. el contraste de cada cartera contra su referencia (signo al azar en H1–H5; ADR-0005 en H6–H7); no el filtro de BH, que solo le quita candidatas. Los índices parten su tramo corto en dos: su calibración es ruido.

## Descubrimiento

De 7 carteras, 0 son candidatas (Sharpe en las dos mitades: 1; q de BH: 0; coste: 0). Todas, con sus métricas, en `docs/spot18/descubrimiento.md`.

## Elección de Adrián

**H2** Momento de 3 meses

| Miembro | Ya mirada | Factor de riesgo | Origen del factor |
|---|---|---|---|
| EURUSD|momento H2 N63|ambos|regla | no | 20,972 | descubrimiento |
| GBPUSD|momento H2 N63|ambos|regla | no | 21,911 | descubrimiento |
| USDJPY|momento H2 N63|ambos|regla | no | 20,627 | descubrimiento |
| USDCHF|momento H2 N63|ambos|regla | no | 9,540 | descubrimiento |
| USDCAD|momento H2 N63|ambos|regla | no | 22,849 | descubrimiento |
| AUDUSD|momento H2 N63|ambos|regla | no | 20,512 | descubrimiento |
| NZDUSD|momento H2 N63|ambos|regla | no | 23,447 | descubrimiento |
| EURGBP|momento H2 N63|ambos|regla | no | 24,192 | descubrimiento |
| EURJPY|momento H2 N63|ambos|regla | no | 21,706 | descubrimiento |
| XAUUSD|momento H2 N63|ambos|regla | no | 16,173 | descubrimiento |

- Aviso: H2 no es candidata del descubrimiento: sharpe_mitades, q_bh, coste

## Confirmación

### Uso 1

- Contraste (con swap) contra la referencia «signo»: p = 0,7219; sin las «ya mirada»: 0,7219.
- Contraste (sin swap) contra la referencia «signo»: p = 0,7231; sin las «ya mirada»: 0,7231.
- Sharpe de la confirmación: -0,21 (el de la puerta: -0,21).
- Cuenta única (con swap, completa), FXIFY Two Phase Classic 5000: pasa el 38,4 %, rompe la diaria el 39,1 % y la total el 20,7 %; no apta: pasa todas las fases menos del 40 % de las veces; rompe una regla de pérdida más del 15 % de las veces; el coste esperado por pase no queda por debajo del primer pago esperado.
- Cuenta única (sin swap, completa), FXIFY Two Phase Classic 5000: pasa el 38,1 %, rompe la diaria el 41,0 % y la total el 19,4 %; no apta: pasa todas las fases menos del 40 % de las veces; rompe una regla de pérdida más del 15 % de las veces; el coste esperado por pase no queda por debajo del primer pago esperado.
- Escalera con empresas (Sharpe -0,21, 10 cuentas, 190 días, sin recorte): mantiene 1 M el 0,5 %.
- **P1-a: no** (con swap: p = 0,7219, no apta; sin swap: p = 0,7231, no apta). **P1-b: no.** ninguna.

Resultados sobre datos pasados.
