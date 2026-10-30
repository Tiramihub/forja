# Suite de validación (Fase 2)

Código: `core/validate/`. La suite se construye capa a capa, en el orden del plan de la
fase 2. Este documento crece con ella.

| Capa | Estado |
|---|---|
| 1. Partición | Hecha |
| 2. Walk-forward | Hecho |
| 3. Embudo | Hecho |
| 4. Sensibilidad | Hecha |
| 5. Monte Carlo | Hecho |
| 6. Multiactivo | Hecho |
| 7. Régimen | Hecho (clasificador provisional) |
| 8. Significación | Hecha |
| 9-10 | Pendientes (paso 6 del plan) |

## Lo que la suite ve: el `Contexto`

`core/validate/contexto.py` reúne lo que la suite sabe de un activo:
- la serie base **hasta el corte del holdout**: si la tabla trae una barra que termina
  después del corte, el contexto no se crea;
- la ficha y los costes;
- el registro de pruebas.

Hace dos cosas:
- **`optimizar(desde, hasta, tramo)`** optimiza en un tramo y anota cada combinación como
  prueba de selección. Deja la matriz de retornos de las variantes. Es el mismo código que
  usa `forja optimizar`.
- **`ejecutar(combinación, desde, hasta)`** ejecuta la estrategia sobre un periodo.

## Capa 1: partición (`particion.py`)

- **Holdout.** Es el 20 % final del activo, desde su corte (ADR-0003, ADR-0015).
- **El tramo anterior** se parte en tiempo de calendario:
  - entrenamiento, el primer 75 %;
  - prueba, el 25 % restante.

  Es decir, 60/20/20 del total.
- **Fronteras.** Una barra base entra en un tramo solo si termina dentro de él.

## Métricas por tramo (`tramos.py`)

Una ejecución sobre entrenamiento + prueba se parte por tiempo:
- las operaciones, por su entrada;
- los retornos diarios, por su día del bróker.

Así los tramos se miden igual, y la prueba hereda los indicadores ya calentados con datos
pasados.

De cada tramo salen:
- operaciones, neto y PF;
- Sharpe (con la anualización de la clase del activo) y retorno anualizado;
- drawdown máximo;
- beneficio sin el mejor año y sin el 5 % de mejores operaciones.

## Capa 2: walk-forward (`walkforward.py`)

- **Ventanas.** Rodantes y ancladas, por defecto 4 años de entrenamiento y 1 de prueba,
  avanzando 1 año. Van alineadas al final del tramo anterior al corte, y las pruebas son
  seguidas, sin huecos ni solapes.
- **Si la historia es corta.** Si no caben 3 ventanas (`min_ventanas`), se encogen
  manteniendo la proporción 4:1, y el resultado lo dice (`reducidas`).
- **Cada ventana:**
  1. se reoptimiza en su entrenamiento con la regla de meseta: se queda el centro de la
     mejor meseta, la primera del Top 5;
  2. sus combinaciones van al registro con el tramo `wf_k` (son de selección);
  3. se mide en su prueba.
- **Curva fuera de muestra.** Las pruebas se unen en una sola curva.
- **WFE.** Es la media del retorno anualizado fuera de muestra entre la media dentro de
  muestra. Si el retorno dentro de muestra no es positivo, la WFE no existe, y el filtro
  falla.

## Capa 3: embudo (`embudo.py`)

Los filtros van en el orden de la tabla de §9. La estrategia muere en el primero que falla,
y los siguientes no se evalúan. Las advertencias no matan, pero llegan al veredicto. Los
umbrales están en `ConfigValidacion.umbrales` (`config.py`).

| Filtro | Mide | Por defecto |
|---|---|---|
| Rendimiento fuera de muestra | Sharpe de la prueba | > 0,5 |
| Riesgo | DD máximo de entrenamiento + prueba | < 35 % |
| Sospecha de suerte | Sharpe de la prueba > 3 con menos de 100 operaciones | Advertencia |
| Antisobreajuste (arriba) | Sharpe fuera / dentro | Advertencia si > 1,5 |
| Antisobreajuste (abajo) | WFE (la del peor modo) | ≥ 0,5 |
| Tamaño de muestra | Operaciones | ≥ 30 en la prueba y ≥ 100 en total |
| Base | Sharpe del entrenamiento | > 0 |
| Costes | PF con costes | ≥ 1,2 |
| Concentración | Beneficio sin el mejor año y sin el 5 % de mejores operaciones | Los dos > 0 |
| Walk-forward | Ventanas de prueba rentables (el peor modo) | ≥ 60 % |

Sin walk-forward, como en una variante de sensibilidad, sus dos filtros no aplican.

## Capa 4: sensibilidad (`sensibilidad.py`)

- **Qué se mueve.** Cada parámetro optimizable; si no hay ninguno, todos los numéricos menos
  los del riesgo.
- **Uno a uno**, a ±5, ±10 y ±20 %.
- **Al azar, todos a la vez:** 200 combinaciones dentro de ±10 % y otras 200 dentro de ±20 %.
- **Redondeo.** Cada valor se lleva a la rejilla del parámetro, o a un entero. Si el
  movimiento uno a uno no cambia nada al redondear (±5 % de 4 barras), se fuerza a un paso
  (ADR-0004). Nunca sale del rango del parámetro.
- **Medida.** Cada variante pasa por el embudo sin el walk-forward, y se mide el % que lo
  supera:
  - a ±10 %, uno a uno más las de azar a ±10 %;
  - a ±20 %, uno a uno más las de azar a ±20 %.
- **Clase**, a ±20 %:
  - **robusto**, con ≥ 70 %;
  - **moderado**, con 40-70 %;
  - **frágil**, por debajo.

  ±5 y ±10 son información.
- **Registro.** Cada variante distinta queda como prueba de `sensibilidad`, que no suma a
  la N. Dos niveles que redondean a los mismos valores son una sola prueba.

## Capa 5: Monte Carlo (`montecarlo.py`)

Se hace sobre la estrategia elegida, en el tramo anterior al corte. Son 1.000 simulaciones o
reejecuciones por familia, por defecto.

| Familia | Cómo | Qué da |
|---|---|---|
| 1. Reordenar | Permutaciones de las operaciones | Distribución del DD y de la racha perdedora. El beneficio final no cambia |
| 2. Bootstrap | Con reemplazo, simple y por bloques de 10 operaciones | Beneficio final (p5, p50, p95), probabilidad de pérdida y de ruina (la cuenta por debajo de −50 %) |
| 3. Omitir | Quitar al azar entre el 5 y el 10 % | Beneficio final |
| 4. Costes peores | Reejecución con spread ×1,5 y ×2, slippage aleatorio y comisión ×1,5 | Neto, PF y Sharpe de cada escenario |
| 5. Ruido | Reejecución con N(0; 0,1·ATR14) en cada precio del bid. La barra se rehace (máximo y mínimo, los extremos de los cuatro) y el ask conserva su spread | Beneficio final |
| 6. Retrasos | Reejecución con cada decisión una barra más tarde, y con el inicio desplazado de 1 a 60 días | Neto y su distribución |

- **Umbrales:**
  - el DD al percentil 95 de las reordenaciones debe ser menor que 1,5 veces el histórico;
  - la probabilidad de ruina (bootstrap simple), menor que el 1 %.

  Un camino histórico con suerte, con un DD menor que lo típico, no pasa el primero, y eso
  es lo que se busca.
- **Registro.** Las reejecuciones quedan como pruebas de `montecarlo`, y las familias de
  remuestreo como una prueba cada una. Ninguna suma a la N.
- **Coste.** Con 10 años de M15, el ruido es la familia cara: unos 0,25 s por reejecución,
  unos 4 minutos con las 1.000 por defecto.

El motor tiene para esto `Config.spread_mult`, `comision_mult` y `retraso_barras`. Con 1, 1
y 0 no cambia nada.

## Capa 6: multiactivo (`multiactivo.py`)

- **Qué se prueba.** La estrategia, sin reoptimizar, en los otros activos que se le pasen y
  en los timeframes vecinos: uno por debajo y uno por encima, sin bajar de la serie base de
  cada activo. Incluye el propio activo en los otros timeframes.
- **Holdout.** Cada activo usa su propio corte.
- **Sobrevivir.** Una celda sobrevive si pasa el embudo, sin el walk-forward.
- **Umbral.** Sobrevive en al menos el 50 % de los activos relacionados (misma clase, mismo
  timeframe). Sin activos relacionados, la capa no aplica.
- **Registro.** Cada celda queda como `backtest` con `cuenta_seleccion = False`: no suma a
  la N.

## Capa 7: régimen (`regimen.py`)

Es un clasificador **provisional** por reglas (pregunta 4 del plan), hasta el de 7 estados
de la fase 5. Va por barra de la estrategia:
- **tendencia** si el ADX(14) > 25; si no, **rango**;
- **volatilidad alta** si el ATR(14) supera su mediana de los últimos 365 días; si no,
  **baja**.

Es causal: el régimen de una barra solo usa esa barra y las anteriores, y lo comprueba
`tests/lookahead/test_lookahead_regimen.py`. Sin historia (las primeras 28 barras, o menos de
100 barras en la ventana de la mediana) la barra queda **sin dato**.

- **Operaciones.** Cada una toma el régimen de la última barra cerrada antes de su entrada.
  Por régimen se da: operaciones, neto, PF y R medio.
- **Aviso.** Si un eje gana y un solo régimen da al menos el 80 % de su neto (o gana
  mientras el otro pierde), la capa avisa. No mata.

## Capa 8: significación (`significacion.py`)

### Unidades

Se mide la **entrada**, con las mismas salidas:
- El resultado de una posición es el movimiento del precio dividido entre la distancia del
  stop (en R). Si la orden no lleva stop, se divide entre el precio de entrada.
- Lleva el spread y el slippage de entrada. No lleva la comisión ni el swap: los costes los
  mide el embudo.
- Las salidas parciales se juntan con su posición, ponderadas por sus lotes.

### Azar estratificado (ADR-0005)

- **Gemelos.** Cada posición real tiene un gemelo al azar:
  - en una barra base de su mismo trimestre y a su misma hora del bróker;
  - con su dirección y sus distancias de stop y objetivo;
  - con la regla de tiempo de su orden. Si la orden no sale por tiempo, el gemelo sale al
    cumplir la duración de la real.

  Se simulan con `nucleo.simular_lote`, la maquinaria de salida del motor.
- **Lo que no se replica.** Las salidas que dependen del camino (trailing, breakeven,
  parcial, señal contraria, viernes) no se aplican a los gemelos.
- **Criterio.** Una simulación es un gemelo por posición. La media de la estrategia se
  compara con las medias simuladas, y se pide un p ≤ α, con p = (1 + nº de simulaciones
  ≥ real) / (S + 1).
- **Šidák.** α = 1 − 0,95^(1/N efectiva). Las simulaciones son S = 20 / α, entre 1.000 y
  20.000.
- **Límite.** Con el tope de 20.000, el p más pequeño posible es 1/20.001. Por encima de unas
  1.025 pruebas efectivas, α queda por debajo y la capa no puede aprobar.
- **Registro.** Queda una prueba `azar` (robustez).
- **Coste.** 20.000 simulaciones de 2.600 posiciones cuestan unos 6 s.

### Control de beta (ADR-0005)

- **A quién aplica.** Solo a las estrategias de un solo lado: todas sus órdenes van al
  mismo lado.
- **Referencia.** Entrar cada día en la primera barra base de la hora mediana de las
  entradas reales, del mismo lado, con:
  - el stop y el objetivo de la mediana de las reales, en fracción del precio;
  - la regla de tiempo de la orden más usada, o la duración mediana.
- **Criterio.** La regla debe ganarle con t ≥ 2 (Welch, sobre el resultado por posición) y
  con más media que la referencia en el tramo de prueba. Si no, el motivo es
  `deriva_del_activo`, aunque pase lo demás.
- **Siempre**, también con dos lados, se informa:
  - del reparto por lado;
  - del **espejo**: la misma regla con largo ↔ corto, ejecutada entera.
- **Registro.** La referencia queda como prueba `azar`, y el espejo como `backtest` con
  `cuenta_seleccion = False`.

### Deflated Sharpe (§9)

- **Fórmulas.** PSR y SR* con las fórmulas de §9:
  - el Sharpe es por día, sin anualizar, sobre los retornos diarios del tramo anterior al
    corte;
  - la curtosis va sin restar 3.
- **N efectiva.**
  - Se leen las columnas de retornos de todas las pruebas de selección de la familia en el
    registro, una matriz por optimización.
  - Las columnas repetidas cuentan una vez.
  - Se agrupan por correlación > 0,7, con líderes: cada columna se une al líder más
    correlacionado o abre un grupo, y las planas forman uno aparte. El método es
    determinista y escala a 9.000 variantes.
  - N efectiva = grupos + pruebas de selección sin retornos, y como mínimo 1. El examen le
    sumará las aperturas del holdout.
- **V[SR].** Es la varianza de los Sharpe de los grupos (la media de cada grupo). Con N = 1,
  SR* = 0 y queda el PSR contra 0.
- **Criterio.** DSR ≥ 0,95.
- **Prueba.** Reproduce el ejemplo de Bailey y López de Prado (2014): SR₀ = 0,1132 y
  DSR = 0,9004.

### PBO por CSCV (ADR-0007)

- **Matriz.** La de retornos de la optimización (días × variantes). Las columnas repetidas
  cuentan una vez, y nunca se fabrican variantes.
- **Cálculo.**
  - Los días se parten en S = 16 bloques seguidos.
  - En cada una de las C(16, 8) = 12.870 combinaciones, la variante con mejor Sharpe dentro
    de muestra se mide fuera por su rango relativo ω (rango medio entre N + 1).
  - Con λ = ln(ω / (1 − ω)), el PBO es la fracción de combinaciones con λ ≤ 0.
- **Criterio.** PBO < 0,2.
- **Si no aplica.** Con menos de 16 variantes distintas, la capa dice «no aplica» y el peso
  lo lleva el Deflated Sharpe.
- **Pruebas.** Sobre ruido, el PBO sale cerca de 0,5; con una variante con ventaja real,
  cerca de 0.

## Configuración

- **`ConfigValidacion()`** es la de verdad: optimización `auto` con 9.000 combinaciones, que
  hace la rejilla completa si cabe y si no, Sobol.
- **`ConfigValidacion.rapida()`** tiene los mismos umbrales y menos cálculo: 150
  combinaciones, 20 variantes al azar por radio, 300 simulaciones y 8 reejecuciones con
  ruido, y de 200 a 2.000 simulaciones al azar. Es para la CI y las pruebas, nunca para un veredicto.

## Nodo `filtro.azar`

Da señales al azar para la calibración (§14) y para comparar contra el azar. El azar de cada
barra sale de su fecha y de la semilla (splitmix64), no de su posición. Así:
- la misma barra da lo mismo en cualquier ventana de datos;
- cortar en t no cambia nada antes de t, como comprueba la prueba de lookahead.
