# Plan del objetivo 1 M: de retos de 5.000 a 1.000.000 de capital fondeado en un año

> **Histórico (ADR-0066, 2026-11-24):** tras las fases 17 y 18 sin ventaja, el objetivo se replantea:
> primero una ventaja verificada que aguante una ejecución real; el millón, sin fecha. Plan vigente:
> `docs/plan-fase-19.md`.

**Estado:** aprobado por Adrián (2026-11-16), junto con ADR-0062. Segunda versión. La primera versión pasó por dos auditores y no se aprobó; esta incorpora sus
correcciones (al final) y **no ha pasado una segunda vuelta**. Lo escribió el modelo que coordina
(Fable 5.2) en su último día, para que lo ejecuten Opus, Sonnet y Haiku sin él.

> **Orden:** primero se cierra la fase 15 (§8). Después, la fase 16, con su plan
> (`docs/plan-fase-16.md`) aprobado antes de programar. Una fase a la vez.

## 1. El objetivo, con su definición

- **Qué:** que la suma de los tamaños de las cuentas **fondeadas** llegue a **1.000.000 $**.
- **Con qué:** de su bolsillo, Adrián solo paga retos de cuentas de **5.000 $**. Los retos mayores
  se pagan con lo que cobren las cuentas fondeadas.
- **Cuándo:** antes del **2027-11-16**.
- **Con qué herramienta:** Forja busca y mide la estrategia, simula el reto, genera el EA y lleva
  la cuenta. Las compras de retos, las cuentas en las empresas y los cobros los hace Adrián: Forja
  no paga, no crea cuentas y no entra en ninguna web de bróker ni de fondeo.
- **No se cancela nada:** la fase 15 se cierra como está planificada (§8) y las binarias siguen.

## 2. La respuesta: ¿se puede en un año?

**La mecánica lo permite. Lo que falta es la estrategia, y hoy Forja no tiene ninguna que pase un
reto. Con lo que hay hoy, lo más probable es que no se llegue en un año.**

### 2.1 El dinero

Al final el dinero no es el límite; al principio sí. Según comparadores (pendiente de la tarea
F1), un reto de 5.000 cuesta entre 35 y 66 $ y uno de 100.000, unos 540 $; pasar retos por
1.000.000 cuesta unos 5.400 $ en cuotas si se pasan a la primera, y ese dinero sale de los cobros.
Pero una sola cuenta de 5.000 cobra tan poco (del orden de 100 a 200 $ por cobro) que la escalera
no arranca: por eso hacen falta varias cuentas al empezar. Ninguna empresa da 1 M a un operador de
golpe (FTMO y FundingPips, 400.000; The5ers, hasta 600.000 combinando programas), así que el millón
son **tres empresas a la vez**. Los planes de escalado internos (un 25 % más por ciclo) son de años.

### 2.2 La ventaja que hace falta

Simulación de la escalera (`docs/objetivo-1m/referencia/escalera.py`; su salida exacta está en
`salida.txt`, 2000 caminos por celda). Probabilidad de **tener 1 M fondeado y mantenerlo 20 días
hábiles**, con **190 días hábiles de operación**, que es lo que queda si las primeras cuentas se
compran en el mes 3:

| Cuentas de 5.000 al empezar | Bolsillo (media / percentil 90) | Sin ventaja | Sharpe 1 | Sharpe 1,5 | Sharpe 2 | Sharpe 3 |
|---|---|---|---|---|---|---|
| 1 | 50 a 100 $ / 120 $ | 0 % | 0 a 0,1 % | 0 a 1 % | 0 a 3 % | 0 a 12 % |
| 5 | 250 a 490 $ / 600 $ | 0 % | 0 a 2 % | 0 a 5 % | 1 a 9 % | 4 a 30 % |
| 10 | 460 a 970 $ / 1.200 $ | 0 a 1 % | 1 a 6 % | 1 a 13 % | 3 a 22 % | 15 a 50 % |
| 20 | 930 a 1.900 $ / 2.400 $ | 0 a 3 % | 2 a 13 % | 5 a 22 % | 9 a 37 % | 31 a 66 % |

- «Sharpe» es el anual **después de costes**. En cada celda, el primer número es con una
  volatilidad diaria del 1 % y el segundo con el 1,5 %. **No es una banda de incertidumbre: es
  cuánto riesgo se toma.** Con más riesgo se llega más veces y se quema la cuenta más veces.
- El bolsillo supone que, si mueren todas las cuentas, se vuelven a comprar las de 5.000 como
  mucho tres veces en total.
- «Tocar» 1 M algún día, sin exigir mantenerlo, sale un tercio más alto. Con 252 días (si hubiera
  estrategia hoy), aproximadamente el doble: con diez cuentas y Sharpe 2, del 14 al 44 %. Con 165
  días (si la búsqueda se alarga un mes), bastante menos: del 1 al 14 %.

Lo que dice la tabla:

1. **Con una cuenta de 5.000 no se llega.** Con diez o veinte a la vez, sí arranca.
2. **Hace falta un Sharpe real de 2 o más** para que sea una apuesta seria, y aun así queda por
   debajo del 40 %. Con Sharpe 1 es improbable.
3. **Sin ventaja no se escala,** aunque entre el 20 y el 45 % de los caminos cobre algo alguna vez.
   Comprar retos «a ver qué pasa» da cobros sueltos, no un millón.

### 2.3 Dónde está Forja hoy

- En spot, las 26 parejas de estrategia y activo medidas con la medida válida salen rechazadas, y
  ninguna con 2000 operaciones o más pasa de un profit factor de 1,04
  (`docs/fondeo/diagnostico.md`). Hay alguna con Sharpe de prueba de 0,9 en índices, rechazada por
  su racha de pérdidas o su profit factor.
- La única regla confirmada es binaria (AUDNZD M5), y ADR-0058 ya midió que no se traslada a una
  cuenta de MT5: su ventaja es de una opción sin diferencial y con pago fijo.
- El registro tiene más de 91.000 pruebas (2026-11-16). El histórico ya se ha mirado mucho.

### 2.4 La estimación, descompuesta (es mía, no una medida)

`P(llegar) = P(aparece una ventaja real de Sharpe 1,5 o más en tres meses) × P(llegar con ella en
los días que queden)`.

- **Primer factor: del 10 al 15 %.** Nada lo ha conseguido en 91.000 pruebas; el auditor de la
  fase 15 estimó en un 10 % o menos que una regla pública se confirme en spot; y las familias que
  se pueden generar por programa son las que ya fallaron en las fases 9, 12 y 13. Además, un
  Sharpe elegido entre miles de pruebas se encoge al operarlo: un 1,5 en la confirmación se parece
  más a un 1 en real.
- **Segundo factor: del 10 al 35 %,** con diez o veinte cuentas y riesgo alto (tabla de §2.2).

**Resultado: entre el 1 y el 5 %.** Podría subir hacia el 10 % solo si aparece una ventaja grande
antes de febrero. De los operadores que compran un reto, cobra alguna vez alrededor del 7 %; los
que llegan a un millón asignado son una fracción mínima de esos.

**Lo que la simulación no cuenta** (casi todo empeora): colas más gordas que la normal (el auditor
midió de 1 a 7 puntos menos); la pérdida diaria dentro del día; las reglas de consistencia y de
riesgo por operación; los topes por empresa (la simulación permite más cuentas de 200k de las que
una empresa da); que una empresa niegue un cobro o cierre; las comisiones y diferenciales de cada
empresa, distintos de los de los datos; y que una estrategia de 150 operaciones al año no gana un
poco cada día, sino a saltos. A favor, poco: no devuelve la cuota con el primer cobro.

## 3. Lo que depende de las empresas y está sin verificar

La tabla de §2.2 vale **solo si** las empresas permiten: (a) varios retos de 5.000 a la vez con
las mismas operaciones; (b) operar lo mismo en tres empresas; (c) usar un EA; y (d) clientes del
país de residencia de Adrián, con sus métodos de cobro. Si alguna respuesta es «no», no se disimula
ni se camufla (ADR-0020): o está permitido y se declara, o no se hace, y se rehace §2.

| Dato (2026-11-16, de comparadores; lo verifica F1) | Valor |
|---|---|
| Reto de 5.000, 2 fases (The5ers High Stakes) | 35 a 39 $; fase 1 del 8 o el 10 %, fase 2 del 5 %; diaria 5 %, máxima 10 %; reparto 80 %; cobro cada 14 días |
| Reto de 5.000, 1 fase | FundingPips 66 $ (objetivo 12 %); Blue Guardian 46 $; The5ers 52 $ (10 %, máxima 6 %) |
| FTMO | Mínimo 10.000; 100.000 en 2 fases, unos 540 €; 10 %, diaria 5 %, máxima 10 %; primer cobro a los 14 días |
| Tope por operador | FTMO 400.000; FundingPips 400.000; The5ers hasta 600.000; Alpha Capital 300.000 |
| Estadísticas del sector | Pasa el reto del 5 al 14 %; cobra alguna vez cerca del 7 %; el cobro medio es un 4 % de la cuenta |

Perfiles ya en Forja: `docs/fondeo/perfiles/` (FTMO 1 y 2 fases 100k, FundedNext 25k, FXIFY 100k,
The5ers High Stakes 100k) y `docs/fondeo/perfil-generico-2-fases.json`.

## 4. Las fases (una a la vez; cada una con su plan aprobado antes de programar)

| Fase | Qué hace | Entra si |
|---|---|---|
| **15** | Cerrar el banco de reglas y la campaña binaria (§8) | Ya aprobada |
| **16. Preparación** | F0 y F1 (las reglas reales de las empresas), la puerta P0, y el **plan de la campaña spot** | Adrián aprueba este documento y ADR-0062 |
| **17. Campaña spot** | Reglas generadas por programa, medidas con descubrimiento, confirmación y lotes exactos | Su plan aprobado |
| **18. Escalera y reto** | `forja escalera`, el riesgo por fase, y la cartera (con su propio ADR) | La fase 17 deja candidatas (puerta P1) |
| **19. Operación** | Examen del holdout, EA, demo y diario | Permiso de Adrián para cada paso |

`forja escalera` no va antes de la puerta P1: hasta entonces basta el guion de referencia, y el
cupo se gasta en lo único que falta, que es la ventaja.

### 4.1 De dónde puede salir la ventaja (fase 17)

- **Reglas generadas por programa:** familias con sus parámetros (cruces de medias, rupturas de
  canal, reversión por bandas, filtros de sesión y de régimen). No tienen la fecha de publicación
  en contra, como las del banco de la fase 15, **pero no son nuevas**: son públicas desde hace
  décadas, y el tramo de confirmación ya se miró en las campañas de las fases 9, 12 y 15. El plan
  de la fase 17 tiene que decir cuántas pruebas lleva acumuladas el registro sobre ese tramo y ese
  activo, y cómo lo descuenta (un listón más alto, o confirmar solo en el tramo posterior al
  último uso).
- **Qué clase de estrategia sirve para un reto** (lo que enseñó la fase 14): que opere a menudo
  (más de 150 operaciones al año), con stop de varias veces el diferencial, en activos baratos
  (EURUSD, USDJPY, GBPUSD, oro, índices de EE. UU. en su sesión), en M15 o H1. Fuera: las diarias de
  un solo lado en índices y las de stop de pocos diferenciales.
- **Cuántas pruebas caben** (auditor de método; confirmación de unos 7,6 años, potencia del 80 %):

  | Pruebas en la campaña | Sharpe real que se puede ver |
  |---|---|
  | 100 | 1,5 |
  | 1.000 | 1,7 |
  | 10.000 | 1,9 |

  Con miles de pruebas, un Sharpe real de 1 no se ve. La campaña tiene que ser **pequeña y
  elegida**, o en dos etapas (confirmar solo las pocas que sobrevivan al descubrimiento).
- **La cartera de reglas mediocres** es la vía más realista hacia un Sharpe alto, pero menos de lo
  que parece: diez reglas de Sharpe 0,6 dan 1,9 solo si no se parecen en nada; con una correlación
  de 0,1 dan 1,4 y con 0,2, 1,1. Y `forja cartera-fondeo` hoy solo admite de 2 a 4 miembros ya
  validados uno a uno. Montar carteras de reglas que no pasan solas necesita **su propio ADR**
  (cómo se valida y qué pasa con el holdout, que hoy es por activo). Va en la fase 18.
- **AUDNZD en spot:** ya contestado (ADR-0058). No es una tarea.

## 5. Calendario y puertas

| Cuándo | Qué | Puerta |
|---|---|---|
| Hasta 2026-11-23 | Cerrar la fase 15 | — |
| Hasta 2026-11-30 | Fase 16: F0, F1 | **P0:** ¿las empresas permiten lo de §3? Si no, se rehace §2 |
| Diciembre | Plan de la fase 17: escrito, auditado tres veces y aprobado | — |
| Enero | Campaña spot | **P1 (2027-01-31)** |
| Febrero | Si P1 no se cumple: una sola ampliación, fijada **antes** de ver P1 | **P1b (2027-02-28)** |
| Marzo | Fase 18 y 19: escalera, examen, EA y demo | **P2:** la demo ejecuta lo mismo que el motor |
| Desde marzo o abril | Primeras cuentas de 5.000 | **P3:** primer cobro |
| Hasta 2027-11-16 | Escalera | Objetivo |

- **P1:** al menos una estrategia que `forja fondeo` dé por **apta** con el perfil real de una
  empresa (el de F1) y cuyo Sharpe de la confirmación, **recortado al 60 %**, dé en el guion de la
  escalera, con los días que queden, una probabilidad de llegar que Adrián considere suficiente
  (decisión 5 de §7). Es un criterio comprobable; «Sharpe alto» a secas no lo es.
- **P1b:** la ampliación (qué familias nuevas y cuántas pruebas añade) queda escrita antes de abrir
  los resultados de P1. Cada ronda nueva sobre el mismo tramo gasta la confirmación.
- **P2:** paridad de ejecución, operación a operación, entre la demo, el Strategy Tester y el
  motor (señales, entradas, y que el diferencial real no supere el supuesto). Dos semanas de demo
  son unas seis operaciones: no miden el rendimiento.
- **Si en P1b no hay nada:** el objetivo de un año se da por no alcanzable y se replantea con
  Adrián (más plazo, u otro escalón: una cuenta de 100.000 cobrando).

**Reglas de parada una vez se compra** (recomendación; las fija Adrián antes de la primera
compra): un tope de bolsillo; parar si se gasta sin un cobro; parar las compras si la estrategia se
desvía de lo medido; y revisar el objetivo si a mitad de plazo no hay 100.000 fondeados.

## 6. Las tareas de la fase 16, listas para encargar

Todas siguen `CLAUDE.md`: primero las pruebas, commits pequeños en español, todo al registro,
costes activos, sin lookahead, sin abrir un holdout sin permiso.

### F0. El modelo de datos de una empresa (Sonnet, medio día)
- **Por qué:** `PerfilProp` (`core/propfirm/__init__.py`) no admite campos nuevos (`extra =
  "forbid"`) y su contenido entra en la identidad de pruebas ya registradas
  (`core/flujos/cartera_fondeo.py`). **No se toca.**
- **Hace:** un modelo aparte, `PerfilEmpresa`, que contiene un `PerfilProp` por programa y añade:
  precio, tope por operador, número de cuentas a la vez, frecuencia de cobro, devolución de la
  cuota, reglas de consistencia, riesgo máximo por operación, si la pérdida es sobre saldo o
  equity, si permite EA, noticias y fin de semana, copia entre cuentas propias y entre empresas,
  países admitidos, comisión por lote y diferencial típico, y la URL y la fecha de cada dato.
- **Pruebas primero:** una que valide **todos** los JSON de `docs/fondeo/empresas/`; otra que
  compruebe que la huella de los cinco perfiles actuales no cambia.
- **Bien hecho si:** esas dos pruebas, la batería, `ruff` y `mypy core` pasan.

### F1. Las reglas reales de las empresas (Haiku, 1 día; revisa Sonnet)
- **Hace:** para The5ers, FTMO, FundingPips, FundedNext, Blue Guardian y Alpha Capital, lee la
  página oficial de reglas y de precios y rellena un `PerfilEmpresa`. Solo lectura, una página cada
  vez, sin cuenta y sin aceptar nada. Si los términos de una web prohíben el acceso automatizado, no
  se lee: se anota y Adrián copia esos datos a mano.
- **Entrega:** `docs/fondeo/empresas/<empresa>.json` y `docs/fondeo/empresas.md` con la tabla de
  §3 rehecha, cada cifra con su URL y su fecha. Lo que no se pueda leer va como «sin verificar».
- **Bien hecho si:** la prueba de F0 pasa y un auditor de hechos comprueba diez cifras al azar
  contra su URL.
- **Nota:** la especificación (§12) dice que las reglas de empresas reales las copia el usuario;
  ADR-0062 recoge esta excepción.

### P0. La puerta (la decide Adrián con `docs/fondeo/empresas.md` delante)
Las cuatro preguntas de §3, por empresa. Con las respuestas se vuelve a pasar el guion de
referencia con los topes reales y se actualiza §2.

### El plan de la fase 17 (Opus lo escribe; hechos, método y diseño lo auditan; Adrián lo aprueba)
Debe fijar, antes de medir: las familias y sus rejillas, con el número total de pruebas escrito;
activos y temporalidades; la salida (stop y objetivo en ATR, o por tiempo); la referencia de
ADR-0005; descubrimiento y confirmación; cómo descuenta lo ya mirado del tramo de confirmación;
el p-valor por remuestreo en bloques; la calibración plantando el efecto en los precios; lotes
exactos; la tabla de potencia **antes** de abrir resultados; y qué es una candidata. Lo ya fijado
está en `docs/plan-fase-15.md` («Lo que queda fijado para la fase 16») y en su auditoría.
**Criterio de éxito:** la campaña completa con su informe, salga lo que salga.

### Para las fases 18 y 19 (se detallan en su plan, cuando toque)
- **`forja escalera`:** reproduce `salida.txt` celda a celda (tolerancia de tres errores estándar)
  y añade lo que el guion no tiene: operaciones reales remuestreadas, topes por empresa, días
  mínimos, pérdida diaria dentro del día, reglas de consistencia, comisiones. Pruebas que no pueden
  faltar: el dinero se conserva (cuotas y cobros contra la caja, sin caja negativa); ninguna
  decisión de compra usa datos del día siguiente; con Sharpe 0 y las reglas reales, el neto
  esperado no es positivo; con Sharpe 0, volatilidad del 1,5 % y veinte cuentas, la probabilidad de
  1 M queda por debajo del 5 %; determinismo con semilla y con distinto número de procesos.
- **El riesgo por fase:** se elige en un tramo y se mide en otro; `forja propfirm` hoy elige el
  factor con los mismos días con que lo evalúa.
- **Operación:** examen del holdout (una vez por estrategia y activo, con permiso), EA con el
  generador y paridad, demo en MT5 (cuenta 115035362, con permiso por EA), y
  `docs/objetivo-1m/diario.md` con una fila por cuenta.

## 7. Decisiones que son de Adrián

1. **Qué cuenta como éxito:** tocar 1 M un día o mantenerlo. El plan usa «mantenerlo 20 días».
2. **Cuántas cuentas de 5.000 al empezar** (y si prefiere una de 25.000 o 50.000, que en la
   simulación se comporta igual que cinco o diez de 5.000 y cuesta algo menos; las pequeñas ayudan
   con los topes por empresa, y estorban por el lote mínimo).
3. **El tope de dinero de su bolsillo** y si se recompra cuando mueren todas.
4. **Operar lo mismo en tres empresas,** con el riesgo de condiciones y de cobro que eso trae.
5. **El riesgo** (del 16 al 24 % de volatilidad anual) y la probabilidad mínima que pide en P1.
6. **Qué empresas entran.**
7. **El reparto del cupo** entre esto, las binarias y el resto de Forja.
8. **Quién lleva el diario** de cuentas y cobros (el plan supone que él).
9. **No comprar retos antes de tener la estrategia** es una recomendación, no una regla: el dinero
   es suyo.

## 8. Lo que queda de la fase 15 (para quien siga mañana)

Estado al escribir esto: banco congelado (`dfe857d`, 24 fichas, 39 reglas), matriz fijada y
registro previo (`d42d775`, 4390 pruebas), calibración real en marcha.

1. **Calibración:** `docs/banco/calibracion.json`. Criterio: como mucho 1 de las 20 pasadas al azar
   con alguna confirmada o candidata. Si no se cumple, **no se mide**. (Con un método correcto y un
   5 % de falsos positivos, ese criterio falla una de cada cuatro veces por azar: si salen 2 de 20,
   se repite con otras 20 semillas escritas antes de correr; si vuelve a fallar, se para y se
   avisa.) Para reanudar: `uv run forja banco-campana calibrar azar --workers 4` y luego
   `uv run forja banco-campana calibrar plantada --workers 4`.
2. **Campaña:** `uv run forja banco-campana medir --workers 4` (reanudable). No abre ningún holdout.
3. **Informe:** `uv run forja banco-campana informe` → `docs/banco/campana-binaria.md`.
4. **Lo esperable:** que nada pase el listón. Lo que pase es una hipótesis para seguimiento, no una
   confirmación: por su fecha de publicación, ninguna regla del banco puede confirmarse en el
   histórico. Las candidatas necesitan el permiso de Adrián para el examen.
5. **Cierre:** `uv run pytest`, `uv run ruff check . && uv run mypy core`, marcar en §15 de la
   especificación los criterios cumplidos (el PDF y QuantConnect quedan aplazados y se dice),
   cerrar `docs/plan-fase-15.md` y fusionar en `main` en local.
6. **Pendiente anotado:** habilitar el seguimiento con el contrato 4 (definir lo exigido de la
   prueba de Wald) y la convención de hora de los EA que miran `Hour()` dentro de la barra.

## 9. Quién hace qué sin Fable

| Papel | Modelo | Qué hace |
|---|---|---|
| Coordinador | Opus (la sesión principal) | Escribe los planes de fase, reparte, revisa lo entregado y decide lo que no puede decidir un modelo pequeño |
| Programador | Sonnet | Pruebas primero y luego código; un encargo, un informe con lo que no comprobó |
| Ejecutor | Haiku | Lanza lotes, transcribe cifras, lee las webs de las empresas |
| Auditor de hechos | Haiku (`auditor-hechos`) | Cada cifra de cada propuesta contra el repo y el almacén |
| Auditor de método | Sonnet (papel en `.claude/agents/auditor-metodo.md`) | Lookahead, estadística y fugas del holdout, **antes de cada medida** |
| Auditor de diseño | Opus (`auditor-diseno`), en otra sesión sin el contexto del plan | Abogado del diablo de cada plan y cada ADR |

- Nada se da por verificado sin su auditoría (`docs/auditores.md`). En esta fase, los auditores
  encontraron errores en todas las propuestas del coordinador, incluida esta.
- El cupo cortó el trabajo seis veces: los lotes largos se lanzan con órdenes reanudables y en
  segundo plano, y cada encargo cabe en una sesión.
- Si algo no se puede cumplir, se para y se pregunta a Adrián. No se rebaja un criterio para que
  algo pase.

## 10. Lo que puede tumbar el objetivo

- **No aparece la ventaja.** Es lo más probable. Lo miden P1 y P1b.
- **Sobreajuste:** lo elegido entre miles de reglas parece mejor de lo que es. Por eso el recorte
  del 60 %, la confirmación única, el holdout y la demo.
- **La empresa** cambia las reglas, niega un cobro o cierra (entre 2024 y 2025 cerraron de 80 a
  100). Por eso tres empresas y cobrar cada vez que se pueda.
- **Cuentas iguales:** todas operan lo mismo; una mala racha las quema a la vez.
- **Operabilidad:** en una cuenta de 5.000 el lote mínimo pesa (fase 14).

Resultados sobre datos pasados.

## Auditoría de la primera versión (2026-11-16)

**Diseño (Opus): no aprobable tal cual; aprobable con cambios.**
- La tabla suponía 252 días de operación y el calendario deja unos 190: rehecha.
- La estimación «del 3 al 10 %» no estaba justificada y quedaba alta: descompuesta, del 1 al 5 %.
- Todo dependía de operar lo mismo en diez cuentas y tres empresas sin saber si se permite:
  añadida la puerta P0.
- Chocaba con «una fase a la vez» y no decía qué se puede hacer antes de aprobar: fases 16 a 19,
  ADR-0062 y el aviso del principio.
- `forja cartera-fondeo` no hace lo que el plan le atribuía; la cartera necesita su ADR.
- La simulación recompraba sin límite y contaba como éxito tocar 1 M un día: tope de tres rondas y
  «mantener 20 días».
- Decisiones que el plan tomaba por Adrián: pasadas a §7.

**Método y hechos (Sonnet): aceptar con cambios.**
- La tabla coincidía con lo que dan los guiones y la mecánica no tiene lookahead ni dinero gratis.
- Con diez cuentas y riesgo alto, «sin ventaja» no es cero (4 % de tocar 1 M en 252 días): añadida
  la columna.
- Colas gordas: de 1 a 7 puntos menos. Retener el 20 % no cambia nada.
- «Diez reglas de Sharpe 0,6 dan 2» solo con correlación cero: corregido con su tabla.
- AUDNZD en spot ya estaba contestado en ADR-0058: quitado como tarea.
- `PerfilProp` no admite lo que pedía F1: añadida F0.
- El registro tiene 91.165 pruebas, no 77.000; son 24 fichas y 39 reglas de 235 ficheros.

**Sin comprobar:** los datos de las empresas (F1), las correlaciones reales entre reglas, el
efecto de la pérdida diaria dentro del día, y esta segunda versión, que no ha vuelto a auditarse.
