# Plan de la fase 11: de la medida al bróker

**Estado:** aprobado (2026-11-12), con todas las propuestas.

## Por qué esta fase

La fase 10 terminó con dos lecciones:

1. **El precio medio no quita todo el rollover.** El contrato «AUDJPY jueves» se confirmó con un
   63 % de acierto y era un artefacto. Entraba a las 21:00 o 22:00 UTC del miércoles, con el spread
   2,4 veces el normal y abierto más por un lado que por el otro, y el precio medio se movía sin que
   el mercado lo hiciera. Lo encontré mirándolo a mano. Forja tiene que verlo sola.
2. **AUDNZD M5 superó su examen del holdout** (61,0 % en 1424 contratos frente al 55,6 %), pero
   medido sobre el precio medio de Dukascopy y con un pago supuesto del 80 %. Antes de operarla
   quedan tres dudas, y ninguna la resuelve más historia: qué paga de verdad el bróker, si su
   cotización sigue a la del mercado y si el efecto sigue vivo en los datos que vengan a partir de
   ahora. El holdout de AUDNZD ya está gastado: lo único limpio que queda es el futuro.

**Lo que no entra:** ejecutar contratos, conectarse a un bróker de binarias o avisar de señales en
vivo (ADR-0056: Forja mide, no opera). Y ninguna promesa: un seguimiento hacia delante también es
una medida, no una garantía.

## Qué queda hecho al cerrar la fase

1. **Vigilancia de la cotización:** Forja marca las barras con el spread anómalo y los contratos o
   patrones que dependen de ellas, y los mide también sin esas barras.
2. **Sensibilidad al pago:** para cada regla binaria, el pago mínimo con el que sale a cuenta y el
   mínimo con el que sigue superando la prueba.
3. **Seguimiento hacia delante:** una regla se congela en una fecha y se mide solo con los datos
   que lleguen después, con una prueba secuencial fijada de antemano que da el veredicto sin hacer
   trampa por mirar a menudo.
4. **Comparación con el bróker:** Forja lee el historial de operaciones que Adrián exporta de su
   bróker y lo compara con el precio de Dukascopy: la desviación de la cotización, si el resultado
   coincide, el pago real y el acierto de sus propias operaciones frente al punto de equilibrio.

## Lo que ya hay y se reutiliza

- El contrato binario, la campaña binaria y `forja binaria` (`core/binarias`,
  `core/flujos/binarias.py`); el examen del holdout ya no deja aperturas sin veredicto.
- La descarga de Dukascopy (`forja datos descargar`), que trae bid y ask en M1, y el almacén.
- El registro de pruebas, con sus tramos.
- **Sin nodos nuevos:** nada de esto entra en el grafo ni en el EA, así que no hay plantillas MQL
  ni pruebas de lookahead de nodos. Las medidas nuevas sí llevan su prueba de lookahead.

## 1. Vigilancia de la cotización (`core/binarias/cotizacion.py`)

- **Barra anómala:** su spread supera *k* veces la mediana de las medianas diarias del spread en los
  20 días anteriores (causal: solo mira hacia atrás), con *k* = 2 (pregunta 1). **Cambio al
  implementarla** (aprobado por Adrián): el plan comparaba con la misma hora de otros días, pero el
  rollover pasa cada día a la misma hora y se compararía consigo mismo; la prueba lo destapó. Con
  datos reales, la referencia diaria marca entre el 1 % y el 6 % de las barras (AUDJPY M15 4,4 %,
  AUDNZD M5 3,4 %, EURUSD M5 5,7 %, XAUUSD M15 1,1 %), casi todas en la hora 0 del servidor (el
  rollover) y en las de noticias.
- **Contrato sospechoso:** más del 20 % de sus contratos entran o vencen en una barra anómala. La
  campaña y `forja binaria` dan las dos medidas, con y sin esos contratos.
- **En la campaña binaria** (versión 3 del contrato): los contratos que tocan una barra anómala no
  se cuentan (pregunta 2). Es otra campaña, con su huella, y suma a la N.
- **En la campaña spot:** se marca, pero no se quita. Allí el spread ya se paga como coste, y la
  marca solo avisa de que el precio medio de esa barra no es fiable.

## 2. Sensibilidad al pago

- **Pago de equilibrio:** (1 − acierto) / acierto. Con el 61 % de AUDNZD sale un 64 %: cualquier
  pago por encima cubre el acierto sobre el papel.
- **Pago mínimo con prueba:** el menor pago con el que la prueba binomial frente al punto de
  equilibrio sigue dando p < 0,05. Es más exigente que el anterior y es el que importa.
- Una tabla del 70 % al 92 % en la pantalla de la regla y en `forja binaria`. Son funciones puras
  sobre los contratos ya medidos: no son pruebas nuevas.

## 3. Seguimiento hacia delante (`forja seguimiento`)

- `forja seguimiento nuevo <carpeta binaria-…>`: congela la regla (su grafo, activo, temporalidad,
  vencimiento y pago) en la fecha de la última barra del almacén, y fija de antemano cuántos
  contratos hacen falta para el veredicto. Queda en el registro antes de medir nada.
- `forja seguimiento`: descarga de Dukascopy los días nuevos de los activos que se siguen, mide los
  contratos posteriores a la congelación y guarda cada uno (hora, entrada, vencimiento y si gana).
- **Sin mirar antes de tiempo:** mirar el valor p cada semana y parar cuando sale bien es hacer
  trampa: con suficientes miradas, una regla sin ventaja acaba «superando». Por eso el seguimiento
  usa una **prueba secuencial de Wald**, fijada al congelar, que tiene en cuenta que se mira tras
  cada contrato (pregunta 3). Compara la hipótesis de no tener ventaja (el punto de equilibrio,
  55,6 %) con la de tener una que valga la pena (60 %). Da veredicto en cuanto cruza uno de sus dos
  límites, o «rechazado» al llegar a un tope de 800 contratos. Mientras tanto, el estado es «en
  curso».
- **Lo que da, simulado** (con un pago del 80 % y el tope de 800):

  | Acierto real | Superado | Contratos hasta el veredicto (mediana) |
  |---|---|---|
  | 55,6 % (sin ventaja) | 4 % | 245 |
  | 58 % | 29 % | 418 |
  | 61 % (lo del holdout) | 83 % | 344 |
  | 62 % | 92 % | 295 |

  AUDNZD M5 abre unos 7 contratos por semana, así que el veredicto llegaría en **unos 11 meses**.
  Es lento, y no hay atajo honesto: 61 frente a 55,6 es una diferencia pequeña.
- Cada actualización queda en el registro (tramo «adelante»). El veredicto es uno solo y tiene en
  cuenta la vigilancia de la cotización del paso 1.

## 4. Comparación con el bróker (`forja broker`)

- `forja broker importar <historial.csv>`: el historial de operaciones de Adrián, con un mapa de
  columnas (hora de apertura, activo, dirección, vencimiento, precio de entrada, precio de cierre,
  importe, pago y resultado), porque cada bróker exporta a su manera (pregunta 4). Se guarda en el
  almacén como un dataset más. Nunca se escribe en el bróker ni se le pide nada.
- **Lo que mide:**
  - la desviación del precio de entrada y de cierre del bróker frente al precio medio de Dukascopy
    en ese mismo minuto, en puntos básicos (el M1 del almacén);
  - si el resultado coincide: cuántas que el bróker dio por ganadas lo serían con Dukascopy, y al
    revés;
  - el pago real por activo y vencimiento;
  - el acierto de las operaciones de Adrián frente a su punto de equilibrio, con la prueba
    binomial: sus operaciones medidas como una regla más.
- Si el bróker se desvía de forma sistemática (cotización propia o pago bajo), la pantalla lo dice:
  una ventaja medida en Dukascopy no se traslada sin más a ese bróker.

## 5. Informe y web

- En la campaña binaria y en la pantalla de la regla: la marca de «sospechoso» con su porcentaje,
  las dos medidas (con y sin las barras anómalas) y la tabla del pago.
- Una pantalla de seguimientos: estado, contratos que lleva, acierto acumulado y fecha estimada del
  veredicto.
- Una pantalla del bróker: desviación de la cotización, coincidencia de resultados, pago real y
  acierto propio.

## 6. Pruebas

- **Cotización:** una serie sintética con el spread disparado y abierto más por un lado a una hora
  fija crea un contrato falso sobre el precio medio. Con la vigilancia sale marcado y, sin sus
  barras, desaparece. Sin picos, no se marca nada. La mediana es causal (sin lookahead).
- **Pago:** el pago de equilibrio y el mínimo con prueba, con casos calculados a mano.
- **Seguimiento:** solo cuentan los contratos posteriores a la congelación. Actualizar dos veces
  con los mismos datos no cambia nada. La prueba de Wald, calibrada por simulación: sin ventaja,
  como mucho un 5 % de «superado»; con un efecto plantado en los datos nuevos llega a «superado»,
  y sin él a «rechazado».
- **Bróker:** un historial construido desde el propio precio medio da desviación cero y coincidencia
  total; con un desplazamiento plantado, lo detecta. Un mapa de columnas incompleto se rechaza con un
  mensaje claro.
- **Calibración de la campaña v3:** sobre paseos aleatorios, ningún contrato confirmado (como en la
  fase 10).
- Determinismo, reanudación y la batería completa en verde antes de fusionar.

## Orden de trabajo

1. ADR-0057 y el cambio marcado en `docs/spec.md`.
2. La vigilancia de la cotización y su prueba del rollover asimétrico (paso 1).
3. La sensibilidad al pago (paso 2).
4. El seguimiento hacia delante (paso 3), y dejar AUDNZD M5 congelada y en marcha.
5. La comparación con el bróker (paso 4).
6. La campaña binaria v3 de verdad, con su resultado en este documento. Lo esperado es que AUDJPY
   jueves salga marcado y AUDNZD M5 no.
7. La web.
8. Cierre con revisión y fusión en `main`.

## Preguntas antes de escribir código

1. **Umbral del spread anómalo.** Propuesta: **2 veces** la mediana del spread de la misma hora en
   los 20 días anteriores. Con AUDJPY, la barra del rollover estaba en 2,4.
2. **En la campaña binaria, ¿quitar o solo marcar?** Propuesta: **quitar** los contratos que tocan
   barras anómalas (contrato versión 3) y decir cuántos se quitaron. Solo marcarlos dejaría pasar
   artefactos como el de AUDJPY hasta la confirmación.
3. **El seguimiento hacia delante.** Propuesta: la **prueba secuencial de Wald**, con un 55,6 %
   frente a un 60 %, un 5 % de falsos positivos, un 20 % de falsos negativos y un tope de 800
   contratos: unos 11 meses para AUDNZD M5. Si apuntas más alto (por ejemplo, un 62 %), llega antes,
   pero dejaría pasar como «sin ventaja» una regla que acierte de verdad el 59 o el 60 %.
4. **Tu bróker.** ¿Con cuál operas y deja exportar el historial (CSV o Excel)? Si me pasas un
   ejemplo con unas pocas filas, el mapa de columnas sale de ahí. Propuesta: un CSV genérico con el
   mapa de columnas en un fichero aparte, para que sirva para cualquiera.
5. **ADR.** El seguimiento y la comparación con el bróker amplían lo que Forja mide (§1 y §16). Un
   ADR nuevo lo dice, y repite que Forja no opera ni se conecta a ningún bróker de binarias. Leer un
   fichero que exportas tú no es conectarse.
6. **Sesiones.** Como siempre, con la revisión al cierre.

## Respuestas aprobadas (2026-11-12)

Todas las propuestas: el umbral de 2 veces la mediana (de la misma hora en la propuesta; al
implementarla pasó a la mediana diaria, ver §1); quitar los contratos
anómalos en la campaña binaria v3; la prueba de Wald (55,6 % frente a 60 %, 5 % y 20 %, tope de
800); ADR-0057; y las sesiones de siempre. Del bróker no hay todavía un ejemplo: se hace el CSV
genérico con el mapa de columnas aparte, y cuando Adrián pase unas filas se añade su mapa.

## Avance

- **Vigilancia de la cotización** (`core/binarias/cotizacion.py`): referencia diaria, causal (ver
  el cambio en §1). La campaña binaria pasa al contrato 3 (sin los contratos de barras anómalas).
  `forja binaria` da la medida con y sin ellas y la marca de sospechosa. En spot, la confirmación
  solo marca. La prueba: un rollover asimétrico plantado crea un contrato falso con un 75 % de
  acierto; sale marcado y, sin sus barras, no queda nada.
- **Sensibilidad al pago:** el pago de equilibrio, el mínimo con prueba y la tabla del 70 % al
  92 %, sobre los contratos ya medidos.
- **AUDNZD M5, medida otra vez** con la vigilancia (sin pruebas nuevas en el registro: la misma
  clave): el 14,2 % de sus contratos toca una barra de spread anómalo (no es sospechosa). Sin ellos
  acierta el 59,9 % en 3801 contratos (p ≈ 4e-8). Su pago de equilibrio es el 65,2 % y **el mínimo
  con el que sigue superando la prueba, el 69 %**. Medirla otra vez borraba su examen del holdout
  del fichero (el registro lo guardaba): arreglado, con su prueba.
- **Seguimiento hacia delante** (`forja seguimiento`): la prueba de Wald, calibrada por simulación.
  Los días nuevos se guardan en la carpeta del seguimiento y no en el almacén: un trozo suelto
  pasaría por el dataset más reciente del activo y lo tomarían todos los flujos. El tramo del
  registro es «fresco», que ya existía para los datos nuevos (no hizo falta uno «adelante»).
  **AUDNZD M5 congelada el 2026-11-06 (22:00 UTC) y en marcha:** con los datos del 9 al 12 de
  noviembre lleva 6 contratos, 4 aciertos (en curso); 3 más quedaron fuera por spread anómalo.
- **Comparación con el bróker** (`forja broker importar`): CSV con mapa de columnas
  (`docs/broker/`), coma decimal, zona horaria, beneficio neto o bruto, OTC aparte. Tampoco entra
  en el almacén como dataset (mismo motivo): se guarda en `data_store/broker/`. No va al registro
  de pruebas: no mide una estrategia, describe tus operaciones.
- **Web:** la cotización y el pago en la pantalla de la regla, las pantallas del seguimiento y del
  bróker, su lista bajo las campañas y la marca de «sospechosa» en la tabla de la campaña spot.

## La campaña binaria v3 de verdad (2026-11-13)

`forja binarias` (huella `e43b2aba3a9152b9`, 48 min), igual que la de la fase 10 pero sin los
contratos que entran o vencen en una barra de spread anómalo:

| Etapa | Fase 10 (contrato 2) | Fase 11 (contrato 3) |
|---|---|---|
| Contratos mirados | 25 056 | 25 054 |
| Hipótesis | 45 | 27 |
| Parejas medidas / que son hipótesis | 6 / 6 | 3 / 3 |
| Confirmadas | 2 | **1** |
| Con rendimiento esperado positivo | 2 | 1 |

- **AUDJPY jueves ya no se confirma.** Sin las barras del rollover, el «jueves» queda como
  hipótesis del descubrimiento en AUDJPY y GBPJPY, pero no pasa la confirmación. Lo que se vio a
  mano en la fase 10 ahora lo ve Forja sola.
- **AUDNZD M5 sigue:** barra grande a la baja + RSI < 30, largo a 3 barras. Acierta el 59,8 % en
  descubrimiento (2182 contratos) y el **60,0 % en confirmación (1619)**, frente al 55,6 %, con
  q = 0,005 y un rendimiento esperado de +8,0 % por contrato.
- Las 27 hipótesis siguen siendo de reversión en los cruces del AUD y el NZD (AUDNZD 10, NZDCAD 5,
  AUDCAD 4, GBPNZD 4): el efecto es de esa familia de cruces, no de un solo par. Ninguna más se
  confirma.
- Hay 18 hipótesis menos al quitar las barras anómalas: casi la mitad de lo que encontraba la v2
  dependía en parte de la cotización del rollover o de las noticias.

## Cierre de la fase 11 (2026-11-13)

| Criterio | Estado |
|---|---|
| Vigilancia de la cotización: barras anómalas, contratos sospechosos y la medida sin ellas | Hecho |
| Sensibilidad al pago: pago de equilibrio y pago mínimo con la prueba | Hecho |
| Seguimiento hacia delante con la prueba de Wald, y AUDNZD M5 en marcha | Hecho |
| Comparación con el historial que exporta Adrián de su bróker | Hecho (falta su mapa real) |
| Campaña binaria v3 sin los contratos de barras anómalas, con su calibración | Hecho |
| Informe y web | Hecho |

**Revisión de cierre:** 3 hallazgos, todos corregidos.
1. La referencia de «la misma hora» no podía marcar el rollover (se compara consigo mismo). Lo
   destapó la prueba y Adrián aprobó la referencia diaria.
2. Medir otra vez una regla binaria borraba su examen del holdout del fichero.
3. Un fallo de la descarga paraba `forja seguimiento` (y `forja broker`) con un error crudo en vez
   de avisar y seguir.

**Una limitación conocida:** el seguimiento fija lo exigido al congelar (el punto de equilibrio o la
tasa base de antes, el mayor). Si en los meses siguientes el activo sube mucho, un largo podría
ganar por la deriva. Con contratos de 15 minutos la deriva es despreciable (la tasa base de AUDNZD
es el 50,0 %), pero conviene saberlo.

**Baterías:** Python 1433 en verde (1 omitida: la calibración completa, solo a mano); web 121 pruebas, eslint (sin errores) y tsc limpios; ruff, formato y
mypy limpios. MT5 no hace falta: no hay nodos nuevos ni cambios en el generador ni en el motor.

**Queda para Adrián:**
- Pasarme unas filas del historial de su bróker para dejar su mapa de columnas y la primera
  comparación de verdad.
- Lanzar `forja seguimiento` de vez en cuando (por ejemplo, cada semana) para que AUDNZD M5 avance.
- Lo de siempre: aceptar la actualización de MT5 (build 6316), MT4, Docker, Oracle y Telegram.

Resultados sobre datos pasados.
