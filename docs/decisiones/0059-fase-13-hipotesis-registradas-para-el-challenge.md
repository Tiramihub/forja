# ADR-0059: la fase 13, hipótesis registradas de antemano para el challenge

**Fecha:** 2026-11-13. **Estado:** aceptada (plan de la fase 13, aprobado con todas las propuestas).

**Contexto.**
- Las campañas (fases 9, 10 y 12) midieron 17 071 combinaciones de patrones sueltos y ninguna
  sobrevivió a la validación después del spread. Buscar entre miles obliga a una corrección enorme.
- Las ideas de `docs/fondeo/ideas-de-ventaja.md` son reglas compuestas de la literatura, en activos
  con poco coste frente a su movimiento (índices y oro).

**Decisión.**
- Se añade la **fase 13** a §15.
- **Método:** cinco estrategias, cada una con su ficha (fuente, regla, parámetros, márgenes de
  optimización, activos y temporalidad) escrita y en un commit **antes** de la primera medida. No se
  añaden variantes después de ver resultados. Cada una se mide con `forja fondeo` y, las robustas o
  moderadas, con `forja cartera-fondeo`. El examen del holdout y la demo, solo con el permiso de
  Adrián para cada estrategia y activo.
- **Nodo nuevo `nivel.rango_sesion`:** máximo, mínimo y rango de una franja horaria del día del
  bróker, NaN hasta que la franja cierra y fijos hasta el final del día. **En la hora del bróker**,
  como el resto de nodos horarios que se exportan (en MQL no hay otro reloj fiable). Con el servidor
  a la hora de Nueva York + 7 (el de casi todos los brókers de fondeo), las 9:30 de Nueva York son
  siempre las 16:30 del servidor, también con el horario de verano.
- **Campo nuevo `habil_mes` en `filtro.calendario`:** el n-ésimo día hábil del mes del bróker, desde
  el principio (1, 2, ...) o desde el final (-1 es el último). Día hábil: de lunes a viernes
  según el calendario (los festivos cuentan): contar desde el final con los días que tienen barras
  exigiría saber si mañana es festivo, que es mirar el futuro. Un rango que cruza el cambio de mes
  (de -1 a 3) es la ventana del último día hábil al tercero del mes siguiente.
- **Datos nuevos:** USA30.IDX (el Dow) y GBR.IDX (el FTSE) de Dukascopy, con sus fichas.

**Consecuencias.**
- §11 (nodos) y §15 marcan el cambio. El nodo y el campo llegan con su prueba de lookahead, su
  plantilla MQL, su golden y su paridad en MT5.
- Si las cinco salen «no apta», ese es el resultado de la fase.
