# ADR-0026 — Los vecinos fuera del rango cuentan como malos en la meseta

Fecha: 2026-10-30 · Estado: aceptada (Adrián, paso 6 del plan de la Fase 2)

**Contexto.**
- La regla de meseta de §8 mira los vecinos a ±1 y ±2 pasos de cada parámetro y ordena por
  el percentil 10 de su vecindad.
- Un punto en el borde de la rejilla tiene menos vecinos: no ve los que quedarían fuera.
  Si el objetivo baja hacia el interior, su p10 sale más alto que el del óptimo, solo por
  no mirar el lado malo.
- **Caso de la calibración.**
  - Ventaja plantada de 4 barras, con salidas por tiempo de 2 a 6 barras, a 4 veces el
    coste.
  - La configuración completa eligió la esquina 6/6: tenía 5 vecinos y un p10 de 3,24.
  - No eligió el interior 4/5: 7 vecinos, un p10 de 2,67 y más puntuación propia (3,62
    frente a 3,14).
  - Con 6/6, la estrategia salía Frágil por el Monte Carlo. Con 4/5 salía Robusta.

**Decisión.**
- **Vecinos fuera del rango.** Cada paso de ±1 o ±2 de un parámetro numérico que cae fuera
  de la rejilla cuenta como un vecino **no rentable**, con puntuación 0: no se sabe qué hay
  ahí.
- **Qué cambia.** Entra en la mediana, en el percentil 10 y en el % de vecinos rentables.
- **Vecinos al azar.** Los del ±10 % se redondean dentro de la rejilla, así que no añaden
  vecinos inexistentes.
- **Aviso.** Si la combinación elegida queda en el borde de algún parámetro, el reporte y el
  CLI avisan de que conviene ampliar el rango.

**Consecuencias.**
- Un óptimo pegado al borde ya no gana por tener menos vecinos.
- **Rejillas pequeñas.** Con 4 valores o menos, ningún punto tiene todos sus vecinos dentro.
  Una meseta así puede salir como ladera. Es lo que se busca: con tan pocos valores, no se
  sabe si es una meseta.
- Cambian §8 de la spec, `docs/optimizacion.md` y `core/optimize/meseta.py`.
