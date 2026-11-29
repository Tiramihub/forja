# Fase 23: las reglas del triaje (commiteadas antes de aplicarlas)

2026-11-29. El triaje se aplica de forma mecánica (`docs/bots-abiertos/scripts/triaje.py`) al fichero
entero de cada una de las 1.097 estrategias únicas. Su error se mide en el piloto: 60 sacadas al azar
**antes** del triaje y leídas por el agente de fichas (plan, paso 0.3).

**Una estrategia sale si cumple cualquiera de estas reglas.** Cada salida guarda la regla que la saca.

| # | Regla | Cómo se detecta |
|---|---|---|
| T1 | Creación de mercado o arbitraje | Hummingbot fuera de `controllers/directional_trading/`; WolfBot y Gekko con `arbitrage`, `market.?mak`, `spread` como estrategia; NautilusTrader `market_maker`, `delta_neutral`, `orderbook_imbalance`, `hurst_vpin`; Superalgos (sistemas sin licencia, no aprobados en la decisión 6) |
| T2 | Rejilla o DCA | `grid`/`dca` en el nombre o la plantilla (OpenTrader, OctoBot), `position_adjustment_enable\s*=\s*True` |
| T3 | Modos configurables sin regla fija | Los modos de trading de OctoBot y sus evaluadores sueltos; las señales de Crypto-Signal |
| T4 | Aprendizaje automático | `freqai`, `\.predict\(`, `sklearn`, `tensorflow`, `torch`, `neataptic`, `neural`, `convnet` |
| T5 | Señales sociales o de noticias | `twitter`, `reddit`, `news`, `sentiment`, `telegram` como fuente de la señal |
| T6 | Pares informativos de otro activo | `informative_pairs` que devuelve pares literales (`"BTC/USDT"`…) distintos del propio |
| T7 | Confirmación propia de la entrada | `def confirm_trade_entry` con algo más que `return True` |
| T8 | Ejemplos de librería | Las estrategias de ejemplo de Lumibot (`lumibot/example_strategies`), Backtrader (`samples/`), backtesting.py y fastquant |
| T9 | Gestión, no entrada | WolfBot que hereda de `AbstractStopStrategy`, `AbstractTakeProfitStrategy` o `AbstractOrderer` y sus variantes de stop o de objetivo |
| T10 | Sin datos en el almacén | Activos de acciones o futuros que el almacén no tiene |

**Dentro:** todo lo demás, incluidas las 195 de Gekko sin licencia (decisión 6: se leen en local y la
ficha va con palabras propias, sin copiar el código).
