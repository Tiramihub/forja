# Calibración de la suite (§14)

Pruebas: `tests/calibration/test_calibracion.py`. Las estrategias de verdad conocida están en
`tests/calibration/estrategias.py` y las series sintéticas, en `core/validate/sinteticas.py`.

| Tamaño | Cómo se lanza | Qué corre |
|---|---|---|
| CI | `uv run pytest tests/calibration` | 100 estrategias al azar sobre series sintéticas y un caso de cada una de las otras pruebas, con `ConfigValidacion.rapida()` |
| Local | `FORJA_CALIBRACION=completa uv run pytest tests/calibration` | La configuración de verdad, la curva de la ventaja plantada y las 500 al azar sobre los 7 mercados del almacén |

Sin compilar (`NUMBA_DISABLE_JIT=1`, la pasada de cobertura) la calibración no se lanza.

## Resultados (2026-10-30)

### Estrategias al azar (CI: 5 series de 6 años de H1, 20 estrategias por serie)

- **100 de 100 rechazadas.** Se pide al menos el 95 %.
- **Dónde caen.** Todas en el embudo:

  | Filtro | Estrategias |
  |---|---|
  | Rendimiento fuera de muestra | 86 |
  | Base | 7 |
  | Costes | 6 |
  | Concentración | 1 |

- **Lo que esto no prueba.** Ninguna llegó a las capas de significación. El azar, el
  Deflated Sharpe y el PBO no se han medido todavía contra estrategias al azar que pasen el
  embudo por suerte. Eso lo hará la versión local, con 500 estrategias sobre los 7 mercados.
  Sigue pendiente de lanzar, porque tarda horas.

### Ventaja plantada

Series de 10 años de H1. La ventaja dura 4 barras, y su tamaño δ es el movimiento total por
operación, en múltiplos del coste (el spread, un 0,02 %). La estrategia optimiza las dos
salidas por tiempo, de 2 a 6 barras. Configuración completa, series 7, 8 y 9:

| δ / coste | Serie 7 | Serie 8 | Serie 9 |
|---|---|---|---|
| 0 | Rechazada | Rechazada | Rechazada |
| 0,5 | Rechazada | Rechazada | Rechazada |
| 1 | Rechazada | Rechazada | Rechazada |
| 2 | Rechazada (rendimiento fuera de muestra) | Rechazada (concentración) | Rechazada (costes) |
| 3 | Frágil (sensibilidad) | Robusta | Frágil (sensibilidad) |
| 4 | Robusta | Robusta | Robusta |

La configuración rápida da lo mismo, salvo la serie 9 a 3 veces el coste: Moderada en vez
de Frágil.

- **Criterio (ajustado con Adrián).** Se rechaza siempre que la ventaja no pasa del coste, y
  se detecta desde 4 veces el coste.
- **Zona gris: 2 y 3 veces el coste.**
  - **A 2 veces.** La ventaja neta es igual al coste: un 0,02 % por operación, frente a un
    ruido de un 0,2 % en esas 4 barras. Con unas 520 operaciones en los 2 años de prueba,
    el Sharpe esperado de la prueba y el PF quedan justo en los umbrales del embudo
    (Sharpe > 0,5, PF ≥ 1,2). El ruido de muestreo decide.
  - **Por qué no se aflojan los umbrales.** Más potencia ahí dejaría pasar más
    estrategias al azar.
- **El plan pedía** detectar desde 2 veces el coste (§1 del plan de la fase 2).

### Deriva plantada

- **Caso.** Solo compras en el cruce de dos EMA, sobre una serie con una deriva alcista del
  25 % anual y sin ventaja de la regla.
- **Resultado.** Rechazada, con los motivos `concentracion` y `deriva_del_activo`.
- **Control de beta.** Contra entrar cada día a la misma hora, t = 1,01: no llega a 2. Gana
  dinero, pero lo mismo que comprar cada día.

### Sobreajuste forzado

- **Caso.** Diez parámetros optimizados con la genética (500 evaluaciones en CI) sobre un
  paseo aleatorio.
- **Resultado.** Rechazada por el rendimiento fuera de muestra.

## Ajustes hechos con la calibración

1. **Umbral del Monte Carlo: de 1,5 a 2 veces el DD histórico (ADR-0025).**
   - Con ventajas reales, el DD al percentil 95 de las reordenaciones salió entre 1,05 y
     1,85 veces el histórico, según la serie.
   - Con 1,5, un tercio de las ventajas reales salía Frágil solo por haber tenido un camino
     histórico con suerte.
2. **Meseta: los vecinos fuera del rango cuentan como malos (ADR-0026).**
   - Antes, la esquina de la rejilla ganaba por tener menos vecinos: con la ventaja de 4
     barras se elegía 6/6, y el resultado salía Frágil.
   - Ahora se elige 4/4 desde 3 veces el coste.
3. **Criterio del holdout (ADR-0025).** Los umbrales del tramo de prueba en el holdout y el
   Deflated Sharpe con las aperturas sumadas a la N.
4. **Ventaja plantada:** detección exigida desde 4 veces el coste, no desde 2 (arriba).

## Pendiente

- **Versión local con datos reales.** Las 500 estrategias al azar sobre los 7 mercados del
  almacén (`test_entradas_al_azar_en_mercados_reales`), que sí pondrán a prueba la
  significación.
- **Curva de 25 series.** La curva completa de la ventaja plantada, que hoy son 3 series.
