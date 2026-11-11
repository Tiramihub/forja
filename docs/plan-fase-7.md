# Plan de la fase 7: avanzado y operación

**Estado:** aprobado (2026-11-11), con todas las propuestas.

## Qué queda hecho al cerrar la fase

Son los criterios de §15 (spec v1.2), con los ADR 0019, 0020, 0035, 0041 y 0045:

1. **GenomeLab** con penalización de complejidad: un algoritmo genético que muta la estructura
   (un indicador, un filtro, una salida) y los parámetros de una estrategia base. La aptitud se
   mide solo dentro de muestra, cada individuo cuenta en el registro de pruebas y los ganadores
   pasan por la suite y el holdout (§12, ADR-0020).
2. **Diseñador multi-régimen** (Auto-Pro): una sub-estrategia por estado del clasificador y el
   `ia.smart_router` que activa la de su régimen, validado como un todo. Y el **clasificador HMM**
   (v2 de §10), en modo filtrado.
3. **Importador de EAs simples**: la vuelta completa de los EA de Forja, los patrones comunes de
   indicadores, condiciones y órdenes, y para el resto, el Copilot propone el grafo y la paridad
   confirma la equivalencia (§11).
4. **Replay**: las velas una a una con los indicadores, órdenes manuales y sus métricas con el
   mismo motor (§12).
5. **Paper trading**, **monitor de deriva**, **alertas** e **interruptor** (§12, ADR-0019).
6. **Despliegue** con Docker Compose y **workers remotos** (§3, ADR-0035).

**Lo que no entra:** nada que aprenda o reoptimice con dinero real (ADR-0017 y ADR-0018), ninguna
función para ocultar a una prop firm que se opera la misma estrategia (ADR-0020), y ninguna
ejecución en brókers fuera de MetaTrader (§16).

## Lo que ya hay y se reutiliza

- **El optimizador** (`core/optimize/`): rejilla, Sobol, el genético por parámetros
  (`metodos.genetica`, con torneo), Auto-Pro, mesetas y el Top diverso. GenomeLab añade la
  mutación de la **estructura** encima.
- **El registro de pruebas, la N por familia, el Deflated Sharpe y el holdout por activo**: cada
  individuo de GenomeLab y cada combinación del diseñador cuenta, como cualquier prueba.
- **El clasificador de 7 estados** (`core/regime/`), con su paridad en el EA, y el
  `ia.smart_router`, que ya da en cada barra la señal de su régimen (ADR-0045). Lo que falta es
  quien elija qué sub-estrategia va en cada estado.
- **La biblioteca de plantillas y la huella** (estilo y régimen compatible): son la cantera del
  diseñador multi-régimen.
- **El grafo dentro del EA**: cada `.mq5` de Forja lleva su grafo entre `forja-grafo-inicio` y
  `forja-grafo-fin`, y `core/mql/generador.py` ya lo sabe leer. La vuelta completa del importador
  está casi hecha.
- **El Copilot** (Claude Code, ADR-0049): lee código MQL y propone grafos con operaciones
  validadas.
- **El watchdog, el kill switch y el supervisor** (fase 6): el EA en la demo de MT5 ya vuelca sus
  operaciones y `forja vigilar` las compara con el motor. El monitor de deriva y el semáforo se
  apoyan en esto.
- **Los klines públicos de Binance** (`core/data/importar/binance.py`): la fuente del paper
  trading de cripto, sin cuenta ni clave.
- **La cola de trabajos local** (ADR-0035): SQLite y procesos, con la interfaz pensada para
  cambiar de implementación sin tocar a quien la usa.
- `core/genome/` existe, vacío, desde la fase 0.

## 1. GenomeLab (`core/genome/`)

- **Genoma = el grafo.** Las mutaciones son operaciones sobre él, las mismas del Copilot
  (`copiloto/operaciones.py`, que no dependen de la IA y bajan a `core/graph/` para que `core/` no
  dependa de `copiloto/`):
  - cambiar un indicador por otro de su misma familia (EMA ↔ SMA ↔ DEMA…), con sus entradas;
  - añadir o quitar un filtro (horario, régimen, volatilidad, tendencia mayor);
  - cambiar una salida (stop fijo ↔ ATR ↔ porcentaje; objetivo en R ↔ trailing ↔ tiempo);
  - mover parámetros dentro de su rango, como el genético actual.
  Cada hijo pasa el validador antes de evaluarse: un grafo que no valida no ocupa sitio.
- **Cruce:** se intercambian subárboles compatibles (por ejemplo, la salida entera de una orden).
- **Aptitud:** la del optimizador (sobre el tramo de entrenamiento) menos una **penalización por
  complejidad**: λ por cada nodo por encima de los de la base y por cada parámetro optimizable.
  λ por defecto 0,02 del objetivo por nodo, configurable.
- **Presupuesto:** población 40, 15 generaciones (600 individuos como mucho), semilla registrada.
  Cada individuo cuenta en el registro, en la familia de su estructura; la N de la base sube con
  cada uno (ADR-0015). El informe dice cuántos se probaron y cómo endurece eso el Deflated Sharpe.
- **Salida:** las 5 mejores estructuras distintas (Top diverso), cada una con su diferencia frente a
  la base. Para darlas por buenas pasan por la suite completa; el holdout, como siempre, una vez.
- **Variantes α/β/γ** (ADR-0020): son familias de investigación, nada más.
- `forja genoma <grafo> --data ... --tf ...`, trabajo de la cola y una pantalla con el árbol de
  generaciones y la diferencia de cada ganador en el lienzo.

## 2. Diseñador multi-régimen y HMM (`core/regime/`, `core/optimize/`)

- **Diseñador (Auto-Pro multi-régimen):**
  - Cantera: las plantillas de la biblioteca compatibles con cada estado (por su huella) y las
    estrategias del proyecto que elija Adrián.
  - Para cada estado se evalúa cada candidata **solo en las barras de ese estado** del tramo de
    entrenamiento y se quedan las 2 mejores (o ninguna: en ese estado no se opera).
  - Se monta el grafo con el `ia.smart_router` y se optimiza la combinación como un todo, con los
    cambios de régimen dentro (una operación abierta en un estado se gestiona con sus salidas
    aunque el régimen cambie).
  - Todo lo evaluado cuenta en el registro. Sale una estrategia normal: suite, paridad y holdout.
- **Clasificador HMM:**
  - Gaussiano sobre retornos y volatilidad (v2 de §10), con 3 a 5 estados, reentrenado en
    **ventana creciente** cada N barras y usado con el algoritmo **forward** (filtrado), nunca
    suavizado. Prueba de lookahead como cualquier nodo.
  - Implementación propia en NumPy (forward y Baum-Welch, unas 150 líneas) para que sea
    determinista y exportable, con `hmmlearn` solo como oráculo en las pruebas (pregunta 3).
  - Nodo `filtro.regimen_hmm`. En el EA, como los modelos de IA: los parámetros congelados en el
    grafo hasta el corte (ADR-0043) y solo el filtrado en MQL, con paridad real.

## 3. Importador de EAs (`core/mql/importar.py`)

- **Vuelta completa:** un `.mq5`/`.mq4` de Forja → su grafo (ya se lee) y se comprueba que el
  `hash_logica` coincide. Si alguien lo editó a mano, se avisa.
- **EAs simples:** un analizador de patrones para lo común: `iMA`, `iRSI`, `iMACD`, `iBands`,
  `iATR`, `iStochastic`, `iADX`, `iCCI`; comparaciones y cruces entre sus buffers; `OrderSend` /
  `CTrade.Buy/Sell` con SL y TP en puntos o en precio; filtros de hora. No es un compilador: lee
  esos patrones y nada más.
- **Lo que no entiende** se reporta con su línea exacta, y se le puede pasar al Copilot: Claude
  Code lee el código y propone un grafo con las operaciones de siempre. La equivalencia **no** se
  da por leer el código: se confirma por paridad en el tester de MT5 entre el EA original y el
  generado (§11).
- `forja importar-ea <fichero>` y en el lienzo «Abrir un EA».

## 4. Replay (`web/`, `core/engine/`)

- Una pantalla con el gráfico de velas (Lightweight Charts, como los resultados) que avanza barra a
  barra (paso, play a varias velocidades, saltar a una fecha), con los indicadores del grafo que se
  elijan.
- Órdenes manuales: comprar, vender, cerrar, con stop y objetivo opcionales, siempre al precio de
  apertura de la barra siguiente (sin lookahead) y con los costes del activo.
- Las operaciones manuales se guardan como una sesión y sus métricas salen del **mismo motor**
  (las mismas fichas de costes y las mismas métricas que un backtest).
- **Solo datos anteriores al corte del holdout** (ADR-0037): el replay nunca enseña el holdout.

## 5. Paper trading, deriva, alertas e interruptor (`core/vivo/`, `workers/`)

- **Paper trading propio:** un proceso que, al cerrar cada barra, añade la barra nueva y corre el
  motor sobre una ventana reciente con el estado de la cuenta en papel (posiciones abiertas,
  equity). Mismo motor y mismos costes que el backtest: lo que ve el papel es lo que vería el
  backtest en esas barras.
  - **Cripto:** klines en vivo de la API pública de Binance (sin cuenta).
  - **Resto de activos:** el EA en la demo de MT5 con su volcado (lo que ya hace el watchdog).
  Los dos reportan al mismo panel.
- **Monitor de deriva:** el rendimiento real frente al abanico de Monte Carlo de la validación;
  alerta al salir de la banda del 5 % al 95 %.
- **Semáforo** por estrategia contra su línea base: verde, no se toca; amarillo, a medio tamaño;
  rojo, a papel. Lo decide Adrián: Forja propone el color y no cambia nada en una cuenta.
- **Interruptor:** manual (para el papel y deja una orden de parar al EA por variable global, como
  `ForjaKsReactivar`) y automático por las reglas del Guardian y el kill switch, que ya están en
  el EA.
- **Alertas** (pregunta 2): en el panel siempre; por fuera, Telegram o una notificación de
  Windows.

## 6. Despliegue y workers remotos

- **Docker Compose** con la API, la web compilada y los workers, para levantar Forja igual en el
  PC y en un servidor.
- **Workers remotos:** la cola de trabajos gana una implementación con Redis para que un servidor
  Linux tome los trabajos largos (optimizaciones, GenomeLab, paper trading). MT5 y la paridad siguen
  en el PC (ADR-0009). La interfaz de la cola no cambia (ADR-0035).
- **Dónde** (pregunta 1): el plan de §3 era Oracle Cloud. Su capa gratuita (Always Free, ARM)
  basta, pero la cuenta la tiene que crear Adrián.

## 7. Pruebas

- **GenomeLab:** cada mutación da un grafo válido o se descarta; determinismo con semilla; la N del
  registro sube con cada individuo; la penalización frena el crecimiento sobre una estrategia
  sintética de ventaja conocida (gana la estructura simple que la captura).
- **Diseñador multi-régimen:** sobre una serie sintética con dos regímenes y una ventaja distinta en
  cada uno, encuentra la sub-estrategia de cada régimen. Prueba de lookahead del router con el
  régimen cambiando.
- **HMM:** golden contra `hmmlearn` (forward y Baum-Welch), prueba de lookahead (el filtrado de la
  barra t no cambia con los datos de después) y paridad real del nodo.
- **Importador:** la vuelta completa de las 42 referencias (grafo y hash iguales); EAs simples
  escritos a mano con su grafo esperado; lo que no entiende sale con su línea.
- **Replay:** las métricas de una sesión manual coinciden con un backtest que hace las mismas
  operaciones; nunca llega una barra del holdout.
- **Paper trading:** sobre barras grabadas, el papel barra a barra da lo mismo que el backtest de
  esas barras; el monitor de deriva con un abanico conocido. Las pruebas en vivo (Binance) llevan la
  marca `red`, como las descargas.
- **Despliegue:** la imagen arranca y responde `/api/estado`; el worker remoto, con un Redis de
  prueba (marca aparte).
- **API y web**, con Vitest y Playwright, como siempre.

## Orden de trabajo (propuesta: partir la fase, pregunta 4)

**7a, todo en el PC y sin cuentas nuevas:**
1. HMM y su nodo, con paridad.
2. GenomeLab.
3. Diseñador multi-régimen.
4. Importador de EAs.
5. Replay.
6. Cierre de la 7a con revisión.

**7b, operación:**
7. Paper trading (cripto en vivo y el EA de la demo) y el panel.
8. Monitor de deriva, semáforo, interruptor y alertas.
9. Docker Compose y workers remotos.
10. Cierre de la 7b y de Forja v1, con revisión.

La 7a no depende de ninguna de las preguntas 1 y 2: puede empezar en cuanto apruebes el plan.

## Preguntas antes de escribir código

1. **El servidor para los workers remotos y el paper trading 24 h.**
   - **Propuesta.** Hacerlo todo para que funcione **en el PC** primero (el paper trading como un
     trabajo más de la cola, mientras Forja esté abierta) y dejar el Docker Compose y el worker con
     Redis listos para un servidor. Si quieres el servidor, Oracle Cloud Always Free (gratis; la
     cuenta la creas tú, yo no puedo crear cuentas), y lo desplegamos al final de la 7b.
   - **Alternativa.** Sin servidor: el Docker Compose se queda solo para el PC.
2. **Las alertas.**
   - **Propuesta.** En el panel siempre y una **notificación de Windows** (gratis, sin cuentas).
     **Telegram** como opción: creas un bot con BotFather y pones su token en una variable de
     entorno; Forja nunca lo pide ni lo guarda.
   - **Alternativa.** Correo por SMTP (necesita una contraseña de aplicación de tu correo).
3. **El HMM.**
   - **Propuesta.** Implementación propia en NumPy, determinista y fácil de llevar a MQL, con
     `hmmlearn` (se instala bien en Python 3.14) solo para las pruebas.
   - **Alternativa.** Usar `hmmlearn` también en el motor: menos código, pero el EA necesitaría
     igualmente su propio filtrado y habría que asegurar que dan lo mismo.
4. **Partir la fase.**
   - **Propuesta.** **7a** (HMM, GenomeLab, multi-régimen, importador y replay, todo en el PC) y
     **7b** (paper trading, deriva, alertas, despliegue), cada una con su cierre.
5. **El presupuesto de GenomeLab.**
   - **Propuesta.** Población 40 y 15 generaciones (600 individuos como mucho), λ = 0,02 por nodo,
     todo configurable. Cada individuo endurece el Deflated Sharpe de los ganadores, así que más
     no siempre es mejor.
6. **El semáforo de la deriva.**
   - **Propuesta.** Forja **propone** el color (verde, amarillo, rojo) y avisa; el cambio de tamaño
     o el paso a papel lo haces tú. El interruptor automático solo es el del Guardian y el kill
     switch, que ya están en el EA.
   - **Alternativa.** Que el amarillo reduzca el tamaño solo, por variable global en el EA.
7. **Modelos y sesiones.** Como en las fases anteriores: el núcleo y la API en la sesión principal,
   las pantallas aparte si lo prefieres, y la revisión de cada cierre.

## Respuestas aprobadas (2026-11-11)

Adrián aprobó el plan con **todas las propuestas**: todo funciona primero en el PC y el Docker
Compose y el worker con Redis quedan listos para un servidor (Oracle Always Free si lo quiere, con
la cuenta creada por él); alertas en el panel y por notificación de Windows, con Telegram como
opción; HMM propio en NumPy con `hmmlearn` solo en las pruebas; la fase partida en 7a y 7b;
GenomeLab con población 40, 15 generaciones y λ = 0,02; el semáforo solo propone; y las sesiones y
la revisión como en las fases anteriores.

## Avance

- **HMM** (7a, paso 1; ADR-0050): `core/regime/hmm.py` y el nodo `filtro.regimen_hmm`, propio
  y con memoria finita en el filtrado (motor y EA dan lo mismo empiecen donde empiecen).
  `hmmlearn` no tiene paquete para Python 3.14 en Windows: el oráculo de las pruebas es una
  implementación directa en logaritmos. Prueba de lookahead en ventana creciente y congelado,
  plantilla MQL compartida, familia `regimen_hmm` y referencia 43, congeladas con XAUUSD H1 hasta
  el corte (124.762 barras).
  Golden en MT5 sin divergencias y paridad real de la referencia 43, a la primera.
- **GenomeLab** (7a, paso 2; ADR-0051): `core/genome` con las mutaciones (media, salida, añadir o
  quitar un filtro de régimen, horario o tendencia mayor, y parámetros), el cruce, la aptitud con
  λ por nodo de más, élite y torneo, todo con semilla. Las operaciones del grafo bajaron a
  `core/graph/operaciones.py` (el Copilot y GenomeLab las comparten). `forja genoma`, trabajo de
  la cola y pantalla con la evolución y los ganadores con sus cambios frente a la base. Cada
  individuo cuenta en la familia de la base y cada ganador la hereda (tabla `familia_madre`).
  Unos 0,12 s por individuo en 10 años de H1: la configuración por defecto, en torno a un minuto.
- **Diseñador multi-régimen** (7a, paso 3): `core/optimize/multiregimen.py`. Cada candidata corre
  una vez en el entrenamiento; sus operaciones se reparten por el régimen en que se decidieron y se
  puntúan por estado y dirección con el SQN en R (mínimo 15 operaciones). Del subgrafo de la señal
  de las elegidas (renombrado) sale un grafo con un `ia.smart_router` por dirección y la gestión
  común (stop por ATR, objetivo en R, riesgo en %); la combinación se elige como un todo, estado a
  estado (la segunda o ninguna), con los cambios de régimen dentro. La cantera: la biblioteca (las
  plantillas con órdenes a mercado, sin IA ni Guardian), la estrategia del lienzo y las que se le
  den. Registro como en ADR-0051: las candidatas en su familia, las combinaciones en la de la
  búsqueda y la elegida enlazada a ella. `forja multiregimen`, trabajo y pantalla. El grafo
  elegido se exporta a MQL5 y MQL4 como cualquier otro.
- **Importador de EAs** (7a, paso 4): `core/mql/importar.py`. La vuelta completa de los EA de Forja
  comprueba el `hash_logica` de la cabecera (avisa si se editó a mano); las 43 referencias vuelven
  con su mismo hash. Los EAs simples se leen por patrones (iMA, iRSI, iMACD, iBands, iATR,
  iStochastic, iADX, iCCI; cruces y comparaciones con la última barra cerrada; CTrade u
  OrderSend con lote, stop y objetivo en puntos; `input`/`extern`). Lo que no entiende sale con
  su línea; si no sale nada, el Copilot propone el grafo (`/api/copiloto/importar-ea`). En el
  lienzo, «Abrir» acepta `.mq5` y `.mq4`. `forja importar-ea --comparar` pasa el original y el
  generado por el tester de MT5 y compara sus netos (el compilador admite EAs ajenos: UTF-16 y
  advertencias). Probado: un EA de muestra que entra en cada tick sale «no equivalente» (−9.878
  frente a −301); con barra nueva y una posición, −331 frente a −301, por el `PositionsTotal()`
  del original, que no deja abrir una venta con una compra abierta: justo lo que la comprobación
  tiene que destapar.
- **Replay** (7a, paso 5): `/replay` con las velas una a una (paso, +10, play de 1 a 25 velas/s,
  saltar a una fecha, siempre hacia delante), las líneas del grafo elegido (sobre las velas las
  que andan cerca del precio; las demás, en un panel aparte) y órdenes manuales (comprar, vender,
  cerrar todo; lote, stop y objetivo en puntos). Las órdenes no tienen simulación propia: se
  traducen a un plan del motor (`core/engine/replay.py`, una fila por orden) y pasan por
  `ejecutar_plan`, la mitad de `ejecutar` que ya no compila. Probado: las operaciones de un
  backtest metidas a mano dan las mismas operaciones, la misma curva y las mismas métricas. Las
  velas y la sesión salen del almacén hasta el corte del holdout (`core/flujos/replay.py`); pedir
  más allá se queda en el corte y empezar en el holdout es un error. Una sesión no es la prueba de
  una estrategia (no la decide ningún grafo), así que no va al registro de pruebas, como la vista
  previa (ADR-0036); se guarda en `replay/<id>.json`.

- **Paper trading** (7b, paso 7; ADR-0052): `core/vivo/papel.py` corre el motor sobre la ventana
  con su calentamiento y opera desde el inicio del papel: es el backtest de esas barras (probado
  barra a barra sobre barras grabadas: mismas operaciones y mismo balance). Cripto con la API
  pública de datos de Binance, sin cuenta (`core/vivo/binance.py`; probado en vivo con BTCUSDT).
  `forja papel`, tarea de la cola y `/api/vivo/sesiones`. El resto de activos, el EA en la demo
  con el watchdog, al mismo panel.
- **Deriva, semáforo, interruptor y alertas** (7b, paso 8): la curva real contra el abanico de
  Monte Carlo de la validación (`core/vivo/deriva.py`); el semáforo solo propone. Interruptor del
  papel (fichero `parar`) y del EA (fichero `parar_<id>.txt` en la carpeta común de MT5: el EA lo
  mira fuera del tester; las 43 referencias compilan sin avisos). `forja vigilar --validacion`.
  Alertas al panel, a Windows y, si se configura, a Telegram. Panel `/operacion`.
- **Despliegue** (7b, paso 9): `workers/cola_redis.py` (Redis sin RQ, misma interfaz; MT5 en la
  cola local), `forja worker`, `Dockerfile` y `docker-compose.yml`. Sin Docker en el PC: la imagen
  no se ha construido aquí (prueba con la marca `docker`); la cola se prueba con un Redis en
  memoria.

## Cierre de la 7a (2026-11-11)

| Criterio | Dónde |
|---|---|
| 1. HMM propio con su nodo, golden y paridad real | `core/regime/hmm.py`, `filtro.regimen_hmm` (ref. 43, ADR-0050) |
| 2. GenomeLab con penalización de complejidad y la N en la familia de la base | `core/genome`, `forja genoma` (ADR-0051) |
| 3. Diseñador multi-régimen con la N de todo lo probado | `core/optimize/multiregimen.py`, `forja multiregimen` |
| 4. Importador: vuelta completa, patrones y Copilot; equivalencia en el tester | `core/mql/importar.py`, `forja importar-ea` |
| 5. Replay con el mismo motor y sin holdout | `core/engine/replay.py`, `/replay` |

Revisión del cierre: 10 hallazgos, los 10 corregidos con su prueba. Los más serios: la N del
multi-régimen no llegaba a las candidatas de otro timeframe (el hash de familia lleva el
timeframe); una candidata que no compilaba paraba la búsqueda; el importador no entendía el
`if(...) orden;` de una línea; y un replay rebobinado dejaba entrar órdenes ya decididas más
adelante. Además, las candidatas se puntúan ahora con la gestión común del grafo final (se elige
por lo que luego se opera), el descenso puede volver a la primera opción, el importador avisa si un
array de `CopyBuffer` no va como serie y las sesiones de replay guardan su estrategia.

## Cierre de la 7b (2026-11-11)

| Criterio | Dónde |
|---|---|
| 1. Paper trading con el mismo motor (cripto en vivo; el resto, el EA de la demo) | `core/vivo`, `forja papel`, `/operacion` |
| 2. Monitor de deriva contra el abanico y semáforo que solo propone | `core/vivo/deriva.py`, `forja vigilar --validacion` |
| 3. Interruptor manual (papel y EA) y automático (Guardian y kill switch) | `core/vivo/interruptor.py`, plantillas del EA |
| 4. Alertas: panel, Windows y Telegram opcional | `core/vivo/alertas.py` |
| 5. Docker Compose y workers remotos con Redis | `Dockerfile`, `docker-compose.yml`, `forja worker` (ADR-0052) |

Revisión del cierre: 7 hallazgos, los 7 corregidos. Los más serios: la deriva comparaba dinero con
capitales distintos (ahora en % del capital si no coinciden); un papel cuyo proceso murió se veía
vivo (ahora sale «sin actualizar» y se puede reanudar); un trabajo de Redis con el worker muerto
quedaba corriendo para siempre (ahora hay latido); y las rutas del almacén viajaban absolutas a
workers de otra máquina (ahora relativas). Además, la alerta del watchdog solo salta al empezar,
la lista del panel lee un resumen ligero y una versión que ya no valida da 422.

Pendiente de Adrián: la cuenta de Oracle (Always Free) para el servidor, Docker si quiere la
imagen en el PC y, si quiere Telegram, las variables `FORJA_TELEGRAM_TOKEN` y `FORJA_TELEGRAM_CHAT`.

Resultados sobre datos pasados.
