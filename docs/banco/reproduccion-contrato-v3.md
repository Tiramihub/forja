# Reproducción del contrato binario 3 (fase 15, §7.1)

Antes de tocar el contrato se reprodujeron, con el código de hoy (commit `3f6ff05`, copia congelada),
las cifras de la campaña binaria anterior y las de AUDNZD M5. **Cuadran todas, al dígito.**

## Dónde estaban las cifras y cómo se obtuvieron

| Cifra | Dónde | Cómo salió |
|---|---|---|
| 25 054 mirados, 27 hipótesis, 3 parejas, 1 confirmada | `docs/plan-fase-11.md` (campaña v3 de verdad) y `data_store/resultados/binarias-e43b2aba3a9152b9/binarias.json` | `forja binarias` (contrato 3), 48 min |
| 25 056 mirados, 45 hipótesis, 2 confirmadas | `docs/plan-fase-10.md` y `binarias-13a1d38e470ab2df` | la misma campaña con el contrato 2 (sin filtro de spread) |
| AUDNZD M5, 60,6 % (2424), confirmación 60,5 % (2002) | `docs/plan-fase-10.md`, `binaria-2f77c70bc8f57540/binaria.json`, `medidas` | `forja binaria` con el contrato 2 de la regla: contratos sin quitar barras de spread anómalo |
| AUDNZD M5, 59,8 % (2182) y 60,0 % (1619) | `docs/plan-fase-11.md` y `binaria.json`, `cotizacion.medidas` | el mismo con el contrato 3 (sin barras anómalas) |

Las dos medidas de AUDNZD son la misma regla («tras una barra grande a la baja» + «RSI < 30», largo a
3 barras, pago del 80 %, datos hasta el corte 2022-11-13T22:23:24Z, dataset `beb0dcc5f6dde441`). El
«60,6 % con 2424 contratos» es la medida sin filtro de spread; la que usa el contrato 3 es la de 2182.

## Prueba de regresión rápida

`tests/unit/test_regresion_contrato_v3.py` (unos 15 s, se salta si falta el dataset): fija, con el
contrato de hoy, contratos, aciertos, acierto, tasa base y p de AUDNZD M5 en descubrimiento,
confirmación y todo, con y sin barras anómalas. Solo mira antes del corte: no abre ningún holdout.

| Tramo | Sin filtro de spread (contrato 2) | Con filtro (contrato 3) |
|---|---|---|
| Descubrimiento | 1468 / 2424 = 60,56 % (base 49,70 %, p 3,5e-7) | 1305 / 2182 = 59,81 % (base 49,71 %, p 3,3e-5) |
| Confirmación | 1211 / 2002 = 60,49 % (base 49,94 %, p 4,5e-6) | 971 / 1619 = 59,98 % (base 49,95 %, p 1,8e-4) |
| Todo | 2679 / 4426 = 60,53 % | 2276 / 3801 = 59,88 % |

## La campaña entera

Reproducida entera, no una muestra. Mismas entradas: la huella calculada hoy sobre los datasets
actuales da `e43b2aba3a9152b9`, la misma que la de la campaña original (activos, temporalidades,
vencimientos, pago, datasets, versión de patrones y del motor).

- Se lanzó desde una copia congelada del código (`git archive`), en un almacén temporal (fuera de
  `D:\forja`) con los datasets enlazados en solo lectura, un registro vacío y los cortes del holdout
  copiados. No tocó el almacén ni el registro reales. No abrió ningún holdout.
- Tardó 6499 s (108 min), no los 48 de la original: corrió a la vez que otra campaña y la batería.
- Resultado: **25 054 mirados, 27 hipótesis, 3 parejas (las 3 hipótesis), 1 confirmada, 1 con
  rendimiento positivo.** Los 29 ficheros de descubrimiento, los de parejas, `confirmacion.json` y
  `binarias.json` son idénticos (comparados como JSON) a los de la campaña de la fase 11.
- La confirmada: AUDNZD M5, barra grande a la baja + RSI < 30, largo a 3 barras: 59,8 % (2182) en
  descubrimiento y 60,0 % (1619) en confirmación, q = 0,0054.

Diferencias con lo documentado: ninguna.
