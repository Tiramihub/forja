# Fase 23, parte B: las 285 de freqtrade, leídas con el esquema 2

2026-12-01. Plan: `docs/plan-fase-23b.md` §3.2, aprobado por Adrián el 2026-11-30 («Sí, léelas»).
El universo es el de `muestra40.py`: las de freqtrade de dentro del triaje, fuera del piloto y de la
fase 21. Las 40 de la muestra y las 245 restantes (`resto285.py`, commiteado antes de leerlas) las
escribió Sonnet con las instrucciones 2 y las revisó Opus. Cifras: `informe285.json`, que sale de
`muestra40_informe.py --todas`.

## La cifra

| | Estrategias (ficheros) |
|---|---|
| Leídas | 285 (326 fichas; una sin regla) |
| Montables: propuesta del modelo | 55 |
| **Montables: generador determinista y sin discrepancia alta** | **48 (17 %)** |

- **Encaja con la muestra,** que predijo unas 43, de 20 a 83.
- **La revisión** da discrepancia alta en 8 de las 326 fichas, y en ninguna de las montables.
- **El generador rechaza 7** que el modelo proponía montables:
  - un mínimo o un máximo sobre una serie que no es el precio;
  - Supertrend usado como serie;
  - indicadores de otra temporalidad (EMA en H1; RSI y Williams %R en M30).
- **Las 48 dan 49 fichas y 51 grafos distintos** (las de futuros tienen los dos lados).
  - Ningún grafo se repite.
  - La familia SMAOffset tiene unas ocho variantes que solo cambian de parámetros: en el registro
    previo cuentan como pruebas distintas.
- **Temporalidades:** M5 (25), M1 (6), H1 (6), M15 (5), H4 (3), M30 (3) y D1 (1).
- **Origen:** 45 son del recopilatorio de davidzr y 4 de paulcpk.
- **Una de control:** `AlwaysBuy` compra siempre. Es un control natural: lo que da es lo que dan las
  salidas solas.

## Lo que bloquea a las otras 237

| Causa (una ficha puede tener varias) | Fichas |
|---|---|
| `otras` en las salidas (`custom_sell`, `custom_stoploss` activo y otras) | 212 |
| Ambigüedad declarada | 177 |
| Árbol de entrada que no cabe en el vocabulario | 162 |
| Marca `repinta` (mira el futuro) | 16 |

**Piezas más repetidas:**
- salida o stop personalizado por código (unas 95);
- Bollinger sobre el precio típico (46);
- volumen frente a su media (13 o más);
- Chaikin Money Flow (13);
- Choppiness (12);
- ZEMA (11);
- CTI (10);
- EWO (10).

Bollinger sobre el precio típico y el volumen frente a su media ya se calculan en Forja: el freno es el
vocabulario de la ficha.

**Salidas usadas:**
- stop en % (323);
- ROI (298);
- salida por señal (249);
- trailing (125).

## Lo que sigue (plan de la fase 23, punto 5)

1. Montar los grafos con `generar_spot_autor`.
2. Escribir el registro previo antes de medir: estrategias, activos, temporalidades, costes y número
   de pruebas.
3. Medir y escribir la tabla, con el veto de beta y la marca de comparable.

Las 48 son solo largas (salvo las de futuros) y de cripto: el control de beta (ADR-0005) pesará.
Antes de medir, Adrián decide si ese control veta o es informativo en fondeo.

Resultados sobre datos pasados.
