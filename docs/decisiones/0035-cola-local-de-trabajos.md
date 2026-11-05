# ADR-0035: en la fase 4 la cola de trabajos es local, sin Redis

**Fecha:** 2026-11-05. **Estado:** aceptada (pregunta 2 del plan de la Fase 4).

**Contexto.**
- §3 pone una cola Redis con RQ para los trabajos pesados, y un `ProcessPoolExecutor` en modo
  local.
- RQ no funciona en Windows, porque usa `fork`, y el PC de Adrián es Windows (ADR-0009).
- En la fase 4 todo corre en el PC. Los workers remotos de Oracle llegan en la fase 7.

**Decisión.**
- La API de la fase 4 usa solo el modo local: un `ProcessPoolExecutor`, con los trabajos guardados
  en SQLite (estado, avance, resultado y error). Si la API se reinicia, se sabe qué quedó a medias.
- Corre un trabajo pesado a la vez, porque cada uno reparte ya su propio paralelismo
  (`--procesos`). Los ligeros, como un backtest, van en paralelo.
- Redis y RQ llegan en la fase 7, con los workers remotos. La interfaz de la cola no cambia: solo
  su implementación.

**Consecuencias.**
- §3 marca el cambio.
- La API no necesita ningún servicio aparte para arrancar.
