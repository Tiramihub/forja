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
| Estudios académicos de cripto (búsqueda propia) | 2 | 1 | 1 | **0** |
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

## Las no montables (con su motivo)

- **Caporale y Plastun (2017), el efecto lunes en Bitcoin.** Comprar el lunes y cerrar al final del
  día. Dicen 60 % de operaciones ganadoras en 245, de 2013 a 2017, aunque solo 2 de sus 5 años sueltos
  son significativos. **No montable en Forja:** el remuestreo quita sábado y domingo, y la entrada en
  la apertura del lunes necesita la señal del domingo (la pieza del calendario de 7 días de la fase
  20).
- **Bots comunitarios:** les falta el objetivo de beneficio en %, el ADX de Wilder o la medida en M5;
  4 tienen dos lecturas y una mira el futuro (`piloto.md`).
- **QuantConnect:** activos que no hay, carteras entre activos o dos lecturas. Sus propias cifras son
  flojas o se contradicen (`quantconnect.md`).

Resultados sobre datos pasados.
