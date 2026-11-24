# ADR-0062: el objetivo 1 M de capital fondeado y las fases 16 a 19

> **Cambio (ADR-0066, 2026-11-24):** el objetivo se replantea: primero una ventaja verificada que
> aguante una ejecución real; el millón sigue como meta sin fecha y no se compran retos sin esa
> ventaja. La escalera pasa a la fase 20 y la operación a la 21.

**Fecha:** 2026-11-16. **Estado:** aceptada (Adrián aprobó `docs/plan-objetivo-1m.md` el
2026-11-16).

**Contexto.**
- Adrián fija un objetivo nuevo para Forja, que se añade a lo que hay y no cancela nada: llegar a
  1.000.000 $ de capital fondeado antes del 2027-11-16, pagando de su bolsillo solo retos de
  cuentas de 5.000 $ y el resto con lo que cobren las cuentas fondeadas.
- La simulación de la escalera dice que la mecánica de las empresas lo permite y que lo que falta
  es una estrategia con Sharpe real de alrededor de 2 después de costes. Hoy Forja no tiene ninguna
  estrategia spot validada. La estimación del plan es de entre el 1 y el 5 % de llegar en un año.
- La fase 15 enseñó que leer reglas públicas rinde poco (24 fichas montables de 235 ficheros) y que
  ninguna puede confirmarse en el histórico por su fecha de publicación.

**Decisión.**
- Se añaden a §15 cuatro fases, una a la vez, cada una con su plan aprobado antes de programar:
  - **16, preparación:** el modelo de datos de una empresa (`PerfilEmpresa`, aparte de
    `PerfilProp`, que no se toca), las reglas reales de las empresas leídas de sus webs oficiales,
    la puerta P0 y el plan de la campaña spot.
  - **17, campaña spot** con reglas generadas por programa. Sustituye a la «campaña spot del
    banco» que ADR-0061 dejaba para la fase 16.
  - **18, escalera y reto:** `forja escalera`, el riesgo por fase y la cartera, que necesita su
    propio ADR (miembros que no pasan solos, hasta diez, y qué pasa con el holdout).
  - **19, operación:** examen del holdout, EA, demo y diario, cada paso con el permiso de Adrián.
- **Excepción a §12:** los perfiles de empresas reales los rellena un agente leyendo las páginas
  oficiales (solo lectura, sin cuenta, sin aceptar nada), cada cifra con su URL y su fecha. Si los
  términos de una web prohíben el acceso automatizado, no se lee y los copia Adrián.
- **Sin camuflaje (ADR-0020):** si una empresa no permite varias cuentas con las mismas
  operaciones, operar lo mismo en varias empresas o usar un EA, no se hace ni se disimula.
- Forja no paga retos, no crea cuentas y no entra en webs de fondeo ni de bróker. Las compras, las
  cuentas y los cobros son de Adrián.
- Las puertas P0, P1, P1b y P2 del plan son parte de la decisión: sin P1 no hay fase 18.

**Consecuencias.**
- §12 y §15 marcan el cambio. La fase 16 empieza cuando se cierre la 15.
- Lo aplazado de la fase 15 (la Strategy Library de QuantConnect y el PDF de las 151 estrategias)
  deja de tener fase asignada: se retoma solo si la fase 17 pide más reglas.
- Si el 2027-02-28 no hay ninguna estrategia que cumpla P1, el objetivo de un año se replantea con
  Adrián.
