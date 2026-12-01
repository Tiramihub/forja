# Forja — plataforma de bots de trading: especificación técnica

Versión 1.2 · 2026-10-28 · Adrián. Este documento parte de la versión del 2026-10-25 (PDF,
31 páginas). Los cambios aprobados desde entonces van marcados con
**Cambio (ADR-NNNN)** y se explican en `docs/decisiones/`.

## 1. Resumen, objetivo y alcance

La plataforma replica el flujo completo de StratOS con software libre y sin
suscripciones: diseñar un bot sin programar, probarlo, optimizarlo, validarlo y
exportarlo a MetaTrader. Además, va más lejos en rigor estadístico. Nombre provisional:
**Forja**.

**Objetivo:** encontrar las mejores ventajas para bots de trading y llevarlas a MetaTrader
con pruebas reproducibles de que no son suerte ni sobreajuste.

> **Cambio (ADR-0042):** el foco es buscar ventajas y elegir las mejores; la validación es lo
> que hace que unos buenos números sean de fiar. Un veredicto "Robusto" significa que la ventaja
> aguantó todo lo que podía tumbarla. Los resultados son sobre datos pasados y lo dice una sola
> nota discreta, no un aviso en cada pantalla.

- **Usuario principal:** Adrián, para uso personal. El diseño multiusuario no se requiere
  en v1, pero no se toma ninguna decisión que lo impida.
- **Resultado de cada flujo:** un EA compilado para MT5 (y MT4), su código fuente `.mq5`
  y un reporte de validación con veredicto y manifiesto de reproducibilidad.

### Equivalencias con StratOS

| Función en StratOS | Módulo en Forja | Fase |
|---|---|---|
| Datos incluidos (544 mercados, M1 a D1) | Módulo de datos (§4) | 1 |
| Backtest Runner | Motor de backtest y métricas (§7) | 1 |
| Optimización Auto-Pro (Top 5, meseta o pico) | Optimizador con detección de meseta (§8) | 2 |
| Suite de Validación | Suite de validación (§9) | 2 |
| Exportación compilada a MT4/MT5 | Generador MQL y paridad (§11) | 3 |
| Lienzo visual, biblioteca, Bot Legendario | Constructor visual y plantillas (§6) | 4 |
| Analista y clima de 5 estados | Clasificador y analizador de regímenes de 7 estados (§10, ADR-0019) | 5 |
| Estudio de indicadores, Quant Lab, Fusionador, Ingeniería inversa, Recrear como EA | Quant Lab (§10) | 5 |
| Copilot, Wizard, Ingeniero IA, Análisis IA | Copilot (§6) | 6 |
| Prop Firm | Módulo prop firm (§12) | 6 |
| Correlación de portfolios | Portafolio (§12) | 6 |
| GenomeLab, Diseñador Auto-Pro multi-régimen | GenomeLab y multi-régimen (§12) | 7 |
| Gestor y Guardian (auto-pausa) | Guardian (§5 y §10) | 5 |
| Importar EA | Importador limitado (§11) | 7 |
| Replay y simulación | Replay (§12) | 7 |
| Vision Lab (proyección a 365 días) | Vision Lab como escenarios de estrés (§9, ADR-0016) | 2 |
| Análisis cuantitativo de mercado | Análisis cuantitativo de mercado (§10, ADR-0019) | 5 |
| Bloques de IA (Random Forest, Q-learning, Smart Router), Self-Healer | Nodos de IA y Self-Healer (§10, ADR-0017 y ADR-0018) | 5 |
| Correlation Lab, Challenge Architect | Portafolio y prop firm (§12) | 6 |
| Diagnóstico de estrategia, Blueprint, huella del bot | Constructor visual (§6, ADR-0019) | 4 |

**Cambio (ADR-0016 a ADR-0023):** la referencia es el plan **Power AI** de StratOS, el
más completo, y Forja replica todos sus módulos y su línea visual. El contraste módulo a
módulo y las capturas están en `docs/contraste-stratos.md` y `docs/referencia/stratos/`.
Forja es de uso personal: no tiene planes ni créditos, y todo está desbloqueado.

### Dónde Forja supera a StratOS

- Entrega el código fuente `.mq5`, no solo el compilado.
- Registra cada prueba hecha y corrige el veredicto por el número de intentos (Deflated
  Sharpe, PBO).
- Reserva un tramo final de datos que nunca se toca hasta el examen final.
- Verifica automáticamente que el EA en MetaTrader produce las mismas operaciones que el
  motor interno.
- Calibra la propia suite: comprueba que rechaza estrategias aleatorias y detecta
  ventajas plantadas.
- **Cambio (ADR-0005):** separa la ventaja de la regla de la deriva del activo con un
  control de beta obligatorio.

## 2. Principios no negociables

Estas reglas mandan sobre cualquier otra decisión de diseño. Si una función las viola, la
función se rehace.

1. **Sin mirar al futuro (lookahead).**
   - Una señal en la barra t usa solo datos cerrados hasta t y se ejecuta en la apertura
     de t+1, salvo un modelo intrabarra explícito.
   - Los datos de timeframe superior se alinean al cierre de su barra, nunca a su
     apertura.
2. **Reserva final intocable (holdout).**
   - El último 20 % del histórico de cada activo queda bloqueado.
   - Solo se abre una vez por estrategia candidata, y cada apertura queda registrada.
   - **Cambio (ADR-0015):** el 20 % se mide en tiempo de calendario y el corte se congela
     al registrar el activo por primera vez.
   - **Cambio (ADR-0003):** las aperturas se cuentan también **por activo**. El holdout de
     un activo se gasta al abrirse para varias candidatas, y el veredicto lo dice.
   - **Cambio (ADR-0037):** ninguna pantalla dibuja precios posteriores al corte, salvo el
     resultado del examen.
3. **Toda prueba cuenta.** Cada backtest, combinación optimizada o variante genética se
   anota en un registro de pruebas (trial log). Ese número entra en el veredicto final.
   **Cambio (ADR-0015):** al número N solo suman las pruebas de selección distintas. Las
   repeticiones exactas, las de robustez y la paridad se registran, pero no suman.
   **Cambio (ADR-0036):** la vista previa y el Flow Heatmap no son pruebas, porque solo
   enseñan señales, nunca resultados.
4. **Determinismo.** Misma estrategia, mismos datos, misma versión del motor y misma
   semilla producen el mismo resultado bit a bit en la misma plataforma.
   - **Cambio (ADR-0012):** entre plataformas distintas (x86 frente a ARM) se exige una
     tolerancia de 1e-9 relativa.
5. **Reproducibilidad.** Cada resultado guarda un manifiesto con el hash del dataset, el
   hash de la estrategia, la versión del motor, los parámetros, la semilla y el modelo de
   costos.
6. **Costos siempre activos.** Spread, comisión, swap y slippage están activados por
   defecto. Un backtest sin costos se marca como tal en toda la interfaz.
7. **Una sola fuente de verdad.** El grafo JSON de la estrategia alimenta tanto al motor
   Python como al generador MQL. Nunca se mantienen dos lógicas a mano.
8. **Lo que no pasa por MetaTrader no se opera.** Cada EA exportado se ejecuta en el
   Strategy Tester de MT5 y se compara con el motor interno antes de ir a demo.
9. **Honestidad en la interfaz.** Ninguna cifra sin su intervalo o su contexto: se
   muestra cuántas pruebas se hicieron, y nunca "100 % de probabilidad" sin el tamaño de
   muestra.
10. **Escalera hacia dinero real.** Ningún paso se salta:
    backtest → suite de validación → holdout → paridad con MT5 → demo durante al menos
    3 meses o 50 operaciones → real con el riesgo mínimo.

## 3. Arquitectura y stack

El núcleo es una librería Python sin dependencias web, usable desde la línea de comandos.
La API y la interfaz son capas encima. Así cada fase entrega algo usable aunque la
interfaz no exista todavía.

- El CLI usa el núcleo directamente.
- La web y el Copilot pasan por la API.
- El trabajo pesado corre en workers locales o en Oracle.

### Stack

| Capa | Tecnología | Por qué |
|---|---|---|
| Núcleo de cálculo | Python, NumPy, Polars, Numba | Indicadores vectorizados; bucle de órdenes compilado con Numba |
| Almacenamiento de datos | Parquet (PyArrow) + DuckDB | Rápido, columnar, consultas SQL sobre archivos |
| Proyectos y registro de pruebas | SQLite (PostgreSQL opcional después) | Sin servidor en v1 |
| API | FastAPI + Pydantic v2 | Los mismos esquemas validan el grafo en API y núcleo |
| Trabajos pesados | Cola Redis + RQ; `ProcessPoolExecutor` en modo local. **Cambio (ADR-0035):** hasta la fase 7, solo el modo local. **Cambio (ADR-0052):** Redis sin RQ, con `forja worker`; MT5 sigue en la cola local | Optimizaciones y validaciones en paralelo, con progreso |
| Interfaz | React + TypeScript + Vite, TanStack Query | Estándar y mantenible |
| Lienzo | React Flow | Nodos y conexiones tipadas |
| Gráficos de velas | Lightweight Charts (código abierto) | Velas, señales y operaciones sobre el gráfico |
| Gráficos de métricas | Apache ECharts | Mapas de calor, superficies, abanicos de Monte Carlo |
| Generación MQL | Plantillas Jinja2 | Determinista, sin IA |
| Compilación y paridad | MetaEditor y terminal MT5 por línea de comandos | Requiere Windows o Wine en x86 |
| Copilot | Cliente LLM intercambiable | Claude Code (`claude -p`) y, de reserva, Ollama local (**cambio, ADR-0049**) |
| Empaquetado | Docker Compose | Mismo entorno en PC y servidor |

**Cambio (ADR-0002):** la versión de Python se fija en **3.14**, la del PC, dentro de un
entorno `uv`. Numba 0.68 tiene ruedas para 3.14.

### Despliegue

- **Local (PC):** todo el sistema; es el modo por defecto.
- **Servidor Oracle Cloud:** workers remotos para optimizaciones largas, paper trading y
  monitor en vivo. Las instancias Ampere son ARM: corren el núcleo Python sin problema,
  pero MetaTrader 5 no corre de forma fiable ahí.
- **Máquina Windows:** compilación con MetaEditor, Strategy Tester para la paridad y
  cuentas demo. **Cambio (ADR-0009):** es el PC de Adrián, que ya tiene MT5 instalado.

### Estructura del repositorio

```
forja/
  CLAUDE.md                # reglas para Claude Code (§17)
  docs/spec.md             # este documento
  docs/decisiones/         # registro de decisiones (ADR)
  core/                    # librería Python pura, sin web
    data/                  # ingesta, limpieza, remuestreo, calidad
    graph/                 # esquema del grafo, validación, catálogo de nodos
    indicators/            # cada indicador con su prueba golden
    engine/                # motor de backtest
    metrics/
    optimize/
    validate/              # suite de validación
    regime/
    quantlab/
    codegen/               # grafo -> MQL5 / MQL4
    parity/                # comparación con el Strategy Tester de MT5
    portfolio/
    propfirm/
    genome/
    trials/                # registro de pruebas
  cli/                     # comandos: forja backtest, forja validate...
  api/                     # FastAPI
  workers/
  web/                     # React
  mql/templates/           # plantillas Jinja2 de EA e indicador
  mql/export_scripts/      # scripts MQL5 para volcar datos del broker
  tests/
    unit/ golden/ parity/ lookahead/ calibration/ e2e/
  data_store/              # Parquet; fuera de git
```

Ejemplo de uso del núcleo sin interfaz:
`forja backtest estrategias/cruce_ema.json --data XAUUSD --tf H1 --desde 2012-01-01`.

## 4. Módulo de datos

La fuente preferida es el historial del propio broker exportado desde MT5, porque son los
precios con los que el EA operará. Las demás fuentes cubren lo que el broker no da.

**Cambio (ADR-0008):** mientras no haya broker elegido, la fase 1 trabaja con el
histórico de Dukascopy (bid y ask, M1 y M15) que ya existe en
`D:\Cerebro\Claude\backtest\`, importado al formato canónico. Mercados prioritarios: oro,
índices CFD y forex mayores.

**Cambio (ADR-0023):** en paralelo a la fase 2 se descarga un catálogo amplio,
comparable al de StratOS (unos 500 mercados de forex, metales, materias primas, índices,
cripto y acciones, de M1 a D1), con el mismo formato canónico y reporte de calidad.

### Fuentes

| Fuente | Activos | Resolución | Uso |
|---|---|---|---|
| Script MQL5 propio que vuelca `CopyRates` y `CopyTicks` a CSV | Lo que ofrezca el broker | Ticks y M1 | Fuente principal; base de la paridad |
| Dukascopy (descarga histórica) | Forex, metales, índices CFD | Ticks con bid y ask | Históricos largos y spread real |
| Binance (archivos públicos de datos históricos) | Cripto | 1 minuto | Cripto y paper trading |
| yfinance o Stooq | Acciones, ETF, índices | Diario | Solo diario; el intradía es poco fiable |
| CSV del usuario | Cualquiera | Cualquiera | Importador con mapeo de columnas |

### Formato canónico

- Parquet particionado por `simbolo/timeframe/año`.
- Columnas:
  - `ts`: UTC, int64 en nanosegundos, apertura de la barra;
  - `open`, `high`, `low`, `close`, `tick_volume`;
  - `spread`: en puntos, opcional;
  - `bid`/`ask` cuando hay ticks.
  - **Cambio (ADR-0014):** `open`/`high`/`low`/`close` son bid, y hay columnas opcionales
    `ask_open`/`ask_high`/`ask_low`/`ask_close` cuando la fuente da barras ask. El motor
    usa ask si existe y, si no, bid + spread. Detalle en `docs/datos.md`.
- **Ficha de cada símbolo:** punto, dígitos, tamaño de contrato, valor del tick, divisa
  de beneficio, lote mínimo, máximo y paso, nivel mínimo de stops, swap largo y corto,
  día de triple swap, comisión, horario de sesión y apalancamiento.
- Cada dataset es inmutable y se identifica por su hash. Una corrección crea una versión
  nueva.

### Remuestreo y tiempo

- Se guarda M1 (y ticks si existen). M5 a D1 se derivan de M1 con las reglas estándar de
  OHLC.
- El cierre diario es configurable por broker (por defecto, 17:00 de Nueva York) y respeta
  el cambio de horario de verano.
- Las barras de fin de semana, festivos y cortes de sesión se registran, no se inventan.

### Limpieza y control de calidad

- Se detectan y registran:
  - duplicados y huecos;
  - barras con high < low u OHLC incoherente;
  - precios cero;
  - saltos anómalos (retornos más allá de un umbral de desviaciones), que se revisan
    antes de corregir.
- Los huecos nunca se rellenan con precios inventados; el motor sabe que faltan.
- Cada dataset genera un reporte de calidad: cobertura %, número y tamaño de huecos,
  anomalías, rango de fechas y spread medio por hora.

### Spread, conversión y contratos

- Spread real cuando hay ticks o columna de spread. Si no, modelo fijo o por hora del día,
  configurable por símbolo.
- Conversión a la divisa de la cuenta con la serie del par de conversión a la misma hora.
  Por ejemplo, los beneficios de EURJPY se pasan a USD con USDJPY.
- En índices y materias primas en CFD se detectan y marcan los saltos por cambio de
  contrato, para que no se lean como movimientos de precio.

### Descarga y catálogo

- Comando `forja datos descargar --fuente dukascopy --simbolo XAUUSD --desde 2010`, con
  reanudación si se corta.
- Catálogo navegable: símbolo, fuente, rango, timeframes disponibles y nota de calidad.
- Se respetan los términos de uso de cada fuente; los datos son de uso personal.

## 5. Modelo de estrategia y catálogo de nodos

Una estrategia es un grafo dirigido sin ciclos, guardado como JSON con esquema
versionado. El lienzo lo edita, el motor lo ejecuta y el generador lo traduce, sin otra
representación intermedia escrita a mano.

### Esquema del grafo

```json
{
  "schema_version": "1.0",
  "id": "cruce-ema-sar",
  "nombre": "Cruce EMA + Parabolic SAR",
  "simbolo_por_defecto": "XAUUSD",
  "timeframe": "H1",
  "nodos": [
    {"id": "ema_rapida", "tipo": "indicador.ema", "entradas": {"serie": "precio.close"},
     "params": {"periodo": {"valor": 20, "min": 5, "max": 100, "paso": 1, "optimizable": true}}},
    {"id": "ema_lenta", "tipo": "indicador.ema", "entradas": {"serie": "precio.close"},
     "params": {"periodo": {"valor": 50, "min": 20, "max": 300, "paso": 5, "optimizable": true}}},
    {"id": "cruce", "tipo": "logica.cruza_arriba", "entradas": {"a": "ema_rapida", "b": "ema_lenta"}},
    {"id": "entrada", "tipo": "orden.mercado", "entradas": {"senal": "cruce"},
     "params": {"direccion": {"valor": "largo"}}},
    {"id": "stop", "tipo": "salida.stop_atr",
     "params": {"multiplo": {"valor": 2.0, "min": 0.5, "max": 5, "paso": 0.25, "optimizable": true}}},
    {"id": "riesgo", "tipo": "riesgo.porcentaje", "params": {"riesgo_pct": {"valor": 1.0}}}
  ]
}
```

> **Cambio (ADR-0013):** la orden expone un puerto `orden` (tipo ORDEN). `stop` y `riesgo`
> se conectan a él con `"entradas": {"orden": "entrada"}`. Los puertos se referencian como
> `"nodo.puerto"`, y `"nodo"` a secas da la salida por defecto. El ejemplo completo está en
> `docs/grafo.md`.

> **Cambio (ADR-0047):** el LSTM se entrena con PyTorch en CPU (determinista) y se congela como
> ONNX; el motor lo evalúa con onnxruntime en float32 y el EA, de forma nativa. Solo MT5.

> **Cambio (ADR-0046):** el Q-learning es tabular (rasgos por tramos y su posición) y con memoria
> finita: arranca plano N barras antes, para que el motor y el EA lleguen a la misma posición.

> **Cambio (ADR-0045):** el enjambre vota con perceptrones y árboles alternos; la puerta de
> confianza y el Smart Router no aprenden: filtran una señal con la probabilidad de un modelo y
> eligen la sub-estrategia del régimen de cada barra.

> **Cambio (ADR-0044):** el Self-Healer mide los últimos cierres de su orden (profit factor, acierto
> y racha) y, degradado, recorta el lote, ajusta el stop y desactiva la condición desactivable que
> más pierde; la coma en papel solo con stop y objetivo.

> **Cambio (ADR-0043):** un nodo de IA puede llevar `modelo`, su modelo congelado. Entra en
> `hash_logica` y no en `hash_familia`; sin él, el nodo se entrena en walk-forward.

> **Cambio (ADR-0039):** el grafo puede llevar `lienzo`, con los grupos y las notas del lienzo.
> Es solo vista: no entra en `hash_logica` ni en `hash_familia`, y sí en `hash_completo`.

- **Puertos tipados:** serie numérica, señal booleana, evento, precio, tamaño, entero.
  El lienzo y el validador bloquean las conexiones de tipo incorrecto.
  **Cambio (ADR-0013):** se añade el tipo orden, y el precio es un subtipo de la serie (una
  entrada de precio solo admite precio).
- **Parámetros declarativos:** cada parámetro numérico declara mínimo, máximo, paso y si
  es optimizable. De ahí salen el optimizador, la prueba de sensibilidad y los `input`
  del EA.
  **Cambio (ADR-0024):** en el grafo 1.1, un parámetro de opción (por ejemplo, el lado de
  la orden) también puede ser optimizable, con su lista de `candidatos`.
- **Validación al guardar:** sin ciclos, sin nodos sueltos y sin entradas sin salida de
  riesgo. Toda estrategia debe tener stop de pérdida o una excepción explícita aceptada
  por el usuario.
- **Macro-nodos:** un subgrafo se puede guardar como bloque reutilizable, con sus propios
  parámetros expuestos.
- **Migraciones:** al cambiar `schema_version`, un migrador actualiza los grafos viejos;
  nunca se rompen estrategias guardadas.

### Catálogo de nodos

| Categoría | Nodos |
|---|---|
| Fuentes de datos | Precio (open, high, low, close, típico, mediano), otro timeframe (alineado sin lookahead), otro símbolo, hora, día de la semana, sesión, spread actual, volumen de ticks |
| Medias | SMA, EMA, WMA, SMMA, DEMA, TEMA, HMA, KAMA |
| Osciladores | RSI, Estocástico, StochRSI, CCI, Williams %R, MFI, ROC, Momentum, MACD |
| Tendencia | ADX y DMI, Aroon, Parabolic SAR, Ichimoku, Supertrend (**cambio, ADR-0038**: con memoria finita, para que el EA lo calcule igual) |
| Volatilidad | ATR, Bandas de Bollinger, Keltner, Donchian, desviación estándar, percentil de ATR |
| Volumen | OBV, VWAP de sesión, volumen de ticks |
| Niveles | Pivotes (clásico, Fibonacci, Camarilla), máximos y mínimos de N barras, fractales confirmados |
| Precio y estructura | Heikin Ashi, ZigZag confirmado, swings, ruptura de estructura (BOS/CHoCH), order blocks, FVG, zonas de liquidez |
| Lógica y matemática | Suma, resta, producto, división, valor absoluto, mín y máx, comparaciones, cruza arriba y abajo, Y, O, NO, dentro de rango, pendiente, valor hace N barras, barras desde un evento, retener señal N barras |
| Filtros | Horario y sesión, día de la semana, spread máximo, volatilidad, régimen, tendencia de timeframe superior, calendario de noticias (CSV opcional) |
| Entradas | A mercado, límite, stop, con expiración, largo o corto, máximo de posiciones, piramidación con tope |
| Salidas | Stop fijo, por ATR, por estructura o por %; objetivo fijo, por ATR o múltiplo de R; trailing por ATR, chandelier o escalonado; breakeven; cierre parcial; salida por tiempo; salida por señal contraria; cierre del viernes |
| Riesgo | Lote fijo, % de riesgo por operación, riesgo fijo en dinero, Kelly fraccional con tope, Kelly por régimen, modo recuperación, límite de pérdida diaria y total, máximo de operaciones al día |
| Guardian | Pausa tras N pérdidas seguidas, pausa por drawdown, pausa por régimen desfavorable, pausa por spread anómalo; Self-Healer sin reoptimización en vivo; guardián de anomalías (z-score de volatilidad, spread, gaps, datos congelados) |
| IA | Detector de régimen, Smart Router, Random Forest, puerta de confianza, perceptrón, LSTM (solo MT5), enjambre de modelos, agente Q-learning; todos entrenados en walk-forward y congelados al exportar |
| Escáneres | Escáner de 8 familias sobre las últimas N barras, con aviso de cambio de régimen |
| Gestión manual | Stop, objetivo, trailing y breakeven de operaciones abiertas a mano |
| Salida visual (indicadores) | Flecha, línea, histograma, zona, alerta; salidas de aviso, señal y continuación; stop y objetivo dibujados por ATR |

**Cambio (ADR-0017, ADR-0018 y ADR-0019):** se añaden las categorías IA, Escáneres y
Gestión manual, y los indicadores reconstruidos de StratOS: Order Blocks con mitigación
de 3 estados, Market Cipher, TDI, WaveTrend, TTM Squeeze, Supertrend con triple filtro,
dashboard multitemporal y Pattern Scalp. Cada nodo nuevo llega con su prueba de
lookahead y su plantilla MQL.

**Cambio (ADR-0072):** las salidas de freqtrade: `salida.roi` (objetivo escalonado por minutos
desde la entrada, neto de comisión, con `mantener`), `salida.trailing_pct` (dos distancias, se mueve con
el cierre) y `salida.senal_con_beneficio` (salida por señal solo con beneficio). Regla G18.

**Cambio (ADR-0070):** el «stop por estructura» llega como `salida.stop_nivel`, y se añaden
`salida.objetivo_nivel` (objetivo en un precio del grafo), `guardian.rr_minimo` (no entrar si el
objetivo queda a menos de N veces el riesgo, con el precio de llenado) y la salida `medio` de
`nivel.dia`. Los niveles son PRECIO y solo valen con `orden.mercado`.

**Cambio (ADR-0059):** nivel `rango_sesion` (máximo, mínimo y rango de una franja horaria del día
del bróker, fijos desde que la franja cierra) y el campo `habil_mes` del filtro de calendario (el
n-ésimo día hábil del mes, desde el principio o desde el final).

### Reglas para los indicadores

- Cada indicador reproduce la fórmula exacta de MetaTrader, comprobada contra valores
  exportados de MT5. Por ejemplo, el RSI usa el suavizado de Wilder y la SMMA usa la
  misma inicialización.
  - **Cambio (ADR-0029):** el SAR es el que ve un EA en el tester, calculado barra a barra.
  - **Cambio (ADR-0032):** un hueco (NaN) en medio de una serie no apaga el indicador: se aplica
    a cada tramo seguido de valores válidos.
  - **Cambio (ADR-0038):** los recursivos que el EA no puede calcular con todo el historial
    (Supertrend) tienen memoria finita, para que motor y EA den lo mismo.
- Los indicadores que repintan (ZigZag, fractales, swings) solo existen en versión
  confirmada: la señal aparece cuando el punto ya es definitivo, con su retraso real.
- Los nodos de estructura (order blocks, FVG, BOS) documentan su definición exacta en el
  propio catálogo, porque no hay un estándar único.

## 6. Constructor visual y Copilot IA

El lienzo edita el grafo JSON y nada más. La IA propone cambios al grafo, que el usuario
acepta o rechaza, y nunca escribe código MQL.

### Lienzo

- Paleta de nodos con buscador, agrupada por las categorías del catálogo.
- Puertos con color por tipo; una conexión inválida no se puede soltar.
- Panel de propiedades: valor, rango de optimización y descripción de cada parámetro.
- Validación en vivo: los nodos sueltos, los ciclos, los tipos y la falta de stop se
  marcan en rojo con el motivo.
- Vista previa instantánea: las señales del grafo se dibujan sobre velas reales mientras
  se edita, con datos en caché.
- Deshacer y rehacer ilimitados; copiar y pegar nodos; agrupar en macro-nodos; notas sobre
  el lienzo.
- Atajos de teclado y modo de solo lectura para versiones antiguas.
- Ejecución con un clic: backtest rápido, optimizar, validar, exportar.
- **Cambio (ADR-0019 y ADR-0021):** la línea visual es la de StratOS.
  - **Barra superior:** salud, riesgo, régimen y estilo; estado de guardado;
    conmutador MQL4/MQL5; Compile.
  - **Barra lateral:** flujos base, flujos del proyecto, buscador y categorías.
  - **Tarjeta de cada orden:** distingue los valores que llegan por cable de los
    parámetros del nodo.
  - **Flow Heatmap y diagnóstico de estrategia:** cuánto se cumple cada condición y
    cuál lo bloquea todo.
  - **Autodisposición** del grafo.
- **Blueprint** guiado (6 pasos) y avanzado (9 pasos): diseño por formulario, con
  exclusiones y largo y corto independientes, que produce un grafo.

### Biblioteca y asistente de inicio

- Plantillas de estrategias base: cruce de medias, ruptura de Donchian, reversión con RSI
  y Bollinger, tendencia con Supertrend, ruptura de rango de sesión.
- Asistente: se elige estilo (scalping, intradía, swing), mercado y nivel de riesgo, y se
  obtiene una plantilla configurada como punto de partida.
- Cada plantilla trae su reporte de validación en datos de ejemplo, para que se vea qué
  tan frágil es antes de usarla.
- **Cambio (ADR-0019):** la biblioteca de bots y de indicadores se filtra por régimen y
  por Hurst, y cada bot tiene su **huella**: perfil, Hurst y compatibilidad con mercado y
  timeframe. La huella no es un backtest, y la pantalla lo dice.

### Copilot

- El modelo recibe el catálogo de nodos (con sus esquemas) y el grafo actual. Responde
  con operaciones JSON validadas: `agregar_nodo`, `conectar`, `cambiar_parametro`,
  `eliminar`.
- El usuario ve el cambio como diferencia sobre el lienzo y lo acepta por partes o
  completo; todo se puede deshacer.
- Funciones:
  - describir una idea en español y obtener el grafo;
  - explicar un nodo o la estrategia completa;
  - sugerir el siguiente paso.
- **Auditoría de estrategia.** Primero reglas fijas: sin stop, riesgo por operación
  mayor del 2 %, condiciones contradictorias, parámetros en el borde de su rango,
  demasiados nodos para la cantidad de operaciones. Luego, el comentario del modelo.
- Proveedor configurable en ajustes: Claude API u otro compatible, o un gateway propio.
  Las claves van en variables de entorno.
- **Cambio (ADR-0049):** sin clave de API. Por defecto, Claude Code sin interfaz (`claude -p`,
  con la sesión del usuario y sin herramientas); Ollama local solo cuando Claude Code no se puede
  usar. Cada respuesta dice qué proveedor la dio.
- **Límites:** el Copilot no ve cuentas, credenciales ni dinero, y no puede exportar ni
  operar.
- **Cambio (ADR-0010):** el proveedor se decide en la fase 6.
- **Cambio (ADR-0022):** modo **Bot Legendario**.
  - Recibe estilo, mercado, tipo, timeframe y riesgo, y busca en internet con las fuentes
    citadas.
  - Termina en un informe y en una propuesta de grafo.
  - Lo que trae es una idea, no una prueba, y cada idea probada cuenta en el registro.
  - El **Chat Ingeniero** diseña por conversación y exporta el informe a PDF.

### Ingeniería inversa de señales

- En el estudio de indicadores, el usuario arrastra una flecha a la vela donde debió
  aparecer.
- El sistema busca los parámetros más cercanos a los actuales que producen esa señal y
  recalcula el resto.
- Avisa del riesgo: ajustar a mano sobre ejemplos elegidos es sobreajuste. El resultado
  debe pasar por el Quant Lab, y cada búsqueda cuenta en el registro de pruebas.

## 7. Motor de backtest y métricas

El motor es híbrido: los indicadores se precalculan vectorizados, y un bucle por barra
compilado con Numba gestiona órdenes y posiciones.

**Meta de rendimiento:** 10 años de H1 (unas 60.000 barras) en menos de 0,2 segundos por
backtest, en un núcleo.

### Modelo de ejecución

- **Por defecto:** la señal se evalúa al cierre de la barra t y la orden se ejecuta en la
  apertura de t+1, igual que el EA generado.
- **Intrabarra:** si el stop y el objetivo caen en la misma barra, se asume el stop
  primero (conservador). Opcionalmente se resuelve con sub-barras M1 o ticks si existen.
- **Bid y ask:** los largos entran al ask y salen al bid; los cortos, al revés.
- **Gaps:** un stop saltado por un gap se ejecuta en la apertura del gap, no en el precio
  del stop.
- **Slippage:** fijo, aleatorio con semilla o proporcional al ATR. **Cambio (ADR-0033):** va en
  contra en las entradas y en las salidas a mercado o por stop; no en las órdenes límite ni en el
  objetivo, ni en el stop out, que ya liquida al peor precio de la barra. **Cambio (ADR-0034):**
  por defecto es un cuarto del spread de la barra, así que cada activo tiene el suyo.
- **Comisión y swap:** comisión por lote; swap diario con triple swap configurable; todo
  convertido a la divisa de la cuenta. **Cambio (ADR-0064, propuesta):** la comisión por lote de la
  ficha está en la divisa de la cuenta (USD), no en la de beneficio; en un par que no gana en USD el
  motor la pasa a la divisa de beneficio dividiendo por la conversión. El porcentaje del nominal no
  cambia.
- **Reglas del broker:** lote mínimo, máximo y paso; nivel mínimo de stops; margen,
  apalancamiento y stop out. **Cambio (ADR-0060):** el motor tiene dos modos de lotes. Con lotes
  **reales** (por defecto: el backtest, la paridad, el EA y la simulación del challenge) aplica el
  mínimo y el paso de la ficha. Con lotes **exactos** (la validación) no redondea ni tiene mínimo,
  para medir la ventaja con el riesgo pedido; el margen y el lote máximo siguen aplicándose. Todo
  lo que el motor descarta (lote, margen, OCO ambiguo, orden sin nivel, máximo de posiciones,
  cancelada) se cuenta y se enseña; los rechazos por lote y por margen, además, por episodio.
- **Órdenes pendientes:** límite y stop con expiración, canceladas si cambia la condición,
  según el grafo.

### Salidas del motor

- **Lista de operaciones:** entrada, salida, dirección, tamaño, motivo de salida, MAE,
  MFE, comisión, swap, duración y régimen al entrar.
- Curva de capital por barra y curva de drawdown.
- Registro de eventos para depurar: órdenes rechazadas, stops ajustados al nivel mínimo.

### Métricas

| Grupo | Métricas |
|---|---|
| Rentabilidad | Beneficio neto, retorno total, CAGR, beneficio por año y por mes |
| Riesgo | Drawdown máximo (% y dinero), duración del peor drawdown, Ulcer Index, volatilidad anualizada, peor día, peor mes, **VaR y CVaR al 95 %** (ADR-0019) |
| Ratios | Sharpe, Sortino, Calmar, MAR, profit factor, recovery factor, SQN |
| Operaciones | Número, % de acierto, ganancia media / pérdida media, expectativa en dinero y en R, mejor y peor operación, rachas máximas, duración media, exposición (% del tiempo en mercado) |
| Estabilidad | R² de la curva de capital, estancamiento máximo, % del beneficio que aportan el mejor año y el 5 % de mejores operaciones |
| Distribución | Asimetría, curtosis (y curtosis robusta por percentiles), estadístico t de la expectativa y su valor p, peor percentil 1 de las operaciones |
| Desgloses | Por año, mes, día de la semana, hora (mapa de calor), dirección y régimen |
| MAE y MFE | Gráficos de dispersión y percentiles para calibrar stop y objetivo con datos; ΣMFE/ΣMAE |

**Cambio (ADR-0019):** el Backtest Runner presenta las métricas en las pestañas de
StratOS: resumen, curva de equity, regímenes, operaciones, análisis, riesgo y Montecarlo.

**Convención del Sharpe:** se calcula sobre los retornos diarios de la curva de capital,
con tasa libre de riesgo cero. Se anualiza con 252 en acciones e índices, 260 en forex y
metales, y 365 en cripto. La convención usada se muestra junto a la cifra.

## 8. Optimización con detección de meseta

El optimizador no entrega el mejor punto: entrega el centro de la región estable más
rentable, y avisa cuando el ganador es un pico aislado.

### Métodos

- Rejilla completa para 1 a 3 parámetros.
- Aleatoria con muestreo Sobol para espacios grandes.
- Genética (propia o con DEAP) para muchos parámetros.
- Bayesiana (Optuna, TPE) como opción para backtests caros.
- Presupuesto configurable de combinaciones, sin tope fijo. La interfaz recuerda que más
  pruebas significan más riesgo de seleccionar suerte.
- **Cambio (ADR-0019), Auto-Pro:**
  - barrido grueso y luego fino alrededor de las mesetas;
  - tabla de parámetros a optimizar y de **exclusiones** (días, horas, lados), que son
    parámetros del grafo y cuentan como pruebas;
  - botón de "verificar reproducibilidad".
- **Diseñador Auto-Pro:** clasifica el histórico por régimen, elige una estrategia del
  catálogo para cada uno, las optimiza y las une con el Smart Router. El resultado pasa
  por la suite completa.

### Función objetivo

- Configurable: Sharpe, profit factor, retorno / drawdown, SQN o un objetivo compuesto.
- Restricciones duras: mínimo de operaciones, drawdown máximo y profit factor mínimo.
  Quien no las cumple puntúa cero.
- Siempre se optimiza solo en el tramo de entrenamiento (in-sample). El tramo de prueba y
  el holdout no se ven.

### Detección de meseta

1. Para cada candidato se evalúan sus vecinos: ±1 y ±2 pasos en cada parámetro, y 50
   combinaciones aleatorias dentro de ±10 %.
2. Se calculan la mediana y el percentil 10 del objetivo de los vecinos, y el % de
   vecinos rentables.
3. Clasificación por defecto:
   - **meseta:** la mediana de los vecinos es al menos el 80 % del candidato **y** al
     menos el 90 % de los vecinos es rentable;
   - **ladera:** se cumple una sola de las dos condiciones;
   - **pico aislado:** no se cumple ninguna.
4. La puntuación final premia la estabilidad: se ordena por el percentil 10 de la
   vecindad, no por el valor del candidato.
5. **Cambio (ADR-0026):** un paso de ±1 o ±2 que cae fuera de la rejilla cuenta como un
   vecino no rentable, con puntuación 0. Así un punto pegado al borde no gana por tener
   menos vecinos, y se avisa de que conviene ampliar el rango.

### Resultados

- **Top 5 diverso:** se agrupan los candidatos por cercanía y se elige el mejor de cada
  grupo, para no entregar cinco vecinos del mismo pico.
- Mapa de calor 2D para cada par de parámetros y superficie 3D opcional, con la meseta
  marcada.
- Cada combinación probada queda en el registro de pruebas y suma al conteo que corrige el
  veredicto (§9).

### Rendimiento

- Indicadores en caché por combinación de parámetros, para no recalcular lo mismo.
- Paralelismo local por procesos; workers remotos en el servidor Oracle por la cola Redis.
  **Cambio (ADR-0052):** `forja worker` y Docker Compose, en el PC o en cualquier servidor Linux.
- **Cambio (ADR-0019):** validación en lote, con muchas estrategias por muchos activos en
  paralelo y la misma suite.
- Progreso en vivo, pausa, reanudación y cancelación.

## 9. Suite de validación

Una estrategia solo se aprueba si supera todas las capas en orden. Cada capa tiene reglas
explícitas y configurables, y el veredicto explica en lenguaje sencillo qué falló y por
qué.

### Capas, en orden

1. **Partición temporal.** Entrenamiento (in-sample) 60 %, prueba (out-of-sample) 20 % y
   holdout final 20 %, siempre por tiempo, nunca al azar.
2. **Walk-forward.** Ventanas rodantes y ancladas (por ejemplo, 4 años de entrenamiento y
   1 de prueba), reoptimizando en cada ventana con la misma regla de meseta. Los tramos de
   prueba se concatenan en una sola curva fuera de muestra.
3. **Embudo de filtros.** La estrategia muere en el primer filtro que falla (tabla de
   umbrales abajo).
4. **Sensibilidad de parámetros.**
   - Cada parámetro se mueve ±5 %, ±10 % y ±20 %, y además se prueban 200 combinaciones
     aleatorias dentro de ±10 %.
   - Se mide el % de variantes que siguen pasando el embudo.
   - **Cambio (ADR-0004):** el veredicto Robusto exige que pase el **±20 %**, y se añaden
     200 combinaciones aleatorias dentro de ±20 %.
   - **Cambio (ADR-0055):** las coordenadas de `filtro.calendario` (hora, día, mes) no se
     mueven: otra hora es otra hipótesis, no una variante de la misma.
5. **Monte Carlo**, en seis familias:
   1. Reordenar operaciones: no cambia el beneficio final, solo informa del drawdown y de
      las rachas posibles.
   2. Bootstrap con reemplazo, y por bloques para respetar las rachas: distribución del
      beneficio final, probabilidad de pérdida e intervalo del 5 % al 95 %.
   3. Omitir al azar entre el 5 % y el 10 % de las operaciones.
   4. Costos peores: spread ×1,5 y ×2, slippage aleatorio, comisión mayor.
   5. Ruido en los precios (una fracción del ATR en OHLC) y re-ejecución completa de la
      estrategia, no solo de sus operaciones.
   6. Retrasos: ejecución una barra más tarde y fecha de inicio desplazada.

   **Cambio (ADR-0016), Vision Lab:**
   - Caminos simulados a un horizonte configurable (por defecto, 365 días), por
     bootstrap por bloques, GARCH y cadena de regímenes, con sus bandas.
   - El EA se puede ejecutar sobre ellos como **prueba de estrés**. Nunca cuenta como
     validación ni muestra un "% de precisión".
   - Diseñar u optimizar sobre esos caminos cuenta en el registro y exige pasar después
     la suite sobre datos reales.
6. **Multiactivo y multitimeframe.** La estrategia, sin reoptimizar, en activos de la
   misma clase y de otras. El resultado se da como mapa de supervivencia activo ×
   timeframe.
7. **Robustez por régimen.** Resultado en tendencia, rango, volatilidad alta y baja. Se
   advierte si casi todo el beneficio viene de un solo régimen.
8. **Significancia estadística.**
   - Comparación contra entradas al azar con la misma frecuencia, dirección y salidas.
   - Deflated Sharpe Ratio con el número de pruebas del registro.
   - Probability of Backtest Overfitting (PBO) por validación cruzada combinatoria
     (CSCV).
   - Opcionales por costo: permutación de precios con reoptimización completa, y White's
     Reality Check / SPA de Hansen al comparar muchas variantes.
   - **Cambio (ADR-0005):** se añade el **control de beta**. Las entradas al azar se
     estratifican por trimestre y por hora de la entrada real. Para estrategias de un solo
     lado se compara además con "entrar todos los días a la misma hora, con las mismas
     salidas". Una ventaja que no supera ese control se clasifica como deriva del activo.
   - **Cambio (ADR-0073):** **dos veredictos por estrategia**, con la misma medida.
     - **Dinero propio:** el control de beta y los gemelos vetan, como arriba.
     - **Fondeo** (solo reglas de un solo lado): esas dos capas se publican sin vetar por
       rentabilidad. A cambio se exige todo esto:
       - costes CFD de la ficha con swap (y swap cero como cota); sin ficha, «no evaluable»;
       - mejorar a los gemelos de igual dirección y tiempo en el mercado en el reto simulado:
         percentil 95 en pasar o en no romper, y no por debajo de la mediana en la otra;
       - media de retornos diarios positiva con t ≥ 2 robusta (Newey-West o bloques) y Deflated
         Sharpe ≥ 0,95 sobre retornos diarios;
       - en los meses contrarios a su lado (al menos 12 y 30 operaciones), un resultado no
         significativamente negativo y la caída dentro del límite total del perfil.

       El uso se declara en el registro previo y solo cuenta ese veredicto. El nulo de los falsos
       positivos tiene deriva.
   - **Cambio (ADR-0055):** en una regla de **calendario puro** (sus entradas solo dependen
     de la hora, el día o el mes) la hora es la regla, y "entrar cada día a la misma hora"
     sería la propia estrategia. Ahí la referencia es entrar en cada barra del mismo lado,
     con las mismas salidas, y el azar se estratifica solo por trimestre. Sigue exigiendo
     t ≥ 2 y ser mejor fuera de muestra.
   - **Cambio (ADR-0007):** el PBO solo se calcula cuando hay al menos 16 variantes
     registradas de la misma familia. Si no las hay, la capa dice "no aplica" y el peso
     lo lleva el Deflated Sharpe.
   - **Cambio (ADR-0027):** la familia es la estructura del grafo, sin el `id` ni el valor
     de ningún parámetro: probar a mano otro valor, o el mismo grafo con otro nombre, suma a
     la misma N.
9. **Holdout final.** Una sola ejecución, registrada. Si falla, la estrategia se descarta;
   no se reoptimiza con el holdout a la vista. **Cambio (ADR-0003):** el reporte dice
   cuántas veces se ha abierto antes el holdout de ese activo. **Cambio (ADR-0025):** falla
   si en el holdout no pasa los umbrales del tramo de prueba (Sharpe > 0,5, profit factor
   ≥ 1,2 y al menos 30 operaciones), o si el Deflated Sharpe, con las aperturas del activo
   sumadas a la N, queda por debajo de 0,95. **Cambio (ADR-0027):** una sola apertura por
   estrategia y activo en cualquier timeframe; si una estrategia suspende, ninguna de su
   familia vuelve a examinarse en ese activo; y no se examina una validación hecha con la
   configuración reducida.
10. **Veredicto.** Cada capa da aprobado, advertencia o falla. El global es Robusto,
    Moderado, Frágil o Rechazado, con el motivo de cada advertencia. **Cambio (ADR-0027):**
    sin activos relacionados para el multiactivo, el techo es Moderado. **Cambio (ADR-0073):**
    el global se calcula por uso. En el de fondeo, el control de beta y «Contra el azar» son
    informativos y entran los criterios de fondeo de la capa 8.

### Umbrales por defecto

| Prueba | Criterio | Umbral por defecto |
|---|---|---|
| Rendimiento fuera de muestra | Sharpe del tramo de prueba | Mayor que 0,5 |
| Riesgo | Drawdown máximo | Menor que 35 % |
| Sospecha de suerte | Sharpe fuera de muestra muy alto con pocas operaciones | Advertencia si es mayor que 3 con menos de 100 operaciones |
| Antisobreajuste (arriba) | Rendimiento fuera de muestra / dentro de muestra | Advertencia si es mayor que 1,5 |
| Antisobreajuste (abajo) | Eficiencia walk-forward | Al menos 0,5 |
| Tamaño de muestra | Operaciones | Al menos 30 fuera de muestra y 100 en total. **Cambio (ADR-0006):** al menos 300 en total para Robusto |
| Base | Sharpe dentro de muestra | Mayor que 0 |
| Costos | Profit factor con costos | Al menos 1,2 |
| Concentración | Beneficio sin el mejor año y sin el 5 % de mejores operaciones | Sigue siendo positivo |
| Walk-forward | Ventanas de prueba rentables | Al menos 60 % |
| Sensibilidad | Variantes que pasan | Robusto ≥ 70 %, moderado 40-70 %, frágil < 40 % |
| Monte Carlo | Drawdown al percentil 95 | Menor que 1,5 veces el drawdown histórico. **Cambio (ADR-0025):** 2 veces, tras la calibración |
| Monte Carlo | Probabilidad de ruina (capital bajo −50 %, configurable) | Menor que 1 % |
| Multiactivo | Activos relacionados donde sobrevive | Al menos 50 % |
| Contra el azar | Percentil frente a entradas aleatorias | Al menos 95 (corregido por el número de pruebas) |
| Control de beta (ADR-0005) | Diferencia con "entrar cada día a la misma hora" (en una regla de calendario, con "entrar en cada barra"; ADR-0055) | Positiva con t ≥ 2 |
| Deflated Sharpe | Probabilidad de que el Sharpe sea real | Al menos 0,95 |
| **Cambio (ADR-0073):** fondeo, frente a la exposición ciega | Reto simulado de la regla frente a sus gemelos (misma dirección y tiempo en el mercado) | Percentil ≥ 95 en pasar o en no romper; no bajo la mediana en la otra |
| **Cambio (ADR-0073):** fondeo, ganancia propia | Media de retornos diarios (t robusta) y Deflated Sharpe diario | t ≥ 2 y ≥ 0,95 |
| **Cambio (ADR-0073):** fondeo, meses contrarios | Resultado y caída en los meses en que el activo va contra su lado (≥ 12 meses, ≥ 30 operaciones) | No significativamente negativo; caída dentro del límite total del perfil |
| PBO (ADR-0007) | Probabilidad de sobreajuste | Menor que 0,2 |

Los umbrales del embudo y de la sensibilidad salen del vídeo de StratOS; los demás son
puntos de partida razonables que se ajustan con la calibración (§14).

### Fórmulas clave

Eficiencia walk-forward:

```
WFE = retorno anualizado fuera de muestra / retorno anualizado dentro de muestra
```

Probabilistic Sharpe Ratio frente a un umbral SR\*, con T observaciones, asimetría γ3 y
curtosis γ4 de los retornos:

```
PSR(SR*) = Φ( (SR^ − SR*) · sqrt(T − 1) / sqrt(1 − γ3·SR^ + (γ4 − 1)/4 · SR^²) )
```

El Deflated Sharpe usa como umbral el Sharpe máximo esperado por azar tras N pruebas
independientes, con γ la constante de Euler-Mascheroni:

```
SR* = sqrt(V[SR^_n]) · ( (1 − γ) · Φ⁻¹(1 − 1/N) + γ · Φ⁻¹(1 − 1/(N·e)) )
```

N sale del registro de pruebas. Las variantes muy correlacionadas se agrupan para estimar
el número efectivo de pruebas independientes.

### Reporte de validación

- Embudo con cuántas variantes entraron y salieron en cada filtro.
- "Cementerio del sobreajuste": dispersión del rendimiento dentro de muestra frente a
  fuera de muestra de todas las variantes probadas.
- Gráficos de sensibilidad por parámetro, abanico de Monte Carlo, mapa de supervivencia
  multiactivo y desglose por régimen.
- Veredicto con explicación y manifiesto de reproducibilidad; exportable a HTML y PDF.

## 10. Regímenes de mercado y Quant Lab

El clasificador de regímenes etiqueta cada barra usando solo el pasado. El Quant Lab mide
si las señales de un indicador superan al azar antes de convertirlas en bot.

### Clasificador de regímenes (5 estados)

| Estado | Definición v1 por reglas |
|---|---|
| Tendencia alcista | Pendiente de EMA normalizada por ATR positiva y ADX alto |
| Tendencia bajista | Pendiente de EMA normalizada por ATR negativa y ADX alto |
| Rango tranquilo | ADX bajo y percentil de ATR bajo |
| Rango volátil | ADX bajo y percentil de ATR alto |
| Choque | Rango verdadero de la barra muy por encima de su percentil histórico |

- **v1:** reglas con umbrales configurables, totalmente causales.
- **v2:** modelo oculto de Markov (hmmlearn) sobre retornos y volatilidad, reentrenado en
  ventana creciente y usado en modo filtrado (algoritmo forward), nunca suavizado con
  datos futuros.
  **Cambio (ADR-0050):** implementación propia en NumPy (sin `hmmlearn`) y filtrado con memoria
  finita, para que el EA dé el mismo estado que el motor. Nodo `filtro.regimen_hmm`.
- Usos: nodo de filtro en el grafo, desglose de métricas por régimen, reglas del Guardian
  y diseñador multi-régimen.
- Persistencia mínima configurable, para evitar cambios de estado en cada barra.
- **Cambio (ADR-0019):** el clasificador pasa a **7 estados**. A los 5 de la tabla se
  añaden el tendencial o reversivo según Hurst y el paseo aleatorio.
- **Analizador de regímenes:** reparto del tiempo por estado, Hurst y entropía de cada
  uno, duración y "fatiga", **matriz de transición** y probabilidad de cambio.

### Guardian

- Reglas de pausa automática: drawdown diario o total, N pérdidas seguidas, régimen
  desfavorable, spread anómalo, hora de noticias.
  **Cambio (ADR-0053):** la hora de noticias, con el calendario exportado de MT5 (fase 8).
- Se valida como parte de la estrategia: el backtest incluye las pausas, para que el
  efecto del Guardian también pase por la suite.
- **Cambio (ADR-0017):** los nodos de IA (Random Forest, perceptrón, LSTM, enjambre,
  Q-learning, Smart Router) se entrenan solo en walk-forward y se congelan al exportar:
  árboles, pesos, tabla Q, u ONNX en MT5. Nada aprende con dinero real.
- **Cambio (ADR-0018):** Self-Healer.
  - Recorta el lote, ajusta stops, desactiva la condición que más pierde y pasa a "coma"
    en papel hasta que vuelve la ventaja.
  - **Sin reoptimizar en vivo.**
  - El guardián de anomalías bloquea la orden ante una volatilidad extrema, un spread
    anómalo, gaps o datos congelados.

### Quant Lab de indicadores

1. Retorno futuro tras la señal a 1, 5, 10 y 20 barras, con su distribución.
2. Contra el azar: prueba de permutación con señales aleatorias de igual frecuencia y
   dirección; percentil y valor p, corregido por el número de variantes probadas.
3. MAE y MFE tras la señal: sugiere distancias de stop y objetivo a partir de los
   percentiles de las señales ganadoras y perdedoras.
4. Por régimen y por año: dónde funciona la señal y si es estable en el tiempo.
5. Dentro y fuera de muestra: la misma medición en los dos tramos.
6. **Cambio (ADR-0005):** siempre junto a la tasa base, es decir, el retorno futuro
   incondicional del activo con el mismo horizonte y a la misma hora. Por ejemplo, un
   75 % de "acierto" de una señal de compra en un activo que sube el 74 % de las veces a
   ese horizonte no es nada.
7. **Cambio (ADR-0019):** las pestañas son las de StratOS: Contexto, Señales, Radar
   (tasa base), Proyección y Edge Score.

**Veredictos:**

| Veredicto | Regla |
|---|---|
| Real | Significativa tras corrección, estable en al menos el 70 % de los años y también fuera de muestra |
| Fina | Significativa, pero la ventaja media no cubre spread y comisión |
| Frágil | Significativa solo en ciertos regímenes o años |
| Sobreajustada | Significativa dentro de muestra y no fuera de muestra |

### Análisis cuantitativo de mercado

**Cambio (ADR-0019).** Es una "radiografía" de un activo en 14 secciones:
- resumen ejecutivo y distribución;
- día de la semana, calendario, entrada y sesiones;
- gaps y rachas;
- momentum frente a reversión;
- volatilidad y rangos, y estructura de velas;
- señales técnicas y divergencias RSI;
- regímenes y cruce de estadísticas.

El ranking de patrones e ineficiencias se corrige por comparaciones múltiples
(Benjamini-Hochberg). Se exige estabilidad en tercios del histórico, y cada patrón mirado
cuenta en el registro.

### Escáner

**Cambio (ADR-0019).** Backtest simultáneo de 8 familias de estrategia (tendencia,
reversión, momentum, ruptura de volatilidad, sesgo de sesión, divergencia, rango y
confirmación fractal) sobre las últimas N barras, con 14 métricas. Marca "best" o
"avoid" y avisa al cambiar de régimen. Es investigación: cada escaneo cuenta en el
registro.

### Fusionador y conversión a bot

- **Fusionador:** combina varias señales con pesos y mide su correlación. Muestra una nota
  de diversidad (número efectivo de señales independientes), para que RSI + estocástico
  no cuenten como dos confirmaciones.
- **Recrear como EA:** convierte un indicador validado en estrategia (flecha = orden) y
  pide al usuario completar el riesgo y las salidas antes de pasar por la suite.
- **Uso dentro de un EA:** un indicador del estudio entra como nodo en cualquier
  estrategia.
- **Exportación:** el indicador se compila como `.ex5`/`.ex4` con su fuente, igual que
  los EAs.

## 11. Generador MQL, importación y paridad con MetaTrader

El EA se genera de forma determinista desde el mismo grafo que ejecuta el motor, y se da
por bueno solo cuando el Strategy Tester de MT5 reproduce las operaciones del motor
interno.

### Generador

- Grafo → representación intermedia → plantillas Jinja2 → `.mq5` (prioridad) y `.mq4`
  (secundario, porque MT4 está en retirada).
- Determinista: mismo grafo, mismo código byte a byte (orden estable de nodos, formato
  fijo). Sin IA en esta ruta.
- Se entregan el `.mq5` fuente y el `.ex5` compilado; la lógica es del usuario.

### Estructura del EA generado

- Un `input` por cada parámetro, con nombre y rango comentado.
- `OnInit`: crea los handles de indicadores, valida el símbolo y la cuenta, comprueba lotes
  y stops del broker.
- `OnTick`: detecta nueva barra y evalúa la lógica solo con barras cerradas, igual que el
  motor.
- Órdenes con `CTrade` en MQL5 y `OrderSend` en MQL4: normalización de precio y lote,
  comprobación de margen y nivel mínimo de stops, reintentos ante errores recuperables,
  número mágico y comentario.
- Gestión de riesgo, salidas, trailing, cierre parcial y Guardian según el grafo.
- Filtro de spread máximo y registro en el diario del terminal.
- Panel opcional en el gráfico: estado, régimen, drawdown del día, pausa activa.

### Indicadores en MQL

- Cuando MT tiene el indicador nativo (`iMA`, `iRSI`, `iATR`...), se usa ese, para que el
  valor coincida con el gráfico.
- Cuando no existe, se implementa en MQL con la misma fórmula que en Python, y ambos pasan
  la misma prueba golden.

### Compilación

- MetaEditor por línea de comandos: `metaeditor64.exe /compile:"ruta\EA.mq5" /log`.
- Se lee el registro de compilación. Cualquier error o advertencia se muestra en la
  interfaz y bloquea la entrega.
- Corre en la máquina Windows; el servidor envía el trabajo y recibe el compilado.

### Paridad con el Strategy Tester

1. Se genera un archivo de configuración del tester: símbolo, período, fechas, modelo de
   ticks, depósito y parámetros.
2. Se ejecuta el terminal por línea de comandos con ese archivo.
3. Se lee el reporte del tester y se extrae la lista de operaciones.
4. Se compara con el motor interno sobre los mismos datos del broker.

**Criterios por defecto:** al menos el 95 % de las operaciones coinciden en dirección y en
entrada con ±1 barra, y la diferencia de beneficio neto es menor del 5 % o, **cambio (ADR-0031)**,
de hasta el 1 % del dinero movido (la suma de |neto| de cada posición). Si no se cumple,
el reporte señala la primera divergencia (barra, valor del indicador en cada lado y
motivo) para corregir el generador o el motor.

Una suite fija de 20 estrategias de referencia se compara en cada cambio del generador o
del motor. **Cambio (ADR-0040):** son al menos 20; cada familia nueva de nodos (régimen, Guardian,
IA) añade la suya, con paridad real.

> **Cambio (ADR-0030):** la paridad compara con el motor en modo tester (`como_tester`): el stop
> se llena en su nivel aunque haya gap, como el tester con «1 minuto OHLC», y no se opera en las
> barras con la sesión cerrada. El backtest normal no cambia.

### Importación de EAs

- **Viable:** EAs generados por Forja (vuelta completa) y EAs simples con patrones comunes
  de indicadores, condiciones y órdenes.
- **Código arbitrario:** el Copilot propone un grafo equivalente, el usuario lo revisa, y la
  equivalencia se confirma por paridad en el tester, no por lectura del código.
- Lo que no se puede traducir se reporta con la línea exacta del original.

## 12. Módulos avanzados

Estos módulos se construyen sobre el motor y la suite ya terminados; ninguno puede
saltarse la validación.

### Prop firm

- **Perfiles de reglas editables:** pérdida diaria máxima, pérdida total máxima (fija o con
  trailing intradía o de fin de día), objetivo de beneficio, días mínimos y máximos, regla
  de consistencia (ningún día por encima del X % del beneficio), restricciones de noticias
  y fin de semana, apalancamiento.
- No se incluyen reglas de empresas reales precargadas, porque cambian; el usuario las
  copia de la web de la empresa. **Cambio (ADR-0062):** para el objetivo 1 M, un agente las lee
  de la página oficial (solo lectura, sin cuenta), cada cifra con su URL y su fecha, y las guarda
  en un `PerfilEmpresa`; si los términos de la web lo prohíben, las copia Adrián.
- **Simulación:** probabilidad de pasar el challenge, de violar una regla y tiempo esperado
  hasta el objetivo, con bootstrap por días.
- **Ajuste:** busca el riesgo por operación que maximiza la probabilidad de pasar sin
  violar reglas.
- Inyecta las reglas en el EA como límites del Guardian.
- **Coste esperado por pase:** cuántos intentos necesita de media y cuánto suman sus
  tarifas frente al primer pago esperado.
- **Cambio (ADR-0058):** **criterio de fondeo** («apta»: validación robusta o moderada, al menos
  un 40 % de pasar, como mucho un 15 % de romper una regla de pérdida y coste por pase menor que
  el primer pago), **cartera** de 2 a 4 estrategias poco correlacionadas simulada como una sola
  cuenta, y `forja fondeo` para cualquier estrategia o EA.
- **Cambio (ADR-0060):** `forja fondeo` contesta dos preguntas por separado. **Ventaja:** la
  validación, con lotes exactos. **Operabilidad:** la simulación, con el capital del perfil y los
  lotes reales de la ficha; si se pierde más del 10 % de las entradas por lote mínimo o por margen,
  la estrategia es «no operable con este capital y esta ficha» y no es apta.
- **Cambio (ADR-0073):** «apta» y `forja fondeo` usan el **veredicto de fondeo** (capa 8): el
  control de beta se publica sin vetar y lo sustituyen los criterios de fondeo.

### Portafolio

- Combina varios EAs ya validados y mide la correlación de sus retornos diarios o semanales
  (Pearson y Spearman, también rodante), la coincidencia de sus drawdowns y la
  **contribución de cada uno al riesgo**.
- Pesos: iguales, por paridad de riesgo o de mínima varianza. Cualquier reparto
  optimizado se valida en walk-forward contra el 1/N.
- Métricas y Monte Carlo del conjunto; aviso de redundancia cuando dos estrategias hacen
  casi lo mismo.
- Límite de riesgo total del portafolio repartido entre los EAs.
- **Cambio (ADR-0019), Correlation Lab:**
  - pestañas: resumen, equity conjunta, correlaciones (Pearson, Spearman y su
    diferencia), descorrelación, perfiles estructural y empírico, aportación al riesgo,
    riesgo y operaciones;
  - bots en drawdown a la vez y peores episodios conjuntos;
  - leave-one-out.
- **Supervisor de cartera:** reparto por estilo (por defecto, 40 % tendencia, 40 %
  reversión y 20 % híbridos) que enciende y apaga bots según el régimen.
  **Cambio (ADR-0048):** cada EA se enciende y se apaga solo por el régimen de su activo, y el
  kill switch comparte su estado entre los EA de la cuenta por variables globales del terminal.

### GenomeLab

- Algoritmo genético que muta la estructura (cambiar un indicador, un filtro o una salida)
  y los parámetros, partiendo de una estrategia base.
- Aptitud medida solo dentro de muestra, con penalización por número de nodos para frenar
  la complejidad.
- Cada individuo cuenta en el registro de pruebas, lo que endurece el Deflated Sharpe de
  los ganadores.
- Los ganadores pasan obligatoriamente por la suite completa y el holdout.
- **Cambio (ADR-0020):** las variantes α/β/γ son familias de investigación. No hay
  ninguna función para ocultar a una prop firm que dos cuentas operan la misma
  estrategia.

### Diseñador multi-régimen

- Una sub-estrategia por régimen y un enrutador que activa la que corresponde según el
  clasificador.
- Se valida como un todo, incluyendo los cambios de régimen.

### Forward test y paper trading

- Tras la paridad, el EA corre en una cuenta demo de MT5 en la máquina Windows.
- Motor de paper trading propio en el servidor Oracle para cripto (datos en vivo de
  Binance) y para cualquier activo con fuente en vivo. Los bots en papel que ya corren en
  Oracle pueden reportar al mismo panel.
- **Monitor de deriva:** compara el rendimiento real con el abanico de Monte Carlo de la
  validación y alerta cuando sale de la banda del 5 % al 95 %.
- Semáforo por estrategia contra su línea base: verde no se toca, amarillo a medio
  tamaño, rojo a papel.
- Interruptor de apagado manual y automático por las reglas del Guardian.
- **Cambio (ADR-0052):** el papel propio corre primero en el PC (Oracle, cuando exista la
  cuenta), para cripto con la API pública de Binance; el semáforo solo propone; el interruptor
  del EA es un fichero en la carpeta común de MT5; alertas al panel, a Windows y, si se
  configura, a Telegram.
- **Cambio (ADR-0019):** kill switch en escalones de drawdown (8, 12, 15 y 20 %, con una
  acción en cada uno) y watchdog de operaciones esperadas frente a observadas.
- Alertas por Telegram o correo (configurable).

### Replay

- Muestra las velas una a una sobre el gráfico con los indicadores, para practicar
  decisiones manuales.
- Registra las operaciones manuales y calcula sus métricas con el mismo motor.

## 13. Interfaz, reportes y persistencia

La interfaz es en español, con tema oscuro por defecto y claro opcional, en la línea
visual de StratOS (**cambio, ADR-0021**: sistema de diseño propio, sin su marca). Cada
pantalla muestra a qué versión
exacta de la estrategia y de los datos corresponde lo que se ve.

### Pantallas

| Pantalla | Contenido |
|---|---|
| Proyectos | Lista de estrategias e indicadores, estado de validación, última actividad |
| Datos | Catálogo, descargas, reporte de calidad, ficha y costos de cada símbolo |
| Lienzo de estrategia | Constructor visual, vista previa de señales, Copilot |
| Estudio de indicadores | Lienzo de indicador, Quant Lab, Fusionador, ingeniería inversa |
| Backtest | Gráfico con operaciones, curva de capital y drawdown, métricas, MAE/MFE, desgloses |
| Optimización | Progreso, mapa de calor, superficie, meseta, Top 5 |
| Validación | Embudo, cementerio del sobreajuste, sensibilidad, Monte Carlo, mapa multiactivo, regímenes, veredicto |
| Portafolio | Correlaciones, pesos, métricas del conjunto |
| Prop firm | Perfiles de reglas, probabilidad de pasar, ajuste de riesgo |
| Exportar | Código fuente, compilado, resultado de paridad |
| Monitor en vivo | Cuentas demo y paper, deriva frente a lo esperado, alertas, interruptor |
| Ajustes | Rutas de MT5, máquina de compilación, proveedor de IA, costos por defecto, alertas |

### Reportes

- HTML autocontenido y PDF para backtest, optimización y validación.
- Cada reporte incluye el manifiesto de reproducibilidad y el número de pruebas
  registradas para esa estrategia.
- Botón para volver a ejecutar exactamente el mismo reporte desde su manifiesto.

### Persistencia y versiones

- Jerarquía: proyecto → estrategia → versión. Cada guardado crea una versión inmutable con
  hash y comentario.
- Diferencia visual entre dos versiones del grafo (nodos y parámetros cambiados).
- Cada resultado queda ligado a la versión exacta y al dataset exacto.
- Exportar e importar proyectos como archivo ZIP con los grafos JSON, los manifiestos y,
  opcionalmente, los resultados.
- Copias de seguridad automáticas de la base de datos.

## 14. Pruebas, calidad y seguridad

La plataforma se prueba a sí misma: además de las pruebas de código, la suite de
validación se calibra con estrategias de verdad conocida.

### Pruebas del código

| Tipo | Qué comprueba | Criterio |
|---|---|---|
| Golden de indicadores | Cada indicador frente a valores exportados de MT5 | Error relativo menor que 1e-6 |
| Lookahead | Ejecutar con datos cortados en t y completos | Señales hasta t idénticas, en todos los nodos |
| Motor a mano | 10 escenarios calculados a mano: stop y objetivo en la misma barra, gaps, swap, triple swap, conversión de divisa, cierre parcial | Resultado exacto |
| Propiedades (Hypothesis) | Más costos nunca aumentan el beneficio; la suma de operaciones iguala la curva de capital; invertir la señal invierte las operaciones | Sin contraejemplos |
| Determinismo | Misma entrada y semilla dos veces | Resultado idéntico |
| Paridad | Suite de al menos 20 estrategias de referencia en el tester de MT5 (ADR-0040) | Criterios de §11 |
| Rendimiento | Tiempos de referencia | Sin retrocesos mayores del 20 % |
| Interfaz | Flujos completos con Playwright | Crear, probar, validar y exportar sin errores |

### Calibración de la suite

- **Estrategias aleatorias:** 500 estrategias con entradas al azar deben ser rechazadas en
  al menos el 95 % de los casos. Si pasan más, los umbrales están flojos.
- **Ventaja plantada:** series sintéticas con una ventaja conocida de tamaño variable; la
  suite debe detectarla cuando supera los costos.
- **Sobreajuste forzado:** una estrategia con muchos parámetros optimizada a fondo debe
  salir como Frágil o Rechazada.
- **Cambio (ADR-0005):** **deriva plantada**. En una serie sintética con tendencia y sin
  ventaja de la regla, una estrategia de solo compras debe salir rechazada por el control
  de beta.
- **Cambio (ADR-0073):** **deriva plantada en fondeo.** En una serie con tendencia y un tramo
  bajista, las reglas sin ventaja salen aptas para fondeo como mucho un 5 % de las veces. Hasta que
  esto pase, el veredicto de fondeo no se emite.
- Los umbrales de §9 se ajustan con estos resultados, y el ajuste queda registrado.
- **Nota de diseño:** las series sintéticas se generan desde un camino continuo
  submuestreado, de modo que el OHLC sea coherente. Con extremos ruidosos aparte del
  camino se fabrica una reversión falsa (lección de la nota 86 del vault).

### Calidad del código

- Python: ruff, mypy en modo estricto en `core/`, pytest con cobertura mínima del 85 % en
  `core/`.
- Frontend: ESLint, TypeScript estricto, Vitest.
- Integración continua en GitHub Actions: lint, tipos, pruebas y paridad (esta última en un
  runner Windows o a mano).
- Cada módulo de `core/` tiene su documentación de diseño y ejemplos en `docs/`.

### Seguridad

- Las claves de API y las credenciales van solo en `.env`, nunca en el repositorio;
  `.env.example` va sin valores.
- En local, la API escucha solo en `127.0.0.1`.
- En el servidor: autenticación, HTTPS con Caddy y un firewall con solo los puertos
  necesarios.
- Los EAs generados nunca contienen credenciales.
- El grafo no admite código arbitrario: los nodos salen del catálogo, y un futuro nodo de
  expresión usará un intérprete seguro, sin `eval`.
- El Copilot no tiene acceso a cuentas ni a la ejecución de órdenes.

## 15. Plan por fases

Son ocho fases, y cada una se cierra solo cuando se cumplen todos sus criterios.
**Cambio (ADR-0053):** una novena, la 8, con los pendientes de v1. **Cambio (ADR-0054):** una
décima, la 9, que busca ventajas a partir de los hallazgos de la radiografía. **Cambio
(ADR-0056):** una undécima, la 10, que mide opciones binarias sobre el precio medio.
**Cambio (ADR-0057):** una duodécima, la 11, que vigila la cotización, sigue las reglas hacia
delante y las compara con el bróker. **Cambio (ADR-0058):** una decimotercera, la 12, que
busca ventajas spot que paguen el coste y las mide contra las reglas de una cuenta fondeada.
**Cambio (ADR-0059):** una decimocuarta, la 13, que mide cinco hipótesis registradas de antemano
contra el challenge. **Cambio (ADR-0060):** una decimoquinta, la 14, que arregla la medida antes de
buscar a escala. **Cambio (ADR-0061):** una decimosexta, la 15, que reúne un banco de reglas
públicas y lo mide como binarias con el contrato corregido. **Cambio (ADR-0062):** cuatro más, de
la 16 a la 19, hacia el objetivo de 1.000.000 $ de capital fondeado (`docs/plan-objetivo-1m.md`).
Al final
de la fase 3 ya existe una herramienta útil por línea de comandos, antes de dibujar una
sola pantalla.

El orden pone primero el motor y la validación, porque ahí está el valor: una interfaz
bonita sobre un motor con sesgos solo produciría errores más rápido.

### Fase 0: cimientos

- [x] Repositorio con la estructura de §3, `CLAUDE.md` y este documento en `docs/spec.md`
- [x] Integración continua con lint, tipos y pruebas corriendo en vacío
- [x] Esquema Pydantic del grafo v1 con validación y migrador (`docs/grafo.md`)
- [x] Formato Parquet y ficha de símbolo definidos y documentados (`docs/datos.md`)
- [x] Registro de pruebas (trial log) y manifiesto de reproducibilidad definidos
  (`docs/registro.md`)

### Fase 1: datos, motor y métricas

- [x] Script MQL5 de exportación de datos del broker funcionando
- [x] Importadores de CSV de MT5, Dukascopy y Binance con reporte de calidad
- [x] Remuestreo M1 a D1 con cierre diario configurable
- [x] 15 indicadores básicos (medias, RSI, MACD, ATR, Bollinger, ADX, Parabolic SAR,
  Estocástico) con prueba golden contra MT5
- [x] Motor con el modelo de ejecución completo de §7
- [x] Pruebas a mano, de propiedades, de lookahead y de determinismo en verde
- [x] Todas las métricas de §7, incluidos VaR y CVaR (ADR-0019)
- [x] Comando `forja backtest` con reporte HTML
- [x] 10 años de H1 en menos de 0,2 segundos

### Fase 2: optimización y suite de validación

- [x] Rejilla, Sobol y genética con detección de meseta y Top 5 diverso
- [x] Partición con holdout bloqueado y registro de aperturas (por estrategia y por
  activo)
- [x] Walk-forward rodante y anclado
- [x] Embudo con los umbrales de §9, configurables
- [x] Sensibilidad, las seis familias de Monte Carlo y multiactivo
- [x] Prueba contra el azar con control de beta, Deflated Sharpe y PBO
- [x] Veredicto con explicación y reporte de validación HTML
- [x] Calibración: estrategias aleatorias rechazadas en al menos el 95 %, ventaja plantada
  detectada, deriva plantada rechazada
- [x] Auto-Pro: barrido grueso → fino, tabla de exclusiones y verificación de
  reproducibilidad (ADR-0019)
- [x] Validación en lote de muchas estrategias por muchos activos (ADR-0019)
- [x] Vision Lab como escenarios de estrés (ADR-0016)
- [x] En paralelo: catálogo amplio de mercados (ADR-0023). Los descargadores están hechos; la
  descarga masiva sigue (prioridad 1 completa)

### Fase 3: generador MQL y paridad

- [x] Generador MQL5 determinista para todos los nodos existentes
- [x] Compilación por línea de comandos con lectura de errores
- [x] Ejecución automática del Strategy Tester y lectura del reporte
- [x] Suite de 20 estrategias de referencia con paridad de al menos el 95 % (`docs/mql.md`; criterio
  de neto, ADR-0031)
- [ ] Generador MQL4 para el mismo subconjunto. **Generado; sin compilar ni medir, falta un MT4.**
- [x] Plantillas MQL para modelos congelados: árboles, pesos, tabla Q, ONNX en MT5
  (ADR-0017)
- [x] Nodos de gestión de operaciones manuales (ADR-0019)

### Fase 4: interfaz principal

- [x] API FastAPI con trabajos en cola y progreso en vivo
- [x] Lienzo con validación en vivo y vista previa de señales
- [x] Pantallas de datos, backtest, optimización, validación y exportación
- [x] Biblioteca de plantillas y asistente de inicio
- [x] Versiones de estrategia con diferencias visuales
- [x] Sistema de diseño en la línea de StratOS (ADR-0021)
- [x] Barra de salud, riesgo, régimen y estilo; Flow Heatmap y diagnóstico de estrategia. **El
  régimen dice «sin clasificador» hasta la fase 5** (respuesta 6 del plan de la fase 4)
- [x] Blueprint guiado y avanzado; biblioteca con huella del bot. **El filtro por régimen llega
  con la fase 5**

### Fase 5: regímenes e indicadores

- [x] Clasificador de 7 estados por reglas, con prueba de causalidad, y analizador de
  regímenes con matriz de transición (ADR-0019)
- [x] Guardian incluido en el motor y en el generador: pérdidas seguidas, drawdown diario y
  total, régimen desfavorable y spread anómalo, con paridad real (referencias 22 y 23). **La
  hora de noticias queda pendiente** (necesita un calendario de noticias)
- [x] Estudio de indicadores con Quant Lab, Fusionador, ingeniería inversa y "Recrear como
  EA" (`docs/quantlab.md`)
- [x] Resto del catálogo de indicadores y nodos de estructura, incluidos los
  reconstruidos de StratOS (con definición pública; Market Cipher como aproximación y Pattern
  Scalp a la fase 7)
- [x] Nodos de IA y Smart Router (ADR-0017); Self-Healer y guardián de anomalías
  (ADR-0018)
- [x] Análisis cuantitativo de mercado y escáner (ADR-0019)

### Fase 6: Copilot, prop firm y portafolio

- [x] Copilot que propone operaciones sobre el grafo con diferencia aceptable por partes
- [x] Auditoría de estrategia con reglas fijas y comentario del modelo
- [x] Módulo prop firm con simulación y ajuste de riesgo
- [x] Portafolio con correlación, contribución al riesgo, pesos y Monte Carlo conjunto
- [x] Correlation Lab completo, supervisor de cartera, kill switch en escalones y
  watchdog (ADR-0019)
- [x] Bot Legendario con búsqueda en internet y Chat Ingeniero (ADR-0022)

### Fase 7: avanzado y operación

- [x] GenomeLab con penalización de complejidad
- [x] Diseñador multi-régimen y clasificador HMM (ADR-0050, ADR-0051)
- [x] Importador de EAs simples
- [x] Replay
- [x] Paper trading en Oracle, monitor de deriva, alertas e interruptor (ADR-0052: en el PC
  hasta que exista la cuenta de Oracle)
- [x] Despliegue con Docker Compose en el servidor y workers remotos (ADR-0052)

### Fase 8: pendientes de v1 (ADR-0053)

- [x] Calendario de noticias exportado del de MT5, o CSV propio
- [x] Pausa por noticias del Guardian, en el motor y en el EA, con paridad real
- [x] Regla de noticias de las prop firms comprobada contra el calendario
- [x] Pattern Scalp (reconstrucción) en el motor y en el EA, con golden y paridad real
- [x] Sus «velas del futuro» como proyección medida en el Quant Lab

### Fase 9: del hallazgo a la estrategia (ADR-0054)

- [x] Campaña de radiografías sobre los activos del almacén, reanudable
- [x] Descubrimiento y confirmación en tramos separados, con Benjamini-Hochberg sobre toda la campaña
- [x] Hipótesis confirmadas que cubren costes, convertidas en estrategias mínimas sin optimizar
- [x] Nodo `filtro.calendario` con lookahead, plantilla MQL y paridad real
- [x] Validación de esas estrategias e informe con el embudo, en la CLI y en la web
- [x] Calibración: sobre paseos aleatorios, como mucho un 5 % de hipótesis confirmadas

### Fase 10: opciones binarias, medidas sin artefactos (ADR-0056)

- [x] Radiografía y campaña medidas sobre el precio medio (sin el rollover ni el rebote del bid)
- [x] El contrato binario: acierto frente al punto de equilibrio y rendimiento esperado
- [x] Campaña binaria con descubrimiento, confirmación y Benjamini-Hochberg, y combinaciones de dos
- [x] `forja binaria` para medir una regla propia, con su examen del holdout aparte
- [x] Calibración: sobre paseos aleatorios, ningún contrato confirmado por encima del equilibrio
- [x] Informe y web

### Fase 11: de la medida al bróker (ADR-0057)

- [x] Vigilancia de la cotización: barras con el spread anómalo, contratos sospechosos y la medida sin ellas
- [x] Sensibilidad al pago: pago de equilibrio y pago mínimo con la prueba
- [x] Seguimiento hacia delante con la prueba secuencial de Wald, y AUDNZD M5 en marcha
- [x] Comparación con el historial que exporta Adrián de su bróker
- [x] Campaña binaria v3 sin los contratos de barras anómalas, con su calibración
- [x] Informe y web

### Fase 12: de la ventaja a la cuenta fondeada (ADR-0058)

- [x] Perfil del challenge (el genérico de 2 fases mientras no esté el de la empresa)
- [x] Criterio de fondeo y `forja fondeo` para cualquier estrategia o EA
- [x] Campaña spot v3: horizontes de 1, 3 y 6 barras en H1, H4 y D1, con su calibración
- [x] Cartera para el challenge: de 2 a 4 estrategias poco correlacionadas como una sola cuenta
- [x] Informe y web
- [ ] Demo de lo que salga apto (solo con el permiso de Adrián). **Sin nada apto todavía.**

### Fase 13: hipótesis registradas de antemano para el challenge (ADR-0059)

- [x] Las cinco fichas escritas y en un commit antes de la primera medida
- [x] Nodo `nivel.rango_sesion` y campo `habil_mes`, con lookahead, plantilla MQL, golden y paridad
- [x] USA30.IDX y GBR.IDX en el almacén, con sus fichas
- [x] Las cinco estrategias por `forja fondeo` y las robustas o moderadas por `forja cartera-fondeo`
- [x] Las cinco en la biblioteca, con su ficha y su resultado
- [ ] Examen y demo de lo que salga apto (solo con el permiso de Adrián). **Nada apto.**

### Fase 14: medida válida (ADR-0060)

- [x] Modo de lotes exactos en la validación; con lotes reales, paridad y golden sin regenerar
- [x] `lotes` en la identidad de la prueba solo cuando no es el de por defecto; `MOTOR_VERSION` sin cambiar
- [x] Descartes del motor por tipo y por episodio en `metricas.json`, en el informe y en la CLI
- [x] `forja fondeo`: ventaja con lotes exactos y operabilidad con lotes reales («no operable» por encima del 10 %)
- [x] Las 26 parejas de la fase 13 y de la Code Base medidas otra vez y los documentos antiguos marcados
- [x] `docs/fondeo/diagnostico.md`, con el caso del oro
- [x] Calibración con lotes exactos
- [x] Tarea semanal del seguimiento de AUDNZD, con su primera ejecución comprobada

### Fase 15: banco de reglas y campaña binaria (ADR-0061)

**Cambio (ADR-0061):** el contrato binario pasa a la versión 4: la tasa base se calcula con las
barras de las mismas horas en que entra la regla, un contrato no vale si cruza un hueco de datos,
cada señal del banco se mide solo en su dirección y el examen del holdout excluye las barras de
spread anómalo. El seguimiento admite otro nivel de error y otro tope.

- [x] Repositorios en `D:/forja_salidas/banco/`, con su inventario en `docs/banco/fuentes.json` (30 con licencia y 1 excluido). **El PDF y la Strategy Library de QuantConnect, aplazados (ADR-0062)**
- [x] Una ficha por regla (227) y un fichero de revisión por cada ficha montable, válidos contra su esquema. **Las descartadas por un motivo objetivo no se revisaron**
- [x] Muestra de 15 fichas revisada por Opus, con su informe (`docs/banco/revision-opus.md`)
- [x] Generador de grafos de señal, con un caso conocido por tipo de pieza
- [x] Recuento de montables y no montables por causa en `docs/banco/recuento.md` (24 fichas, 39 reglas)
- [x] Las cifras de la campaña anterior y de AUDNZD reproducidas con el contrato de hoy
- [x] Contrato versión 4 con sus pruebas, y cuánto cambia lo anterior
- [x] Registro previo del lote, con la matriz y su número de pruebas (4390), en un commit anterior a la primera medida (`d42d775`)
- [x] Tiempos medidos con 20 reglas
- [x] Calibración: 0 de 20 pasadas al azar con alguna confirmación, y la tabla de la ventaja plantada
- [x] Campaña binaria: descubrimiento, hipótesis registradas, confirmación y su informe en `docs/banco/campana-binaria.md` (20 hipótesis, ninguna confirmada)
- [x] Las candidatas, con su fecha de publicación y su tramo posterior: **ninguna**; las 20 hipótesis quedan solo para seguimiento

### Fase 16: preparación del objetivo 1 M (ADR-0062)

- [x] La lista de empresas, propuesta con criterios escritos y aprobada por Adrián
- [x] `PerfilEmpresa`, aparte de `PerfilProp`, con sus pruebas, incluidas las huellas fijas de los seis perfiles actuales
- [x] Un fichero por empresa de la lista en `docs/fondeo/empresas/` (seis de siete: FundedNext, sin datos ni respuesta), cada dato con su estado, su URL, su fecha y su extracto, y `docs/fondeo/empresas.md`
- [x] Las preguntas a soporte escritas, y las respuestas que lleguen copiadas con su fecha
- [x] Puertas P0a y P0b contestadas por Adrián y guardadas en `docs/objetivo-1m/p0.md`
- [x] La escalera con las empresas aprobadas, y §2 y §3 del plan del objetivo actualizados
- [x] Los cuatro números previos al plan de la fase 17
- [x] Plan de la fase 17 escrito, auditado (hechos, método y diseño) y aprobado

### Fase 17: campaña spot con reglas generadas (ADR-0062)

Sustituye a la campaña spot del banco que ADR-0061 dejaba para la fase 16. **Cambio (ADR-0063):**
trae de la fase 18 la cartera, con hasta 10 miembros, validada como una sola cuenta. Plan:
`docs/plan-fase-17.md`.

- [x] P0b firmada
- [x] Comisión corregida con su ADR (ADR-0064, propuesta); golden y paridad comprobados
- [x] Números rehechos para los 8 activos
- [x] ADR-0063 aprobado
- [x] Generador con caso conocido y prueba de lookahead por familia
- [x] Cartera como cuenta, contraste por bloques y calibración programados con pruebas
- [x] Registro previo en un commit anterior a la primera medida
- [x] Calibración con su tabla (aceptada por el umbral, decisión de Adrián)
- [x] Descubrimiento, cartera y confirmación, con su informe y las puertas P1-a y P1-b contestadas

**Resultado (2026-11-23):** 0 candidatas de 416; la confirmación no se abre (decisión de Adrián).
P1 no se cumple: la fase 18 no va y el objetivo se replantea con Adrián.


### Fase 18: segunda campaña spot en D1 (ADR-0065)

> **Cambio (ADR-0065):** sustituye a la «escalera y reto» de ADR-0062, que pasa a la fase 19.
> Plan: `docs/plan-fase-18.md`.

- [x] ADR-0065 y el plan aprobados; ADR-0064 aprobado
- [x] Números del universo nuevo (`docs/spot18/numeros.md`)
- [x] Generador D1 con caso conocido y prueba de lookahead por hipótesis
- [x] Referencia de la tendencia (rotación, que sustituye al signo al azar) con su prueba de calibración sintética
- [x] Registro previo en un commit anterior a la primera medida
- [x] Calibración con su tabla y la tabla de potencia
- [x] Descubrimiento, elección de Adrián y, si la hay, confirmación con P1-a y P1-b contestadas

**Resultado (2026-11-23):** 0 candidatas de 7; Adrián eligió H2 (momento de 3 meses) igualmente y la
confirmación dio Sharpe −0,21, p 0,72. P1-a no, P1-b no: la fase 19 no va y el objetivo se
replantea con Adrián.

### Fase 19: ejecución real de las binarias, examen de Tokio y fixing de Londres (ADR-0066)

> **Cambio (ADR-0066):** el objetivo de ADR-0062 se replantea (primero una ventaja verificada que
> aguante una ejecución real; el millón, sin fecha). La «escalera y reto» pasa a la fase 20 y la
> «operación» a la 21 (ADR-0067 las vuelve a mover, a la 21 y la 22). Plan: `docs/plan-fase-19.md`.

- [x] ADR-0066 y el plan aprobados, con sus cuatro decisiones
- [x] Medida de ejecución degradada para binarias, commiteada antes de abrir ningún holdout
- [x] AUDNZD degradada (descriptivo): 44,2 %, no operable
- [x] Tokio con contrato 4 y degradada antes del corte; examen del holdout de USDJPY: superado al
  precio exacto (64,4 %), 50,7 % con ejecución degradada
- [x] Números del fixing de Londres y la puerta de potencia: solo L1 en binaria la pasa; Adrián cierra
  la parte B sin construirla

**Resultado (2026-11-24):** Tokio supera su holdout al precio exacto (64,4 %), pero da 50,7 % con
ejecución degradada; AUDNZD, 44,2 %. No hay ninguna ventaja que aguante una ejecución real: la escalera no
va (pasa a la fase 21, ADR-0067). Lo siguiente es medir la ejecución del bróker en Tokio. El
rescate de las 73 binarias candidatas con ejecución degradada da 0 supervivientes
(`docs/fase19/rescate.md`).

### Fase 20: campaña de tendencia en criptomonedas en D1 (ADR-0067)

> **Cambio (ADR-0067):** la «escalera y reto» pasa a la fase 21 y la «operación» a la 22.
> Plan: `docs/plan-fase-20.md`.

- [x] ADR-0067 y el plan aprobados
- [x] Paso 0: la ficha de cripto de la empresa y las cuentas de coste y potencia con BTC y ETH; si no
  pasa su puerta, la fase cierra

**Resultado (2026-11-24):** la fase cierra en el paso 0. Con Sharpe real 1,0 y 2,92 años de
confirmación, la potencia es del 27 %, por debajo del 50 % de la puerta. FXIFY Crypto va en DXtrade,
sin diferencial ni swap publicados (`docs/cripto20/paso0.md`). El tramo de confirmación del cripto
sigue limpio.
- [ ] Si da paso: universo a 2021-12-31, calendario de 7 días, calibración, descubrimiento, elección y,
  si la hay, confirmación con P1-a contestada

### Seguimiento fuera de fase: papel de cartera de cripto (ADR-0068)

Plan: `docs/plan-papel-cripto.md` (opción A, solo hacia delante).

- [x] `forja papel-cartera` con su grafo K1, pruebas y calibración (el veredicto pasa al alfa)
- [ ] Congelado en un commit; el primer lunes medido es el siguiente
- [ ] Veredicto en la semana 52 (p < 0,01) y en la 104 (p < 0,04): alfa frente a comprar y mantener

### Fase 21: lo que prometen las redes, medido con la vara de Forja (ADR-0069)

> **Cambio (ADR-0069):** la «escalera y reto» pasa a la fase 22 y la «operación» a la 23.
> Plan: `docs/plan-fase-21.md`.

- [x] ADR-0069 y el plan aprobados
- [x] Paso 0: convención, recuento de las fuentes estructuradas, 20 fichas piloto, potencia y la puerta
  (cerrada: solo tabla descriptiva)
- [x] Fichas con «lo que dice», su origen y su fecha; registro previo; la tabla «lo que dicen / lo que da»
- [x] Si el paso 0 da paso: calibración, candidatas, elección y confirmación. **No dio paso.**

> **Cambio (ADR-0070, 2026-11-25):** la fase 21 se cierra como tabla descriptiva. Lo que pase Adrián
> después se añade a su tabla (`docs/redes21/tabla.md`) sin reabrirla.

### Fase 22: stop y objetivo en un precio, para medir la CRT del oro (ADR-0070)

> **Cambio (ADR-0070):** fase nueva; la «escalera y reto» pasa a la 23 y la «operación» a la 24.
> Plan: `docs/plan-fase-22.md`.

- [x] ADR-0070 y el plan aprobados, con las cinco decisiones
- [x] `salida.stop_nivel`, `salida.objetivo_nivel`, `guardian.rr_minimo` y `nivel.dia.medio`, con
  lookahead, plantilla MQL y golden
- [x] Hashes, golden y EA de la suite idénticos
- [ ] Paridad real de la CRT (A y B). **Aparcada (decisión 1 del plan de la fase 23, aprobada por Adrián el 2026-11-29):** se lanza cuando Adrián entre
  en MT5 con la contraseña guardada. La fase 22 se cierra con ella pendiente.
- [x] Registro previo y medida de la CRT en la tabla de la fase 21 (B: factor 0,79 con costes; no
  aguanta)

### Fase 23: las estrategias de los bots de código abierto (ADR-0071)

> **Cambio (ADR-0071):** fase nueva; la «escalera y reto» pasa a la 24 y la «operación» a la 25.
> Plan: `docs/plan-fase-23.md`.

- [x] ADR-0071 y el plan aprobados, con las nueve decisiones
- [ ] Paso 0: ficheros enteros fijados al commit, triaje con su error, convención, piloto, piezas, tiempo y potencia
- [ ] Fichas revisadas, grafos del generador determinista y registro previo
- [ ] La tabla de lo medido (con veto de beta y marca de comparable) y el catálogo único actualizado.
  **Cambio (ADR-0073):** sin veredicto de fondeo (el cripto no tiene ficha). Se añaden las columnas de
  beta, comprar y mantener, tiempo en el mercado y parte explicada por la deriva.

> **Cambio (ADR-0072):** parte B de la fase 23, antes de medir: las salidas de los autores
> (`salida.roi`, `salida.trailing_pct`, `salida.senal_con_beneficio`), el esquema de fichas 2 y
> `generar_spot_autor`. Plan: `docs/plan-fase-23b.md`.

- [x] ADR-0072 y el plan de la parte B aprobados
- [x] Los tres nodos con lookahead, MQL, golden y casos de semántica; gemelos con las mismas salidas
- [x] Esquema 2, generador nuevo y muestra de 40 de freqtrade (6 de 40 montables; `docs/bots23/muestra40.md`)
- [ ] Paridad real de la familia (aparcada hasta que Adrián entre en MT5)

### Fase 24: escalera y reto (ADR-0062, ADR-0065, ADR-0066, ADR-0067, ADR-0069, ADR-0070, ADR-0071)

Solo con una ventaja spot verificada (P1-a). `forja escalera`, el riesgo por fase y la cartera.

> **Cambio (ADR-0073):** aquí se estrena el veredicto de fondeo, con un activo fondeable con ficha
> (oro, índices). Hace falta código nuevo:
> - la t robusta diaria;
> - el reto simulado de los gemelos;
> - los meses contrarios;
> - la calibración de la deriva plantada en fondeo.

### Fase 25: operación (ADR-0062, ADR-0065, ADR-0066, ADR-0067, ADR-0069, ADR-0070, ADR-0071)

Examen del holdout, EA, demo y diario; cada paso con el permiso de Adrián.

## 16. Fuera de alcance, riesgos y decisiones abiertas

Se deja fuera a propósito todo lo que promete conocer el futuro. Los mayores riesgos
técnicos son la paridad con MetaTrader y el sesgo de selección.

### Fuera de alcance

- **Cambio (ADR-0016):** el Vision Lab sí se replica, pero como escenarios de estrés (§9).
  Lo que queda fuera es presentarlo como predicción, con un "% de precisión", o usarlo
  como validación.
- Aprendizaje por refuerzo, o cualquier reoptimización, en vivo con dinero real
  (ADR-0017 y ADR-0018).
- Funciones para ocultar a una prop firm que se opera la misma estrategia (ADR-0020).
- Señales, copytrading o cualquier promesa de rentabilidad.
- **Cambio (ADR-0056):** ejecutar opciones binarias o conectarse a un bróker de binarias. Forja
  solo las mide. **Cambio (ADR-0057):** leer el historial que Adrián exporta de su bróker no es
  conectarse; Forja tampoco avisa de señales en vivo.
- Ejecución directa en brokers fuera de MetaTrader (posible en el futuro, no en v1).

### Riesgos

| Riesgo | Impacto | Mitigación |
|---|---|---|
| El motor Python y MT5 no coinciden | Validar una cosa y operar otra | Suite de paridad obligatoria; validación final confirmada en el tester de MT5 |
| Sesgo de selección por miles de pruebas | Ganadores que solo tuvieron suerte | Registro de pruebas, Deflated Sharpe, PBO, holdout de un solo uso contado por activo |
| Deriva del activo tomada por ventaja | Estrategias de un solo lado que solo cobran la tendencia del mercado | Control de beta obligatorio (ADR-0005) |
| Datos gratuitos con errores o huecos | Resultados falsos | Datos del broker como fuente principal y reporte de calidad |
| MT5 no corre en el servidor ARM | Sin compilación ni paridad en la nube | Máquina Windows dedicada (PC o VPS) |
| Alcance demasiado grande | Proyecto sin terminar | Fases cerradas con criterios; herramienta útil desde la fase 3 |
| Indicadores con fórmulas distintas a MT | Señales que no coinciden | Pruebas golden contra valores exportados de MT5 |
| Dependencia de un proveedor de IA | Copilot caído o caro | Proveedor intercambiable; el resto de la plataforma no depende de la IA |
| Confianza excesiva en un veredicto Robusto | Pérdidas reales | Escalera obligatoria a demo y riesgo mínimo |

### Decisiones abiertas

| Decisión | Estado |
|---|---|
| Broker y tipo de cuenta para exportar datos y costos reales | Abierta. Fase 1 con Dukascopy (ADR-0008) |
| Mercados prioritarios para la fase 1 | Decidido: oro, índices CFD y forex mayores (ADR-0008) |
| Máquina Windows para compilar y probar | Decidido: PC propio (ADR-0009) |
| Uso solo personal o multiusuario en el futuro | Decidido: personal, sin impedir multiusuario (ADR-0010) |
| Proveedor de IA para el Copilot | Diferido a la fase 6 (ADR-0010) |
| Nombre definitivo del proyecto | Abierta: "Forja" provisional |

## 17. Cómo trabajar este documento con Claude Code

Avanzar una fase por sesión, pidiendo el plan antes del código y las pruebas antes de la
implementación.

1. En cada fase, pedir primero el plan, revisarlo y solo entonces aprobar la
   implementación.
2. Al cerrar una fase, pedir que se verifiquen uno por uno los criterios de §15 y que se
   corran todas las pruebas.
3. Cada decisión que cambie algo de esta especificación se anota en `docs/decisiones/` y
   se actualiza `docs/spec.md`.

### Mensajes para las fases

- **Fase 1:** "Planifica la Fase 1. Empieza por el script MQL5 de exportación y los
  importadores; luego indicadores con pruebas golden; luego el motor con las pruebas a mano
  escritas primero."
- **Fase 2:** "Planifica la Fase 2. Escribe primero las pruebas de calibración de §14, que
  deben fallar, y luego implementa la suite hasta que pasen."
- **Fase 3:** "Planifica la Fase 3. Define la representación intermedia y las plantillas, y
  la suite de 20 estrategias de referencia para paridad."
- **Fases 4 a 7:** "Planifica la Fase N según §15. Reutiliza el núcleo sin duplicar lógica en
  la API ni en la web."

### Consejos

- Para las fases 2 y 3, pedir una revisión independiente: que un subagente revise el código
  buscando lookahead, fugas del holdout y diferencias con MT5.
- No pedir "toda la plataforma" en una sesión; el contexto se pierde y la calidad baja.
- Guardar los datos de prueba pequeños dentro de `tests/`, para que las pruebas no dependan
  de descargas.
