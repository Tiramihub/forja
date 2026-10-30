# Optimizador (Fase 2)

Código: `core/optimize/` (espacio, métodos, objetivo, meseta, top, optimizador y evaluador) y
`core/flujos/optimizar.py`. Comando: `forja optimizar`.

El optimizador no entrega el mejor punto, sino el centro de la región estable más rentable.
Avisa cuando el ganador es un pico aislado (§8).

## Cómo funciona

1. **Espacio.** Se forma con los parámetros `optimizable` del grafo, ordenados por
   `nodo.param`:
   - **numéricos:** la rejilla `min + k·paso`, redondeada a 10 decimales (0,1 · 3 da 0,3,
     no 0,30000000000000004); los enteros siguen siendo enteros;
   - **de opción** (grafo 1.1, ADR-0024): sus `candidatos`.

   Una combinación es una tupla de índices.
2. **Búsqueda**, con uno de tres métodos:
   - **Rejilla completa.** Si no cabe en el presupuesto, falla y propone Sobol o genética.
   - **Sobol** aleatorizado (`scipy.stats.qmc`), redondeado a la rejilla y sin repetir.
   - **Genética propia:** torneo, cruce uniforme, mutación de ±1-2 pasos y élite. Puntúa cada
     generación de una vez y nunca evalúa dos veces la misma combinación.

   Los tres son deterministas con la semilla.
3. **Objetivo.**
   - Métricas: Sharpe, profit factor, retorno/DD (Calmar), SQN o un compuesto. El compuesto
     es el Sharpe × min(1, n/100) × (1 − DD/100): penaliza pocas operaciones y el drawdown,
     como el Auto-Pro.
   - Restricciones duras: mínimo de operaciones (30 por defecto), DD máximo y PF mínimo.
     Quien no las cumple puntúa 0.
4. **Meseta.** Se miran los 20 mejores (configurable). Sus vecinos son:
   - ±1 y ±2 pasos en cada parámetro numérico;
   - cualquier otro candidato en las opciones;
   - 50 combinaciones con los numéricos movidos dentro de ±10 %.

   Los pasos de ±1 y ±2 que caen fuera de la rejilla cuentan como vecinos no rentables,
   con puntuación 0 (ADR-0026). Así un punto pegado al borde no gana por tener menos
   vecinos. Si la elegida queda en el borde de algún parámetro, se avisa de que conviene
   ampliar el rango.

   Se calculan la mediana, el percentil 10 y el % de vecinos rentables. La clasificación es:
   - **meseta:** mediana ≥ 80 % del candidato y ≥ 90 % de vecinos rentables;
   - **ladera:** se cumple una de las dos;
   - **pico:** ninguna.

   Un candidato que no gana nada nunca es meseta. Se ordena por el percentil 10.
5. **Top 5 diverso.** De mejor a peor, se descarta todo candidato del grupo de uno ya
   elegido. Dos candidatos son del mismo grupo si, en cada parámetro numérico, están a ±2
   pasos (la vecindad de la meseta) o a menos del 10 % del rango, lo que sea mayor. En las
   opciones, solo si es el mismo candidato.

## Lo que ve y lo que no ve

- Se optimiza **solo en el entrenamiento**: el primer 75 % del tramo anterior al corte del
  holdout (`core/validate/particion.py`, capa 1).
- Una barra base entra en un tramo solo si termina dentro de él. La prueba y el holdout no
  llegan al optimizador.

## Registro

- **Pruebas.** Cada combinación evaluada es una prueba de tipo `optimizacion`, tramo `is`,
  de selección: suma a la N del veredicto. Se anotan todas en una transacción
  (`Registro.registrar_varias`). Repetir la misma optimización no suma nada.
- **Retornos.** Los retornos diarios de todas las variantes van en una matriz
  `retornos.parquet` por ejecución: la columna `dia` y una columna por variante. Cada prueba
  apunta a la suya con `retornos.parquet#<columna>`. Es la matriz que necesitará el PBO
  (ADR-0007).
- **Ficheros.** En `data_store/resultados/opt-<id>/` quedan además:
  - `resultados.json`: espacio, Top 5, finalistas con su meseta, y un mapa de calor por cada
    par de parámetros numéricos (la mejor puntuación de cada par de valores);
  - `manifest.json`.

## Rendimiento

Medido en el PC (6 núcleos físicos, 12 lógicos) con 10 años de XAUUSD en H1 sobre la base
M15 (236.000 barras):

| | ms por combinación |
|---|---|
| En serie, antes de las mejoras | 43 |
| En serie, con la caché de indicadores y los arrays fijos del mercado | 17-24 |
| 6 procesos (más unos 20 s de arranque) | 6,4 |
| 12 procesos | 22: los hilos lógicos no ayudan |

- **Caché de indicadores.** `evaluar_series` guarda en caché los indicadores, niveles y datos
  de otro timeframe por su firma (tipo, parámetros y firmas de sus entradas). La lógica no
  se guarda: crecería con el número de combinaciones.
- **Arrays fijos.** El motor guarda en `Mercado.memo` los arrays que solo dependen del
  mercado.
- **Arranque de un proceso.** Cuesta unos 6 s: importar y cargar los núcleos de Numba. Por
  eso el grupo de procesos solo se abre con un lote de al menos 2.000 combinaciones. Cada
  proceso lleva un solo hilo de polars y de numpy, para que no compitan entre ellos.
- **Procesos por defecto.** Los núcleos físicos.
- **Meta del plan:** 1.000 combinaciones en menos de 30 s (`tests/perf/test_optimizacion.py`,
  local). Hoy: 21,6 s.
- **Resultado reproducible.** Es el mismo con 1 o con N procesos
  (`test_paralelo_igual_que_en_serie`).

## Comando

```
forja optimizar <estrategia.json> --data XAUUSD [--tf H1] [--metodo auto|rejilla|sobol|genetica|autopro]
                [--presupuesto 9000] [--objetivo sharpe|profit_factor|retorno_dd|sqn|compuesto]
                [--min-operaciones 30 --max-dd --min-pf] [--semilla 0] [--procesos N]
```

Imprime el Top 5 con su clase de meseta, su percentil 10 y el % de vecinos rentables, y
cuántas pruebas suma ya la familia en el registro. Deja en `resultados/opt-<clave>/`:
- `resultados.json`;
- `reporte.html`, con el Top 5 y los mapas de calor;
- `estrategia.json`, el grafo optimizado;
- `manifest.json`;
- la matriz de retornos.

## Auto-Pro (`core/optimize/autopro.py`, `core/flujos/autopro.py`; ADR-0019)

```
forja autopro <estrategia.json> --data XAUUSD [--tf H1] [--exclusiones dias,horas,lados]
              [--presupuesto 9000] [--objetivo sharpe] [--semilla 0] [--procesos N]
```

- **Barrido grueso → fino** (el método `autopro` del optimizador):
  1. **Rejilla gruesa.** Como mucho 8 valores por parámetro numérico, con los dos
     extremos, y todas las opciones. Si no cabe en la mitad del presupuesto, se toma una
     muestra.
  2. **Mesetas gruesas.** Cada punto se puntúa por el percentil 10 de sus vecinos gruesos.
     Los que caen fuera cuentan como 0 (ADR-0026). Se eligen las 3 mejores con el Top
     diverso.
  3. **Rejilla fina.** Alrededor de cada una, todos los valores originales entre sus dos
     vecinos gruesos, con lo que queda del presupuesto.

  Después sigue como cualquier método: vecindad de los finalistas, meseta y Top 5. Las dos
  fases cuentan en el registro.
- **Exclusiones.** Son parámetros del grafo, así que cuentan como pruebas. Cambian la
  familia: el grafo con exclusiones es otro.
  - **Días.** Un nodo `filtro.dia_semana` nuevo (`excl_dias`). Solo se optimizan los días
    con al menos el 1 % de las barras del activo, en el reloj del bróker: excluir un día
    sin datos no cambia nada, pero sumaría pruebas.
  - **Horas.** Un `filtro.horario` nuevo (`excl_horas`), con la hora de inicio (0-23) y la
    de fin (1-24) optimizables. Si el inicio es mayor que el fin, el tramo cruza la
    medianoche.
  - **Lados.** La `direccion` de cada orden pasa a ser optimizable:
    - a mercado, entre largo y corto;
    - pendiente, entre los lados que tienen su nivel, y «ambos» si tiene los dos.

  Los filtros se combinan con la señal de cada orden. El grafo por defecto no excluye nada.
- **Reproducibilidad.** Cada combinación del Top 5 se rehace desde el manifiesto:
  - la estrategia guardada;
  - los parámetros de su prueba en el registro;
  - el dataset, cargado de nuevo del almacén.

  Se evalúa en un evaluador nuevo. Sus retornos diarios y sus métricas deben ser los mismos,
  bit a bit. Si no, el comando falla.

## Nodo `filtro.dia_semana`

Cierto si el día del bróker de la barra no está excluido. Cada día (`lunes` … `domingo`) es
una opción: `operar` o `excluir`.
- **Sin lookahead.** El día se sabe en la apertura de la barra, y lo comprueba la prueba de
  lookahead con martes y viernes excluidos.
- **Exportación.** No es exportable hasta la fase 3, como el resto de nodos.
