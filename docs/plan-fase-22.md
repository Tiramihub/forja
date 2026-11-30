# Plan de la fase 22: stop y objetivo en un precio, para medir la CRT del oro

**Estado:** aprobado por Adrián (2026-11-25, «Apruebo todo»), con sus cinco decisiones (la fase 21 se
cierra como tabla descriptiva). Segunda versión. Lo pidió Adrián («Sí, escribe el
plan») tras las transcripciones de Jack's Backtesting. La primera versión pasó por los dos auditores
(diseño y hechos) y no se dio por buena. Esta incorpora sus correcciones (al final) y **no ha pasado
una segunda vuelta**. Va con ADR-0070 (propuesta).

## Por qué esta fase

- La regla **CRT en oro D1** (Jack's Backtesting, `docs/redes21/fichas/youtube/jack-crt-oro-d1.json`)
  está completa y es la de redes que mejor encaja con Forja: oro, D1, una operación al mes.
- Hoy no se puede montar. Le faltan **tres piezas**, y la especificación ya pide la primera (§5:
  «stop por estructura»):
  1. un stop en un precio que da el grafo (el extremo de una vela);
  2. un objetivo en un precio que da el grafo (la mitad de otra vela);
  3. no entrar si el objetivo queda a menos de la mitad del riesgo.
- **La aritmética no falta,** al contrario de lo que decía la ficha. Ya existen
  `matematica.operacion`, `matematica.constante`, `matematica.absoluto` y `matematica.min_max`. La
  ficha y la tabla de la fase 21 se corrigen.
- **Fuera:**
  - los cuatro bots de freqtrade y el objetivo en %;
  - los pivotes, el oscilador de volumen y el resto de piezas de otras fichas;
  - las órdenes pendientes con los nodos nuevos.

## Lo que se puede esperar, dicho antes

- **Lo más probable es un factor de beneficio cerca de 1 y un t cerca de 0.**
  - Es la mejor de unas 49.700 variantes que probó el autor: lo esperable al medirla fuera de su
    muestra es mucho menos de lo que dice.
  - Con una ventaja real de 0,1 R por operación y unas 170 operaciones, el t rondaría 1,2.
  - Solo si su cifra fuera cierta (unos 0,2 R por operación) el t rondaría 2.
- **Sus propias cifras no cuadran del todo:** un acierto del 53 % con un beneficio/riesgo de 1,5 da
  un factor de unos 1,7, no de 1,40. Puede ser por costes o por las salidas a los 3 días, que no
  llegan al objetivo ni al stop. Se dice en la tabla.
- **No se puede confirmar en ningún caso:** se publicó el 2026-11-19, después del corte del holdout
  del oro, y por la regla de la fase 21 (§4 de su plan, ADR-0069) va solo a la tabla y, si aguanta,
  al seguimiento hacia delante.
- **Lo que sí da:** medirla en 2004-2017, años que el autor no usó casi en su totalidad. Sus 10,5
  años muy probablemente acaban en 2026, aunque la ficha no lo dice.

## 1. Lo que se construye (solo esto)

| Pieza | Entradas | Parámetros | Qué hace |
|---|---|---|---|
| `salida.stop_nivel` | `orden`; `nivel_largo`, `nivel_corto` (**PRECIO**, las que pida la dirección, como en `orden.stop`) | — | Stop **en ese precio**, leído al cierre de la barra de la señal y fijo durante la operación |
| `salida.objetivo_nivel` | `orden`; `nivel_largo`, `nivel_corto` (**PRECIO**) | — | Objetivo en ese precio, igual |
| `guardian.rr_minimo` | `orden` | `minimo` (> 0) | Al llenar: si la distancia al objetivo es menor que `minimo` × la distancia al stop, no se entra |
| Salida `medio` de `nivel.dia` | — | — | (máximo + mínimo) / 2 del día, de tipo **PRECIO** |

**Reglas exactas (se escriben en el catálogo y en `docs/grafo.md`):**
- **Los niveles son PRECIO** (ADR-0013: un oscilador nunca alimenta un precio de stop).
  - Los dos stops de la CRT ya son PRECIO: el máximo y el mínimo de `nivel.dia` (anterior) y de
    `fuente.precio`.
  - El objetivo (la mitad de la vela 1) sale de la nueva salida `medio`. No hace falta cambiar el
    sistema de tipos.
- **Solo con `orden.mercado`.** Con `orden.stop` u `orden.limite` el grafo no valida. Llenar varias
  barras después y el OCO no tienen una semántica clara, y un EA no puede aplicar el beneficio/riesgo
  mínimo antes de llenar una pendiente.
- **El nivel se lee al cierre de la barra t,** como el resto del grafo, y la orden se llena en la
  apertura de t+1.
- **Si al llenar un nivel queda del lado equivocado,** la orden no entra. Es un **descarte nuevo,
  «nivel del lado equivocado»**, con su contador, separado de «orden sin nivel». Lado equivocado
  significa:
  - un largo con el stop en la entrada o por encima;
  - un objetivo en la entrada o detrás de ella.
- **El nivel mínimo de stops del bróker** se aplica como ya se hace: se aleja el stop y se cuenta el
  ajuste.
- **`guardian.rr_minimo`:**
  - Se evalúa con el precio real de llenado (ask en los largos, bid en los cortos), después del
    ajuste al nivel mínimo.
  - Es un descarte nuevo con su contador.
  - Necesita un stop y un objetivo en la misma orden; sin ellos, el grafo no valida.
  - Es un **nodo aparte** enganchado al puerto `orden`, no un parámetro de la orden. Así no cambia el
    hash de ningún grafo registrado ni añade un `input` a los EA de hoy.
- **Nada cambia para lo que existe:**
  - los modos nuevos se añaden sin tocar los de hoy, y `MOTOR_VERSION` no cambia;
  - una prueba recalcula los tres hashes (`hash_logica`, `hash_familia`, `hash_completo`) de todos
    los grafos del registro y de los papeles congelados (`papel-regla-8ec0ed1902fa014f`, el papel
    cripto), y tienen que salir idénticos;
  - las golden actuales y los EA de la suite de paridad tienen que salir idénticos, byte a byte.

**Cada pieza llega con** (CLAUDE.md, ADR-0040):
- **su prueba de lookahead:** cambiar el futuro no cambia ninguna operación anterior;
- **su plantilla MQL** (MQL5 y MQL4): el EA lee el nivel de la barra cerrada, pone el SL y el TP en
  ese precio y aplica el mínimo con el precio con que llena;
- **su golden,** que en una salida es el SL y el TP de cada operación, del motor frente al EA;
- **paridad real** con el Strategy Tester:
  - la CRT, en sus dos lecturas, entra en la suite;
  - con los datos del bróker (MetaQuotes-Demo, solo el tester en local) y el modo `como_tester`;
  - en un periodo con **al menos 100 operaciones**, unos 8 años de D1.

## 2. La medida de la CRT (descriptiva, para la tabla de la fase 21)

### Las lecturas, cerradas antes de medir

**Lo exacto del autor:**
- vela 1 con el cuerpo como mucho del 40 % de su rango;
- vela 2 que barre un extremo de la vela 1 sin tocar el otro y cierra dentro de la vela 1;
- entrada en la apertura de la vela 3, en contra del barrido;
- objetivo en la mitad de la vela 1;
- `rr_minimo` de 0,5;
- cierre a los 3 días.

**Cómo se lee cada pieza (una sola lectura salvo el stop):**
- **«Rompe un extremo»:** el máximo de la vela 2 por encima del máximo de la vela 1, estricto (igualarlo
  no es romperlo).
- **«Sin tocar el otro»:** igualar el otro extremo cuenta como tocarlo.
- **«Cierra dentro»:** un cierre estrictamente entre el mínimo y el máximo de la vela 1, con
  `logica.comparar` (`logica.dentro_rango` incluye los bordes).
- **El beneficio/riesgo mínimo,** con el precio de llenado. El autor dice «ese día no vamos a entrar»,
  es decir, en la entrada.
- **«3 días»:** tres barras D1 desde la entrada; se sale en la apertura de la cuarta (`salida.tiempo`,
  3 barras). Es lo que hacía en sus ejemplos con el tiempo del gráfico.
- **Una señal con una posición abierta** se ignora (`max_posiciones` 1 por lado, el valor por
  defecto). Largo y corto son dos órdenes.
- **El corte del día:** las 17:00 de Nueva York, el de la ficha del oro. Es también el de los
  servidores en GMT+2/+3, que son los habituales en oro con vela diaria. El autor no lo dice. Si un
  auditor da otro corte razonable, se decide **antes** de medir y se dice.
- **El stop tiene dos lecturas,** y se miden las dos:
  - **A (la regla que dicta):** «en el lado opuesto, el máximo o el mínimo de la vela número uno»;
  - **B (sus dos ejemplos en vivo):** «justo por encima del máximo del barrido», el extremo de la vela
    2, sin colchón, porque no da ninguno.

### Cuál de las dos es la principal, sin mirar resultados

- **Esto cambia la convención 1 de la fase 21** («dos lecturas, no montable»), escrita antes de leer,
  y así lo declara ADR-0070.
- **El cambio:** cuando dos lecturas difieren **en una sola pieza** y las dos se montan, se miden las
  dos.
  - Antes de medir, con datos que no incluyen ningún resultado, se elige la principal: la que más se
    acerca a lo que el autor da de su propia regla. Se comparan las señales al año (unas 12) y el
    beneficio/riesgo planeado medio (1,5), calculado en la señal con la distancia al objetivo y al
    stop.
  - La otra se publica también, como secundaria.
- **Se aplica a todas las fichas de la fase 21 con una sola pieza ambigua.** Ninguna otra cambia de
  estado, porque a todas les falta además otra pieza:
  - a Shen et al., la apertura por volumen;
  - a BinHV45, a EMASkipPump y a MACDStrategy, el ROI.

### Datos, costes y referencia

- **Datos:** XAUUSD de Dukascopy, de **2004-01-01** (el inicio fiable que fijó Adrián; en 2003 la
  cobertura es del 62 %) a **2018-01-01**: el descubrimiento del oro. El holdout no se toca.
  - **Base intrabarra M1:** en D1 muchas velas tocan a la vez el stop y el objetivo. Con base D1, el
    motor supondría el stop primero (§7).
  - Se publica cuántas barras tocaron los dos.
- **Costes:** los de la ficha:
  - el diferencial de las velas;
  - la comisión;
  - la financiación de los días que se tiene la posición.
- **Riesgo:** el 1 % por operación, con lotes exactos (ADR-0060). El factor de beneficio y la media en
  R no dependen del riesgo; su 5 % solo cambia el drawdown.
- **Referencia, la misma prueba que hace el autor:** entradas al azar con los mismos stops,
  objetivos, duración y lado. Son los gemelos de la suite (ADR-0005), con su semilla registrada.
  - Cada gemelo paga el coste medio en R de la regla (`coste_r`, como en la medida spot), para
    comparar lo mismo con lo mismo.
  - Se publican la media en R y el factor de beneficio de los gemelos (el autor da 0,90 de media y
    1,25 de máximo, en factor).
- **Por lado (ADR-0005):** largos y cortos por separado, y cada uno frente a sus gemelos. Con el oro
  subiendo de 2004 a 2011, el lado largo puede llevarse toda la cifra.

### Lo que se publica

- operaciones (por lado), factor de beneficio, media en R, acierto y beneficio/riesgo medio;
- años positivos, el peor drawdown al 1 % y la racha de pérdidas;
- el percentil frente a los gemelos;
- los descartes por motivo: nivel del lado equivocado, beneficio/riesgo mínimo y ajuste del stop;
- las barras que tocaron el stop y el objetivo;
- todo junto a lo que dice él.

**Número de pruebas en el registro:**
- 2 lecturas;
- más los gemelos de cada una;
- más la sin costes de cada una (como en la fase 21).

Todas descriptivas (`cuenta_seleccion` = falso).

## Lo que hay que construir

- `salida.stop_nivel`, `salida.objetivo_nivel`, `guardian.rr_minimo` y la salida `medio` de
  `nivel.dia`:
  - en `core/graph`: el catálogo y la validación (PRECIO, solo `orden.mercado`, el mínimo con stop y
    objetivo);
  - en `core/engine`: los modos de stop y de objetivo y los dos descartes nuevos;
  - en `core/mql`: el IR;
  - en `mql/templates`: las plantillas.
- El catálogo en `docs/grafo.md`.
- Los grafos A y B en `docs/redes21/grafos/` y el script de medida `docs/redes21/medir_crt.py`, con
  los gemelos.
- La ficha CRT, `jacksbacktest.md` y la tabla de la fase 21, corregidos: la aritmética sí existía.
- **Fuera:** la web (el lienzo verá los nodos por el catálogo), los bots de freqtrade, el objetivo en %
  y cualquier optimización de la CRT.

## Lo que hay que hacer, en orden

1. ADR-0070 y este plan, auditados y **aprobados por Adrián**, con sus decisiones.
2. **Las pruebas primero:**
   - lookahead;
   - lado equivocado y beneficio/riesgo mínimo, con sus contadores;
   - solo `orden.mercado` y solo PRECIO;
   - golden del SL y el TP;
   - los hashes del registro y de los papeles, idénticos;
   - las golden y los EA de la suite, idénticos.
3. El código del motor, del catálogo y del generador.
4. La paridad real de las dos lecturas en el Strategy Tester.
5. **El registro previo,** en un commit anterior a la primera medida:
   - los grafos A y B con su hash;
   - la elección de la principal, con sus señales al año y su beneficio/riesgo planeado.
6. La medida, la tabla de la fase 21 y el informe.
7. La batería local en verde y la fusión en `main`.

## Decisiones de Adrián

1. **La fase 21:** cerrarla ahora, como tabla descriptiva (la puerta del paso 0 está cerrada), y que lo
   que pases después vaya a su tabla sin reabrirla. O dejarla abierta y hacer esta como una parte de
   ella. Una fase a la vez (CLAUDE.md).
2. **Esta fase va antes de la escalera,** que pasa a la 23, y la operación a la 24.
3. **El cambio de la convención 1:** medir las dos lecturas cuando difieren en una sola pieza, con la
   principal elegida sin mirar resultados.
4. **El corte del día** (las 17:00 de Nueva York) y **la base M1.**
5. **El umbral para proponerte el seguimiento hacia delante:** las dos condiciones en la lectura
   principal:
   - factor de beneficio con costes por encima de 1;
   - media en R por encima del percentil 95 de sus gemelos, en los dos lados por separado.

   El seguimiento sería otra decisión tuya, con su registro previo.

## Criterios de cierre

- [x] ADR-0070 y el plan aprobados, con las cinco decisiones
- [x] `salida.stop_nivel`, `salida.objetivo_nivel`, `guardian.rr_minimo` y `nivel.dia.medio`, cada
  uno con su lookahead, su plantilla MQL y su golden (el golden del SL y el TP, en la paridad real)
- [x] Los tres hashes del registro y de los papeles congelados, idénticos (1.317 grafos); las golden y
  los EA de la suite, idénticos byte a byte
- [ ] Paridad real de A y B en el Strategy Tester (**aparcada**: decisión 1 del plan de la fase 23) (≥ 100 operaciones, `como_tester`, criterios de §11).
  **Pendiente:** el terminal arranca sin la cuenta guardada; Adrián tiene que entrar en MT5 con «Guardar
  contraseña». Los dos EA compilan sin errores ni avisos.
- [x] Registro previo (grafos, hashes y la elección de la principal) en un commit anterior a la medida
- [x] La CRT (A y B, por lado) en la tabla de la fase 21, con los descartes por motivo, las barras que
  tocan los dos y lo que dice el autor (`docs/fase22/informe.md`)
- [x] La ficha CRT, `jacksbacktest.md` y la tabla corregidos (la aritmética existía)
- [x] Número de pruebas anotado en el registro; batería local en verde (2.260) y fusión en `main`

## Auditoría de la primera versión (2026-11-25)

- **Hechos:**
  - La aritmética ya existía: `matematica.operacion`, `absoluto`, `min_max` y `constante`. Se quitan
    los dos nodos duplicados.
  - `lotes` no justificaba excluir `rr_minimo` del hash, porque es de `Config`, no del grafo.
  - El inicio fiable del oro es 2004-01-01, no 2003-05.
  - Las cifras del autor no cuadran entre sí.
- **Diseño:**
  - Niveles de tipo SERIE contra ADR-0013: ahora son PRECIO.
  - `rr_minimo` en la orden cambiaba los tres hashes de todo lo registrado: ahora es un nodo aparte.
  - La «medida doble» cambiaba la convención 1 sin decirlo: ahora se declara, se aplica a todas las
    fichas y la principal se elige sin mirar resultados.
  - Faltaban la base intrabarra, el control por lado de ADR-0005 y lecturas de la regla. Ahora están
    cerradas antes de medir.
  - Las pendientes quedan fuera.
  - El descarte del lado equivocado tiene su propio contador.
  - La paridad pide un mínimo de operaciones.
  - Los bots de freqtrade salen de la fase.
  - La expectativa se rehace: lo probable es un factor cerca de 1.
  - La cita de ADR-0061 era de ADR-0069.

Resultados sobre datos pasados.
