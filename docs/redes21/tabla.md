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
| Estudios académicos de índices y oro (búsqueda propia) | 4 | 3 (4 reglas) | 4 reglas, 7 medidas | 0 |
| Lo que pasa Adrián: canal de YouTube Jack's Backtesting | 24 títulos, 2 transcripciones | 1 (con los nodos de la fase 22) | 1 (2 lecturas) | 0 (antes de costes, sí) |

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

### Cooper, Cliff y Gulen (2008), *Return Differences between Trading and Non-Trading Hours: Like Night and Day* (SSRN 1004081)

- **Regla:** largo en el S&P 500 del cierre (16:00 de Nueva York) a la apertura (9:30) y nada durante
  el día. Grafo: `grafos/ccg-noche.json` (M30; sale con `salida.senal_contraria` en la apertura de las
  9:30).
- **Lo que dice:** en los diez años anteriores a 2008, toda la prima de la bolsa de EE. UU. llega de
  noche; el día da cerca de cero. Lo actualiza la Fed de Nueva York (abajo): 3,6 % al año de noche.
- **Lo que da** (CFD de Dukascopy, ES y NQ, de 2011-09 a 2017; script `medir_noche.py`):

| Activo | Noches | Sin costes, por noche | Con costes, por noche | De ello, financiación | Acierto con costes | Sesión de día con costes | p (noche > día) |
|---|---|---|---|---|---|---|---|
| ES (S&P 500) | 975 | +0,040 % | **−0,029 %** | 0,027 % | 47 % | +0,007 % | 0,90 |
| NQ (Nasdaq 100) | 963 | +0,074 % | **−0,014 %** | 0,029 % | 49 % | −0,012 % | 0,52 |

- **Veredicto:** **lo que dice se reproduce antes de costes** (Sharpe bruto de 1,0 y 1,4). **Con costes
  pierde:** en un CFD, cada noche paga la financiación de los largos (el 5,5 % anual de la ficha), que
  sola se come entre el 40 % (NQ) y dos tercios (ES) de lo que gana la noche, y encima el diferencial.

### Boyarchenko, Larsen y Whelan (2020, revisado en 2022), *The Overnight Drift* (Fed de Nueva York, Staff Report 917)

- **Regla:** largo en el futuro del S&P 500 de 2:00 a 3:00 de Nueva York (la hora en que abre
  Europa). Su variante: de 1:30 a 3:30. Grafos: `grafos/nyfed-deriva-2a3.json` y
  `grafos/nyfed-deriva-130a330.json`. Es dentro de la noche: no cruza el cierre diario y no paga
  financiación.
- **Lo que dice** (ES, de 1998 a 2020): **antes de costes,** 3,75 % al año y Sharpe 1,1. **Ellos
  mismos** añaden que con el diferencial el Sharpe baja a **−0,5** (la variante: de 1,3 a 0,3).
- **Lo que da** (CFD de Dukascopy, de 2011-09 a 2017; solo los días con velas a esas horas, sobre todo
  2013-2015, porque antes de 2017 el CFD casi no cotiza de noche):

| Activo | Regla | Días | Sin costes, por día | Con costes, por día | Sharpe sin costes | Sharpe con costes |
|---|---|---|---|---|---|---|
| ES | 2:00 a 3:00 | 450 | +0,009 % | **−0,035 %** | 1,6 | −6,0 |
| ES | 1:30 a 3:30 | 372 | +0,009 % | **−0,035 %** | 1,0 | −3,9 |
| NQ | 2:00 a 3:00 | 443 | +0,010 % | **−0,081 %** | 1,6 | −13,7 |
| NQ | 1:30 a 3:30 | 392 | +0,012 % | **−0,083 %** | 1,2 | −9,0 |

- **Veredicto:** **comparable** (mismo índice, periodo dentro del suyo). La deriva existe y es la que
  dicen (Sharpe bruto de 1,0 a 1,6), pero es de **una centésima de punto por día** y el diferencial de
  madrugada del CFD, con la comisión, cuesta de cinco a nueve veces eso. Lo mismo que concluyen los autores con el futuro, que
  es más barato.

### Wei (2026), *Who Moves the Price? Trading-Session Return Decomposition and Cross-Session Momentum in Gold and Silver Markets* (SSRN 7257240, 2026-08-13)

- **Lo que dice** (XAU/USD, de 2024-07 a 2026-08, dos años de subida): la sesión de Asia (00:00 a
  08:00 UTC) hace el **77 %** del rendimiento del oro y **es positiva todos los años**. Su estrategia
  de momentum entre sesiones, solo largo, da un Sharpe neto de 1,68 con un coste del 0,02 % por cambio.
- **Lo montable:** la lectura directa, largo en oro de 00:00 a 08:00 UTC (grafo
  `grafos/wei-oro-asia.json`, lote 0,01). La estrategia de momentum tiene dos lecturas (qué sesión
  predice cuál) y el PDF no se puede leer de forma automática (SSRN reserva la minería de textos): no
  montable.
- **Lo que da** (Dukascopy, de 2003-05 a 2017, **años que el autor no vio**; `medir_oro_asia.py`):

| Días | Sin costes, por día | Con costes, por día | Sharpe sin costes | Sharpe con costes | Años positivos sin costes | Otras 8 horas del día, con costes | p (Asia > resto) |
|---|---|---|---|---|---|---|---|
| 3.155 | +0,030 % | **−0,044 %** | 1,0 | −1,4 | **12 de 15** (pierde 2008, 2013 y 2017) | −0,052 % | 0,16 |

- **Veredicto:** **lo que dice se sostiene antes de costes fuera de su muestra:** Asia es la mejor
  sesión del oro también de 2003 a 2017, aunque no todos los años. **Con costes pierde:** la entrada a
  las 00:00 UTC cae poco después de la pausa diaria, con el diferencial ancho, y la operación cuesta
  unas 2,5 veces lo que gana. Su 0,02 % por cambio es un coste de futuro institucional, no de CFD.

### Jack's Backtesting (YouTube, 2026-11-19), CRT en oro D1 (medida en la fase 22)

- **Regla:** doji, barrido del día siguiente con cierre dentro, entrada en contra el tercer día,
  objetivo en la mitad de la primera vela (beneficio/riesgo mínimo 0,5) y salida a los 3 días.
  - Grafos `grafos/crt-oro-d1-a.json` y `crt-oro-d1-b.json`.
  - Se puede montar con los nodos de la fase 22 (ADR-0070).
  - El stop tiene dos lecturas, y se miden las dos. La principal, elegida sin mirar resultados, es la
    **B** (stop detrás del barrido).
- **Lo que dice:** factor de beneficio de 1,40 en 10,5 años, acierto del 52-54 %, gana 6 de 11 años. Es
  la mejor de unas 49.700 variantes.
- **Lo que da** (XAUUSD de 2004 a 2017, años que el autor no usó; `docs/fase22/informe.md`):

| Lectura | Operaciones | Factor sin costes | Factor con costes | Media en R con costes | Acierto | Frente al azar (con costes) |
|---|---|---|---|---|---|---|
| **B (principal)** | 169 | 1,24 | **0,79** | −0,12 | 43 % | percentil 95 |
| A | 220 | 0,96 | 0,34 | −0,61 | 21 % | percentil 30 |

- **Veredicto:** **comparable** (mismo activo y temporalidad, otros años). **Lo que dice se reproduce a
  medias antes de costes,** mejor que el azar, **y con costes pierde.** El stop es pequeño (un 0,4 % del
  precio) y el diferencial de la apertura del día se come unos 0,24 R por operación. Los largos solos
  aguantan (factor 1,27), pero es un reparto mirado después: no cuenta.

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

- **Caminschi y Heaney (2014), *Fixing a leaky fixing* (Journal of Futures Markets).** El precio del
  oro se mueve en los 4 minutos tras el inicio del fixing de Londres de la tarde, y las primeras
  operaciones predicen su dirección. **No montable:** hace falta saber hacia dónde va el fixing (el
  flujo de órdenes del propio fixing), y el fixing cambió en 2015.
- **Jack's Backtesting, los 10 indicadores de TradingView (2026-11-22).** Su propio resultado: los
  10, de serie y con costes, pierden (factor de 0,74 a 0,88), aunque varios ganan antes de comisiones.
  El ganador (LuxAlgo, oro H1, factor 1,25, el mejor de 300) es de TradingView y le faltan nodos
  (`fichas/youtube/jack-sr-rupturas-oro-h1.json`).

- **Bots comunitarios:** les falta el objetivo de beneficio en %, el ADX de Wilder o la medida en M5;
  4 tienen dos lecturas y una mira el futuro (`piloto.md`).
- **QuantConnect:** activos que no hay, carteras entre activos o dos lecturas. Sus propias cifras son
  flojas o se contradicen (`quantconnect.md`).

Resultados sobre datos pasados.
