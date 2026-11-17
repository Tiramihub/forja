# ADR-0063: la cartera de reglas como una sola cuenta

**Fecha:** 2026-11-17. **Estado:** propuesta (pendiente de que Adrián apruebe el plan de la fase 17).

**Contexto.**
- La escalera del objetivo 1 M pide una cuenta con un Sharpe que ninguna regla sola ha dado en
  Forja. Varias reglas modestas y poco correlacionadas en la misma cuenta pueden darlo.
- ADR-0062 dejaba la cartera para la fase 18, con hasta 10 miembros que no pasan la suite uno a
  uno, y pedía este ADR.
- `forja cartera-fondeo` (ADR-0058) solo admite de 2 a 4 miembros ya validados uno a uno.

**Decisión (si se aprueba).**
- **Modifica ADR-0062:** la cartera pasa de la fase 18 a la 17, con hasta 10 miembros.
- **Validación de una cartera** (sustituye a la suite para este caso): los miembros se eligen en el
  descubrimiento con la regla mecánica de `docs/plan-fase-17.md` §3 y §4, escrita en el registro
  previo; la cartera entera se contrasta **una vez** en la confirmación contra su cartera de
  referencia (ADR-0005), con remuestreo en bloques. Cuenta como **una** prueba en el registro, con
  sus miembros enlazados.
- **«Apta» para una cartera:** el contraste da p < 0,01; y `forja fondeo`, con las operaciones de
  la confirmación simuladas como una sola cuenta (capital y margen compartidos) y el perfil de la
  empresa fijado antes, da al menos un 40 % de pasar, como mucho un 15 % de romper una regla, y un
  coste por pase menor que el primer cobro (los umbrales de ADR-0058).
- **Holdout:** un examen de la cartera entera, una vez, con el permiso de Adrián; se registra por
  estrategia **y** por activo, y consume el holdout de cada activo de la cartera.
- Sin cobertura: no hay a la vez una posición larga y otra corta en el mismo activo.

**Consecuencias.**
- §12 y §15 de la especificación marcan el cambio.
- La cartera de la fase 18 (escalera y reto) usa esta definición.
