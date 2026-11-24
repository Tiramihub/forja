# Plan de la fase 18: segunda campaña spot, en D1, con pocas hipótesis fundadas

**Estado:** aprobado por Adrián (2026-11-23), con ADR-0065 y ADR-0064, el universo, el límite al dólar y P1-a con y sin swap. Segunda versión. La primera pasó por los dos auditores (diseño;
hechos) y no se dio por buena; esta incorpora sus correcciones (al final) y **no ha pasado una
segunda vuelta**. Va con ADR-0065 (propuesta), que cambia §15 y amplía ADR-0005.

## Por qué esta fase y no otra

Las fases 15, 16 y 17 no encontraron nada en spot. La 17 lo dejó claro: 416 reglas técnicas en H1
sobre 8 activos, **0 candidatas**, mediana del Sharpe −0,36, y unos costes que se comían del 60 al
100 % de la ganancia bruta de las mejores. Esta fase cambia solo dos cosas:

1. **El marco temporal:** D1. Una operación de días o semanas mueve mucho más que su coste.
2. **El número de pruebas:** **7 hipótesis** con razón económica publicada antes de 2018, cada una
   medida **como una cartera** de su universo. Siete pruebas, no cuatrocientas.

## Lo que se puede esperar, dicho antes

- La literatura da al seguimiento de tendencia en divisas un Sharpe de 0,3 a 0,5 por mercado después
  de 2010, y de 0,5 a 0,9 diversificado antes de esa fecha. Las estacionalidades de calendario en
  índices son pequeñas y discutidas.
- **La potencia es el problema.** La confirmación dura de 4 a 6 años. Con p < 0,01 en una cola, una
  cartera necesita un Sharpe real de alrededor de 1,0 a 1,2 en la confirmación para pasar P1-a la
  mitad de las veces.
- **Lo más probable, con diferencia, es que la fase cierre sin cartera: la probabilidad de pasar P1-a
  es del orden del 5 % o menos.** P1-b (el millón) es prácticamente inalcanzable con estas hipótesis:
  incluso con Sharpe 2, la escalera con el límite de cuentas da el 17,4 % (190 días), por debajo del
  20 % de P0b.
- Lo que la fase sí deja, pase o no: una prueba honesta de las ideas de tendencia más conocidas con
  el método corregido de la fase 17, y el tramo de confirmación intacto si no se elige nada.

## El diseño

### 1. El universo (los datos ya están en el almacén)
- **Divisas y oro (10):** EURUSD, GBPUSD, USDJPY, USDCHF, USDCAD, AUDUSD, NZDUSD, EURGBP, EURJPY y
  XAUUSD. Todos tienen datasets en `data_store` desde 2003; el inicio fiable de cada uno lo fija
  `numeros` por densidad (en la fase 17: divisas 2004, AUDUSD 2008, oro 2006).
- **Índices (8, para H6 y H7):** los que hay en el almacén: ES, NQ, USA30.IDX, GDAXI, EUS.IDX,
  CHE.IDX, FRA.IDX y GBR.IDX, con datos desde 2011–2014. **Su descubrimiento dura unos 4 años**:
  sus hipótesis tienen muy poca potencia y se dice en el informe.
- **Sin datos nuevos:** la plata y los índices de `data_m15_otros` que no están importados se quedan
  fuera; importarlos sería una decisión aparte.
- **Que se puedan operar:** antes del registro previo se comprueba en el perfil de FXIFY qué
  instrumentos admite y con qué costes. Lo que no pueda operarse ahí queda como descriptivo.
- **Temporalidad:** D1 con el día del bróker (17:00 de Nueva York).
- **Tramos:** descubrimiento hasta 2017-12-31; confirmación de 2018-01-01 al corte del holdout de
  cada activo (los índices que aún no lo tengan lo fijan con `asegurar_corte`); holdout intacto.
  Todas las referencias se publicaron antes de 2018: la confirmación queda fuera de la muestra de
  los autores.

**Decisión de Adrián sobre los índices (2026-11-23, tras `docs/spot18/numeros.md`):** H6 y H7 se
mantienen. Los números dicen que casi no hay datos fiables de índices antes de 2018 (ES, NQ y GBR.IDX
empiezan a ser densos en 2018; USA30.IDX y GDAXI en 2019; FRA.IDX, EUS.IDX y CHE.IDX tienen de 2 a 4
años) y que 6 de los 8 están «ya mirados» para H6 y 7 de 8 para H7. Por eso, en los índices:
- el descubrimiento usa los datos que haya antes de 2018 aunque no lleguen a la densidad, marcados
  «poco fiables»; si un índice no tiene ninguno, sale «sin descubrimiento» y se puede elegir igual;
- la confirmación empieza en 2018-01-01 o en el primer dato denso, lo que sea más tarde;
- la regla de «ya mirada» se aplica igual: P1-a de H6 se juzgaría solo con USA30.IDX y GBR.IDX, y la
  de H7 solo con GBR.IDX. Con uno o dos componentes y unos 5 años, pasar P1-a es casi imposible, y
  el informe lo dice.

### 2. Las 7 hipótesis

| # | Hipótesis | Regla (señal al cierre de *t*, entrada en la apertura de *t+1*) | Universo | Fuente |
|---|---|---|---|---|
| H1 | Momento de 12 meses | Largo si el rendimiento de 252 días es positivo, corto si es negativo; se revisa el primer día hábil de cada mes | Divisas y oro | Moskowitz, Ooi y Pedersen (2012) |
| H2 | Momento de 3 meses | Igual con 63 días | Divisas y oro | Mismo trabajo |
| H3 | Cruce lento | Largo con EMA 50 > EMA 200, corto al revés; siempre en el mercado | Divisas y oro | Faith (2003) |
| H4 | Ruptura de 55 días | Entra al superar el máximo (mínimo) de 55 días; sale al tocar el mínimo (máximo) de 20 días | Divisas y oro | Reglas tortuga |
| H5 | Ruptura de 20 días | Entra con 20 días; sale con 10 | Divisas y oro | Reglas tortuga |
| H6 | Cambio de mes en índices | Largo del último día hábil del mes al tercero del siguiente | Índices | Ariel (1987); Lakonishok y Smidt (1988) |
| H7 | Reversión corta en índices | Largo cuando RSI(2) < 10 con el cierre sobre la SMA(200); sale con RSI(2) > 70 o a los 5 días | Índices | Connors y Alvarez (2008) |

- **Las reglas son las publicadas:** sin stop añadido, porque cambiaría la estrategia. El riesgo se
  controla con el tamaño y con el límite al dólar (abajo).
- **«Último día hábil» no mira el futuro:** `filtro.calendario` con `habil_mes` cuenta los días de
  lunes a viernes por calendario (`core/engine/series.py`, `_en_habil_mes`), sin mirar si mañana hay
  barras. Los festivos cuentan como hábiles; es una aproximación conocida.
- **Riesgo:** cada posición arriesga lo mismo en volatilidad (ATR(20) de D1); la cartera se escala a
  la volatilidad diaria de P0b (1,5 %).
- **Límite al dólar (propuesto; lo decide Adrián antes del registro previo):** 8 de los 10 activos
  llevan USD, así que una cartera de tendencia es en buena parte una apuesta al dólar. La exposición
  neta a cada divisa no pasa de 3 posiciones en el mismo sentido (como §4 de la fase 17); las que
  sobran no se abren.
- **Fuera:** el carry (no hay tipos de interés históricos; añadirlo exige una fuente aprobada por
  Adrián) y el flujo de fin de mes en divisas de la primera versión (necesitaba un nodo nuevo para
  leer otro activo y tenía unos 60 fines de mes de datos).

### 3. La referencia: lo que tiene que batir cada hipótesis (cambio de ADR-0005, en ADR-0065)
La referencia de ADR-0005 mueve la entrada dentro de su estrato y conserva la dirección y la duración
de cada posición. En una tendencia de meses toda la ventaja está **en la dirección**: un gemelo que
entra unos días antes o después gana casi lo mismo, y la prueba no vería nada. Por eso:

- **H1–H5 (de dos lados): signo al azar.** La referencia son las mismas posiciones (mismas fechas de
  entrada y salida, mismo tamaño, mismos costes) con la dirección sorteada al 50 %. La pregunta es
  justo la de la hipótesis: ¿acierta la dirección más que una moneda?
- **H6–H7 (solo largos, la ventaja está en el momento): la referencia de ADR-0005** con el mismo
  número de entradas y la misma duración, repartidas al azar por trimestre y día de la semana (la
  hora no significa nada en D1), pagando los mismos costes medios.
- **Aparte y descriptivo:** comprar y mantener cada activo con la misma exposición, para saber cuánto
  del resultado es la deriva del activo.
- **Swap:** las posiciones de semanas pagan swap, y solo existe el de hoy. Se mide con el swap de la
  ficha **y** con swap cero; P1-a tiene que pasar con los dos.

#### 3b. La referencia de H1–H5 es una rotación (aprobada por Adrián el 2026-11-23)
*(Calibración sintética, D1, 200 semillas por caso y 40 en los efectos; `tests/calibration/test_calibracion_signo_al_azar.py`. Nada sobre datos reales.)*

**La opción.** `parametros.medida.referencia_signo`: `true` (por defecto: la moneda al 50 % por
posición), `"permutacion"` (los signos de la regla repartidos entre sus posiciones) o
`"rotacion"` (propuesta). Rotación: los gemelos conservan el **signo y la duración de cada
posición** y se mueven todos juntos un desplazamiento circular al azar de días dentro de los
datos. Conserva la exposición neta en días (largos menos cortos) y solo rompe la alineación con el
precio. No cambia nada hasta que se elija: la matriz no está fijada.

**La causa del nulo barajado** (el contraste rechazaba el 7 % a 0,01 con deriva). El barajado
conserva los conteos de la regla real, y con ellos su **exposición neta en días**: con deriva la
regla real pasa más días largos que cortos (los largos duran más), y el barajado lo mantiene. La
moneda al 50 % no lo reproduce (su exposición neta es cero) y la permutación tampoco (reparte los
signos entre posiciones de duraciones distintas: conserva la proporción de posiciones, no la de
días). La regla «gana» entonces la deriva del activo frente a su referencia sin saber nada. Se
aisló así: con **una sola orden** (200 semillas, deriva del 6 %) el largo solo rechaza el 20 % a
0,01 (diferencia media +4,0·10⁻⁶ al día), el corto solo, el 0,5 % (−2,2·10⁻⁶), y con las dos
+1,7·10⁻⁶; con un camino aditivo, sin deriva aritmética, pasa. No eran las unidades ni el
bootstrap: una prueba de aleatorización exacta tampoco lo corregía.

| Caso (H2; rechazo a 0,01 / a 0,05 / KS p) | Moneda 50 % | Permutación | **Rotación** |
|---|---|---|---|
| Sin información (signo sorteado), con deriva y costes | 0 / 3 % / 0,27 | 0 / 4 % / 0,16 | 0,5 / 3 % / 0,43 |
| Nulo barajado conservando conteos, **sin** deriva | 1 / 7,5 % / 0,006 | 0 / 8 % / 0,004 | **0,5 / 5 % / 0,63** |
| Nulo barajado conservando conteos, **con** deriva del 6 % | 7 / 20 % / ~0 | 5 / 19 % / ~0 | **0 / 1,5 % / 0,80** |
| Regímenes de deriva plantados (Sharpe 3), 40 semillas | 62 / 100 % | 57 / 90 % | **92 / 98 %** |
| Lo mismo con la referencia de ADR-0005 | 0 / 0 % | 0 / 0 % | 0 / 0 % |

**Lo que dice.** Solo la rotación cumple el criterio (≤1 % a 0,01 y ≤5 % a 0,05, KS informado) en
los cuatro nulos, y además detecta mejor el efecto plantado (el 92 % frente al 62 % a 0,01),
porque la referencia ya no regala la deriva que la regla comparte con ella. La de ADR-0005 sigue
sin ver nada. El `xfail` de las moneda y permutación queda como fallo conocido y el de rotación
pasa. **Pendiente de Adrián:** elegir la rotación para H1–H5 antes de fijar la matriz (cambia la
huella: `medida.referencia_signo`). Efecto secundario a tener en cuenta: con la rotación, ganar
a la referencia pide acertar *cuándo* se está largo o corto, no solo tener más largos que cortos
en un activo que sube.

### 4. El descubrimiento
- Contraste por bloques de 20 días hábiles, 10.000 remuestreos, una cola, semilla registrada.
- **Candidata si:** Sharpe > 0,3 en las dos mitades del descubrimiento; q de Benjamini-Hochberg
  < 0,10 sobre las 7; el coste por debajo del **15 %** de la ganancia bruta (el mismo umbral de la
  fase 17, sin aflojarlo); y en positivo con el diferencial ×1,5.
- **«Ya mirada» (como §4b de la fase 17):** un activo de una hipótesis cuya familia tenga pruebas de
  selección sobre 2018 o después (en cualquier temporalidad, según `numeros`) va marcado; se mide y
  se puede elegir, pero P1-a se juzga con la cartera sin él.
- **Todo opcional:** Adrián ve las 7 con sus métricas del descubrimiento y la tabla de potencia, y
  elige **una** hipótesis para confirmar, o ninguna. La elección se commitea antes de abrir la
  confirmación. Si no elige, la confirmación no se abre.

### 5. La confirmación y las puertas
- La hipótesis elegida (su cartera, hasta 10 miembros como manda ADR-0063) se mide **una vez**, como
  una prueba del registro con sus miembros enlazados.
- **P1-a, «la cuenta que cobra» (la puerta principal):** p < 0,01 contra su referencia, con el swap
  de la ficha y con swap cero, **y** `forja fondeo` con el perfil de P0b (FXIFY Two Phase Classic de
  5.000) la da por apta, con el flotante intradía y el peor día con hueco de fin de semana a la vista.
- **P1-b, «el millón»:** solo si pasa P1-a; la escalera con empresas y límite de cuentas da con el
  Sharpe de la confirmación la probabilidad mínima de P0b (20 %).
- Sharpe de confirmación > 2 dispara una auditoría de artefactos antes de dar nada por bueno.
- Después de abrirla, todo lo demás es descriptivo; una repetición por error cuenta como segundo uso
  y se publican las dos.

### 6. La calibración
- Sobre el descubrimiento partido en 2011, con señales barajadas y 200 semillas, con la referencia
  nueva. Criterio (el de la fase 17): sin ventaja, el contraste no rechaza más del 1 % a p < 0,01 ni
  más del 5 % a p < 0,05; se informa también la prueba KS. Con ventaja: efecto plantado de Sharpe
  0,5, 0,8 y 1,2 en la cartera.
- **Índices:** partir 4 años en dos da tramos de 2 años; su calibración es ruido y se dice. Se
  calibran con el mismo criterio, pero el informe avisa de que su resultado no es fiable.
- **Tabla de potencia** (`docs/spot18/potencia.md`): por hipótesis, con la duración real de su
  confirmación, el Sharpe real que hace falta para pasar P1-a el 50 % y el 80 % de las veces.

### 7. Lo que hay que construir
- **Generador D1** (`core/banco/generador_d1.py`) para H1–H7 con nodos que ya existen
  (`indicador.roc`, `indicador.ema`, `indicador.sma`, `indicador.rsi`, `nivel.maximo_n`,
  `nivel.minimo_n`, `filtro.calendario` con `habil_mes`), caso conocido y prueba de lookahead por
  hipótesis. Si la revisión mensual de H1–H2 o las salidas de H4–H5 no se pueden expresar con lo que
  hay, es un nodo nuevo con sus pruebas, plantilla MQL, golden y paridad, y se para a avisar.
- **La referencia de signo al azar** en `medida_spot`, con su prueba (sin ventaja, p uniforme en un
  universo sintético con tendencia y costes).
- **El flujo** `forja spot-campana` generalizado: activos, temporalidad, fecha de confirmación y
  número de pruebas salen de la matriz (hoy están fijos a la fase 17 en `generador_spot.py` y
  `campana_spot.py`), y la matriz de la fase 18 son 7 carteras.

## Lo que hay que hacer, en orden

1. **ADR-0065 y este plan, aprobados por Adrián**, con sus tres decisiones: el universo, el límite al
   dólar y que P1-a pida pasar con y sin swap. ADR-0064 (comisión) también, que sigue en propuesta.
2. **Números** (`docs/spot18/numeros.md`): lo ya mirado desde 2018 por familia y activo; el coste
   frente al ATR en D1 de los 18 activos; el inicio fiable de cada uno; qué admite FXIFY.
3. **Generador D1**, la referencia de signo al azar y el flujo generalizado, con pruebas primero.
4. **Matriz y registro previo** en un commit, antes de cualquier medida.
5. **Tiempos, calibración y tabla de potencia.**
6. **Descubrimiento** y el informe para que Adrián elija.
7. **Confirmación**, una vez, si Adrián elige una hipótesis.

## Quién hace qué

| Trabajo | Quién |
|---|---|
| El plan, ADR-0065, revisar lo entregado | Opus (coordinador) |
| Generador, referencia nueva, flujo, calibración | Sonnet, con pruebas primero |
| Auditar antes de medir | auditor-hechos y auditor-diseno |
| Aprobar el plan y los ADR, elegir qué confirmar, el holdout y la demo | **Adrián** |

## Criterios de cierre

- [x] ADR-0065 y el plan aprobados (con el universo, el límite al dólar y el swap); ADR-0064 aprobado
- [x] `docs/spot18/numeros.md` con lo ya mirado por familia y activo, coste/ATR en D1, inicio fiable
  y lo que admite FXIFY
- [x] Generador D1 con caso conocido y prueba de lookahead por hipótesis
- [x] Referencia de la tendencia (rotación, §3b; sustituye al signo al azar) con su prueba de
  calibración sintética
- [x] Registro previo en un commit anterior a la primera medida
- [x] Calibración con su tabla y `docs/spot18/potencia.md`
- [x] Descubrimiento con su informe y la elección de Adrián (una hipótesis o ninguna); si la hay, la
  confirmación con P1-a (con y sin swap) y P1-b contestadas

## Resultado (2026-11-23)

- **Descubrimiento:** 0 candidatas de 7. La más cercana, H2 (momento de 3 meses), con Sharpe 0,29,
  p 0,06 y q 0,42; no pasaba las mitades, BH ni el coste.
- **Elección:** Adrián eligió H2 igualmente (`docs/spot18/eleccion.json`, commit `f616377`).
- **Confirmación (uso 1, pruebas 263537 y 263538 del registro):** 2018 al corte del holdout, 1.563
  días. Sharpe −0,21 con swap y −0,16 sin swap; p 0,72 en los dos contra la rotación (el informe la
  llama «signo», el nombre de la clave). La cuenta de 5.000 de FXIFY acaba en unos 3.790 $ y no es
  apta (pasa el 38 %, rompe una regla de pérdida más del 15 % de las veces, coste por pase por encima
  del primer pago).
- **P1-a: no. P1-b: no.** El momento de 3 meses de 2004–2017 no se sostuvo después: fue azar del
  descubrimiento, como anticipaba la tabla de potencia.
- **Consecuencia:** P1 no se cumple; la fase 19 (escalera y reto) no va. Tras dos campañas spot sin
  ventaja (416 reglas en H1 y 7 hipótesis fundadas en D1), el objetivo se replantea con Adrián. El
  tramo de 2018 en adelante queda usado para el momento de 3 meses en estas 10 divisas y el oro; el
  holdout sigue intacto.

Informe completo: `docs/spot18/campana-spot-d1.md`.

Resultados sobre datos pasados.

## Auditoría de la primera versión (2026-11-23)

Dos auditores (diseño; hechos) la revisaron. Lo que cambió:

- **La referencia no podía ver la ventaja de una tendencia** (conservaba la dirección): signo al azar
  para H1–H5 (§3).
- **El swap tenía el mismo fallo que el carry:** P1-a con y sin swap.
- **Juntar varias hipótesis rompía el límite de 10 miembros** de ADR-0063: se confirma una sola.
- **H8 fuera:** nodo caro y unos 60 fines de mes de datos.
- **El umbral de coste se había aflojado** del 15 % al 25 % después de ver la fase 17: vuelve al 15 %.
- **El stop de emergencia cambiaba las reglas publicadas:** fuera; el riesgo va por tamaño y límite al
  dólar, y `fondeo` enseña el peor día con hueco.
- **La expectativa era optimista:** pasar P1-a, del orden del 5 % o menos; P1-b, prácticamente
  inalcanzable.
- **Hechos corregidos:** los índices del almacén son otros (no SPC, DJI ni NDX: ES, NQ, USA30.IDX,
  GDAXI y los .IDX); la plata no está importada (fuera); el límite de 10 miembros está en
  `cartera_spot.py`; el flujo de la fase 17 no se reutiliza sin generalizarlo.
- **Un hallazgo del auditor que no se aplica:** decía que «último día hábil» mira el futuro. No es
  así: `habil_mes` se calcula por calendario, no por las barras (§2).

Resultados sobre datos pasados.
