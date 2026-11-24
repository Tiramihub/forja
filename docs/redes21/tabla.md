# Fase 21: lo que dicen / lo que da

Va creciendo con cada fuente. Medido con costes reales, ejecución en la apertura siguiente y sin
mirar el futuro, solo en el descubrimiento (antes de 2018 en divisas, oro e índices; antes de 2022
en cripto). Las fichas están en `fichas/`.

## Resumen hasta hoy (2026-11-24)

| Fuente | Leídas | Montables | Medidas | Aguantan los costes |
|---|---|---|---|---|
| Bots comunitarios (`freqtrade-strategies`, piloto de 20) | 20 | 0 | 0 | — |
| QuantConnect, Strategy Library (las 8 que encajan con los datos) | 8 | 0 | 0 | — |
| *151 Trading Strategies* (índice) | ~150 | 0 | 0 | — |
| Estudios académicos de cripto (búsqueda propia) | 3 | 2 | 2 | **1, sin significación** |
| Lo que pase Adrián | — | — | — | — |

## Las medidas

### De Nicola (2021), *On the Intraday Behavior of Bitcoin* (Ledger, vol. 6)

- **Regla:** apostar contra la vela anterior (corto si cerró arriba, largo si cerró abajo) y salir a la
  vela siguiente. Solo la variante «umbral 0»: las de umbral en σ usan la desviación de toda la serie,
  que mira el futuro, y no son montables. Grafo: `grafos/denicola-contra-vela.json`.
- **Lo que dice:** de +0,02 % a +0,05 % por operación en Bitstamp, de 2015 a 2018, **sin
  comisiones**. Reconoce que las comisiones de las bolsas rondan el 0,1 % por operación.
- **Lo que da** (BTC y ETH en Binance, 2017-09 a 2021; con costes, 0,2 % ida y vuelta de la ficha y un
  diferencial del 0,01 %):

| Activo | Vela | Sin costes, por operación | Con costes, por operación | Acierto con costes |
|---|---|---|---|---|
| BTC | M5 | +0,003 % | −0,220 % | 22 % |
| BTC | M15 | +0,001 % | −0,220 % | 21 % |
| BTC | M30 | +0,016 % | −0,204 % | 28 % |
| BTC | H1 | +0,020 % | −0,196 % | 34 % |
| BTC | H4 | +0,026 % | −0,190 % | 43 % |
| ETH | M5 | −0,001 % | −0,218 % | 16 % |
| ETH | M15 | −0,007 % | −0,224 % | 27 % |
| ETH | M30 | +0,009 % | −0,208 % | 34 % |
| ETH | H1 | +0,017 % | −0,200 % | 39 % |
| ETH | H4 | +0,055 % | −0,162 % | 45 % |

- **Veredicto:** **comparable** (mismo activo, periodo que se solapa). **Lo que dice se reproduce
  antes de costes, y con costes pierde en todas las velas.** El movimiento que aprovecha es de unas
  centésimas de punto, diez veces menos que lo que cuesta entrar y salir. Ni con la comisión de FXIFY
  Crypto (sin comisión, pero con diferencial) quedaría por encima de cero: el bruto máximo es del
  0,055 %.

### Caporale y Plastun (2017), *The Day of the Week Effect in the Crypto Currency Market* (CESifo WP 6716; Finance Research Letters, 2019)

- **Regla:** largo en BitCoin el lunes y cierre al final del día (sin stop). Grafo:
  `grafos/caporale-plastun-lunes.json`.
  - Se mide con el **calendario de 7 días** (ADR-0067; `Calendario(siete_dias=True)`): la señal del
    domingo entra en la apertura del lunes, a las 00:00 UTC, y sale en la del martes.
  - Por defecto, Forja sigue quitando el fin de semana.
- **Lo que dice:** de 2013 a 2017-09, 245 operaciones, **60 % ganadoras** y t = 2,01 en el conjunto.
  Año a año, solo 2015 es significativo; 2014 pierde.
- **Lo que da** (BTC en Binance, de 2017-09 a 2021: casi todo **fuera de la muestra del autor**):

| | Operaciones | Lunes, por operación | Resto de días | Acierto | p (lunes > resto) | Acumulado |
|---|---|---|---|---|---|---|
| Sin costes | 226 | +0,50 % | +0,19 % | 48 % | 0,17 | +144 % |
| Con costes (0,2 % + diferencial) | 226 | **+0,29 %** | −0,02 % | 46 % | 0,18 | **+50 %** |

- **Veredicto:** **comparable** (el mismo activo, después de su muestra).
  - **El lunes sigue rindiendo más que el resto y aguanta los costes,** con +0,29 % por operación y
    +50 % en cuatro años.
  - **Pero no es significativo** (p = 0,18). El acierto del 60 % que prometen **no se repite**: es del
    46–48 %. La ganancia sale de unos pocos lunes muy buenos.
  - Es la única de la fase que queda en positivo con costes. Para confirmarla quedaría el tramo limpio
    del cripto (2022 a 2024-12, unos 150 lunes). Con este efecto y la volatilidad de BTC, la potencia
    sería muy baja (t esperado ≈ 0,8).

## Las no montables (con su motivo)

- **Shen, Urquhart y Wang (2021), *Bitcoin intraday time-series momentum* (Financial Review, en línea
  el 2021-09-16).** El signo de la primera media hora predice la última (cierre a las 17:00 «EST»).
  - **Lo que dice:** Sharpe de 0,65 a 1,72 y acierto del 52 al 58 %, de 2013 a 2020, en cinco bolsas.
    **Ellos mismos** calculan el punto de equilibrio de costes: **3, 7 y 10 puntos básicos** sin
    apalancamiento.
  - **No montable:**
    - la apertura de cada bolsa se fija por su volumen (de 9:00 a 9:40), y Binance no está entre ellas;
    - «EST» tiene dos lecturas (con o sin horario de verano).
  - **Aun sin medirla, su propio artículo responde:** Binance cobra unos 20 puntos básicos ida y
    vuelta, de dos a siete veces su punto de equilibrio. Es el caso De Nicola otra vez: la ventaja
    existe y es más pequeña que lo que cuesta.

- **Bots comunitarios:** les falta el objetivo de beneficio en %, el ADX de Wilder o la medida en M5;
  4 tienen dos lecturas y una mira el futuro (`piloto.md`).
- **QuantConnect:** activos que no hay, carteras entre activos o dos lecturas. Sus propias cifras son
  flojas o se contradicen (`quantconnect.md`).

Resultados sobre datos pasados.
