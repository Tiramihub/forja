# Ideas de ventaja para una cuenta fondeada

**Fecha:** 2026-11-13. Son hipótesis para pasar por `forja fondeo`, no estrategias probadas. Las
publicadas se degradan con el tiempo, y casi todas dejan menos después del spread de lo que
dicen sus autores.

## Lo que ya sabemos y lo que descarta

Las campañas de las fases 9, 10 y 12 midieron 17 071 combinaciones de patrón, horizonte (1, 3 y 6
barras) y temporalidad (H1, H4 y D1) en 37 activos: calendario, horas, rachas, velas, momentum y
señales clásicas, de una en una. Ninguna sobrevive a la validación completa después del spread. Lo
que queda por explorar no es «otro patrón suelto del mismo tipo», sino:

1. **Reglas compuestas** (filtro de tendencia + gatillo + salida propia), que la campaña no monta.
2. **Activos y sesiones con poco coste frente al movimiento**: índices y oro en su sesión.
3. **Gestión de la operación** (salida por objetivo, trailing, tiempo), que cambia mucho el
   resultado y que la campaña fija (2 ATR y salida por tiempo).
4. **Carteras** de reglas débiles poco correlacionadas (`forja cartera-fondeo`).

## Qué pide un challenge (y qué descarta)

- **Drawdown pequeño y diario acotado:** la regla diaria (5 %) y la total (10 %) mandan más que el
  Sharpe. Mejor muchas operaciones pequeñas que pocas grandes.
- **Bastantes operaciones:** con 2 o 3 al mes, el objetivo del 8 % tarda demasiado.
- **Sin noticias ni fin de semana** en muchas empresas: mejor reglas intradía o que cierren el
  viernes.
- **Nada de martingala, grid, HFT ni arbitraje de latencia:** casi todas las empresas los prohíben.

## Las ideas, de más a menos prometedoras para fondeo

| # | Idea | Por qué podría pagar el spread | Encaje en un challenge | Cómo se prueba en Forja |
|---|---|---|---|---|
| 1 | **Ruptura del rango de apertura (ORB) en índices** (US30, NAS100, GER40): el rango de los primeros 15-30 min de la sesión de contado; entrar a la ruptura, stop al otro lado, salida al cierre de la sesión | Los índices se mueven mucho en la apertura y su spread es pequeño frente a ese movimiento | Intradía, sin fin de semana; muchas operaciones; stop definido | Nodos de sesión y de máximos/mínimos del rango; `salida.tiempo` (fin de día) |
| 2 | **Reversión a la media en índices en tendencia** (RSI(2) bajo con el precio sobre la media de 200 días; salida cuando cierra sobre la media de 5) | Efecto muy documentado en índices de EE. UU. y Europa; aciertos altos, pérdidas cortas | Drawdown pequeño si se filtra por tendencia; 2-4 operaciones al mes por índice (mejor en cartera) | RSI, medias y salida por cruce: todo existe; D1 |
| 3 | **Deriva nocturna de los índices** (comprar al cierre de contado, vender en la apertura siguiente) | Buena parte de la subida histórica de los índices se ha dado fuera del horario de contado | Una operación por día; ojo al swap y a las reglas de fin de semana | Filtro horario y salida por tiempo |
| 4 | **Cambio de mes en índices** (entrar el último día hábil, salir el 3.º del mes siguiente) | Flujos de nóminas y fondos; documentado durante décadas | Pocas operaciones: solo en cartera | `filtro.calendario` (día del mes) |
| 5 | **Ruptura de sesión en el oro** (el rango asiático; romperlo en la apertura de Londres o Nueva York) | El oro se mueve mucho en esas aperturas; spread pequeño frente a su ATR | Intradía; frecuente | Nodos de sesión y rango |
| 6 | **Momentum de series temporales en D1** (en cada activo, largo si la rentabilidad de 3-12 meses es positiva, con tamaño por volatilidad) | La anomalía más robusta de la literatura (futuros, divisas, índices) | Drawdowns largos: mala sola en un challenge; útil en cartera con las intradía | Rentabilidad pasada, ATR y riesgo por volatilidad |
| 7 | **Carry en divisas** (largo en la de tipo alto frente a la de tipo bajo) | Prima de riesgo conocida; el swap juega a favor | Hay que comprobar el swap de la empresa (muchas lo cobran o lo cambian); colapsa en las crisis | Necesita los tipos de interés como dato |
| 8 | **Pares cointegrados** (EURUSD frente a GBPUSD, AUDUSD frente a NZDUSD): entrar cuando el diferencial se aleja n desviaciones | Neutral al mercado: drawdown bajo | Dos posiciones a la vez; comprobar que la empresa no lo trate como cobertura prohibida | Necesita un nodo de diferencial entre dos activos |
| 9 | **Volatilidad comprimida y expansión** (rango estrecho de N barras, entrar a la ruptura) | Las fases de baja volatilidad suelen preceder a movimientos | Frecuencia media; stops cortos | ATR, rangos y rupturas |
| 10 | **Filtro de régimen sobre cualquiera de las anteriores** (operar solo en el estado del HMM o de Hurst donde funciona) | No crea ventaja, pero quita los periodos que la destruyen | Reduce el drawdown | `filtro.regimen` (fase 5) |

## Lo que haría primero

1. Las ideas **1, 2 y 5** (índices y oro, intradía o D1 con filtro de tendencia), montadas como
   grafos con sus parámetros congelados, y cada una pasada por `forja fondeo` con el perfil.
2. Con las que salgan robustas o moderadas aunque no aptas solas, `forja cartera-fondeo`.
3. Las **6 y 7** solo como pieza de cartera.

Montar estas reglas como grafos y medirlas es trabajo de fase (planear, probar, cerrar): sería la
fase 13 si te parece bien.

Resultados sobre datos pasados.
