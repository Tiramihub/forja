# Fase 23: la convención de lectura (commiteada antes de leer ninguna estrategia)

2026-11-29. La aplican el agente que escribe las fichas y el que las revisa. **No cambia después de
leer.** Es la de la fase 21 (`docs/redes21/convenciones.md`), con el cambio de ADR-0070, más lo que
sigue (ADR-0071).

## 1. Los cambios de la convención de la fase 21 (ADR-0071)

- **Convención 3:** sin temporalidad declarada en ninguna parte (ni el fichero ni su configuración), se
  mide en M5, M15, H1, **H4** y D1. Cada una cuenta como una prueba.
- **Convención 5, en freqtrade:** los parámetros son los que la plataforma usa al arrancar.
  - Si el fichero define `buy_params` o `sell_params` (o su fichero `.json` de hyperopt), esos valores
    pisan los valores por defecto de cada parámetro.
  - Si no, los valores por defecto.
  - Es **una sola lectura,** no dos. Se aplica también a las 20 fichas de la fase 21.

## 2. freqtrade

Según la documentación de freqtrade (backtesting, stoploss y estrategia):

- **ROI** (`minimal_roi`):
  - se compara con el beneficio neto de comisiones;
  - el objetivo en precio es entrada × (1 + roi) × (1 + f) / (1 − f), con f la comisión del exchange
    (0,1 % por lado en Binance);
  - **escalonado:** dos lecturas. La principal es **vela a vela en la temporalidad de la estrategia**,
    como lo aplica el backtest de freqtrade con el que el autor publica sus cifras;
  - un ROI de 0 en el minuto N cierra en la primera vela con beneficio neto ≥ 0 desde N;
  - un ROI de un solo tramo en «0» es un objetivo fijo en %.
- **Stop** (`stoploss`): porcentaje negativo del precio de entrada.
- **Trailing:**
  - `trailing_stop` con `trailing_stop_positive`, `trailing_stop_positive_offset` y
    `trailing_only_offset_is_reached`;
  - es una pieza que falta si no la cubre `salida.trailing_atr`. No la cubre: el trailing de freqtrade
    es en %.
- **`custom_stoploss`** (solo si `use_custom_stoploss = True`):
  - freqtrade lo recalcula en cada vela y el stop solo sube;
  - es un stop fijo solo si depende únicamente del precio de entrada y de valores de la vela de
    entrada;
  - si no, es un trailing (pieza que falta) o no se puede montar.
- **Salida por señal:**
  - `use_exit_signal` (o `use_sell_signal`; por defecto, verdadero);
  - `exit_profit_only` con `exit_profit_offset`;
  - `ignore_roi_if_entry_signal`;
  - si la señal de entrada y la de salida coinciden en la misma vela, no entra.
- **`custom_exit` / `custom_sell`:** se monta solo si se expresa con nodos que existen; si no, no
  montable con la pieza que falta.
- **No cambian el backtest y no cuentan como pieza:** `startup_candle_count`,
  `process_only_new_candles` y `protections` (el backtest de freqtrade las ignora salvo con
  `--enable-protections`).
- **Pares informativos:**
  - de la misma moneda en otra temporalidad, montables con `datos.otro_timeframe`;
  - de otro activo, fuera (triaje).
- **`can_short`:** si es falso o no está, solo largos.
- **Manda el fichero:** la configuración del autor, que no está, no se supone.

## 3. Las demás plataformas

- **Gekko:** la temporalidad y los parámetros, de su `.toml` hermano si existe. Si no, la convención 3
  y los valores por defecto del código.
- **Zenbot:** la temporalidad es la opción `period` de `getOptions` y los parámetros, sus valores por
  defecto.
- **WolfBot:** la temporalidad es el `candleSize` de su configuración. Si no consta, la convención 3.
- **Jesse:** la temporalidad va en las rutas, fuera del fichero: convención 3. Los parámetros son los de
  `hyperparameters()` por defecto.
- **crypto-trading-bot y las demás:** lo que diga su fichero; si no, la convención 3.

## 4. El activo

- El que declare la estrategia.
- «Cripto» sin más, o una lista de altcoins: **BTC y ETH** (convención 4).
- La medida lleva la **marca de comparable**: freqtrade pensado para una lista de altcoins con
  `max_open_trades` y medido en BTC y ETH sueltos **no es comparable** con lo que dice su autor.

## 5. ¿El original mira el futuro?

Campo obligatorio de la ficha (sí, no o no se sabe), con los patrones de `mira-futuro.md` buscados en
el fichero entero. Un patrón encontrado no es un «sí» automático: el agente dice si de verdad mira el
futuro y el revisor lo comprueba.

## 6. Lo demás

Igual que la fase 21:
- dos lecturas razonables, no montable; con el cambio de ADR-0070, si difieren en una sola pieza y las
  dos se montan, se miden las dos y la principal se elige sin mirar resultados;
- si falta una pieza, no montable;
- solo nodos que existen;
- «lo que dice», tal cual.
