# ADR-0033: el slippage también se cobra al salir

**Fecha:** 2026-11-05. **Estado:** aceptada.

**Contexto.**
- La especificación solo dice que hay slippage. El motor lo cobraba al entrar (a mercado y por orden
  stop), y en la salida usaba el precio exacto.
- Un stop que salta es una orden a mercado, y el cierre por tiempo, por viernes, por señal contraria
  o parcial también. En real pagan el mismo deslizamiento que una entrada a mercado, y a menudo más.
  Sin él, cada operación pagaba solo la mitad del coste y el resultado salía optimista.
- Adrián lo decidió el 2026-11-05, tras la revisión del código.

**Decisión.** El slippage de la barra va en contra en toda salida que se ejecuta a mercado:

| Salida | Precio de un largo (un corto, al revés) |
|---|---|
| Stop, también el de breakeven y el trailing | Nivel − slippage; con gap, apertura − slippage |
| Tiempo, viernes y señal contraria | Bid de apertura − slippage |
| Cierre parcial | Nivel − slippage; con gap, apertura − slippage |
| Fin de datos | Bid de cierre − slippage |
| Objetivo | Sin slippage: es una orden límite, como las límite de entrada |
| Stop out | Sin slippage: ya se liquida al peor precio de la barra |

El fin de datos no es una ejecución real, pero se cuenta como cierre a mercado: una posición abierta
no debe salir mejor que una cerrada.

Las simulaciones de la capa 8 (`simular_lote`) cobran lo mismo en sus salidas por stop, tiempo y fin
de datos. Si no, una estrategia real pagaría un coste que su gemelo al azar no paga, y la comparación
la castigaría sin motivo.

**Consecuencias.**
- `MOTOR_VERSION` pasa a 0.0.4. Las pruebas ya registradas no se recalculan y siguen contando. Un
  examen se niega a abrir el holdout con una validación hecha con otro motor (2026-11-05): hay que
  volver a validar antes.
- No toca la paridad ni el oráculo: los dos corren sin slippage, porque el tester y la nota 86
  tampoco lo ponen.
- La calibración mide la ventaja plantada contra el coste real de ida y vuelta (spread y slippage
  al entrar y al salir), y no contra el spread solo. Con esa medida, los criterios de §14 se
  siguen cumpliendo.
- El efecto medido y la calibración repetida con este motor están en `docs/calibracion.md`. En
  EURUSD el neto mediano baja un 5 %; en los índices, casi nada, porque 1 punto de la ficha es
  menos del 0,2 % de su spread.
