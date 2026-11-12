# Plan de la fase 9: del hallazgo a la estrategia

**Estado:** aprobado (2026-11-12), con todas las propuestas.

Forja tiene todas las piezas para buscar una ventaja: la radiografía de mercado (14 secciones, con
Benjamini-Hochberg y estabilidad en tercios), el Quant Lab, «Recrear como EA», la validación
completa y el examen del holdout. Lo que no tiene es **la cadena que las une**. Hoy cada pieza se
lanza a mano, activo por activo, y la búsqueda de verdad apenas ha empezado: en el registro hay 18
pruebas. Las 1021 validaciones del almacén son la calibración con estrategias **al azar**, que
deben salir rechazadas y salen rechazadas.

Esta fase cambia el orden de la búsqueda. Hasta ahora se probaban combinaciones de indicadores.
Ahora primero se busca **dónde se comporta raro el mercado**, se confirma en datos que no se
usaron para encontrarlo y solo entonces se construye una estrategia mínima sobre eso, con pocos
grados de libertad. Menos búsqueda y más hipótesis: es la mejor defensa contra el sesgo de
selección (§16).

Si se aprueba, se añade la fase 9 a §15 con su ADR (el 0054).

## Qué queda hecho al cerrar la fase

1. **Campaña de radiografías:** la radiografía de todos los activos del almacén en las
   temporalidades elegidas, lanzada de una vez, en paralelo y reanudable.
2. **Descubrimiento y confirmación separados:** los patrones se buscan en la primera parte del
   tramo anterior al corte y se confirman, una sola vez cada uno, en la parte siguiente.
3. **Corrección sobre toda la campaña:** Benjamini-Hochberg sobre todos los patrones de todos los
   activos, no activo por activo.
4. **De la hipótesis al grafo:** cada patrón confirmado y que cubre costes se convierte en una
   estrategia mínima con parámetros congelados, sin optimizar.
5. **Validación de esas estrategias** con la suite completa, incluido el control de beta
   (ADR-0005). Las que pasen quedan como **candidatas al examen**.
6. **El informe de la campaña:** el embudo completo (mirados, significativos, confirmados, cubren
   costes, validados, candidatos), en JSON, HTML y una página en la web.

**Lo que no entra:** abrir el holdout por la campaña (el examen sigue siendo una decisión aparte,
candidato a candidato; pregunta 5), optimizar los parámetros de los patrones (eso devolvería los
grados de libertad que esta fase quiere quitar) y combinar varios patrones en una estrategia (eso
puede ser una fase posterior, cuando haya patrones confirmados).

## Lo que ya hay y se reutiliza

- `core/quantlab/mercado.py`: `analizar(m, regimen)` da los patrones con su n, ventaja frente al
  resto, acierto, p de Welch, q de Benjamini-Hochberg y estabilidad en tercios.
- `core/flujos/quantlab.py`: `analisis_mercado` ya anota cada patrón como prueba `quantlab` en la
  familia del mercado; `mercado_hasta_corte` corta antes del holdout; `coste_ida_vuelta` da el
  coste de la ficha.
- `core/flujos/validar.py`: `validar_en_almacen` (embudo, walk-forward, beta, DSR, PBO, azar,
  Monte Carlo, multiactivo) y `examinar_en_almacen`.
- Nodos: `filtro.horario`, `filtro.dia_semana`, `filtro.regimen`, `logica.comparar`,
  `logica.hace_n`, `logica.barras_desde`, las salidas por tiempo y el stop por ATR.
- La cola local (`workers/cola_redis.py` o `procesos`) para repartir el trabajo.
- El almacén: 37 símbolos en M1 (28 pares de forex, oro, 6 índices y 2 cripto). Todas las
  temporalidades salen de ahí.

## 1. La campaña (`core/campana/`, `forja campana`)

- **Entrada:** una lista de activos y temporalidades (por defecto, la de la pregunta 1) y una
  semilla. Su huella (activos, temporalidades, datasets, cortes, reparto y versión del motor)
  identifica la campaña: relanzarla con lo mismo reanuda la que hay, sin contar dos veces.
- **Por cada activo y temporalidad:** el mercado hasta el corte del holdout, partido en
  **descubrimiento** (la primera parte) y **confirmación** (la siguiente; reparto en la pregunta 3).
  La radiografía corre **solo sobre el descubrimiento**.
- Cada paso deja su resultado en `resultados/campana-<huella>/`. Si se corta, sigue por donde iba.
- **CLI:** `uv run forja campana [--activos ...] [--tf H1 H4] [--procesos N]`, y su trabajo de tipo
  `campana` en la API.

## 2. Corrección sobre toda la campaña

- La radiografía corrige hoy dentro de un activo. Al mirar unos 80 patrones en 37 activos y dos
  temporalidades son unas 5000 pruebas: corregir activo por activo dejaría pasar decenas de
  falsos hallazgos.
- **Benjamini-Hochberg global** sobre los p de todos los patrones de la campaña (q < 0,05), además
  de la estabilidad en tercios que ya exige la radiografía.
- **Coherencia entre activos**, como información y no como filtro: el mismo patrón con el mismo
  signo en activos parecidos (por ejemplo, la misma hora en los pares con USD) se agrupa y se
  enseña junto. No suma significación, porque esos activos están correlacionados.

## 3. Confirmación

- Cada patrón que sobrevive al paso 2 es una **hipótesis**: grupo, dirección (el signo de la
  ventaja) y horizonte. Se anota en el registro **antes** de mirar la confirmación.
- Se mide **una sola vez** en el tramo de confirmación, con el mismo test (Welch frente al resto),
  a una cola en la dirección del descubrimiento. Benjamini-Hochberg sobre las hipótesis
  confirmadas.
- Una hipótesis que se confirma con el signo cambiado cuenta como no confirmada.

## 4. Costes

- La radiografía mide retornos brutos. Muchos efectos de hora o de día son más pequeños que el
  spread.
- Una hipótesis confirmada solo pasa si su ventaja **en la confirmación** cubre el coste de ida y
  vuelta de la ficha (`coste_ida_vuelta`) con margen: ventaja ≥ 1,5 × coste (pregunta 4).

## 5. De la hipótesis al grafo (`core/campana/plantillas.py`)

- Una plantilla por tipo de patrón. La condición de entrada es la del grupo: la hora, el día, el
  mes, el gap, la racha, la vela, el RSI, la divergencia, la volatilidad o el régimen. La
  dirección es la de la ventaja. Señal al cierre de t y entrada en la apertura de t + 1, como
  siempre.
- **Salidas:** por tiempo al horizonte que midió la radiografía, más un stop por ATR para la regla
  G09 (pregunta 6). Lote fijo de 0,01.
- **Parámetros congelados:** los de la radiografía (por ejemplo, gap > 0,5 ATR o RSI < 30), sin
  rango optimizable. Cada estrategia cuenta como una prueba en su familia.
- **Nodo nuevo `filtro.calendario`:** mes y día del mes, para los patrones de la sección
  calendario, que hoy no tienen nodo. Llega con su prueba de lookahead, su plantilla MQL y una
  referencia de paridad nueva (la 46).
- El grafo sale del catálogo de nodos, así que es el mismo que exporta el generador MQL: una sola
  fuente de verdad.

## 6. Validación y embudo

- Cada estrategia pasa por `validar_en_almacen` con la configuración de siempre, incluido el
  control de beta: un largo en un índice los lunes puede ser solo la deriva del índice.
- **Lo que hay que saber:** la validación mira todo el tramo anterior al corte, también la parte
  de descubrimiento. Por eso la confirmación del paso 3 es la prueba limpia, y la validación añade
  costes reales, walk-forward, Monte Carlo, multiactivo y beta. El holdout sigue sin tocar.
- **Candidatas al examen:** las que salen «robusto» o «moderado» (las que pasan todas las capas). La campaña se para ahí.

## 7. El informe y la web

- `campana.json` e `informe.html`: el embudo con los números de cada etapa, la tabla de hipótesis
  (activo, patrón, dirección, ventaja en descubrimiento y en confirmación, q, coste, veredicto de
  la validación) y los grupos coherentes entre activos.
- **Web:** una página «Campañas» en Resultados, con el embudo y la tabla, y un enlace de cada
  candidata a su validación y a abrirla en el lienzo (pregunta 7).
- Sale la nota de siempre, una sola vez: «Resultados sobre datos pasados».

## 8. Pruebas

- **Calibración de la campaña** (la prueba principal): sobre 20 series sintéticas de paseo
  aleatorio, toda la cadena da como mucho un 5 % de hipótesis confirmadas, más tres desviaciones
  binomiales. Con un efecto plantado (una hora con sesgo) en algunas series, lo encuentra, lo
  confirma y su estrategia pasa la validación.
- **Sin fugas:** la radiografía de la campaña no lee la confirmación (cambiar la confirmación no
  cambia el descubrimiento), y nada lee después del corte.
- **Corrección global:** con p conocidos, el BH de la campaña coincide con el de referencia (el de
  scipy).
- **Plantillas:** cada tipo de patrón da un grafo válido (G01-G11) cuyas entradas en el motor caen
  justo en las barras del grupo de la radiografía, una barra después.
- **Determinismo y reanudación:** la misma campaña da el mismo resultado; cortarla y relanzarla da
  lo mismo que lanzarla entera, y el registro no cuenta dos veces.
- **`filtro.calendario`:** lookahead, plantilla MQL, compilación y paridad real (referencia 46).
- La web, con su prueba de la página.

## Orden de trabajo

1. La campaña con descubrimiento y confirmación separados, más la corrección global (pasos 1 a 3).
2. Costes y plantillas, con `filtro.calendario` y su paridad (pasos 4 y 5).
3. Validación en lote, embudo e informe (pasos 6 y 7, sin la web).
4. Calibración de la campaña. Si no pasa, no se sigue.
5. **La campaña de verdad** sobre el almacén, con su resultado en este documento.
6. La página web.
7. Cierre con revisión y fusión en `main`.

## Preguntas antes de escribir código

1. **Activos.** Propuesta: los 37 del almacén (28 de forex, oro, 6 índices, BTC y ETH). Más
   activos dan más sitios donde mirar, y la corrección global paga ese precio.
2. **Temporalidades.** Propuesta: **H1 y H4**. M15 tiene costes que se comen casi cualquier efecto
   de una barra; D1 tiene pocas barras para las secciones de hora.
3. **Reparto del tramo anterior al corte.** Propuesta: **60 % descubrimiento y 40 %
   confirmación**, por tiempo.
4. **Margen sobre el coste.** Propuesta: la ventaja en la confirmación ≥ **1,5 × el coste** de ida
   y vuelta.
5. **El examen del holdout.** Propuesta: la campaña **no lo abre**. Cada candidata se examina
   cuando tú lo digas, una a una, y el uso queda registrado por estrategia y por activo, como
   siempre.
6. **Salidas de las estrategias.** Propuesta: salida por tiempo al horizonte medido (una barra en
   casi todos los patrones) y stop de **2 ATR**.
7. **La web.** Propuesta: una página sencilla con el embudo y la tabla. La alternativa es solo la
   CLI y el informe HTML.
8. **Sesiones.** Propuesta: como siempre, una sesión por bloque del orden de trabajo, con la
   revisión al cierre.

## Respuestas aprobadas (2026-11-12)

Todas las propuestas: los 37 activos del almacén; H1 y H4; 60 % de descubrimiento y 40 % de
confirmación, por tiempo; ventaja en la confirmación ≥ 1,5 × el coste; la campaña no abre el
holdout (cada candidata se examina cuando Adrián lo diga); salida por tiempo al horizonte medido y
stop de 2 ATR; una página web sencilla; y las sesiones y la revisión como siempre.

## Avance

- **`filtro.calendario`** (paso 2): hora, día de la semana, mes o día del mes del bróker, de esta
  barra o de la siguiente (su apertura más el periodo, la misma cuenta que hace el EA con la hora
  del servidor). Lookahead, plantilla MQL, golden contra MT5 y la referencia **46** con
  compilación y paridad real en verde a la primera.
- **Los patrones como grafos** (`core/campana/patrones.py`): 73 en H1 y 55 en H4. La campaña mide
  el retorno de la barra siguiente donde la señal del grafo es cierta, y la estrategia entra en esa
  barra: lo medido y lo operado salen del mismo grafo. **Fuera:** los gaps (se saben en la apertura
  de la barra que miden: con la entrada en *t + 1* no se pueden operar) y las divergencias del RSI
  (el catálogo no tiene el mínimo móvil de una serie).
- **Salida de las plantillas:** se mantiene la posición mientras la barra siguiente siga en el
  grupo y sale en la primera que no lo está. Con la salida fija a una barra, en un grupo de barras
  seguidas (todo un martes) el motor no puede volver a entrar en la misma apertura en que sale y
  operaba la mitad de lo medido (lo destapó la prueba de las plantillas). En un grupo de una barra
  es la salida por tiempo a una barra de la respuesta 6; en uno largo, paga un solo coste.
- **Candidatas:** «robusto» o «moderado», los veredictos que pasan todas las capas.
- **La N:** cada patrón mirado es una prueba de selección en la familia de la campaña, y cada
  estrategia enlaza su familia con ella (ADR-0051): su Deflated Sharpe cuenta toda la búsqueda.
- **Calibración** (paso 4, en verde): con 20 paseos aleatorios, ninguna hipótesis confirmada que
  cubra costes; con una hora plantada al alza y otra a la baja, las encuentra y confirma en las
  series que las tienen y en ninguna otra; con una reversión tras una racha, además su estrategia
  pasa la validación completa («moderado»).
- **Choque con el control de beta (ADR-0005), resuelto con el ADR-0055.** La validación comparaba
  cada estrategia de un solo lado con «entrar todos los días a la misma hora del mismo lado», y el
  azar se estratificaba por hora. En un patrón de calendario esa comparación es la propia
  estrategia y salía «deriva del activo» por construcción (51 de los 73 patrones en H1). Adrián
  eligió un ADR nuevo: en las reglas de **calendario puro**, la referencia es entrar en cada barra
  del mismo lado y el azar se estratifica solo por trimestre. La calibración lo comprueba en los
  dos sentidos: la hora plantada pasa el control y una deriva plantada sigue rechazada.
- **Queda abierto (para Adrián): la sensibilidad en las reglas de calendario.** La sensibilidad
  (ADR-0004) mueve también la hora un ±20 % (las 14 pasan a ser las 11 o las 17, otra hipótesis),
  así que una regla de una sola hora o de un solo día sale «frágil» aunque su efecto sea real. Se
  le preguntó; la pregunta se cortó al cerrarse la sesión y no hubo respuesta, así que **no se ha
  tocado**: aflojar una regla de validación es decisión suya. Con esas coordenadas fijas (y el stop
  y lo demás moviéndose), la hora plantada sale «moderado». Está en el ADR-0055.
- **Coste del corto al salir.** La primera campaña de verdad dio 13 hipótesis que cubrían el
  coste, y 11 eran cortos en la última hora antes del cierre diario del bróker (23:00 en H1, 20:00
  en H4), sobre todo en cruces del CHF y el NZD: el bid cae porque el spread se dispara, no porque
  baje el precio. El filtro cobraba el spread de la **entrada**; un corto paga el de la **salida**.
  Ahora el coste depende del lado y es la media, no la mediana (NZDCHF 23:00: 5,9 pb brutos frente
  a 18,6 pb de spread al salir). El arreglo endurece el filtro, así que no favorece a nada de lo
  ya visto. La confirmación se repitió con la misma prueba sobre los mismos datos (el registro no
  suma: misma clave); la anterior queda guardada como `confirmacion.antes-del-coste-al-salir.json`.
- **La web:** «Campañas» en Resultados (también las lanzadas desde el CLI), la pantalla de la
  campaña con el embudo, las hipótesis, los grupos coherentes y «Abrir en el lienzo» (guarda la
  estrategia en el proyecto «Campañas»), y la pestaña «Campaña» en Datos para lanzarla.
- **BTC y ETH** no entran: sus datos de Binance no traen ask ni spread, y la campaña no tiene un
  spread fijo. Quedan avisados en el informe.

## La campaña de verdad (2026-11-12)

`uv run forja campana --procesos 4` sobre los 37 activos del almacén en H1 y H4, hasta el corte del
holdout de cada uno (35 con datos válidos), en unos 9 minutos más el descubrimiento.

| Etapa | Cuántos |
|---|---|
| Patrones mirados | 4330 |
| Significativos tras Benjamini-Hochberg (toda la campaña) | 485 |
| Hipótesis (significativas y estables en tercios) | 450 |
| Confirmadas en el tramo siguiente | 260 |
| Cubren 1,5 veces el coste | 3 |
| Validadas | 3 |
| **Candidatas al examen** | **0** |

- Las tres que cubrían el coste (EURUSD H4 corto a las 12:00, USDJPY H1 largo tras 5 barras a la
  baja, USDJPY H4 corto a las 04:00) caen en el embudo de la validación por el rendimiento fuera de
  muestra: Sharpe 0,11, 0,42 y −0,43 frente al 0,5 que pide. No llegaron al control de beta.
- **Lo que sí hay, sin cubrir costes:** 260 efectos confirmados en datos que no se usaron para
  encontrarlos. Los que se confirman en más activos son de reversión a una barra en el forex en H1:
  tras una barra al alza, corto (24 activos); tras 3 barras a la baja, largo (15); tras una
  estrella fugaz, largo (16); tras un martillo, corto (15). Les siguen los cortos de la hora del
  rollover (23:00 en 15 activos, la sesión de cierre en 14, H4 20:00 en 12), que son el spread y no
  el precio. Los de reversión son más pequeños que el spread y pueden ser en parte el rebote del
  bid entre barras: con costes no se pueden operar tal cual. Son el material de una fase posterior
  (combinarlos, mantenerlos más barras u operar donde el spread es menor), siempre con la misma
  disciplina.
- Todo cuenta en el registro: 4330 pruebas de selección en la familia de la campaña, que heredan
  las tres estrategias validadas.

## Cierre de la fase 9 (2026-11-12)

| Criterio | Estado |
|---|---|
| Campaña de radiografías sobre los activos del almacén, reanudable | Hecho |
| Descubrimiento y confirmación separados, con Benjamini-Hochberg sobre toda la campaña | Hecho |
| Hipótesis confirmadas que cubren costes, convertidas en estrategias mínimas sin optimizar | Hecho |
| `filtro.calendario` con lookahead, plantilla MQL, golden y paridad real (ref. 46) | Hecho |
| Validación de esas estrategias e informe con el embudo, en la CLI y en la web | Hecho |
| Calibración: sobre paseos aleatorios, como mucho un 5 % de hipótesis confirmadas | Hecho |

**Revisión de cierre:** 5 hallazgos, todos corregidos. Una validación que fallaba quedaba guardada
y no se reintentaba; el filtro de costes cobraba a los cortos el spread de la entrada (ver arriba);
el descubrimiento convertía cualquier excepción en un aviso (ahora solo los errores de datos);
código muerto; y las etiquetas del embudo copiadas en la CLI y el informe.

**Baterías:** Python 1393 en verde (1 omitida: la calibración completa, solo a mano); web 117;
ruff, formato y mypy limpios. MT5, una a una: 117 pruebas (compilación de las 46 referencias,
golden de los nodos con la familia nueva, modelos y paridad real) en verde; una cayó la primera vez
porque el terminal se cerró sin exportar las barras (el actualizador de MT5 sigue pendiente) y pasó
al repetirla.

**Queda para Adrián:** la sensibilidad en las reglas de calendario (arriba); y lo de siempre:
aceptar la actualización de MT5 (build 6316), MT4, Docker, Oracle y Telegram.

Resultados sobre datos pasados.
