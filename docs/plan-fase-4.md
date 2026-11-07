# Plan de la Fase 4: interfaz principal

Fecha: 2026-11-05. Estado: **aprobado** (respuestas al final).

Como pide §17: primero este plan, luego las pruebas y luego el código. La regla de la fase, de
§17: la interfaz reutiliza el núcleo sin duplicar lógica en la API ni en la web. Todo lo que se
calcula se calcula en `core/`; la API lo sirve y la web lo dibuja.

## Qué queda hecho al cerrar la fase

Son los criterios de §15 (spec v1.2) y los que añaden los ADR 0019 y 0021:

1. **API FastAPI** con trabajos en cola y progreso en vivo.
2. **Lienzo** con validación en vivo y vista previa de señales.
3. **Pantallas** de datos, backtest, optimización, validación y exportación.
4. **Biblioteca de plantillas** y asistente de inicio.
5. **Versiones de estrategia** con diferencias visuales.
6. **Sistema de diseño** en la línea de StratOS (ADR-0021).
7. **Barra de salud, riesgo, régimen y estilo**; Flow Heatmap y diagnóstico de estrategia.
8. **Blueprint** guiado y avanzado; biblioteca con huella del bot.

Además, de §14: las pruebas de interfaz con Playwright («crear, probar, validar y exportar sin
errores»), ESLint, TypeScript estricto y Vitest en la CI.

**Lo que no entra:**
- **El régimen real,** que llega con el clasificador de 7 estados de la fase 5. La barra superior
  tiene su hueco desde ahora (pregunta 6).
- **El estudio de indicadores, el Quant Lab y el análisis cuantitativo de mercado** (fase 5).
- **El Copilot, la auditoría con IA y el Bot Legendario** (fase 6). El contraste con StratOS ponía
  el Bot Legendario en la fase 4, pero necesita el proveedor de IA, que el ADR-0010 deja para la
  fase 6. §15 ya lo tiene allí.
- **Portafolio, prop firm y Correlation Lab** (fase 6), y **monitor en vivo** (fase 7).
- **Los workers remotos con Redis** (fase 7, pregunta 2).

## Lo que ya hay y se reutiliza

- **Todos los flujos ya existen en `core/flujos/`,** y el CLI es una capa fina sobre ellos:
  `backtest`, `optimizar`, `autopro`, `validar`, `lote`, `examen`, `estres`, `exportar`,
  `paridad` y `datos`. La API llama a esas mismas funciones. Ninguna regla de negocio se repite.
- **El catálogo y la validación del grafo.** El catálogo tiene 63 tipos de nodo, con sus
  esquemas, en `core/graph/catalogo.py`. Las reglas G01-G12 de `core/graph/validar.py` ya dan cada
  error con su nodo y su motivo: son la validación en vivo del lienzo.
- **El registro de pruebas y el holdout** (`core/trials/`). La interfaz no los toca por su cuenta:
  todo lo que suma a la N o abre el holdout pasa por los flujos de siempre.
- **Los resultados.** Cada flujo deja en `data_store/resultados/<clave>/` sus Parquet, su
  `metricas.json` o `informe.json` y su manifiesto. Las pantallas leen esos mismos ficheros. Los
  reportes HTML se quedan como lo que se exporta y se comparte.
- **Node 24 y npm** ya están en el PC.

## 1. Arquitectura

```
web/ (React)  ──HTTP + SSE──>  api/ (FastAPI, 127.0.0.1)  ──>  core/ (sin web)
                                    │
                                    └──>  workers/ (cola local: procesos)
```

- **`core/` no cambia de dependencias.** Lo único que se le añade es lo que la interfaz necesita
  calcular y aún no existe: el progreso de los flujos, la vista previa, el Flow Heatmap, la salud y
  el estilo del grafo, la huella del bot, los proyectos y versiones, y el Blueprint. Cada pieza va
  con sus pruebas, como el resto del núcleo.
- **Progreso.** Los flujos largos aceptan un `progreso: Callable[[Avance], None] | None`. El CLI le
  pasa uno que imprime; la API, uno que publica el avance del trabajo. Sin él, todo funciona como
  hoy.
- **Seguridad (§14).** La API escucha solo en `127.0.0.1`. No sirve ni guarda credenciales, y la
  cuenta de MT5 sigue en el terminal.

## 2. API (`api/`)

- **FastAPI y Pydantic v2,** con los mismos modelos del núcleo (`Grafo`, `Config`,
  `ConfigValidacion`…). El esquema OpenAPI genera los tipos de TypeScript de la web: los tipos no
  se escriben dos veces.
- **Lecturas al momento:**
  - catálogo de nodos, con categorías y esquemas;
  - validación de un grafo (G01-G12), en cada cambio del lienzo;
  - datos: catálogo del almacén, calidad, ficha y costes de cada símbolo;
  - vista previa de señales y Flow Heatmap (§5);
  - proyectos, estrategias, versiones y la diferencia entre dos versiones (§4);
  - resultados ya hechos y su manifiesto.
- **Trabajos** (`POST /trabajos`): backtest, optimización, Auto-Pro, validación, lote, estrés,
  exportación, paridad y examen.
  - Cada trabajo tiene estado (en cola, corriendo, hecho, fallido, cancelado), avance y resultado.
  - El progreso llega en vivo por **SSE** (`GET /trabajos/{id}/eventos`).
  - Los trabajos se guardan en SQLite: si la API se reinicia, se sabe qué quedó a medias.
  - Se pueden cancelar.
- **Cola local** (`workers/`). Un `ProcessPoolExecutor`, que es el «modo local» del stack de §3.
  Los trabajos pesados ya reparten su propio paralelismo (`--procesos`), así que la cola corre uno
  pesado a la vez y deja los ligeros (un backtest) en paralelo.
- **Lanzar la aplicación:** `uv run forja web`, que arranca la API y sirve la web compilada en el
  mismo puerto. En desarrollo, Vite con su servidor propio.

## 3. Web (`web/`)

- **React, TypeScript estricto y Vite;** TanStack Query para los datos de la API; React Router.
- **Lienzo con React Flow** (`@xyflow/react`). **Velas con Lightweight Charts,** y **métricas
  con Apache ECharts** (el mismo que ya usan los reportes).
- **Calidad:** ESLint, Vitest para la lógica de la web y Playwright para los flujos completos.
  La CI añade un trabajo con Node.
- **Español** en toda la interfaz. Tema oscuro por defecto y claro opcional (§13).

### Sistema de diseño (ADR-0021)

Es lo primero que se hace, como dice el ADR.
- **Tokens de color y tipografía:**
  - fondo casi negro (≈ #1E1E1E) y paneles algo más claros (≈ #252526);
  - acento verde lima, con morado y azul secundarios;
  - Inter, con cifras tabulares monoespaciadas;
  - colores de los puertos por tipo, que comparten el lienzo y los cables.
- **Componentes propios:** tarjeta de nodo, puerto, cable, tarjeta de orden, panel, pestañas,
  tabla, anillo de métrica, insignia de veredicto, barra de progreso y aviso.
- **Sin la marca de StratOS:** ni su logo, ni su nombre, ni su marca de agua. Forja lleva su propio
  logotipo, sencillo.
- **Una página de muestra** (`/diseno`) con todos los componentes en los dos temas. Sirve de
  referencia, y Playwright saca de ella las capturas de regresión visual.

### Pantallas (§13)

| Pantalla | Contenido | Lee de |
|---|---|---|
| Proyectos | Estrategias, su estado de validación y su última actividad | Proyectos y registro |
| Datos | Catálogo, descargas, reporte de calidad, ficha y costes de cada símbolo | `core/data` |
| Lienzo | Constructor, vista previa, barra superior, Flow Heatmap y diagnóstico, historial de versiones | §5 y §6 |
| Backtest | Las pestañas del Runner: Resumen, Curva de equity, Regímenes, Operaciones, Análisis, Riesgo y Montecarlo. Velas con las operaciones encima | `resultados/` |
| Optimización y Auto-Pro | Progreso, mapa de calor, superficie, meseta, exclusiones, Top 5 y verificar reproducibilidad | `resultados/` |
| Validación | Anillos, embudo, cementerio del sobreajuste, sensibilidad, Monte Carlo, supervivencia por activo, regímenes, veredicto y su explicación. La validación en lote, con su mapa de supervivencia | `informe.json` |
| Estrés (Vision Lab) | Caminos simulados y su banda, marcado siempre como estrés y nunca como validación (ADR-0016) | `resultados/` |
| Exportar | Código `.mq5`/`.mq4`, compilado, registro de compilación y paridad | `core/mql` |
| Ajustes | Ruta de MT5, costes por defecto y tema | Configuración |

En cada pantalla:
- se ve a qué versión exacta de la estrategia y a qué dataset corresponde lo que se ve (§13);
- se ve cuántas pruebas lleva registradas la estrategia (principio 9);
- un backtest sin costes se marca en rojo (principio 6);
- y aparece el aviso de que nada de esto promete rentabilidad.

En cada resultado, además (§13):
- un botón para **volver a ejecutarlo** desde su manifiesto, con `Manifiesto.argumentos()`, que ya
  existe. La repetición exacta no suma a la N (ADR-0015);
- **el reporte HTML y su PDF.** El PDF sale del mismo HTML, con una hoja de estilos de impresión.

## 4. Proyectos y versiones (`core/proyectos/`)

- **Jerarquía de §13:** proyecto → estrategia → versión.
- **Cada guardado crea una versión inmutable** con su hash (`hash_completo` del grafo), su fecha
  y su comentario. Guardar el mismo grafo dos veces no crea otra versión.
- **Cada resultado queda ligado** a la versión y al dataset exactos. El manifiesto ya lleva los
  dos hashes, así que el enlace sale de ahí y no se guarda dos veces.
- **Diferencia entre dos versiones:** nodos añadidos, quitados y cambiados, conexiones y
  parámetros, en el núcleo. El lienzo la dibuja en colores sobre el grafo, y las versiones viejas
  se abren en solo lectura.
- **Exportar e importar un proyecto como ZIP:** los grafos, los manifiestos y, si se pide, los
  resultados.
- **Dónde:** en `data_store/proyectos.sqlite`, aparte del registro de pruebas. El registro sigue
  siendo la única fuente de la N.
- **Copia de seguridad** automática de las dos bases al arrancar, con las 10 últimas.

## 5. Lienzo

- **Edita el grafo JSON y nada más** (§6). Lo que se guarda es el mismo grafo que lee el CLI.
- **Paleta lateral:**
  - flujos base (las plantillas) y flujos del proyecto (sus estrategias);
  - un buscador de nodos;
  - las categorías del catálogo.
- **Nodos y cables.** Los nodos son tarjetas con icono, botón de información y de borrar, y
  puertos de colores. No se puede soltar una conexión inválida, porque los tipos son los de
  `core/graph/tipos.py`.
- **Panel de propiedades:** el valor, el rango de optimización y la descripción de cada
  parámetro, sacados del esquema del catálogo.
- **Tarjeta de orden:** stop, objetivo, lote, máximo de posiciones, número mágico, spread máximo y
  margen. Marca si cada valor llega **por cable** o es **parámetro del nodo**.
- **Validación en vivo:** cada cambio pasa por G01-G12 en la API, y los errores se marcan en rojo
  sobre su nodo, con el motivo.
- **Edición:** deshacer y rehacer ilimitados; copiar y pegar; notas sobre el lienzo;
  autodisposición (`elkjs`); atajos de teclado.
- **Un clic para:** backtest rápido, optimizar, validar y exportar. Cada uno lanza el trabajo de
  siempre, y cuenta en el registro como si se hiciera desde el CLI.
- **Macro-nodos** (agrupar). Solo en el lienzo: el grafo que se guarda queda plano, para que el
  motor y el generador no cambien (pregunta 9).

### Vista previa de señales

- Las señales del grafo se dibujan sobre velas reales mientras se edita, con los datos en caché.
- **Solo muestra señales, nunca resultados:** ni operaciones cerradas, ni beneficio, ni ninguna
  métrica. Por eso no se registra como prueba (pregunta 4). Para ver resultados está el backtest,
  que sí se registra.
- **Nunca enseña el holdout** (pregunta 5). La ventana termina en el corte del activo. Ninguna
  pantalla dibuja barras posteriores al corte, salvo la del examen final.
- Usa `core/engine/compilar.py`, el mismo cálculo que el motor. La señal de la barra t se dibuja
  en su cierre, y la flecha de entrada en la apertura de t+1, como la ejecuta el motor: la vista
  previa tampoco mira al futuro.

### Barra superior

| Indicador | Qué mide | De dónde sale |
|---|---|---|
| Salud | % de comprobaciones que pasa el grafo: las reglas G01-G12 y las de la auditoría fija de §6 que no necesitan IA (sin stop, riesgo > 2 %, condiciones contradictorias, parámetros en el borde de su rango, demasiados nodos para las operaciones) | `core/graph` (nuevo: `salud.py`) |
| Riesgo | % del capital en riesgo por operación, por el máximo de posiciones a la vez | Los nodos de riesgo y de orden |
| Régimen | El régimen actual del activo | Hasta la fase 5: «sin clasificador» (pregunta 6) |
| Estilo | Scalping, intradía o swing, deducido del timeframe y de las salidas por tiempo; tras un backtest, de la duración mediana real | `core/graph` |

También lleva el estado de guardado, el conmutador MQL4/MQL5, el botón Compilar y el historial.

### Flow Heatmap y diagnóstico de estrategia

- **Para cada cable booleano,** en qué % de las barras anteriores al corte llega la señal
  encendida. Los cables se colorean de «fluye» a «bloqueado».
- **Diagnóstico:** para cada `y` del grafo, cuál de sus entradas es la que más veces apaga la
  señal, y cuántas entradas acaban llegando a cada orden.
- **No da resultados,** igual que la vista previa: cuenta señales, no operaciones ni beneficio.
- En el núcleo: `core/engine/flujo.py`, con las series que ya calcula `compilar.py`.

## 6. Biblioteca, asistente, Blueprint y huella

- **Plantillas base de §6:**
  - cruce de medias;
  - ruptura de Donchian, con `nivel.maximo_n` y `nivel.minimo_n`;
  - reversión con RSI y Bollinger;
  - tendencia con Supertrend: no hay nodo Supertrend, ver pregunta 7;
  - ruptura del rango de la sesión.

  Más las 20 estrategias de referencia de la paridad, que ya pasan por MT5.
- **Cada plantilla trae su reporte de validación** (§6), para que se vea lo frágil que es antes de
  usarla (pregunta 8).
- **Asistente de inicio:** se elige estilo, mercado y nivel de riesgo, y sale una plantilla
  configurada.
- **Blueprint guiado (6 pasos) y avanzado (9 pasos).**
  - Es un formulario que termina en un grafo, igual al que se haría en el lienzo.
  - Los pasos son: identidad, frontera operativa, largo y corto independientes, exclusiones en 4
    familias, salida por tiempo, tamaño y un test final.
  - La traducción del formulario al grafo vive en `core/blueprint/`, con pruebas.
  - **Solo usa nodos que ya existen.** Kelly y Ryan Jones no están en el catálogo (pregunta 10).
- **Huella del bot:**
  - su perfil (tendencia o reversión, por sus nodos), el Hurst del activo y la compatibilidad
    con el mercado y el timeframe;
  - la pantalla dice que la huella no es un backtest (ADR-0019);
  - la biblioteca se filtra por Hurst. Por régimen, desde la fase 5.
- **Hurst:** se calcula en `core/` con R/S sobre los retornos, con una prueba contra valores de
  referencia. No es un nodo del grafo, así que no necesita plantilla MQL.

## 7. Pruebas

- **Núcleo:** cada pieza nueva (progreso, vista previa, flujo, salud, estilo, proyectos, diferencias,
  Blueprint, Hurst y huella) llega con sus pruebas. Además:
  - una prueba de que la vista previa y el Flow Heatmap no leen ninguna barra posterior al corte;
  - una prueba de que no registran pruebas.
- **API:** pruebas con el cliente de FastAPI, sobre un almacén temporal:
  - cada lectura;
  - cada tipo de trabajo, con su progreso y su cancelación;
  - que un trabajo lanzado desde la API deja el mismo resultado, la misma prueba registrada y el
    mismo manifiesto que el mismo comando en el CLI. Esto es lo que garantiza que la API no
    duplica lógica.
- **Web:** Vitest para la lógica (deshacer, conversión entre el grafo y React Flow, formularios).
- **Flujos completos con Playwright** (§14): crear una estrategia en el lienzo, backtest,
  validación, exportación y paridad simulada, sin errores en la consola. Más las capturas de
  regresión de `/diseno`.
- **CI:** el trabajo de Python de siempre, más uno de Node (lint, tipos, Vitest, compilación) y
  uno de Playwright sobre la API con datos sintéticos. La paridad real con MT5 sigue siendo local.

## Orden de trabajo y commits

1. **Núcleo:** el progreso de los flujos, y los proyectos y versiones con su diferencia. Con las
   pruebas primero.
2. **API mínima:** catálogo, validación del grafo, proyectos y la cola de trabajos con SSE, con el
   backtest como primer trabajo. La prueba de igualdad con el CLI.
3. **Sistema de diseño** y la página `/diseno`.
4. **Lienzo:** edición, validación en vivo, guardado y versiones, autodisposición y tarjeta de
   orden.
5. **Vista previa, Flow Heatmap, diagnóstico** y la barra superior (salud, riesgo, estilo).
6. **Pantallas de resultados:** backtest (Runner), optimización y Auto-Pro, validación, estrés y
   exportación con paridad.
7. **Datos, proyectos y ajustes.**
8. **Biblioteca, asistente, Blueprint y huella.**
9. **Playwright de punta a punta** y el trabajo de la CI.
10. **Cierre:** los criterios uno por uno, y una revisión por un subagente centrada en tres cosas:
    que la API no duplique lógica, que ninguna pantalla deje ver el holdout y que todo lo que
    suma a la N siga pasando por el registro.

## Preguntas antes de escribir código

1. **Pantallas nativas o reportes incrustados.**
   - **Propuesta.** Pantallas nativas en React, que leen los mismos JSON y Parquet de
     `resultados/`. Es lo que da la experiencia de StratOS: pestañas, gráficos interactivos y
     velas con operaciones.
   - Los reportes HTML siguen como lo que se exporta.
   - **Alternativa.** Incrustar los reportes HTML que ya existen. Es más rápido, pero se queda
     lejos de StratOS.
2. **Cola de trabajos.**
   - §3 dice Redis con RQ, y `ProcessPoolExecutor` en modo local. RQ no funciona en Windows (usa
     `fork`).
   - **Propuesta.** En esta fase, solo el modo local: `ProcessPoolExecutor` con los trabajos en
     SQLite. Redis llega en la fase 7, con los workers remotos de Oracle. Lleva un ADR.
3. **Dónde se guardan proyectos y versiones.**
   - **Propuesta.** En `data_store/proyectos.sqlite`, aparte del registro de pruebas, que sigue
     solo.
4. **La vista previa y el Flow Heatmap no cuentan en la N.**
   - **Propuesta.** No cuentan, porque solo enseñan señales: ni operaciones, ni beneficio, ni
     métricas. Así puedes editar mirando las velas sin inflar la N.
   - Si un día enseñaran resultados, sería un backtest y contaría.
   - Lleva un ADR, porque concreta el ADR-0015.
5. **El holdout en las pantallas.**
   - **Propuesta.** Ninguna pantalla dibuja precios posteriores al corte del activo, salvo el
     resultado del examen. Mirar el gráfico del holdout ya es usarlo: es el sesgo que el holdout
     evita. La pantalla de datos sí cuenta las barras del holdout, pero no las dibuja.
   - Lleva un ADR, porque concreta el principio 2.
6. **Régimen en la barra superior antes de la fase 5.**
   - **Propuesta.** El hueco desde ahora, con «sin clasificador (fase 5)».
   - **Alternativa.** Un régimen provisional por ADX y ATR (el de 5 estados de la spec original),
     que en la fase 5 se cambia por el de 7. Duplica trabajo.
7. **La plantilla de Supertrend.**
   - No hay nodo Supertrend. Un nodo nuevo pide su golden en MT5, su prueba de lookahead y su
     plantilla MQL.
   - **Propuesta.** Añadir el nodo `indicador.supertrend` en esta fase, con todo lo que pide un
     nodo nuevo. Es corto, y la fase 5 lo usará para el Supertrend con triple filtro.
   - **Alternativa.** Usar el SAR para la plantilla de tendencia y dejar Supertrend para la fase 5.
8. **El reporte de validación de cada plantilla.**
   - §6 pide que cada plantilla traiga el suyo. Validarlas sobre tus datos reales suma pruebas a tu
     registro y te enseña esos activos antes de diseñar: es sesgo de selección.
   - **Propuesta.** Validarlas sobre series sintéticas (paseo aleatorio y una deriva), con un
     registro aparte, solo para enseñar lo frágiles que son. La pantalla lo dice.
   - **Alternativa.** Sobre datos reales, en tu registro, contando en la N.
9. **Macro-nodos.**
   - **Propuesta.** Solo en el lienzo, con el grafo guardado plano. El motor y el generador no se
     tocan.
   - **Alternativa.** Macro-nodos en el esquema del grafo (versión 1.2), que cambia el motor y el
     generador y pide su ADR.
10. **Kelly y Ryan Jones en el Blueprint.**
    - **Propuesta.** El Blueprint usa los tres nodos de riesgo que hay (lote fijo, % y dinero).
      Kelly y Ryan Jones, como nodos nuevos con su golden y su MQL, en la fase 5 o 6.
11. **El test final del Blueprint avanzado.**
    - En StratOS son 16 preguntas, y no he visto cuáles.
    - **Propuesta.** Las preguntas son las comprobaciones de salud de la barra superior, más las
      de la escalera del principio 10, en forma de lista de control.
12. **El examen desde la interfaz.**
    - **Propuesta.** El botón existe, pero antes enseña cuántas veces se ha abierto el holdout de
      ese activo y para qué estrategias, y pide que escribas el nombre de la estrategia para
      confirmar. Es irreversible.
13. **Gamificación** (nivel del usuario).
    - **Propuesta.** Fuera: es opcional en el ADR-0021, y no mide nada.
14. **Modelos.**
    - **Propuesta.** El núcleo, la API y el lienzo, en la sesión principal (Opus 5.5).
    - Las pantallas de resultados, el sistema de diseño y Playwright, en sesiones de Sonnet 5.5
      con esfuerzo medio, con instrucciones cerradas: cada pantalla lee un JSON que ya existe y
      pasa su prueba. Si lo prefieres todo en una sesión, también vale.

## Respuestas aprobadas (2026-11-05)

Adrián aprobó el plan con **todas las propuestas**:

1. **Pantallas.** Nativas en React, sobre los mismos JSON y Parquet de `resultados/`. Los reportes
   HTML siguen para exportar.
2. **Cola.** Solo el modo local en esta fase, con los trabajos en SQLite (ADR-0035).
3. **Proyectos y versiones.** En `data_store/proyectos.sqlite`, aparte del registro.
4. **Vista previa y Flow Heatmap.** No cuentan en la N, porque solo enseñan señales (ADR-0036).
5. **Holdout.** Ninguna pantalla dibuja precios posteriores al corte, salvo el examen (ADR-0037).
6. **Régimen.** El hueco en la barra, con «sin clasificador (fase 5)».
7. **Supertrend.** Nodo nuevo en esta fase, con su golden, su lookahead y su plantilla MQL.
8. **Plantillas.** Su reporte de validación, sobre series sintéticas y con un registro aparte.
9. **Macro-nodos.** Solo en el lienzo; el grafo se guarda plano.
10. **Kelly y Ryan Jones.** Fuera del Blueprint; llegan como nodos en la fase 5 o 6.
11. **Test del Blueprint.** Las comprobaciones de salud y de la escalera, como lista de control.
12. **Examen.** Con el recuento de aperturas a la vista y confirmación escribiendo el nombre.
13. **Gamificación.** Fuera.
14. **Modelos.** Núcleo, API y lienzo en la sesión principal; pantallas, diseño y Playwright en
    sesiones de Sonnet 5.5 con instrucciones cerradas.

## Avance

- **Paso 1** (progreso, proyectos y versiones), **paso 2** (API y cola) y **paso 3** (sistema de
  diseño): hechos.
- **Paso 4, lienzo:** hecho lo central. Edición con React Flow sobre el grafo JSON (única fuente de
  verdad), paleta con buscador y categorías, panel de propiedades sacado del catálogo, tarjeta de
  orden con el origen de cada valor, validación G01-G12 en vivo con los errores en rojo sobre su
  nodo, deshacer y rehacer sin límite, copiar y pegar, atajos, autodisposición con elkjs, abrir y
  descargar el JSON, guardado de versiones con comentario, historial y versiones viejas en solo
  lectura con la diferencia en colores. La compatibilidad de puertos llega del núcleo
  (`/api/puertos`), y `forja web` sirve la interfaz compilada en el mismo puerto.
  - Después (cierre): los **macro-nodos** y las **notas sueltas** (ADR-0039: el campo opcional
    `lienzo` del grafo, solo vista y fuera de los hashes de lógica y familia), y la **N de la
    familia** en la barra superior. Los botones de un clic llegaron en el paso 6, con la paridad
    en el cierre; el Playwright, en el paso 9.
- **Paso 5:** hecho. Barra superior con salud (y la lista de lo que falla), riesgo, régimen
  («sin clasificador» hasta la fase 5) y estilo, sacados de `core/graph/salud.py`. Panel de señales
  con la vista previa sobre velas (Lightweight Charts) y el Flow Heatmap: cables coloreados de
  bloqueado a fluye, con su %, y el diagnóstico de cada «y» y de cada orden. Los dos terminan en el
  corte del holdout, no dan resultados y no se registran; mover un nodo no los vuelve a pedir.
  - El conmutador MQL4/MQL5 y Compilar están en el panel de trabajos (paso 6).
- **Paso 6:** hecho. La pantalla de paridad, probada con una paridad real en MT5 (referencia 7,
  XAUUSD H1, 2025-01 a 2025-06: 145 de 145 posiciones, 0,41 % de diferencia de neto).
  - Hecho: todos los comandos del CLI son trabajos de la cola (backtest, optimizar, Auto-Pro,
    validar, validar en lote, examen, estrés, exportar y paridad). Cada comando se partió en
    `lanzar` (devuelve el resultado) y `ejecutar` (lo imprime): la API llama a lo mismo que el CLI.
    El optimizador avisa de las combinaciones evaluadas sin cambiar ningún resultado.
  - Hecho: lanzar con un clic desde el lienzo sobre la versión guardada (su grafo se escribe en
    `estrategias/e<id>/v<n>.json` del almacén y el manifiesto lleva su hash), con el progreso de
    cada trabajo. Lectura de resultados por la API (JSON tal cual, Parquet en filas, nada fuera de
    `resultados/`), repetir desde el manifiesto y las pruebas de la familia de cada resultado.
  - Hecho: el marco común de las pantallas (`/resultados`): versión y dataset, pruebas de la
    familia, rojo sin costes, volver a ejecutar, reporte HTML y el aviso. Cada pantalla es un
    fichero de `web/src/resultados/`, hoy provisional.
  - Las pantallas propias, revisadas juntas sobre un almacén sintético, en sus PR:
    - **Runner del backtest** (#5): las pestañas del Runner con ECharts y las velas con las
      operaciones (`GET /api/resultados/velas`, cortadas en el holdout).
    - **Optimización y Auto-Pro** (#4): mapa de calor, superficie, meseta, Top 5, exclusiones y
      reproducibilidad.
    - **Validación y examen** y **lote** (#6). El examen enseña antes quién abrió ya el holdout
      del activo (`GET /api/resultados/examen`), pide escribir el id de la estrategia y no se
      ofrece si el preveredicto es «rechazado».
    - **Estrés** (marcado siempre como estrés, ADR-0016), **exportación** y **paridad** (#7).
  - Corregido al probarlas: `forja estres` con base M15 (`core/validate/vision.py`) y la carrera
    al fijar el corte del holdout desde dos trabajos a la vez (`core/trials/registro.py`).
- **Paso 7:** hecho. Una barra común (Proyectos, Lienzo, Datos y Ajustes); `/` lleva a proyectos.
  - **Proyectos** (`/proyectos`): cada estrategia con su última versión, sus pruebas (la N de la
    familia de esa versión), su última validación con el veredicto, su último resultado y su
    última actividad. Exportar el proyecto en ZIP (grafos de cada versión, manifiestos de sus
    resultados y, si se pide, los resultados enteros) e importarlo (`core/proyectos/paquete.py`):
    todo o nada, hashes comprobados, ninguna ruta fuera de su carpeta y los resultados que ya
    existen no se tocan. **El registro de pruebas no viaja:** la N es la del almacén donde se
    importa, y el ZIP solo lleva como dato las pruebas que tenía en origen.
  - **Enlace de un resultado con su versión:** por el `hash_logica` de la estrategia lanzada. En
    un backtest es el del manifiesto; una validación guarda en el manifiesto la combinación
    elegida por la optimización, y el de la estrategia lanzada va en su `informe.json`. Repetir un
    resultado comprueba que el fichero del manifiesto sigue siendo esa estrategia; si falta, la
    saca de la versión guardada con esa lógica, y nunca corre otra.
  - **Datos** (`/datos`): el catálogo del almacén por símbolo, la ficha con sus costes, el reporte
    de calidad de cada partición con el spread medio por hora, y las barras antes y después del
    corte con la regla del motor. Del holdout se cuentan las barras, no se dibujan (ADR-0037).
    **Descargar:** el catálogo de mercados con lo ya bajado, y la descarga de un mercado como
    trabajo de la cola (`forja datos descargar` por el mismo analizador), en un carril propio para
    que sus horas de red no tapen a los demás trabajos.
  - **Ajustes** (`/ajustes`, `core/ajustes.py`, en `ajustes.json` del almacén): la carpeta de MT5
    (la variable `FORJA_MT5` manda sobre ella; cada trabajo y el CLI la llevan en su entorno), los
    costes por defecto con que la interfaz lanza un backtest (slippage y capital, mandados como
    opciones explícitas: el CLI no cambia y el manifiesto los guarda) y el tema. «Sin costes» no es
    un ajuste. La tabla de costes por clase se ve, pero se cambia en el repositorio.
  - Fuera de esta fase, como dice §13: la máquina de compilación remota, el proveedor de IA (fase
    6) y las alertas (fase 7).
  - Los reportes HTML se sirven aislados (`Content-Security-Policy: sandbox`): un resultado puede
    llegar de un ZIP importado y sus scripts no deben poder usar la API.
- **Paso 8:** hecho.
  - **Nodo `indicador.supertrend`** (ADR-0038): bandas en el precio mediano ± multiplicador × ATR
    de MT5, con la recursión de siempre y memoria finita (cada barra recorre las últimas
    max(50, 10 × periodo)), para que el EA lo calcule igual con sus barras. Plantillas MQL5 y
    MQL4, prueba contra la definición escrita a mano y lookahead. Su golden en el Strategy Tester
    (familia `supertrend`, XAUUSD H1, enero a junio de 2025) da 0 divergencias. La referencia 7
    lo usa y su paridad real pasa.
  - **Hurst** (`core/metrics/hurst.py`): R/S de los retornos con la corrección de Anis-Lloyd-
    Peters (0,5 en ruido blanco), probado contra un bloque a mano, una simulación y series con H
    conocido. En la interfaz se calcula siempre con las barras anteriores al corte (ADR-0037).
  - **Huella del bot** (`core/graph/huella.py`): perfil por los nodos (tendencia, reversión,
    mixto), Hurst del activo y compatibilidad. Está en la barra superior del lienzo y filtra la
    biblioteca. No es un backtest y lo dice.
  - **Blueprint** (`core/blueprint`, `/blueprint`): guiado de 6 pasos y avanzado de 9, con solo
    nodos existentes, que termina en un grafo válido y exportable; el último paso es la lista de
    control de la salud y la escalera del principio 10.
  - **Biblioteca** (`/biblioteca`): las 5 plantillas base (Blueprints) y las 20 de referencia.
    Cada una trae su reporte de validación sobre series sintéticas (paseo aleatorio y con
    deriva), con un registro aparte (`scripts/reportes_plantillas.py`): las 25 salen rechazadas
    en las dos. El asistente de inicio elige plantilla por estilo, mercado, riesgo y el Hurst del
    activo. El filtro por régimen llega con la fase 5.
  - Las pruebas de MT5 desde Claude Desktop se lanzan con `scripts/sin_paquete.ps1`: dentro del
    paquete, el terminal no ve la cuenta guardada (docs/mql.md).
- **Paso 9:** hecho. `web/e2e/flujo.spec.ts` recorre la aplicación contra la API de verdad sobre
  un almacén sintético (`scripts/e2e_api.py`): proyecto, plantilla, lienzo, backtest, validación,
  exportación y paridad (simulada con la copia de una real), cada resultado en su pantalla y el
  resto de pantallas, sin errores en la consola. Corre en la CI, en el trabajo web.
- **Cierre:** el PDF de cada reporte (hoja de impresión y botón «PDF», que abre el diálogo de
  imprimir) y la revisión por un subagente (abajo).
- **Revisión de cierre** (subagente, centrada en las tres preguntas del paso 10):
  - **La API no duplica lógica:** bien. Se corrigieron dos duplicados: la pantalla de paridad
    repetía los umbrales y la regla «pasa» (ahora el núcleo escribe cada criterio y sus umbrales
    en `paridad.json`) y la API repetía `holdout_gastado`.
  - **Ninguna pantalla enseña el holdout:** había un hueco, la paridad lanzada desde el lienzo
    proponía los seis meses más recientes, dentro del holdout. Ahora propone los seis meses que
    terminan antes del corte y la API rechaza desde la interfaz una paridad que entre en él
    (`solapa_holdout`); el CLI sigue avisando. Los resultados copiados al importar un proyecto se
    marcan (`importado.json`) y su pantalla lo dice.
  - **Todo lo que suma a la N pasa por el registro:** bien. Se corrigió que un resultado importado
    pudiera enseñar la N de otra familia por un `prueba_id` de otro registro.
