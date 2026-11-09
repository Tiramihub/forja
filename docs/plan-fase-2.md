# Plan de la Fase 2 — optimización y suite de validación

Fecha: 2026-10-29. Estado: **cerrado** el 2026-10-30 (respuestas y cierre al final).

Como pide §17, primero se escriben las pruebas de calibración de §14 (que deben fallar) y
luego la suite, hasta que pasen.

## Qué queda hecho al cerrar la fase

Son los criterios de §15 (spec v1.2) y los que añaden los ADR:

1. **Optimizador.**
   - Métodos: rejilla, Sobol y genética.
   - Detección de meseta (§8) y Top 5 diverso.
   - Cada combinación queda en el registro.
2. **Partición 60/20/20** con el holdout bloqueado. Examen final con su apertura
   registrada, contada por estrategia y por activo (ADR-0003).
3. **Walk-forward** rodante y anclado, reoptimizando cada ventana con la regla de meseta.
4. **Embudo** con los umbrales de §9, configurables.
5. **Robustez.**
   - Sensibilidad a ±5, ±10 y ±20 %, con Robusto exigido a ±20 % (ADR-0004).
   - Las seis familias de Monte Carlo.
   - Multiactivo y multitimeframe.
   - Robustez por régimen.
6. **Significación.**
   - Contra el azar estratificado.
   - Control de beta (ADR-0005).
   - Deflated Sharpe con la N del registro.
   - PBO con al menos 16 variantes (ADR-0007).
7. **Veredicto** con explicación, techo por muestra (ADR-0006) y reporte de validación HTML.
8. **Calibración.** Entradas al azar rechazadas en al menos el 95 % de los casos, ventaja
   plantada detectada, deriva plantada rechazada y sobreajuste forzado en Frágil o
   Rechazado.
9. **Auto-Pro** (ADR-0019): barrido grueso → fino, tabla de parámetros y exclusiones
   (días, horas, lados) y verificación de reproducibilidad.
10. **Validación en lote** de muchas estrategias por muchos activos en paralelo, con la
    misma suite y un mapa de supervivencia.
11. **Vision Lab como estrés** (ADR-0016): caminos simulados con bandas y el EA ejecutado
    sobre ellos. Nunca cuenta como validación.
12. **En paralelo, catálogo amplio de mercados** (ADR-0023): descarga reanudable de
    Dukascopy y Binance, por el mismo camino de importación.

**Lo que no entra:**
- generador MQL y paridad (fase 3);
- interfaz (fase 4);
- clasificador de 7 estados y cadena de regímenes del Vision Lab (fase 5; ver la
  pregunta 4);
- optimización bayesiana con Optuna (pregunta 2);
- workers remotos por Redis (fase 7). En esta fase el paralelismo es local, por procesos.

## Lo que ya hay y se reutiliza (comprobado el 2026-10-29)

- **Velocidad del motor.** Un backtest completo sobre 13 años de XAUUSD en H1 (series +
  núcleo) tarda unos 0,04 s. 9.000 combinaciones serían unos 6 minutos en un núcleo, y
  menos de 1 minuto en los 12 del PC.
- **Simulación en lote.** `nucleo.simular_lote` ya simula entradas arbitrarias con la
  misma maquinaria de salida: es la base del azar y del control de beta.
- **Registro de pruebas.**
  - Ya tiene los tipos `optimizacion`, `sensibilidad`, `montecarlo`, `azar` y `paridad`.
  - Tramos `is`, `oos`, `holdout`, `fresco` y `wf_k`.
  - Corte del holdout por activo y aperturas por activo (cierre de la fase 1).
- **Parámetros optimizables.** El esquema del grafo ya los admite en los parámetros
  numéricos (`optimizable`, `min`, `max`, `paso`), pero no en los de opción (pregunta 6).
- **Datos.** El almacén tiene 7 mercados y ocupa 374 MB. ES y NQ están en M1, con unos
  150 MB cada uno. Hay 1,5 TB libres en `D:`.

## 1. Pruebas de calibración primero (`tests/calibration/`)

Se escriben antes que la suite, y al principio fallan porque `core.validate` no existe.

- **Series sintéticas.**
  - Salen de un camino continuo submuestreado, para que el OHLC sea coherente (§14,
    lección de la nota 86).
  - Generador: `core/validate/sinteticas.py`. Tiene semilla y crea bid/ask con spread.
  - Tipos: paseo aleatorio, deriva constante y paseo con una ventaja plantada (un
    desplazamiento de tamaño δ tras un evento horario fijo).
- **Las cuatro pruebas.**

| Prueba | Montaje | Criterio |
|---|---|---|
| Entradas al azar | Estrategias con entradas aleatorias, de los dos lados y de uno solo, sobre los 7 mercados reales y sobre paseos aleatorios | Rechazadas en ≥ 95 % de los casos |
| Ventaja plantada | Una regla que explota el evento, con δ de 0 a 4 veces el coste de una operación | Rechazada con δ por debajo del coste; Moderado o mejor con δ ≥ 2 veces el coste. **Ajuste (2026-10-30, Adrián):** detectada desde 4 veces; 2 y 3 veces son zona gris (`docs/calibracion.md`) |
| Deriva plantada | Serie con deriva alcista y una regla de solo compras sin ventaja | Rechazada por el control de beta, con el motivo «deriva del activo» |
| Sobreajuste forzado | Una regla de 8 parámetros optimizada a fondo (genética, 5.000 evaluaciones) sobre un paseo aleatorio | Frágil o Rechazado |

- **Dos tamaños.** En CI corre una versión reducida (pregunta 8); en local, la completa.
  El resultado de la completa queda en `docs/calibracion.md`, con cualquier ajuste de
  umbrales que haga falta (§14: «el ajuste queda registrado»).

## 2. Optimizador (`core/optimize/`)

- **Espacio.**
  - Se lee de los parámetros `optimizable` del grafo.
  - La rejilla sale de `min`, `max` y `paso`.
  - Cada combinación es un grafo válido, con sus hashes `hash_logica` y `hash_familia`.
- **Métodos.**
  - **Rejilla completa** para 1 a 3 parámetros.
  - **Sobol** (`scipy.stats.qmc`, con su semilla) para espacios grandes, redondeado a la
    rejilla.
  - **Genética propia** con `PCG64`: torneo, cruce uniforme, mutación de ±1-2 pasos y
    élite. Va sin DEAP, que no tiene ruedas para Python 3.14 (pregunta 2).
- **Presupuesto.** Configurable, sin tope fijo. Por defecto, 9.000 combinaciones, como el
  Auto-Pro local de StratOS. El reporte recuerda que más pruebas son más riesgo de
  seleccionar suerte.
- **Función objetivo.**
  - Una de: Sharpe, profit factor, retorno/drawdown, SQN o un compuesto configurable.
  - Restricciones duras: mínimo de operaciones, drawdown máximo y PF mínimo. Quien no las
    cumple puntúa 0.
  - Se calcula **solo en el tramo de entrenamiento**.
- **Meseta (§8).**
  - Vecinos: ±1 y ±2 pasos en cada parámetro, más 50 combinaciones aleatorias dentro de
    ±10 %.
  - Se calculan la mediana, el percentil 10 y el % de vecinos rentables.
  - Clasificación en meseta, ladera o pico aislado.
  - Orden final por el percentil 10 de la vecindad.
- **Top 5 diverso.**
  - Agrupa los candidatos por distancia en el espacio normalizado (pregunta 7).
  - Elige el mejor de cada grupo.
- **Rendimiento.**
  - Indicadores en caché por (nodo, parámetros, entrada) dentro de cada proceso.
  - Paralelismo con `ProcessPoolExecutor` (spawn en Windows) y una semilla por tarea
    sacada de la semilla maestra (`SeedSequence.spawn`). Los resultados se ordenan por
    índice de combinación, así que el resultado es el mismo con 1 o con 12 procesos.
  - Progreso, cancelación y reanudación desde el registro: lo ya probado no se repite.
- **Registro.**
  - Cada combinación es una prueba de tipo `optimizacion`, de selección (suma a la N).
  - Hay un manifiesto por ejecución, y los retornos diarios de todas las variantes van en
    una sola matriz Parquet por ejecución (pregunta 9).
- **Comando:** `forja optimizar <estrategia.json> --data XAUUSD --tf H1 --metodo
  rejilla|sobol|genetica --presupuesto N --objetivo sharpe [--procesos 12]`.
- **Salida.**
  - Top 5 con su curva.
  - Mapa de calor 2D por cada par de parámetros, con la meseta marcada.
  - La superficie 3D queda para la interfaz (fase 4).

## 3. Auto-Pro (ADR-0019)

- **Barrido grueso → fino.**
  - Primero una rejilla gruesa (cada parámetro con como mucho unos 8 valores).
  - Después, una fina alrededor de las 3 mejores mesetas.
  - Las dos fases cuentan en el registro.
- **Tabla de parámetros y exclusiones.** Las exclusiones son parámetros del grafo y cuentan
  como pruebas:
  - **días:** nodo nuevo `filtro.dia_semana`, con prueba de lookahead y marcado no
    exportable hasta la fase 3;
  - **horas:** el `filtro.horario` que ya existe, con sus parámetros optimizables;
  - **lados:** el parámetro `direccion` de la orden, optimizable entre largo, corto y
    ambos (pregunta 6).
- **Verificar reproducibilidad.** Reejecuta las Top 5 desde sus manifiestos y comprueba
  que dan los mismos números, bit a bit.
- **Comando:** `forja autopro <estrategia.json> --data ... [--exclusiones dias,horas,lados]`.

## 4. Suite de validación (`core/validate/`)

`forja validar <estrategia.json> --data XAUUSD --tf H1` ejecuta las capas 1 a 8 sobre el
tramo anterior al corte. Si la estrategia no queda rechazada, deja un **preveredicto**. La
capa 9 es un comando aparte (pregunta 1).

| Capa | Qué hace en Forja |
|---|---|
| 1. Partición | Entrenamiento: el primer 75 % del tramo anterior al corte; prueba: el 25 % restante. Equivale a 60/20 del total, con el holdout como el 20 % final. Todo en tiempo de calendario |
| 2. Walk-forward | Ventanas rodantes y ancladas (por defecto, 4 años de entrenamiento y 1 de prueba, avanzando 1 año) dentro del tramo anterior al corte. Reoptimiza cada ventana con la regla de meseta. Los tramos de prueba se unen en una sola curva fuera de muestra, y se calcula la WFE |
| 3. Embudo | Los umbrales de §9, en el orden de la tabla. La estrategia muere en el primer filtro que falla. Los umbrales van en `ConfigValidacion` (Pydantic) y se pueden cambiar con `--config validacion.json` |
| 4. Sensibilidad | Cada parámetro a ±5, ±10 y ±20 %, por separado; 200 combinaciones aleatorias a ±10 % y otras 200 a ±20 %. En los enteros, al menos ±1 paso. Se mide el % que sigue pasando el embudo (Robusto ≥ 70 % a ±20 %) |
| 5. Monte Carlo | Las seis familias de §9 (detalle abajo), 1.000 simulaciones cada una por defecto |
| 6. Multiactivo | La estrategia, sin reoptimizar, en los activos del almacén (de su clase y de otras) y en los timeframes vecinos. Cada activo usa su propio corte. Sobrevive donde pasa el embudo. Mapa de supervivencia activo × timeframe |
| 7. Régimen | Resultado en tendencia, rango, volatilidad alta y baja, con un clasificador provisional por reglas (pregunta 4). Avisa si casi todo el beneficio viene de un régimen |
| 8. Significación | Azar estratificado, control de beta, Deflated Sharpe y PBO (detalle abajo) |
| 9. Holdout | `forja examen`: una sola ejecución con su apertura registrada (por estrategia y por activo). Avisa a partir de 5 aperturas del activo. El número de aperturas entra en el Deflated Sharpe del examen |
| 10. Veredicto | Cada capa da aprobado, advertencia o falla. El global es Robusto, Moderado, Frágil o Rechazado (reglas abajo) |

### Monte Carlo (capa 5)

1. **Reordenar operaciones.** Da la distribución del drawdown y de las rachas.
2. **Bootstrap.**
   - Simple y por bloques (por defecto, bloques de 10 operaciones; configurable).
   - Da la distribución del beneficio final, la probabilidad de pérdida y el intervalo
     del 5 % al 95 %.
3. **Omitir operaciones.** Quita al azar entre el 5 y el 10 % de las operaciones.
4. **Costes peores.**
   - Spread ×1,5 y ×2, slippage aleatorio y comisión ×1,5.
   - Necesita un `Config.spread_mult` nuevo en el motor: el ask se recalcula como
     bid + k·spread.
5. **Ruido en los precios.**
   - Se reejecuta la estrategia entera, no solo sus operaciones.
   - Cada precio OHLC recibe un ruido N(0; 0,1·ATR) independiente. Después se rehace el
     máximo y el mínimo para que la barra siga siendo coherente, y el ask se mueve con el
     bid.
6. **Retrasos.**
   - Ejecución una barra de la estrategia más tarde (una opción `retraso` nueva en la
     compilación).
   - Fecha de inicio desplazada al azar entre 0 y 60 días.

**Umbrales:** DD al percentil 95 < 1,5 × DD histórico, y probabilidad de ruina (−50 %) < 1 %.

### Significación (capa 8)

- **Azar estratificado** (ADR-0005).
  - Las entradas al azar van por trimestre y hora de las reales.
  - Llevan la misma dirección, las mismas distancias de stop y objetivo y la misma salida
    por tiempo.
  - Se simulan con `simular_lote`.
  - Se pide el percentil ≥ 95, corregido por la N efectiva (pregunta 3).
- **Control de beta** (estrategias de un solo lado).
  - Referencia: entrar cada día a la hora mediana de las reales, con las mismas salidas.
  - La regla debe ganarle con t ≥ 2 (Welch, sobre el resultado en R por operación) y ser
    positiva fuera de muestra.
  - Si no, el veredicto es «deriva del activo», aunque pase lo demás.
  - Siempre se informa del espejo (la misma regla del otro lado) y del reparto por lado.
- **Deflated Sharpe.**
  - PSR y SR* con las fórmulas de §9.
  - N es la N efectiva: las variantes de la familia en el registro, agrupadas por
    correlación de sus retornos diarios (pregunta 3).
  - Con N = 1 se reduce al PSR contra 0.
- **PBO por CSCV.**
  - Con S = 16, solo si hay ≥ 16 variantes de la familia; si no, «no aplica» (ADR-0007).
  - Usa la matriz de retornos del registro, sin fabricar variantes.
- **Opcionales** (con `--caro`): permutación de precios con reoptimización completa, y el
  Reality Check de White o el SPA de Hansen.

### Reglas del veredicto (propuesta; se ajustan con la calibración)

| Veredicto | Condición |
|---|---|
| Rechazado | Falla el embudo, el control de beta (motivo «deriva del activo»), el azar, el Deflated Sharpe, el PBO o el holdout; o hay menos de 100 operaciones (ADR-0006) |
| Frágil | Sin fallas, pero la sensibilidad a ±20 % es < 40 %, o falla el Monte Carlo o el multiactivo |
| Moderado | Sin fallas ni condiciones de Frágil, con sensibilidad del 40-70 %, o con advertencias; o con 100-299 operaciones |
| Robusto | Todas las capas aprobadas, sensibilidad ≥ 70 % a ±20 %, ≥ 300 operaciones y ≥ 60 fuera de muestra |

El veredicto explica en lenguaje sencillo cada falla y cada advertencia. Nunca promete
rentabilidad.

### Registro

- Cada variante de sensibilidad, Monte Carlo y azar se registra como prueba de robustez:
  no suma a la N (ADR-0015).
- El multiactivo se registra como backtest con `cuenta_seleccion = False`.
- Las reoptimizaciones del walk-forward son de selección (tramos `wf_k`).

## 5. Validación en lote

- **Comando:** `forja validar-lote <carpeta o lista> --data XAUUSD,EURUSD,... --tf H1`.
- Corre la misma suite por cada pareja estrategia × activo, en paralelo por procesos.
- Da una tabla de veredictos y un mapa de supervivencia estrategia × activo, en HTML.
- Cada pareja deja su propio reporte y sus pruebas en el registro.

## 6. Vision Lab como estrés (ADR-0016)

- **Caminos.**
  - Bootstrap por bloques de las barras base: cada barra se toma relativa al cierre
    anterior, con su spread, y por días enteros del bróker para conservar la forma
    intradía.
  - Variante GARCH(1,1) ajustada a los retornos diarios, que reescala la volatilidad de
    los días remuestreados.
  - La cadena de regímenes llega en la fase 5 (pregunta 4).
  - Horizonte por defecto de 365 días; 1.000 caminos; semilla registrada.
- **Estrés.**
  - El EA se ejecuta sobre cada camino con el mismo motor.
  - Da la distribución del resultado y del drawdown, y un abanico con bandas del 5, 25,
    50, 75 y 95 %.
  - Nunca aparece un «% de precisión» ni de «fiabilidad».
- **Diseñar sobre el futuro proyectado.**
  - Optimiza sobre los caminos, en el tramo nuevo `simulado` del registro.
  - Cuenta como selección, y el resultado está obligado a pasar después la suite sobre
    datos reales.
- **Texto fijo en el reporte:** «Escenarios simulados a partir del pasado. No es una
  predicción.»
- **Comando:** `forja estres <estrategia.json> --data XAUUSD [--horizonte 365 --caminos
  1000 --modelo bloques|garch]`.

## 7. Reporte de validación (HTML)

El reporte es autocontenido, con ECharts incrustado, como el de la fase 1. Contiene:
- el embudo, con las variantes que entran y salen de cada filtro;
- el **cementerio del sobreajuste**: dentro frente a fuera de muestra de todas las
  variantes de la familia;
- la sensibilidad por parámetro;
- el abanico de Monte Carlo;
- el mapa de supervivencia;
- el desglose por régimen;
- el control de beta con el espejo;
- el veredicto con su explicación;
- el manifiesto.

El PDF sale de imprimir el HTML desde el navegador, con una hoja de estilo de impresión
(pregunta 10).

## 8. Catálogo amplio de mercados, en paralelo (ADR-0023)

- **Descargadores.**
  - `core/data/descargar/dukascopy.py`: ficheros `.bi5` por hora, bid y ask, agregados a
    M1.
  - `core/data/descargar/binance.py`: klines de data.binance.vision.
  - Los dos son reanudables, con caché de lo ya bajado, límite de velocidad y control de
    disco.
- **Mismo camino que el resto.** Lo descargado pasa por el mismo camino de importación,
  calidad, ficha y dataset inmutable.
- **Disco.** Unos 150 MB por mercado en M1: el catálogo de StratOS (544 mercados) cabe en
  unos 80 GB.
- **Cuándo se hace.** Como no toca el motor ni la suite, propongo hacerlo en una sesión
  aparte, en paralelo (pregunta 5).
- **Quién lo hace, para gastar menos.**

| Trabajo | Modelo | Esfuerzo |
|---|---|---|
| Descargadores, fichas de los mercados nuevos y sus pruebas. Lo descargado se compara barra a barra con los 7 mercados del vault | Sonnet 5.5 | Medio |
| Descarga masiva: lanzar, reanudar, importar, anotar la calidad y vigilar el disco, con instrucciones cerradas. Si algo no cuadra, se para y pregunta | Haiku 5.5 | Bajo |
| Núcleo de la fase: suite, calibración, Deflated Sharpe y PBO | Opus 5.5 (la sesión principal) | El de la sesión |

  La descarga masiva solo empieza cuando las pruebas del descargador están en verde: un
  error en el divisor de precio de un instrumento no falla, solo da precios falsos.

## 9. Pruebas de la fase (antes del código)

- **Calibración** (§1).
- **Unitarias.**
  - Meseta y Top 5 sobre funciones objetivo analíticas, con la respuesta conocida.
  - PSR, DSR y PBO contra los ejemplos publicados de Bailey y López de Prado.
  - Fronteras de la partición y del walk-forward: ningún tramo toca el corte.
  - Determinismo con 1 y con N procesos.
  - Un nodo de lookahead para `filtro.dia_semana`.
  - Reglas del veredicto, una por fila.
- **Fugas del holdout.** Ninguna capa 1-8 ni ningún optimizador lee una barra que termine
  después del corte. Se comprueba envolviendo el almacén para que falle si se pide.
- **Rendimiento.** 1.000 combinaciones de 10 años en H1 en menos de 30 s con 12 procesos.
  La referencia se guarda en `tests/perf/`.

## 10. Dependencias nuevas

- `scipy==1.18.1`, con ruedas para Python 3.14: Sobol, la normal y su inversa, el ajuste
  del GARCH y el agrupamiento jerárquico.
- Nada más. La genética es propia, y Optuna queda fuera (pregunta 2).

## Orden de trabajo y commits

1. Calibración: series sintéticas y las cuatro pruebas, en rojo.
2. Optimizador: espacio, rejilla, Sobol, genética, meseta, Top 5, paralelismo y registro.
3. Partición, walk-forward y embudo con `ConfigValidacion`.
4. Sensibilidad, Monte Carlo (con `spread_mult` y `retraso` en el motor) y multiactivo.
5. Régimen provisional y significación (azar, beta, DSR, PBO).
6. Veredicto, reporte, `forja validar` y `forja examen`. Calibración en verde.
7. Auto-Pro, exclusiones y validación en lote.
8. Vision Lab.
9. Cierre: criterios uno por uno, y una revisión por un subagente centrada en fugas del
   holdout, conteo de pruebas y calibración.

En paralelo, en otra sesión: el catálogo de mercados (§8).

## Preguntas antes de escribir código

1. **Holdout dentro o fuera de `forja validar`.**
   - El holdout es de un solo uso y se cuenta por activo. Si `validar` lo abriera solo,
     cada validación de prueba gastaría una apertura.
   - **Propuesta:** `validar` hace las capas 1-8 y deja un preveredicto. `forja examen`
     abre el holdout, solo si el preveredicto no es Rechazado, y da el veredicto final.
2. **Métodos de optimización.**
   - DEAP y Optuna no tienen ruedas para Python 3.14.
   - **Propuesta:** genética propia (pequeña, determinista y probada) y Optuna fuera de la
     fase. §8 la marca como opción para backtests caros, y los nuestros cuestan 0,04 s.
3. **Corrección por número de pruebas.**
   - La N efectiva se estima agrupando las variantes de la familia cuya correlación de
     retornos diarios supera 0,7.
   - Esa N entra en el Deflated Sharpe.
   - Para el azar, el percentil exigido se corrige con Šidák:
     p < 1 − 0,95^(1/N efectiva). El número de simulaciones al azar crece hasta poder
     resolver ese p, con un tope de 20.000.
   - **Propuesta:** así. Alternativa: aplicar la corrección solo en el Deflated Sharpe y
     dejar el azar al percentil 95 fijo.
4. **Regímenes antes de la fase 5.**
   - La capa 7 y la cadena de regímenes del Vision Lab dependen del clasificador de 7
     estados, que es de la fase 5.
   - **Propuesta:** un clasificador provisional por reglas para la capa 7: tendencia o
     rango según el ADX(14) > 25, y volatilidad alta o baja según el ATR frente a su
     mediana de un año. Es causal y lleva su prueba de lookahead. El Vision Lab va en esta
     fase con bloques y GARCH, y la cadena de regímenes llega con la fase 5.
5. **Catálogo de mercados.**
   - **Propuesta:** una sesión aparte, en paralelo, con los descargadores de Dukascopy y
     Binance.
   - Se descarga todo en M1 (unos 80 GB), empezando por los mercados del Elite de StratOS
     (44) y siguiendo con el resto.
   - yfinance en D1 solo para lo que Dukascopy no tenga.
   - Primero Sonnet 5.5 (esfuerzo medio) escribe y prueba los descargadores; después
     Haiku 5.5 (esfuerzo bajo) hace la descarga masiva (tabla de la sección 8).
6. **Optimizar parámetros de opción** (los lados, el reloj…).
   - Hoy solo se optimizan los numéricos.
   - **Propuesta:** esquema del grafo 1.1, con `optimizable` y `candidatos` en
     `ParamOpcion`, y un migrador trivial desde 1.0. Lleva un ADR nuevo y su cambio en §5.
7. **Top 5 diverso.**
   - **Propuesta:** dos candidatos son del mismo grupo si, en cada parámetro, están a
     menos del 10 % de su rango (distancia de Chebyshev normalizada).
8. **Tamaño de la calibración.**
   - **Propuesta:** en CI, 100 estrategias al azar sobre series sintéticas, más un caso de
     cada una de las otras tres pruebas.
   - En local (marca `calibracion`), las 500 sobre los 7 mercados reales y la curva
     completa de la ventaja plantada, en unos minutos con 12 procesos.
9. **Retornos de las variantes** (los necesita el PBO).
   - **Propuesta:** una matriz Parquet por ejecución (variantes × días), y cada prueba
     apunta a su columna. Con 9.000 variantes son unos pocos MB, frente a 9.000 ficheros.
10. **PDF del reporte.**
    - **Propuesta:** una hoja de estilo de impresión y «Imprimir → PDF» desde el
      navegador, sin dependencias nuevas. Si quieres un PDF generado por comando, haría
      falta un navegador sin cabeza (Playwright), que entra en la fase 4 de todas formas.

## Respuestas aprobadas (2026-10-29)

Adrián aprobó el plan con **todas las propuestas**:

1. `forja validar` hace las capas 1-8 y deja un preveredicto. `forja examen` abre el
   holdout, solo si el preveredicto no es Rechazado, y da el veredicto final.
2. Genética propia y Optuna fuera de la fase. Nada de DEAP.
3. La N efectiva agrupa las variantes de la familia con correlación > 0,7. Entra en el
   Deflated Sharpe, y el azar se corrige con Šidák, con hasta 20.000 simulaciones.
4. La capa 7 usa un clasificador provisional por reglas (ADX y ATR), causal y con su
   prueba de lookahead. El Vision Lab va con bloques y GARCH; la cadena de regímenes llega
   en la fase 5.
5. El catálogo de mercados va en sesiones aparte, en paralelo. Sonnet 5.5 (esfuerzo
   medio) escribe y prueba los descargadores; después, Haiku 5.5 (esfuerzo bajo) hace la
   descarga masiva en M1. yfinance en D1 solo para lo que Dukascopy no tenga.
6. Grafo 1.1 con parámetros de opción optimizables: **ADR-0024**.
7. Top 5 diverso: mismo grupo si, en cada parámetro, la distancia es menor del 10 % de su
   rango. **Ajuste al implementarlo (2026-10-30):** con rejillas de menos de 11 valores, un
   solo paso ya supera el 10 % y cada combinación sería su propio grupo, así que el Top 5
   podía volver a ser cinco vecinos del mismo pico. Ahora el grupo es ±2 pasos (la vecindad
   de la meseta) o el 10 % del rango, lo que sea mayor (`docs/optimizacion.md`).
8. Calibración: en CI, 100 estrategias al azar sobre series sintéticas y un caso de cada
   una de las otras pruebas. En local (marca `calibracion`), las 500 sobre los 7 mercados
   y la curva completa de la ventaja plantada.
9. Retornos de las variantes en una matriz Parquet por ejecución; cada prueba apunta a su
   columna.
10. PDF por impresión desde el navegador, con hoja de estilo de impresión.

## Decisiones durante la implementación (2026-10-30)

Las tomó Adrián en el paso 6, con los números de la calibración:

- **ADR-0025.**
  - El umbral del Monte Carlo pasa de 1,5 a 2 veces el DD histórico.
  - El holdout falla si no pasa los umbrales del tramo de prueba (Sharpe > 0,5, PF ≥ 1,2
    y 30 operaciones), o si el Deflated Sharpe con las aperturas sumadas a la N queda por
    debajo de 0,95.
- **ADR-0026.** En la meseta, los vecinos que caen fuera del rango cuentan como no
  rentables, con puntuación 0. Así el borde no gana por tener menos vecinos.
- **Calibración de la ventaja plantada.** Con 2 veces el coste, la ventaja neta es igual al
  coste y el ruido de muestreo de 2 años de prueba la tumba en el embudo. Se exige la
  detección desde 4 veces el coste, sin aflojar umbrales (`docs/calibracion.md`).

## Cierre de la fase (2026-10-30)

### Criterios, uno por uno

| # | Criterio | Evidencia |
|---|---|---|
| 1 | Optimizador: rejilla, Sobol, genética, meseta, Top 5 diverso y registro | `test_optimizador.py`, `test_evaluador.py` (en serie y en paralelo, el mismo resultado). Rendimiento: 1.000 combinaciones de 10 años de XAUUSD en 17,6 s (meta: 30 s) |
| 2 | Partición 60/20/20 con el holdout bloqueado, y examen con su apertura por estrategia y activo | `test_validacion_tramos.py`. `test_ninguna_capa_lee_el_holdout`: con el holdout cambiado entero, la validación da lo mismo. `test_validar_y_examen`: una sola vez. Veto a la familia (ADR-0027) |
| 3 | Walk-forward rodante y anclado, con la regla de meseta | `test_ventanas_rodantes_y_ancladas`, `test_walkforward_con_ventaja_plantada` |
| 4 | Embudo de §9, configurable | `test_embudo_*` |
| 5 | Sensibilidad, Monte Carlo en seis familias, multiactivo y régimen | `test_robustez.py`, `test_significacion.py` (régimen) y su prueba de lookahead |
| 6 | Azar, control de beta, Deflated Sharpe y PBO | `test_significacion.py`: reproduce el ejemplo de Bailey y López de Prado (SR₀ = 0,1132 y DSR = 0,9004). Medida sola, la capa 8 aprueba 1 de 60 estrategias al azar |
| 7 | Veredicto con explicación, techo por muestra y reporte HTML | `test_veredicto.py`, una prueba por fila. Reportes revisados en el navegador |
| 8 | Calibración | Ver `docs/calibracion.md`. 100 de 100 estrategias al azar rechazadas; ventaja plantada detectada desde 4 veces el coste; deriva plantada rechazada por el control de beta; sobreajuste forzado rechazado, y su PBO suspende por su cuenta |
| 9 | Auto-Pro: grueso → fino, exclusiones y reproducibilidad | `test_autopro.py`, `test_autopro_cli.py`: el Top 5 se rehace bit a bit |
| 10 | Validación en lote, en paralelo, con mapa de supervivencia | `test_validar_lote_cli`: el mismo resultado con 1 y con 2 procesos |
| 11 | Vision Lab como estrés | `test_vision.py`: caminos coherentes y deterministas, GARCH recuperado y caminos que no ven el holdout |
| 12 | Catálogo de mercados, en paralelo | Descargadores fusionados (PR 1, sesión de Sonnet). Descarga masiva: la prioridad 1 completa (7 mercados en M1, 14 de 14 verificados). La prioridad 2 está parada en AUDCAD, esperando el visto bueno de Adrián |

En total hay 548 pruebas en verde, más la pasada de cobertura sin JIT, ruff y mypy. La CI
está en verde.

### Con datos reales

Prueba: el cruce de EMA de los fixtures, sobre la base M15 del vault, en un almacén temporal
(no se tocó el registro de Adrián).

- **XAUUSD H1, configuración completa.** 9.600 combinaciones en 119 s, todas en el
  registro. Rechazada:
  - en el embudo (Sharpe de la prueba −0,21);
  - en el control de beta (t = 0,89 contra entrar cada día a las 12 h): lo que gana es la
    deriva del oro.
- **EURUSD H1**, con GBPUSD y USDJPY en el multiactivo y un presupuesto de 1.000 por
  optimización. Rechazada en 44 s: Sharpe de la prueba −0,62, y beta con t = −1,60.

Una estrategia que pase el embudo añade el walk-forward: 12 reoptimizaciones con el mismo
presupuesto, del orden de 10 a 15 minutos más con la configuración completa.

### Revisión (fugas del holdout, conteo de pruebas y calibración)

Un subagente revisó el código de la fase. Las fórmulas cuadran con sus artículos: PSR, SR*,
Šidák, el p del azar, CSCV y Welch. Se corrigió, con su prueba, lo siguiente:

1. **El Deflated Sharpe no contaba la N** si la familia no tenía matrices de retornos (las
   pruebas hechas a mano). Ahora V[SR] lleva el suelo de la varianza nula, 1 / (T − 1).
2. **La familia se reiniciaba** al renombrar el grafo o cambiar un parámetro fijo. Ahora es
   la estructura del grafo, sin el `id` ni el valor de ningún parámetro (ADR-0027).
3. **El holdout se abría una vez por timeframe.** Ahora es una vez por estrategia y activo,
   y la familia queda vetada en el activo si una estrategia suspende (ADR-0027).
4. **Una prueba repetida como selección seguía sin contar** si antes se había registrado
   como robustez. Ahora pasa a contar.
5. **El lote dependía del orden de los procesos**, porque las parejas de una familia
   comparten la N. Ahora cada familia va en serie y en orden.
6. **El Auto-Pro contaba los días con barras sobre todo el dataset**, con el holdout. Ahora
   cuenta solo antes del corte.
7. **Dos diseños del Vision Lab** con otro bloque daban la misma prueba. Ahora toda la
   configuración entra en la identidad de cada prueba.
8. **La calibración de la CI no llegaba a la capa 8.** Ahora hay una prueba que la mide sola,
   y el PBO del sobreajuste forzado se comprueba aparte.
9. **Veredicto:**
   - sin multiactivo, el techo es Moderado;
   - el examen rechaza una validación hecha con la configuración reducida (ADR-0027).

Al corregir el punto 2 apareció otro fallo, también corregido: las optimizaciones se
guardaban por familia, y dos hermanas se pisaban la matriz de retornos. Ahora van por
estrategia.

**Documentado, no corregido:**
- Los gemelos del azar entran a mercado, aunque la estrategia use órdenes stop o límite.
- El PBO elige por el mejor Sharpe dentro de muestra, como el artículo, no por la meseta.
- La N efectiva se agrupa dentro de cada matriz y no entre matrices. Sale alta: la
  corrección es conservadora.

### Pendiente para después de la fase

- **Calibración local.** Las 500 estrategias al azar sobre los mercados reales
  (`FORJA_CALIBRACION=completa`) y la curva de 25 series de la ventaja plantada. Tardan
  horas.
- **Agrupar la N efectiva entre matrices**, sobre los días comunes. **Hecho el 2026-11-09**
  (`agrupar_entre_matrices`, con al menos 60 días comunes).
- **Descarga masiva.** La prioridad 2 y siguientes; está parada en AUDCAD.
- **PR 2 de Tiramihub/forja**, de la sesión aparte. Es una prueba de regresión de la regla
  G10 para «ambos» en las órdenes a mercado, que ya funcionaba.
