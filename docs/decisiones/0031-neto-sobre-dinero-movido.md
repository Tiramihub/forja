# ADR-0031 — La diferencia de neto también se mide sobre el dinero movido

Fecha: 2026-11-04 · Estado: aceptada (Adrián: «Sí, con el 1 %»)

**Contexto.**
- §11 pedía menos del 5 % de diferencia en el beneficio neto.
- Con un neto cercano a 0, ese porcentaje mide poco: unos céntimos lo disparan. En la suite de
  referencia, la estrategia 09 daba un 64,92 % por 1,69 de diferencia en 351 posiciones, y la 04 un
  40,09 % por 6,21 en 376.
- Las cuatro que fallaban (04, 06, 09 y 14) coincidían en más del 99,7 % de las posiciones.

**Decisión.** El neto cumple si se da **cualquiera** de estas dos condiciones:
- la diferencia es menor del 5 % del neto, como hasta ahora;
- la diferencia es de hasta el **1 % del dinero movido**: la suma de |neto| de cada posición en MT5.

El ≥ 95 % de operaciones coincidentes sigue siendo obligatorio en todos los casos.

**Medido con la suite de referencia:**

| Estrategia | Diferencia | Dinero movido | Sobre el neto | Sobre lo movido |
|---|---|---|---|---|
| 04 MACD | 6,21 | 10.080,72 | 40,09 % | 0,06 % |
| 06 parcial | 52,54 | 6.186,37 | 41,86 % | 0,85 % |
| 09 CCI | 1,69 | 5.287,96 | 64,92 % | 0,03 % |
| 14 rango | 30,80 | 9.810,50 | 7,35 % | 0,31 % |

**Consecuencias.**
- El criterio es más laxo. En una estrategia que mueve mucho y gana poco, cabe una diferencia grande
  frente a su neto: con 100.000 movidos y 1.000 de neto, una diferencia de 900 cumple. Por eso el
  reporte da siempre las dos cifras, y hay que mirarlas si el neto decide algo.
- **La 06 queda cerca del límite** (0,85 %), y su diferencia es real: el EA cierra el parcial más
  lejos del nivel que el motor. Cumplir el criterio no quita esa diferencia.
- Un resultado de paridad anterior no se recalcula solo: `paridad.json` guarda su `pasa`.
