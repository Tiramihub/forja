# ADR-0016 — Vision Lab como escenarios de estrés, nunca como validación

Fecha: 2026-10-28 · Estado: aceptada (D1 de `docs/contraste-stratos.md`)

**Contexto.**
- Adrián quiere que Forja se parezca en todo a StratOS en su plan Power AI.
- El Vision Lab de StratOS proyecta el mercado a 365 días con una "fiabilidad" de hasta
  el "92 %".
- En el plan Power AI, además, diseña el EA sobre ese futuro proyectado.
- La especificación lo dejaba fuera de alcance (§16) por circular: el futuro lo genera un
  modelo ajustado al mismo histórico.

**Decisión.**
- **Lo que se replica.** Forja tiene un módulo **Vision Lab** con la misma pantalla y el
  mismo flujo:
  - el histórico real;
  - caminos simulados a un horizonte configurable (por defecto, 365 días), con sus bandas;
  - la opción de ejecutar el EA sobre esos caminos.
- **Cómo se generan los caminos.** Con bootstrap por bloques de los retornos, GARCH y
  caminos de régimen (cadena de Markov del analizador de regímenes, ADR-0019). Usan la
  semilla registrada.
- **Qué cuenta y qué no.** Ejecutar el EA en el Vision Lab es una **prueba de estrés**:
  - se informa como la distribución de resultados y de drawdowns;
  - **nunca cuenta como validación** ni sustituye al holdout;
  - no aparece ningún "% de precisión" ni de "fiabilidad" de dirección.
- **El modo "diseñar sobre el futuro proyectado".**
  - Optimiza sobre los caminos simulados. Cada optimización cuenta en el registro de
    pruebas.
  - El resultado tiene que pasar después la suite completa sobre datos reales.
- **Lo que dice la pantalla.** Muestra siempre: "Escenarios simulados a partir del pasado.
  No es una predicción."

**Consecuencias.**
- §16 deja de excluir el Vision Lab. Queda excluida solo la presentación como predicción.
- Entra en la fase 2, junto al Montecarlo, del que reutiliza la maquinaria.
