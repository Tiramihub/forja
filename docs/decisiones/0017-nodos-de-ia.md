# ADR-0017 — Nodos de IA entrenados en walk-forward y congelados al exportar

Fecha: 2026-10-28 · Estado: aceptada (D2 de `docs/contraste-stratos.md`)

**Contexto.** Lo que más distingue al plan Power AI de StratOS son sus bloques de IA dentro
del bot:
- detector de régimen y Smart Router;
- Random Forest con puerta de confianza;
- filtro perceptrón;
- LSTM;
- un enjambre de 5 modelos que votan;
- un agente de Q-learning.

La especificación no los tenía. Además, limitaba el aprendizaje por refuerzo a un gestor de
tamaño, siempre fuera de v1 (§10).

**Decisión.**
- **Nuevos nodos.** Se añaden al catálogo, en la categoría **IA**:
  - `ia.random_forest`, un clasificador con sus rasgos de entrada como puertos;
  - `ia.puerta_confianza`;
  - `ia.perceptron`;
  - `ia.lstm`;
  - `ia.enjambre` (votación de varios modelos);
  - `ia.qlearning` (estados discretizados, acciones esperar, comprar, vender y cerrar, con
    recompensa configurable);
  - `ia.smart_router` (enruta a una sub-estrategia por régimen).
- **Entrenamiento.** Se entrenan **solo en walk-forward**: en cada ventana con sus datos de
  entrenamiento, y se evalúan en la ventana siguiente. Usan la semilla registrada. Cada
  entrenamiento cuenta en el registro de pruebas.
- **Exportación.** Al exportar, el modelo **se congela**:
  - el bosque se escribe como árboles en MQL;
  - el perceptrón, como pesos;
  - la tabla Q, como una matriz;
  - el LSTM, como modelo ONNX, solo en MT5.
- **En vivo no aprenden.** El Q-learning no aprende con dinero real. Esa regla se mantiene.
- **Las mismas reglas que cualquier nodo.** Prueba de lookahead, plantilla MQL, paridad con
  MT5 y paso por la suite de validación completa.

**Consecuencias.**
- §10 se amplía: el refuerzo deja de estar limitado al tamaño, siempre que esté entrenado
  fuera de línea y congelado.
- El generador MQL necesita plantillas para árboles, pesos, tablas y ONNX en la fase 3. Los
  nodos llegan en la fase 5.
- Un LSTM no tiene versión MQL4: el validador marca ese grafo como solo MT5.
