# Plan de la Fase 1 — datos, motor y métricas

Fecha: 2026-10-28. Estado: **aprobado** (respuestas al final).

## Qué queda hecho al cerrar la fase

Son los criterios de §15 (spec v1.2) y los que añaden los ADR:

1. Script MQL5 de exportación de datos del bróker funcionando (`CopyRates` y `CopyTicks` a
   CSV).
2. Importadores de Dukascopy (los CSV del vault), de CSV de MT5 y de Binance, con reporte de
   calidad.
3. Remuestreo al timeframe de la estrategia, con el cierre diario configurable y el horario
   de verano respetado.
4. 15 indicadores con prueba golden contra MT5 (error relativo < 1e-6).
5. Motor con el modelo de ejecución completo de §7.
6. Pruebas en verde: a mano (10 escenarios), de propiedades, de lookahead en todos los
   nodos y de determinismo.
7. Todas las métricas de §7, incluidos VaR y CVaR (ADR-0019).
8. `forja backtest` con reporte HTML autocontenido. Registra la prueba y escribe su
   manifiesto.
9. 10 años de H1 (unas 60.000 barras) en menos de 0,2 s en un núcleo.
10. **Regresión cruzada con el oráculo (ADR-0011).** Las reglas T12, T13 y T34 de la nota
    86, ejecutadas en Forja sobre los mismos datos, dan las mismas operaciones.
11. **ADR-0005.** El motor simula en lote, vectorizado, entradas arbitrarias con la misma
    maquinaria de salida. Es la base del control de beta de la fase 2.

**Lo que no entra:**
- optimización, suite de validación, Monte Carlo y holdout (fase 2);
- generador MQL y paridad (fase 3);
- interfaz (fase 4);
- clasificador de regímenes (fase 5): el campo "régimen al entrar" queda vacío.

## Lo que hay en los datos (comprobado el 2026-10-28)

| Carpeta | Contenido real | Resolución | Desde |
|---|---|---|---|
| `data_m15/` | 28 pares de forex, ficheros anuales `SIMBOLO_AAAA_bid.csv` y `_ask.csv` | M15 | **2012** (AUDUSD 2010, EURJPY y USDJPY 2011) |
| `data_m15_otros/` | XAUUSD, XAGUSD y 12 índices CFD (AEX, AS51, DJI, FCHI, FTSE, GDAXI, HSI, N225, NDX, SPC, SSMI, SX5E) | M15 | 2013 (XAGUSD 2014, AEX 2017) |
| `data_idx/` | ES y NQ, ficheros mensuales | **M1** | 2013-01 |

**Formato.** `timestamp,open,high,low,close,volume`, con la hora en UTC (`+00:00`) y el
volumen en coma flotante. Bid y ask van en ficheros separados.

**Tres cosas que condicionan el plan:**
- **Años vacíos.** Hay años con solo la cabecera: el forex de 2010-2011. El ADR-0008 dice
  "2010-2026" y en realidad es 2012-2026. Se corrige con una nota en el ADR.
- **Barras de relleno.** Dukascopy rellena los festivos con barras planas de volumen 0 (por
  ejemplo, ES el 2013-01-01). La spec dice que lo que falta "se registra, no se inventa"
  (pregunta 5).
- **No hay M1 de forex ni de oro.** De M15 se derivan M30, H1, H4 y D1. El modelo
  intrabarra en esos activos es M15 con "stop primero", un sesgo conocido (ADR-0008).

## 1. Datos (`core/data/`)

- **`importar/dukascopy.py`.** Junta bid y ask por símbolo.
  - Coteja los timestamps.
  - Convierte a ns UTC con la lección de pandas 3: nada de pandas en el núcleo, se parsea
    con Polars y se fuerza `ns`.
  - Pasa a `a_canonico()` y escribe un dataset con `origen` (ruta y sha256 de cada CSV).
  - Lee el vault y nunca escribe en él (ADR-0008).
- **`importar/mt5.py`.** Lee el CSV del script de exportación (`mql/export_scripts/`). El
  formato lo fija ese mismo script, que escribe la hora en UTC con su desfase declarado.
- **`importar/binance.py`.** Lee los klines de los ficheros públicos (CSV mensuales). La
  descarga masiva es del ADR-0023 (fase 2).
- **`calidad.py`.** Rellena `calidad.json` con lo que pide §4:
  - duplicados;
  - huecos, con su número y tamaño;
  - OHLC incoherente (high < low, open o close fuera del rango);
  - precios cero;
  - saltos anómalos (retorno > k desviaciones robustas), que se marcan pero no se tocan;
  - barras de relleno;
  - cobertura %;
  - spread medio por hora.
- **`tiempo.py`.** El día del bróker.
  - Lo define la ficha (`zona_sesion` y `cierre_diario`). Por defecto, el día cierra a las
    17:00 de Nueva York, con el horario de verano.
  - La "hora del bróker" es NY+7, como en la nota 86.
  - Las barras de sábado y domingo del bróker se descartan y se registran.
- **`remuestreo.py`.**
  - Base → timeframe de la estrategia con las reglas estándar de OHLC: el ask se agrega
    igual que el bid y el spread es el máximo.
  - H4 y D1 se alinean al día del bróker.
  - Cada barra agregada sabe qué barras base la forman: así se ejecuta en la base sin
    mirar al futuro.
- **`cli`.**
  - `forja datos importar --fuente dukascopy --simbolo XAUUSD [--desde ...]`.
  - `forja datos calidad <dataset_id>`.
  - `forja datos listar`, que lee el catálogo DuckDB.

## 2. Catálogo de nodos de la fase 1 (`core/graph/catalogo.py`, `core/indicators/`)

**Indicadores (15, pregunta 4).** Todos son nativos de MT5, para que la prueba golden
compare con la fórmula exacta de MetaQuotes; su código está en
`MQL5\Indicators\Examples\*.mq5`:
- medias: SMA, EMA, SMMA, LWMA, DEMA, TEMA;
- RSI;
- MACD (línea, señal, histograma);
- Estocástico (%K, %D);
- CCI;
- ATR;
- Bollinger (superior, media, inferior);
- ADX (+DI, −DI, ADX, versión `iADX`);
- Parabolic SAR;
- Desviación estándar.

**El resto de nodos** que exige el modelo de ejecución de §7 y el oráculo:

| Categoría | Nodos |
|---|---|
| Fuentes | `precio`; `precio_medio` ((bid+ask)/2, o bid + spread/2) (pregunta 1); `tiempo`; `mercado`; otro timeframe alineado al cierre |
| Niveles | Máximo y mínimo del día anterior (día del bróker); máximo y mínimo de N barras; rango del día anterior |
| Lógica y matemática | Comparaciones; cruza arriba y abajo; Y, O, NO; suma, resta, producto, división; valor hace N barras; media móvil de una serie; **primera vez en el día**; dentro de rango horario |
| Entradas | A mercado; **stop y límite** con expiración y cancelación; largo, corto o ambos; máximo de posiciones; OCO (la primera que toque) |
| Salidas | Stop fijo (precio, puntos o dinero), por ATR o por %; objetivo fijo, por ATR o múltiplo de R; trailing por ATR; breakeven; cierre parcial; salida por tiempo (N barras y **fin del día del bróker**); salida por señal contraria; cierre del viernes |
| Riesgo | Lote fijo; % de riesgo; riesgo fijo en dinero |

**Cada nodo llega con:**
- su prueba de **lookahead**: cortar los datos en t y comprobar que todo hasta t sale
  idéntico;
- su golden, si es indicador.

La plantilla MQL llega en la fase 3 (pregunta 2).

## 3. Motor (`core/engine/`)

**Arquitectura.** Es el motor híbrido de §7.

1. **Compilación del grafo.** Grafo validado → plan de ejecución en orden topológico, sin
   lógica duplicada a mano (principio 7). Cada nodo es una función pura de arrays.
2. **Señales.** Se calculan vectorizadas en el **timeframe de la estrategia**, con cada
   barra cerrada.
3. **Ejecución en la serie base.** M15 o M1: la de menor resolución disponible, como en los
   motores del vault. Una señal al cierre de la barra t del timeframe de la estrategia se
   ejecuta en la apertura de la primera barra base posterior (t+1).
4. **Bucle de órdenes en Numba** (`@njit`, sin `fastmath`, ADR-0012). Va sobre arrays
   planos y es la misma maquinaria para las órdenes del grafo y para las **entradas
   arbitrarias en lote** (ADR-0005).

**Reglas de ejecución** (§7, todas con su prueba a mano):
- Los largos entran al ask y salen al bid; los cortos, al revés. Sin ask, se usa bid +
  spread.
- Si el stop y el objetivo caen en la misma barra base, cuenta el stop.
- **Gap.** Un stop saltado por un gap se ejecuta en la apertura del gap. Una orden stop
  saltada se rellena en la apertura. En su vela de entrada, una orden stop usa su nivel.
- **Slippage:** fijo, aleatorio (con `PCG64` y la semilla) o proporcional al ATR.
- **Comisión:** según la ficha (por lote o % del nominal, ida y vuelta).
- **Swap.**
  - Se cobra por noche del bróker, con el triple swap en el día de la ficha.
  - **Una salida exacta en el cierre del día (17:00 NY) no paga esa noche** (lección del
    ADR-0011).
- **Conversión a la divisa de la cuenta** con el par de conversión a la misma hora. La
  cuenta va en USD por defecto (pregunta 7).
- **Reglas del bróker:**
  - lote mínimo, máximo y paso;
  - nivel mínimo de stops (se ajusta y se anota en el registro de eventos);
  - margen con el apalancamiento de la cuenta y stop out.
- **OCO ambiguo.** Si las dos órdenes de un OCO se tocan en la misma barra base, la regla
  es configurable. Por defecto se descarta, como en la nota 86, y se anota.

**Salidas del motor:**
- operaciones: entrada, salida, dirección, tamaño, motivo, MAE, MFE, comisión, swap,
  duración y régimen (vacío);
- curva de capital por barra y curva de drawdown;
- registro de eventos;
- todo en Arrow, para que el registro de pruebas guarde los retornos (ADR-0007).

**Determinismo.** Misma entrada y semilla, resultado idéntico bit a bit (la prueba se
ejecuta dos veces y compara bytes).

**Rendimiento.** Hay una prueba de referencia (`tests/perf/`):
- 60.000 barras H1 con un cruce de EMAs, stop por ATR y riesgo %, en menos de 0,2 s
  después de compilar Numba;
- con la ejecución sobre la base M15, son unas 240.000 barras base.

El tiempo se registra para detectar retrocesos de más del 20 % (§14).

## 4. Métricas (`core/metrics/`)

Todas las de §7, más VaR y CVaR al 95 % (ADR-0019):

| Grupo | Métricas |
|---|---|
| Rentabilidad | Beneficio neto, retorno total, CAGR, beneficio por año y por mes |
| Riesgo | DD máximo (% y dinero), duración del peor DD, Ulcer Index, volatilidad anualizada, peor día, peor mes, VaR y CVaR al 95 % |
| Ratios | Sharpe (con la convención de §7 por clase de activo, mostrada junto a la cifra), Sortino, Calmar, MAR, profit factor, recovery factor, SQN |
| Operaciones | Número, acierto, ganancia y pérdida medias, expectativa en dinero y en R, mejor y peor operación, rachas, duración media, exposición |
| Estabilidad | R² de la curva, estancamiento máximo, % del beneficio del mejor año y del 5 % de mejores operaciones |
| Distribución | Asimetría, curtosis y curtosis robusta, t de la expectativa y su p, P1 de las operaciones |
| Desgloses | Por año, mes, día de la semana, hora (mapa de calor) y dirección |
| MAE y MFE | Percentiles, ΣMFE/ΣMAE y eficiencia del MFE |

Cada métrica se prueba contra un cálculo a mano en una serie de juguete.

## 5. `forja backtest` y su reporte

- **Comando.** `forja backtest <estrategia.json> --data XAUUSD --tf H1 [--desde --hasta
  --dataset --semilla --sin-costes]`.
- **Lo que hace, en orden:**
  1. carga y valida el grafo;
  2. resuelve el dataset (pregunta 6);
  3. ejecuta;
  4. **registra la prueba** en `data_store/forja.sqlite`, con el tipo `backtest` y el tramo
     `completo`, o el que corresponda;
  5. escribe su manifiesto;
  6. genera el reporte en `data_store/resultados/<prueba_id>/`.
- **Costes.** Activos por defecto. `--sin-costes` marca el reporte en rojo en todas sus
  páginas (principio 6).
- **El reporte.** Es un HTML autocontenido con las pestañas del Runner de StratOS
  (ADR-0019):

  | Pestaña | Contenido |
  |---|---|
  | Resumen | Las métricas principales |
  | Curva de equity | La curva de capital |
  | Regímenes | "Disponible en la fase 5" |
  | Operaciones | La lista de operaciones |
  | Análisis | Desgloses y MAE/MFE |
  | Riesgo | La cola: VaR, CVaR, curtosis y P1 |
  | Montecarlo | "Disponible en la fase 2" |

  Siempre muestra el manifiesto y el número de pruebas registradas de esa estrategia
  (§13). No promete nada: es "simulación sobre datos pasados".

## 6. Regresión con el oráculo (ADR-0011)

1. **Generar el oráculo una vez.**
   - Se ejecutan las funciones `regla_T12`, `regla_T13`, `regla_T34`, `simular` y
     `resultado` de `nota86/techain.py`.
   - Se leen de la rama con `git show`, sin tocar el vault, en un entorno aparte:
     `uv run --with pandas`, porque el núcleo no usa pandas.
   - Se guardan sus operaciones (entrada, dirección, precio, salida, motivo y % neto) como
     fixture en `tests/fixtures/oraculo/`. Son unos cientos de filas.
2. **Escribir T12, T13 y T34 como grafos JSON** en `tests/fixtures/grafos/`. Se usan los
   nodos de la sección 2, con `precio_medio` para los niveles, como hace el oráculo.
3. **Prueba.** Forja, sobre el dataset importado del mismo CSV, da **las mismas
   operaciones**:
   - entrada y salida idénticas;
   - precio y % neto con tolerancia de 1e-9.

   Es una prueba local: se salta en la CI cuando el dataset no está.
4. **Si no coinciden,** se informa de la primera divergencia (barra, valor en cada lado y
   motivo), y se arregla Forja o se documenta una diferencia justificada en un ADR.

## 7. Golden contra MT5 (pregunta 3)

1. Un script MQL5 (`mql/export_scripts/exportar_indicadores.mq5`):
   - crea un **símbolo personalizado** con las mismas velas que usa Forja (por ejemplo,
     XAUUSD H1 de 2023-2024, importado del CSV que exporta Forja);
   - calcula los 15 indicadores nativos;
   - vuelca sus valores a CSV en `Common\Files`.

   Así MT5 y Forja calculan sobre velas idénticas.
2. Los CSV se copian a `tests/golden/datos/` y la prueba exige un error relativo < 1e-6
   (§14), descontando las primeras N barras de calentamiento de cada indicador.
3. El mismo script de exportación de datos del bróker (`exportar_datos.mq5`) se prueba con
   la cuenta demo de MetaQuotes que ya está en el MT5 del PC. Es una prueba de que el
   script funciona, no de datos de bróker real.

## 8. Pruebas de la Fase 1 (se escriben antes del código)

| Prueba | Qué comprueba |
|---|---|
| `test_importar_dukascopy` | CSV de juguete con bid y ask → dataset; ts en ns; años vacíos ignorados; sha256 de origen |
| `test_calidad` | Detecta duplicados, huecos, OHLC incoherente, ceros, saltos y relleno en una serie sembrada |
| `test_dia_broker` | 17:00 NY con horario de verano (marzo y noviembre); sábados y domingos fuera |
| `test_remuestreo` | M15 → H1, H4 y D1: OHLC, ask, volumen y spread; alineación al día del bróker |
| `test_golden_<indicador>` | 15 pruebas contra MT5, error < 1e-6 |
| `test_lookahead_<nodo>` | Corte en t: hasta t idéntico, en todos los nodos del catálogo |
| `test_motor_a_mano_*` | Los 10 escenarios de §14: stop y objetivo en la misma barra, gap en stop, gap en orden stop, swap, triple swap, salida exacta a las 17:00 sin swap, conversión de divisa, cierre parcial, breakeven, nivel mínimo de stops |
| `test_propiedades` | Con Hypothesis: más costes nunca aumentan el beneficio; la suma de las operaciones iguala la curva; invertir la señal invierte las operaciones |
| `test_determinismo` | Misma entrada y semilla dos veces → bytes idénticos |
| `test_lote_arbitrario` | Entradas arbitrarias en lote = mismas operaciones que el grafo equivalente (ADR-0005) |
| `test_metricas` | Cada métrica contra un cálculo a mano |
| `test_backtest_cli` | Extremo a extremo con datos de juguete: registra la prueba, escribe el manifiesto (que verifica) y el reporte; `--sin-costes` marcado |
| `test_oraculo_T12/T13/T34` | Mismas operaciones que la nota 86 (local) |
| `test_rendimiento` | 60.000 barras H1 < 0,2 s (local; en la CI, solo informa) |

## 9. Dependencias nuevas

| Dependencia | Para qué |
|---|---|
| `jinja2` | Reporte HTML; después, el generador MQL de la fase 3 |
| `hypothesis` | Solo desarrollo |
| ECharts | Incrustado en el reporte (pregunta 8), sin dependencia de Python |

Todas con la versión fijada. Nada de pandas en `core/`.

## Orden de trabajo y commits

1. Datos: pruebas, importadores, calidad, día del bróker, remuestreo y CLI de datos.
   Importar los 7 mercados prioritarios del ADR-0008.
2. Indicadores: scripts MQL5 de exportación, goldens y los 15 indicadores hasta verde.
3. Nodos restantes de la sección 2, con su prueba de lookahead.
4. Motor: pruebas a mano y de propiedades primero; después compilación del grafo, bucle
   Numba, costes, reglas del bróker y lote arbitrario.
5. Métricas.
6. `forja backtest`, registro, manifiesto y reporte HTML.
7. Oráculo T12/T13/T34 y prueba de rendimiento.
8. Cierre: criterios uno por uno con su evidencia, y revisión por un subagente buscando
   lookahead y diferencias con MT5 (§17).

## Preguntas antes de escribir código

1. **Precio de las señales.**
   - La spec fija OHLC = bid, y el EA en MT5 ve el bid. El oráculo de la nota 86 calcula
     sobre el precio medio.
   - **Propuesta:** señales sobre bid por defecto, por paridad con MT5, y una fuente
     `precio_medio` explícita que usan los grafos del oráculo.
2. **Plantillas MQL.**
   - `CLAUDE.md` dice que cada nodo nuevo llega con su plantilla MQL, pero el generador es
     de la fase 3.
   - **Propuesta:** en la fase 1 cada nodo llega con su prueba de lookahead y su golden.
     Las plantillas se escriben en la fase 3, y hasta entonces el catálogo marca esos
     nodos como "no exportables".
3. **Golden contra MT5.**
   - **Propuesta:** un símbolo personalizado con nuestras velas, en tu MT5 con la cuenta
     demo MetaQuotes-Demo que ya tienes. Yo escribo los scripts.
   - **Para ejecutarlos, dos opciones:**
     - los arrastras tú al gráfico una vez;
     - o lanzo `terminal64.exe` por línea de comandos con un `.ini` de arranque.
   - ¿Cuál prefieres?
4. **Los 15 indicadores.**
   - **Propuesta:** SMA, EMA, SMMA, LWMA, DEMA, TEMA, RSI, MACD, Estocástico, CCI, ATR,
     Bollinger, ADX, Parabolic SAR y Desviación estándar. Todos nativos de MT5.
5. **Barras de relleno de Dukascopy** (planas, volumen 0, en festivos).
   - **Propuesta:** se eliminan al importar y se registran en `calidad.json`. Así el motor
     sabe que faltan, en vez de operar barras inventadas.
6. **Qué dataset usa `--data XAUUSD`.**
   - **Propuesta:** el más reciente del almacén que contenga el símbolo, con `--dataset`
     para fijar otro. El manifiesto guarda siempre cuál se usó.
7. **Cuenta por defecto.**
   - **Propuesta:** 10.000 USD, apalancamiento 1:100 y stop out al 50 %. Todo
     configurable.
8. **Gráficos del reporte.**
   - **Propuesta:** ECharts incrustado en el HTML, unos 1 MB por reporte. Funciona sin
     internet y es la librería que usará la interfaz.
9. **Corrección del ADR-0008.**
   - **Propuesta:** el forex empieza en 2012, no en 2010. Se añade una nota de corrección
     al ADR con lo comprobado.

## Respuestas aprobadas (2026-10-28)

Adrián aprobó el plan con **todas las propuestas**:

1. Las señales van sobre bid por defecto. La fuente `precio_medio` es explícita, y la usan
   los grafos del oráculo.
2. En la fase 1, cada nodo llega con su prueba de lookahead (y su golden, si es
   indicador). Las plantillas MQL se escriben en la fase 3. Hasta entonces, el catálogo
   marca esos nodos como "no exportables".
3. Los golden salen de un símbolo personalizado en el MT5 del PC, con la cuenta demo
   MetaQuotes-Demo. Claude lanza `terminal64.exe` por línea de comandos con un `.ini` de
   arranque.
4. Los 15 indicadores son SMA, EMA, SMMA, LWMA, DEMA, TEMA, RSI, MACD, Estocástico, CCI,
   ATR, Bollinger, ADX, Parabolic SAR y Desviación estándar.
5. Las barras de relleno de Dukascopy se eliminan al importar y se registran en
   `calidad.json`.
6. `--data` usa el dataset más reciente que contenga el símbolo. `--dataset` fija otro, y
   el manifiesto guarda cuál se usó.
7. La cuenta por defecto es de 10.000 USD, con apalancamiento 1:100 y stop out al 50 %.
8. Los gráficos del reporte van con ECharts incrustado en el HTML.
9. El ADR-0008 lleva una nota de corrección: el forex empieza en 2012.

## Cierre de la fase (2026-10-29)

### Criterios, uno por uno

| # | Criterio | Evidencia |
|---|---|---|
| 1 | Script MQL5 de exportación | `mql/export_scripts/exportar_datos.mq5`, lanzado con `scripts/exportar_mt5.py` en la cuenta MetaQuotes-Demo. El servidor va en EET: lo confirma la comparación con Dukascopy (mediana de 1 punto) |
| 2 | Importadores con reporte de calidad | Dukascopy: los 7 mercados del vault importados (EURUSD, GBPUSD y USDJPY desde 2011-2012; XAUUSD, GDAXI, ES y NQ desde 2013), con `calidad.json`. MT5 y Binance: `tests/unit/test_importar_mt5_binance.py` |
| 3 | Remuestreo con cierre configurable y horario de verano | `core/data/remuestreo.py` y `core/data/tiempo.py`; `tests/unit/test_datos_fase1.py` |
| 4 | 15 indicadores con golden contra MT5 (< 1e-6) | `tests/golden/`: 24 pruebas, con 0 discrepancias. El SAR reproduce el `iSAR` nativo |
| 5 | Motor con el modelo completo de §7 | `docs/motor.md` |
| 6 | Pruebas a mano, de propiedades, de lookahead y de determinismo | 35 escenarios a mano en `test_motor.py`; Hypothesis y determinismo bit a bit en `test_propiedades.py`; 93 pruebas de lookahead (todos los nodos y el motor) |
| 7 | Métricas de §7 con VaR y CVaR | `core/metrics/metricas.py`; `tests/unit/test_metricas.py` |
| 8 | `forja backtest` con reporte HTML, registro y manifiesto | `tests/unit/test_backtest_cli.py`; reporte revisado en el navegador (gráficos dibujados, sin errores en la consola) |
| 9 | 10 años de H1 en menos de 0,2 s | 58.673 barras H1 sobre 234.692 M15: 0,027 s |
| 10 | Oráculo de la nota 86 | T12, T13 y T34: las 5.543 operaciones idénticas, también tras las correcciones de la revisión |
| 11 | Simulación en lote (ADR-0005) | `nucleo.simular_lote` usa la misma `revisar_barra`; `test_lote_arbitrario_usa_la_misma_maquinaria` |

En total hay 365 pruebas en verde, más la pasada de cobertura sin JIT (≥ 85 %), ruff y mypy.

### Revisión (lookahead, fugas del holdout y diferencias con MT5)

Un subagente revisó el código de la fase. Se corrigió, con su prueba, todo lo que daba
ventajas falsas, fallaba en silencio o miraba al futuro:

1. **Holdout por timeframe.** Cada (símbolo, timeframe) tenía su propio corte, así que un
   H4 podía ver el holdout de un H1. Ahora el corte es del activo, como dice el ADR-0003, y
   se fija al importar. Las aperturas se cuentan por activo, y un registro antiguo se migra
   al abrirlo. Además, una barra base solo entra si termina antes del corte.
2. **Límite y objetivo en la misma barra.** En la barra en que se llena una límite, el
   objetivo, el parcial y el breakeven esperan: el extremo favorable pudo llegar antes del
   llenado.
3. **Stop out solo al cierre.** Ahora se mide con el peor precio de la barra y liquida a ese
   precio.
4. **Conversión con el cierre.** El USDJPY convertía con 1/cierre, que el motor usaba ya en
   la apertura. Ahora usa 1/apertura.
5. **Más de 256 casillas.** Una posición o una pendiente sin sitio deja el evento
   `sin_casilla_libre`, en vez de perderse en silencio.
6. **Stop u objetivo ATR en el calentamiento.** Antes, sin stop no se entraba sin aviso, y
   sin objetivo se entraba sin él. Ahora no se entra en ninguno de los dos casos, y queda
   el evento `orden_sin_nivel`.
7. **Primer retorno diario.** Ahora se mide contra el capital inicial.

Se mantiene, documentado: una orden pendiente cuyo nivel ya está cruzado al colocarla se
llena en la apertura. Coincide con el oráculo, y es lo que hará el EA (una orden a mercado).

### Lo que queda para la paridad de la fase 3

Está en `docs/motor.md`, en «Diferencias conocidas con MT5»:
- swap en la apertura del día siguiente;
- comisión entera a la salida;
- nivel mínimo de stops desde la entrada;
- MAE/MFE de la barra de llenado;
- curva marcada al cierre de la estrategia;
- capital negativo sin truncar;
- límite con gap a favor.
