# ADR-0046: el agente de Q-learning, tabular y con memoria finita

**Fecha:** 2026-11-10. **Estado:** aceptada (concreta ADR-0017; plan de la fase 5, §5).

**Contexto.** ADR-0017 pide un agente de Q-learning con estados discretizados y las acciones
esperar, comprar, vender y cerrar, entrenado fuera de línea y congelado, que en vivo no aprende.
Su posición depende de todas sus decisiones anteriores: sin un límite, el EA tendría que repetir
la historia entera para saber dónde está, como pasaba con el Supertrend (ADR-0038).

**Decisión.**
- **Estado:** cada rasgo (`x1` a `x3`) en «tramos» tramos, con los cuantiles del entrenamiento, y la
  posición del agente (plano, largo o corto). Un rasgo sin valor deja al agente esperando.
- **Acciones:** esperar (sigue igual), comprar (largo), vender (corto) y cerrar (plano).
- **Recompensa** de un paso: la posición por el retorno logarítmico del cierre (en %), menos
  «coste_pct» por cada cambio de posición.
- **Entrenamiento:** Q-learning tabular, «episodios» pasadas sobre las barras de entrenamiento,
  empezando plano, con exploración épsilon-greedy de semilla registrada. Walk-forward como el resto
  de los nodos de IA (cada «reentreno» barras, con las «ventana» anteriores) y congelado en el
  grafo (ADR-0043): la tabla Q y los cortes de los tramos.
- **Memoria finita:** en cada barra, el agente congelado arranca plano «memoria» barras antes y
  decide con su política (la acción de mayor Q; en empate, la primera). Así el motor y el EA llegan
  a la misma posición con las mismas barras.
- **Salidas:** la posición (−1, 0, 1) y tres señales: entra largo, entra corto y cierra.
- En vivo no aprende (ADR-0017): el EA lleva la tabla congelada.

**Consecuencias.**
- Con coste por cambio y estados ruidosos, el agente puede aprender a quedarse plano: es una
  respuesta válida («sin ventaja»). La referencia 39 entrena sin coste para que opere y la paridad
  tenga qué comparar; sus costes de ejecución siguen activos en el backtest.
- Las señales se conectan a órdenes y a la salida por señal contraria como las de
cualquier otro nodo, y pasan por la suite de validación.
- Familia de golden `ia_qlearning` sin divergencias y referencia 39 con paridad real.
