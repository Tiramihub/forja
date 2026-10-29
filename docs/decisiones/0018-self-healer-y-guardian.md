# ADR-0018 — Self-Healer sin reoptimización en vivo y guardián de anomalías

Fecha: 2026-10-28 · Estado: aceptada (D3 de `docs/contraste-stratos.md`)

**Contexto.** El Self-Healer de StratOS vigila en ventana móvil el acierto, el PF, el DD y
la racha. Cuando el bot se degrada, actúa así:
- reduce el lote y ajusta los stops;
- **reoptimiza en vivo** los periodos de sus indicadores con las operaciones recientes;
- desactiva la condición de entrada que más pierde;
- en el caso extremo, pasa a "coma": sigue en papel y vuelve cuando el papel recupera la
  ventaja.

Reoptimizar con los datos recientes es sobreajuste continuo, e impide validar lo que se
opera.

**Decisión.**
- **Lo que se copia.** Nodo `guardian.self_healer`, con todo lo anterior **menos la
  reoptimización de parámetros en vivo**:
  - recortar el lote;
  - ajustar los stops a la volatilidad;
  - desactivar la condición que más pierde, entre las que el grafo marque como
    desactivables;
  - pasar a coma en papel y volver;
  - todo con umbrales declarados en el grafo.
- **Es parte de la estrategia.** El backtest incluye las acciones del Self-Healer, así que
  pasan por la suite como cualquier otra regla (§10, Guardian).
- **Guardián de anomalías** (`guardian.anomalias`), que bloquea la orden con:
  - un z-score de la volatilidad por encima de un umbral (por defecto, 3);
  - un spread anómalo;
  - un gap;
  - datos congelados (sin ticks nuevos en N segundos).
- **Nodos de riesgo nuevos.**
  - `riesgo.kelly_regimen`: un Kelly fraccional con su tope por régimen.
  - `riesgo.modo_recuperacion`: lote a la mitad mientras dure el drawdown.

**Consecuencias.** Entran en la fase 5 con el Guardian, con su prueba de lookahead y su
plantilla MQL.
