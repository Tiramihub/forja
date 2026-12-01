# ADR-0073: dos veredictos por estrategia, dinero propio y fondeo

**Fecha:** 2026-12-01. **Estado:** aceptada (Adrián la aprobó el 2026-12-01, con sus cinco decisiones).
Segunda versión, tras la auditoría de diseño y la de hechos. Cambia ADR-0005 y ADR-0058.

**Contexto.**
- **ADR-0005 veta** toda estrategia de un solo lado que no gane con t ≥ 2 a «entrar todos los días a la
  misma hora con las mismas salidas». Si no gana, el veredicto es «deriva del activo». Los gemelos
  estratificados por trimestre (la fila «Contra el azar») también descuentan la deriva.
- **La objeción de Adrián** (durante la fase 22; la fase 23 la dejó para un ADR propio, decisión 3):
  con el dinero de una cuenta de fondeo no tiene sentido pedir que la regla gane a comprar el activo.
  - Ese dinero no se usa para comprar el activo como inversión.
  - Si la regla gana dinero en la cuenta, le sirve, aunque una parte venga de la subida.
- **Lo que la objeción acierta:** en fondeo la pregunta no es si la regla gana más que la deriva.
  La pregunta es **si la regla pasa el reto y conserva la cuenta**.
- **Lo que la auditoría añadió:**
  - **Ganar «frente a cero» no prueba nada en un activo que sube:** lo pasa cualquier compra que pase
    suficiente tiempo en el mercado.
  - **En una cuenta de fondeo también se puede comprar y mantener,** con un CFD y pagando el swap. Lo
    que lo impide son las reglas de pérdida.

  Por eso la referencia en fondeo no es cero. Es **la misma exposición sin la regla, bajo las mismas
  reglas del perfil**. Si comprar a ciegas pasa el reto igual de bien, la regla no aporta nada que no
  dé una exposición fija.
- **El cripto de la fase 23 no se puede operar en fondeo con esos costes.** Se mide con los de Binance.
  Según el propio plan, FXIFY da el cripto como CFD, sin diferencial ni swap publicados.

**Decisión.**
- **Dos veredictos con la misma medida:** las mismas operaciones y la misma semilla.
  - **Dinero propio:** como hasta ahora. El control de beta (ADR-0005) y los gemelos vetan.
  - **Fondeo:** las dos capas se calculan y se publican, pero no vetan por rentabilidad. En su lugar
    se pide lo siguiente.
- **Lo que exige el veredicto de fondeo,** todo a la vez:
  - **Costes de fondeo.** El diferencial y la comisión de la ficha CFD del activo, con su swap, y con
    swap cero como cota (ADR-0065). Sin ficha, «fondeo: no evaluable».
  - **Que aporte algo frente a la exposición ciega.** Se simula el reto (ADR-0058) para la regla y
    para sus gemelos, con la misma dirección y el mismo tiempo en el mercado. La regla debe mejorarlos
    en lo que decide el reto:
    - la probabilidad de pasarlo;
    - y la de no romper la regla diaria ni la total.

    Debe quedar por encima del percentil 95 de los gemelos en al menos una de las dos, y no por debajo
    de su mediana en la otra.
  - **Ganancia propia, bien medida.** Media de los retornos diarios de la cuenta positiva con t ≥ 2,
    por activo, con Newey-West (retardo de al menos la duración media) o bootstrap por bloques.
    Deflated Sharpe ≥ 0,95 sobre retornos diarios, con el número de pruebas del registro. No vale la
    t por operación: las operaciones se solapan y se correlacionan.
  - **Que no dependa de la subida.**
    - Se toman los meses contrarios a su lado: para un largo, los meses en que comprar y mantener el
      activo fue negativo. Se definen de forma mecánica, sin elegir.
    - Hace falta un mínimo de 12 meses contrarios y 30 operaciones en ellos. Si no se llega, «sin
      evidencia» y no es apta.
    - En esos meses, el resultado medio no puede ser significativamente negativo, con la misma t
      robusta.
    - Y la máxima caída en ellos queda dentro del límite total del perfil.
  - **Lo mismo que el dinero propio en lo demás:**
    - positiva fuera de muestra;
    - factor de beneficio con costes > 1,2;
    - más de 100 operaciones;
    - el original no mira el futuro.
- **Se publica siempre, al lado de cada resultado:**
  - la beta frente al activo;
  - comprar y mantener en el mismo periodo;
  - el tiempo en el mercado;
  - qué parte de la ganancia explica la deriva.
- **Contra la elección a posteriori:**
  - **Uso declarado.** Cada estrategia declara su uso (dinero propio o fondeo) en el registro previo,
    antes de medir, y solo cuenta ese veredicto. Del otro se informa, pero no decide nada.
  - **Falsos positivos.** El «azar esperado» de cada tabla se calcula con un nulo que tenga deriva
    (gemelos o rotación), no con un nulo de cero.
  - **Calibración.** La deriva plantada (ADR-0005, punto 5) se amplía al veredicto de fondeo. En una
    serie con tendencia y con un tramo bajista, las reglas sin ventaja tienen que salir aprobadas como
    mucho un 5 % de las veces. Hasta que no pase, el veredicto de fondeo no se emite.
  - **Holdout.** El veredicto declarado es el que decide el examen (ADR-0027: una apertura por
    estrategia y activo). La apertura informa de los dos, pero no se repite con el otro.
- **El veredicto global (§9, punto 10) se calcula por uso.** En el de fondeo, el control de beta y «Contra el
  azar» son informativos y entran los criterios de arriba. Así, «apta» (ADR-0058) y `forja fondeo`
  (ADR-0060) usan el veredicto de fondeo.
- **Alcance:** solo las reglas de un solo lado. Las referencias de dos lados no cambian: el signo al
  azar (ADR-0065) y los signos barajados (ADR-0066).

**En la fase 23.** El cripto no es fondeable con ficha, así que no hay veredicto de fondeo. Las 48 se
miden con el veredicto de dinero propio, con el veto, como está aprobado. Además se publican las
columnas descriptivas: beta, comprar y mantener, tiempo en el mercado y parte explicada por la deriva.
El veredicto de fondeo se estrena en la fase 24, con un activo fondeable que tenga ficha (oro,
índices).

**Consecuencias.**
- **ADR-0005 y ADR-0058** llevan la nota del cambio.
- **CLAUDE.md** dice: «Toda estrategia de un solo lado pasa el control de beta (ADR-0005) antes de
  cualquier veredicto». Se propone: «… pasa el control de beta (ADR-0005), que veta el veredicto de
  dinero propio; en el de fondeo se publica y lo sustituyen los criterios de ADR-0073». Es una regla
  «que nunca se rompe»: la cambia solo Adrián.
- **La especificación marca el cambio en:**
  - §9: las viñetas de ADR-0005 y ADR-0055, y la tabla de umbrales, con filas para el fondeo;
  - §9, punto 10: el veredicto por uso;
  - §12: el criterio «apta» y `forja fondeo`;
  - §14: la calibración de la deriva plantada en fondeo.
- **El plan de la fase 23** solo añade las columnas descriptivas. Su umbral de «destaca» no cambia:
  sigue con el percentil 95 de los gemelos y el control de beta.
- **Hay código nuevo,** que se hace en la fase 24 con su plan:
  - la t robusta sobre retornos diarios;
  - la simulación del reto para los gemelos;
  - los meses contrarios;
  - la calibración.
- **Una regla de fondeo cobra deriva** cuando sus gemelos casi la igualan. El informe lo dice una vez,
  junto a la beta.

## Decisiones de Adrián (aprobadas el 2026-12-01)

1. **Los dos veredictos** con la referencia de fondeo frente a la exposición ciega bajo las reglas del
   reto, y no frente a cero.
2. **Los umbrales del fondeo:**
   - percentil 95 de los gemelos en pasar o en no romper;
   - t ≥ 2 robusta;
   - Deflated Sharpe ≥ 0,95;
   - 12 meses contrarios y 30 operaciones;
   - caída en los meses contrarios dentro del límite del perfil.
3. **El uso se declara** en el registro previo y solo cuenta ese veredicto.
4. **En la fase 23,** solo las columnas descriptivas; el veredicto de fondeo, desde la fase 24.
5. **El texto nuevo de CLAUDE.md.**

## Auditoría de la primera versión (2026-12-01)

- **Hechos:**
  - la significación está en §9, no en §8;
  - el umbral de «destaca» incluye el percentil 95 de los gemelos.
- **Diseño:**
  - ganar «frente a cero» no prueba nada en un activo que sube: ahora se compara con la exposición
    ciega bajo las reglas del reto;
  - los costes de Binance no son de fondeo: ahora, la ficha CFD con swap, o «no evaluable»;
  - el criterio de los años bajistas era laxo y manipulable:
    - se reducía a un solo año;
    - pasaba sin operar;
    - se fiaba de la suerte;

    ahora usa meses contrarios, con mínimos, la t robusta y la caída del perfil;
  - dos veredictos con regla O inflaban los falsos positivos: ahora el uso se declara antes y el nulo
    tiene deriva;
  - la t por operación ignora el solapamiento: ahora es sobre retornos diarios;
  - chocaba con ADR-0058 y ADR-0060 y con el veredicto global: ahora es por uso;
  - el holdout no decía qué veredicto decide: ahora decide el declarado;
  - «spot» ya significa otra cosa en Forja: ahora se dice «dinero propio»;
  - el segundo umbral en la fase 23 no servía, porque el cripto no es fondeable: ahora solo columnas
    descriptivas.
