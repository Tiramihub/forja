# Muestra de 15 fichas revisada por Opus

Las 15 primeras fichas montables por el orden del SHA-256 de su identificador (orden fijo, no elegidas a mano), revisadas con la misma instrucción de revisión y otro modelo (`claude-code:opus`). Los ficheros están en `docs/banco/revision-opus/`.

| Ficha | Comprobaciones con discrepancia | Otras observaciones (gravedad) |
|---|---|---|
| `iamshakibulislam__gbp-usd-forex-trading-mean-rever.pattern-trader-mq4.96cc9a7e.01` | 0 | media, baja, baja |
| `geraked__metatrader5.experts-bbrsi-mq5.78b98966.01` | 0 | baja, baja |
| `freqtrade__freqtrade-strategies.user-data-strategies-berlinguyinca-macdstrategy-cr.b8bcff13.01` | 0 | baja |
| `freqtrade__freqtrade-strategies.user-data-strategies-almgrenchrissstrategy-py.29383b6d.01` | 0 | baja, baja |
| `freqtrade__freqtrade-strategies.user-data-strategies-berlinguyinca-asdtsrockwelltr.dff7374a.01` | 0 | baja |
| `OrchardForexTutorials__230424_rsi_ma_cross_strateg.experts-orchard-ma-cross-ma-cross-mq4.0e9113ca.01` | 0 | ninguna |
| `santiago-cruzlopez__MQL5.1-expert-advisors-ea-015-triple-ma-ea-mq5.66fb944a.01` | 0 | ninguna |
| `freqtrade__freqtrade-strategies.user-data-strategies-berlinguyinca-simple-py.7ef4cb51.01` | 0 | baja, baja |
| `freqtrade__freqtrade-strategies.user-data-strategies-swinghightosky-py.b5bc2972.01` | 0 | baja, baja |
| `NadirAliOfficial__heiken-ashi-trend-ea.heikenashitrendea-mq5.aa8975e2.01` | 0 | baja |
| `OrchardForexTutorials__230424_rsi_ma_cross_strateg.experts-orchard-rsi-ma-cross-custom-rsi-ma-cross-c.964d84a8.01` | 0 | baja, baja |
| `freqtrade__freqtrade-strategies.user-data-strategies-berlinguyinca-macdstrategy-py.4b36b811.01` | 0 | baja |
| `santiago-cruzlopez__MQL5.1-expert-advisors-ea-017-ichi-atr-ea-mq5.d1f8bdce.01` | 0 | baja, baja |
| `n30dyn4m1c__crt-turtlesoup-ea.crtts-m15-mq5.4412aa57.01` | 0 | baja, baja |
| `freqtrade__freqtrade-strategies.user-data-strategies-berlinguyinca-smoothoperator-.8b06f4fe.01` | 0 | baja |

**Resultado.** Ninguna discrepancia en las siete comprobaciones fijas de las 15 fichas. Una observación de gravedad media y el resto bajas (citas de línea incompletas, prosa imprecisa, detalles de stop o de gestión que una binaria no usa).

**La de gravedad media** (`pattern-trader`): el código guarda el RSI en un entero, así que su «RSI mayor que 70» exige en la práctica 71 o más; el árbol mide «mayor que 70». Se acepta como diferencia declarada: el lado corto se mide con el umbral 70. No cambia el lado largo.

**Lo que Opus vio y Sonnet no:** esa asimetría del truncado. **Lo que Sonnet vio y no estaba en la muestra de Opus:** la rama que faltaba en `combinedbinhand`, que sacó esa ficha del banco.
