# Fase 21, paso 0: las 20 fichas piloto (freqtrade, `berlinguyinca/`)

2026-11-24. Fuente: `freqtrade/freqtrade-strategies` (GPL-3.0), clonada y leída como texto; no se ejecutó nada.
Son las 20 primeras de la carpeta `user_data/strategies/berlinguyinca/` por orden ASCII. Convención aplicada:
`docs/redes21/convenciones.md`. Fichas: `docs/redes21/fichas/piloto/<Nombre>.json`.

**Resultado: 0 de 20 montables, 0 pruebas.** El bloqueo común es el ROI de freqtrade (`minimal_roi`): Forja
tiene stop en % (`salida.stop_pct`) pero ningún objetivo en % del precio de entrada, ni escalonado por tiempo.

## Tabla

| # | Estrategia | Montable | Motivo corto | Temporalidad | Fecha (último commit) |
|---|---|---|---|---|---|
| 1 | ADXMomentum | no | ROI de un tramo; ADX de Wilder | 1h | 2022-07-10 |
| 2 | ASDTSRockwellTrading | no | ROI escalonado (el resto sí se compone) | 5m | 2022-07-10 |
| 3 | AdxSmas | no | ROI de un tramo; ADX de Wilder | 1h | 2022-07-10 |
| 4 | AverageStrategy | no | ROI de un tramo (el resto sí) | 4h | 2022-07-10 |
| 5 | AwesomeMacd | no | ROI de un tramo (el resto sí) | 1h | 2022-07-10 |
| 6 | BbandRsi | no | ROI de un tramo (el resto sí) | 1h | 2022-07-10 |
| 7 | BinHV27 | no | ROI de un tramo; ADX/DI de Wilder | 5m | 2022-07-10 |
| 8 | BinHV45 | no | Ambigua (parámetros 30/30/30 frente a buy_params 7/17/25); ROI de un tramo | 1m | 2022-07-10 |
| 9 | CCIStrategy | no | ROI de un tramo; Chaikin con relleno a 0; remuestra a 5 min con interpolación (mira el futuro) | 1m | 2022-07-10 |
| 10 | CMCWinner | no | ROI escalonado; CMO | 15m | 2022-07-10 |
| 11 | ClucMay72018 | no | ROI de un tramo (el resto sí) | 5m | 2022-07-10 |
| 12 | CofiBitStrategy | no | ROI escalonado; ADX de Wilder | 5m | 2022-07-10 |
| 13 | CombinedBinHAndCluc | no | ROI de un tramo; salida por señal solo en beneficio | 5m | 2022-07-10 |
| 14 | DoesNothingStrategy | no | Sin regla de entrada (esqueleto) | 5m | 2026-02-26 |
| 15 | EMASkipPump | no | Ambigua (ROI 10 % en el código, 100 % en el comentario); ROI de un tramo | 5m | 2022-07-10 |
| 16 | Freqtrade_backtest_validation_freqtrade1 | no | ROI escalonado (el resto sí) | 1h | 2022-07-10 |
| 17 | Low_BB | no | Ambigua (salida con `.loc[()]`, docstring distinto del código); ROI escalonado irregular | 1m | 2025-12-01 |
| 18 | MACDStrategy | no | Ambigua (CCI -50/100 frente a -48/687); ROI escalonado | 5m | 2022-07-10 |
| 19 | MACDStrategy_crossed | no | ROI escalonado (el resto sí) | 5m | 2022-07-10 |
| 20 | MultiRSI | no | ROI de un tramo; remuestra a 10 y 40 min con fusión (código de `technical`, no leído) | 5m | 2026-08-05 |

Primer commit de todas: 2018-06-27, salvo MACDStrategy_crossed (2019-07-11). Los últimos commits de 2022-07-10
son la migración de interfaz de freqtrade; los de 2025-12, 2026-02 y 2026-08 son arreglos de compatibilidad.
Ninguna trae cifra de rendimiento: «lo que dice» es «sin cifra» en las 20 (CombinedBinHAndCluc dice sin números
cuál es la mejor configuración de `max_open_trades`; AverageStrategy dice que no rinde bien).

## Recuento

- **Montables: 0 de 20.** **Pruebas que suman: 0.**
- **Piezas que faltan, por veces** (una ficha puede tener varias):

| Veces | Pieza |
|---|---|
| 12 | ROI de un tramo (objetivo en % del precio de entrada) |
| 7 | ROI escalonado por tiempo |
| 4 | ADX/+DI/-DI de Wilder (el nodo de Forja es el de MT5, suavizado EMA 2/(n+1)) |
| 1 | Chaikin Money Flow con relleno a 0 de la división por rango cero (CCIStrategy) |
| 1 | Remuestra a 5 min con interpolación temporal, que usa el futuro (CCIStrategy) |
| 1 | Remuestra a 10 y 40 min con fusión a las velas de 5 min (MultiRSI) |
| 1 | CMO (CMCWinner) |
| 1 | Salida por señal solo en beneficio, `exit_profit_only` (CombinedBinHAndCluc) |
| 1 | Regla de entrada (DoesNothingStrategy) |

- **Ambigüedades que bloquean por sí solas (convenciones 1 y 5): 4.** BinHV45, EMASkipPump, Low_BB y MACDStrategy.
- **Lo que se desbloquearía con nodos de ROI** (ese nodo no se construye en esta fase): 7 fichas quedarían solo
  con ese bloqueo: ASDTSRockwellTrading, AverageStrategy, AwesomeMacd, BbandRsi, ClucMay72018,
  Freqtrade_backtest_validation_freqtrade1 y MACDStrategy_crossed. Con el supuesto de BTC y ETH, un solo lado y
  una temporalidad, serían 2 pruebas cada una, 14 en total.
- **Temporalidades pedidas:** 5m (10 fichas), 1h (5), 1m (3), 15m (1), 4h (1). El flujo spot actual solo mide H1 y D1
  (plan, «Lo que hay que construir»): 15 de las 20 piden una que hoy no mide. Los datos sí las dan: BTC y ETH
  están en M1 y se remuestrea.

## Criterios que aplicué y el revisor debe confirmar

1. **Activo:** ninguna lo declara (los pares los pone la configuración de freqtrade, plataforma de cripto). Tomé
   BTC y ETH (convención 4, «cripto sin más»). Es un supuesto, no algo que diga el fichero.
2. **Lado:** todas son solo largas (`enter_long`, sin regla simétrica escrita): un lado. Cripto no se mide en binaria.
3. **Parámetros:** si el único valor es el `default` de un `IntParameter` y no hay `buy_params` que lo contradiga
   (AverageStrategy, CofiBitStrategy), lo tomé como el del autor (el rango es el espacio de hyperopt). Si el `default`,
   el docstring y `buy_params` difieren, es ambigua (BinHV45, MACDStrategy).
4. **Piezas «componibles»** (no cuentan como faltantes; sin verificar al ejecutar):
   - media móvil de la señal del MACD: `indicador.ema` sobre la línea; el evaluador salta el NaN inicial;
   - Bollinger con desviación muestral (qtpylib) frente a la poblacional de Forja: `indicador.desviacion` por
     la constante raíz(n/(n-1));
   - mínimo y máximo de cierres de N velas (TA-Lib `MIN`/`MAX`): `logica.hace_n` y `matematica.min_max`
     (`nivel.minimo_n` usa mínimos de la barra, no cierres);
   - oscilador Awesome (definición de qtpylib que no está en el clon);
   - estocástico rápido: `indicador.estocastico` con `lento = 1`;
   - MOM de TA-Lib (resta) frente al momentum de Forja (cociente por 100): `> 0` equivale a `> 100`;
   - volumen medio y `volumen > 0`: `fuente.mercado` (en Binance es el volumen real).
5. **Seeds distintas** (EMA de TA-Lib arranca con SMA, la de Forja con el primer valor): no cuento la diferencia
   como pieza que falta, porque converge.
6. **Si se descarta la ROI** no se completa (convención 2: solo valen las tres excepciones, y la ROI no es una).

## Lookahead

- **CCIStrategy: sí.** La remuestra a 5 min vuelve a 1 min con `interpolate(method='time')`: los minutos
  intermedios mezclan el valor de la remuestra anterior y el de la siguiente. Es una lectura de cómo funciona pandas,
  no se ejecutó.
- **MultiRSI: no se puede comprobar** desde el fichero, porque depende de `resampled_merge` de la librería
  `technical`, que no está en el clon.
- Las demás solo usan desplazamientos hacia atrás (`shift` positivo). CMCWinner retrasa una vela más la señal.

## Otros hallazgos

- Comentarios que contradicen el código: EMASkipPump (ROI «100 %» y valor 0,1; stop «debería ser trailing»),
  Low_BB (docstring habla de cruce y trailing que no hay), MultiRSI («must be bearish» sobre una condición
  alcista) y ClucMay72018 (la columna `ema100` es una EMA de periodo 50).
- CofiBitStrategy pasa cinco números a `STOCHF`, que tiene tres parámetros (lectura probable: 5, 3, media simple).
  Duda anotada, no verificada.
- Las 20 son estrategias de ejemplo del repositorio, y casi todas son conversiones o ideas de Slack. Ninguna
  promete una cifra; con la fase 15 en la mano, es lo que se esperaba.
