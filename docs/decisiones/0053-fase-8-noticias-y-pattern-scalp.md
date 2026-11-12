# ADR-0053: la fase 8, los pendientes de v1: calendario de noticias y Pattern Scalp

**Fecha:** 2026-11-12. **Estado:** aceptada (plan de la fase 8, aprobado con todas las propuestas).

**Contexto.**
- §15 tenía ocho fases (0 a 7) y v1 se cerró con dos pendientes que necesitan código: la «hora de
  noticias» del Guardian (§10), pendiente desde la fase 5 por falta de calendario, y Pattern Scalp
  (ADR-0019), aplazado de la fase 5 a la 7, cuyo plan no lo incluyó.
- El calendario económico de MQL5 solo funciona en línea: en el Strategy Tester devuelve una lista
  vacía. Un EA que lo use directamente no filtra nada en el backtest.

**Decisión.**
- Se añade la **fase 8** a §15 con esos dos pendientes y la regla de noticias de las prop firms.
- **Calendario:** un script MQL5 exporta el historial del calendario de MT5 (hora del servidor,
  moneda, importancia, evento) desde la cuenta demo a la carpeta común; Forja lo importa al almacén
  en UTC. También se acepta un CSV propio con el mismo formato. Solo se usa la hora de los eventos
  programados, que se publica con antelación: no hay lookahead.
- **Pausa por noticias** (`guardian.pausa_noticias`): el motor y el EA en el tester leen el mismo
  CSV; en vivo, el EA usa el calendario en línea con el CSV de reserva.
- **Pattern Scalp** (`ia.pattern_scalp`, «reconstrucción»): vecinos por correlación de Pearson
  solo entre tramos con desenlace conocido, probabilidad bayesiana con prior Beta(1, 1) y una
  cadena de Markov. Sus «velas del futuro» son una proyección que se dibuja y mide en el Quant Lab y
  nunca entra en el motor.

**Consecuencias.**
- §15 gana la fase 8; §10 y el catálogo marcan el cambio.
- Sin calendario que cubra el periodo, la pausa por noticias no se valida ni se exporta.
