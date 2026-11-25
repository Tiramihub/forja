# Jack's Backtesting (YouTube, @jacksbacktest): triaje

2026-11-24. Lo pasa Adrián. Leída solo la página pública del canal y las descripciones de cuatro vídeos.
Las reglas no están en las descripciones: las explica en el vídeo. Por la convención de la fase 21
(`plan-fase-21.md`, «Legalidad»), la transcripción la copia Adrián a mano; Forja no usa yt-dlp ni la API.

## El canal

- 24 vídeos largos, de 2026-02 a 2026-11, en español.
- Casi todo es scalping en M1 y M5 pensado para cuentas de fondeo.
- Hace sus propios backtests y dice usar costes reales.
- Tiene patrocinio de NinjaTrader y enlaces de afiliado de Forex Tester (lo dicen sus descripciones).
- **Todo es posterior al corte del holdout** (2023 en divisas, oro e índices). Por ADR-0061, nada de
  aquí puede confirmar: va a la tabla y, si destaca, al seguimiento hacia delante.

## Los que interesan (por orden)

| Vídeo | Fecha | Lo que dice la descripción | Por qué interesa |
|---|---|---|---|
| *Probé 49.700 Estrategias de Trading CRT y Encontré la Mejor* (`ZsORCSZml7s`) | 2026-11-19 | CRT (Candle Range Theory) en **oro, D1**: la única de 49.700 combinaciones que sobrevive con costes y gana al azar. 10,5 años, **factor de beneficio 1,41**, una operación al mes | Baja rotación, oro, D1: encaja con los datos y los costes de Forja. **Pero es 1 de 49.700:** la selección es enorme y su cifra está inflada por ella |
| *Probé las Estrategias de Trading de los 10 Indicadores Más Usados de TradingView* (`cLKzqFpSvHk`) | 2026-11-22 | 1.798.436 operaciones en 10 mercados (índices, oro, divisas), en M5, M15 y H1, con la configuración de serie y costes reales | Indicadores de serie que Forja ya tiene. Sirve para contrastar su motor con el de Forja |
| *Una De Las Mejores Estrategias De Trading Que He Encontrado* (`t-YbNz3JXSc`) | 2026-08-20 | Sin regla en la descripción; enlaza un vídeo de otro autor | Por el título |

El resto (scalping en M1 y M5, «la caja», «lanzando una moneda», fondeo) queda para después: en M1
y M5 el diferencial ya tumbó todo lo que medimos.

## Lo que necesito de Adrián

Para los dos primeros: en el vídeo, «…» → «Mostrar transcripción», y copiar la parte donde explica
la regla (entrada, salida, stop, objetivo, horario, activo) y la de los resultados. Pegarlo en el chat
o en `docs/redes21/entrada/`.

Resultados sobre datos pasados.
