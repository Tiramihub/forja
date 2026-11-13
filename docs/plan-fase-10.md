# Plan de la fase 10: opciones binarias, medidas sin artefactos

**Estado:** aprobado (2026-11-12), con todas las propuestas.

## Por qué esta fase

La campaña de la fase 9 dejó dos lecciones:

1. **Hay efectos reales, pero el spread se los come.** 260 efectos se confirmaron en datos que no
   se usaron para encontrarlos, y solo 3 cubrían el coste (ninguno pasó la validación). Los que se
   repiten en más activos son de reversión a una barra en H1: tras una barra al alza, corto (24
   activos); tras 3 barras a la baja, largo (15); tras una estrella fugaz, largo (16).
2. **Medir sobre el bid mete artefactos.** Los efectos con más acierto (61-63 %) son el rollover:
   cortos a la hora del cierre diario, largos a la siguiente y el «sábado» (la barra del lunes tras
   el fin de semana). El bid cae porque el spread se dispara, no porque baje el precio. Nada de eso
   existe en un contrato que se liquida al precio medio.

Una **opción binaria** no paga spread: paga un porcentaje fijo si acierta la dirección al
vencimiento y pierde lo apostado si falla. Con un pago del 80 %, el punto de equilibrio es acertar
el 1 / 1,8 = **55,6 %** de las veces. Los efectos de reversión confirmados aciertan de media entre
el 52 % y el 55 % (medido en el bid de la fase 9): cerca, pero por debajo. Hace falta medirlos bien
(sobre el precio medio, con vencimientos cortos) y ver si combinar dos los sube por encima.

Es lo que Adrián opera a diario: Forja puede pasar sus reglas y las suyas propias por el mismo
filtro que usa con los bots.

**Lo que no entra:** ejecutar contratos o conectarse a un bróker de binarias (Forja solo mide), y
cualquier promesa: el resultado es un acierto sobre datos pasados frente a un punto de equilibrio.

## Qué queda hecho al cerrar la fase

1. **Medición sobre el precio medio** (bid + ask) / 2 en la radiografía y en la campaña: quita el
   rollover y el rebote del bid. La campaña gana una versión 2 de sus patrones; la de la fase 9 se
   queda como está.
2. **El contrato binario:** dirección, vencimiento (N barras) y pago. Entra en la apertura de
   *t + 1* (señal al cierre de *t*, como siempre) y se liquida al cierre de *t + N* sobre el precio
   medio. Su medida: el acierto frente al punto de equilibrio, con una prueba binomial a una cola, y
   el rendimiento esperado por contrato (acierto × pago − fallo).
3. **La campaña binaria:** los mismos patrones como grafos, el mismo descubrimiento (60 %) y la
   misma confirmación (40 %), con Benjamini-Hochberg sobre todo, pero con la medida del contrato y
   para varios vencimientos.
4. **Combinaciones de dos:** los patrones confirmados del mismo activo y temporalidad, de dos en dos
   (Y lógica), medidos con la misma disciplina. Cada combinación cuenta en la N.
5. **Evaluar una regla propia:** cualquier grafo del lienzo (una regla de Adrián) se mide como
   contrato binario, con su tramo de confirmación y su examen del holdout aparte, como los bots.
6. **Informe y web:** el embudo binario, el acierto de cada contrato frente al punto de equilibrio,
   y en el Quant Lab un modo «binaria» para cualquier señal.

## Lo que ya hay y se reutiliza

- La campaña entera (`core/campana`, `core/flujos/campana.py`): patrones como grafos, tramos,
  corrección global, registro, reanudación, informe y web.
- El Quant Lab (`core/quantlab`): estudio de una señal, permutación por hora, Šidák y tramos.
- El registro, el holdout por activo y su examen.

## 1. El precio medio

- `retorno_siguiente` y la radiografía pasan a medir sobre el medio: (bid + ask) / 2 en cada
  apertura y cierre. Los datos ya traen el ask (Dukascopy); sin ask, no se mide (como hoy en el
  motor).
- Versión 2 de los patrones de la campaña: es otra campaña, con su huella, y lo que mire suma a la
  N, como debe.

## 2. El contrato (`core/binarias/`)

- **Acierto:** el precio medio al cierre de *t + N* frente al de la apertura de *t + 1*, en la
  dirección del contrato. Un empate exacto se cuenta como pérdida (pregunta 3).
- **Punto de equilibrio:** 1 / (1 + pago).
- **Prueba:** binomial a una cola frente al punto de equilibrio (no frente al 50 %). Los contratos
  de una misma racha no son independientes: como en el Quant Lab, cuenta cada encendido de la señal
  y no cada barra en que sigue encendida.
- **Rendimiento esperado** por unidad apostada: acierto × pago − (1 − acierto).
- **Tasa base:** el acierto de entrar en todas las barras del mismo lado y vencimiento, para no
  tomar la deriva por ventaja (la idea del ADR-0005, adaptada).

## 3. La campaña binaria

- Los patrones de la campaña (versión 2), en las temporalidades y vencimientos de la pregunta 2.
- **Descubrimiento:** acierto en el primer 60 %, Benjamini-Hochberg sobre todos los patrones,
  vencimientos, activos y temporalidades, y estabilidad en tercios.
- **Confirmación:** una vez por hipótesis, en el 40 % siguiente; se queda si el acierto supera el
  punto de equilibrio con q < 0,05.
- **Sin estrategia MQL:** un contrato binario no es un EA. El resultado es la regla (el grafo), su
  acierto y su rendimiento esperado; se puede abrir en el lienzo.

## 4. Combinaciones de dos

- Solo entre patrones **confirmados** del mismo activo y temporalidad, con el mismo vencimiento y
  dirección, de dos en dos. Con 260 confirmados salen unas pocas centenas de parejas.
- Se descubren y confirman igual (la pareja nueva necesita su propia confirmación) y suman a la N.

## 5. Una regla propia

- `forja binaria <estrategia.json> --data EURUSD --tf M5 --vencimiento 3 --pago 0.8`: la señal de
  la orden del grafo, medida como contrato en el tramo anterior al corte (descubrimiento y
  confirmación) y anotada en el registro. El examen del holdout, aparte y una sola vez por activo.

## 6. Informe y web

- La pantalla de la campaña muestra el modo (spot o binaria) y, en binaria, el acierto frente al
  punto de equilibrio y el rendimiento esperado.
- En el Quant Lab, un modo «binaria» con vencimiento y pago.

## 7. Pruebas

- **Calibración:** sobre paseos aleatorios, ningún contrato confirmado por encima del punto de
  equilibrio; con un efecto plantado de acierto conocido (por ejemplo, el 60 %), lo encuentra.
- **El precio medio:** una serie con el spread disparado a una hora no da ningún patrón en esa hora
  (con el bid sí lo daba: es el caso del rollover).
- **El contrato:** acierto, empates, punto de equilibrio y rendimiento esperado con casos a mano;
  sin lookahead (el vencimiento nunca mira más allá de *t + N*).
- **Combinaciones:** solo entre confirmados, y cada una suma a la N.
- Determinismo y reanudación, como en la fase 9.

## Orden de trabajo

1. El precio medio en la radiografía y la campaña (paso 1), con su prueba del rollover.
2. El contrato binario y su calibración (paso 2).
3. La campaña binaria y las combinaciones (pasos 3 y 4).
4. La regla propia y el modo binaria del Quant Lab (paso 5 y parte del 6).
5. La campaña binaria de verdad, con su resultado en este documento.
6. La web.
7. Cierre con revisión y fusión en `main`.

## Preguntas antes de escribir código

1. **El pago.** Propuesta: **80 %** por defecto (punto de equilibrio del 55,6 %), configurable. ¿Qué
   pago te da tu bróker en los activos que operas?
2. **Temporalidades y vencimientos.** Propuesta: **M5 y M15**, con vencimientos de **1, 3 y 5
   barras** (de 5 minutos a 75 minutos). ¿Con qué vencimientos operas tú?
3. **Empates** (el precio de vencimiento igual al de entrada). Propuesta: cuentan como **pérdida**
   (lo más prudente); hay brókers que devuelven lo apostado.
4. **Activos.** Propuesta: los **28 pares de forex y el oro**, que son los que suelen ofrecer los
   brókers de binarias; los índices, solo si los operas.
5. **La campaña spot.** Propuesta: relanzarla también con el precio medio (versión 2), para ver qué
   queda sin el rollover.
6. **ADR.** Esto amplía el alcance de §1 y §16 (Forja es una plataforma de bots de MetaTrader): un
   ADR nuevo lo dice, y que Forja **mide** contratos binarios pero nunca los ejecuta.
7. **Sesiones.** Como siempre, con la revisión al cierre.

## Respuestas aprobadas (2026-11-12)

Todas las propuestas: pago del 80 % por defecto (configurable); M5 y M15 con vencimientos de 1, 3
y 5 barras; los empates cuentan como pérdida; los 28 pares de forex y el oro; relanzar también la
campaña spot con el precio medio; un ADR nuevo (el 0056) para el alcance; y las sesiones y la
revisión como siempre.

## Avance

- **Precio medio** (paso 1): la radiografía y la campaña miden el retorno de la barra sobre
  (bid + ask) / 2; las señales siguen saliendo del bid, como en el EA. El coste de la campaña spot
  pasa a ser medio spread al entrar y medio al salir (igual para los dos lados). Patrones v2. La
  prueba del rollover: el spread que se abre por los dos lados a las 23:00 daba un patrón sobre el
  bid y ninguno sobre el medio.
- **El contrato** (paso 2, `core/binarias`): entrada en la apertura de *t + 1*, vencimiento al
  cierre de *t + N*, empate = pérdida, prueba binomial a una cola frente al mayor de el equilibrio y
  la tasa base, rendimiento esperado. **Sin solapes:** no se abre un contrato hasta que vence el
  anterior. Lo destapó la revisión: con vencimientos de 3 o 5 barras, una señal frecuente abría
  contratos que se pisaban y la prueba binomial los contaba como independientes (valores p
  demasiado optimistas). La campaña binaria se paró y se relanzó antes de anotar nada en el
  registro; la huella lleva la versión del contrato.
- **Parejas, con hipótesis del descubrimiento** (no con confirmadas, como decía el plan): así la
  confirmación de la pareja usa datos que no tocó su selección. Con las confirmadas, sus dos patrones
  ya habrían pasado por el tramo de confirmación y la pareja saldría favorecida.
- **La regla de cada binaria confirmada** (también las parejas, con `juntar`) se guarda como grafo:
  se abre en el lienzo («Abrir en el lienzo») y se mide con `forja binaria`.
- **`forja binaria`**: una regla propia (un grafo con una orden de un lado) medida por tramos, con su
  examen del holdout aparte (`--examen`), una vez por activo y solo si antes del corte ya supera lo
  exigido. En el lienzo, el botón «Binaria» la mide sobre la versión guardada (1 barra, 80 %).
- **Calibración** en verde: sin nada que encontrar, ningún contrato confirmado; con una reversión
  plantada (cerca del 65 %), la encuentra y confirma solo donde está.

## La campaña binaria de verdad (2026-11-12)

`forja binarias` (huella `13a1d38e470ab2df`, 50 min): los 28 pares del forex y el oro, M5 y M15,
vencimientos de 1, 3 y 5 barras, pago del 80 % (equilibrio 55,6 %), hasta el corte del holdout de
cada activo.

| Etapa | Cuántos |
|---|---|
| Contratos mirados (patrón × vencimiento × dirección) | 25 056 |
| Hipótesis (por encima de lo exigido, tras Benjamini-Hochberg y estables) | 45 |
| Parejas de hipótesis medidas / que son hipótesis | 6 / 6 |
| Confirmadas en el tramo siguiente | 2 |
| Confirmadas con rendimiento esperado positivo | 2 |

Las 45 hipótesis y sus 6 parejas son casi todas M5 (44 de 51) y de reversión (momentum y señales:
RSI < 30 o > 70, la barra grande en contra), en los cruces del AUD y el NZD (NZDCAD 12, AUDNZD 11,
AUDCAD 9, GBPNZD 5). Las 5 del día de la semana son el jueves (4 en AUDJPY, 1 en GBPAUD). En confirmación, la mayoría se queda entre
el 56 y el 58 %: por encima del equilibrio, pero no lo bastante para pasar la corrección.

| Contrato | Descubrimiento | Confirmación | q | Rendimiento esperado |
|---|---|---|---|---|
| AUDNZD M5, barra grande a la baja + RSI < 30, largo a 3 barras | 60,6 % (2424) | 60,5 % (2002) | 0,0002 | +8,9 % |
| AUDJPY M15, jueves, corto a 3 barras | 64,3 % (574) | 63,2 % (383) | 0,04 | +13,7 % |

**AUDJPY «jueves» es un artefacto del rollover.** `filtro.calendario` cuenta el día en la hora del
servidor, así que el contrato entra en la primera barra del jueves del servidor, que son las
21:00 o 22:00 UTC del miércoles: el rollover del triple swap. En esa barra el spread es 2,4 veces
el normal (4,5 frente a 1,9 pb) y el precio medio se mueve porque el spread no se abre igual por
los dos lados. El precio medio quita la parte simétrica del rollover, pero no la asimétrica. Ningún
bróker de binarias liquida a esa cotización. No se lleva al examen.

**AUDNZD M5 es la que vale la pena mirar.** Entra con el spread normal (2,5 pb) y fuera de la
ventana del rollover acierta el 59,7 % en 3615 contratos: no depende de esa hora. Es una reversión
de muy corto plazo en un cruce que se mueve en rango, que la campaña spot no podía pagar (el
spread se come el movimiento) y que la binaria, con el pago fijo, sí aprovecha.

**Su examen del holdout (Adrián lo aprobó): superado.** `forja binaria` (carpeta
`binaria-2f77c70bc8f57540`) repite antes del corte lo de la campaña: 60,5 % en 4426 contratos
(p ≈ 1e-11). En el holdout de AUDNZD (desde el 2022-11-13) acierta el **61,0 % en 1424 contratos**
frente al 55,6 % exigido (la tasa base es el 50,0 %), p ≈ 1,7e-5, con un rendimiento esperado de
+9,8 % por contrato. Es la primera apertura del holdout de AUDNZD.

El primer intento se cortó por un fallo de Forja: con la carpeta en ruta relativa, el examen abría
el holdout y caía al anotar la prueba, antes de medir nada visible. La apertura quedó sin veredicto.
Arreglado: ahora todo lo que puede fallar va antes de abrir, y una apertura de la misma regla sin
veredicto se completa (es la misma medida, determinista) en vez de contar como otra. El veredicto
está en esa única apertura.

Lo que el examen no dice: la medida es sobre el precio medio de Dukascopy, y cada bróker de
binarias liquida a su propia cotización y con su pago. Antes de operarla, conviene comprobar el
pago real del bróker para AUDNZD a 15 minutos y que su cotización siga a la del mercado.

## La campaña spot sobre el precio medio (patrones v2)

`forja campana --procesos 4` (huella `b587fb3d1fea0fae`, 14 min). La comparación con la de la
fase 9, que medía sobre el bid:

| Etapa | Fase 9 (bid) | Fase 10 (medio) |
|---|---|---|
| Patrones mirados | 4330 | 4330 |
| Significativos (Benjamini-Hochberg global) | 485 | 389 |
| Hipótesis | 450 | 367 |
| Confirmadas | 260 | 144 |
| Cubren 1,5 veces el coste | 3 | 4 |
| Candidatas (robusta o moderada) | 0 | 0 |

Al pasar al precio medio desaparecen 116 confirmadas: eran el rebote del bid y el rollover. Las 4
que cubren el coste (EURUSD H4 a las 12:00, corto; USDJPY H1 a las 05:00, corto; USDJPY H1 tras 5
barras a la baja, largo; USDJPY H4 a las 04:00, corto) caen en la validación completa por el
rendimiento fuera de muestra. BTCUSDT y ETHUSDT no entran: tienen barras sin ask ni spread.

**Lo que dicen las dos juntas:** en spot, las reversiones cortas son reales pero no pagan el
spread. Como binaria, con el pago fijo, una de ellas (AUDNZD M5) sale por encima del equilibrio en
los dos tramos.

**Para una fase siguiente:** marcar como sospechoso cualquier contrato o patrón que entre con un
spread muy por encima de su mediana (como el de AUDJPY), o medirlo sin las barras del rollover.
Hoy hay que verlo a mano.

## Cierre de la fase 10 (2026-11-12)

| Criterio | Estado |
|---|---|
| Medición sobre el precio medio en la radiografía y la campaña (patrones v2) | Hecho |
| El contrato binario: acierto frente al equilibrio, prueba binomial y rendimiento esperado | Hecho |
| Campaña binaria con descubrimiento, confirmación, Benjamini-Hochberg y parejas | Hecho |
| `forja binaria` para una regla propia, con su examen del holdout aparte | Hecho |
| Calibración: sobre paseos aleatorios, ningún contrato confirmado | Hecho |
| Informe y web: embudo, contratos frente al equilibrio, botón «Binaria» en el lienzo | Hecho |

**Revisión de cierre:** 1 hallazgo, corregido: los contratos de 3 y 5 barras podían solaparse y la
prueba binomial los contaba como independientes (ver «Avance»). La campaña se relanzó antes de
anotar nada en el registro. Después, en el examen de AUDNZD, salió el de la ruta relativa (ver
arriba), también corregido y con su prueba. El examen spot (`forja examen`) tenía el mismo hueco: abría el holdout antes del backtest. Ahora mide primero y abre después, y completa una apertura sin veredicto de la misma combinación.

**Baterías:** Python 1412 en verde (con las pruebas de los dos exámenes cortados) (1 omitida: la calibración completa, solo a mano); web 119 pruebas, eslint (sin errores; el aviso de `PantallaCartera` viene
de la fase 6a) y tsc limpios; ruff, formato y mypy limpios. MT5 no hace falta: ni el generador ni
los nodos cambian, y el único cambio del motor (guardar el estado de `filtro.regimen` en la memoria
del mercado) lo cubren las pruebas golden de la batería.

**Queda para Adrián:** comprobar el pago y la cotización de su bróker para AUDNZD antes de operar
la regla; lo de siempre: aceptar la
actualización de MT5 (build 6316), MT4, Docker, Oracle y Telegram.

Resultados sobre datos pasados.
