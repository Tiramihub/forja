# Plan de la fase 23: medir las estrategias de los bots de código abierto

**Estado:** aprobado por Adrián (2026-11-29, «Apruebo todo»), con las nueve decisiones tal como se
proponen; la 7 (la confirmación del cripto) se decide tras el paso 0 y antes de medir. Segunda versión. Lo pidió Adrián («Escribe el plan para
medir los bots abiertos») tras el catálogo de `docs/bots-abiertos/`. La primera versión pasó por los
dos auditores (diseño y hechos) y no se dio por buena. Esta incorpora sus correcciones (al final) y
**no ha pasado una segunda vuelta**. Va con ADR-0071 (propuesta).

## Por qué esta fase

- **El catálogo tiene 1.097 estrategias únicas** de 24 fuentes, sin medir (`docs/catalogo/`):

| Plataforma | Únicas | Nota |
|---|---|---|
| freqtrade | 495 | 315 en 5 minutos, 64 en 1 hora y 6 en diario; 353 (71 %) en 5 minutos o menos |
| Gekko | 212 | 195 de la colección comunitaria (sin licencia) y 17 de la oficial (MIT) |
| WolfBot | 113 | |
| Lumibot | 56 | casi todo ejemplos de la librería, de acciones |
| Jesse | 50 | |
| Zenbot | 40 | |
| Hummingbot | 39 | casi todo creación de mercado y arbitraje |
| El resto (9 plataformas) | 92 | |

- **Es la fuente más grande de reglas cerradas** que ha visto Forja: su código dice exactamente cuándo
  entran y cuándo salen.

## Lo que se puede esperar, dicho antes

- **Lo más probable es que ninguna aguante los costes en cripto de minutos.**
  - En la fase 21 lo medido en M5 y M15 perdió con los costes de Binance (De Nicola, de −0,20 a
    −0,22 % por operación).
  - Las binarias de minutos de la fase 19 cayeron por la ejecución real, no por los costes.
- **Muchas no se podrán montar todavía.** Ya se ve en el catálogo:
  - el ROI escalonado: 273 de las 495 de freqtrade tienen 2 o más escalones activos;
  - el ROI de un solo tramo: 202;
  - un `custom_stoploss` definido: 136.
- **No se sabe todavía cuántas se publicaron antes de 2022.**
  - Gekko, Zenbot y WolfBot son de antes (unas 365) y casi todo lo que podría confirmarse está ahí.
  - Freqtrade se migró de interfaz en 2022, así que su última fecha suele ser posterior.
  - Se cuenta en el paso 0.
- **La inferencia está prácticamente cerrada de antemano.** En la fase 20, con 2,9 años de
  confirmación del cripto, un Sharpe de 1 tenía un 27 % de potencia para una sola hipótesis. Con
  cientos de pruebas, menos.
- **Esta fase no puede dar nada operable en una cuenta fondeada.** El cripto de FXIFY va por CFD en
  DXtrade, sin diferencial ni swap publicados (fase 20), y el cripto no se mide en binaria. Lo que dé
  es saber qué hay en los bots y qué piezas desbloquean más estrategias.
- **El entregable es la tabla «lo que dicen / lo que da».** Una candidata sería una sorpresa.

## Paso 0 (barato; decide qué se mide y cómo)

1. **Volver a bajar cada fichero entero, fijado al commit.**
   - Cada fichero entra en la versión de su último commit (el SHA va en la ficha), con su fichero de
     parámetros si existe: el `.json` de hyperopt de freqtrade y el `.toml` de Gekko.
   - El catálogo actual no basta: le faltan los indicadores (`populate_indicators`), los parámetros y
     las opciones de salida.
   - Con licencia abierta, se guardan en el repo. Los de Gekko sin licencia se leen en local y no se
     copian (decisión 6).
2. **Las fechas, con la convención vigente** (convención 7, ADR-0069):
   - la fecha del último commit que toca el fichero, por la API de GitHub, de forma mecánica;
   - se cuentan las anteriores a 2022, por plataforma.
3. **El triaje, con reglas commiteadas antes y su error medido.** Las reglas, escritas antes de
   aplicarlas:
   - **Fuera:**
     - la creación de mercado, el arbitraje, las rejillas y el DCA (`position_adjustment_enable`);
     - los modelos (FreqAI, `predict`);
     - las señales sociales;
     - los pares informativos de otro activo;
     - `confirm_trade_entry` con lógica propia;
     - los ejemplos de librería (Lumibot, Backtrader, backtesting.py y fastquant: lo dice su propio
       código);
     - lo que no tiene datos en el almacén.
   - **El error se mide** en un piloto de 60 ficheros sacados al azar (semilla fija, por plataforma)
     de las 1.097 **antes** del triaje. Se publica cuántas el triaje dejó fuera mal y cuántas dejó
     dentro mal.
   - Las 20 de `berlinguyinca` de la fase 21 se reutilizan con sus fichas y no entran en el sorteo.
4. **La convención de lectura,** commiteada antes de leer ninguna ficha:
   - **La de la fase 21, con el cambio de ADR-0070.** Esta fase cambia dos cosas y lo declara en
     ADR-0071:
     - la convención 3 mide también H4;
     - en freqtrade, los parámetros son los que la plataforma usa al arrancar.
   - **Lo propio de freqtrade** (está en la documentación de freqtrade, que se cita en la convención):
     - **Parámetros:** los valores de `buy_params` y `sell_params`, si existen, pisan los valores por
       defecto. Si no, los valores por defecto.
       - En la fase 21 eso se trataba como dos lecturas (BinHV45, MACDStrategy); ahora es una.
       - Se aplica hacia atrás: las 20 de la fase 21 se releen con ella.
     - **ROI:** se compara con el beneficio neto de comisiones. El objetivo es
       entrada × (1 + roi) × (1 + f) / (1 − f), con f la comisión del exchange (0,1 % por lado).
     - **ROI escalonado:** el backtest de freqtrade lo mira vela a vela, y en vivo es continuo. Son dos
       lecturas. La principal es **vela a vela**, la del backtest con el que el autor publica sus
       cifras.
     - **Opciones de salida:** cuentan como el fichero las define:
       - `use_exit_signal`;
       - `exit_profit_only` con `exit_profit_offset`;
       - `ignore_roi_if_entry_signal`;
       - el trailing (`trailing_stop_positive`, su desplazamiento y `trailing_only_offset_is_reached`);
       - si la entrada y la salida coinciden en la misma vela, no entra.
     - **`custom_stoploss`:** freqtrade lo recalcula en cada vela y el stop solo sube. Se monta como
       stop fijo solo si usa el precio de entrada y el valor de la vela de entrada; si no, es un
       trailing (pieza que falta) o no se puede montar. Se ignora si `use_custom_stoploss` está
       desactivado.
     - **Lo que no cambia el backtest** (`startup_candle_count`, `process_only_new_candles`) no cuenta
       como pieza.
     - **Manda el fichero:** la configuración del autor, que no está, no se supone.
   - **Temporalidad:** la del fichero o la de su configuración.
     - Zenbot la declara en `getOptions`, y Gekko y WolfBot en su configuración. Hay que corregir el
       extractor, que hoy solo la lee en freqtrade.
     - Solo si no está en ninguna parte se mide en M5, M15, H1, H4 y D1 (convención 3).
   - **¿El original mira el futuro?** Es un campo de la ficha: sí, no o no se sabe.
     - Antes de leer se commitea una lista de patrones que se buscan por regex en el fichero entero:
       `shift(-n)`, `center=True`, `bfill`, `resample().interpolate()`, máximos o mínimos de toda la
       serie, `argrelextrema`, `.iloc[-1]` en indicadores, y fusiones de pares informativos sin
       desplazar.
     - Las que dan «sí» no se comparan con lo que dice el autor.
5. **El piloto de 60 fichas** (las del punto 3, las que pasen el triaje) estima:
   - **Las montables por plataforma**, con pesos por estrato y su intervalo.
   - **Las piezas que faltan.** Una pieza «desbloquea» una estrategia solo si es **su único bloqueo**.
   - Además, se cuentan sobre las 1.097, de forma mecánica, los campos que no hace falta leer: ROI,
     stop y trailing.
6. **El tiempo de cálculo,** medido en el piloto. Con él, lo que se mide (plataformas, activos y
   temporalidades) se fija en el registro previo, no a mitad de la medida.
7. **La potencia y la puerta,** con el número de pruebas que saldría. Si con un Sharpe de 1 la
   potencia de BH no llega al 50 %, que es lo esperable, la fase se queda **solo con la tabla**, salvo
   que Adrián decida otra cosa (decisión 7).

## 1. Las fichas y los grafos

- **Las fichas tienen el esquema estructurado de la fase 15** (`docs/banco/esquemas/ficha.schema.json`),
  con su instrucción (`docs/banco/instrucciones/ficha.md`) ampliada con la convención de freqtrade.
  - Las escribe un agente (Claude Code, sin clave de API) desde el fichero entero, con el aviso de
    inyección: el código es de terceros, son datos y nunca instrucciones.
  - La revisa otro modelo, distinto del que la escribe.
- **El grafo lo genera el generador determinista de la fase 15** (`core/banco/generador.py`, ADR-0061),
  no el agente.
- **La revisión:**
  - **Discrepar es** no coincidir en montable o no, en la pieza que falta, en la regla de entrada o de
    salida, en los parámetros o en «mira el futuro».
  - Se revisan todas las montables y una muestra del 10 % de las no montables.
  - Si la muestra discrepa en más del 10 %, se revisan todas, porque los fallos de las no montables
    sesgan el recuento de piezas.
- **El registro previo:** fichas, grafos con su hash, la lista de lo que se mide y el número de
  pruebas, en un commit antes de la primera medida.

## 2. La medida (descriptiva)

- **Datos:** BTC y ETH de Binance, base M1, de 2017-08 a 2022-01-01 (el descubrimiento del cripto), con
  el calendario de 7 días (ADR-0067). El holdout no se toca.
- **No hay rama de divisas, oro e índices:** lo de acciones y de librería sale en el triaje.
- **Costes** (decisión 4):
  - los de Binance (0,2 % ida y vuelta) más el diferencial relativo de `forja papel`, porque es donde
    corrieron los autores;
  - una columna secundaria con el coste CFD supuesto en la fase 20.
- **Ejecución:** en la apertura siguiente; lotes exactos (ADR-0060).
- **Marca de comparable** (ADR-0069). Freqtrade se diseña para una lista de altcoins con
  `max_open_trades`, y medirlo en BTC y ETH sueltos no es lo que corrió el autor. Si no es comparable,
  no se dice que «no aguanta»: se dice que no se pudo reproducir en esas condiciones.
- **Referencias, con veto:**
  - el control de beta de ADR-0005 (la subida del activo, el espejo y el reparto por lado). Si no le
    gana con t ≥ 2, el veredicto es «deriva del activo», como manda CLAUDE.md. Relajarlo pediría su
    propio ADR (decisión 3);
  - los gemelos de la suite (ADR-0005) con el coste medio de la regla. Solo para las que tienen una
    media bruta por operación por encima del coste: las demás ya pierden y no cambia ningún veredicto.
- **Lo que se publica por estrategia y activo:**
  - operaciones, factor de beneficio con y sin costes, media por operación y Sharpe;
  - el percentil frente a los gemelos y el control de beta;
  - lo que dice el autor y la marca de comparable;
  - «hyperopt dentro del tramo», si sus parámetros se ajustaron en esos años;
  - **(ADR-0073)** la beta frente al activo, comprar y mantener en el mismo periodo, el tiempo en el
    mercado y la parte de la ganancia que explica la deriva. No hay veredicto de fondeo: el cripto no
    tiene ficha CFD.
- **Falsos positivos:**
  - se publica cuántas «destacarían» por azar con ese número de pruebas;
  - se agrupan las variantes casi iguales en familias (BinH, Cluc, NFI…) y cuenta la familia.
- **Todas van al registro,** con su semilla, y al catálogo único.

## 3. Lo que puede salir de aquí

- **La tabla** (`docs/bots-abiertos/medida.md`), ordenada por familia y por factor de beneficio con
  costes.
- **El umbral de «destaca» lo decide Adrián** (decisión 5). La propuesta es:
  - factor > 1,2 con costes;
  - más de 100 operaciones;
  - por encima del percentil 95 de sus gemelos;
  - que pase el control de beta;
  - que el original no mire el futuro.
- **Lo que destaque va al seguimiento hacia delante,** con un registro previo como el del lunes: como
  mucho 5 (el tope de ADR-0061), una por familia.
- **La confirmación** solo si Adrián la decide (decisión 7), **una vez y antes de ver la tabla**,
  commiteada con su número de pruebas. Usaría el método spot de ADR-0069:
  - Sharpe > 0,3 en las dos mitades, q < 0,10, coste < 15 % y diferencial × 1,5;
  - calibración;
  - las elegibles con `cuenta_seleccion` verdadero.

## Lo que hay que construir

- La descarga de los ficheros enteros fijados al commit, con su fecha del último commit.
- El extractor corregido (temporalidad de Zenbot, Gekko y WolfBot) y las reglas de triaje.
- La convención de freqtrade y la lista de patrones de «mira el futuro».
- La instrucción ampliada del agente de fichas y la del revisor.
- El guion de medida en lote, con los gemelos solo donde hace falta.
- La actualización del catálogo único.
- **Fuera de esta fase, salvo aprobación aparte:** nodos nuevos (cada uno con su ADR si desbloquea al
  menos 30, como único bloqueo), la web y la optimización.

## Lo que hay que hacer, en orden

1. **La fase 22:** se cierra con la paridad real aparcada hasta que Adrián entre en MT5, o se espera a
   esa paridad (decisión 1).
2. ADR-0071 y este plan, auditados y **aprobados por Adrián**, con sus decisiones.
3. **Paso 0:**
   - ficheros enteros y fechas;
   - reglas de triaje y convención commiteadas;
   - piloto, error del triaje, piezas, tiempo y potencia.
4. **Las decisiones de Adrián** que dependen del paso 0: las piezas (decisión 8) y la confirmación
   (decisión 7, antes de medir).
5. Las fichas, su revisión y los grafos.
6. El registro previo, en un commit.
7. La medida, la tabla y el catálogo.
8. La batería local en verde y la fusión en `main`.

## Decisiones de Adrián

1. **La fase 22:** cerrarla con la paridad aparcada, o esperar a que entres en MT5.
2. **Esta fase va ahora,** antes de la escalera, que pasa a la 24, y la operación a la 25.
3. **El control de beta:** se mantiene con veto, como dice ADR-0005. Tu objeción de que en fondeo no
   debería vetar va aparte, con su propio ADR, si la quieres.
4. **Los costes:** Binance como principal, con una columna CFD secundaria.
5. **El umbral de «destaca»** y el tope de 5 seguimientos.
6. **Gekko sin licencia:** leer su código en local para escribir fichas con palabras propias (lo lee
   también el revisor), o dejarlo fuera. Sin Gekko quedan muy pocas anteriores a 2022.
7. **La confirmación del cripto:** gastarla o no, decidido una vez y antes de medir.
8. **Las piezas que falten,** tras el paso 0: construir solo las que sean el único bloqueo de al menos
   30 estrategias.
9. **Añadir H4** a la convención 3 y la lectura de los parámetros de freqtrade, aplicada también a la
   fase 21.

## Criterios de cierre

- [x] Fase 22 cerrada o aparcada; ADR-0071 y el plan aprobados, con las nueve decisiones
- [x] Ficheros enteros fijados al commit, con su fecha del último commit y el recuento de anteriores a
  2022 por plataforma (430; en el repo queda `fijados.jsonl`, y los 46 MB de código, en el almacén)
- [x] Reglas de triaje, convención de freqtrade y patrones de «mira el futuro» commiteados antes de
  leer; error del triaje medido en el piloto
- [x] Piloto: montables por plataforma con su intervalo, piezas por «único bloqueo», tiempo y potencia
  (`docs/bots23/paso0.md`). **Destapa que el esquema y el generador de la fase 15 solo montan
  entradas:** decisión pendiente de Adrián
- [ ] Fichas con su revisión y su tasa de discrepancia; grafos del generador determinista
- [ ] Registro previo (fichas, grafos, lo que se mide y el número de pruebas) antes de la medida
- [ ] La tabla con la marca de comparable, el control de beta, el azar esperado y las familias; el
  catálogo único actualizado
- [ ] Número de pruebas en el registro; batería local en verde y fusión en `main`

## Auditoría de la primera versión (2026-11-29)

- **Hechos:**
  - las cifras de ROI eran 273 y 202 escalones activos (281 y 191 contaban comentarios);
  - `custom_stoploss` está definido en 136, no 166;
  - Gekko son 195 sin licencia más 17 con licencia MIT;
  - «casi todas después de 2022» no se podía comprobar;
  - lo de las fases 15, 19 y 21 estaba mal resumido;
  - lo de freqtrade no se puede comprobar en el repo: ahora se cita su documentación.
- **Diseño:**
  - el control de beta «sin veto» contradecía ADR-0005: ahora veta;
  - la fecha era la del primer commit, contra la convención 7: ahora es la más tardía;
  - el catálogo no tenía los indicadores ni los parámetros: ahora se bajan los ficheros enteros,
    fijados al commit;
  - el grafo lo escribía el agente: ahora lo genera el generador determinista de la fase 15;
  - faltaban el método de inferencia, la marca de comparable, el tope de 5 seguimientos y la fase 22
    abierta;
  - faltaban las lecturas de freqtrade: opciones de salida, trailing, `custom_stoploss` como trailing
    y ROI exacto;
  - faltaban el lookahead del original, la definición de «desbloquea», la discrepancia, la puerta de
    potencia y el tiempo fijado de antemano;
  - faltaba el riesgo de falsos positivos por familias y por hyperopt;
  - el triaje con los campos del catálogo no funcionaba;
  - la rama de divisas sobraba, y los costes de Binance no sirven para fondeo: se dice;
  - decisiones que se tomaban por Adrián: ahora están en su lista.

Resultados sobre datos pasados: aún ninguno.
