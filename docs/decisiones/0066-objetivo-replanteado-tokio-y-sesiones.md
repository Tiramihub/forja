# ADR-0066: el objetivo replanteado (primero una ventaja verificada); la fase 19 mide la ejecución real de las binarias, examina Tokio y prueba el fixing de Londres

**Fecha:** 2026-11-24. **Estado:** aceptada (Adrián la aprobó el 2026-11-24, con el plan de la fase 19 y sus cuatro
decisiones: el objetivo, el permiso para el holdout de USDJPY de la regla de Tokio, el umbral 0,05 y
la parte B con su puerta). Segunda versión tras la auditoría.

**Contexto.**
- ADR-0062 fijó llegar a 1.000.000 $ fondeado antes del 2027-11-16. Su propia simulación decía que hacía
  falta un Sharpe real de alrededor de 2, y que sin estrategia lo más probable era no llegar.
- La fase 17 (416 reglas técnicas en H1) cerró con 0 candidatas. La fase 18 (7 hipótesis en D1) también.
  H2, que Adrián confirmó igualmente, dio Sharpe −0,21 y p 0,72 desde 2018. P1 no se cumple y, según
  ADR-0062 y ADR-0065, el objetivo se replantea con Adrián.
- Lo que tiene evidencia son dos binarias:
  - **AUDNZD**, CALL de 15 min, que superó su holdout (61,0 %, n = 1.424, prueba 34622). Según Codex,
    con 1 minuto de retraso y medio diferencial en contra cae al 47,6 %.
  - **USD/JPY PUT en Tokio**, efecto del fixing de las 09:55 JST, con el holdout de USDJPY sin abrir
    (ninguna apertura registrada).
- Forja mide las binarias al precio exacto de la barra y no tiene medida de ejecución degradada.
- Adrián, el 2026-11-23, pide las dos cosas: binarias primero y buscar efectos de sesión en spot.

**Decisión.**
- **El objetivo cambia de orden.** Primero, **una ventaja verificada en datos que nadie ha mirado**
  (holdout o hacia delante) **que aguante una ejecución real**, en binaria o en spot. Después, y solo
  con esa ventaja:
  - si es binaria, Adrián decide operarla con apuestas pequeñas en su bróker; Forja mide y lleva el
    seguimiento, y nunca ejecuta;
  - si es spot, P1-a y los retos de 5.000 (fases de escalera y operación).
- **El millón en un año deja de ser la fecha.** Sigue como meta a largo plazo. No se compran retos
  sin una ventaja verificada.
- **Ejecución degradada para binarias:** una medida con la entrada retrasada 1 minuto (apertura de la
  M1 siguiente) y medio diferencial en contra, que se informa siempre al lado del acierto. Forma parte
  de la puerta de cualquier binaria a partir de esta fase. Se programa y se commitea **antes** de abrir
  ningún holdout.
- La **fase 19** (`docs/plan-fase-19.md`) tiene dos partes:
  - **A:**
    - la medida degradada;
    - AUDNZD degradada, descriptiva porque su holdout ya está abierto;
    - Tokio medido otra vez antes del corte con el contrato 4 y degradado;
    - con el permiso expreso de Adrián para esa regla y ese activo, el examen del holdout de USDJPY,
      **una vez**.
  - **B:** el fixing de Londres (L1 todos los días, L2 el último día hábil del mes), en binaria y en
    spot, con el método de la fase 18. **Solo se construye si los números previos dan miembros limpios
    con potencia ≥ 50 %**; si no, la fase cierra con la parte A.
- **Amplía ADR-0005:** para reglas con la hora fija cuya ventaja está en el signo (L1, L2), la referencia
  son los **signos barajados entre días dentro de cada activo**, con los mismos costes. La calibración
  tiene que mostrar que no es anticonservadora.
- La «escalera y reto» pasa a la **fase 20** y la «operación» a la **21**: sin una ventaja verificada,
  no hay fase 20.

**Consecuencias.**
- §15 y ADR-0062 marcan el cambio. `docs/plan-objetivo-1m.md` queda como histórico, con una nota que
  apunta aquí.
- La parte A gasta el holdout de USDJPY **solo para la regla de Tokio** (ADR-0003). Si sale rechazada,
  Tokio queda fuera. Si sale superada, sigue el seguimiento y la comprobación del bróker
  (`forja broker`) antes de cualquier dinero.
- Si la medida degradada tumba AUDNZD, la recomendación es parar su seguimiento.
- En la parte B, lo ya mirado desde 2018 (las campañas de hora y sesión de Forja y los guiones de
  Codex) marca miembros. Es probable que la parte B no se construya, y se dirá con la cifra de potencia.
