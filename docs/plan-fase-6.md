# Plan de la Fase 6: Copilot, prop firm y portafolio

Fecha: 2026-11-10. Estado: **aprobado** (2026-11-10, con todas las propuestas de las preguntas).

## Qué queda hecho al cerrar la fase

Son los criterios de §15 (spec v1.2), con los ADR 0010, 0019, 0020 y 0022:

1. **Copilot** que propone operaciones sobre el grafo (`agregar_nodo`, `conectar`,
   `cambiar_parametro`, `eliminar`), validadas, que se ven como diferencia en el lienzo y se
   aceptan por partes o enteras, con deshacer. Describe una idea en español y la convierte en
   grafo, explica un nodo o la estrategia y sugiere el siguiente paso.
2. **Auditoría de estrategia**: primero reglas fijas, sin IA; después el comentario del modelo.
3. **Módulo prop firm**: perfiles de reglas editables, simulación (probabilidad de pasar, de violar
   cada regla y tiempo hasta el objetivo), ajuste del riesgo por operación, coste esperado por pase
   y las reglas inyectadas en el EA como límites del Guardian.
4. **Portafolio**: correlación (Pearson, Spearman y rodante), coincidencia de drawdowns,
   contribución de cada estrategia al riesgo, pesos (iguales, paridad de riesgo y mínima varianza)
   validados en walk-forward contra el 1/N, Monte Carlo conjunto, aviso de redundancia y límite de
   riesgo total repartido.
5. **Correlation Lab completo**, **supervisor de cartera** por régimen, **kill switch en
   escalones** y **watchdog** (ADR-0019).
6. **Bot Legendario** con búsqueda en internet y fuentes citadas, que termina en un informe y una
   propuesta de grafo, y **Chat Ingeniero** con su informe en PDF (ADR-0022).

**Lo que no entra:** GenomeLab, el diseñador multi-régimen y el HMM, el importador de EAs, el
replay, el paper trading en Oracle y el despliegue (fase 7). Ni el Copilot ni el Bot Legendario
exportan, operan ni ven cuentas (§6).

## Lo que ya hay y se reutiliza

- **El motor y la suite:** walk-forward, Monte Carlo, multiactivo, registro de pruebas y holdout
  por activo. El portafolio y la prop firm parten de estrategias ya validadas y nunca miran el
  holdout (ADR-0003, ADR-0037).
- **El Guardian:** pausas por drawdown diario y total, con su estado persistido en el EA (fase 5).
  Los límites de la prop firm y el kill switch son nodos del Guardian, con paridad real.
- **El régimen en el EA** (clasificador de 7 estados): lo usa el supervisor de cartera.
- **El volcado de operaciones del EA** (`ForjaVolcado`) y la comparación de la paridad: son la
  base del watchdog.
- **El lienzo:** ya edita el grafo con deshacer y rehacer, valida en vivo (G01 a G15) y tiene el
  catálogo con sus esquemas (`scripts/catalogo_para_web.py`). Las operaciones del Copilot son
  ediciones del grafo como cualquier otra.
- **Las métricas** (VaR y CVaR incluidos), la huella del bot (estilo) y los reportes HTML.
- `core/portfolio/` y `core/propfirm/` existen, vacíos, desde la fase 0.

## 1. Prop firm (`core/propfirm/`)

- **Perfil de reglas** editable: pérdida diaria máxima (sobre el balance o la equity del inicio
  del día), pérdida total máxima (fija, con trailing intradía o de fin de día), objetivo de
  beneficio, días mínimos y máximos, regla de consistencia (ningún día por encima del X % del
  beneficio), fin de semana, noticias (ver la pregunta 6) y apalancamiento. Sin reglas de empresas
  reales precargadas: Adrián las copia de la web de cada empresa (§12).
- **Simulación:** bootstrap por días de los retornos fuera de muestra de la estrategia (los del
  walk-forward de su validación). Da la probabilidad de pasar, la de violar cada regla y el tiempo
  esperado hasta el objetivo. Antes del holdout siempre.
- **Ajuste:** busca el riesgo por operación que maximiza la probabilidad de pasar sin violar
  reglas. El candidato se confirma con el motor real a ese riesgo, no solo escalando los retornos,
  y cada riesgo probado cuenta en el registro, en una familia propia.
- **Coste esperado por pase:** intentos medios y tarifas frente al primer pago esperado.
- **Inyección en el EA:** nodo nuevo `guardian.prop_firm`: pérdida diaria y total (con trailing),
  objetivo alcanzado (deja de operar), cierre antes del fin de semana. El motor y el EA hacen las
  mismas cuentas, con su referencia y paridad real.
- **Pantalla** del módulo: perfil, simulación, ajuste y coste por pase.

## 2. Portafolio y Correlation Lab (`core/portfolio/`)

- **Entrada:** varias estrategias ya validadas (con su veredicto en el registro), cada una en su
  activo y timeframe. Retornos diarios del motor en el periodo común, que termina en el corte más
  temprano de sus activos.
- **Medidas:** Pearson, Spearman y su diferencia, también rodantes; coincidencia de drawdowns;
  bots en drawdown a la vez y peores episodios conjuntos; contribución de cada uno al riesgo
  (marginal y total); leave-one-out; perfil estructural (familia, estilo, régimen, huella) frente
  al empírico (correlación).
- **Pesos:** iguales, paridad de riesgo y mínima varianza. Cualquier reparto optimizado se valida
  en walk-forward contra el 1/N, sin mirar el futuro. Si no le gana, el informe lo dice.
- **Monte Carlo conjunto:** bootstrap por bloques de días que conserva la correlación entre
  estrategias. Métricas del conjunto y aviso de redundancia (dos estrategias casi iguales).
- **Riesgo total:** el límite del portafolio se reparte entre los EA según los pesos y sale como
  el riesgo de cada uno al exportar.
- **Pantalla:** el Correlation Lab con sus pestañas (resumen, equity conjunta, correlaciones,
  descorrelación, perfiles, aportación al riesgo, riesgo y operaciones).

## 3. Supervisor de cartera, kill switch y watchdog

- **Supervisor:** reparto por estilo (por defecto, 40 % tendencia, 40 % reversión y 20 %
  híbridos, con el estilo de la huella) que enciende y apaga cada bot según el régimen. El motor
  simula la cartera entera con ese encendido y apagado, y ese backtest conjunto pasa por la suite.
  En MT5, ver la pregunta 3.
- **Kill switch en escalones** sobre el drawdown de la cuenta (8, 12, 15 y 20 %), con una acción
  en cada escalón (ver la pregunta 4). Lo aplican el motor de cartera y el EA, con paridad real.
- **Watchdog:** compara las operaciones que el motor esperaba con las que el EA hizo de verdad en
  la cuenta demo, con su volcado y los datos frescos del bróker, como la paridad. Avisa en la
  interfaz cuando se separan. Solo lee; nunca toca la cuenta (ver la pregunta 5).

## 4. Copilot (`copiloto/`, fuera de `core/`)

- **Dónde:** un paquete nuevo, `copiloto/`, al lado de `api/`. Usa el catálogo y el validador de
  `core/`, pero `core/` sigue sin depender de la IA (ADR-0010).
- **Proveedor intercambiable** (ver la pregunta 1). **Cambio (ADR-0049):** Claude Code sin
  interfaz (`claude -p`, modelo `claude-opus-5-5` por defecto, cambiable en ajustes) con la sesión
  de Adrián y sin clave de API; Ollama (`gemma4:12b-it-qat`) solo cuando Claude Code no se puede
  usar. Forja nunca pide, guarda ni escribe credenciales.
- **Operaciones validadas:** el modelo responde con una lista de operaciones con un esquema fijo
  (herramientas con `strict` o salida estructurada). Forja las aplica sobre una copia del grafo y
  pasa el validador. Si algo falla, devuelve el error al modelo para que lo corrija, con un
  número máximo de intentos. Lo que llega al lienzo siempre es un grafo válido.
- **Contexto:** el catálogo con sus esquemas y el grafo actual, con caché de prompt (el catálogo no
  cambia entre peticiones). Si los hay, también los resultados de backtest y validación, nunca del
  holdout.
- **En el lienzo:** las operaciones propuestas se dibujan como diferencia (nodos y cables nuevos,
  cambiados o borrados) y se aceptan una a una o todas. Aceptarlas es una edición más, con
  deshacer.
- **Funciones:** idea en español → grafo; explicar un nodo o la estrategia; sugerir el siguiente
  paso.
- **Límites:** la API no le da al Copilot ni exportar, ni operar, ni datos de cuentas. Nunca
  escribe MQL: el EA sigue saliendo del generador determinista.
- **Registro:** las respuestas del modelo no son deterministas, así que cada conversación queda
  guardada (prompt, respuesta y operaciones aceptadas). Lo que se prueba es el grafo, y cada grafo
  probado cuenta en el registro como siempre.

## 5. Auditoría de estrategia

- **Reglas fijas** en `core/` (sin IA): sin stop, riesgo por operación mayor del 2 %, condiciones
  contradictorias (por ejemplo, `a > b` y `a < b` unidas por Y), parámetros en el borde de su
  rango, demasiados nodos para el número de operaciones, IA congelada sobre otro activo o con el
  modelo desfasado, y coma en papel sin salidas que la cierren.
- **Comentario del modelo** encima, con el Copilot, marcado como opinión, no como prueba.

## 6. Bot Legendario y Chat Ingeniero

- **Bot Legendario:** las cinco preguntas (estilo, mercado, tipo, timeframe y riesgo). Con Claude,
  la búsqueda web va del lado del servidor (`web_search`, más `web_fetch` para leer una página) y
  trae sus fuentes, que el informe cita. Termina en una propuesta de grafo, como cualquier
  operación del Copilot.
- **Lo que trae es una idea, no una prueba** (ADR-0022): el informe lo dice, y cada idea probada
  cuenta en el registro, en una familia propia.
- **Chat Ingeniero:** diseño por conversación con las mismas operaciones, y un informe exportable
  a PDF (ver la pregunta 7).

## 7. Pruebas

- **Prop firm:** casos calculados a mano para cada regla, y la simulación sobre una estrategia
  sintética de probabilidad conocida.
- **Portafolio:** correlaciones y contribuciones con matrices conocidas; el walk-forward de los
  pesos sin mirar el futuro; el Monte Carlo conjunto conserva la correlación.
- **Guardian de prop firm, kill switch y supervisor:** prueba de lookahead, plantilla MQL y paridad
  real, con referencias nuevas.
- **Copilot y Bot Legendario:** la batería no llama a ningún proveedor real. Usa un proveedor
  falso con respuestas grabadas: operaciones válidas e inválidas, límites y que nunca sale MQL.
  Una prueba opcional con el proveedor real, marcada aparte como las de MT5.
- **API y web**, con Vitest y Playwright, como en las fases anteriores.

## Orden de trabajo (propuesta: partir la fase, pregunta 2)

**6a, sin IA:**
1. Prop firm: núcleo, simulación, ajuste y `guardian.prop_firm` con su paridad.
2. Portafolio y Correlation Lab.
3. Supervisor, kill switch y watchdog.
4. Pantallas, y cierre de la 6a con revisión por un subagente.

**6b, con IA:**
5. `copiloto/` con su proveedor, las operaciones validadas y el proveedor falso de las pruebas.
6. La diferencia en el lienzo, explicar y sugerir.
7. Auditoría.
8. Bot Legendario y Chat Ingeniero.
9. Cierre de la 6b y de la fase, con revisión por un subagente.

La 6a no depende de ninguna decisión sobre la IA: puede empezar en cuanto apruebes el plan, aunque
el proveedor quede para luego.

## Preguntas antes de escribir código

1. **El proveedor de IA** (ADR-0010).
   - **Propuesta.** Configurable, con **Claude por defecto** (`claude-opus-5-5`, unos 4 USD por
     millón de tokens de entrada y 20 de salida). Es lo mejor para devolver operaciones JSON
     válidas y para razonar sobre el grafo, y trae la búsqueda web con fuentes que pide el Bot
     Legendario; las búsquedas se cobran aparte. El catálogo va en caché, así que una petición
     normal cuesta céntimos. Tú creas la clave y la pones en la variable de entorno.
   - **Alternativa.** Un modelo local con Ollama o LM Studio, que ya tienes instalados: gratis y
     sin internet, pero peor con el JSON y sin búsqueda web propia (el Bot Legendario necesitaría
     otro servicio de búsqueda). Puede quedar como segunda opción en ajustes.
2. **Partir la fase.**
   - **Propuesta.** **6a** (prop firm, portafolio, Correlation Lab, supervisor, kill switch y
     watchdog, sin IA) y **6b** (Copilot, auditoría, Bot Legendario y Chat Ingeniero), cada una con
     su cierre.
3. **El supervisor en MT5.** Varios EA tienen que encenderse y apagarse según el régimen.
   - **Propuesta.** Un EA supervisor que calcula el régimen y el drawdown de la cuenta y publica en
     variables globales del terminal qué bot puede abrir. Cada EA de la cartera se genera con la
     opción de leer su permiso. Los bots siguen siendo independientes y el supervisor solo da o
     quita permiso.
   - **Alternativa.** Un solo EA con toda la cartera dentro: más simple de coordinar, pero un fallo
     tumba todos los bots y no deja mezclar activos en gráficos distintos.
4. **Las acciones del kill switch.**
   - **Propuesta.** 8 %: riesgo a la mitad; 12 %: sin entradas nuevas; 15 %: cerrar todo; 20 %:
     detener la cartera hasta que la reactives a mano. Los cuatro umbrales y sus acciones se pueden
     cambiar.
5. **El watchdog ahora o en la fase 7.**
   - **Propuesta.** Ahora, en básico: compara el volcado del EA en la cuenta demo con el motor,
     reutilizando la paridad. La fase 7 lo amplía con el monitor de deriva y las alertas.
6. **Las noticias en la prop firm.** La regla de noticias necesita un calendario, pendiente desde
   la fase 5.
   - **Propuesta.** Un CSV de calendario opcional que importas tú (por ejemplo, exportado de un
     calendario económico), sin descarga automática. Sin CSV, la regla no se aplica y el informe lo
     dice.
7. **El PDF del Chat Ingeniero.**
   - **Propuesta.** El informe en HTML, con el estilo de los reportes actuales, y el PDF desde
     el navegador (Imprimir → Guardar como PDF): sin dependencias nuevas.
   - **Alternativa.** Una librería que escriba el PDF directamente (un fichero con un clic, pero
     una dependencia más).
8. **Modelos y sesiones.** Como en las fases 4 y 5: el núcleo y la API en la sesión principal, las
   pantallas en sesiones aparte si lo prefieres, y la revisión de cada cierre por un subagente.

Resultados sobre datos pasados.

## Respuestas aprobadas (2026-11-10)

Adrián aprobó el plan con **todas las propuestas**: Claude por defecto y un modelo local como
segunda opción (**cambio, ADR-0049:** Claude Code sin clave de API y Ollama solo de reserva); la fase partida en 6a y 6b; un EA supervisor con permisos por variables globales;
el kill switch en 8, 12, 15 y 20 %; el watchdog básico ya; el CSV de noticias opcional; el PDF desde
el navegador; y las sesiones y la revisión como en las fases 4 y 5.

## Avance

- **Prop firm** (6a, paso 1): `core/propfirm` (perfil de reglas, simulación por bloques de días,
  ajuste del riesgo y coste por pase), el estudio sobre el tramo de prueba con su confirmación en
  el motor y su registro (`forja propfirm`, trabajo de la cola), y el nodo `guardian.prop_firm`
  (pérdida diaria y total, objetivo) en el motor y en el EA, con la referencia 41 y paridad real.
- **Portafolio y Correlation Lab** (6a, paso 2): `core/portfolio` y su estudio (`forja portafolio`):
  correlaciones, drawdowns conjuntos, contribución al riesgo, pesos validados en walk-forward
  frente a 1/N, Monte Carlo por días enteros, redundancia, leave-one-out y riesgo repartido.
- **Supervisor, kill switch y watchdog** (6a, paso 3): el supervisor por estilo y régimen en cada
  EA y el kill switch compartido por la cuenta (ADR-0048, `guardian.kill_switch` con la
  referencia 42 en paridad real); el watchdog (`forja vigilar`) con el volcado del EA en vivo.
- **Pantallas** (6a, paso 4): prop firm, portafolio con las pestañas del Correlation Lab y el
  supervisor, y watchdog.
- **Revisión del cierre de la 6a** (2026-11-10): la prop firm y el kill switch se miran en cada
  barra base (cada minuto en el EA) y no solo al abrir la barra de la estrategia; el EA cierra lo
  que quede en cada tick mientras un límite lo pida; el objetivo espera sus días operados
  (`dias_min`); el escalón cerrado del kill switch es de cada EA y se reactiva a mano
  (`ForjaKsReactivar`), con claves propias en el tester; escalones ordenados (G16). La simulación
  de prop firm y el portafolio usan retornos sobre la equity del inicio del día (compuestos); el
  optimizador deja fuera las series sin varianza; el walk-forward necesita un año y dos
  trimestres; el portafolio exporta los grafos con su parte del riesgo (`para_cuenta/`) y registra
  las estrategias supervisadas; el watchdog calienta 200 días, alerta si el EA no opera cuando el
  motor sí y lee su propio volcado por símbolo y cuenta. Pruebas de lookahead de los dos nodos.
- **Copilot** (6b, paso 1; ADR-0049): `copiloto/` con los proveedores (Claude Code por defecto, sin
  clave de API ni ajustes del usuario; Ollama `gemma4:12b-it-qat` solo de reserva), las
  operaciones sobre el grafo (`agregar_nodo`, `conectar`, `cambiar_parametro`, `eliminar` y
  `cambiar_grafo`, con los valores como texto y un esquema plano), el contexto (reglas y catálogo
  entero o resumido), el bucle que valida y devuelve los errores al modelo (3 intentos) y el
  registro de cada conversación (`copiloto/conversaciones/`, con las aceptadas). En la API:
  `/api/copiloto/estado`, `proponer`, `aplicar` (aceptar por partes con la misma lógica) y
  `conversaciones/{id}/aceptadas`. En el lienzo: el panel del Copilot (cambiar, explicar, siguiente
  paso), la propuesta como diferencia (verde lo nuevo, ámbar lo que cambia, la lista de lo que se
  borra) y aceptar todo o por partes, con deshacer.
- **Auditoría de estrategia** (6b, paso 2): las reglas fijas siguen en `core/graph/salud.py` (las de
  la fase 4: riesgo mayor del 2 %, señal y su negación, bordes de rango y pocas operaciones por
  parámetro) y suman comparaciones opuestas unidas por un Y (`a > b` con `a < b`, también girado),
  la orden sin stop por excepción justificada y la IA congelada sobre otro activo o antes del corte
  de su activo. La coma sin salidas (G14) y el modelo que no encaja (G15) ya los para el
  validador. Encima, la función «Auditar» del Copilot: recibe lo que encontraron las reglas y da su
  opinión ordenada por gravedad, sin operaciones; el panel enseña las reglas y la opinión, marcada
  como opinión.
- **Bot Legendario y Chat Ingeniero** (6b, paso 3): el Bot Legendario (`copiloto/legendario.py`,
  `/api/copiloto/legendario`, sección en la lista de estrategias) en dos pasos, como en StratOS: una
  llamada investiga con WebSearch y WebFetch y devuelve un informe (idea, reglas, por qué,
  indicadores, riesgos y fuentes con su URL); luego el Copilot monta la idea en un grafo vacío con
  el bucle de validación, sin volver a buscar. Termina en una estrategia nueva del proyecto, con el
  grafo como v1, y el aviso de que es una idea y no una prueba. Sin Claude Code, el modelo local
  investiga sin búsqueda y sin fuentes (cualquier URL sería inventada), avisando. Medido: una
  ruptura del rango asiático del oro en 127 s y una reversión con tendencia en H4 en 204 s, las
  dos con fuentes leídas y un grafo válido a la primera. El Chat Ingeniero es el panel del Copilot
  con memoria (los últimos 12 turnos) y el informe de diseño (función «informe», solo texto),
  que se ve en un visor dentro de la app y se imprime o guarda como PDF desde él, o se descarga
  en HTML (respuesta 7, sin dependencias nuevas; una pestaña emergente la bloquean los
  navegadores).
- **Revisión del cierre de la 6b** (2026-11-11): las fuentes del Bot Legendario solo enlazan a
  URL http(s) (una página leída podría colar un `javascript:`) y el visor del informe es un iframe
  sin scripts; la investigación con búsqueda tiene 15 min de margen (antes, los 5 de una llamada
  normal hacían saltar al modelo local); el panel solo manda los turnos que usa el prompt; el Bot
  Legendario valida el grafo antes de crear la estrategia; si no se anota lo aceptado, se avisa;
  el corte de cada activo va en caché en la salud del lienzo. Queda pendiente que cancelar en el
  panel pare también el proceso del servidor (hoy termina su respuesta y no se usa).

## Cierre de la fase 6 (2026-11-11)

| Criterio | Dónde |
|---|---|
| 1. Copilot con operaciones validadas, diferencia y aceptar por partes | `copiloto/`, `/api/copiloto/*`, panel del lienzo (ADR-0049) |
| 2. Auditoría: reglas fijas y comentario del modelo | `core/graph/salud.py`, función «Auditar» |
| 3. Prop firm con simulación, ajuste de riesgo y límites en el EA | `core/propfirm`, `guardian.prop_firm` (ref. 41) |
| 4. Portafolio: correlación, riesgo, pesos y Monte Carlo | `core/portfolio`, `forja portafolio` |
| 5. Correlation Lab, supervisor, kill switch y watchdog | ADR-0048, `guardian.kill_switch` (ref. 42), `forja vigilar` |
| 6. Bot Legendario con fuentes y Chat Ingeniero con informe en PDF | `copiloto/legendario.py`, panel del Copilot |

El Copilot no usa la API de pago: Claude Code con la sesión de Adrián y Ollama solo de reserva
(ADR-0049).
