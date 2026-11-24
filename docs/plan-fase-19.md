# Plan de la fase 19: la ejecución real de las binarias, el examen de Tokio y una campaña corta del fixing de Londres

**Estado:** aprobado por Adrián (2026-11-24, «Apruebo todo»): el objetivo nuevo, el permiso para abrir
el holdout de USDJPY para la regla de Tokio una vez (después de A1 y del paso 1 de A3), el umbral
`--candidatas 1` y la parte B con su puerta. Segunda versión (2026-11-24). La primera pasó por los dos auditores (diseño;
hechos) y no se dio por buena; esta incorpora sus correcciones (al final) y **no ha pasado una segunda
vuelta**. Va con ADR-0066 (aceptada), que cambia el objetivo de ADR-0062, amplía ADR-0005 y renumera
§15.

## Por qué esta fase y no otra

- **Dos campañas spot sin nada.** La fase 17 probó 416 reglas técnicas en H1 y la 18 siete hipótesis
  fundadas en D1. Las dos cerraron con 0 candidatas, y H2 se confirmó sin éxito (Sharpe −0,21).
  Buscar más reglas de precio parecidas no tiene base.
- **Lo que tiene evidencia son dos binarias:**
  - **AUDNZD** (`campana-momentum-senales-largo`, CALL de 15 min) ya superó su holdout en Forja: 61,0 %
    con n = 1.424 y p = 1,7e-5 (prueba 34622). Está en seguimiento semanal. Pero Codex mide que con
    1 minuto de retraso y medio diferencial en contra cae al 47,6 %, por debajo del equilibrio.
  - **USD/JPY PUT en Tokio** (09:55 JST los días 5, 10, 15, 20, 25 y 30 laborables) tiene el holdout sin
    abrir.
- **Antes de abrir nada más hace falta saber si las binarias aguantan una ejecución real.** Forja mide
  al precio exacto de la barra y no tiene medida de ejecución degradada. Es la pieza que falta para
  decidir las dos, y la primera de la fase.
- **Los efectos de fixing tienen un mecanismo** (flujos de cobertura a una hora fija) y una binaria
  cobra por la dirección y no por la amplitud. Por eso la parte B prueba el fixing de Londres en las
  dos formas, siempre que haya datos limpios y potencia (B2 lo decide antes de construir nada).
- Adrián pidió las dos cosas el 2026-11-23: binarias primero y buscar sesiones en spot.

## Lo que se puede esperar, dicho antes

- **AUDNZD con ejecución degradada:** si la medida de Forja confirma la de Codex, la regla no es
  operable aunque haya superado su holdout. Es lo más probable.
- **Tokio:**
  - La medida previa da 64–68 %, pero sale de una búsqueda grande de Codex (5.660 combinaciones y
    21 candidatas): lo esperable es un acierto real menor (la maldición del ganador).
  - El holdout de USDJPY, del 2023-08-22 al 2026-10-29, tiene **163 días de señal por calendario**
    (contados sin mirar precios; unos 51 al año), así que serán unos 150 contratos.
  - Con p < 0,05 frente al equilibrio del 55,6 %, la potencia es esta:

    | Acierto real | 58 % | 60 % | 62,5 % | 65 % | 67,7 % |
    |---|---|---|---|---|---|
    | Pasa el examen (n = 150) | 14 % | 28 % | 52 % | 75 % | 92 % |

  - **Con un acierto real del 60–65 %, es más o menos una moneda al aire.**
  - Si pasa, gana de +5 a +15 % por unidad apostada, según el acierto real y el pago del bróker (con
    pago del 70 %, el equilibrio sube al 58,8 %). Son unos 51 contratos al año: un complemento y una
    prueba de concepto, no una vía al millón.
- **Fixing de Londres:**
  - Lo más probable es que B2 no encuentre miembros limpios con potencia y la parte B no se construya.
  - Si se construye, confirmar algo es poco probable, más en spot que en binaria por los costes. La
    cifra se da en B2 con la potencia real, no antes.

## Parte A: la ejecución real de las binarias y el examen de Tokio

### A1. Ejecución degradada (se programa, se prueba y se commitea antes de abrir ningún holdout)

- **Qué es:** una medida binaria que entra 1 minuto tarde (con la apertura de la barra M1 siguiente a
  la de la señal) y paga medio diferencial en contra en la entrada.
  - Se hace sobre la serie M1 base, sin mirar barras posteriores a la entrada.
  - El vencimiento se cuenta desde la entrada retrasada.
- **Contraste:** el acierto degradado frente al equilibrio, con el mismo pago.
- **Pruebas primero:**
  - Un caso conocido, construido a mano.
  - Que la medida sin retraso y con diferencial cero reproduce la medida actual.
  - Que no mira barras después del vencimiento.
- Si esto cambia la definición de un contrato, es un contrato 5 con su ADR. Si es una medida aparte,
  basta ADR-0066. Se decide al programarla, mirando `core/binarias`.

### A2. AUDNZD (descriptivo, antes del corte)

- La medida degradada sobre todo el tramo anterior al corte (más de 2.000 contratos), midiendo la regla
  otra vez con `forja binaria`, que la registra como una prueba más.
- **Cambio al programarla (2026-11-24):** su holdout no se vuelve a mirar. El registro admite una sola
  prueba del holdout por estrategia y activo (la 34622), y esa regla no se toca. El tramo anterior al
  corte basta para saber si la ventaja aguanta una ejecución real.
- **Recomendación a Adrián (operar o no es suya):** si el acierto degradado queda por debajo del
  equilibrio, no operarla y parar su seguimiento.

### A3. Tokio

1. **Antes del corte, con contrato 4.**
   - La medida actual (`binaria-0e95112cd3e7de4f`) es del contrato 3, porque no tiene clave `contrato`.
     Las cifras de Codex son del 4, que excluye las barras de diferencial anómalo y da la tasa base
     (ADR-0061).
   - Se vuelve a medir antes del corte con `--contrato 4`, la misma regla sin tocar, y con la medida
     degradada de A1. Todo es tramo ya visto.
   - Si la degradada antes del corte ya cae por debajo del equilibrio, se recomienda **no abrir** el
     holdout.
2. **Permiso de Adrián** para abrir el holdout de USDJPY **para esta regla**.
   - El holdout de USDJPY no tiene ninguna apertura: la única registrada es la de AUDNZD.
   - Es una apertura (ADR-0003), queda en el registro y no se repite.
   - Que Codex respetó este corte es palabra de Codex (su inventario): sus guiones están fuera del
     repo y no se puede comprobar. Codex sí se saltó los cortes de AUDUSD, EURUSD y GBPUSD.
3. **El examen:** `uv run forja binaria --examen <medida del contrato 4> --candidatas 1`.
   - El umbral queda en 0,05: ADR-0061 divide entre las candidatas examinadas, no entre las buscadas.
   - **Alternativa para Adrián:** `--candidatas 21` (umbral 0,0024; con 65 % real, potencia del 31 %).
   - La medida degradada del holdout se apunta en la misma apertura.
4. **Si pasa:**
   - Sigue el seguimiento hacia delante. Hoy es con el contrato 3; activar el 4 es una tarea aparte.
   - `forja broker` compara el historial del bróker de Adrián con Dukascopy: el pago real y si entra al
     precio del fixing.
   - **Recomendación:** no operarla si el acierto degradado del holdout queda por debajo del
     equilibrio. El tamaño de la apuesta lo decide Adrián; Forja da lo esperado y la peor racha
     esperable, y nunca ejecuta.
5. **Si no pasa:** Tokio queda fuera y su seguimiento se para.

## Parte B: el fixing de Londres (solo si B2 lo permite)

### B1. Las hipótesis

| Id | Hipótesis | Fuente | Regla cerrada |
|---|---|---|---|
| L1 | **Reversión tras el fixing de Londres:** el movimiento de los 30 min previos al fixing de las 16:00 se deshace después | Evans (2014, documento de trabajo); Melvin y Prins (2015) | Signo del cambio de 15:30 a 16:00 Londres. Entrada en la apertura de las 16:05 Londres, después de la ventana de 5 min del fixing (desde 2015, de 15:57:30 a 16:02:30), en contra de ese signo. Binaria de 15 min; spot hasta las 16:35 |
| L2 | **Lo mismo, el último día hábil del mes**, cuando el flujo de cobertura es mayor | Melvin y Prins (2015) | L1 solo con `filtro.calendario` `habil_mes = -1`: el último día laborable (lunes a viernes) del mes, sin festivos británicos, porque Forja no tiene ese calendario |

- **Dos hipótesis × dos formas = cuatro pruebas,** con BH sobre las cuatro (la dependencia entre ellas
  es positiva, así que BH vale).
- **Sin lookahead:** la señal sale al cierre de la barra M5 que acaba a las 16:05 Londres y se entra
  en la apertura de la siguiente. El reloj es el de Londres, con su horario de verano. Los nodos ya
  existen: `filtro.horario` con reloj `londres`, `filtro.calendario` con `habil_mes`, `indicador.roc`,
  `logica.comparar` y `logica.hace_n`. Si hiciera falta uno nuevo, llega con su prueba de lookahead,
  su plantilla MQL, su golden y su paridad.
- **Fuera, respecto a la primera versión:**
  - El fixing de Tokio en los cruces de yen: se eligió después de ver USDJPY y está contaminado por la
    parte A.
  - La segmentación horaria de Ranaldo: no tenía una referencia que la distinga de la deriva.

### B2. Números y la puerta para construir (`docs/sesiones19/numeros.md`)

- **Lo ya mirado desde 2018, por activo:**
  - Del registro de Forja, cualquier prueba de selección que se solape con 2018 y el corte, de hora,
    sesión o sin familia, cuenta como mirada para L1 y L2 en ese activo. Las pruebas que son solo de
    calibración (señales barajadas) se cuentan aparte y no marcan, porque no enseñan cómo rinde
    ninguna regla.
  - De Codex (dato de su inventario), las reglas intradía M01–M16 e I1–I5 marcan EURUSD, GBPUSD,
    AUDUSD y XAUUSD, y las combinaciones de Tokio marcan USDJPY.
- **El universo:** las divisas del dólar con M1 (todas tienen datos desde 2003–2006 y corte registrado).
  Hasta 10 miembros, elegidos por una regla mecánica sin mirar resultados: los no mirados, ordenados
  por menor coste entre amplitud a las 16:00.
- **Coste frente a amplitud, sin signo**, solo con datos hasta el 2017-12-31: la media de |cambio| de
  16:05 a 16:35 frente al coste de ida y vuelta a esa hora (diferencial de la barra M1 más la comisión
  de ADR-0064). Si no llega a 1,5 veces el coste en ningún miembro, la forma spot de L1 y L2 sale antes
  de la matriz. Cada medida va al registro.
- **La puerta para construir:** con los miembros limpios y la duración real de su confirmación, la
  potencia frente a un efecto plantado del tamaño del publicado.
  - **Si ninguna forma de L1 o L2 llega al 50 % de potencia, la parte B no se construye**, y la fase
    cierra con la parte A.
  - Se dice con la cifra.

### B3. Si se construye: el método de la fase 18

- **Tramos:** descubrimiento hasta el 2017-12-31 y confirmación de 2018 al corte de cada activo. El
  holdout no se toca.
- **Las dos formas:**
  - **Binaria:** contrato 4 con pago del 80 %. Los contratos de los miembros se juntan como una
    cartera, se contrastan frente al equilibrio y frente a la tasa base (misma hora y mismo signo,
    ADR-0061), y siempre se mide la ejecución degradada de A1.
  - **Spot:** cartera como una cuenta (ADR-0063), con el límite al dólar y costes a esa hora.
- **Referencia:** la ventaja de L1 y L2 está en el signo, con la hora fija. Se usan los **signos
  barajados entre días dentro de cada activo**, que conservan la proporción de largos y cortos.
  - Las posiciones de 30 min apenas tienen deriva, pero la calibración comprueba que la referencia no
    es anticonservadora (el fallo del signo al azar en la fase 18).
  - Si lo es, se para y se pregunta.
  - En binaria, además, la tasa base de la misma hora y el mismo signo.
- **Calibración:** el descubrimiento se parte en 2011, con 200 semillas, por el umbral (≤1 % de
  rechazos a 0,01 y ≤5 % a 0,05), con efecto plantado y tabla de potencia.
- **Candidata si:**
  - en binaria: por encima del equilibrio en las dos mitades, q de BH < 0,10, y por encima del
    equilibrio con ejecución degradada;
  - en spot: Sharpe > 0,3 en las dos mitades, q < 0,10, coste < 15 % de la ganancia bruta y en
    positivo con el diferencial ×1,5.
- **Todo opcional:** Adrián elige una hipótesis, en una forma o en las dos, o ninguna. La elección se
  commitea antes de confirmar.
- **Confirmación, una vez.** Si se eligen las dos formas, cada una usa el umbral partido entre dos.
  - **Puerta binaria:** p < 0,01 frente al equilibrio, por encima con ejecución degradada y por encima
    de la tasa base.
  - **Puerta spot:** P1-a de la fase 18, con `forja fondeo` sobre FXIFY 5.000.
- **La CLI y el flujo intradía** se escriben solo si B2 da paso.

## Lo que hay que hacer, en orden

1. ADR-0066 y este plan, auditados y **aprobados por Adrián**, con las decisiones de abajo.
2. **A1:** la medida degradada, con pruebas primero, commiteada.
3. **A2:** AUDNZD degradada (descriptivo).
4. **A3:** Tokio con el contrato 4 y la degradada antes del corte. Si Adrián da el permiso, el examen.
5. **B2:** números y la puerta para construir.
6. Solo si B2 da paso: generador, medida binaria de cartera y flujo intradía, con pruebas primero;
   matriz y registro previo en un commit; tiempos, calibración y potencia; descubrimiento; elección;
   confirmación, una vez.

## Decisiones de Adrián

1. **El objetivo nuevo (ADR-0066):** primero una ventaja verificada, el millón sin fecha y ningún reto
   comprado sin ventaja.
2. **Permiso para abrir el holdout de USDJPY** para la regla de Tokio, una vez, después de A1 y del
   paso 1 de A3.
3. **El umbral del examen:** `--candidatas 1` (0,05, recomendado) o `21` (0,0024).
4. **La parte B:** L1 y L2, con la puerta de B2; o quitarla y cerrar la fase con la parte A.

## Quién hace qué

| Trabajo | Quién |
|---|---|
| El plan, ADR-0066, revisar lo entregado | Opus (coordinador) |
| Medida degradada, números de B2 y, si hay paso, el resto | Sonnet, con pruebas primero |
| Auditar antes de medir | auditor-hechos y auditor-diseno |
| Aprobar, el permiso del holdout, elegir qué confirmar | **Adrián** |

## Criterios de cierre

- [x] ADR-0066 y el plan aprobados, con las cuatro decisiones
- [x] Medida degradada con caso conocido, equivalencia sin retraso y prueba de lookahead, commiteada
  antes de abrir nada
- [x] AUDNZD degradada, con informe (`docs/fase19/parte-a.md`)
- [x] Tokio: contrato 4 y degradada antes del corte; examen hecho (o no autorizado o no recomendado),
  con informe
- [x] `docs/sesiones19/numeros.md` con lo ya mirado, el universo, coste frente a amplitud y la puerta
  de potencia
- [x] Si B2 da paso (solo L1 en binaria; Adrián decidió no construirla): registro previo antes de la primera medida, calibración, descubrimiento, elección
  y, si la hay, confirmación con sus puertas contestadas

## Resultado de la parte A (2026-11-24)

- **AUDNZD:** 60,5 % al precio exacto y 44,2 % con ejecución degradada antes del corte (lo hunde el
  diferencial). No operable según el criterio acordado.
- **Tokio:** holdout de USDJPY abierto una vez (prueba 263540). Superado al precio exacto: 64,4 % en
  146 contratos, p 0,019. Con ejecución degradada, 50,7 %: por debajo del equilibrio. No operable con
  ejecución manual normal; queda por comprobar la ejecución real del bróker (`forja broker` o la demo).
- Informe: `docs/fase19/parte-a.md`.

## Resultado de la parte B y cierre de la fase (2026-11-24)

- **B2** (`docs/sesiones19/numeros.md`): tres divisas limpias (USDCHF, USDCAD y NZDUSD), con 4,15 años
  de confirmación. Solo L1 en binaria pasa la puerta de potencia (89–99,7 % con un acierto del 60 %).
  L2 en binaria y las dos formas spot no la pasan (spot, 39 % con Sharpe 1,0).
- **Con ejecución degradada,** L1 en binaria necesitaría acertar la dirección un 61–67 % de las veces
  para no perder. **Adrián cierra la parte B sin construirla.** Ni el tramo de confirmación ni el
  holdout de estas divisas se han tocado.
- **La fase 19 se cierra:**
  - Forja mide la ejecución degradada de las binarias.
  - Las dos binarias con ventaja al precio exacto (Tokio y AUDNZD) no la sostienen con 1 minuto de
    retraso y medio diferencial.
  - No hay ninguna ventaja verificada que aguante una ejecución real, así que la fase 20 no va
    (ADR-0066).
- **Siguiente paso natural:** medir la ejecución real del bróker en Tokio (`forja broker` con el
  historial de Adrián, o la demo del bróker anotando la hora de entrada y el precio de ejercicio).

## Auditoría de la primera versión (2026-11-24)

Dos auditores (diseño; hechos) la revisaron. Lo que cambió:

- **Faltaba AUDNZD:** ya superó su holdout (prueba 34622). «Lo único con evidencia» era falso.
- **La ejecución degradada no existía y estaba prevista para después del examen:** pasa a ser lo
  primero, commiteada antes de abrir nada.
- **Contrato 3 frente a 4:** la medida de Tokio es del 3 y las cifras citadas, del 4. Se vuelve a medir
  con el 4 antes del corte.
- **S1 (Tokio en cruces de yen) fuera:** contaminada por la parte A.
- **S4 (Ranaldo) fuera:** su referencia era la propia regla, y sus ventanas no estaban cerradas.
- **El signo al azar** (que la fase 18 abandonó por anticonservador) pasa a signos barajados entre días,
  con la calibración como control.
- **El filtro de coste miraba resultados** (movimiento con signo): pasa a amplitud sin signo.
- **La parte B tenía muchas papeletas de no tener miembros limpios:** ahora hay una puerta de potencia
  antes de construir nada.
- **La ventana del fixing es de 5 minutos desde 2015:** la entrada pasa a las 16:05.
- **La expectativa de Tokio era alta:** de +15–20 % a +5–15 % por unidad. Contratos al año unificados
  en unos 51 (por calendario).
- **«Codex respetó el corte»** es palabra de Codex: dicho así.
- **Hechos comprobados:** el corte de USDJPY y que no tiene aperturas; la medida y su p previo; los
  nodos; que todos los pares tienen corte (no hace falta `asegurar_corte`); y la tabla de potencia
  (14 / 28 / 52 / 75 / 92 %).
