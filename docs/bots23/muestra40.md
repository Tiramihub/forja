# Fase 23, parte B: la muestra nueva de 40 de freqtrade (esquema 2)

2026-11-30. Plan: `docs/plan-fase-23b.md` §3.1. Sorteo antes de leer: `muestra40.py` (semilla
20261130), con un universo de **285**: las de freqtrade de dentro del triaje, fuera del piloto de 60 y
fuera de las 20 de la fase 21. Sonnet escribió las fichas con las instrucciones 2 y Opus las revisó.
Cifras: `muestra40-informe.json`, que sale de `muestra40_informe.py`.

## La cifra

| | Muestra | En las 285 |
|---|---|---|
| Ficheros leídos | 40 (44 fichas) | |
| Montables: propuesta del modelo | 6 | |
| Montables: generador determinista (`evaluar_ficha_spot`) | 6 | |
| **Montables que cuentan** (generador y sin discrepancia alta) | **6 (15 %)** | **≈ 43 (20 a 83)** |

El intervalo es de Wilson al 95 %. En el piloto, antes de las salidas, era 1 de 57. Las seis montan
el lado largo, que es el único que tienen:

- `ADX_15M_USDT`;
- `BinHV45HO`;
- `CCI`;
- `MFI`;
- `Persia`;
- `DoubleEMACrossoverWithTrend`.

Las propuestas del modelo y el generador coinciden en las 44. La revisión da discrepancia alta en 2
de las 44, y en ninguna de las seis.

## Lo que bloquea a las otras 34

| Causa (una ficha puede tener varias) | Fichas |
|---|---|
| `otras` en las salidas (`custom_sell`, `custom_stoploss` activo, `confirm_trade_exit`) | 31 |
| Ambigüedad declarada | 26 |
| Árbol de entrada que no cabe en el vocabulario | 25 |
| Marca `repinta` (mira el futuro) | 4 |

- **Único bloqueo:** `otras` en 6 fichas y una ambigüedad en 1.
- **Piezas que más se repiten** (`PIEZA:`):
  - Bollinger sobre el precio típico (unas 10);
  - condiciones de volumen frente a su media (unas 10);
  - salida personalizada por código (unas 10);
  - `confirm_trade_exit` con protección de deslizamiento (5);
  - Chaikin Money Flow (5);
  - Hull (4);
  - EWO, TRIMA y T3 (2 cada uno).
- **Salidas que usan las fichas:**
  - stop en % (43);
  - ROI (41);
  - salida por señal (33);
  - trailing (16).

  Sin las tres salidas nuevas, ninguna de las seis habría montado.

## Lectura

- La ampliación de las salidas funcionó: el paquete encaja en la mayoría.
- Lo que más pesa ahora son tres cosas:
  - las salidas por código de la familia NostalgiaForInfinity y sus clones;
  - las entradas con piezas del vocabulario de fichas;
  - las ambigüedades.
- Bollinger sobre el precio típico y el volumen frente a su media **ya se calculan en Forja**
  (`precio.tipico` y el volumen de la barra). El freno es el vocabulario de la ficha, que no los deja
  escribir. Abrirlo es barato.
- 37 de las 40 son del repositorio de davidzr, un recopilatorio con muchos clones. La cifra vale para
  ese universo, que es el que queda por leer.

Resultados sobre datos pasados.

## La decisión que queda (plan §3.2)

Leer las 285 cuesta varios días de cupo de Claude Code. Esta muestra (44 fichas más 44 revisiones)
llenó el límite semanal. A cambio, se esperan unas 43 estrategias montables, entre 20 y 83. Las
decide Adrián.
