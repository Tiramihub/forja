# Papel hacia delante: el efecto lunes de Bitcoin (registro previo)

2026-11-24. Lo pide Adrián tras la tabla de la fase 21. Usa la capacidad de papel de ADR-0068 para
una regla de un solo activo. Se commitea **antes** de congelar.

## Por qué

En la fase 21, el efecto lunes de Bitcoin (Caporale y Plastun, 2017) fue la única regla que aguantó
los costes fuera de la muestra de sus autores: +0,29 % por lunes de 2017-09 a 2021. Pero no fue
significativo (p = 0,18). Los datos que llegan desde ahora no los ha visto nadie.

## Lo que se congela

- **Regla:** `docs/redes21/grafos/caporale-plastun-lunes.json`, sin cambios. Largo en BTC en la
  apertura del lunes (00:00 UTC) y cierre en la del martes. Sin stop.
- **Datos:** velas D1 cerradas de Binance (`data-api.binance.vision`), BTCUSDT, calendario de 7 días
  (ADR-0067), guardadas en la carpeta del papel. Una vela revisada para la actualización.
- **Costes:**
  - los de la ficha de Binance al contado: 0,2 % ida y vuelta;
  - más un diferencial del 0,01 % (el relativo de `forja papel`);
  - son un mínimo: si Adrián consigue los reales de su bróker, el veredicto usa el mayor.
- **Primer lunes medido:** el siguiente a la congelación.
- **Referencia (ADR-0005, la regla es de un solo lado):** el resto de días de la semana (martes a
  domingo) con la misma operación de un día y los mismos costes, en el mismo tramo.
- **Veredicto:** la media de los lunes netos frente a la del resto de días (t de Welch, una cola).
  - **Verificada** si p < 0,01 con 52 lunes, o si p < 0,04 con 104 (Bonferroni: error total ≤ 0,05).
  - Ninguna otra mirada cuenta.

## Lo que se puede esperar, dicho antes

**La potencia es muy baja.** Con el efecto medido (+0,26 % frente al resto de días) y la volatilidad
de BTC (alrededor del 4 % diario), el t esperado a los 104 lunes es de alrededor de 0,6. Lo más
probable es que no haya veredicto: el papel sirve para ver si el lunes sigue por delante con datos
nuevos, no como prueba fuerte. No cuesta dinero.

Resultados sobre datos pasados.

## Congelado

- **Carpeta:** `data_store/resultados/papel-regla-8ec0ed1902fa014f/` (fuera de git).
- **Código:** `03b05b3` (`forja papel-regla nuevo docs/redes21/grafos/caporale-plastun-lunes.json --data BTCUSDT`).
- **Primer lunes medido:** 2026-11-30. Verdicto con 52 lunes (hacia 2027-11-22) y con 104 (hacia 2028-11-20).
- **Cada lunes:** `uv run forja papel-regla`, dentro de la tarea semanal.
