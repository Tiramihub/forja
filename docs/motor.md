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
   una serie con calentamiento empiezan en su primer valor válido, como el `begin` de MT5. Si
   la serie tiene un hueco en medio, vuelven a calentar después de él (ADR-0032).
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
| Barra de llenado de una límite | Solo cuenta el stop: el extremo favorable pudo llegar antes del llenado, así que el objetivo, el parcial y el breakeven esperan a la barra siguiente |
| Gaps | Un stop o un objetivo saltado se ejecuta en la apertura del gap. En la barra de entrada se usa el nivel |
| Órdenes stop y límite | La compra stop se toca con el ask y la venta stop con el bid. Con gap, el relleno es en la apertura. OCO: la primera que toque cancela la otra; si las dos se tocan en la misma barra, por defecto se descartan (`oco_ambiguo`). Una orden cuyo nivel ya está cruzado al colocarla se llena en la apertura, como la orden a mercado que enviará el EA |
| Cancelación | `fin_dia` (al empezar otro día del bróker), `nunca` o `barras` |
| Slippage | Por defecto, un cuarto del spread de apertura de la barra base (`spread`, ADR-0034; un spread negativo cuenta como 0). También fijo en puntos, aleatorio con `PCG64` y la semilla, o una fracción del ATR. Va en contra en las entradas y en las salidas a mercado o por stop (también el parcial y el fin de datos); no en las límite ni en el objetivo, ni en el stop out, que ya liquida al peor precio de la barra (ADR-0033) |
| Comisión | Por lote o % del nominal, ida y vuelta (ficha) |
| Swap | Por noche del bróker con la posición abierta (días con datos), con el triple en el día de la ficha. **Una salida en la apertura de la primera barra de un día no paga esa noche** (ADR-0011) |
| Conversión | Con la apertura de cada barra base, que es lo que se conoce cuando el motor la usa (tamaño de la entrada). El propio símbolo convierte si su divisa base es la de la cuenta (USDJPY: 1/apertura). Si no, hace falta la serie de conversión, también a la apertura: la del par del almacén, con el último valor conocido en cada barra. Todos los flujos la buscan, y el manifiesto dice qué par y qué dataset se usaron (ADR-0028) |
| Bróker | Lote mínimo, máximo y paso (por debajo del mínimo: rechazo). El stop se ajusta al nivel mínimo. Hay margen con el apalancamiento de la cuenta y stop out, medido con el peor precio de la barra (mínimo bid de los largos, máximo ask de los cortos) y liquidado a ese precio: es lo conservador |
| Salidas | Stop fijo, por ATR o por %; objetivo fijo, por ATR o en R; trailing por ATR (con el cierre de cada barra de la estrategia; solo se acerca); breakeven; cierre parcial; tiempo (N barras o fin del día); señal contraria; cierre del viernes |
| Riesgo | Lote fijo, % del capital o dinero fijo. Los dos últimos necesitan stop |
| Stop u objetivo sin valor | Un stop o un objetivo por ATR en el calentamiento no tiene distancia: no se entra y queda el evento «orden sin nivel» |

**Cuenta por defecto** (`Config`):
- 10.000 USD;
- apalancamiento 1:100;
- stop out al 50 %;
- slippage de un cuarto del spread de la barra (ADR-0034);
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
  - las distancias iniciales del stop y del objetivo (NaN sin stop, infinito sin objetivo),
    que usan los gemelos al azar de la suite;
  - régimen al entrar, vacío hasta la fase 5.
- **Curva de capital** al cierre de cada barra de la estrategia, marcada a mercado.
- **Registro de eventos.** Contiene:
  - lote por debajo del mínimo;
  - margen insuficiente;
  - stop ajustado al nivel mínimo;
  - OCO ambiguo;
  - stop out;
  - orden cancelada;
  - orden sin nivel (también stop u objetivo sin valor);
  - máximo de posiciones;
  - sin casilla libre (más de 256 posiciones o pendientes a la vez).
- **Entradas arbitrarias en lote.** `nucleo.simular_lote` usa la misma `revisar_barra` que
  el motor (ADR-0005), para el azar y el control de beta de la fase 2. `motor.limite_tiempo`
  da la salida por tiempo de cada entrada con la regla de su orden.

## `forja backtest`

```
forja backtest <estrategia.json> --data XAUUSD [--tf H1] [--desde --hasta --dataset]
               [--semilla --capital --slippage spread|fijo|aleatorio|atr --slippage-valor
                --sin-costes]
```

1. **Dataset.** Usa el más reciente del símbolo, o el que diga `--dataset`.
2. **Holdout (ADR-0003).** El corte es **del activo**, común a todos sus timeframes. Se fija
   al importar los datos (o en el primer backtest, si el activo aún no tiene), con el último
   20 % en tiempo de calendario del dataset. El backtest solo usa las barras base que
   terminan antes del corte, y un periodo que empieza dentro del holdout se rechaza.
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

- **Sharpe.** Retornos diarios por día del bróker (el primero, contra el capital inicial), tasa libre de riesgo cero, anualizado
  con 252, 260 o 365 según la clase del activo. La convención va junto a la cifra.
- **Significación.** La p de la t de la expectativa sale de la beta incompleta, sin SciPy.

## Pruebas que lo sostienen

| Prueba | Qué comprueba |
|---|---|
| `tests/unit/test_motor.py` | Escenarios calculados a mano |
| `tests/unit/test_propiedades.py` | Hypothesis: más comisión o swap nunca mejora el resultado; la suma de las operaciones iguala la curva; invertir la señal invierte las operaciones. Y el determinismo bit a bit |
| `tests/lookahead/` | Todos los nodos de series y el motor, cortando los datos en t |
| `tests/golden/` | 14 indicadores contra los nativos de MT5 (< 1e-6), y todos los nodos, también el SAR, contra el EA en el tester (ADR-0029) |
| `tests/oraculo/` | T12, T13 y T34 de la nota 86: las 5.543 operaciones idénticas (ADR-0011). Es local, porque necesita los datos |
| `tests/perf/` | 60.000 barras H1 sobre la base M15 en menos de 0,2 s (unos 0,035 s en el PC) |

## Diferencias conocidas con MT5 (paridad de la fase 3)

La revisión del cierre de la fase 1 dejó anotadas estas diferencias. No dan ventajas falsas
en el backtest. La fase 3 las midió con las 20 estrategias de referencia (`docs/mql.md`):
ninguna rompe la coincidencia de operaciones, y las que mueven el neto están en el ADR-0030.

**Medidas en la fase 3 (`Config.como_tester`, solo para la paridad):**
- el tester llena stops y objetivos en su nivel aunque haya gap: el motor sale en la apertura, que
  es lo que pasa en vivo;
- MetaQuotes-Demo no deja operar XAUUSD a las 23:00 del servidor aunque haya barras: el backtest
  normal no lo modela, y queda como decisión abierta;
- el `iSAR` del tester difiere del de una pasada: el motor sigue al del tester (ADR-0029).

**Anotadas en la fase 1:**

- el swap se cobra en la apertura del día siguiente y la comisión, entera, a la salida;
- el nivel mínimo de stops se mide desde el precio de entrada, no desde el bid o el ask del
  momento;
- el MAE y el MFE de la barra de llenado de una pendiente incluyen la parte previa al
  llenado;
- la curva de capital se marca al cierre de las barras de la estrategia, no tick a tick;
- un capital negativo tras un gap no se trunca a cero (no hay protección de saldo negativo);
- una límite que se llena con gap a favor se llena en la apertura, mejor que su nivel.
