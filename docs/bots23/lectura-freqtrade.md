# Fase 23, parte B: qué significan los parámetros de freqtrade (commiteado antes del código)

2026-11-29. Sale de la documentación estable de freqtrade, leída ese día: `configuration`, `stoploss`,
`strategy-customization` y `backtesting` en freqtrade.io/en/stable. **El significado de los
parámetros es el de freqtrade. La ejecución dentro de la vela es la de Forja** (§7 de la
especificación, ADR-0072, decisión 1). Al final se dice dónde difieren.

## Lo que significan

- **`minimal_roi`:**
  - las claves son minutos desde que se abrió la operación;
  - el valor es el beneficio mínimo, **con comisiones**, para salir, independiente de la señal de
    salida;
  - `"<N>": 0.0` sale tras N minutos si el beneficio no es negativo;
  - `"<N>": -1` fuerza la salida tras N minutos, gane o pierda (es una salida por tiempo).
- **`stoploss`:**
  - pérdida como fracción que dispara la venta;
  - incluye comisiones, pero se coloca exactamente a ese porcentaje por debajo de la entrada.
- **Trailing:**
  - `trailing_stop` mueve el stop para que quede siempre a `stoploss` del precio más alto observado.
  - `trailing_stop_positive`: una vez alcanzado el beneficio de `trailing_stop_positive_offset` (0 por
    defecto), el stop pasa a estar a esa otra distancia del máximo. Antes de alcanzarlo, se usa
    `stoploss`.
  - Con `trailing_only_offset_is_reached`, el stop no se mueve hasta alcanzar el desplazamiento.
    Hasta entonces queda en `stoploss`.
- **Salida por señal:**
  - `use_exit_signal` (antes `use_sell_signal`; por defecto, verdadero) activa la columna de salida;
  - `exit_profit_only` (antes `sell_profit_only`; por defecto, falso) con `exit_profit_offset` (antes
    `sell_profit_offset`; por defecto, 0): la señal de salida solo actúa por encima de ese beneficio;
  - `ignore_roi_if_entry_signal` (antes `ignore_roi_if_buy_signal`; por defecto, falso): no sale
    mientras la señal de entrada siga activa, y manda sobre el ROI y la señal de salida.
- **Señales en conflicto:** si la entrada y la salida están a la vez en la misma vela, freqtrade **no
  entra**.
- **`can_short`:** falso por defecto (solo largos).
- **Entrada:** en la apertura de la vela siguiente; la salida por señal, en la apertura de la
  siguiente a la señal.
- **Parámetros de hyperopt:** la documentación leída no lo dice; queda la regla de la convención de la
  fase 23 (`buy_params` y `sell_params` pisan los valores por defecto).

## Cómo lo monta Forja

| freqtrade | Forja |
|---|---|
| `minimal_roi` con valores ≥ 0 | `salida.roi` (`neto` = sí); el escalón vigente en la barra k es el de mayor minutos con apertura de k ≥ entrada + minutos |
| `"<N>": -1` | `salida.roi` con −1 en ese escalón (sale en esa barra a cualquier precio), o `salida.tiempo` si es el único |
| `stoploss` | `salida.stop_pct` |
| `trailing_stop` (solo con `stoploss`) | `salida.trailing_pct` con `pct` = la del stop, `activar_pct` 0 |
| `trailing_stop_positive` y su desplazamiento | `salida.trailing_pct` con `pct` = `trailing_stop_positive` y `activar_pct` = el desplazamiento |
| `trailing_only_offset_is_reached` | `solo_tras_activar` = sí |
| señal de salida con `exit_profit_only` | `salida.senal_con_beneficio` con `margen_pct` = `exit_profit_offset` |
| señal de salida sin esa opción | `salida.senal_contraria` |
| `ignore_roi_if_entry_signal` | `mantener` de `salida.roi` = la señal de entrada |
| señales en conflicto | el generador: entrada = entrada y no salida |

## Dónde difiere la ejecución (por eso «Forja es más prudente»)

El backtest de freqtrade, según su documentación, hace lo siguiente. Forja hace lo de §7:

| freqtrade | Forja |
|---|---|
| El trailing se mueve con el **máximo** de la vela y el mínimo de esa misma vela ya usa el stop movido | Se mueve con el **cierre** de la barra de la estrategia y actúa desde la siguiente |
| El stop sale **exactamente al precio del stop** aunque el mínimo esté por debajo | Un hueco sale en la apertura, y el stop paga el deslizamiento |
| La salida por señal va antes que el stop en la misma vela | El stop va primero, salvo en el modo de paridad con el tester |
| El ROI se compara con el máximo y sale al precio del ROI, revisado en la vela de la estrategia | El objetivo se revisa con la base M1, y si toca a la vez el stop, gana el stop |
| En la vela de entrada, el trailing supone el desplazamiento mínimo | El trailing no se mueve en la barra de entrada |
| Sin deslizamiento | Deslizamiento de un cuarto del diferencial (ADR-0034) |

Ninguna diferencia puede hacer que Forja dé más que freqtrade con la misma regla y los mismos datos.
