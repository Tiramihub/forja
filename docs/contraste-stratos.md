# Contraste con StratOS (plan Power AI de Techain)

Fecha: 2026-10-28. Estado: **borrador para que Adrián decida**. No cambia la especificación
hasta que se aprueben las propuestas del final. Cada propuesta aprobada se convierte en un
ADR.

**Objetivo (Adrián, 2026-10-28).** Que Forja se parezca a StratOS en todo, tomando como
referencia el plan más completo, **Power AI**, en funciones y en diseño. El uso es privado
y no se publica.

## Fuentes y qué cubren

| Fuente | Qué aporta | Límite |
|---|---|---|
| Nota 85 del vault y `extraccion_por_video.md` (rama `claude/techain-trading-bots-97a7b8`, solo lectura) | Los 115 vídeos largos y 188 shorts resumidos, módulo a módulo | Es un resumen: lo que el vídeo no enseña, no está |
| Nota 87 (resultados de 10 reglas de Techain) | 0 de 10 reglas aguantan con nuestros datos | Prueba sus reglas, no su software |
| `techain.ai`, leída el 2026-10-28 | Lista oficial de módulos y de planes; captura del EA Studio | Es la página comercial |
| Fotogramas de 7 vídeos en `D:\Cerebro\Claude\media\techain` (iVe3EdPLa9s, cPWm-xFakGY, mOibRdNtSso, 1x78Xf0w4Cw, 5jGECSy136E, oVt83-odF3g, xmiy3vkr5m4) | Pantallas reales: lienzo, Validation Suite, Auto-Pro, Quant Lab, Correlation Lab, Análisis cuantitativo, Backtest Runner | Se ven las pantallas, no las fórmulas |

Las capturas de referencia están en `docs/referencia/stratos/`.

**Lo que no he visto.** La aplicación por dentro (`app.techain.ai`) está tras un registro.
No he creado cuentas. Si Adrián tiene acceso o se registra en una prueba, las capturas de
cada pantalla y de cada menú de nodos cerrarían los huecos de este documento.

## El plan Power AI

| Plan | Precio | Qué incluye (según su web y su anuncio) |
|---|---|---|
| Pro | 29 $/mes | Lienzo, Backtest Runner, Validation Suite; 20 EAs al mes; compilación MT4/MT5 |
| Elite | 79 $/mes | Lo de Pro, más: Copilot, Quant Lab, Auto-Pro, análisis con Vision Lab, Indicator Studio, Challenge Architect, Correlation Lab; 60 EAs y 60 asistencias de IA; 44 mercados en M1, M15 y H1 |
| **Power AI** | 199 $/mes | Lo de Elite, más: **"producción + IA intensiva + Vision Lab que diseña el EA sobre el futuro proyectado"**; 200 EAs y 600 asistencias de IA; **los 544 mercados en todos los timeframes**; soporte prioritario |

Forja es de uso personal, así que no tiene planes ni créditos: **todo está siempre
desbloqueado**, y eso equivale al Power AI sin límites.

## Módulo a módulo

Leyenda: ✅ ya está en la spec · 🟡 parcial · ❌ falta · ⚠️ distinto a propósito.

### 1. Diseño de bots (EA Studio)

| StratOS | Forja (spec) | Estado | Qué falta |
|---|---|---|---|
| Lienzo de nodos por niveles: dato → lógica → combinador → riesgo → acción; 246 bloques para EA y 140+ para indicadores | §5 y §6: grafo JSON y lienzo React Flow | 🟡 | El catálogo de la spec tiene unos 120 nodos. Faltan las categorías **IA**, **Escáneres**, **Alertas** y **Strategy Boost**, y los nodos HFT, market profile y Bill Williams |
| Barra lateral: Base Flows, EA Flows (1/20), buscador, categorías de nodos | §6 (paleta con buscador) | 🟡 | "Base Flows" (plantillas de flujo) y "EA Flows" (bots del proyecto) como secciones fijas |
| Barra superior: HEALTH %, RISK %, REGIME, STYLE; Unsaved; conmutador MQL4/MQL5; Compile; historial | §6 (validación en vivo) | ❌ | Indicadores de salud y riesgo del grafo, régimen actual y estilo deducido, siempre visibles |
| Tarjeta de la orden (SELL MARKET): stop, objetivo, lote, máximo de posiciones, magic, spread máximo y margen; con la marca **WIRE** frente a **NODE** (el valor llega por cable o es parámetro del nodo) | §5 | 🟡 | La distinción entre parámetro fijo y valor conectado por cable, y la tarjeta resumen de la orden |
| **Flow Heatmap**: cables "fluyendo" frente a "bloqueados" | — | ❌ | Mapa de calor de cuánto pasa la señal por cada cable sobre el histórico |
| **Diagnóstico de estrategia**: cuánto se cumple cada condición y cuál lo bloquea todo | — | ❌ | Va junto al Flow Heatmap |
| Avisos en el editor: falta el stop, bloques sin conectar, backtest sobreoptimizado | §6 (validación en vivo) | ✅ | Las reglas G01-G11 ya cubren las dos primeras |
| Lienzo que se ordena solo | — | ❌ | Autodisposición del grafo |
| Wizard de 3 preguntas | §6 (asistente de inicio) | ✅ | — |
| **Bot Legendario**: estilo, mercado, tipo, timeframe y riesgo; la IA **investiga en internet** qué funciona y monta el bot | §6 (asistente) | 🟡 | La búsqueda en internet y el informe de lo encontrado |
| Chat Ingeniero: diseño por conversación, con informe en PDF | §6 (Copilot) | 🟡 | El informe en PDF |
| Copilot dentro del editor: sugiere, detecta errores, añade y conecta bloques, todo reversible | §6 | ✅ | — |
| Blueprint guiado (6 pasos) y avanzado (9 pasos: frontera operativa, largo y corto independientes, **exclusiones** en 4 familias, salida por tiempo, tamaño con Kelly o Ryan Jones, test de 16 preguntas) | — | ❌ | Diseñador por formulario, alternativo al lienzo |
| Biblioteca de más de 3.000 bots, filtrable por régimen y Hurst; con aviso de que "no son máquinas de imprimir dinero" | §6 (5 plantillas) | 🟡 | El volumen se construye con el uso. Faltan los filtros por régimen y Hurst y la **huella del bot** |
| **Huella del bot**: perfil, Hurst, compatibilidad con mercado y timeframe | — | ❌ | — |
| Importar EA (Junker): `.mq4`/`.mq5` → nodos | §11 | ✅ | — |
| Generador MQL propio, determinista y sin IA ("si no está en el lienzo, no está en tu bot") | §11 y principio 7 | ✅ | Coincide exactamente con nuestra regla |
| Compilación `.ex4`/`.ex5` | §11 | ✅ | Forja entrega además el `.mq5` |
| Valor estimado del bot por líneas de código | — | ❌ | Detalle menor |
| Nodos de **gestión de operaciones manuales** (el bot lleva el stop, el objetivo, el trailing y el breakeven de lo que abres tú) | — | ❌ | — |

### 2. Nodos de IA (lo que más distingue al Power AI)

| StratOS | Forja | Estado | Propuesta |
|---|---|---|---|
| Detector de régimen IA (7 o 10 estados) y Smart Router que enruta a una estrategia por régimen | §10 (5 estados) y §12 (multi-régimen) | 🟡 | Clasificador de 7 estados y Smart Router como nodos del catálogo |
| Random Forest Classifier, puerta de confianza (≥ 60-70 %), filtro perceptrón, LSTM, enjambre de 5 modelos votando | — | ❌ | Se añaden como nodos, **entrenados solo en walk-forward** y congelados al exportar. Un bosque o un perceptrón se traducen a MQL como árboles o pesos fijos. El LSTM, como opción solo para MT5 (ONNX) |
| Agente Q-learning: 100 estados × 4 acciones, recompensa asimétrica, experience replay, autopausa | §10: "fuera de v1, solo como gestor de tamaño" | ⚠️ | Se añade como nodo, con la **política entrenada fuera de línea y congelada**. Nunca aprende con dinero real: esa regla de la spec se mantiene |
| Self-Healer: vigila acierto, PF, DD y racha; reduce el lote, ajusta stops, **reoptimiza en vivo**, desactiva la condición que más pierde y entra en "coma" (sigue en papel) | §10 (Guardian) | ⚠️ | Se copia todo **menos la reoptimización en vivo**, que es sobreajuste continuo. Recortar el riesgo, pausar, la "coma" en papel y volver se validan en el backtest |
| Guardián de anomalías: z-score de volatilidad > 3, spread, gaps, datos congelados | §10 (Guardian) | 🟡 | Faltan los criterios concretos |
| Nodo escáner: backtest simultáneo de 8 familias sobre las últimas 1.500 barras, 14 métricas, marca "best" o "avoid" y aviso al cambiar de régimen | — | ❌ | Como módulo de investigación. Cada escaneo cuenta en el registro de pruebas |
| Kelly por régimen y "modo recuperación" (lote a la mitad en drawdown) | §5 (Kelly fraccional con tope) | 🟡 | El modo recuperación y el Kelly por régimen como nodos de riesgo |

### 3. Probar y optimizar

| StratOS | Forja | Estado | Qué falta |
|---|---|---|---|
| Backtest Runner: unas 11.000 velas/s en el navegador; curva de capital y drawdown; peor racha, mejores horas, más de 30 métricas | §7 (meta: 60.000 barras en < 0,2 s) | ✅ | La meta de Forja es unas 30 veces más rápida |
| Pestañas del Runner: Resumen, Curva de equity, Regímenes, Operaciones, Análisis, **Riesgo**, Montecarlo | §7 | 🟡 | Hay que fijar esa misma estructura de pestañas |
| Métricas de riesgo de la cola: exceso de curtosis, asimetría, **VaR 95 %, CVaR 95 %**, PSR, DSR, Edge (ΣMFE/ΣMAE), eficiencia del MFE | §7 y §9 | 🟡 | VaR y CVaR no están en §7. El resto, sí |
| Por régimen y MAE/MFE para fijar stop y objetivo con datos | §7 | ✅ | — |
| **Optimización Auto-Pro**: barrido grueso y luego fino, hasta unas 9.000 combinaciones en local, 5 escenarios, puntuación que penaliza DD y pocas operaciones, tabla de **parámetros a optimizar y exclusiones**, Top 5 con su curva y "verificar reproducibilidad" | §8 (rejilla, Sobol, genética, Optuna, meseta, Top 5 diverso) | 🟡 | El barrido grueso → fino, la tabla de exclusiones (días, horas, lados) y el botón de reproducibilidad. Las exclusiones cuentan en el registro de pruebas |
| **Diseñador Auto-Pro**: clasifica el histórico en 7 regímenes, elige una estrategia del catálogo por régimen, la optimiza con hasta 16 procesos, exige PF ≥ 1,1 y DD ≤ 30 % y las une con el Smart Router | §12 (multi-régimen, fase 7) | 🟡 | El flujo automático completo. El PF ≥ 1,1 es poco: se pasa por la suite |
| **Vision Lab**: proyección a 365 días con bandas y "fiabilidad" (hasta "92 %"); en Power AI, **diseña el EA sobre el futuro proyectado** | §16: fuera de alcance | ⚠️ | Ver la decisión D1 |

### 4. Validar

| StratOS | Forja | Estado | Qué falta |
|---|---|---|---|
| Validation Suite: embudo de 6 filtros, sensibilidad ±5 %, Montecarlo de 1.000 reordenaciones, veredicto robusto, moderado o frágil | §9 (10 capas) | ✅ | Forja exige más: ±20 % (ADR-0004), control de beta, DSR, PBO y holdout |
| Lotes: **127 estrategias × 20 activos en paralelo** ("workers paralelos", "cientos de backtests en < 1 min en local") | §8 (paralelismo local) | 🟡 | La validación en lote de muchas estrategias a la vez |
| Pantalla: anillos (supervivencia, probabilidad de beneficio, Sharpe OOS, variantes válidas, robustez), embudo con cuántas entran y salen, perfil de supervivientes, **supervivencia por activo**, robustez de parámetros con su sello FRÁGIL, dispersión IS frente a OOS | §9 (reporte) | 🟡 | El diseño de la pantalla. El contenido ya está en §9 |
| 5 checks antes de ir a real y escalera de 7 fases (idear → criba PF > 1,3 → datos ciegos y Montecarlo → demo → incubación → 10 % del capital → 100 %) | §2.10 (escalera) | ✅ | — |
| Stress de Montecarlo con ruina al 50 % y P95 del DD / DD histórico < 2 | §9 | ✅ | — |

### 5. Indicadores (Indicator Studio)

| StratOS | Forja | Estado | Qué falta |
|---|---|---|---|
| Lienzo de indicadores: series, cálculos, señales, render; dibuja stop y objetivo por ATR; salidas de aviso, señal y continuación | §10 | 🟡 | Los tres tipos de salida y el dibujo de stop y objetivo |
| **Quant Lab**, con 5 pestañas: Contexto, Señales, Radar (tasa base), Proyección y Edge Score; veredicto real, fina, frágil o sobreajustada | §10 (6 mediciones) | ✅ | Hay que fijar las mismas pestañas |
| Ingeniería inversa (arrastrar la flecha) | §6 | ✅ | Forja la deja, pero cada búsqueda cuenta en el registro |
| Fusión (puntúa de 0 a 100 y penaliza la redundancia) frente a combinar | §10 | ✅ | — |
| Chat del Studio, biblioteca de indicadores, "Recrear como EA", uso dentro de un EA, compilar | §10 | ✅ | — |
| Indicadores "reconstruidos": Order Blocks con mitigación de 3 estados, Market Cipher, TDI, WaveTrend, TTM Squeeze, Supertrend con triple filtro, dashboard multitemporal; "Pattern Scalp" (probabilidad bayesiana, Markov, patrones por Pearson, "velas del futuro") | §5 (catálogo) | 🟡 | Faltan esos indicadores concretos en el catálogo |
| Replay con panel de órdenes manuales (comprar, vender, historial) | §12 | ✅ | — |

### 6. Mercado y regímenes

| StratOS | Forja | Estado | Qué falta |
|---|---|---|---|
| **Análisis cuantitativo de mercado** ("radiografía"), con 14 secciones: resumen ejecutivo, distribución, día de la semana, calendario, entrada y sesiones, gaps, rachas, momentum frente a reversión, volatilidad y rangos, estructura de velas, señales técnicas, divergencias RSI, regímenes, cruce de estadísticas; ranking de patrones e "ineficiencias" con su significación | — | ❌ | Es un módulo entero que la spec no tiene. Necesita corrección por comparaciones múltiples (Benjamini-Hochberg), como el propio Techain enseña |
| **Analizador de regímenes**: reparto del tiempo por estado (tendencial tranquilo o volátil, reversivo tranquilo o volátil, paseo aleatorio), Hurst y entropía por estado, duración y "fatiga", **matriz de transición** y probabilidad de cambio | §10 (clasificador de 5 estados) | 🟡 | La pantalla de análisis, la matriz de transición, Hurst y entropía. Los estados de StratOS se definen por Hurst; los de la spec, por ADX y ATR |
| 544 mercados (66 de forex, 30 materias primas, unos 100 cripto, 11 índices, más de 100 acciones de EE. UU. y acciones europeas), de M1 a D1; también CSV propio | §4 | 🟡 | La spec tiene las fuentes (Dukascopy, Binance, MT5, CSV). Falta el **catálogo amplio ya descargado**. Dukascopy cubre forex, metales, índices y CFD de acciones; Binance cubre cripto |
| Clima del día: un semáforo de qué bots encender | §12 (semáforo) | ✅ | — |

### 7. Cartera, fondeo y operación

| StratOS | Forja | Estado | Qué falta |
|---|---|---|---|
| **Correlation Lab**, con 8 pestañas: Resumen, Equity conjunta, Correlaciones (Pearson, Spearman y su diferencia), Descorrelación, Perfiles (estructural frente a empírico), Aportación, Riesgo, Operaciones; bots en drawdown a la vez, peores episodios conjuntos, frontera | §12 (Portafolio) | 🟡 | Las pestañas, los episodios conjuntos y el perfil estructural frente al empírico |
| **Challenge Architect**: fases (challenge, verificación, cuenta fondeada), colchón, protección, probabilidad de pasar | §12 (Prop firm) | ✅ | — |
| Generador de bots para fondeo por bróker | §12 | ✅ | — |
| GenomeLab: variantes α/β/γ de un bot | §12 | ✅ | Ver D5 |
| Supervisor de cartera: reparto 40 % tendencia / 40 % reversión / 20 % híbridos, que enciende y apaga bots | §12 (multi-régimen y semáforo) | 🟡 | El supervisor de cartera como pieza explícita |
| Gestión de la cartera: contrato de DD en el P95 del Montecarlo, semáforo, kill switch en escalones de 8, 12, 15 y 20 %, watchdog de operaciones esperadas frente a observadas | §12 (monitor de deriva) | 🟡 | Los escalones del kill switch y el watchdog |

### 8. Experiencia y diseño visual

| StratOS | Forja | Estado | Qué falta |
|---|---|---|---|
| Tema oscuro, casi negro (fondo de unos #1E1E1E y paneles de unos #252526), acento **verde lima** (#C4FF1B) y morado y azul de marca (#7834CE, #1578F7), tipografía tipo SF Pro | §13 (tema claro y oscuro) | ❌ | Un sistema de diseño propio con esa misma línea |
| Nodos como tarjetas redondeadas con icono grande, botones (i) y (×), puertos de colores; cables curvos de colores (verde y ámbar); marca de agua del logo en el lienzo | §6 (puertos con color por tipo) | 🟡 | El estilo concreto de nodos y cables |
| Gamificación: "Level 5 ★★★★★ Master" | — | ❌ | Opcional |
| Academia en la aplicación y comunidad (Skool) | — | ❌ | No aplica a uso privado; opcional como "guía" |
| Interfaz en español y en inglés | §13 (español) | 🟡 | El inglés es opcional |
| Asistente de la web ("StratOS Assistant") | — | — | No aplica |

## Lo que Forja ya hace mejor que StratOS y conviene no perder

Son las reglas que el propio Techain predica y luego se salta en sus demostraciones
(nota 85). Sin ellas, Forja sería una copia con los mismos agujeros:
- el registro de todas las pruebas, con DSR y PBO corregidos por la N;
- el holdout de un solo uso contado por activo;
- el **control de beta**: el SuperTrend "del 75 %" en oro era la tasa base;
- la sensibilidad a ±20 % en vez de ±5 %;
- 300 operaciones para dar una estrategia por Robusta;
- la paridad comprobada en el Strategy Tester;
- la entrega del `.mq5`.

Ninguna cambia cómo se ve la aplicación: son capas de la Validation Suite y del Quant Lab.

## Decisiones para Adrián

Para cada una doy mi recomendación; la decisión es tuya. Las aprobadas se convierten en
ADR y se incorporan a `docs/spec.md`.

**D1. Vision Lab.**
- *Opción A: igual que StratOS.* Proyección a 365 días con "fiabilidad" y un EA diseñado
  sobre el futuro proyectado. El problema es que es circular: el futuro lo genera un
  modelo ajustado al mismo histórico, y el "92 %" mide el error de precio, no el acierto
  de dirección.
- *Opción B (recomendada): la misma pantalla y el mismo flujo, renombrados como escenarios
  de estrés.* Caminos simulados con bootstrap por bloques o GARCH, con sus bandas. El EA
  se puede probar sobre esos caminos como prueba de estrés adicional. Pero **nunca cuenta
  como validación**, y no se muestra ningún "% de precisión".

  Se ve y se usa igual que en StratOS, sin la promesa. Choca con la regla de "Forja nunca
  promete rentabilidad" solo si se presenta como predicción.

**D2. Nodos de IA** (Random Forest, perceptrón, LSTM, enjambre, Q-learning). Mi
recomendación es incluirlos todos, entrenados en walk-forward, congelados al exportar y
pasados por la suite como cualquier otro nodo. El Q-learning **no aprende en vivo**.

**D3. Self-Healer.** Recomiendo incluirlo con todo menos la reoptimización en vivo: recorta
el riesgo, pausa, pasa a "coma" en papel y vuelve.

**D4. Módulos que faltan.** Recomiendo añadirlos a la spec:
- Análisis cuantitativo de mercado;
- Analizador de regímenes con matriz de transición, Hurst y entropía;
- Flow Heatmap y diagnóstico de estrategia;
- Blueprint guiado y avanzado;
- huella del bot;
- escáner de 8 familias;
- validación en lote;
- tabla de exclusiones y barrido grueso → fino en Auto-Pro;
- VaR y CVaR;
- gestión de operaciones manuales;
- indicadores reconstruidos;
- Smart Router;
- supervisor de cartera;
- barra superior de salud, riesgo, régimen y estilo.

**D5. GenomeLab "para que las prop firms no detecten la misma estrategia".** Esa finalidad
es engañar a la firma y suele violar sus condiciones. Recomiendo quedarse con GenomeLab
como herramienta de investigación (variantes que cuentan en la N) y dejar fuera la
función de camuflaje.

**D6. Diseño visual.** Recomiendo replicar la línea (oscuro, lima, nodos-tarjeta, barra de
estado, Flow Heatmap) con un sistema de diseño propio, sin usar sus logos ni su marca.

**D7. Bot Legendario con búsqueda en internet.** Recomiendo incluirlo. Lo que traiga de
internet entra como idea, y cada idea probada cuenta en el registro.

**D8. Datos.** Hay que decidir si se quiere el catálogo amplio de StratOS (unos 500
mercados) o solo los prioritarios del ADR-0008 (oro, índices y forex mayores) para la
fase 1. Recomiendo los prioritarios en la fase 1 y el catálogo amplio como tarea de datos
en paralelo a la fase 2: un catálogo grande sin motor no sirve de nada.

## Impacto en las fases (si se aprueba todo)

| Fase | Se añade |
|---|---|
| 1 | VaR y CVaR; pestañas del Runner; exclusiones en el registro; nodos de gestión de operaciones manuales en el catálogo |
| 2 | Barrido grueso → fino y tabla de exclusiones en Auto-Pro; validación en lote; pantalla de supervivencia por activo (datos); Vision Lab como estrés (D1-B) |
| 3 | Exportación a MQL de los nodos de IA congelados (árboles, pesos, tabla Q) |
| 4 | Sistema de diseño; barra de salud, riesgo, régimen y estilo; Flow Heatmap y diagnóstico; Blueprint; biblioteca con huella; Bot Legendario |
| 5 | Analizador de regímenes (7 estados, transición, Hurst, entropía); Análisis cuantitativo de mercado; escáner; nodos de IA; Self-Healer; Smart Router; indicadores reconstruidos |
| 6 | Correlation Lab completo; supervisor de cartera; kill switch en escalones; watchdog |
