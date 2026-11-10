# Plan de la Fase 5: regímenes e indicadores

Fecha: 2026-11-07. Estado: **aprobado** (2026-11-08, respuestas al final).

## Qué queda hecho al cerrar la fase

Son los criterios de §15 (spec v1.2), con los ADR 0017, 0018 y 0019:

1. **Clasificador de 7 estados por reglas**, causal y con prueba de causalidad, y el
   **analizador de regímenes** (reparto del tiempo, Hurst y entropía por estado, duración y
   fatiga, matriz de transición y probabilidad de cambio).
2. **Guardian** en el motor y en el generador: pausas por pérdidas seguidas, drawdown, régimen
   desfavorable y spread anómalo, que el backtest incluye y la suite valida.
3. **Estudio de indicadores** con el **Quant Lab** (las pestañas Contexto, Señales, Radar,
   Proyección y Edge Score; veredictos Real, Fina, Frágil y Sobreajustada), el **Fusionador**,
   la **ingeniería inversa de señales** y **«Recrear como EA»**.
4. **El resto del catálogo de §5** y los indicadores **reconstruidos de StratOS**.
5. **Nodos de IA y Smart Router** (ADR-0017), **Self-Healer** y **guardián de anomalías**
   (ADR-0018).
6. **Análisis cuantitativo de mercado** (14 secciones) y **escáner** de 8 familias (ADR-0019).

Y en la interfaz: el hueco del régimen de la barra superior se llena, la biblioteca se filtra
por régimen, el Runner gana la pestaña de regímenes con datos reales.

**Lo que no entra:** el clasificador HMM y el diseñador multi-régimen (fase 7), el Copilot y la
auditoría con IA (fase 6).

## Lo que ya hay y se reutiliza

- El grafo, el motor, el generador MQL y la paridad: un nodo nuevo sigue el camino del
  Supertrend (indicador en `core/indicators`, nodo, evaluador, plantillas MQL5 y MQL4, golden y
  lookahead).
- El golden por script (indicadores nativos de MT5) y el golden en el tester (los que el EA
  calcula a mano), con `scripts/sin_paquete.ps1` desde Claude Desktop.
- El Hurst corregido (`core/metrics/hurst.py`) y la huella del bot.
- El registro de pruebas: cada medición del Quant Lab, cada patrón del análisis de mercado y cada
  escaneo cuentan en él (ADR-0019).
- La suite de validación: el Guardian y el Self-Healer pasan por ella como cualquier regla.

## 1. Clasificador de regímenes (`core/regime/`)

- Por reglas, con umbrales en la configuración y **solo el pasado** en cada barra.
- **Persistencia mínima** configurable: un estado nuevo solo se acepta tras N barras.
- **Prueba de causalidad:** con los datos cortados en t, las etiquetas hasta t son idénticas,
  como la de lookahead de los nodos.
- **Nodo `filtro.regimen`** para el grafo, con su plantilla MQL (el EA clasifica igual).
- **Analizador:** reparto, Hurst y entropía por estado, duración media y fatiga, matriz de
  transición y probabilidad de cambio a k barras.
- Ver la pregunta 1: cuáles son exactamente los 7 estados.

## 2. Guardian en el motor y en el generador

- Nodos `guardian.pausa_perdidas`, `guardian.pausa_drawdown`, `guardian.pausa_regimen` y
  `guardian.pausa_spread`. Cada pausa deja de abrir posiciones nuevas; las abiertas siguen sus
  salidas.
- El motor y el EA los aplican igual; la paridad los cubre (pregunta 6).

## 3. Catálogo de indicadores

- **Nativos de MT5** (golden por script): KAMA (`iAMA`), Williams %R, MFI, Momentum, ROC,
  OBV, Ichimoku, fractales (confirmados), Aroon si existe en el build.
- **Calculados** (golden en el tester): HMA, StochRSI, Keltner, Donchian, percentil de ATR,
  VWAP de sesión, pivotes (clásico, Fibonacci y Camarilla), Heikin Ashi, ZigZag y swings
  confirmados, BOS/CHoCH, order blocks, FVG y zonas de liquidez, con su definición exacta en el
  catálogo.
- **Lógica nueva:** valor absoluto, mín y máx, dentro de rango, pendiente, barras desde un
  evento, retener señal N barras.
- **Reconstruidos de StratOS:** ver la pregunta 3.
- Cada uno con su golden, su lookahead y sus dos plantillas MQL.

## 4. Quant Lab y estudio de indicadores (`core/quantlab/`)

- Retorno futuro a 1, 5, 10 y 20 barras con su distribución, **siempre junto a la tasa base**
  del activo a ese horizonte y a esa hora (ADR-0005).
- Prueba de permutación con señales al azar de la misma frecuencia y dirección; valor p
  corregido por el número de variantes probadas (que da el registro).
- MAE y MFE tras la señal y la propuesta de stop y objetivo.
- Por régimen y por año, y dentro y fuera de muestra.
- Veredictos Real, Fina, Frágil y Sobreajustada con las reglas de §10.
- **Fusionador** con la nota de diversidad (número efectivo de señales independientes).
- **Ingeniería inversa:** el usuario marca dónde quiere señales y Forja busca los parámetros
  más cercanos; cada búsqueda cuenta en el registro.
- **Recrear como EA:** la flecha pasa a orden y el usuario completa el riesgo y las salidas.
- Pantallas: el estudio de indicadores con sus 5 pestañas.

## 5. IA, Self-Healer y anomalías

- `ia.random_forest`, `ia.puerta_confianza`, `ia.perceptron`, `ia.enjambre`, `ia.qlearning`,
  `ia.smart_router` y `ia.lstm` (solo MT5, por ONNX), entrenados **solo en walk-forward** con la
  semilla registrada y congelados al exportar (ya hay plantillas para árboles, pesos, tabla Q y
  ONNX desde la fase 3).
- `guardian.self_healer` sin reoptimización en vivo y `guardian.anomalias`.
- Ver la pregunta 4: si esto va en esta fase o se parte.

## 6. Análisis cuantitativo de mercado y escáner

- Las 14 secciones, con Benjamini-Hochberg y estabilidad en tercios; cada patrón mirado cuenta.
- Escáner de 8 familias sobre las últimas N barras con 14 métricas, «best» y «avoid» y aviso de
  cambio de régimen. Cada escaneo cuenta en el registro.
- **Nunca enseña el holdout** (ADR-0037): todo termina en el corte del activo.

## 7. Pruebas

- Golden y lookahead de cada indicador y nodo; causalidad del clasificador.
- Calibración del Quant Lab: una señal al azar sale «sin ventaja» en al menos el 95 % de los
  casos; una ventaja plantada se detecta.
- El Guardian, el Self-Healer y los nodos de IA con paridad real en MT5.
- API y web con Vitest y Playwright, como en la fase 4.

## Orden de trabajo

1. Clasificador, su prueba de causalidad, `filtro.regimen` y el analizador. La barra superior y
   la biblioteca ya enseñan el régimen.
2. Guardian en el motor y en el generador, con su paridad.
3. El catálogo: primero los nativos (golden por script), luego los calculados y la estructura.
4. Quant Lab, Fusionador, ingeniería inversa y «Recrear como EA», con sus pantallas.
5. IA, Self-Healer y anomalías (o la fase 5b, según la pregunta 4).
6. Análisis de mercado y escáner.
7. Cierre: criterios uno por uno y revisión por un subagente.

## Preguntas antes de escribir código

1. **Los 7 estados.** La spec tiene 5 (tendencia alcista y bajista, rango tranquilo y
   volátil, choque) y el ADR-0019 añade «más tendencial o reversivo según Hurst» y «paseo
   aleatorio».
   - **Propuesta.** Por orden de prioridad: choque; tendencia alcista o bajista (pendiente de la
     EMA sobre ATR y ADX alto); y, sin tendencia, por el Hurst móvil de 256 barras: **reversivo**
     (H < 0,45), **paseo aleatorio** (H entre 0,45 y 0,55) o, con H > 0,55, rango tranquilo o
     volátil por el percentil de ATR. Son 7: alcista, bajista, tranquilo, volátil, choque,
     reversivo y paseo aleatorio.
   - **Alternativa.** Que «tendencial» sea un estado aparte y «rango tranquilo/volátil» uno solo.
2. **El régimen en el EA.** El Hurst móvil cuesta en MQL (R/S en cada barra).
   - **Propuesta.** El EA lo calcula igual, con la ventana fija; si el golden en el tester no
     cuadra, el régimen del EA se limita a los 5 estados por reglas y lo dice un ADR.
3. **Los indicadores reconstruidos de StratOS.** No hay su código.
   - **Propuesta.** Solo los que tienen definición pública y estable: WaveTrend (LazyBear), TDI,
     TTM Squeeze, Supertrend con triple filtro (tres Supertrend), Order Blocks con mitigación
     de 3 estados (con la definición escrita en el catálogo) y el dashboard multitemporal (varios
     `datos.otro_timeframe`). **Market Cipher** es propietario: una aproximación con WaveTrend y
     flujo de dinero, con ese nombre honesto. **Pattern Scalp** (bayesiano y de Markov, con
     «velas futuras») se deja para la fase 7 y, si llega, como proyección del Quant Lab.
4. **El tamaño de la fase.** Con la IA y el análisis de mercado, es la fase más grande.
   - **Propuesta.** Partirla: **5a** (régimen, Guardian, catálogo, Quant Lab y Fusionador) y
     **5b** (IA, Self-Healer, anomalías, análisis de mercado y escáner), cada una con su cierre.
5. **El LSTM sin GPU.** Se entrena en CPU con PyTorch o con un modelo pequeño en NumPy.
   - **Propuesta.** PyTorch en CPU, con la semilla y el modo determinista, y exportación a ONNX.
     Sube las dependencias: lleva un ADR.
6. **La paridad del Guardian.** Las 20 referencias están fijadas en 20.
   - **Propuesta.** Una referencia nueva por cada familia nueva (Guardian, régimen, IA) y la
     prueba pasa a «al menos 20», con su ADR.
7. **El Quant Lab y la N.** ¿Cuenta cada indicador medido como prueba de selección?
   - **Propuesta.** Sí, como manda el ADR-0019, en una familia propia del indicador; el valor p
     se corrige por esa N.
8. **Modelos.** Como en la fase 4: núcleo y API en la sesión principal; pantallas en sesiones
   aparte con instrucciones cerradas, si lo prefieres.

Forja sigue sin prometer rentabilidad: el Quant Lab, el escáner y el análisis de mercado
enseñan lo que pasó, con su tasa base y su N, no lo que va a pasar.

## Respuestas aprobadas (2026-11-08)

Adrián aprobó el plan con **todas las propuestas**:

1. **Los 7 estados.** Por prioridad: choque; tendencia alcista o bajista; y sin tendencia, por el
   Hurst móvil de 256 barras: reversivo (H < 0,45), paseo aleatorio (0,45 a 0,55) o, con
   H > 0,55, rango tranquilo o volátil por el percentil de ATR.
2. **El régimen en el EA.** Lo calcula igual, con la ventana fija; si el golden en el tester no
   cuadra, el EA se limita a los 5 estados por reglas y lo dice un ADR.
3. **Indicadores de StratOS.** Solo los de definición pública; Market Cipher como aproximación con
   nombre honesto; Pattern Scalp a la fase 7.
4. **Tamaño.** La fase se parte: **5a** (régimen, Guardian, catálogo, Quant Lab y Fusionador) y
   **5b** (IA, Self-Healer, anomalías, análisis de mercado y escáner).
5. **LSTM.** PyTorch en CPU, determinista, exportado a ONNX, con su ADR.
6. **Paridad de lo nuevo.** Una referencia nueva por familia; la prueba pasa a «al menos 20».
7. **Quant Lab y N.** Cada medición cuenta, en una familia propia del indicador.
8. **Modelos.** Como en la fase 4.

## Avance

- **5a, paso 1 (régimen):** hecho.
  - **Clasificador de 7 estados** (`core/regime/clasificador.py`) con las reglas de la respuesta 1,
    causal (la prueba de causalidad corta en t y compara) y con persistencia de memoria finita,
    para que el EA lo calcule igual. Hurst móvil de 256 retornos con la corrección de
    Anis-Lloyd-Peters, comprobado contra la definición escrita a mano.
  - **Nodo `filtro.regimen`** (señal si el estado no está excluido, y el estado como número), con
    sus plantillas MQL5 y MQL4. **Golden en el tester** (familia `regimen`, XAUUSD H1, 2025-01 a
    2025-06): 2.910 barras con los 7 estados, 0 divergencias, también en el Hurst. No hace falta
    limitar el EA a 5 estados (respuesta 2).
  - **Referencia 21** (ADR-0040): compila y pasa la paridad real (2024-2025).
  - **Analizador** (`core/regime/analizador.py`): reparto, Hurst y entropía por estado, duración y
    fatiga, matrices de transición barra a barra y de racha a racha, y probabilidad de cambio a 1,
    5 y 10 barras.
  - **Interfaz:** el régimen del activo en la barra superior del lienzo, en la última barra antes del
    corte (ADR-0037: lo posterior no se mira); el analizador en la pantalla de datos, por
    timeframe; y la biblioteca dice si cada plantilla encaja con el régimen y filtra por ello.
- **5a, paso 2 (Guardian), primera parte:** pérdidas seguidas y drawdown.
  - **Nodos `guardian.pausa_perdidas` y `guardian.pausa_drawdown`**, enganchados a una orden. El
    motor mide la racha y el drawdown del balance al cerrar cada operación (`_guardian` en
    `core/engine/nucleo.py`); mientras dura la pausa no abre nada nuevo y lo deja anotado como
    evento `pausa_del_guardian`, y lo abierto sigue con sus salidas. Un cierre parcial no cuenta
    en la racha. Pruebas calculadas a mano en `tests/unit/test_guardian.py`.
  - **En el EA** (`mql/templates/mql5/guardian.j2`, común a MQL5 y MQL4): lee los cierres del
    historial, con el balance que había tras cada uno, y guarda el estado en variables globales
    del terminal, para que un reinicio no lo borre. Compila sin errores ni advertencias.
  - **Referencia 22** (XAUUSD H1, 2024-2025): el Guardian pausa 252 señales y deja 498
    operaciones de 700. Pasa la paridad real: las 498 del motor coinciden y MT5 hace 4 más. Una
    también la hace sin Guardian (2024-01-03). Las otras 3 son pausas por drawdown al borde del
    umbral (5,02 % frente al 5 %): unos dólares de diferencia en el neto acumulado bastan para
    que MT5 no pause.
- **5a, paso 2 (Guardian), segunda parte:** régimen y spread. Con esto el paso 2 está hecho.
  - **`guardian.pausa_regimen`**: el mismo clasificador y los mismos parámetros que
    `filtro.regimen`, pero enganchado a la orden, y lo que no abre queda como pausa del Guardian.
    La prueba comprueba que deja las mismas operaciones que el filtro en la señal. En el EA usa la
    plantilla del filtro.
  - **`guardian.pausa_spread`**: no abre si el spread al abrir la barra, en puntos, pasa de un
    múltiplo de su media en la apertura de las N barras anteriores, o de un máximo fijo. El motor
    lo mide en la primera barra base tras el cierre de la señal; el EA, en el primer tick de la
    barra. Las cuentas se hacen en enteros y sin dividir, en los dos.
  - **Referencia 23** (XAUUSD H1, 2024-2025): 54 pausas por régimen y 2 por spread. Paridad real
    del 100 %, 389 de 389 operaciones, con una diferencia de neto del 0,57 %.
  - El MQL4 no se ha compilado (no hay MT4 en el PC). La «hora de noticias» de la spec queda fuera:
    el plan no la incluye y necesita un calendario de noticias que Forja aún no tiene.
- **5a, paso 3 (catálogo), primera parte:** lógica, nativos, calculados y estructura. Cada nodo
  tiene su evaluador, su lookahead y sus dos plantillas MQL, y entra en una familia de golden
  medida en el tester (0 divergencias en las cuatro) y en una referencia con paridad real.
  - **Lógica nueva** (referencia 24): valor absoluto, mínimo y máximo, pendiente, dentro de rango,
    barras desde un evento (con tope) y retener una señal.
  - **Nativos de MT5** (referencia 25): KAMA, Williams %R, MFI, Momentum e Ichimoku, con las
    fórmulas de `MQL5/Indicators/Examples`. MT5 ya da desplazadas las nubes del Ichimoku al copiar
    el buffer; sin la Chikou, que mira el futuro. En MQL4, sin AMA nativa, el EA la calcula desde
    el inicio del historial. Calculados: ROC, Aroon, OBV de N barras (el acumulado depende de dónde
    empieza el histórico) y fractales confirmados.
  - **Calculados clásicos** (referencia 26): HMA, StochRSI, Keltner, Donchian, percentil de ATR,
    VWAP del día, pivotes (clásicos, Fibonacci y Camarilla) y Heikin Ashi con memoria finita. Los
    empates no dependen del redondeo.
  - **Estructura** (referencia 27): swings confirmados (el ZigZag sin repintar), BOS y CHoCH, FVG,
    order blocks con mitigación de 3 estados y zonas de liquidez con barridas. Sus definiciones
    exactas están en `core/indicators/estructura.py`; cada valor depende de una ventana fija de
    barras pasadas.
  - **Reconstruidos de StratOS** (respuesta 3): nodos de WaveTrend (LazyBear, con memoria finita),
    TDI y TTM Squeeze (familia `stratos`, 0 divergencias, y referencia 31). El triple Supertrend
    (referencia 28), el dashboard multitemporal (29: velas H4 y D1 a favor y gatillo en H1, porque
    un indicador sobre otro timeframe no se exporta) y la **aproximación a Market Cipher B**
    (30: WaveTrend y flujo de dinero; no es el original, que es propietario) se arman con nodos que
    ya existen y están en la biblioteca, con paridad real. Pattern Scalp queda para la fase 7.
- **5a, paso 3: hecho.**
- **5a, paso 4 (Quant Lab), primera parte:** el núcleo, las herramientas, el CLI y la API.
  - **Estudio** (`core/quantlab/`): retorno futuro a 1, 5, 10 y 20 barras junto a la tasa base de
    la misma hora; permutación con señales al azar de la misma frecuencia, dirección y horas; valor
    p corregido (Šidák) por las variantes de la familia del indicador y por los horizontes; MAE/MFE
    con la propuesta de stop y objetivo; por año, por régimen y dentro y fuera de muestra;
    veredictos de §10 y Edge Score. Las reglas están en `docs/quantlab.md`.
  - **Fusionador** con la nota de diversidad, **ingeniería inversa** (cada combinación cuenta en la
    N) y **Recrear como EA**.
  - `forja quantlab` y `forja inversa`, trabajos de la API con los mismos nombres, y
    `POST /api/quantlab/puertos` y `/api/quantlab/recrear`. Solo con datos anteriores al corte.
  - **Pantalla** del estudio con sus 5 pestañas (Contexto, Señales, Radar, Proyección y Edge
    Score), la de la ingeniería inversa y el lanzador en el panel de trabajos del lienzo.
  - **Calibración** (§7 del plan): 100 señales al azar salen sin ventaja en al menos el 95 % de los
    casos, también en rachas; la ventaja plantada se detecta.
- **El Runner** desglosa las operaciones por el régimen con el que entraron: el motor ya anota el
  régimen de cada operación (la fase 4 dejó ese campo vacío).
- **Cambio de rumbo (2026-11-09):** todo en local, sin CI de pago (ADR-0041), y el foco en encontrar
  las mejores ventajas, con una sola nota discreta sobre los datos pasados (ADR-0042).

### Cierre de la fase 5a (2026-11-09)

| # | Criterio | Estado |
|---|---|---|
| 1 | Clasificador de 7 estados y analizador | Hecho (paso 1) |
| 2 | Guardian en el motor y en el generador | Hecho: 4 pausas, paridad real (refs. 22 y 23), regla G13 |
| 3 | Quant Lab, Fusionador, ingeniería inversa y Recrear como EA | Hecho, con calibración |
| 4 | Resto del catálogo y reconstruidos de StratOS | Hecho: 6 familias de golden sin divergencias, refs. 24 a 31 |
| — | Interfaz: régimen en la barra, biblioteca por régimen, Runner por régimen | Hecho |

**Revisión del cierre** (un subagente, sobre todo lo de la 5a). Sin fallos de lookahead, de holdout
ni de determinismo. Encontró y quedaron corregidos, con su prueba:
- el Quant Lab daba ventajas con señales en rachas y comparaba los tramos con la base de todo el
  periodo, y elegía el horizonte con datos de fuera de muestra;
- el Guardian del EA podía contar dos veces un cierre tras un reinicio;
- dos nodos del mismo tipo del Guardian en una orden se leían distinto en el motor y en el EA;
- la N del Quant Lab sumaba por opciones que no cambian la medición.

Quedan documentadas (`docs/mql.md`, `docs/quantlab.md`): la pausa por spread no tiene historia
tras reiniciar el EA; el drawdown del EA es el de la cuenta (retiradas y otros EA lo mueven); las
búsquedas del Quant Lab no se heredan en la N del EA recreado.

**Siguiente:** la fase 5b (IA, Self-Healer, anomalías, análisis de mercado y escáner), con su plan.

## Avance de la fase 5b

- **Riesgo en modo recuperación** (ADR-0018): el riesgo baja mientras el balance esté por debajo de
  su máximo; paridad real (referencia 33, EURUSD, 826 de 826).
- **Análisis cuantitativo de mercado** (14 secciones, Benjamini-Hochberg y estabilidad en tercios) y
  **escáner de las 8 familias** con sus 14 métricas, «best», «avoid» y aviso de cambio de régimen,
  con sus pantallas. Todo termina en el corte del activo (ADR-0037) y cada mirada cuenta.
- **Nodos de IA** `ia.perceptron` e `ia.bosque` (el `ia.random_forest` de ADR-0017): walk-forward
  sin mirar el futuro y modelo congelado en el grafo (ADR-0043, `forja congelar`); familia `ia`
  medida en el tester sin divergencias y referencia 34 con paridad real.
- **Kelly** (ADR-0018): `riesgo.kelly` (fraccional con tope) y `riesgo.kelly_regimen` (el tope del
  estado del clasificador en la última barra cerrada; en su calentamiento, el más bajo). Mira los
  últimos cierres completos de su orden; hasta tener el mínimo usa el riesgo inicial, y con Kelly
  negativo, el piso, para seguir midiendo. El EA guarda los cierres en variables globales, como el
  resto del Guardian. Referencia 35 con paridad real.

- **Self-Healer, primer paso** (ADR-0044): `guardian.self_healer` mide los últimos cierres de su
  orden y, degradado, recorta el lote, ajusta el stop y desactiva la condición (c1 a c3) que más
  pierde. Solo MT5 de momento. Referencia 36 con paridad real.

- **Coma en papel del Self-Healer** (ADR-0044): con el profit factor de la ventana por debajo de
  «pf_coma», las entradas van en papel (sin balance ni margen) hasta que la ventana vuelve a
  «pf_min»; el EA revisa el papel con cada barra de M1, como el motor. Regla G14: solo en órdenes a mercado con stop y
  objetivo. Referencia 37 con paridad real.
- **Enjambre, Smart Router y puerta de confianza** (ADR-0045): familia de golden `ia_enjambre`
  sin divergencias y referencia 38 con paridad real.

- **Q-learning** (ADR-0046): tabular, con memoria finita; familia `ia_qlearning` sin divergencias y
  referencia 39 con paridad real.

- **LSTM** (ADR-0047): PyTorch en CPU y ONNX; familia `ia_lstm` sin divergencias en el tester (el
  ONNX da en MT5 la misma probabilidad que en el motor) y referencia 40 compilada. **Su paridad
  real está pendiente:** el 2026-11-10 MT5 se estaba actualizando y no dejaba arrancar el tester.

### Cierre de la fase 5b (2026-11-10, pendiente de la paridad en MT5)

| # | Criterio | Estado |
|---|---|---|
| 1 | Nodos de IA en walk-forward, con semilla y congelados al exportar (ADR-0017, 0043, 0045 a 0047) | Hecho: 7 nodos, 4 familias de golden sin divergencias, refs. 34 y 38 a 40 |
| 2 | Self-Healer sin reoptimizar, con coma en papel, y guardián de anomalías (ADR-0018, 0044) | Hecho: refs. 32, 36 y 37 con paridad real |
| 3 | Riesgo: modo recuperación y Kelly con tope y por régimen | Hecho: refs. 33 y 35 con paridad real |
| 4 | Análisis cuantitativo de mercado y escáner, sin enseñar el holdout | Hecho, con sus pantallas |
| 5 | Golden y lookahead de cada nodo; paridad real del Guardian, el Self-Healer y la IA | Pendiente: la ref. 40 y repetir la suite tras la revisión |

**Revisión del cierre** (un subagente, sobre todo lo de la 5b). Encontró y quedaron corregidos, con su
prueba:
- **un modelo congelado se evaluaba sobre las barras con que se entrenó**: un backtest o la suite
  de validación de un grafo congelado daban resultados dentro de muestra (sobre ruido, un bosque
  acertaba un 70 % congelado y un 49 % en walk-forward). Ahora las barras anteriores a su «hasta»
  van en walk-forward; solo la paridad y el golden usan el congelado en todas, como el EA;
- un modelo que no encaja con sus entradas (regla G15) y congelar en otro timeframe;
- los cierres en papel sin contar se perdían si el EA se reiniciaba;
- el recorte del lote del Self-Healer podía dejar una orden sin operar para siempre;
- la autocorrelación del análisis de mercado salía siempre +1, y su «barra grande» usaba la
  desviación de todo el histórico;
- la G14 aceptaba la coma sin stop ni objetivo;
- la prueba genérica de lookahead no probaba los nodos de IA (ventanas mayores que los datos);
- el Kelly y el Self-Healer contaban, tras un parcial, solo el último cierre;
- un nodo de IA que lee otro se congelaba con la salida en walk-forward del de arriba;
- detalles: el escáner anotaba el inicio de todo el histórico, la caché de modelos ONNX crecía sin
  límite y la máscara del EA no trataba como inactivo un valor no válido.

Quedan documentadas (`docs/mql.md`): la barra con el cierre igual a la apertura en el modelo de 1
minuto OHLC y el recorte del Self-Healer en una orden pendiente.

**Falta:** la paridad real de toda la suite en MT5 (el actualizador de MT5 está abierto desde el
2026-11-10 a las 02:08 y no deja arrancar el tester) y, con ella en verde, fusionar en `main`.
