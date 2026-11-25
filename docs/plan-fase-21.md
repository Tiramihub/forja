# Plan de la fase 21: lo que prometen las redes, medido con la vara de Forja

**Estado:** aprobado por Adrián (2026-11-24, «Apruebo todo»), con sus cinco decisiones, y con el
encargo de que el agente haga también su propia búsqueda (la fuente 2, sin esperar a los enlaces).
Segunda versión (2026-11-24). La primera pasó por los dos auditores (diseño;
hechos) y no se dio por buena; esta incorpora sus correcciones (al final) y **no ha pasado una segunda
vuelta**. Va con ADR-0069 (aceptada), que pasa la escalera a la fase 22 y la operación a la 23.

**Cerrada (2026-11-25, ADR-0070):** como tabla descriptiva; la puerta del paso 0 no dio paso. Lo que
pase Adrián después se añade a `docs/redes21/tabla.md`.

## Por qué esta fase

- Adrián ve en redes y en cursos a mucha gente que dice ganar, mientras que en Forja nada pasa. Quiere
  saber qué hay de verdad detrás, y no rendirse.
- **Lo ya medido sin éxito:**
  - unos 30 repositorios de asesores (fase 15);
  - las ideas de Codex y las 73 binarias candidatas (fase 19);
  - 416 reglas en H1 (fase 17);
  - 7 hipótesis en D1 (fase 18);
  - el cripto en D1 (fase 20, cerrada por potencia).
- **El entregable principal es la tabla «lo que dicen / lo que da»:** cada estrategia, con lo que
  promete su autor y lo que da con costes reales, ejecución realista y sin mirar el futuro.
  - Es **descriptiva**: dice qué promesas aguantan, antes de pagar cursos o retos.
  - La inferencia (candidatas y confirmación) solo se intenta donde los datos y la fecha de
    publicación lo permiten, y si la potencia lo justifica (paso 0).

## Lo que se puede esperar, dicho antes

- **La mayoría no pasará.**
  - Se publica lo que ganó (sesgo de supervivencia).
  - Muchas «estrategias» son criterio personal, sin regla.
  - Casi nadie mide costes ni ejecución real: en la fase 19, las binarias pasaron del 57 % al 42 %.
- **Casi todo lo de redes es de 2023 a 2026**, posterior al corte del holdout de muchos activos. Eso no
  se puede confirmar en el histórico: va al seguimiento hacia delante.
- **Lo más probable:** la tabla es la aportación, con una candidata o ninguna.

## Paso 0 (barato; decide si hay inferencia)

1. **La convención de lectura,** commiteada **antes** de leer ninguna fuente (`docs/redes21/convenciones.md`):
   - si una regla admite dos lecturas razonables, **no es montable** (ADR-0061);
   - si no consta la temporalidad, se miden todas las que admita y cuentan en el número de pruebas.
2. **El recuento de las fuentes estructuradas antes de leerlas:** qué activos y temporalidades piden
   *151 Trading Strategies* y la Strategy Library de QuantConnect. La fase 15 las aplazó porque son
   sobre todo de acciones, ETF y sección cruzada, sin datos en Forja. Si casi nada encaja con los
   datos del almacén, salen.
3. **Unas 20 fichas piloto** (las primeras que pase Adrián y las primeras de la búsqueda web, en el
   orden fijado en §1). Con ellas:
   - cuántas son montables y qué piezas faltan;
   - la **tabla de potencia** con el número de pruebas que saldría (ficha × activo × lado ×
     temporalidad × vencimiento).
4. **La puerta:** si con un efecto realista (Sharpe de 1 en spot o un 58 % en binaria con ejecución
   degradada) la potencia de BH no llega al **50 %**, la fase se queda **solo con la tabla
   descriptiva**, sin candidatas ni confirmación. Se dice con la cifra.

## 1. Las fuentes (el orden de prioridad queda fijado antes de medir)

| Orden | Fuente | Cómo |
|---|---|---|
| 1 | **Lo que pasa Adrián:** enlaces y textos de X, Reddit, YouTube, Telegram, y reglas de cursos que él tenga | Él abre la fuente con su cuenta y copia el texto o la transcripción a mano (sin yt-dlp ni API). Un curso de pago entra solo si es suyo y él copia la regla: Forja no paga ni entra en él |
| 2 | **Búsqueda web:** blogs, foros, artículos con reglas concretas | Solo páginas públicas cuyas condiciones y `robots.txt` permitan la lectura automática, comprobadas sitio por sitio con constancia. Sin cuenta, sin rastrear. El texto leído lo convierte en ficha un agente **sin herramientas** (como en la fase 15) |
| 3 | ***151 Trading Strategies*** y QuantConnect (`QuantConnect/Tutorials`, Apache-2.0) | Solo si el recuento del paso 0 encuentra reglas para los datos del almacén. La licencia del PDF de arXiv y las condiciones de QuantConnect se comprueban antes |

**Fuera:**
- X y Reddit de forma automática: según sus condiciones, el rastreo necesita permiso y su API pide
  cuenta. Esto se comprueba y se deja constancia en el paso 0.
- TradingView y la Code Base de MQL5 (fuera desde la fase 15).
- **Los estudios de cripto de sección cruzada,** que gastarían el tramo limpio del cripto que la fase
  20 dejó sin usar (decisión de Adrián: siguen fuera salvo que él diga lo contrario).
- Todo lo de pago a nombre de Forja.

**Nada descargado se ejecuta.** Se lee la regla y se reescribe como ficha.

## 2. La ficha (la de la fase 15, ampliada)

- **Lo que dice:** la promesa del autor tal cual (acierto, rendimiento, periodo, activo, apalancamiento
  si consta), con la URL y la fecha. Se anota antes de medir.
- **La regla:** entrada, salida, stop, activo, temporalidad y sesiones. Si falta algo o hay dos
  lecturas, **no montable**, con el motivo.
- **Solo nodos que ya existen.** Lo que falte se cuenta por pieza, como en la fase 15. No se construyen
  nodos nuevos en esta fase.
- **Fecha de publicación:** la de la versión con los parámetros exactos que se miden. Si hay duda, **la
  más tardía**: marca «contaminada» de más, nunca de menos (fase 15).
- **Origen:** «Adrián», «difusión» o «búsqueda».

## 3. La tabla (descriptiva)

- Cada ficha montable, en el activo y la temporalidad de su autor (o en todas las que admita):
  - **spot:** el motor de Forja con los costes de la ficha del activo y la entrada en la apertura
    siguiente;
  - **binaria:** la medida degradada de ADR-0066, y **solo vencimientos de 30 minutos o más**. Las de
    menos se cuentan y no se miden: la fase 19 dio 0 de 73 con vencimientos cortos. El cripto no se
    mide en binaria porque no tiene precio de compra.
- **Tramo:** solo el descubrimiento de cada método (abajo). Nunca la confirmación ni el holdout.
- **Columnas:**
  - lo que dice;
  - el periodo y el activo del autor frente a los medidos;
  - **una marca de si la comparación es comparable** (mismo activo, periodo que se solapa y costes
    declarados). Si no lo es, no se dice «no aguanta», solo «medida en otro periodo».
- **Registro:** toda medida que pueda dar una candidata lleva `cuenta_seleccion = True`. Solo las fichas
  que no entran en la inferencia (abajo) van como descriptivas.

## 4. La inferencia (solo si el paso 0 da paso)

- **Quién entra:** solo las fichas **publicadas antes del inicio de la confirmación** de su activo. Las
  que pasa Adrián y las elegidas por difusión entran solo si cumplen esa fecha. Si no, son
  descriptivas: pudieron elegirse por cómo les fue después.
- **Spot (el método de la fase 18):**
  - descubrimiento hasta el 2017-12-31 y confirmación de 2018 al corte;
  - referencia: la rotación en las de dos lados; ADR-0005 y el control de beta en las de un solo lado;
  - candidata si: Sharpe > 0,3 en las dos mitades, q de BH < 0,10 **dentro de la campaña spot**,
    coste < 15 % de la ganancia bruta y en positivo con el diferencial ×1,5;
  - la calibración por el umbral: ≤ 1 % de rechazos a 0,01 y ≤ 5 % a 0,05.
- **Binaria (el método de la fase 15):**
  - contrato 4, frontera del 60/40, q < 0,05 dentro de la campaña binaria, estable por tercios, un
    mínimo de 1.500 contratos;
  - por encima del equilibrio con ejecución degradada;
  - calibración: como mucho 1 de 20 semillas al azar con alguna confirmada.
- **El número de pruebas de cada campaña** (ficha × activo × lado × temporalidad × vencimiento) queda en
  el registro previo.
- **Fecha de publicación (ADR-0061):**
  - una ficha publicada después del inicio de la confirmación solo cuenta con el tramo posterior a su
    fecha, y si tiene la potencia mínima (300 contratos en binaria; la tabla de potencia en spot);
  - si es posterior al corte del holdout del activo, solo puede ir al seguimiento hacia delante, sin
    confirmación.
- **Lo ya mirado** (fases 15 a 20 y Codex) marca activo y familia.
- **Adrián elige qué confirmar, o nada.** La elección se commitea antes y se confirma una vez. El
  holdout no se toca.

## Lo que hay que construir

- La instrucción del agente de fichas, con «lo que dice», el origen y la fecha más tardía.
- El lector de fuentes con la comprobación de condiciones por sitio.
- La medida spot en M5 si alguna ficha montable la pide: hoy el flujo spot solo mide H1 y D1. Se decide
  con el recuento del paso 0.
- La tabla en `docs/redes21/tabla.md`.
- **Fuera de esta fase:** nodos nuevos y la vista en la web.
- **Cambio (decisión de Adrián, 2026-11-24):** el calendario de 7 días, como opción explícita
  (`Calendario(siete_dias=True)`, `construir(..., siete_dias=True)`), con sus pruebas de lookahead,
  para medir reglas de calendario del cripto. Ya lo decía ADR-0067. Por defecto nada cambia: ni lo
  registrado ni el papel cripto congelado.

## Lo que hay que hacer, en orden

1. ADR-0069 y este plan, auditados y **aprobados por Adrián**.
2. **Paso 0:** convención, recuento, 20 fichas piloto, potencia y la puerta.
3. Las fuentes y las fichas, con su revisión.
4. El registro previo (fichas, grafos con su hash y las dos matrices) en un commit, antes de la primera
   medida.
5. Calibración y tiempos. Si pasan de unas 48 horas de cálculo, se recorta por el orden de §1.
6. La tabla y, si el paso 0 dio paso, las candidatas.
7. La elección de Adrián y la confirmación, una vez, si la hay.

## Decisiones de Adrián

1. **La regla de ambigüedad:** dos lecturas razonables, no montable.
2. **Las fuentes y su orden**, y si entran reglas de cursos que tengas tú (copiadas por ti).
3. **Que las fichas que pases tú** sean descriptivas, salvo que sean anteriores a la confirmación.
4. **Que los estudios de cripto de sección cruzada sigan fuera**, para no gastar el tramo limpio.
5. **La ejecución del bróker en Tokio** (la única señal real) sigue pendiente: los ticks de Dukascopy
   están bloqueados y el historial de tu bróker no está. Esta fase no la sustituye.

## Criterios de cierre

- [x] ADR-0069 y el plan aprobados
- [ ] Paso 0: convención commiteada, recuento de las fuentes estructuradas, 20 fichas piloto, tabla de
  potencia y la decisión de la puerta
- [ ] Fichas con «lo que dice», el origen, la fecha y su revisión; constancia de las condiciones de cada
  sitio
- [ ] Registro previo en un commit anterior a la primera medida
- [ ] La tabla «lo que dicen / lo que da», con la marca de comparable
- [ ] Si el paso 0 dio paso: calibración (≤ 1 % y ≤ 5 %; ≤ 1 de 20), candidatas, elección y, si la hay,
  confirmación con sus puertas

## Auditoría de la primera versión (2026-11-24)

Dos auditores (diseño; hechos). Lo que cambió:

- **La fecha de publicación iba al revés** (la más antigua): pasa a ser la más tardía, como en la fase
  15. Lo posterior al corte del holdout solo va a seguimiento.
- **Las fichas que pasa Adrián y las de más difusión** pueden venir elegidas por su resultado reciente:
  son descriptivas salvo que sean anteriores a la confirmación.
- **`cuenta_seleccion = False` escondía las pruebas de selección:** pasa a `True` en lo que puede dar
  candidatas.
- **Se mezclaban los métodos spot y binario:** cada uno con su frontera, su q y su número de pruebas.
- **No había puerta de potencia:** paso 0 con 20 fichas piloto.
- **Ambigüedades:** «la más literal» daba grados de libertad. Pasa a «dos lecturas razonables, no
  montable», con la convención commiteada antes.
- **Nodos sin tope:** solo los que hay.
- **«Lo que dicen» no era comparable:** columnas de periodo y activo, con la marca de comparable.
- **Las binarias cortas de redes estaban descartadas de antemano:** solo vencimientos de 30 minutos o
  más.
- **QuantConnect y el libro 151** son sobre todo de acciones: recuento antes de leerlos. **Los estudios
  de cripto** gastarían el tramo limpio: fuera.
- **Legalidad:** las transcripciones de YouTube las copia Adrián a mano; los cursos, solo los suyos y
  copiados por él; la licencia de arXiv se comprueba antes.
  - **Cambio (2026-11-25, lo pide Adrián):** el agente puede leer la transcripción de un vídeo que
    pase Adrián en el panel «Transcripción» de YouTube, en el navegador de la app, como la vería quien
    mira el vídeo. Vídeo a vídeo, sin yt-dlp, sin API y sin recorrer canales enteros.
- **Hechos:** el corte de 2018 es el del spot de la fase 18 (no tenía fuente en la primera versión).
  TradingView y MQL5 estaban fuera por la fase 15, no por la 16. El flujo spot no mide M5 todavía.
