# ADR-0040: las estrategias de referencia de la paridad pasan a ser al menos 20

**Fecha:** 2026-11-08. **Estado:** aceptada (respuesta 6 del plan de la Fase 5).

**Contexto.**
- La fase 3 fijó una suite de **20** estrategias de referencia que, entre todas, cubren cada nodo
  exportable, y una prueba exigía que fueran exactamente 20.
- La fase 5 trae familias nuevas de nodos (régimen, Guardian, IA) que la paridad real tiene que
  cubrir igual.

**Decisión.**
- La suite pasa a ser de **al menos 20**: cada familia nueva de nodos llega con su referencia, que
  pasa la compilación y la paridad real en el Strategy Tester como las demás.
- La primera es la **21** (`21_regimen.json`): cruce de medias filtrado por `filtro.regimen`.
  Compila sin advertencias y pasa la paridad real (XAUUSD H1, 2024-2025).
- La prueba de cobertura sigue igual: entre todas cubren cada nodo exportable.

**Consecuencias.**
- La paridad completa (`forja paridad --suite`) tarda algo más con cada referencia nueva.
- La biblioteca de plantillas enseña también las nuevas, con su reporte sintético.
