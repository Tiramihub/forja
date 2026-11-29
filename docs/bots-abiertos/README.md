# Estrategias de bots de código abierto (catálogo, sin medir)

2026-11-29. Lo pide Adrián: explorar las plataformas de bots de código abierto y extraer sus estrategias
para medirlas después. **Aquí no hay ningún backtest:** solo la búsqueda y la extracción. La medida
irá en una fase propia, con su plan, como manda Forja.

## Cómo se buscó

1. **Búsqueda web y listas** «awesome»: `Viprasol-Tech/awesome-trading-bots`,
   `botcrypto-io/awesome-crypto-trading-bots`, `merovinh/best-of-algorithmic-trading`,
   `paperswithbacktest/awesome-systematic-trading` y la comparativa de gainium.io.
2. **Con las palabras clave de cada plataforma,** búsqueda en GitHub de colecciones de la comunidad:
   «freqtrade strategies», «jesse strategies», «gekko strategies», «zenbot strategies», «octobot
   tentacles», «hummingbot scripts», «superalgos trading system», «backtrader strategies», «lumibot
   strategies». De ahí salen `davidzr/freqtrade-strategies`, `paulcpk/freqtrade-strategies-that-work`,
   `ysdede/jesse_strategies`, `gabrielweich/jesse-strategies`, `xFFFFF/Gekko-Strategies`,
   `Lumiwealth/lumibot-strategies` y `Superalgos/Algorithmic-Trading-Plugins`.
3. **Extracción** (`scripts/`):
   - el árbol de cada repositorio, con la API de GitHub;
   - los ficheros de estrategia, bajados como texto a una carpeta aparte, **sin ejecutar nada**;
   - de cada uno:
     - el nombre y la temporalidad;
     - los indicadores, el stop, el objetivo (el ROI de freqtrade) y si opera en corto;
     - la cabecera, con lo que el autor dice de ella;
     - el código de entrada y de salida;
   - los duplicados, por contenido y por nombre dentro de cada plataforma (manda la fuente oficial).

## Las 24 fuentes

1900 ficheros leídos, **1463 estrategias** (o sistemas, modos y señales), **1097 únicas**.

| Repositorio | Plataforma | Licencia | Estrategias | Únicas | Tipo | Detalle |
|---|---|---|---|---|---|---|
| [davidzr/freqtrade-strategies](https://github.com/davidzr/freqtrade-strategies) | freqtrade | GPL-3.0 | 465 | 414 | 465 estrategia | [tabla](fuentes/davidzr__freqtrade-strategies.md) |
| [xFFFFF/Gekko-Strategies](https://github.com/xFFFFF/Gekko-Strategies) | Gekko | sin licencia | 447 | 195 | 447 estrategia | [tabla](fuentes/xFFFFF__Gekko-Strategies.md) |
| [Ekliptor/WolfBot](https://github.com/Ekliptor/WolfBot) | WolfBot | AGPL-3.0 | 113 | 113 | 113 estrategia | [tabla](fuentes/Ekliptor__WolfBot.md) |
| [ysdede/jesse_strategies](https://github.com/ysdede/jesse_strategies) | Jesse | CC0-1.0 | 69 | 34 | 69 estrategia | [tabla](fuentes/ysdede__jesse_strategies.md) |
| [freqtrade/freqtrade-strategies](https://github.com/freqtrade/freqtrade-strategies) | freqtrade | GPL-3.0 | 68 | 68 | 68 estrategia | [tabla](fuentes/freqtrade__freqtrade-strategies.md) |
| [Lumiwealth/lumibot](https://github.com/Lumiwealth/lumibot) | Lumibot | GPL-3.0 | 53 | 50 | 53 estrategia | [tabla](fuentes/Lumiwealth__lumibot.md) |
| [DeviaVir/zenbot](https://github.com/DeviaVir/zenbot) | Zenbot | MIT | 40 | 40 | 40 estrategia | [tabla](fuentes/DeviaVir__zenbot.md) |
| [hummingbot/hummingbot](https://github.com/hummingbot/hummingbot) | Hummingbot | Apache-2.0 | 39 | 39 | 39 estrategia | [tabla](fuentes/hummingbot__hummingbot.md) |
| [mementum/backtrader](https://github.com/mementum/backtrader) | Backtrader | GPL-3.0 | 28 | 16 | 28 estrategia | [tabla](fuentes/mementum__backtrader.md) |
| [Drakkar-Software/OctoBot-Tentacles](https://github.com/Drakkar-Software/OctoBot-Tentacles) | OctoBot | LGPL-3.0 | 22 | 22 | 6 evaluador (señal), 16 modo de trading | [tabla](fuentes/Drakkar-Software__OctoBot-Tentacles.md) |
| [jesse-ai/example-strategies](https://github.com/jesse-ai/example-strategies) | Jesse | MIT | 19 | 12 | 19 estrategia | [tabla](fuentes/jesse-ai__example-strategies.md) |
| [askmike/gekko](https://github.com/askmike/gekko) | Gekko | MIT | 17 | 17 | 17 estrategia | [tabla](fuentes/askmike__gekko.md) |
| [CryptoSignal/Crypto-Signal](https://github.com/CryptoSignal/Crypto-Signal) | Crypto-Signal | MIT | 12 | 12 | 12 indicador (señal) | [tabla](fuentes/CryptoSignal__Crypto-Signal.md) |
| [Haehnchen/crypto-trading-bot](https://github.com/Haehnchen/crypto-trading-bot) | crypto-trading-bot | MIT | 11 | 11 | 11 estrategia | [tabla](fuentes/Haehnchen__crypto-trading-bot.md) |
| [iterativv/NostalgiaForInfinity](https://github.com/iterativv/NostalgiaForInfinity) | freqtrade | GPL-3.0 | 8 | 8 | 8 estrategia | [tabla](fuentes/iterativv__NostalgiaForInfinity.md) |
| [Lumiwealth/lumibot-strategies](https://github.com/Lumiwealth/lumibot-strategies) | Lumibot | MIT | 8 | 6 | 8 estrategia | [tabla](fuentes/Lumiwealth__lumibot-strategies.md) |
| [Superalgos/Algorithmic-Trading-Plugins](https://github.com/Superalgos/Algorithmic-Trading-Plugins) | Superalgos | sin licencia | 8 | 8 | 8 sistema de trading | [tabla](fuentes/Superalgos__Algorithmic-Trading-Plugins.md) |
| [gabrielweich/jesse-strategies](https://github.com/gabrielweich/jesse-strategies) | Jesse | MIT | 7 | 4 | 7 estrategia | [tabla](fuentes/gabrielweich__jesse-strategies.md) |
| [enzoampil/fastquant](https://github.com/enzoampil/fastquant) | fastquant | MIT | 7 | 7 | 7 estrategia | [tabla](fuentes/enzoampil__fastquant.md) |
| [nautechsystems/nautilus_trader](https://github.com/nautechsystems/nautilus_trader) | NautilusTrader | LGPL-3.0 | 6 | 6 | 6 estrategia | [tabla](fuentes/nautechsystems__nautilus_trader.md) |
| [paulcpk/freqtrade-strategies-that-work](https://github.com/paulcpk/freqtrade-strategies-that-work) | freqtrade | MIT | 5 | 5 | 5 estrategia | [tabla](fuentes/paulcpk__freqtrade-strategies-that-work.md) |
| [kernc/backtesting.py](https://github.com/kernc/backtesting.py) | backtesting.py | AGPL-3.0 | 5 | 4 | 5 estrategia | [tabla](fuentes/kernc__backtesting.py.md) |
| [Open-Trader/opentrader](https://github.com/Open-Trader/opentrader) | OpenTrader | Apache-2.0 | 4 | 4 | 4 estrategia | [tabla](fuentes/Open-Trader__opentrader.md) |
| [Superalgos/Superalgos](https://github.com/Superalgos/Superalgos) | Superalgos | Apache-2.0 | 2 | 2 | 2 sistema de trading | [tabla](fuentes/Superalgos__Superalgos.md) |

**Nota (2026-11-29, auditoría):** de las 212 únicas de Gekko, 195 son de la colección comunitaria
(sin licencia) y 17 de la oficial (MIT). En freqtrade hay 273 con dos o más escalones de ROI activos y
202 con uno solo (sin contar líneas comentadas).

## Reglas que se han seguido

- **Solo repositorios públicos de GitHub,** leídos con la API y con `raw.githubusercontent.com`. Nada de
  TradingView ni de la Code Base de MQL5 (fuera desde la fase 15), ni de X o Reddit.
- **Nada descargado se ejecuta:** los ficheros se leen como texto en una carpeta aparte.
- **Licencias:**
  - con licencia abierta (MIT, Apache-2.0, GPL, LGPL, AGPL, CC0), el JSONL guarda el código de
    entrada y salida, con la fuente y la licencia;
  - **sin licencia** (`xFFFFF/Gekko-Strategies` y `Superalgos/Algorithmic-Trading-Plugins`) no se copia
    nada de su código: solo el nombre, los indicadores y el enlace.
- **Las plataformas cerradas no entran,** porque no publican sus reglas: 3Commas, Gunbot, Pionex,
  Cryptohopper y similares.

## Qué hay en cada fichero

- `fuentes/<repositorio>.md`: una tabla legible por fuente, con estrategia, temporalidad,
  indicadores, stop, ROI, si es duplicada y el enlace al código.
- `extraido/<repositorio>.jsonl`: un registro por fichero, con todo lo anterior más la cabecera, el
  código de entrada y salida (`logica`), el tipo (estrategia, modo de trading, señal, apoyo…) y la
  huella para los duplicados.
- `fuentes.json`: las rutas leídas de cada repositorio. `resumen.json`: los recuentos.

## Lo que se puede esperar, dicho antes

- **Casi todo es cripto en temporalidades cortas:** en freqtrade, 353 de las 495 únicas son de 5
  minutos o menos. En la fase 21 lo medido en minutos perdió con los costes de Binance; las 20 de
  freqtrade del piloto no se pudieron montar.
- **Muchas piden piezas que Forja no tiene:** el ROI escalonado por tiempo, indicadores de TA-Lib con
  otro suavizado, aprendizaje automático, creación de mercado o arbitraje. El paso siguiente es
  contarlas y decidir qué nodos vale la pena construir.
- **Muchas son ejemplos de la librería,** no estrategias pensadas para ganar (las de Backtrader,
  Lumibot y backtesting.py).

## El paso siguiente (para la próxima fase)

1. Con la convención de la fase 21 (y su cambio de ADR-0070), pasar las {tot_u} únicas a ficha:
   montable o no, con el motivo y la pieza que falta.
2. Contar las piezas que faltan y priorizar las que desbloquean más estrategias.
3. Medir las montables con costes reales, en el descubrimiento, frente al azar.

Resultados sobre datos pasados: aún ninguno.
