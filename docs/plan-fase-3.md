# Plan de la Fase 3 — generador MQL y paridad con MetaTrader

Fecha: 2026-10-30. Estado: **aprobado** (respuestas al final).

Como pide §17: primero este plan, luego las pruebas y luego el código. La regla de la fase,
de §11: un EA solo se da por bueno cuando el Strategy Tester de MT5 reproduce las
operaciones del motor interno.

## Qué queda hecho al cerrar la fase

Son los criterios de §15 (spec v1.2) y los que añaden los ADR:

1. **Generador MQL5 determinista** para todos los nodos exportables: grafo →
   representación intermedia → plantillas Jinja2 → `.mq5`. El mismo grafo da el mismo
   código, byte a byte, y no usa IA.
2. **Compilación por línea de comandos** con `MetaEditor64.exe /compile ... /log`. Cualquier
   error o advertencia del registro bloquea la entrega.
3. **Strategy Tester automático.** Configuración, ejecución del terminal por línea de
   comandos y lectura de las operaciones.
4. **Paridad.** Una suite fija de 20 estrategias de referencia con:
   - al menos el 95 % de operaciones iguales en dirección y entrada (±1 barra);
   - menos del 5 % de diferencia en el beneficio neto o, desde el ADR-0031, hasta el 1 % del
     dinero movido.

   Si no se cumple, el reporte señala la primera divergencia: la barra, el valor de cada
   nodo en cada lado y el motivo.
5. **Generador MQL4** para el mismo subconjunto (pregunta 5).
6. **Plantillas MQL para modelos congelados** (ADR-0017): árboles, pesos, tabla Q y ONNX en
   MT5 (pregunta 6).
7. **Nodos de gestión de operaciones manuales** (ADR-0019, pregunta 7).

**Lo que no entra:**
- la interfaz (fase 4);
- el Guardian y el Self-Healer, que llegan con su plantilla en la fase 5 (ADR-0018);
- la importación de EAs de código arbitrario, que necesita el Copilot (fase 6). Sí entra la
  vuelta completa: un EA generado por Forja se reconoce por su cabecera y vuelve a su grafo.

## Lo que ya hay y se reutiliza

- **MT5 en el PC.** `C:\Program Files\MetaTrader 5` tiene `terminal64.exe`,
  `MetaEditor64.exe` y `metatester64.exe`. La cuenta MetaQuotes-Demo, con el servidor en EET,
  ya se usó en la fase 1.
- **El circuito de MT5 ya funciona.** `scripts/exportar_mt5.py` y `scripts/golden_mt5.py`
  copian un `.mq5` al terminal, lo compilan, lanzan el terminal con un `.ini` que cierra al
  acabar y recogen el resultado de `Common\Files\Forja\`. La paridad usa ese mismo
  circuito.
- **Golden de indicadores.** Los 15 indicadores ya cuadran con los nativos de MT5 (< 1e-6,
  incluido el `iSAR`). En MQL se usan los nativos (`iMA`, `iRSI`, `iATR`, `iADX`, `iSAR`…).
- **Datos del bróker.** `mql/export_scripts/exportar_datos.mq5` y el importador `mt5`
  dejan las barras del bróker en el almacén como un dataset más.
- **Diferencias ya conocidas con MT5,** en `docs/motor.md`: el momento del swap y de la
  comisión, el nivel mínimo de stops, el MAE de la barra de llenado, la curva marcada por
  barra, el saldo negativo y el llenado de la límite con gap. La fase las mide.
- **Exportabilidad.** Cada `TipoNodo` tiene `exportable` (hoy `False` en todos).

## 1. Representación intermedia (`core/mql/ir.py`)

- **Entrada.** Sale del grafo validado, en el mismo orden topológico que usa
  `core/engine/compilar.py`.
- **Qué contiene:**
  - las series (indicadores, niveles, lógica, filtros), cada una con su buffer y su
    desplazamiento;
  - las órdenes, con sus salidas y su riesgo;
  - los `input` del EA: uno por parámetro, con su nombre `nodo_param`, y los optimizables
    con su rango en el comentario.
- **Determinismo.** Lleva nombres estables y un orden fijo: nada depende de diccionarios
  ni de la hora. La cabecera del `.mq5` lleva:
  - el `hash_logica` y el `hash_completo`;
  - la versión del generador;
  - el grafo en JSON canónico, en un comentario, para la vuelta completa.
- **Exportable o no.** Si el grafo tiene un nodo no exportable, la exportación falla con la
  lista de nodos. `filtro.azar` no será exportable nunca: solo sirve para calibrar.

## 2. Generador MQL5 (`core/mql/`, plantillas en `mql/templates/`)

- **Plantillas.** Jinja2, una por tipo de nodo, más el esqueleto del EA. Cada nodo nuevo
  llega con:
  - su plantilla;
  - su prueba de lookahead (ya existe);
  - su golden en MT5 (§4).
- **Esqueleto (§11):**
  - **`OnInit`:** crea los handles y comprueba el símbolo, los lotes y el nivel mínimo de
    stops del bróker.
  - **`OnTick`:** detecta la barra nueva y evalúa con barras cerradas, igual que el motor.
    Decide al cierre de t y ejecuta en la apertura de t+1.
  - **Órdenes:** `CTrade`, con número mágico, normalización de precio y lote, comprobación
    de margen y reintentos ante errores recuperables.
  - **Gestión:** stop, objetivo, trailing con el cierre de la barra, breakeven, parcial,
    salida por tiempo, cierre del viernes, señal contraria, OCO y cancelación de
    pendientes. Con la misma semántica que `core/engine/nucleo.py`.
  - **Filtro de spread máximo** y registro en el diario.
- **Volcado** (`input bool ForjaVolcado`). Escribe en `Common\Files\Forja\`:
  - cada operación cerrada (entrada, salida, precios, lotes, motivo y beneficio);
  - con el modo diagnóstico, el valor de cada nodo en cada barra.

  De ahí salen la paridad y la primera divergencia (pregunta 3).
- **Indicadores sin equivalente nativo** (niveles del día, máximo y mínimo de N, `hace_n`,
  primera y última barra del día, otro timeframe, filtros): se implementan en MQL con la
  misma fórmula que en Python. Pasan el golden del §4.

## 3. Compilación (`core/mql/compilar.py`)

- **Comando.** `MetaEditor64.exe /compile:"EA.mq5" /log:"EA.log"`. Se lee el registro
  (UTF-16): cualquier error o advertencia bloquea la entrega y se muestra con su línea.
- **Salida.** Se entregan el `.mq5` y el `.ex5`.
- **Comando del CLI:** `forja exportar <estrategia.json> [--mql5 | --mql4] [--compilar]`.

## 4. Golden de nodos en MT5

- **Cómo.** El modo diagnóstico del EA vuelca cada nodo, barra a barra, en el tester. Se
  compara con `core/engine/series.py` sobre las mismas barras.
- **Criterios.**
  - Los nodos booleanos deben coincidir exactamente.
  - Los numéricos, con error relativo < 1e-6, como los indicadores de la fase 1.
- **Cobertura.** Un grafo de prueba por familia de nodos.
- **Dónde se guarda.** Los valores van a `tests/golden/datos/` como en la fase 1. La CI los
  compara sin MT5.

## 5. Strategy Tester y paridad (`core/mql/paridad.py`)

- **Datos.**
  - Las barras M1 del bróker se exportan de MT5 al almacén (pregunta 1).
  - El motor corre sobre ellas, con base M1, y el tester, sobre su propia historia, que es
    la misma.
- **Configuración del tester** (`.ini`): EA, símbolo, periodo, fechas, modelo de ticks
  (pregunta 2), depósito, apalancamiento, el `.set` de parámetros, informe y
  `ShutdownTerminal=1`.
- **Lectura.**
  - Las operaciones vienen del volcado del EA.
  - Del informe del tester se lee el beneficio neto, para cruzarlo (pregunta 3).
- **Comparación.**
  - Se emparejan las operaciones por dirección y entrada (±1 barra).
  - Se mide el % de coincidencia y la diferencia de beneficio neto.
  - Si falla, se busca la primera divergencia: se vuelca esa estrategia en modo
    diagnóstico y se señala el primer nodo y la primera barra que difieren.
- **Fichas del bróker.** Un script vuelca `SymbolInfo` (contrato, punto, lotes, swaps y
  comisión) a una ficha `mt5:<servidor>`. La paridad usa los costes del bróker, no los
  provisionales del vault.
- **Registro.** Cada ejecución de paridad es una prueba `paridad`, que no suma a la N
  (ADR-0015).
- **Comando:** `forja paridad <estrategia.json> --data XAUUSD --tf H1 --desde ... --hasta ...`
  y `forja paridad --suite`.
- **Sin MT5 en la CI** (ADR-0009). Las pruebas que necesitan el terminal llevan la marca
  `mt5` y corren en local. En la CI corren:
  - el determinismo del generador;
  - las instantáneas del código;
  - la comparación con los golden ya guardados.

## 6. Suite de 20 estrategias de referencia (`tests/paridad/estrategias/`)

Cubren todos los nodos exportables y los tipos de orden. Las propongo así (pregunta 9):

| # | Estrategia | Lo que cubre |
|---|---|---|
| 1 | Cruce de EMA con stop fijo | `indicador.ema`, `cruza_arriba`/`cruza_abajo`, `orden.mercado`, `stop_fijo` |
| 2 | Cruce de SMA con objetivo en R | `sma`, `objetivo_r`, `riesgo.porcentaje` |
| 3 | RSI de vuelta a la media | `rsi`, `comparar`, `objetivo_fijo` |
| 4 | MACD con trailing ATR | `macd`, `trailing_atr`, `stop_atr` |
| 5 | Bollinger con breakeven | `bollinger`, `breakeven`, `objetivo_atr` |
| 6 | Estocástico con parcial | `estocastico`, `parcial` |
| 7 | ADX con filtro de tendencia | `adx`, `logica.y`/`o`/`no` |
| 8 | SAR parabólico con señal contraria | `sar`, `senal_contraria` |
| 9 | CCI con salida por tiempo | `cci`, `salida.tiempo` (barras) |
| 10 | Medias DEMA, TEMA, LWMA y SMMA | las cuatro medias, `matematica.operacion` |
| 11 | Ruptura del rango del día anterior con stops | `nivel.dia`, `orden.stop` en OCO, `cancelar` fin de día |
| 12 | Ruptura del máximo de N con límite | `maximo_n`/`minimo_n`, `orden.limite`, `expiracion_barras` |
| 13 | Primera barra del día | `primera_barra_dia`, `primera_vez_dia`, colocación `inicio_dia` |
| 14 | Rango de N días con objetivo fijo | `nivel.rango_dias`, `nivel.fijo` |
| 15 | Filtro horario y día de la semana | `filtro.horario`, `filtro.dia_semana` |
| 16 | Otro timeframe (H4 sobre H1) | `datos.otro_timeframe` |
| 17 | Cierre del viernes y última barra del día | `cierre_viernes`, `ultima_barra_dia`, `salida.tiempo` (día) |
| 18 | Stop en % y riesgo en dinero | `stop_pct`, `riesgo.dinero` |
| 19 | Varias posiciones a la vez | `max_posiciones` > 1, `hace_n`, `desviacion` |
| 20 | Las dos direcciones a la vez, con lote fijo | largo y corto en la misma estrategia, `lote_fijo`, `atr` |

**Activos y periodo.** Cada una corre en XAUUSD o EURUSD (alternando) en H1, con 2 años de
datos del bróker. Así la suite completa tarda minutos, no horas.

## 7. MQL4 (pregunta 5)

- **Qué es.** Las mismas plantillas, con `OrderSend`, `OrderModify` y `OrderClose`, y los
  indicadores de MQL4 (`iMA` sin handles).
- **Requisito.** Hace falta un terminal MT4 instalado para compilarlo y para su tester:
  en el PC no hay.
- **Dos cambios en el EA de MQL4:**
  - las pendientes OCO se gestionan a mano;
  - el cierre parcial va con `OrderClose` de una parte.

## 8. Modelos congelados (ADR-0017, pregunta 6)

Plantillas para tres tipos de modelo, que se evalúan con las mismas entradas que en Python:
- **Árboles (bosque):** cada árbol como `if` anidados.
- **Pesos** (lineal y perceptrón) y **tabla Q:** arrays constantes.
- **ONNX en MT5** (`OnnxCreateFromBuffer`). El LSTM no tiene versión MQL4: el validador marca
  el grafo como solo MT5.

**Pruebas.** Un golden por plantilla, con un modelo de referencia pequeño entrenado en
Python: el valor en MT5 debe coincidir. Los nodos de IA que los usan llegan en las fases 5
y 6.

## 9. Gestión de operaciones manuales (ADR-0019, pregunta 7)

- **Nodos.** `gestion.*` (stop, objetivo, trailing, breakeven y parcial) que se aplican a
  las posiciones abiertas del símbolo, sin abrir ninguna:
  - las manuales (mágico 0);
  - o las de un mágico dado.
- **Validación.**
  - Un grafo de gestión no lleva órdenes: el validador lo admite como «gestor».
  - No se puede hacer backtest de él, porque el motor no tiene operaciones manuales que
    gestionar. Solo se exporta.
- **Prueba.** En el tester, un EA auxiliar abre posiciones con mágico 0 en barras fijas, y
  el gestor las lleva. Se compara con el comportamiento esperado, calculado en Python con
  la misma maquinaria de salida del motor.

## 10. Pruebas de la fase (antes del código)

- **Determinismo.**
  - El mismo grafo da el mismo `.mq5`, byte a byte, dos veces y en dos procesos.
  - El orden de los nodos del JSON no cambia el código.
- **Instantáneas.** El `.mq5` de las 20 estrategias se guarda en `tests/paridad/mq5/`. Un
  cambio en el generador las muestra en el diff.
- **Exportabilidad.** Un grafo con un nodo no exportable falla con la lista de nodos.
- **Vuelta completa.** `.mq5` → grafo → `.mq5`: el mismo código.
- **Locales (marca `mt5`):**
  - la compilación sin errores ni advertencias de las 20 estrategias;
  - el golden de cada familia de nodos;
  - la paridad de la suite.
- **Arreglo previo.** `scripts/golden_mt5.py` elige hoy el dataset de XAUUSD más reciente,
  que desde la descarga masiva es el M1. Se le aplica el mismo arreglo que al oráculo
  (`fb4f7e0`).

## Orden de trabajo y commits

1. Las pruebas de determinismo, exportabilidad e instantáneas, en rojo, y el arreglo de
   `golden_mt5.py`.
2. La representación intermedia y el esqueleto del EA: una orden a mercado con stop fijo.
   Compilación por línea de comandos.
3. El circuito del tester: el `.ini`, el volcado, la lectura y la comparación. La primera
   estrategia de la suite, en paridad.
4. Las plantillas de todos los nodos de series, con su golden en MT5 (modo diagnóstico).
5. Las órdenes pendientes, OCO, las salidas y el riesgo. La suite de 20 estrategias en
   paridad.
6. Las fichas del bróker y la medida de las diferencias conocidas de `docs/motor.md`.
7. MQL4.
8. Los modelos congelados y la gestión manual.
9. Cierre: los criterios uno por uno, y una revisión por un subagente centrada en el
   determinismo, en la semántica de las órdenes y en las diferencias motor-MT5.

## Preguntas antes de escribir código

1. **Datos de la paridad.**
   - §11 dice: sobre los mismos datos del bróker.
   - **Propuesta.** Exportar las barras M1 del bróker al almacén y correr el motor sobre
     ellas, con base M1. El tester usa su historia, que es la misma.
   - **Alternativa,** solo para diagnosticar: un símbolo personalizado en MT5 con nuestros
     datos de Dukascopy. Así se separa un fallo de lógica de una diferencia de datos.
2. **Modelo de ticks del tester.**
   - **Propuesta.** «1 minuto OHLC» para la suite. Es lo que modela el motor con base M1,
     y es rápido.
   - Además, una pasada informativa con «Cada tick real» en 2 estrategias, para medir lo
     que se pierde. No cuenta para los criterios.
3. **Lectura de las operaciones.**
   - **Propuesta.** Que el EA vuelque sus operaciones en CSV (`ForjaVolcado`). Es exacto y
     no depende del formato del informe.
   - Del informe HTML solo se lee el beneficio neto, para cruzarlo.
4. **Bróker y fichas.**
   - **Propuesta.** MetaQuotes-Demo, la cuenta que ya funciona, con fichas `mt5:<servidor>`
     sacadas de `SymbolInfo` para la paridad.
   - Las fichas provisionales del vault siguen para los backtests de Dukascopy.
   - Si quieres otro bróker (el de tu cuenta real), dime cuál.
5. **MQL4.**
   - No hay MT4 en el PC, y MetaEditor 5 no compila `.mq4`.
   - **Propuesta.** El generador MQL4 y sus instantáneas, en la CI. La compilación y la
     paridad de MQL4, cuando instales un terminal MT4 de un bróker. Instalarlo lo tienes
     que hacer tú, y lo dejo como paso 7.
   - **Alternativa.** Sacar MQL4 de la fase y dejarlo para cuando haya terminal.
6. **Modelos congelados sin nodos de IA todavía.**
   - **Propuesta.** Las plantillas y su golden con modelos de referencia, en esta fase,
     como dice el ADR-0017. Los nodos que los usan, en las fases 5 y 6.
   - **Alternativa.** Pasarlo entero a la fase 5, con los nodos.
7. **Gestión manual.**
   - **Propuesta.** Un tipo de grafo «gestor», sin órdenes, solo exportable, con la prueba
     del EA auxiliar en el tester.
   - **Alternativa.** Pasarlo a la fase 6, con el resto de módulos de operativa en vivo.
8. **Diferencias conocidas motor-MT5.**
   - **Propuesta.** Medirlas primero con la suite. Solo se cambia el motor donde una
     diferencia rompa los criterios de paridad, y cada cambio lleva su ADR, porque cambia
     resultados ya registrados (y la versión del motor).
   - Las que no rompen nada quedan documentadas con su tamaño medido.
9. **Las 20 estrategias de referencia.** ¿Te vale la lista del §6? Se puede cambiar
   cualquiera, siempre que entre todas cubran todos los nodos exportables.
10. **Modelo para las plantillas.**
    - Escribir las ~50 plantillas de nodos es trabajo mecánico, una vez fijados el esqueleto
      y el golden.
    - **Propuesta.** El esqueleto, el circuito del tester y la paridad, en la sesión
      principal (Opus 5.5). Las plantillas de nodos de series (paso 4), en una sesión de
      Sonnet 5.5 con esfuerzo medio, con instrucciones cerradas: cada plantilla debe pasar
      su golden.

## Respuestas aprobadas (2026-10-30)

Adrián aprobó el plan con **todas las propuestas**:

1. **Datos.** La paridad corre sobre las barras M1 del bróker, exportadas al almacén. El
   símbolo personalizado con datos de Dukascopy, solo para diagnosticar.
2. **Modelo de ticks.** «1 minuto OHLC» para la suite, y una pasada informativa con «Cada
   tick real» en 2 estrategias.
3. **Operaciones.** Salen del volcado CSV del EA. Del informe solo se lee el beneficio neto.
4. **Bróker.** MetaQuotes-Demo, con fichas `mt5:<servidor>` sacadas de `SymbolInfo`.
5. **MQL4.** El generador y sus instantáneas, en esta fase. La compilación y la paridad,
   cuando Adrián instale un terminal MT4.
6. **Modelos congelados.** Las plantillas y su golden con modelos de referencia, en esta
   fase.
7. **Gestión manual.** Un grafo «gestor», sin órdenes y solo exportable, probado con un EA
   auxiliar en el tester.
8. **Diferencias con MT5.** Se miden primero. El motor solo cambia donde rompan la paridad,
   cada vez con su ADR.
9. **Estrategias de referencia.** La lista del §6.
10. **Modelos.** El núcleo, en la sesión principal (Opus 5.5). Las plantillas de nodos de
    series, en una sesión de Sonnet 5.5 con esfuerzo medio.

## Estado del cierre (2026-11-05)

**La fase queda cerrada.** Los siete criterios están cumplidos, con MQL4 en lo que aprobó la
respuesta 5: generador e instantáneas ahora, y compilación y paridad cuando haya un MT4.

| # | Criterio | Estado |
|---|---|---|
| 1 | Generador MQL5 determinista | Hecho. Mismos bytes con otro orden y otro proceso |
| 2 | Compilación, con errores y advertencias que bloquean | Hecho. 0 errores y 0 advertencias en las 20 |
| 3 | Strategy Tester automático | Hecho |
| 4 | Paridad: ≥ 95 % de operaciones, y neto < 5 % o ≤ 1 % de lo movido (ADR-0031) | 20 de 20 |
| 5 | Generador MQL4 | Generado. **Sin compilar**: necesita un MT4 |
| 6 | Modelos congelados | Hecho. El golden coincide con Python en MT5, ONNX incluido |
| 7 | Gestión manual | Hecho. 4 de 4 en paridad con la estrategia equivalente |

**Pendiente de Adrián:**
1. Instalar un terminal MT4 para compilar y medir MQL4.
2. Leer los ADR-0029 y 0030, que cambian el motor: se tomaron de noche, con la respuesta 8 del plan.

**Revisión del cierre.** Un subagente revisó el determinismo, la semántica de las órdenes y las
diferencias con MT5. Sin fallos en determinismo ni lookahead, y con `como_tester` apagado el motor da
lo mismo que antes, byte a byte, en 120 casos sintéticos. Encontró fallos para operar en vivo, ya
corregidos: el EA perdía su estado al reiniciar, una orden llenada podía quedar sin gestión, la otra
pata de un OCO podía seguir viva y el gestor podía dejar una posición sin stop.

**Reinicio, medido en vivo en la demo.** Tras un cierre forzado y uno normal, el EA recupera su estado,
no abre de más y sigue gestionando lo anterior. La prueba destapó un fallo más, ya corregido: decidía
en la barra en que arrancaba y adelantaba la salida por tiempo, porque en `OnInit` el historial aún iba
atrasado. Lo que queda sin probar tras un reinicio está en `docs/mql.md`. **Hay que probarlo antes de
operar con dinero una estrategia que lo use.**
