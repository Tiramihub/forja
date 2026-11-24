# Fase 19, B2: números del fixing de Londres y la puerta para construir

2026-11-24. Guion: `docs/sesiones19/numeros.py` (solo lectura, determinista), salida en
`numeros.json`.
- Del registro solo se leen fechas, tipo y parámetros, nunca métricas.
- Del almacén solo se leen barras M1 anteriores al 2018-01-01, el descubrimiento.
- La amplitud es **sin signo**: no mide ninguna regla.

## 1. Lo ya mirado desde 2018 (las siete divisas del dólar)

| Activo | Corte | Selección sin familia (Forja) | Codex | Calibración (no marca) | ¿Limpio? | Años de confirmación |
|---|---|---|---|---|---|---|
| EURUSD | 2023-10-21 | 5 | reglas intradía M01–M16 (2016–2023) | 60 | no | 5,8 |
| GBPUSD | 2023-10-21 | 0 | reglas intradía M01–M16 | 59 | no | 5,8 |
| USDJPY | 2023-08-22 | 8 | 5.660 combinaciones de Tokio | 52 | no | 5,6 |
| AUDUSD | 2022-03-13 | 0 | reglas intradía M01–M16 | 28 | no | 4,2 |
| **USDCHF** | 2022-02-25 | 0 | — | 65 | **sí** | 4,15 |
| **USDCAD** | 2022-03-15 | 0 | — | 58 | **sí** | 4,2 |
| **NZDUSD** | 2022-03-15 | 0 | — | 72 | **sí** | 4,2 |

**Universo de L1 y L2:** USDCHF, USDCAD y NZDUSD (hay menos de 10 miembros limpios, así que entran los
tres). La confirmación va de 2018 a 2022: 4,15 años.

## 2. Amplitud frente a coste, de 2004 a 2017 (sin signo)

Coste de ida y vuelta: medio diferencial a la entrada (16:05 Londres), medio a la salida (16:35) y la
comisión de 6 USD por lote, todo en pips.

| Activo | L1: amplitud media | L1: coste | L1: amplitud / coste | L2: amplitud / coste |
|---|---|---|---|---|
| USDCHF | 8,96 | 2,06 | **4,34** | 5,40 |
| USDCAD | 9,48 | 2,26 | **4,19** | 5,05 |
| NZDUSD | 7,35 | 2,91 | **2,52** | 2,86 |

Todos superan el umbral de 1,5: **la forma spot no sale por amplitud.** Pero la amplitud sin signo es
casi todo ruido, y la reversión, si existe, es una fracción pequeña de ella.

**Lo mismo para la binaria (15 min, entrada degradada a las 16:06 y vencimiento a las 16:21).** Las
columnas son la parte de los contratos cuyo movimiento no supera medio diferencial, que pierden
apueste al lado que apueste, y el acierto de dirección que hace falta en el resto para llegar al
equilibrio del 55,6 %:

| Activo | L1: dentro de medio diferencial | L1: acierto necesario en el resto | L2: acierto necesario |
|---|---|---|---|
| USDCHF | 8,4 % | **60,7 %** | 60,2 % |
| USDCAD | 9,4 % | **61,3 %** | 58,3 % |
| NZDUSD | 16,7 % | **66,7 %** | 65,7 % |

Esto es lo que mató a AUDNZD: con ejecución degradada, la binaria del fixing necesitaría acertar la
dirección más del 61–67 % de las veces solo para no perder dinero.

## 3. Potencia con los miembros limpios (4,15 años, p < 0,01)

**El tamaño del efecto publicado en acierto o en Sharpe no lo tengo comprobado.** Por eso se usan las
referencias de Forja: un acierto del 60 % al precio exacto (el orden de las dos binarias reales de la
parte A) y un Sharpe de 1,0 en spot (lo que la fase 18 pedía para pasar P1-a la mitad de las veces).

**Binaria L1** (unos 3.113 contratos): los tres pares se mueven juntos con el dólar a esa hora, así que
se da también la potencia con la mitad de contratos efectivos.

| Acierto real | 57 % | 58 % | 60 % | 62 % | 65 % |
|---|---|---|---|---|---|
| Contratos independientes | 24 % | 66 % | **99,7 %** | 100 % | 100 % |
| Mitad de contratos efectivos | 12 % | 35 % | **89 %** | 99,8 % | 100 % |

**Binaria L2** (unos 149 contratos): 11 % con un acierto del 60 % y 50 % con el 65 %, si fueran
independientes. **Sin potencia.**

**Spot (L1 y L2):**

| Sharpe real | 0,5 | 0,8 | 1,0 | 1,2 | 1,5 |
|---|---|---|---|---|---|
| Pasa | 10 % | 24 % | **39 %** | 55 % | 77 % |

Con Sharpe 1,0 se queda en el 39 %, por debajo del 50 %. En L2, con 12 operaciones al año, un Sharpe
de 1 es todavía menos realista.

## 4. La puerta

| Forma | Potencia con el efecto de referencia | ¿Pasa la puerta? |
|---|---|---|
| L1 binaria | 89–99,7 % (acierto del 60 %) | **sí** |
| L2 binaria | 6–11 % | no |
| L1 spot | 39 % (Sharpe 1,0) | no |
| L2 spot | 39 % como mucho | no |

**Solo pasa L1 en binaria.** Pasa la puerta estadística, pero no la económica: para ganar con
ejecución real necesita un acierto de dirección del 61–67 %, y su potencia frente al 58 % es solo
del 35–66 %.

**Si se construye,** el contraste de B3 tiene que juntar los contratos del mismo día (por bloques de
días), porque los tres pares se mueven con el dólar. La prueba binomial de contratos independientes
sería anticonservadora.

Resultados sobre datos pasados.
