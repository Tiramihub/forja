# ADR-0060: la fase 14, medida válida

**Fecha:** 2026-11-14. **Estado:** propuesta (pendiente de que Adrián apruebe el plan de la fase 14).

**Contexto.**
- La validación corre con 10 000 y lotes reales; el motor descarta sin avisar las órdenes cuyo lote
  queda por debajo del mínimo. Parte de las medidas de la fase 13 y de la Code Base quedaron
  truncadas (`docs/revision-plan-2026-11-14.md`).
- La simulación del challenge usa el capital del perfil, pero al ajustar el riesgo también pierde
  entradas sin contarlas.
- El objetivo de Adrián es encontrar todas las estrategias rentables que se pueda, en todos los
  activos operables. Antes de buscar a escala (fases 15 y 16), la medida tiene que ser válida.

**Decisión.**
- Se añade la **fase 14** a §15.
- **Lotes exactos en la validación:** el motor gana un modo en el que el lote no se redondea ni
  tiene mínimo (`Config.lotes`). Los lotes reales siguen siendo el modo por defecto, y el del
  backtest suelto, la paridad, el EA y la simulación del challenge.
- **Identidad de la prueba:** `lotes` entra en los parámetros solo cuando no es el de por defecto.
  `MOTOR_VERSION` no cambia.
- **Los descartes del motor se cuentan y se enseñan** (lote, margen, OCO ambiguo, sin nivel, máximo
  de posiciones, cancelada); lote y margen, además, por episodio.
- **`forja fondeo` separa ventaja y operabilidad:** la primera, con lotes exactos; la segunda, en la
  simulación con lotes reales. Más del 10 % de las entradas perdidas por lote o margen: «no
  operable con este capital y esta ficha».
- Las 26 parejas de la fase 13 y de la Code Base se miden otra vez, todas, con los mismos grafos. La
  medida nueva sustituye a la antigua como resultado; las dos cuentan en la N.
- El seguimiento de AUDNZD pasa a una tarea semanal.

**Consecuencias.**
- §7 (motor), §9 (validación), §12 (prop firm) y §15 marcan el cambio.
- «Apta» pasa a significar dos cosas que se dicen por separado: tiene ventaja y se puede operar.
- Las medidas antiguas con descartes por lote quedan marcadas como no válidas en sus documentos.
- El banco de reglas y la búsqueda a escala son las fases 15 y 16, cada una con su plan y su ADR.
