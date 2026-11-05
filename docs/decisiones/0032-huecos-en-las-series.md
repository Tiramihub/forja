# ADR-0032: un hueco en una serie no apaga el indicador

**Fecha:** 2026-11-05. **Estado:** aceptada.

**Contexto.**
- Un nodo de división da NaN cuando el divisor es 0: `(close - low) / (high - low)` en una barra
  plana, que en M1 no es rara.
- El motor aplicaba el indicador desde el primer valor válido de su entrada. La SMA se calcula con
  una suma acumulada, y la EMA, la SMMA y el RSI son recursivos: un solo NaN en medio los dejaba en
  NaN hasta el final de los datos, y la estrategia dejaba de operar sin decir nada.
- El EA no tiene este caso: un indicador sobre un nodo de matemática no se exporta (el generador lo
  rechaza), así que solo afecta a la investigación en el motor.

**Decisión.** El indicador se aplica a cada tramo seguido de valores válidos: después de un hueco,
vuelve a calentar como al principio.

**Consecuencias.**
- `MOTOR_VERSION` pasa a 0.0.3. Solo cambian los resultados de los grafos con un indicador sobre
  una serie con huecos en medio. Las pruebas ya registradas no se recalculan y siguen contando.
- Cómo arranca tras el hueco es una decisión de Forja: no hay referencia de MT5 con la que comparar.
