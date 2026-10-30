# ADR-0025 — Umbral del Monte Carlo y criterio del holdout

Fecha: 2026-10-30 · Estado: aceptada (Adrián, paso 6 del plan de la Fase 2)

**Contexto.**
- **El umbral del Monte Carlo.** §9 pide que el DD al percentil 95 de las reordenaciones
  sea menor que 1,5 veces el DD histórico. La calibración lo midió con una ventaja real
  plantada (4 veces el coste, 10 años de H1, series 7, 8 y 9, a 3 y 4 veces el coste): el
  cociente salió entre 1,19 y 1,72. Con 1,5, dos de las seis ventajas reales salían Frágiles
  solo por esa regla, porque su camino histórico tuvo suerte. Con operaciones
  independientes, el percentil 95 de las reordenaciones queda de forma natural cerca de 1,5
  veces la mediana.
- **El holdout.** §9 dice que si el holdout falla la estrategia se descarta, pero no dice
  cuándo falla.

**Decisión.**
1. El umbral del Monte Carlo pasa de 1,5 a **2,0** veces el DD histórico, el de StratOS.
   La regla sigue igual: compara con el histórico.
2. **El holdout** (`forja examen`) falla si no cumple **cualquiera** de estas dos
   condiciones:
   - **Los umbrales del tramo de prueba en el holdout:**
     - Sharpe > 0,5;
     - profit factor ≥ 1,2;
     - al menos 30 operaciones.
   - **El Deflated Sharpe del examen ≥ 0,95.** Lleva la N efectiva de la familia más las
     aperturas del holdout de ese activo.

**Consecuencias.**
- Cambian §9 de la spec (la tabla de umbrales y el punto 9), `ConfigMontecarlo.dd_p95_max`
  y `docs/validacion.md`.
- Los números de la calibración quedan en `docs/calibracion.md`.
