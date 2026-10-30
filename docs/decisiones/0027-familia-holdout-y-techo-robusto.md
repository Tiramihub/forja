# ADR-0027 — Familia sin valores, holdout único con veto y techo de Robusto

Fecha: 2026-10-30 · Estado: aceptada (Adrián, revisión de cierre de la Fase 2)

**Contexto.** La revisión de cierre de la Fase 2 encontró tres formas de esquivar la
corrección por número de pruebas o el holdout de un solo uso:
1. **La familia (la N del Deflated Sharpe) incluía el `id` del grafo y los valores de los
   parámetros fijos.** Copiar el JSON con otro `id`, o cambiar un stop fijo de 3 a 2,5,
   creaba otra familia, y la N volvía a 1. ADR-0015 dice que una idea probada a mano suma.
2. **El holdout se abría una vez por estrategia, activo y timeframe.** La misma estrategia
   en H1 y luego en H4 lo abría dos veces. Y tras un examen fallido, otra combinación de la
   misma familia (otra semilla, otro valor) podía volver a abrirlo. Eso es reoptimizar con
   el holdout a la vista (§9).
3. **Dos huecos en el veredicto.**
   - Una estrategia podía salir Robusta con el multiactivo en «no aplica», sin activos
     relacionados.
   - `forja examen` aceptaba una validación hecha con la configuración reducida.

**Decisión.**
1. **Familia.** El `hash_familia` es la estructura del grafo: los nodos, sus tipos, sus
   conexiones, los rangos y los candidatos de los optimizables. No incluye:
   - el `id`, el `simbolo_por_defecto` ni la justificación sin stop;
   - el valor de ningún parámetro, fijo u optimizable (tampoco el lado).

   Probar a mano otro valor, o el mismo grafo con otro nombre, suma a la misma N.
2. **Holdout.**
   - Una sola apertura por estrategia (`hash_logica`) y activo, en cualquier timeframe.
   - Si una estrategia suspende el holdout de un activo, ninguna otra de su familia puede
     examinarse en ese activo (`FamiliaVetada`). Otro activo sigue libre.
   - Las aperturas guardan la familia. Las antiguas se conservan, sin familia, y siguen
     contando.
3. **Veredicto.**
   - Sin activos relacionados, el multiactivo no aplica y el techo es Moderado (motivo
     `sin_multiactivo`): Robusto pide sobrevivir también en otros activos.
   - El examen rechaza una validación con la configuración reducida
     (`ConfigValidacion.reducida`).

**Consecuencias.**
- **Hashes.** Cambian los `hash_familia`. Las pruebas ya registradas con la definición
  anterior no se reagrupan solas: cuentan en su familia antigua.
- **Carpetas.** Una optimización se guarda por `hash_logica`, no por familia. Si no, dos
  hermanas escribirían la misma matriz de retornos.
- Cambian §5, §9 y §15 de la spec, `docs/grafo.md`, `docs/registro.md` y
  `docs/validacion.md`.
