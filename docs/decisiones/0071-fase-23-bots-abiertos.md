# ADR-0071: la fase 23 mide las estrategias de los bots de código abierto; la escalera pasa a la 24

**Fecha:** 2026-11-29. **Estado:** aceptada (Adrián la aprobó el 2026-11-29, con el plan de la fase 23).
Segunda versión tras la auditoría.

**Contexto.**
- El catálogo de bots de código abierto (`docs/bots-abiertos/`) tiene 1.097 estrategias únicas de 24
  fuentes, sin medir. Casi todas son cripto de minutos, muchas piden piezas que Forja no tiene y su
  fecha de publicación está por contar.
- El catálogo no guarda los indicadores ni los parámetros: para escribir fichas hay que volver a los
  ficheros enteros.
- ADR-0070 dejó la escalera en la fase 23 y la operación en la 24.

**Decisión.**
- **La fase 23** empieza con un **paso 0:**
  - los ficheros enteros, fijados a su commit, con la fecha del último commit (convención 7);
  - reglas de triaje commiteadas, con su error medido en un piloto sacado antes del triaje;
  - la convención de lectura;
  - un piloto de 60 fichas;
  - las piezas que faltan, contadas como «único bloqueo»;
  - el tiempo de cálculo y la puerta de potencia.
- **La convención de lectura es la de la fase 21 con ADR-0070, y cambia dos cosas:**
  - la convención 3 mide también H4;
  - en freqtrade, los parámetros son los de `buy_params` y `sell_params` si existen (lo que la
    plataforma usa al arrancar). Se aplica también a las fichas de la fase 21.
- **Lo propio de freqtrade:**
  - el ROI neto de comisiones, vela a vela (la lectura principal);
  - las opciones de salida tal como las define el fichero;
  - `custom_stoploss` como trailing, salvo que fije el stop en la entrada;
  - un campo «el original mira el futuro», con patrones commiteados antes.
- **Fichas y grafos:**
  - las fichas siguen el esquema de la fase 15; las escribe un agente sin clave de API y las revisa
    otro modelo, con la discrepancia definida;
  - los grafos los genera el generador determinista de ADR-0061.
- **La medida es descriptiva,** en cripto de antes de 2022 (BTC y ETH de Binance, base M1, 7 días):
  - con costes y ejecución en la apertura siguiente;
  - con la marca de comparable;
  - con el control de beta de ADR-0005 **con veto**;
  - con gemelos donde la media bruta supera el coste;
  - con el azar esperado y las variantes agrupadas en familias.
- **Lo que destaque** (con el umbral que decida Adrián) va al seguimiento hacia delante: como mucho 5,
  una por familia (ADR-0061).
- **La confirmación,** solo si Adrián la decide antes de medir y una sola vez, con el método spot de
  ADR-0069.
- **Los nodos nuevos,** solo si son el único bloqueo de al menos 30 estrategias, cada uno con su ADR.
- **La escalera y el reto pasan a la fase 24** y la operación a la **25** (cambia ADR-0070).

**Consecuencias.**
- §15 de la especificación marca la nueva fase y la numeración.
- La convención de la fase 21 se actualiza con sus dos cambios.
- Cada estrategia revisada actualiza el catálogo único (`docs/catalogo/`).
