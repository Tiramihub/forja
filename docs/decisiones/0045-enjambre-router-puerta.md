# ADR-0045: el enjambre, el Smart Router y la puerta de confianza

**Fecha:** 2026-11-10. **Estado:** aceptada (concreta ADR-0017; plan de la fase 5, §5).

**Contexto.** ADR-0017 nombra el enjambre de modelos que votan, el Smart Router y la puerta de
confianza, pero no dice qué calcula cada uno dentro de un grafo.

**Decisión.**
- **`ia.enjambre`:** «modelos» modelos (3 a 9) que alternan un perceptrón y un árbol CART, cada uno
  con su muestra bootstrap y su semilla (la del nodo más su número). Cada modelo vota subida si su
  probabilidad pasa de 0,5; la señal es tener al menos «votos» votos, y la probabilidad, la media.
  Se entrena en walk-forward y se congela en el grafo como el perceptrón y el bosque (ADR-0043).
- **`ia.puerta_confianza`:** no aprende. Deja pasar una señal solo si la probabilidad de un modelo
  confirma su lado: la de subida para un largo y la de bajada (1 − p) para un corto, de «umbral» o
  más. Sin probabilidad, no pasa.
- **`ia.smart_router`:** no aprende. Tiene una entrada de señal por cada estado del clasificador de
  7 estados (`s_tendencia_alcista`, …) y en cada barra da la de su régimen; sin sub-estrategia para
  ese estado, o en el calentamiento, no hay señal. Qué sub-estrategia va en cada estado lo decide
  quien arma el grafo (o el Diseñador Auto-Pro, en la fase 7) y se valida como cualquier otro.

**Consecuencias.**
- Los tres se exportan a MQL5 y MQL4; el enjambre lleva sus modelos congelados en el EA.
- Familia de golden `ia_enjambre` sin divergencias y referencia 38 con paridad real.
