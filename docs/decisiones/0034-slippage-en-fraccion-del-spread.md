# ADR-0034: el slippage por defecto es una fracción del spread de la barra

**Fecha:** 2026-11-05. **Estado:** aceptada.

**Contexto.**
- El slippage por defecto era 1 punto de la ficha, igual en todos los activos. Medido contra el
  spread mediano de los datos, anteriores al holdout:

  | Activo | Spread mediano | 1 punto, frente al spread |
  |---|---|---|
  | EURUSD | 5 puntos | 20 % |
  | USDJPY | 7 puntos | 14 % |
  | XAUUSD | 36 puntos | 2,8 % |
  | ES | 482 puntos | 0,2 % |
  | GDAXI | 1.644 puntos | 0,06 % |
  | NQ | 2.200 puntos | 0,05 % |

  En los índices, el coste del principio 6 quedaba en nada.
- Adrián pidió el 2026-11-05 un slippage propio para cada activo.
- Forja no tiene datos de ejecuciones reales con los que medir el slippage de cada activo. Lo que sí
  tiene, barra a barra, es el spread, y el deslizamiento crece con él: un mercado poco líquido, o
  una noticia, abren a la vez el spread y el deslizamiento.

**Decisión.**
- **Nuevo modo `spread`, el de por defecto.** El slippage de una barra base es una fracción de su
  spread de apertura (ask − bid). Por defecto, `slippage_valor` es 0,25: un cuarto del spread en
  cada ejecución a mercado o por stop, al entrar y al salir (ADR-0033).
- **Un spread negativo no da slippage a favor:** se toma 0. ES y NQ tienen algunas barras con el ask
  por debajo del bid.
- **El spread es el de los datos,** sin el multiplicador de los escenarios de estrés. El escenario
  «spread ×2» encarece el spread, no el slippage.
- **Los modos `fijo`, `aleatorio` y `atr` siguen.** Con ellos, el valor por defecto de
  `--slippage-valor` es 1, como antes.
- **El escenario «slippage aleatorio» del Monte Carlo cambia de forma.** Ahora multiplica el
  slippage de cada barra por un número al azar entre 0 y 2, con la semilla. Antes eran entre 0 y 2
  puntos, que en un índice no eran nada. La media es la del modelo base, como antes, y le añade la
  variación.
- **El 0,25 no está medido.** Es una elección conservadora para Forex (1,25 puntos en EURUSD, algo
  más que el punto de antes) y razonable en índices (medio tick en ES, unos dos ticks en NQ). Si un
  día hay ejecuciones reales, se mide y se cambia con otro ADR.

**Consecuencias.**
- `MOTOR_VERSION` pasa a 0.0.5. Cambian todos los resultados con costes, y más en los índices. Las
  pruebas ya registradas no se recalculan y siguen contando.
- La paridad y el oráculo no cambian: corren con `slippage_valor = 0`.
- La calibración se repite con este coste y los criterios de §14 se siguen cumpliendo. En los datos
  reales, el neto mediano de las estrategias de referencia baja un 21 % en EURUSD, un 8 % en XAUUSD
  y más de la mitad en GDAXI y NQ, frente al motor 0.0.3. El detalle está en `docs/calibracion.md`.
