# ADR-0036: la vista previa y el Flow Heatmap no cuentan en la N porque no dan resultados

**Fecha:** 2026-11-05. **Estado:** aceptada (pregunta 4 del plan de la Fase 4).

**Contexto.**
- §6 pide una vista previa de las señales sobre velas mientras se edita, y el ADR-0019 un Flow
  Heatmap y un diagnóstico que dicen cuánto se cumple cada condición.
- El ADR-0015 dice que suma a la N toda prueba de selección distinta. Si cada cambio en el lienzo
  sumara, la N crecería con cada clic; si no sumara y enseñara resultados, sería un backtest sin
  registrar.

**Decisión.**
- La vista previa y el Flow Heatmap enseñan **solo señales**: dónde se enciende cada condición y en
  qué % de las barras. Nunca operaciones cerradas, ni beneficio, ni ninguna métrica de rendimiento.
- Por eso no son pruebas y no se registran.
- Lo que enseñe un resultado es un backtest y pasa por su flujo, que sí registra. Si algún día la
  vista previa enseñara resultados, sumaría a la N como cualquier backtest.

**Consecuencias.**
- Las pruebas del núcleo comprueban que la vista previa y el flujo no escriben en el registro y no
  devuelven nada de rendimiento.
- Concreta el ADR-0015 para la interfaz.
