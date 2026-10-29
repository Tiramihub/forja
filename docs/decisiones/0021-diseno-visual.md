# ADR-0021 — Diseño visual en la línea de StratOS, con sistema de diseño propio

Fecha: 2026-10-28 · Estado: aceptada (D6 de `docs/contraste-stratos.md`)

**Contexto.** Adrián quiere que la interfaz se parezca a la de StratOS. Las capturas de
referencia están en `docs/referencia/stratos/`.

**Decisión.** La interfaz de la fase 4 replica la línea visual de StratOS con un sistema de
diseño propio, sin usar su logo, su nombre ni sus imágenes:

- **Colores.** Tema oscuro por defecto, casi negro, con paneles algo más claros. El acento
  principal es un verde lima; hay morado y azul secundarios. El tema claro es opcional.
- **Tipografía.** Sans de sistema (SF Pro o Inter). Las cifras usan monoespaciado tabular.
- **Lienzo.** Nodos como tarjetas redondeadas con un icono grande, botones de información y
  de borrar, y puertos de colores por tipo. Cables curvos, coloreados por tipo de puerto, y
  autodisposición del grafo.
- **Barra lateral.** Flujos base, flujos del proyecto, buscador de nodos y las categorías del
  catálogo: IA, indicadores, lógica, acciones, gestión de riesgo, escáneres, alertas y
  Strategy Boost.
- **Barra superior.** Salud, riesgo, régimen y estilo; estado de guardado; conmutador
  MQL4/MQL5; Compile; historial.
- **Tarjeta de orden.** Stop, objetivo, lote, máximo de posiciones, magic, spread y margen,
  con la marca de si cada valor llega **por cable** o es **parámetro del nodo**.
- **Paneles.** Flow Heatmap, diagnóstico y avisos del editor.
- **Pantallas** de Runner, Validation Suite, Auto-Pro, Quant Lab, Vision Lab, Correlation
  Lab y Análisis cuantitativo, con la estructura de pestañas de `docs/contraste-stratos.md`.
- **Nivel del usuario** (gamificación) opcional. La interfaz va en español.

**Consecuencias.**
- La fase 4 empieza por el sistema de diseño (tokens de color, tipografía y componentes de
  nodo).
- §13 pasa a tener el tema oscuro por defecto.
