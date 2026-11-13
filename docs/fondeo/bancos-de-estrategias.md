# Bancos de estrategias

**Fecha:** 2026-11-13. Dónde buscar reglas candidatas. Ninguna se usa tal cual: se monta como grafo
(o se importa el EA) y se pasa por `forja fondeo`. Una estrategia publicada es una hipótesis, y lo
habitual es que no sobreviva a los costes ni a la validación.

## Los que mejor encajan con Forja

| Banco | Qué tiene | Gratis | Cómo entra en Forja |
|---|---|---|---|
| **MQL5 Code Base** ([mql5.com/en/code/mt5/experts](https://www.mql5.com/en/code/mt5/experts)) | Miles de EA para MT5 con el código fuente abierto, con valoraciones | Sí | El .mq5 entra directo: `forja fondeo EA.mq5 --data ... --perfil ...` (pasa por `importar-ea`; las partes que no entiende las dice) |
| **GitHub** ([topics/expert-advisors](https://github.com/topics/expert-advisors)) | EA, indicadores y librerías MQL de la comunidad | Sí | Igual que el anterior; mirar la licencia de cada repositorio |
| **Quantpedia** ([quantpedia.com](https://quantpedia.com/)) | Más de 1000 estrategias sacadas de artículos académicos, con sus reglas en lenguaje llano, rentabilidad, riesgo y la fuente; unas 70 gratis, el resto de pago | En parte | Se lee la regla y se monta como grafo en el lienzo |
| **QuantConnect Strategy Library** ([docs](https://www.quantconnect.com/docs/v2/writing-algorithms/strategy-library)) | Implementaciones de estrategias de Quantpedia con su backtest (cambio de mes, deriva nocturna, carry y momentum en divisas, pares...) | Sí | La regla se monta como grafo; el código es Python (LEAN), no se importa |
| **«151 Trading Strategies»** (Kakushadze y Serur, [SSRN 3247865](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=3247865)) | Libro de 361 páginas con 151 estrategias de todas las clases de activos, con sus fórmulas; hay versión en español (SSRN 3402665) | Sí | Lectura: las de divisas, índices y materias primas se pueden montar como grafos |

## Otros, con sus límites

- **SSRN y arXiv (q-fin):** artículos con anomalías nuevas. Rigor desigual; los resultados rara vez
  incluyen costes realistas.
- **TradingView (scripts públicos de Pine):** muchísimas ideas, pero el código es Pine Script: hay
  que reescribirlas a mano como grafo, y la mayoría no tienen backtest serio.
- **StrategyQuant / EA Studio:** generadores de estrategias (de pago). Producen miles de reglas por
  minería de datos: justo lo que Forja corrige con el registro de pruebas y el Deflated Sharpe. Si
  se usan, cada estrategia generada debe contar en la N.
- **Myfxbook, Darwinex, señales de MQL5:** historiales de cuentas reales, no reglas. Sirven para ver
  qué estilos aguantan en real, no para copiar una estrategia.
- **Foros (Forex Factory, sección de sistemas):** ideas sin verificar; útiles solo como fuente de
  hipótesis.

## La biblioteca de StratOS

StratOS (de Techain) tiene una **Biblioteca de Bots** con más de 3000 bots, filtrable por tipo
(tendencia, reversión, breakout, scalping, swing, day trading, hedging...). Lo que se ve en las
capturas de `docs/referencia/stratos/`. Su propio aviso dice que son modelos preconstruidos con
parámetros base sin optimizar, que no están calibrados ni validados para ningún mercado, y que
importarlos y operarlos tal cual muy probablemente no sea rentable.

**No se puede sacar desde aquí:** vive dentro de su aplicación, detrás de una cuenta, y no hay una
versión pública. Entrar con una cuenta de StratOS queda fuera de lo que Forja hace (y copiar la
biblioteca entera chocaría con sus condiciones). **La vía que sí funciona:** si tienes cuenta,
exporta como .mq5 los bots que te interesen (StratOS compila a MQL5) y pásalos por Forja uno a uno:

```bash
uv run forja fondeo BotDeStratOS.mq5 --data XAUUSD --perfil docs/fondeo/perfil-generico-2-fases.json
```

Forja los importa, los valida con su suite completa y dice si son aptos para el challenge.

Resultados sobre datos pasados.
