# ADR-0010 — Uso personal; proveedor de IA diferido a la fase 6

Fecha: 2026-10-26 · Estado: aceptada

**Decisión.**
- La v1 es de un solo usuario y no lleva autenticación en local. Los esquemas incluyen un
  campo `propietario` opcional para no impedir el multiusuario más adelante.
- El proveedor del Copilot se decide en la fase 6. Hasta entonces, `core/` no tiene ninguna
  dependencia de IA.
