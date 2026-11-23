# Campaña spot (fase 17)

Matriz `dcec564a7c21e1f2`: 416 combinaciones en 8 activos, 52 de ellas «ya mirada» (confirmación descriptiva). Descubrimiento hasta el 2018-01-01; confirmación desde esa fecha hasta el corte del holdout, que no se abre.

## Parámetros del registro previo

| Parámetro | Valor |
|---|---|
| Riesgo base por combinación | 1.0 % |
| Volatilidad diaria de la cartera | 1,5 % |
| Cuenta | 5000, lotes «ficha», margen máx. 1 |
| Perfil de la empresa | fxify Two Phase Classic 5000 |
| Puertas | p < 0.01; escalera ≥ 20,0 %; auditoría con Sharpe > 2.5 |
| Semilla base | 20261118 |

## Tiempos

Pendiente.

## Calibración (no mira la confirmación)

**Intento 1**, 200 semillas: sin ventaja, p final uniforme con KS p = 0,000 (NO pasa; 0 sin cartera).

| Efecto plantado (Sharpe) | Elegidas | De ellas, plantadas | Sharpe de la cartera | p mediana | Detectada (p < 0,01) |
|---|---|---|---|---|---|
| 0.6 | 10,0 | 5,4 | -0,10 | 0,013 | 44,0 % |
| 1 | 10,0 | 6,0 | 0,74 | 0,001 | 96,0 % |
| 1.5 | 10,0 | 6,3 | 1,84 | 0,001 | 100,0 % |

**Intento 2 (repetición)**, 200 semillas: sin ventaja, p final uniforme con KS p = 0,001 (NO pasa; 0 sin cartera).

| Efecto plantado (Sharpe) | Elegidas | De ellas, plantadas | Sharpe de la cartera | p mediana | Detectada (p < 0,01) |
|---|---|---|---|---|---|
| 0.6 | 10,0 | 5,4 | -0,12 | 0,002 | 75,5 % |
| 1 | 10,0 | 6,0 | 0,75 | 0,001 | 100,0 % |
| 1.5 | 10,0 | 6,3 | 1,84 | 0,001 | 100,0 % |

Estado: falla_dos_veces_se_para. el contraste por bloques y la selección mecánica (hasta el p final de la cadena); no el filtro de BH del §3, que solo le quita candidatas.

## Descubrimiento

De 416 combinaciones, 0 son candidatas (más de 150 operaciones: 388; Sharpe en las dos mitades: 0; q de BH: 0; coste: 0). Todas las combinaciones y sus métricas, en `docs/spot/descubrimiento.md`.

## Elección de Adrián

Pendiente.

## Confirmación

Pendiente: la confirmación se abre una sola vez, con la elección en un commit.

Resultados sobre datos pasados.
