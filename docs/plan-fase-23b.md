# Plan de la fase 23, parte B: las salidas de los autores, estructuradas

**Estado:** aprobado por Adrián (2026-11-29, «Apruebo todo»), con sus seis decisiones. Segunda versión. Lo pidió Adrián («Ampliar las
salidas») tras el paso 0 de la fase 23 (`docs/bots23/paso0.md`). La primera versión pasó por los dos
auditores y no se dio por buena. Esta incorpora sus correcciones (al final) y **no ha pasado una
segunda vuelta**. Va con ADR-0072 (propuesta), que **cambia ADR-0071** en el umbral de las piezas.
Es una parte de la fase 23: la medida de los bots espera a que cierre.

## Por qué

- **El piloto mostró que la vía determinista aprobada solo monta entradas.** El esquema de fichas y el
  generador de la fase 15 se hicieron para binarias, que no tienen salida. En el esquema, `salida`,
  `stop` y `objetivo` son un objeto de texto que «no se usa en esta fase».
- **En freqtrade la salida es media estrategia.** De las 495 únicas:
  - 475 tienen ROI: 202 de un tramo y 273 escalonadas;
  - 454 de esas 475 tienen 6 escalones o menos.
- **En los ficheros de freqtrade que quedan dentro del triaje:**
  - el trailing está activado en 121;
  - `ignore_roi_if_entry_signal` (o `_buy_`), en 84;
  - `exit_profit_only` (o `sell_`), en 41;
  - `use_custom_stoploss`, en 81, que seguirá casi siempre sin poder montarse.
- **El umbral de ADR-0071** (una pieza, solo si es el único bloqueo de al menos 30 estrategias):
  - Contadas por separado, ninguna lo pasa: el ROI y el trailing, unas 26 cada una.
  - **Contadas como una sola pieza, «las salidas del autor», sí.** En el piloto, entre 8 y 9 de 57
    fichas solo tienen bloqueos de salida y ninguna ambigüedad. Extrapolado a las 732 de dentro, son
    más de 100, casi todas freqtrade.
  - ADR-0072 cambia ADR-0071 en eso: las salidas cuentan como un paquete, por la cifra.

## Lo que se puede esperar, dicho antes

- **Una cota:** con las salidas, unas 8 o 9 de 57 fichas pasan a poder montarse.
  - Es optimista: el piloto es el mismo con el que se diseñaron las piezas. Por eso la estimación
    buena sale de una muestra nueva (paso 3 de §2).
  - El resto sigue bloqueado sobre todo por indicadores que no están (21 de 57) y por ambigüedades (35
    de 57).
- **Lo más probable después:** una tabla con unas decenas más de filas de freqtrade en M5, casi todas
  negativas con costes (como la fase 21 en M5 y M15) y sin inferencia (la puerta de potencia está
  cerrada).
- **Gekko, Zenbot y WolfBot casi siempre salen por señal contraria,** que ya existe. Ganan poco con
  esta parte y no se releen.

## 1. La semántica: la de Forja, no la del backtest de freqtrade

- **El backtest de freqtrade es optimista dentro de la vela.** La auditoría lo señala (sale de memoria y
  se comprueba en la documentación):
  - sube el trailing con el máximo de la vela y luego lo compara con el mínimo de la misma vela;
  - sale al precio del stop aunque la apertura haya saltado por debajo;
  - el orden dentro de la vela es salida por señal, stop, ROI y trailing;
  - revisa las salidas en la vela de la estrategia y no en una base más fina.
- **Propuesta (decisión 1): las reglas de §7 de la especificación,** sin un «modo freqtrade»:
  - el stop va primero;
  - un hueco sale en la apertura;
  - base M1;
  - el trailing se mueve con el cierre de la barra de la estrategia y actúa desde la barra siguiente.

  Las diferencias con el backtest de freqtrade solo pueden dar resultados **peores** que los que
  publica un autor, nunca mejores. Por eso la comparación con sus cifras lleva la marca «Forja es más
  prudente».
- **Lo que sí se toma de freqtrade es el significado de los parámetros,** de su documentación estable
  (decisión 4). Se escribe en `docs/bots23/lectura-freqtrade.md` antes del código:
  - el ROI en minutos desde la entrada, sobre el beneficio neto;
  - las dos distancias del trailing;
  - las opciones de la salida por señal;
  - los nombres antiguos (`sell_profit_only`, `ignore_roi_if_buy_signal`, `use_sell_signal`).

## 2. Lo que se construye

### Tres nodos (fijados ya, no en el paso siguiente)

| Nodo | Entradas | Parámetros | Qué hace |
|---|---|---|---|
| `salida.roi` | `orden`; `mantener` (señal, opcional) | `pct_0` y 5 pares `minutos_k`, `pct_k`. Los `pct` van de −1 a 100; un par apagado vale exactamente (0, 0). `neto` (sí/no) | El objetivo cambia con el tiempo. **El escalón vigente en la barra k** es el de mayor `minutos` con apertura de k ≥ entrada + minutos. Su precio es entrada × (1 + pct_k), y con `neto` se ajusta para que el beneficio neto de la comisión de la ficha sea pct_k. Se revisa con la base M1 como cualquier objetivo (§7). Con `mantener` cierta en la barra cerrada t, no sale por ROI en t+1 |
| `salida.trailing_pct` | `orden` | `pct` (distancia tras activar), `activar_pct` (0 = desde la entrada), `solo_tras_activar` (sí/no) | El stop inicial lo da `salida.stop_pct` (la primera distancia de freqtrade). Al cierre de cada barra de la estrategia, si el beneficio de ese cierre supera `activar_pct`, el stop pasa a cierre × (1 − pct) y solo sube. Actúa desde la barra siguiente. Sin `solo_tras_activar`, sigue también antes de activar, a la distancia del stop inicial |
| `salida.senal_con_beneficio` | `orden`, `senal` | `margen_pct` | Sale en la apertura siguiente a la barra en que la señal es cierta, solo si el beneficio neto al cierre de esa barra supera el margen |

- **Sin `salida.objetivo_pct`:** el ROI de un tramo es `salida.roi` con un solo escalón.
- **La comisión del neto** sale de la ficha con que se mide: la comisión de ida y vuelta pasada a
  fracción del nominal de entrada. El diferencial no entra en el cálculo neto.
- **Validación (regla G18):**
  - los `minutos` de los pares encendidos, estrictamente crecientes;
  - los apagados, exactamente (0, 0), para que dos grafos iguales no den hashes distintos;
  - el optimizador no prueba combinaciones que la incumplan.
- **Sin tocar lo que existe:**
  - los nodos son nuevos y `MOTOR_VERSION` no cambia;
  - los tres hashes de los 1.317 grafos de referencia, las golden y las instantáneas de la suite salen
    idénticos;
  - el script de hashes pasa a exigir **cero** grafos que «ya no se cargan».
- **Pruebas** (para cada nodo, además del lookahead de siempre):
  - el máximo de la barra k solo mueve el stop desde k+1;
  - `mantener` es la señal de la barra cerrada;
  - el beneficio de `senal_con_beneficio` es el del cierre de t;
  - un caso por regla de `lectura-freqtrade.md`: escalones, neto, las dos distancias del trailing,
    salir solo con beneficio, ignorar el ROI.
- **El control de beta y los gemelos** (ADR-0005), con las mismas salidas:
  - `simular_lote` y `dist_objetivo` aprenden el ROI escalonado y el trailing en %, que no dependen de
    las señales;
  - la salida por señal sigue saliendo a la duración real, como hoy.
- **Paridad real (ADR-0040):** la familia entra en la suite con una referencia que usa los tres nodos.
  - Queda **aparcada** hasta que Adrián entre en MT5, como la de la fase 22 (decisión 3).
  - Mientras tanto, los nodos se marcan «sin paridad real» en el catálogo y la exportación a EA avisa.
  - El `neto` (comisión en %) solo se prueba en Python, porque la referencia de MT5 tiene comisión por
    lote.

### El esquema de fichas 2 y el generador

- **Un bloque `salidas` estructurado,** con `version_esquema` 2. La 1 sigue valiendo para la fase 15:
  - `stop`: en %, en ATR, en un nivel o ninguno;
  - `objetivo`: ROI con sus escalones y `neto`, en ATR, en R o ninguno;
  - `trailing`: en %, con su activación;
  - `salida_por_senal`: un árbol como el de la entrada, con `solo_con_beneficio`, su margen e
    `ignorar_roi_con_entrada`;
  - `tiempo`;
  - `otras`.

  En la versión 2 el texto de `salida`, `stop` y `objetivo` queda como descripción y **manda el
  bloque**.
- **Lo que bloquea el montaje:**
  - `otras` no vacío;
  - `custom_exit`;
  - un `custom_stoploss` que no sea fijo.
- **La revisión** conserva su esquema 1 (las mismas comprobaciones). Lo de las salidas va en
  `otras_discrepancias`, para que las revisiones de la fase 15 y del piloto sigan valiendo.
- **El generador:**
  - el de la fase 15 no cambia: monta binarias y solo entradas (ADR-0061);
  - uno nuevo, `generar_spot_autor`, monta la entrada y las salidas del autor;
  - las reglas de freqtrade las pone el generador, sin nodo nuevo: entrada = entrada y no salida;
    salida = salida y no entrada; una posición por orden.
- **La evaluación** gana un camino spot propio, con sus bloqueos: rejilla, martingala, promediar a la
  baja y arbitraje bloquean.
- **Una prueba regenera los grafos de todas las fichas de la versión 1** y compara sus hashes con los
  de antes: cero cambios.

## 3. Después: volver a la fase 23

1. **Una muestra nueva** (semilla 20261130) de 40 fichas de freqtrade de dentro del triaje, fuera del
   piloto. Se escriben con el esquema 2 (Sonnet escribe y Opus revisa) y dan la estimación de
   montables, con su intervalo.
2. **Con esa cifra, Adrián decide** si se leen las 330 de freqtrade de dentro. Varios días de cupo de
   Claude Code, sin pagar nada.
3. Seguir el plan de la fase 23 desde el punto 5: fichas, registro previo, medida y tabla.

## Lo que hay que hacer, en orden

1. ADR-0072 y este plan, auditados y **aprobados por Adrián**.
2. `docs/bots23/lectura-freqtrade.md`, commiteado antes del código.
3. **Las pruebas primero,** las de §2.
4. El núcleo, `simular_lote`, el catálogo, la validación, el esquema 2, el generador nuevo, el MQL y
   las instrucciones 2.
5. La muestra nueva de 40 y su informe.
6. La batería local en verde y la fusión en `main`.

## Decisiones de Adrián

1. **La semántica:** las reglas prudentes de §7 de Forja, y no el backtest optimista de freqtrade. La
   comparación con sus cifras lleva la marca «Forja es más prudente».
2. **Las salidas como un solo paquete** en el umbral de ADR-0071, por la cifra del piloto (8 o 9 de 57,
   más de 100 extrapoladas).
3. **La paridad real de los tres nodos, aparcada** hasta que entres en MT5, con la marca «sin paridad
   real» y el aviso al exportar.
4. **El significado de los parámetros,** de la documentación estable de freqtrade. Lo que un autor
   publicó con otra versión que lo cambie se marca «no comparable».
5. **El neto** con la comisión de la ficha con que se mide (Binance, 0,2 % ida y vuelta).
6. **La relectura:** una muestra nueva de 40 de freqtrade, no el mismo piloto; Gekko, Zenbot y WolfBot
   no se releen.

## Criterios de cierre

- [x] ADR-0072 y el plan aprobados, con las seis decisiones
- [x] `docs/bots23/lectura-freqtrade.md` commiteado antes del código
- [x] `salida.roi`, `salida.trailing_pct` y `salida.senal_con_beneficio`, con lookahead, MQL, golden y
  un caso de prueba por regla de la lectura de freqtrade; regla G18 (las golden de nodos son series
  medidas en MT5; estas salidas no tienen serie y su comprobación con MT5 es la paridad real, aparcada)
- [x] `simular_lote` con el ROI y el trailing en %, probado
- [x] Hashes (cero grafos sin cargar), golden, instantáneas y grafos de las fichas de la versión 1,
  idénticos
- [x] Esquema 2, `generar_spot_autor`, camino spot de la evaluación e instrucciones 2, con sus pruebas
- [x] Muestra nueva de 40 con su estimación de montables e intervalo: 6 de 40 (15 %), unas 43 de las
  285 (de 20 a 83); `docs/bots23/muestra40.md`
- [ ] Batería local en verde y fusión en `main`
- [x] Paridad real de la familia: aparcada, con la marca y el aviso puestos

## Auditoría de la primera versión (2026-11-29)

- **Hechos:**
  - el ROI está en 475 de 495, y 454 de ellas tienen 6 escalones o menos (decía 500 y 479);
  - los recuentos de trailing y opciones eran de todos los ficheros: ahora son de dentro del triaje;
  - la paridad aparcada estaba citada a ADR-0071 sin estar en él.
- **Diseño:**
  - se saltaba el umbral de ADR-0071: ahora se cambia de forma declarada, con la cifra;
  - la semántica era un cheque en blanco que chocaba con §7: ahora es la de Forja, fijada en este
    plan;
  - los gemelos no tenían las salidas: ahora `simular_lote` las aprende;
  - el trailing tenía una sola distancia: ahora tiene dos;
  - el ROI tenía rangos, hashes y una regla G sin definir;
  - la fórmula neta tenía una comisión sin definir;
  - las pruebas no veían el sesgo dentro de la barra;
  - faltaban reglas de freqtrade;
  - el esquema 2 rompía la revisión y la evaluación de la fase 15;
  - la paridad no tenía guarda;
  - el objetivo en % repetía el ROI de un tramo;
  - la relectura del mismo piloto era optimista;
  - los criterios no se podían comprobar.

Resultados sobre datos pasados: aún ninguno.
