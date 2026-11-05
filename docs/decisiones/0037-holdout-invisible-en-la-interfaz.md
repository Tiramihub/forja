# ADR-0037: ninguna pantalla dibuja precios del holdout

**Fecha:** 2026-11-05. **Estado:** aceptada (pregunta 5 del plan de la Fase 4).

**Contexto.**
- El principio 2 bloquea el último 20 % de cada activo hasta el examen final.
- Ver el gráfico de ese tramo ya es usarlo: quien diseña mirando cómo se movió el precio en el
  holdout ajusta la estrategia a él sin ejecutar nada.

**Decisión.**
- Ninguna pantalla dibuja barras, señales ni curvas posteriores al corte del activo. La vista
  previa, el Flow Heatmap y los gráficos de la pantalla de datos terminan en el corte.
- La única excepción es el resultado del examen final, después de abrirlo.
- La pantalla de datos sí da el número de barras del holdout y su calidad, sin dibujarlas.
- La API aplica el corte antes de responder; la web no tiene la opción de pedir más.

**Consecuencias.**
- Las pruebas del núcleo y de la API comprueban que ninguna respuesta lleva barras posteriores al
  corte.
- Concreta el principio 2 para la interfaz.
