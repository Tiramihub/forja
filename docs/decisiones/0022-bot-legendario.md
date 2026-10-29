# ADR-0022 — Bot Legendario con búsqueda en internet

Fecha: 2026-10-28 · Estado: aceptada (D7 de `docs/contraste-stratos.md`)

**Contexto.**
- El Bot Legendario de StratOS recibe el estilo, el mercado, el tipo de estrategia, el
  timeframe y el riesgo.
- Una IA busca en internet qué funciona y otra monta el bot en el lienzo.
- La especificación tenía el asistente de inicio y el Copilot, pero sin búsqueda en
  internet.

**Decisión.**
- **El flujo.** El Copilot (fase 6) incluye el modo **Bot Legendario**: las mismas cinco
  preguntas, una búsqueda en internet con sus fuentes citadas y un informe de lo encontrado.
  Termina en una propuesta de grafo que el usuario acepta o rechaza, como cualquier
  operación del Copilot (§6).
- **Lo que trae no es evidencia.** Lo que llega de internet entra como **idea**, nunca como
  prueba de que funciona. El informe lo dice.
- **Cuenta como cualquier prueba.** Cada idea probada cuenta en el registro de pruebas.
- **Se aplican los límites del Copilot.** No ve cuentas ni credenciales, y no puede exportar
  ni operar.

**Consecuencias.** El proveedor de IA (ADR-0010) necesita una herramienta de búsqueda web.
Se elige en la fase 6.
