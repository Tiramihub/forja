# ADR-0019 — Módulos de StratOS que faltaban en la especificación

Fecha: 2026-10-28 · Estado: aceptada (D4 de `docs/contraste-stratos.md`)

**Contexto.** El contraste con el plan Power AI de StratOS encontró módulos y funciones que
la especificación no tenía. Detalle y capturas en `docs/contraste-stratos.md` y
`docs/referencia/stratos/`.

**Decisión.** Se añaden a la especificación:

| Módulo o función | Qué hace | Fase |
|---|---|---|
| Análisis cuantitativo de mercado | "Radiografía" de un activo en 14 secciones: resumen ejecutivo, distribución, día de la semana, calendario, entrada y sesiones, gaps, rachas, momentum frente a reversión, volatilidad y rangos, estructura de velas, señales técnicas, divergencias RSI, regímenes y cruce de estadísticas. Tiene un ranking de patrones e ineficiencias **con corrección de Benjamini-Hochberg** y estabilidad en tercios del histórico. Cada patrón mirado cuenta en el registro | 5 |
| Analizador de regímenes | Clasificador de **7 estados**: tendencia alcista y bajista, rango tranquilo y volátil, choque, más tendencial o reversivo según Hurst, y paseo aleatorio. Muestra el reparto del tiempo, Hurst y entropía por estado, duración y "fatiga", **matriz de transición** y probabilidad de cambio | 5 |
| Flow Heatmap y diagnóstico de estrategia | Cuánto se cumple cada condición del grafo sobre el histórico, qué cable está "bloqueado" y qué condición lo frena todo | 4 |
| Blueprint guiado (6 pasos) y avanzado (9 pasos) | Diseño por formulario: identidad, frontera operativa, largo y corto independientes, exclusiones en 4 familias, salida por tiempo, tamaño y test de 16 preguntas. El resultado es un grafo | 4 |
| Huella del bot | Perfil, Hurst, compatibilidad con mercado y timeframe. La biblioteca se filtra por régimen y por Hurst | 4 |
| Escáner de familias | Backtest simultáneo de 8 familias sobre las últimas N barras, con 14 métricas, marca "best" o "avoid" y aviso al cambiar de régimen. Cada escaneo cuenta en el registro | 5 |
| Validación en lote | Muchas estrategias por muchos activos en paralelo, con la misma suite | 2 |
| Auto-Pro: barrido grueso → fino y tabla de exclusiones | Primero una rejilla gruesa y luego otra fina alrededor de las mesetas. Las exclusiones (días, horas, lados) son parámetros del grafo y cuentan como pruebas. Hay un botón de "verificar reproducibilidad" | 2 |
| VaR y CVaR al 95 % | En las métricas de riesgo del Runner | 1 |
| Pestañas del Backtest Runner | Resumen, curva de equity, regímenes, operaciones, análisis, riesgo y Montecarlo | 1 (datos) y 4 (pantalla) |
| Gestión de operaciones manuales | Nodos que llevan el stop, el objetivo, el trailing y el breakeven de las operaciones abiertas a mano | 3 |
| Indicadores reconstruidos | Order Blocks con mitigación de 3 estados, Market Cipher, TDI, WaveTrend, TTM Squeeze, Supertrend con triple filtro, dashboard multitemporal y Pattern Scalp. Este último es un modelo bayesiano, de Markov y de patrones; sus "velas futuras" se dibujan como proyección y se miden en el Quant Lab | 5 |
| Smart Router | Ver ADR-0017 | 5 |
| Supervisor de cartera | Reparto por estilo (por defecto, 40 % tendencia, 40 % reversión y 20 % híbridos), que enciende y apaga bots según el régimen | 6 |
| Kill switch en escalones y watchdog | DD del 8, 12, 15 y 20 %, con una acción en cada escalón. El watchdog compara las operaciones esperadas con las observadas | 6 |
| Correlation Lab completo | Pestañas: resumen, equity conjunta, correlaciones (Pearson, Spearman y su diferencia), descorrelación, perfiles estructural y empírico, aportación al riesgo, riesgo y operaciones. Muestra los bots en drawdown a la vez y los peores episodios conjuntos | 6 |
| Barra de estado del editor | Salud del grafo, riesgo, régimen actual y estilo deducido, siempre visibles | 4 |

**Consecuencias.**
- La spec se actualiza en §5, §6, §7, §8, §9, §10, §12 y §15.
- El clasificador de 5 estados de §10 pasa a 7.
