# ADR-0030 — La paridad compara con el motor en modo tester; el backtest no cambia

Fecha: 2026-11-04 · Estado: aceptada (respuesta 8 del plan de la fase 3: las diferencias se miden, y
el motor cambia si rompen la paridad, con su ADR). Adrián la revisa al leer el cierre de la fase.

**Contexto.** La primera pasada de las 20 estrategias sobre dos años reveló dos diferencias de
ejecución, ninguna de lógica:

1. **Gaps.** Con «1 minuto OHLC», el tester llena el stop en su nivel aunque el precio salte por
   encima. Ejemplo, EURUSD, reapertura del domingo 2025-05-11: stop en 1,1238, y el precio abre en
   1,11948. El tester cierra en 1,1238. El motor, en 1,11948, que es lo que pasaría en vivo.
2. **Sesiones.** MetaQuotes-Demo da barras de XAUUSD a las 23:00 del servidor, pero rechaza operar
   (`market closed`). El motor operaba en esas barras.

**Decisión.**
- **`Config.como_tester`**, solo para `forja paridad`:
  - los stops y objetivos se llenan en su nivel. También la orden límite que ya estaba puesta,
    aunque el precio abra mejor. La orden stop, al precio del gap, como en el motor, y la límite
    que se pone ya superada, a mercado;
  - el stop o el objetivo que el precio ya ha saltado en la apertura salen antes de que el EA decida
    esa barra, porque el tester los ejecuta antes de llamar al EA;
  - la salida después de medianoche paga esa noche, aunque sea la primera barra del día porque el
    mercado estaba cerrado;
  - la barra con el mercado cerrado, según las sesiones de la ficha, no hace nada: no entra, no
    sale, no toca stops. Las salidas pendientes salen al abrir. Una señal cae, igual que en el EA.
- **Las sesiones de la ficha del bróker** salen de `SymbolInfoSessionTrade`, en la cabecera de la
  exportación.
- **El backtest normal no cambia.** Por defecto, `como_tester` está apagado y todas las barras se
  operan. Da los mismos resultados que antes, byte a byte.

**Por qué no al revés.** Copiar el llenado del tester en todos los backtests daría resultados
mejores que los reales: el gap es un coste de verdad. Lo optimista es el tester, no el motor.

**Consecuencias.**
- La paridad compara lógica con lógica. Lo que el tester no modela hay que seguir teniéndolo en
  cuenta: el resultado del tester es **optimista en los gaps**.
- Sigue sin modelarse en el backtest normal que un bróker cierre a una hora con barras. Un EA que
  decida a las 23:00 del servidor perderá esa señal en vivo, y el backtest con datos de Dukascopy no
  lo ve. Queda como decisión abierta si la ficha debe limitarlo también en el backtest.
- `MOTOR_VERSION` no cambia por esto: nada cambia con `como_tester` apagado.
