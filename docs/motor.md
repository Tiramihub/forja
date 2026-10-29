# Motor de backtest (Fase 1)

Código: `core/engine/` (mercado, series, compilar, núcleo y motor), `core/metrics/`,
`core/flujos/backtest.py` y `core/reportes/`. Comando: `forja backtest`.

## Cómo se ejecuta un grafo

1. **Mercado** (`mercado.py`).
   - Toma la serie base del dataset (M15, o M1 en ES y NQ), sin las barras del fin de
     semana del bróker.
   - La agrega al timeframe de la estrategia, alineada al reloj del bróker
     (`docs/datos.md`).
   - Una barra sin ask se rellena con bid + spread (o el spread de la última barra con ask, o
     un spread fijo). La divisa de beneficio se pasa a la de la cuenta (USD) barra a barra.
2. **Series** (`series.py`). Cada nodo de series es una función pura de arrays sobre las
   barras de la estrategia, y se evalúa en orden topológico. Los indicadores que reciben
   una serie con calentamiento empiezan en su primer valor válido, como el `begin` de MT5.
3. **Compilación** (`compilar.py`). Las órdenes, salidas y riesgo del grafo se traducen a
   los arrays del núcleo. No hay lógica duplicada a mano (principio 7).
4. **Núcleo** (`nucleo.py`). Un bucle Numba, sin `fastmath`, sobre la **serie base**.
   - Una señal al cierre de la barra j de la estrategia se ejecuta en la apertura de la
     barra base `i1[j]`, la primera tras su cierre: sin lookahead.
   - Las órdenes con `colocacion = inicio_dia` se deciden en la apertura de la primera barra
     de cada día con la última barra cerrada, como un EA que actúa en el primer tick del
     día. Así no dependen de que exista la barra que cierra el día por calendario, que falta
     tras un cierre anticipado.

## Modelo de ejecución (§7)

| Regla | Cómo |
|---|---|
| Precios | Largos al ask y salida al bid; cortos al revés. Señales sobre bid por defecto; `precio_medio` para usar (bid+ask)/2 |
| Stop y objetivo en la misma barra | Cuenta el stop |
| Gaps | Un stop o un objetivo saltado se ejecuta en la apertura del gap. En la barra de entrada se usa el nivel |
| Órdenes stop y límite | La compra stop se toca con el ask y la venta stop con el bid. Con gap, el relleno es en la apertura. OCO: la primera que toque cancela la otra; si las dos se tocan en la misma barra, por defecto se descartan (`oco_ambiguo`) |
| Cancelación | `fin_dia` (al empezar otro día del bróker), `nunca` o `barras` |
| Slippage | Fijo (por defecto, 1 punto), aleatorio con `PCG64` y la semilla, o una fracción del ATR. Va en contra en las entradas a mercado y por stop; no en las límite |
| Comisión | Por lote o % del nominal, ida y vuelta (ficha) |
| Swap | Por noche del bróker con la posición abierta (días con datos), con el triple en el día de la ficha. **Una salida en la apertura de la primera barra de un día no paga esa noche** (ADR-0011) |
| Conversión | Con el par a la misma hora. El propio símbolo convierte si su divisa base es la de la cuenta (USDJPY). Si no, hace falta la serie de conversión |
| Bróker | Lote mínimo, máximo y paso (por debajo del mínimo: rechazo). El stop se ajusta al nivel mínimo. Hay margen con el apalancamiento de la cuenta y stop out |
| Salidas | Stop fijo, por ATR o por %; objetivo fijo, por ATR o en R; trailing por ATR (con el cierre de cada barra de la estrategia; solo se acerca); breakeven; cierre parcial; tiempo (N barras o fin del día); señal contraria; cierre del viernes |
| Riesgo | Lote fijo, % del capital o dinero fijo. Los dos últimos necesitan stop |

**Cuenta por defecto** (`Config`):
- 10.000 USD;
- apalancamiento 1:100;
- stop out al 50 %;
- slippage fijo de 1 punto;
- semilla 0.

`--sin-costes` quita el spread, la comisión, el swap y el slippage, y el reporte lo marca
en rojo.

## Salidas del motor

- **Operaciones.** Cada una tiene:
  - entrada y salida (ts e índice base), dirección, lotes y precios;
  - motivo: tiempo, stop, objetivo, señal contraria, viernes, stop out, fin de datos o
    parcial;
  - bruto, comisión, swap y neto (en la divisa de la cuenta);
  - MAE y MFE (en precio), noches, R y riesgo;
  - régimen al entrar, vacío hasta la fase 5.
- **Curva de capital** al cierre de cada barra de la estrategia, marcada a mercado.
- **Registro de eventos.** Contiene:
  - lote por debajo del mínimo;
  - margen insuficiente;
  - stop ajustado al nivel mínimo;
  - OCO ambiguo;
  - stop out;
  - orden cancelada;
  - orden sin nivel;
  - máximo de posiciones.
- **Entradas arbitrarias en lote.** `nucleo.simular_lote` usa la misma `revisar_barra` que
  el motor (ADR-0005), para el control de beta de la fase 2.

## `forja backtest`

```
forja backtest <estrategia.json> --data XAUUSD [--tf H1] [--desde --hasta --dataset]
               [--semilla --capital --slippage fijo|aleatorio|atr --slippage-valor --sin-costes]
```

1. **Dataset.** Usa el más reciente del símbolo, o el que diga `--dataset`.
2. **Holdout (ADR-0003).** Si el activo y el timeframe no tienen corte, lo fija (el último
   20 % en tiempo de calendario del dataset). El backtest se detiene en el corte, y un
   periodo que empieza dentro del holdout se rechaza.
3. **Ejecución.** Ejecuta, calcula las métricas y **registra la prueba**. Repetir
   exactamente el mismo backtest devuelve la misma prueba y no suma a la N.
4. **Resultados.** Escribe en `data_store/resultados/<clave>/`:
   - `operaciones.parquet` y `retornos.parquet`;
   - `metricas.json`;
   - `manifest.json`, que verifica contra el almacén y el registro;
   - `reporte.html`, autocontenido, con ECharts incrustado y las pestañas del Runner de
     StratOS (Resumen, Curva de equity, Regímenes, Operaciones, Análisis, Riesgo,
     Montecarlo).

## Métricas (`core/metrics/metricas.py`)

Están todas las de §7, más VaR y CVaR al 95 % diarios (ADR-0019).

- **Sharpe.** Retornos diarios por día del bróker, tasa libre de riesgo cero, anualizado
  con 252, 260 o 365 según la clase del activo. La convención va junto a la cifra.
- **Significación.** La p de la t de la expectativa sale de la beta incompleta, sin SciPy.

## Pruebas que lo sostienen

| Prueba | Qué comprueba |
|---|---|
| `tests/unit/test_motor.py` | Escenarios calculados a mano |
| `tests/unit/test_propiedades.py` | Hypothesis: más comisión o swap nunca mejora el resultado; la suma de las operaciones iguala la curva; invertir la señal invierte las operaciones. Y el determinismo bit a bit |
| `tests/lookahead/` | Todos los nodos de series y el motor, cortando los datos en t |
| `tests/golden/` | Los 15 indicadores contra los nativos de MT5 (< 1e-6) |
| `tests/oraculo/` | T12, T13 y T34 de la nota 86: las 5.543 operaciones idénticas (ADR-0011). Es local, porque necesita los datos |
| `tests/perf/` | 60.000 barras H1 sobre la base M15 en menos de 0,2 s (unos 0,035 s en el PC) |
