# Registro de decisiones (ADR)

Cada decisión que cambia o concreta la especificación va en un fichero
`NNNN-titulo.md` con fecha, estado, contexto, decisión y consecuencias. Las decisiones no
se borran: si una se revoca, se escribe otra que la sustituye y se marca la vieja como
"sustituida por ADR-NNNN".

| ADR | Decisión |
|---|---|
| [0001](0001-repositorio.md) | Repositorio propio en `D:\forja` |
| [0002](0002-python.md) | Python 3.14 en un entorno uv |
| [0003](0003-holdout-por-activo.md) | El holdout se cuenta por activo, no solo por estrategia |
| [0004](0004-sensibilidad.md) | Sensibilidad exigida a ±20 % para Robusto |
| [0005](0005-control-de-beta.md) | Control de beta obligatorio |
| [0006](0006-tamano-de-muestra.md) | Al menos 300 operaciones para Robusto |
| [0007](0007-pbo.md) | El PBO solo cuando hay al menos 16 variantes |
| [0008](0008-datos-fase-1.md) | Datos de la fase 1: Dukascopy existente; oro, índices y forex |
| [0009](0009-maquina-windows.md) | El PC de Adrián es la máquina Windows |
| [0010](0010-alcance-usuario-e-ia.md) | Uso personal; proveedor de IA diferido a la fase 6 |
| [0011](0011-motores-de-referencia.md) | Los motores del vault como referencia y oráculo |
| [0012](0012-determinismo-multiplataforma.md) | Determinismo bit a bit en la misma plataforma |
| [0013](0013-grafo-ordenes-y-tipos.md) | Grafo v1: puerto ORDEN, referencias con puerto y PRECIO como subtipo de SERIE |
| [0014](0014-barras-ask.md) | Barras ask opcionales en el formato canónico |
| [0015](0015-conteo-de-pruebas-y-holdout.md) | Qué suma a N, holdout en tiempo de calendario e identidad de una prueba |
| [0016](0016-vision-lab-como-estres.md) | Vision Lab como escenarios de estrés, nunca como validación |
| [0017](0017-nodos-de-ia.md) | Nodos de IA entrenados en walk-forward y congelados al exportar |
| [0018](0018-self-healer-y-guardian.md) | Self-Healer sin reoptimización en vivo y guardián de anomalías |
| [0019](0019-modulos-de-stratos.md) | Módulos de StratOS que faltaban en la especificación |
| [0020](0020-genomelab-sin-camuflaje.md) | GenomeLab como investigación, sin camuflaje ante las prop firms |
| [0021](0021-diseno-visual.md) | Diseño visual en la línea de StratOS, con sistema de diseño propio |
| [0022](0022-bot-legendario.md) | Bot Legendario con búsqueda en internet |
| [0023](0023-catalogo-de-mercados.md) | Catálogo amplio de mercados, en paralelo a la fase 2 |
| [0024](0024-parametros-de-opcion-optimizables.md) | Parámetros de opción optimizables (grafo 1.1) |
| [0025](0025-calibracion-montecarlo-y-holdout.md) | Umbral del Monte Carlo a 2,0 y criterio del holdout |
| [0026](0026-meseta-en-el-borde-del-rango.md) | Los vecinos fuera del rango cuentan como malos en la meseta |
| [0027](0027-familia-holdout-y-techo-robusto.md) | Familia sin valores, holdout único con veto y techo de Robusto |
| [0028](0028-serie-de-conversion-en-la-suite.md) | La serie de conversión de divisa viaja con el contexto de la suite |
| [0029](0029-sar-como-en-el-tester.md) | El SAR del motor es el que ve un EA en el tester |
| [0030](0030-paridad-como-el-tester.md) | La paridad compara con el motor en modo tester; el backtest no cambia |
| [0031](0031-neto-sobre-dinero-movido.md) | La diferencia de neto también se mide sobre el dinero movido |
| [0032](0032-huecos-en-las-series.md) | Un hueco en una serie no apaga el indicador |
| [0033](0033-slippage-en-las-salidas.md) | El slippage también se cobra al salir |
| [0034](0034-slippage-en-fraccion-del-spread.md) | El slippage por defecto es una fracción del spread de la barra |
| [0035](0035-cola-local-de-trabajos.md) | En la fase 4 la cola de trabajos es local, sin Redis |
| [0036](0036-vista-previa-sin-resultados.md) | La vista previa y el Flow Heatmap no cuentan en la N porque no dan resultados |
| [0037](0037-holdout-invisible-en-la-interfaz.md) | Ninguna pantalla dibuja precios del holdout |
| [0038](0038-supertrend-con-memoria-finita.md) | El Supertrend de Forja tiene memoria finita |
| [0039](0039-lienzo-en-el-grafo.md) | Los grupos y las notas del lienzo van en el grafo, como vista |
| [0040](0040-referencias-de-paridad-crecen.md) | Las estrategias de referencia de la paridad pasan a ser al menos 20 |
| [0041](0041-trabajo-en-local.md) | Forja se trabaja en local; GitHub es solo una copia privada |
| [0042](0042-buscar-ventajas.md) | El foco de Forja es encontrar las mejores ventajas |
| [0043](0043-modelo-congelado-en-el-grafo.md) | El modelo congelado de un nodo de IA va en el grafo |
| [0044](0044-self-healer.md) | Cómo mide y actúa el Self-Healer |
| [0045](0045-enjambre-router-puerta.md) | El enjambre, el Smart Router y la puerta de confianza |
| [0046](0046-qlearning.md) | El agente de Q-learning, tabular y con memoria finita |
| [0047](0047-lstm-onnx.md) | El LSTM, entrenado con PyTorch en CPU y exportado a ONNX |
| [0048](0048-supervisor-sin-ea-aparte.md) | El supervisor de cartera, en cada EA y con el kill switch compartido |
| [0049](0049-copiloto-claude-code-y-ollama.md) | El Copilot usa Claude Code (sin clave de API) y Ollama solo de reserva |
| [0050](0050-hmm-propio-con-memoria-finita.md) | El clasificador HMM, propio y con memoria finita |
| [0051](0051-genomelab-familia-madre.md) | GenomeLab cuenta en la familia de la base y sus ganadores la heredan |
| [0052](0052-operacion-en-local-y-redis-sin-rq.md) | La operación de la fase 7b: papel en el PC, interruptor por fichero y Redis sin RQ |
| [0053](0053-fase-8-noticias-y-pattern-scalp.md) | La fase 8: calendario de noticias y Pattern Scalp |
| [0054](0054-fase-9-del-hallazgo-a-la-estrategia.md) | La fase 9: del hallazgo a la estrategia |
| [0055](0055-control-de-beta-en-reglas-de-calendario.md) | El control de beta y la sensibilidad en las reglas de calendario |
| [0056](0056-fase-10-opciones-binarias.md) | La fase 10: opciones binarias, medidas sobre el precio medio |
| [0057](0057-fase-11-de-la-medida-al-broker.md) | La fase 11: de la medida al bróker (cotización, seguimiento y bróker) |
| [0058](0058-fase-12-de-la-ventaja-a-la-cuenta-fondeada.md) | La fase 12: de la ventaja a la cuenta fondeada |
| [0059](0059-fase-13-hipotesis-registradas-para-el-challenge.md) | La fase 13: hipótesis registradas de antemano para el challenge |
| [0060](0060-fase-14-medida-valida.md) | La fase 14: medida válida (lotes exactos en la validación, descartes a la vista, ventaja y operabilidad) |
| [0061](0061-fase-15-banco-de-reglas-y-campana-binaria.md) | La fase 15: banco de reglas y campaña binaria (contrato binario versión 4) |
| [0062](0062-objetivo-1m-de-capital-fondeado.md) | El objetivo 1 M de capital fondeado y las fases 16 a 19 |
| [0063](0063-cartera-como-una-cuenta.md) | La cartera de reglas como una sola cuenta |
| [0064](0064-comision-en-divisa-de-la-cuenta.md) | La comisión por lote se expresa en la divisa de la cuenta |
| [0065](0065-segunda-campana-spot-d1.md) | Segunda campaña spot en D1 con 7 hipótesis; referencia de signo al azar; la escalera pasa a la fase 19 |
| [0066](0066-objetivo-replanteado-tokio-y-sesiones.md) | El objetivo replanteado (primero una ventaja verificada); fase 19: ejecución real de las binarias, examen de Tokio y fixing de Londres |
| [0067](0067-campana-cripto-d1.md) | La fase 20: campaña de tendencia en criptomonedas en D1, con paso 0; la escalera pasa a la 21 |
| [0068](0068-papel-de-cartera-spot.md) | Papel hacia delante de una cartera spot (cripto), veredicto en las semanas 52 y 104 |
| [0069](0069-fase-21-redes.md) | La fase 21: lo que prometen las redes, medido con la vara de Forja |
| [0070](0070-fase-22-stop-y-objetivo-en-nivel.md) | La fase 22: stop y objetivo en un precio y beneficio/riesgo mínimo, para medir la CRT del oro; cierra la fase 21 y cambia su convención 1 |
| [0071](0071-fase-23-bots-abiertos.md) | La fase 23: medir las estrategias de los bots de código abierto; la escalera pasa a la 24 |
| [0072](0072-fase-23b-salidas-estructuradas.md) | Fase 23, parte B: las salidas de los autores (ROI escalonado, trailing en %, salida solo con beneficio) y el esquema de fichas 2; cambia ADR-0071 |
| [0073](0073-dos-veredictos-dinero-propio-y-fondeo.md) | Dos veredictos por estrategia: dinero propio (con el veto de beta) y fondeo (frente a la exposición ciega bajo las reglas del reto); propuesta |
