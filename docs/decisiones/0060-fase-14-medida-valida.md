# ADR-0060: la fase 14, medida válida

**Fecha:** 2026-11-14. **Estado:** aceptada (plan de la fase 14, aprobado).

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

**Límites conocidos** (de la auditoría de método del código, 2026-11-15).
- Un episodio es una racha de reintentos de la misma orden en barras seguidas de la estrategia; si
  la racha acaba abriendo, no cuenta como entrada perdida. Dos casos de borde quedan sin tratar:
  una señal que salta una barra se parte en dos episodios, y dos órdenes pendientes tocadas en
  orden inverso al de su colocación pueden contar un episodio de más.
- El ajuste del riesgo del challenge elige el factor sin mirar la operabilidad; la operabilidad se
  calcula después, con el factor confirmado. Un factor bajo puede salir «no operable» sin que se
  haya probado otro que sí lo sea.
- La huella de una campaña (`core/flujos/campana.py`) no incluye el modo de lotes: una campaña
  reanudada después de este cambio podría mezclar validaciones con lotes reales y exactos. Se
  resuelve al planificar la fase 15, antes de lanzar ninguna.
