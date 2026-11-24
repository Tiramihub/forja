# Rescate de las binarias candidatas con ejecución real (fase 19)

2026-11-24. Guion: `docs/fase19/rescate.py`, salida en `rescate.json`.
- Entran las **73 hipótesis** que ya habían pasado un descubrimiento:
  - 53 de las dos campañas binarias de las fases 10 y 11 (contrato 3);
  - 20 del banco de la fase 15 (contrato 4).
- Todas se miden **antes del corte** de su activo, en tramo ya visto: no se ha abierto ningún holdout.
- Cada medida queda en el registro.

**Ejecución degradada:** entrar 1 minuto tarde y pagar medio diferencial en contra (ADR-0066). Con
pago del 80 %, el equilibrio es el 55,6 %.

## Resultado: 0 de 73 sobreviven

| | Al precio exacto | Con ejecución degradada |
|---|---|---|
| Mediana de las 73 | **57,4 %** | **41,9 %** |
| La mejor con ejecución degradada | EURNZD M5 (regla del banco, CALL de 5 barras): 59,2 % | **51,1 %** |
| Por encima del equilibrio con ejecución degradada | — | **0** |

**Las dos que llegaron a confirmarse:**

| Regla | Al precio exacto | Degradada |
|---|---|---|
| AUDJPY M15, PUT los jueves (3 barras) | 63,8 % | **41,0 %** |
| AUDNZD M5, tras una barra grande a la baja con RSI < 30 (3 barras) | 60,5 % | **44,2 %** |

## Por qué

- **Todas las candidatas son de vencimiento corto:** 66 de las 73 son de M5, con 1 a 5 barras (de 5 a 25
  minutos).
- **Las que llegaron a confirmarse:**
  - **AUDJPY de los jueves** entra en la primera barra del día del bróker, el cambio de día a las
    17:00 de Nueva York, cuando el diferencial es más ancho. Su ventaja era el precio de esa barra.
  - **AUDNZD** acierta el signo de movimientos más pequeños que medio diferencial.
- **El resto pierde 10–20 puntos con la ejecución degradada.** Lo que medían era sobre todo la
  reversión dentro de la propia barra al precio exacto de su apertura, y nadie puede entrar a ese
  precio.

## Qué cambia

- **Las campañas binarias de vencimiento corto quedan descartadas tal como se hicieron.** Una binaria
  nueva tiene que pasar la ejecución degradada desde el descubrimiento, no solo en el examen: es la
  regla de ADR-0066 aplicada a la búsqueda.
- **Una búsqueda binaria con sentido** pediría vencimientos más largos (de 30 minutos a varias horas),
  donde medio diferencial es pequeño frente al movimiento, y efectos con mecanismo fuera del cambio de
  día. **Tokio es el único que cumple las dos cosas** y está pendiente del estudio con ticks.

Resultados sobre datos pasados.
