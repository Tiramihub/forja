# Calibración de la suite (§14)

Pruebas: `tests/calibration/test_calibracion.py`. Las estrategias de verdad conocida están en
`tests/calibration/estrategias.py` y las series sintéticas, en `core/validate/sinteticas.py`.

| Tamaño | Cómo se lanza | Qué corre |
|---|---|---|
| CI | `uv run pytest tests/calibration` | 100 estrategias al azar sobre series sintéticas y un caso de cada una de las otras pruebas, con `ConfigValidacion.rapida()` |
| Local | `FORJA_CALIBRACION=completa uv run pytest tests/calibration` | La configuración de verdad, la curva de la ventaja plantada y las 500 al azar sobre los 7 mercados del almacén |

Sin compilar (`NUMBA_DISABLE_JIT=1`, la pasada de cobertura) la calibración no se lanza.

## Resultados (2026-10-30)

### Estrategias al azar (CI: 5 series de 6 años de H1, 20 estrategias por serie)

- **100 de 100 rechazadas.** Se pide al menos el 95 %.
- **Dónde caen.** Todas en el embudo:

  | Filtro | Estrategias |
  |---|---|
  | Rendimiento fuera de muestra | 86 |
  | Base | 7 |
  | Costes | 6 |
  | Concentración | 1 |

- **Lo que esto no prueba.** Ninguna llegó a las capas de significación, así que una
  prueba aparte mide la capa 8 sola.

### La capa 8 sola, sin el embudo delante

- **Prueba:** `test_significacion_sobre_entradas_al_azar`, con 60 estrategias al azar en
  3 series y los parámetros del grafo, sin optimizar.
- **Azar estratificado** (N = 1, percentil 95): aprueba 1 de 60.
- **Deflated Sharpe** (N = 1, el PSR contra 0): aprueba 1 de 60.
- **Lo esperado** es un 5 %. La prueba exige como mucho el 5 % más tres desviaciones
  binomiales.

### PBO con sobreajuste forzado

- **Prueba:** la de sobreajuste forzado. Además del veredicto, comprueba que el PBO de su
  matriz de entrenamiento (500 variantes de la genética) suspende por su cuenta: PBO ≥ 0,2.

### Ventaja plantada

Series de 10 años de H1. La ventaja dura 4 barras, y su tamaño δ es el movimiento total por
operación, en múltiplos del coste (el spread, un 0,02 %). La estrategia optimiza las dos
salidas por tiempo, de 2 a 6 barras. Configuración completa, series 7, 8 y 9:

| δ / coste | Serie 7 | Serie 8 | Serie 9 |
|---|---|---|---|
| 0 | Rechazada | Rechazada | Rechazada |
| 0,5 | Rechazada | Rechazada | Rechazada |
| 1 | Rechazada | Rechazada | Rechazada |
| 2 | Rechazada (rendimiento fuera de muestra) | Rechazada (concentración) | Rechazada (costes) |
| 3 | Frágil (sensibilidad) | Robusta | Frágil (sensibilidad) |
| 4 | Robusta | Robusta | Robusta |

La configuración rápida da lo mismo, salvo la serie 9 a 3 veces el coste: Moderada en vez
de Frágil.

- **Criterio (ajustado con Adrián).** Se rechaza siempre que la ventaja no pasa del coste, y
  se detecta desde 4 veces el coste.
- **Zona gris: 2 y 3 veces el coste.**
  - **A 2 veces.** La ventaja neta es igual al coste: un 0,02 % por operación, frente a un
    ruido de un 0,2 % en esas 4 barras. Con unas 520 operaciones en los 2 años de prueba,
    el Sharpe esperado de la prueba y el PF quedan justo en los umbrales del embudo
    (Sharpe > 0,5, PF ≥ 1,2). El ruido de muestreo decide.
  - **Por qué no se aflojan los umbrales.** Más potencia ahí dejaría pasar más
    estrategias al azar.
- **El plan pedía** detectar desde 2 veces el coste (§1 del plan de la fase 2).

### Deriva plantada

- **Caso.** Solo compras en el cruce de dos EMA, sobre una serie con una deriva alcista del
  25 % anual y sin ventaja de la regla.
- **Resultado.** Rechazada, con los motivos `concentracion` y `deriva_del_activo`.
- **Control de beta.** Contra entrar cada día a la misma hora, t = 1,01: no llega a 2. Gana
  dinero, pero lo mismo que comprar cada día.

### Sobreajuste forzado

- **Caso.** Diez parámetros optimizados con la genética (500 evaluaciones en CI) sobre un
  paseo aleatorio.
- **Resultado.** Rechazada por el rendimiento fuera de muestra.

## Ajustes hechos con la calibración

1. **Umbral del Monte Carlo: de 1,5 a 2 veces el DD histórico (ADR-0025).**
   - Con ventajas reales, el DD al percentil 95 de las reordenaciones salió entre 1,05 y
     1,85 veces el histórico, según la serie.
   - Con 1,5, un tercio de las ventajas reales salía Frágil solo por haber tenido un camino
     histórico con suerte.
2. **Meseta: los vecinos fuera del rango cuentan como malos (ADR-0026).**
   - Antes, la esquina de la rejilla ganaba por tener menos vecinos: con la ventaja de 4
     barras se elegía 6/6, y el resultado salía Frágil.
   - Ahora se elige 4/4 desde 3 veces el coste.
3. **Criterio del holdout (ADR-0025).** Los umbrales del tramo de prueba en el holdout y el
   Deflated Sharpe con las aperturas sumadas a la N.
4. **Ventaja plantada:** detección exigida desde 4 veces el coste, no desde 2 (arriba).
5. **Revisión de cierre (ADR-0027).**
   - La familia ya no incluye el `id` ni los valores de los parámetros.
   - El holdout se abre una sola vez por estrategia y activo, y se veta a la familia si la
     estrategia suspende.
   - Sin multiactivo, el techo es Moderado.
   - El Deflated Sharpe lleva el suelo de la varianza nula: sin él, la N no contaba en las
     pruebas hechas a mano.

## Calibración local (2026-10-30)

Lanzada con `FORJA_CALIBRACION=completa uv run pytest tests/calibration`, con el código de
la suite del commit `92ea7af` (los commits siguientes son de la Fase 3 y no tocan `core`,
`cli` ni `tests/calibration`). Sin tocar código ni umbrales. Tiempo total: 1345 s (22 min 25 s).

**Resultado: 8 pruebas en verde y 1 en rojo.** Falla la de los mercados reales, que es la
que ponía a prueba la significación.

### Resultado y tiempo de cada prueba

| Prueba | Tamaño | Resultado | Tiempo |
|---|---|---|---|
| `test_entradas_al_azar_rechazadas` | 500 al azar (25 series sintéticas × 20) | Verde | 875,5 s |
| `test_significacion_sobre_entradas_al_azar` | Capa 8 sola, 300 estrategias (10 series × 30) | Verde | 54,2 s |
| `test_ventaja_plantada` (δ = 0, 0,5 y 1 veces el coste) | Serie 7 | Verde, las tres rechazadas | 1,1 s cada una |
| `test_ventaja_plantada` (δ = 4 veces el coste) | Serie 7 | Verde, detectada | 39,5 s |
| `test_deriva_plantada_rechazada_por_el_control_de_beta` | Serie 11 | Verde | 0,6 s |
| `test_sobreajuste_forzado` | Genética, 5.000 evaluaciones | Verde | 142,4 s |
| `test_entradas_al_azar_en_mercados_reales` | 500 al azar en 7 mercados | **Roja** | 226,8 s |

- **Lo que las pruebas en verde no dicen.** Solo afirman su umbral y no imprimen los
  conteos. Del primer caso se sabe que se rechazó al menos el 95 % de las 500; la cifra
  exacta y sus motivos no quedaron anotados.
- **La capa 8 sola** también quedó bajo su techo (el 5 % más tres desviaciones binomiales),
  sin cifra exacta.
- **La ventaja plantada** corrió solo con la serie 7. La curva de 25 series sigue
  pendiente.

### Mercados reales: fallo de la prueba

- **Qué pasó.** La prueba se detuvo en la estrategia 5 de 500 (la primera sobre GDAXI) con
  una excepción, antes de llegar a ningún conteo:

  ```
  core.engine.mercado.ErrorMercado: para pasar EUR a USD hace falta la serie de
  conversión (el par a la misma hora)
  ```

- **Dónde.** `core/engine/mercado.py:140` (`_conversion`), llamada desde
  `validar_en_almacen`. La ficha de GDAXI gana en EUR y la cuenta es en USD. La ruta del
  almacén no entrega la serie de conversión EURUSD a esa prueba.
- **No es un fallo de umbral.** Es un error de ejecución. Ningún umbral se ha tocado ni se
  propone tocarlo aquí.
- **Efecto.** Se validaron 4 de las 500: una por mercado, EURUSD, GBPUSD, USDJPY y XAUUSD.
  Quedan sin ejecutar GDAXI, ES y NQ, y con ellos 496 de las 500. **No hay veredicto
  sobre la significación en datos reales.**
- **Dataset.** El más reciente del almacén, en M1 (`validar_en_almacen` lo elige solo),
  con la H1 sacada de él. El corte del holdout quedó en 2022-02-17.

Las 4 que sí corrieron:

| Estrategia | Mercado | Lado | Veredicto | Motivos |
|---|---|---|---|---|
| `azar-ambos-0` | EURUSD | Ambos | Rechazada | `rendimiento_oos` |
| `azar-largo-1` | GBPUSD | Largo | Rechazada | `rendimiento_oos`, `deriva_del_activo` (t = 0,10) |
| `azar-corto-2` | USDJPY | Corto | Rechazada | `rendimiento_oos`, `deriva_del_activo` (t = −0,11) |
| `azar-ambos-3` | XAUUSD | Ambos | Rechazada | `rendimiento_oos` |

- **Rechazadas:** 4 de 4. Todas caen en el embudo, por el Sharpe del tramo de prueba
  (mínimo 0,5). Con 4 casos no se puede sacar una tasa.
- **Tiempo por estrategia**, según la hora de los informes: unos 110 s en EURUSD (con la
  carga de datos), unos 19 s en GBPUSD y USDJPY y unos 80 s en XAUUSD. Con 500 estrategias
  saldrían entre 3 y 11 horas, si la prueba llegara al final.

### Qué decide Adrián (resuelto: ver la sección siguiente)

- Cómo se resuelve la conversión de divisa de GDAXI en `validar_en_almacen`. Es cambio de
  código, no de umbrales.
- Después hay que repetir la prueba de mercados reales completa. Los conteos y los motivos
  de las 500 salen de los `informe.json` que deja cada validación en
  `data_store/resultados/`, porque la prueba solo cuenta rechazadas y no los imprime.

## Mercados reales y curva completa (2026-11-05)

Es lo que quedaba pendiente de la calibración del 2026-10-30. El fallo de GDAXI se resolvió con la
serie de conversión (ADR-0028). **Los tres criterios de §14 se cumplen, y la Fase 2 sigue cerrada.**

Ningún umbral se ha tocado.

### Entradas al azar en mercados reales: 500 de 500 rechazadas

Con la configuración completa, en H1, sobre los datos del almacén y con un registro temporal. Son
las mismas 500 estrategias de `test_entradas_al_azar_en_mercados_reales`, repartidas por igual
entre EURUSD, GBPUSD, USDJPY, XAUUSD, GDAXI, ES y NQ y entre largo, corto y ambos.

La tanda se hizo en dos partes. La primera (2026-11-02 y 03) se paró en la 434, sin que quedara
anotada la causa; la segunda repitió la 434 como control, con el mismo resultado, y siguió hasta la
499.

| Motivo | Estrategias | Qué dice |
|---|---|---|
| `rendimiento_oos` | 497 | Sharpe del tramo de prueba por debajo de 0,5 |
| `deriva_del_activo` | 330 | No le gana a entrar cada día a la misma hora (control de beta) |
| `muestra` | 58 | Menos de 100 operaciones |
| `riesgo` | 3 | Drawdown por encima del máximo |

Una estrategia puede tener varios motivos. **Lo que este resultado no dice:** casi todas caen en el
primer filtro del embudo, así que aquí no se pone a prueba la capa 8. Esa se mide aparte, sobre
series sintéticas, en `test_significacion_sobre_entradas_al_azar`.

### Curva de la ventaja plantada: 25 series por tamaño

Con la configuración completa, sobre series sintéticas de 10 años. El coste de ida y vuelta es el
spread.

| Ventaja (veces el coste) | Rechazada | Frágil | Moderada | Robusta |
|---|---|---|---|---|
| 0 | 25 | 0 | 0 | 0 |
| 0,5 | 25 | 0 | 0 | 0 |
| 1 | 25 | 0 | 0 | 0 |
| 2 | 25 | 0 | 0 | 0 |
| 3 | 5 | 6 | 14 | 0 |
| 4 | 0 | 1 | 24 | 0 |

- **Hasta 2 veces el coste no pasa ninguna.** Por debajo de 1 no hay nada que ganar; a 2, el embudo
  aún las rechaza por el Sharpe, los costes o la concentración.
- **A 3 veces es zona gris:** pasan 20 de 25, y 6 de ellas salen Frágiles.
- **A 4 veces se detectan las 25,** el criterio que pide la calibración.
- **Ninguna sale Robusta porque no puede:** una serie sintética sola no tiene activos relacionados,
  y sin multiactivo el techo es Moderada (ADR-0027).

### Con qué código

Las dos tandas corrieron con el motor 0.0.2, antes de las correcciones de la revisión del mismo día
(motor 0.0.3). Para comprobar que no cambian el resultado, se repitió una muestra con el código final:

- 10 de las estrategias al azar, con 6 de los 7 mercados: los 10 veredictos y sus motivos son iguales;
- 6 casos de la curva (1, 2, 3 y 4 veces el coste): los 6 son iguales;
- la calibración local entera, sin la de mercados reales: 8 pruebas en verde, en 1175 s.

No se han repetido las 500 ni las 150 enteras: las 500 solas son más de 8 horas.

## Con el slippage también en las salidas (motor 0.0.4, ADR-0033)

### Qué medía de verdad la curva

En la serie sintética, 1 punto de slippage es 0,01, la mitad del spread. La curva de arriba medía
la ventaja en veces el spread y lo llamaba «el coste», pero ya entonces cada operación pagaba el
spread y el slippage de la entrada: 0,03 y no 0,02. Con el motor 0.0.4 paga también el de la salida,
0,04. Desde ahora `test_ventaja_plantada` mide la ventaja contra ese coste de ida y vuelta, el
real, sacado de la ficha y de la cuenta por defecto.

### Curva completa repetida: 25 series por tamaño

Las mismas 150 series con el motor 0.0.4, más 75 con ventajas mayores. Ningún umbral se ha tocado.

| Ventaja (veces el spread) | Veces el coste real | Rechazada | Frágil | Moderada |
|---|---|---|---|---|
| 0; 0,5 y 1 | 0; 0,25 y 0,5 | 25 | 0 | 0 |
| 2 | 1 | 25 | 0 | 0 |
| 3 | 1,5 | 18 | 4 | 3 |
| 4 | 2 | 4 | 1 | 20 |
| 5 | 2,5 | 0 | 2 | 23 |
| 6 | 3 | 0 | 1 | 24 |
| 8 | 4 | 0 | 0 | 25 |

- **En veces el coste real, la suite se comporta como antes.** Con el motor 0.0.3, 4 veces el spread
  eran 2,7 veces el coste real y salían 24 Moderadas y 1 Frágil. Ahora, a 2,5 y a 3 veces el coste
  real salen 23 y 24 Moderadas.
- **Los criterios de §14 se cumplen.** Hasta 1 vez el coste real se rechazan las 100; a 4 veces el
  coste real se detectan las 25. Entre 1 y 3 veces es zona gris.
- **En veces el spread, la detección empeora.** No es que la suite se haya vuelto más dura: cada
  operación cuesta un tercio más.

### Entradas al azar

De la muestra de 10 estrategias al azar en mercados reales, los 10 veredictos y sus motivos son
iguales. El slippage solo añade coste, así que una estrategia rechazada no puede pasar por él, salvo
por el ruido. No se han repetido las 500.

La calibración local entera, sin la de mercados reales, pasa con el motor 0.0.4: 8 pruebas en verde,
en 1048 s.

### Cuánto cambia en los datos reales

Las 20 estrategias de referencia en H1 sobre EURUSD, USDJPY, XAUUSD, GDAXI, ES y NQ, solo con los
datos anteriores al holdout de cada activo (89 combinaciones con operaciones):

| Activo | Cambio mediano del neto | Spread mediano | 1 punto, frente al spread |
|---|---|---|---|
| EURUSD | −5,2 % | 5 puntos | 20 % |
| USDJPY | −3,6 % | 7 puntos | 14 % |
| XAUUSD | −0,4 % | 36 puntos | 2,8 % |
| GDAXI | −0,04 % | 1.644 puntos | 0,06 % |
| ES | −0,2 % | 482 puntos | 0,2 % |
| NQ | −0,06 % | 2.200 puntos | 0,05 % |

- **Ningún neto cambia de signo.**
- **El número de operaciones cambia en 12 de las 89,** todas cuentas que acaban casi a cero, con
  unos −9.900 USD de 10.000. Con menos saldo se rechazan más órdenes por margen.
- **Siete netos suben un poco.** Son casos de esas mismas cuentas arruinadas, en las que el orden de
  los rechazos cambia el camino.
- **Un punto no pesa lo mismo en cada activo.** En los índices, el slippage por defecto es menos del
  0,2 % del spread: en la práctica no existe. Elegir un slippage por activo es una decisión de
  Adrián (ver Pendiente).

## Slippage en fracción del spread (motor 0.0.5, ADR-0034)

Desde el ADR-0034, el slippage por defecto es un cuarto del spread de cada barra. En la serie
sintética son 0,005 por ejecución, así que el coste real de ida y vuelta es 0,02 + 2 · 0,005 = 0,03.

### Curva completa: 25 series por tamaño

Con la configuración completa y la ventaja en veces ese coste real. Ningún umbral se ha tocado.

| Ventaja (veces el coste real) | Rechazada | Frágil | Moderada |
|---|---|---|---|
| 0; 0,5 y 1 | 25 | 0 | 0 |
| 2 | 5 | 6 | 14 |
| 3 | 0 | 1 | 24 |
| 4 | 0 | 1 | 24 |

- **Los criterios de §14 se cumplen.** Hasta 1 vez el coste real se rechazan las 75. A 4 veces
  pasan las 25 (24 Moderadas y 1 Frágil, por el drawdown del Monte Carlo), y desde 3 veces ya es
  así.
- **La fila de 2 veces es la de 3 veces el spread del motor 0.0.3:** la misma ventaja con el mismo
  coste total, porque el slippage de la entrada de entonces (0,01) es el de la entrada y la salida de
  ahora. Los 25 veredictos y sus motivos coinciden serie a serie.

### Entradas al azar

De la muestra de 10 estrategias al azar en mercados reales, los 10 veredictos y sus motivos son
iguales. No se han repetido las 500.

La calibración local entera, sin la de mercados reales, pasa con el motor 0.0.5: 8 pruebas en verde,
en 1009 s.

### Cuánto cambia en los datos reales

Con las mismas 89 combinaciones de estrategia y activo, comparadas con el motor 0.0.3 (1 punto, solo
al entrar):

| Activo | Cambio mediano del neto |
|---|---|
| EURUSD | −21 % |
| USDJPY | −21 % |
| XAUUSD | −8 % |
| ES | −29 % |
| GDAXI | −52 % |
| NQ | −56 % |

- **Dos estrategias pasan de ganar a perder,** las dos en EURUSD: `09_cci_tiempo` (de 113 a −23 USD)
  y `18_stop_pct_dinero` (de 1.940 a −666 USD).
- **El número de operaciones cambia en 52 de las 89, casi siempre en menos del 1 %.**
  - En 18 la cuenta acaba casi a cero, y con menos saldo se rechazan órdenes por margen.
  - En el resto, la entrada sale más cara y el stop y el objetivo, que se miden desde ella, se
    mueven con ella. Algunos stops saltan antes, hay menos objetivos, y la posición que se cierra
    antes deja entrar otra vez.
- **Los índices son los que más cambian** porque antes no pagaban casi nada.

## Las 500 al azar repetidas con el motor 0.0.5 (2026-11-06)

Las 500 estrategias de `test_entradas_al_azar_en_mercados_reales`, ahora con el código final: motor
0.0.5, slippage de un cuarto del spread (ADR-0034) y serie de conversión en todos los flujos
(ADR-0028). Misma configuración completa, en H1, sobre los datos del almacén y con un registro
temporal. Ningún umbral se ha tocado.

**Resultado: 500 de 500 rechazadas (100 %, el criterio pide al menos el 95 %).**

| Motivo | Estrategias | Qué dice |
|---|---|---|
| `rendimiento_oos` | 500 | Sharpe del tramo de prueba por debajo de 0,5 |
| `deriva_del_activo` | 332 | No le gana a entrar cada día a la misma hora (control de beta) |
| `muestra` | 75 | Menos de 100 operaciones |
| `riesgo` | 0 | Drawdown por encima del máximo |

- **Todas caen en el primer filtro del embudo,** `rendimiento_oos`. Las 500 salen con
  preveredicto de rechazo.
- **Ninguna llega a las capas de significación.** Azar, Deflated Sharpe, PBO, Monte Carlo,
  multiactivo, régimen y sensibilidad quedan en «no evaluada» en las 500. Esta prueba comprueba
  el embudo con datos reales; la capa 8 se mide aparte, en `test_significacion_sobre_entradas_al_azar`.
- **El control de beta falla en 332** y aprueba en 1. En las otras 167 no aplica: son las que
  operan los dos lados.
- **El reparto es el previsto:** 71 o 72 por mercado (EURUSD, GBPUSD, USDJPY, XAUUSD, GDAXI, ES
  y NQ) y 166 o 167 por lado (largo, corto y ambos).
- **Frente a la tanda del 2026-11-05** (motor 0.0.2): `rendimiento_oos` pasa de 497 a 500,
  `deriva_del_activo` de 330 a 332, `muestra` de 58 a 75 y `riesgo` de 3 a 0. No se ha comparado
  estrategia a estrategia, así que no se sabe cuánto de la diferencia es el código y cuánto el
  orden de los rechazos.

### Cómo se hizo

- **Tiempo:** unas 6 h. Las 387 primeras en 4 h 47 min con la propia prueba de pytest
  (2026-11-06, de las 08:36 a las 13:23) y las 113 últimas en 1 h 12 min.
- **El proceso de pytest murió a las 13:23,** con la 387 sin terminar y sin dejar mensaje en el
  log. La tanda del 2026-11-02 también se paró sin causa anotada (en la 434) y esta coincide con el
  fin de la sesión que la lanzó. No se ha investigado más.
- **Las 113 últimas** (de la 387 a la 499) se hicieron con el mismo bucle, los mismos argumentos
  y el mismo registro temporal nuevo, pero fuera de pytest. Cada estrategia se valida
  sola, sin depender de las demás, y el resultado no cambia por correr aparte.
- **Cómo se contó:** la prueba de pytest no imprime recuentos ni motivos. Se leyeron de los
  `informe.json` que cada validación deja en el almacén (`resultados/validacion-<clave>/`), uno
  por estrategia, sin huecos ni repetidos (índices del 0 al 499).

## Pendiente

- **El 0,25 no está medido.** Es una elección del ADR-0034. Si un día hay ejecuciones reales, hay
  que medirlo y repetir la calibración.

De lo que pide §14, nada. Si cambia un umbral, el embudo o el modelo de costes, hay que repetir
las dos tandas.
