# ADR-0055: el control de beta y la sensibilidad en las reglas de calendario

**Fecha:** 2026-11-12. **Estado:** aceptada (Adrián, durante la fase 9). Concreta ADR-0005.

**Contexto.**
- El control de beta (ADR-0005) compara cada estrategia de un solo lado con «entrar todos los
  días a la misma hora (la mediana de las reales), del mismo lado, con las mismas salidas», y las
  entradas al azar se estratifican por trimestre y por hora.
- En una regla de **calendario puro** (comprar a las 14:00, vender los viernes) la hora es la
  regla: esa referencia es la propia estrategia y el azar por hora repite sus entradas. Nunca le
  gana, y sale «deriva del activo» por construcción, aunque el efecto sea real.
- Lo destapó la calibración de la campaña (fase 9): una hora plantada al alza se encontraba y se
  confirmaba, y su estrategia se rechazaba solo por eso. Afecta a 51 de los 73 patrones de la
  campaña en H1.

**Decisión.**
- Una regla es de **calendario puro** si todos sus nodos que no ejecutan (los que no son de orden,
  salida, riesgo, gestión ni Guardian) son `filtro.calendario`, `filtro.horario`,
  `filtro.dia_semana` o su lógica (`y`, `o`, `no`), con al menos un filtro de reloj
  (`de_calendario` en `core/validate/significacion.py`).
- En ellas la referencia del control de beta es **entrar en cada barra** de la estrategia del
  mismo lado, con las mismas salidas: la deriva del activo sin la hora. Se sigue exigiendo t ≥ 2 y
  ser mejor fuera de muestra.
- Sus entradas al azar se estratifican **solo por trimestre**.
- El resto de reglas no cambia.

**Consecuencias.**
- Comprar a una hora en una serie que sube igual en todas las horas sigue rechazado por deriva
  (lo comprueba la calibración); una hora con un sesgo propio pasa el control.

**Añadido (Adrián, 2026-11-12): la sensibilidad.**
- La sensibilidad (ADR-0004) movía también las coordenadas de calendario un ±20 %: la hora 14
  pasaba a ser las 11 o las 17, que es otra hipótesis, y una regla de una sola hora o de un solo
  día salía «frágil» aunque su efecto fuera real.
- **Decisión:** las coordenadas de `filtro.calendario` (`desde` y `hasta`) no se mueven. Son
  etiquetas: otra hora es otra hipótesis, que ya cuenta en la N y en Benjamini-Hochberg. El stop y
  cualquier otro parámetro numérico se siguen moviendo ±5, ±10 y ±20 %.
- Con eso, la hora plantada de la calibración sale «moderado» (el único motivo es que no hay
  activos relacionados con los que probarla).
