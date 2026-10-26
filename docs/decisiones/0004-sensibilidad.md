# ADR-0004 — Sensibilidad exigida a ±20 % para Robusto

Fecha: 2026-10-26 · Estado: aceptada

**Contexto.** Los umbrales de sensibilidad vienen de StratOS, que en sus vídeos mueve los
parámetros un ±5 %. Un ±5 % de un periodo de 14 es menos de una barra, así que apenas
prueba nada. En el vault usamos ±20 % (notas 66, 76 y 86).

**Decisión.**
- Los resultados a ±5 % y ±10 % se mantienen como información.
- El veredicto **Robusto** exige que al menos el 70 % de las variantes a ±20 % siga
  pasando el embudo. Las variantes son cada parámetro movido por separado más 200
  combinaciones aleatorias dentro de ±20 %.
- En los parámetros enteros pequeños, el ±20 % se redondea a al menos ±1 paso.

**Consecuencias.** Más backtests por validación. Todos cuentan en el registro de pruebas,
pero como pruebas de robustez, no de selección.
