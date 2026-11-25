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

## Las transcripciones (2026-11-25)

Adrián pidió que las sacara yo. Leídas en el panel «Transcripción» de YouTube, en el navegador de la
app, como las vería quien mira el vídeo: dos vídeos, sin yt-dlp ni API. Es un cambio de la nota de
legalidad de `plan-fase-21.md`, autorizado por Adrián ese día. Fichas en `fichas/youtube/`.

- **CRT en oro D1** (`jack-crt-oro-d1.json`). La regla está **completa**: doji (cuerpo ≤ 40 % del
  rango), barrido de un extremo el día siguiente con cierre dentro, entrada en la apertura del tercer
  día en contra del barrido, objetivo en la mitad de la vela 1 (y no se entra si está a menos de la
  mitad del riesgo), cierre a los 3 días.
  - Dice: factor de beneficio de 1,40, acierto del 52-54 %, gana 6 de 11 años y drawdown del 40 % con
    un riesgo del 5 %.
  - **No montable hoy:** Forja no tiene stop ni objetivo en un precio del grafo, ni el filtro de
    beneficio/riesgo mínimo. La aritmética del cuerpo de la vela sí existe (corregido el 2026-11-25).
    El plan de la fase 22 propone esas piezas. Además, el stop tiene dos lecturas: el extremo de la vela 1 en la regla
    dicha y el del barrido en los ejemplos.
- **Los 10 indicadores** (`jack-sr-rupturas-oro-h1.json`). **Su propio resultado es el patrón de la
  fase:** los 10, de serie, pierden con costes (factor de 0,74 a 0,88); varios ganan antes de
  comisiones y cuanto más baja la temporalidad, más pierden. El ganador (soportes y resistencias de
  LuxAlgo, oro H1, factor 1,25) es el mejor de 300 pruebas, sale de TradingView (fuera desde la fase
  15) y le faltan nodos.

**Medida en la fase 22** (`docs/fase22/informe.md`): la lectura principal (B) da un factor de 1,24
sin costes y de 0,79 con ellos. No aguanta los costes.

Resultados sobre datos pasados.
