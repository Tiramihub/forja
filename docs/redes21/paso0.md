# Fase 21, paso 0: convención, recuento, piloto y la puerta

2026-11-24.

## Lo hecho

1. **Convención de lectura** commiteada antes de leer (`convenciones.md`, `74c7107`).
2. **Constancia de las fuentes** (`lectura.md`):
   - X y Reddit, solo lo que copie Adrián;
   - QuantifiedStrategies, fuera de la lectura automática;
   - *151 Trading Strategies*, 0 montables;
   - QuantConnect, unas 8 que encajan;
   - freqtrade, la fuente del piloto.
3. **20 fichas piloto** (`fichas/piloto/`, resumen en `piloto.md`): las primeras 20 de la carpeta
   comunitaria `berlinguyinca/` de `freqtrade-strategies` (GPL-3.0), por orden alfabético, leídas sin
   ejecutar nada.

## El piloto: 0 de 20 montables

| Lo que bloquea | Fichas |
|---|---|
| Objetivo de beneficio en % del precio de entrada (el `minimal_roi` de un tramo) | 12 |
| El mismo objetivo, escalonado por tiempo | 7 |
| ADX de Wilder (el de Forja es el de MT5) | 4 |
| Dos lecturas razonables (comentarios que contradicen el código, dos juegos de parámetros) | 4 |
| Otras piezas (CMO, Chaikin con relleno, remuestreos con interpolación…) | 1 cada una |

- **Ninguna promete una cifra:** son ejemplos del repositorio, ideas sueltas de un chat.
- **Una mira el futuro** (CCIStrategy: interpola con valores posteriores).
- **15 de 20 piden M5 o M15,** y el flujo spot de Forja solo mide H1 y D1.
- **Fecha de publicación:** el último cambio es del 2022-07-10 en 16 de 20, por la migración de
  interfaz de freqtrade. Por la convención (la más tardía), caen dentro del tramo de confirmación del
  cripto, que empieza el 2022-01-01.
- **Con nodos de objetivo en %,** 7 fichas quedarían montables: 14 pruebas, en BTC y ETH, casi todas en
  M5.

## La puerta

- **Inferencia: no hay paso.**
  - Con 0 montables no hay pruebas.
  - Aun con los nodos, las 14 pruebas solo podrían usar el tramo del cripto posterior al 2022-07-10,
    unos 2,4 años: con BH, un Sharpe real de 1 se detectaría muy por debajo del 50 %.
- **La tabla descriptiva** sigue siendo el entregable. Con esta fuente necesita piezas que el plan
  dejó fuera de la fase: nodos nuevos y la medida spot en M5.

## Lo que queda por decidir

1. **Seguir con las fuentes que ya encajan,** sin construir nada:
   - las unas 8 de QuantConnect, de 2017 a 2019, en divisas e índices (H1 y D1);
   - lo que pase Adrián de X, Reddit, YouTube y sus cursos.
2. **Construir los nodos y la medida en M5** para medir las estrategias comunitarias de bots. Es un
   cambio del plan («sin nodos nuevos en esta fase»), cada nodo con su prueba de lookahead, su MQL, su
   golden y su paridad, y solo daría una tabla descriptiva de ejemplos que no prometen nada.

Recomendación: la 1.

Resultados sobre datos pasados.
