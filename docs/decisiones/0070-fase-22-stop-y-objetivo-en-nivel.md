# ADR-0070: la fase 22 añade el stop y el objetivo en un precio y el beneficio/riesgo mínimo; cambia la convención 1 de la fase 21 y la numeración de ADR-0069

**Fecha:** 2026-11-25. **Estado:** aceptada (Adrián la aprobó el 2026-11-25, con el plan de la fase 22).
Segunda versión tras la auditoría.

**Contexto.**
- La regla CRT del oro en D1 (Jack's Backtesting, fase 21) está completa. Pide tres cosas que Forja
  no tiene:
  - un stop en el extremo de una vela;
  - un objetivo en la mitad de otra;
  - no entrar si el objetivo queda a menos de la mitad del riesgo.
- La especificación ya incluye en el catálogo (§5) el «stop por estructura», sin construir. La
  aritmética (`matematica.*`) sí existe.
- El stop de la CRT tiene dos lecturas: la regla que dicta y sus ejemplos en vivo. La convención 1
  de la fase 21 la dejaría como no montable.
- ADR-0069 dejó la escalera y el reto en la fase 22 y la operación en la 23.

**Decisión.**
- **La fase 22** añade:
  - `salida.stop_nivel` y `salida.objetivo_nivel`: stop y objetivo en un PRECIO del grafo (ADR-0013),
    leído en la barra de la señal y fijo durante la operación;
  - `guardian.rr_minimo`, un nodo aparte en el puerto `orden`, evaluado con el precio de llenado;
  - la salida `medio` (PRECIO) de `nivel.dia`.
- **Reglas de los nodos nuevos:**
  - solo con `orden.mercado`;
  - un nivel del lado equivocado al llenar y un beneficio/riesgo por debajo del mínimo son dos
    descartes nuevos, cada uno con su contador.
- **Nada cambia en lo que existe:** ni los hashes de ningún grafo registrado o congelado, ni las golden,
  ni los EA de la suite, ni `MOTOR_VERSION`. Se comprueba con pruebas.
- **Cada pieza** llega con su prueba de lookahead, su plantilla MQL (MQL5 y MQL4), su golden (SL y TP
  por operación, motor frente a EA) y paridad real (ADR-0040; al menos 100 operaciones).
- **Cambio de la convención 1 de la fase 21:**
  - cuando dos lecturas razonables difieren en una sola pieza y las dos se montan, se miden las dos;
  - antes de medir, y sin resultados, se elige como principal la que más se acerca a lo que el autor
    da de su regla;
  - la otra se publica como secundaria;
  - se aplica a todas las fichas de la fase 21; hoy solo cambia la CRT.
- **La medida de la CRT** es descriptiva, para la tabla de la fase 21:
  - en XAUUSD de 2004 a 2017, con base M1 y por lado;
  - frente a entradas al azar con los mismos stops y objetivos (ADR-0005).

  Lo publicado después del corte del holdout va solo al seguimiento hacia delante (ADR-0069 y §4 del
  plan de la fase 21), y eso lo decide Adrián aparte.
- **Cambia ADR-0069:** la escalera y el reto pasan a la fase **23**, y la operación a la **24**.

**Consecuencias.**
- La especificación se actualiza marcando el cambio:
  - §5 marca el stop por estructura y añade el objetivo en un precio, el beneficio/riesgo mínimo y
    `nivel.dia.medio`;
  - §15 marca la nueva fase y la numeración.
- La ficha CRT y la tabla de la fase 21 se corrigen: la aritmética existía.
