# Plan del objetivo 1 M: de retos de 5.000 a 1.000.000 de capital fondeado en un año

**Estado:** borrador (2026-11-16), pendiente de que lo apruebe Adrián. Escrito por el modelo que
coordina (Fable 5.2) en su último día; está pensado para que lo ejecuten Opus, Sonnet y Haiku sin
él. La auditoría de este documento está al final.

## 1. El objetivo, con su definición

- **Qué:** que la suma de los tamaños de las cuentas **fondeadas** (reto pasado, cuenta activa)
  llegue a **1.000.000 $**.
- **Con qué:** Adrián solo pone de su bolsillo retos de cuentas de **5.000 $**. Todo lo demás (los
  retos de 25k, 100k, 200k) se paga con lo que cobren las cuentas fondeadas.
- **Cuándo:** antes del **2027-11-16**.
- **Con qué herramienta:** Forja. Forja busca y mide la estrategia, simula el reto, genera el EA y
  lleva la cuenta. Las compras de retos, las cuentas en las empresas y los cobros los hace Adrián:
  Forja no paga, no crea cuentas y no entra en ninguna web de bróker o de fondeo.
- **No se cancela nada:** la fase 15 se cierra como está planificada (§8) y las binarias siguen.

## 2. La respuesta corta: ¿se puede en un año?

**La mecánica sí lo permite. Lo que falta es la estrategia, y hoy Forja no tiene ninguna que pase
un reto.**

**El dinero no es el límite.** Un reto de 5.000 cuesta entre 35 y 66 $ y uno de 100.000, unos
540 $. Pasar retos por 1.000.000 en total cuesta unos 5.400 $ en cuotas si se pasan a la primera, y
ese dinero sale de los cobros. Ninguna empresa da 1 M a un operador de golpe (FTMO, 400.000 entre
todas sus cuentas; FundingPips, 400.000; The5ers, hasta 600.000 combinando programas), así que el
millón son **tres empresas a la vez**. Los planes de escalado de cada empresa son lentos (un 25 %
más cada varios meses) y no sirven para un año.

**El límite es la ventaja.** Simulación de la escalera (2000 a 3000 caminos por celda; reto de dos
fases del 10 % y el 5 %, pérdida máxima del 10 %, reparto del 80 %, cobro cada dos semanas; con lo
cobrado se compra siempre el reto más grande que se pueda pagar):

| Cuentas de 5.000 al empezar | Bolsillo de Adrián | Sharpe 1 | Sharpe 2 | Sharpe 3 |
|---|---|---|---|---|
| 1 | 40 a 100 $ | 0 a 3 % | 1 a 18 % | 10 a 48 % |
| 5 | 200 a 480 $ | 1 a 9 % | 8 a 35 % | 33 a 70 % |
| 10 | 430 a 970 $ | 4 a 18 % | 19 a 51 % | 54 a 84 % |
| 20 | 850 a 1.830 $ | 9 a 30 % | 34 a 65 % | 71 a 91 % |

Cada celda es la probabilidad de llegar a 1 M fondeado en 12 meses; el primer número es con una
volatilidad diaria del 1 % y el segundo con el 1,5 %. «Sharpe» es el anual, **después de costes**.

Tres cosas que dice la tabla:

1. **Con una sola cuenta de 5.000 no se llega** salvo con una estrategia extraordinaria: lo que
   cobra una cuenta de 5.000 (unos 200 $ por cobro) hace la escalera demasiado lenta. Con **diez
   cuentas de 5.000 a la vez** (unos 400 a 600 $) la escalera arranca como si fuera una de 50.000.
   Sigue siendo «solo cuentas de 5.000».
2. **Hace falta un Sharpe de 2 o más después de costes** para que sea una apuesta razonable (del 19
   al 51 % con diez cuentas). Con Sharpe 1 es improbable; con Sharpe 0 (sin ventaja) es casi cero.
3. **Sin ventaja, a veces se cobra, pero no se escala:** con riesgo alto y sin ventaja, hasta el
   60 % de los caminos cobra algo alguna vez, y casi ninguno pasa de una cuenta de 5.000.

**Dónde está Forja hoy.** 77.000 pruebas en el registro. En spot, las 26 parejas de estrategia y
activo medidas con la medida válida salen rechazadas y ninguna con muestra grande pasa de un
profit factor de 1,05 (`docs/fondeo/diagnostico.md`). La única regla confirmada es binaria
(AUDNZD M5) y una empresa de fondeo no opera binarias. O sea: **hoy el Sharpe disponible en spot
es cero.**

**Mi estimación, que no es una medida:** con lo que hay hoy, llegar a 1 M en 12 meses tiene una
probabilidad de entre el 3 y el 10 %. Depende casi por entero de que en los próximos dos o tres
meses aparezca una estrategia (o una cartera de varias) con Sharpe de 1,5 a 2 fuera de muestra. Si
aparece, la tabla de arriba manda. El plan está hecho para averiguarlo rápido y barato, y para no
gastar en retos antes de tiempo. Los datos del sector dan la medida de lo difícil que es: pasa el
reto entre el 5 y el 14 % de los que lo compran y cobra alguna vez alrededor del 7 %.

**Lo que la simulación no cuenta** (todo empeora el resultado): rentabilidades con colas más gordas
que la normal; las reglas de consistencia y de riesgo por operación de cada empresa; que una
empresa niegue un cobro o cierre; el deslizamiento real; que las cuentas de un mismo operador con
operaciones idénticas en dos empresas pueden estar prohibidas en alguna. La tarea E1 las mete.

## 3. Los datos de las empresas (2026-11-16, sin verificar en sus webs oficiales)

Sacados de comparadores y de blogs de las propias empresas con una búsqueda; **la tarea F1 los
verifica uno a uno en la página oficial antes de usarlos**.

| Dato | Valor encontrado |
|---|---|
| Reto de 5.000, 2 fases (The5ers High Stakes) | 35 a 39 $; fase 1 del 8 o el 10 %, fase 2 del 5 %; pérdida diaria 5 %, máxima 10 %; reparto 80 %; cobro cada 14 días |
| Reto de 5.000, 1 fase | FundingPips 66 $ (objetivo 12 %); Blue Guardian 46 $; The5ers 52 $ (objetivo 10 %, pérdida máxima 6 %) |
| FTMO | Tamaño mínimo 10.000; 100.000 en 2 fases, unos 540 €; objetivo 10 %, diaria 5 %, máxima 10 %; primer cobro a los 14 días |
| Tope por operador | FTMO 400.000; FundingPips 400.000; The5ers hasta 600.000 combinando programas; Alpha Capital 300.000 |
| Escalado dentro de la empresa | FTMO: +25 % del saldo por ciclo con un 10 % de beneficio, hasta 2 M; FundingPips hasta 2 M; The5ers hasta 4 M. Lento: años |
| Estadísticas del sector | Pasa el reto del 5 al 14 %; cobra alguna vez cerca del 7 % de los compradores; el cobro medio es un 4 % del tamaño de la cuenta |

Perfiles que ya están en Forja: `docs/fondeo/perfiles/` (FTMO 1 y 2 fases 100k, FundedNext 25k,
FXIFY 100k, The5ers High Stakes 100k) y el genérico de 2 fases.

## 4. Cómo se ataca: cuatro frentes

| Frente | Qué produce | Por qué |
|---|---|---|
| **E. La escalera** | `forja escalera`: la simulación de §2 dentro de Forja, con las reglas reales de cada empresa y con las operaciones reales de una estrategia | Para decidir con números cuántas cuentas, en qué empresa, con qué riesgo y cuándo subir |
| **V. La ventaja spot** | Estrategias o carteras con Sharpe ≥ 1,5 fuera de muestra, medidas con lotes exactos y con la suite entera | Es lo único que falta. Todo lo demás existe |
| **R. La ingeniería del reto** | El riesgo por fase y por empresa que maximiza la probabilidad de llegar, dentro de las reglas | Una misma estrategia pasa el reto el 30 % o el 60 % de las veces según el riesgo |
| **O. La operación** | El EA, la demo, el diario de cuentas y cobros, y la revisión semanal | Para que lo medido sea lo que se opera |

Orden: **E y V a la vez, desde el primer día.** R cuando V dé algo. O cuando Adrián apruebe una
demo.

### 4.1 De dónde puede salir la ventaja (frente V), por orden de coste

1. **V1. AUDNZD, de binaria a spot.** La regla confirmada acierta el 60 % a 15 minutos. Se mide
   como estrategia spot con salida por tiempo (3 barras de M5) y con los costes reales. Lo más
   probable es que el spread se la coma, pero cuesta una hora saberlo y es la única ventaja
   confirmada que hay.
2. **V2. Cartera de ventajas pequeñas.** Diez reglas con Sharpe 0,6 poco correlacionadas dan una
   cartera con Sharpe cercano a 2. Forja ya tiene `forja cartera-fondeo`. Es el camino más
   realista: no hace falta una regla brillante, hacen falta muchas mediocres e independientes.
3. **V3. Reglas generadas por programa.** Familias de reglas con sus parámetros (cruces de medias,
   rupturas de canal, reversión por bandas, filtros de sesión y de régimen), generadas por Forja y
   no leídas de internet. Así no hay fecha de publicación que las contamine (la lección de la
   fase 15: de 235 ficheros públicos salieron 24 reglas y ninguna puede confirmarse en el
   histórico). Se miden con descubrimiento, confirmación, Benjamini-Hochberg y la referencia de
   ADR-0005, igual que la campaña spot de la fase 12, pero con lotes exactos (fase 14).
4. **V4. Lo que ya encontró la radiografía** (fase 9): efectos de hora y de sesión con muestra
   grande. Se convierten en reglas y entran en V2.
5. **V5. Las piezas que faltan del banco** (fase 15, `docs/banco/recuento.md`): indicadores sobre
   otro precio que el cierre, indicadores en otra temporalidad, TSI. Solo si V2 y V3 se quedan
   cortas.

**Qué clase de estrategia sirve para un reto** (lo que enseñó la fase 14): que opere a menudo (más
de 150 operaciones al año, para que el reto no dependa de cinco operaciones), con stop de varias
veces el diferencial, en activos con coste bajo (EURUSD, USDJPY, GBPUSD, oro, índices de EE. UU. en
su sesión), y en H1 o M15. Fuera: las diarias de un solo lado en índices y las de stop de pocos
diferenciales.

## 5. Calendario y puertas de decisión

| Cuándo | Qué | Puerta (decide Adrián con los números delante) |
|---|---|---|
| Semana 1 (hasta 2026-11-23) | Cerrar la fase 15. F1, E1 y V1 | — |
| Semanas 2 a 6 (hasta 2026-12-28) | V2, V3 y V4: la campaña spot con reglas generadas | **P1 (2026-12-28):** ¿hay al menos una estrategia o cartera con Sharpe ≥ 1,5 en la confirmación, que pase la suite y con una probabilidad de pasar el reto simulado ≥ 40 %? Si no, se amplía V3 un mes más (P1b, 2027-01-31) |
| Semanas 7 a 9 | Examen del holdout (con permiso, una vez por estrategia y activo), R1, EA y demo en MT5 (con permiso por EA) | **P2:** ¿el examen y dos semanas de demo coinciden con lo medido? |
| Mes 3 | Adrián compra las primeras cuentas de 5.000 (el número lo da `forja escalera`) | **P3:** primer cobro |
| Meses 4 a 7 | Con los cobros, retos de 25k a 100k en la empresa con mejor valor esperado | **P4:** 200.000 fondeados |
| Meses 8 a 12 | Retos de 100k y 200k en tres empresas hasta sumar 1 M | Objetivo |

**Si en P1b (2027-01-31) no hay nada con Sharpe ≥ 1:** el objetivo de 1 M en un año se da por no
alcanzable con lo que hay, y se replantea (más plazo, u otro objetivo intermedio: una cuenta de
100k cobrando). No se compran retos «a ver qué pasa»: sin ventaja, la tabla de §2 dice que no se
escala.

## 6. Las tareas, listas para encargar

Cada tarea dice quién la hace, qué entrega y cómo se sabe que está bien. Todas siguen las reglas de
`CLAUDE.md`: primero las pruebas, commits pequeños en español, todo al registro de pruebas, costes
activos, sin lookahead, sin abrir un holdout sin permiso. **Antes de programar, cada frente escribe
su plan de fase (`docs/plan-fase-16.md`, etc.) y Adrián lo aprueba**: este documento es el mapa,
no sustituye a los planes de fase.

### F1. Verificar los datos de las empresas (Haiku, 1 día)
- **Hace:** para The5ers, FTMO, FundingPips, FundedNext, Blue Guardian y Alpha Capital, lee la
  página oficial de reglas y de precios (solo lectura, sin cuenta, sin aceptar nada) y rellena un
  perfil JSON por programa en `docs/fondeo/perfiles/` con el esquema `PerfilProp` que ya existe
  (`core/propfirm/`): tamaños, precio, fases y objetivos, pérdida diaria y máxima (fija o móvil, y
  sobre saldo o equity), días mínimos, reparto, primer cobro y frecuencia, tope por operador,
  reglas de consistencia, riesgo máximo por operación, si permite EA, noticias, fin de semana y
  copiar operaciones entre cuentas propias y entre empresas.
- **Entrega:** los perfiles, y `docs/fondeo/empresas.md` con una tabla y la fecha y la URL de cada
  dato. Lo que no se pueda leer se marca «sin verificar», no se inventa.
- **Bien hecho si:** `uv run pytest tests/unit -k perfil` pasa y cada cifra tiene su URL.
- **Ojo:** los términos de alguna web pueden prohibir el acceso automatizado; se lee como un
  visitante (una página cada vez) y si no se puede, se anota y Adrián lo copia a mano.

### E1. `forja escalera` (Sonnet programa; Opus audita el diseño; 3 a 4 días)
- **Hace:** `core/propfirm/escalera.py` + `core/flujos/escalera.py` + `cli/escalera.py`. Entrada:
  una estrategia o cartera (sus operaciones del tramo de prueba, remuestreadas por bloques como ya
  hace `forja propfirm`) o un Sharpe y una volatilidad teóricos; una lista de perfiles; el número
  de cuentas de 5.000 al empezar; la política de compra. Simula día a día retos, cuentas
  fondeadas, cobros, cuotas, topes por empresa, la devolución de la cuota y las reglas de cada
  perfil.
- **Salidas:** probabilidad de llegar a 1 M en 12 meses, mediana de meses, dinero de bolsillo,
  capital fondeado máximo, cobrado, y la sensibilidad al riesgo por fase.
- **Pruebas primero:** (a) con Sharpe 0 y riesgo bajo, la probabilidad de 1 M es prácticamente 0;
  (b) reproduce, dentro del error de Monte Carlo, la tabla de §2 con los mismos supuestos (el
  guion de referencia está copiado en el apéndice A); (c) determinismo con semilla; (d) una cuenta
  que toca la pérdida máxima muere ese día; (e) el tope por empresa se respeta.
- **Bien hecho si:** batería en verde, `ruff` y `mypy core` limpios, y el auditor de método no
  encuentra un camino por el que la simulación mire el futuro o cobre de más.

### V1. AUDNZD de binaria a spot (Sonnet, medio día)
- **Hace:** la regla congelada del seguimiento de AUDNZD M5 como grafo spot: entrada en la
  apertura de la barra siguiente, salida a las 3 barras, sin stop (con `excepcion_sin_stop`) y
  otra variante con stop de 2 ATR. `uv run forja validar` con lotes exactos y costes activos.
- **Entrega:** veredicto, profit factor, Sharpe, operaciones y coste medio por operación frente al
  movimiento medio, en `docs/objetivo-1m/v1-audnzd-spot.md`. Sin holdout.
- **Bien hecho si:** las pruebas quedan en el registro y el documento dice claramente si el coste
  se come la ventaja.

### V3. Plan de la fase 16: campaña spot con reglas generadas (Opus escribe el plan; Sonnet y Opus lo auditan; Adrián lo aprueba)
- **El plan debe fijar, antes de medir:** las familias y sus rejillas de parámetros (el número
  total de pruebas, escrito); activos (los de coste bajo de §4.1) y temporalidades (M15 y H1); la
  salida (stop y objetivo en ATR, o por tiempo); la referencia de ADR-0005 (la misma regla con las
  entradas repartidas por hora y trimestre); descubrimiento 60 % y confirmación 40 %;
  Benjamini-Hochberg sobre todo; el p-valor por remuestreo en bloques; la calibración plantando el
  efecto en los precios; lotes exactos; y qué es una candidata.
- **Lo ya fijado para esa fase** está en `docs/plan-fase-15.md`, sección «Lo que queda fijado para
  la fase 16», y en la auditoría de la fase 15 (la reversión de una barra; la potencia; el control
  de error de las candidatas).
- **Criterio de éxito de la fase:** candidatas para el examen, y la tabla de potencia (qué Sharpe
  se ve con ese número de pruebas) **antes** de abrir resultados.

### V2. Cartera (Sonnet, tras V3)
- `uv run forja cartera-fondeo` con las candidatas de V3, V4 y lo que salga de las binarias en
  spot. Buscar el conjunto de 4 a 10 con correlación baja que maximiza el Sharpe de la cartera en
  el descubrimiento y medirlo **una vez** en la confirmación. La cartera es una hipótesis más y
  cuenta en la N.

### R1. El riesgo por fase (Sonnet, tras E1 y con una candidata)
- Con `forja escalera`: barrer el factor de riesgo en el reto y en la cuenta fondeada (por
  separado), y el número de cuentas de 5.000 al empezar, para cada perfil. Entrega la combinación
  con mayor probabilidad de 1 M y la de mayor valor esperado por dólar de cuota, con sus
  intervalos. Debe respetar la operabilidad con lotes reales (`OPERABLE_MAX`, fase 14).

### O1. Del veredicto a la cuenta (cuando haya candidata; cada paso con su permiso)
1. Examen del holdout: una vez por estrategia y activo, **con permiso de Adrián**.
2. EA con el generador MQL (determinista) y paridad con el Strategy Tester.
3. Demo en MT5 (cuenta 115035362, MetaQuotes-Demo), **con permiso por EA**, dos semanas mínimo.
4. `docs/objetivo-1m/diario.md`: una fila por cuenta (empresa, tamaño, fase, saldo, cobros,
   cuotas) que **rellena Adrián**; una tarea semanal lo compara con `forja escalera`.
5. Las compras, las cuentas y los cobros son de Adrián. Forja nunca entra en esas webs.

## 7. Quién hace qué sin Fable

| Papel | Modelo | Qué hace |
|---|---|---|
| Coordinador | Opus (el modelo de la sesión principal) | Lee este plan y `docs/spec.md`, escribe los planes de fase, reparte, revisa lo entregado, decide lo que no puede decidir un modelo pequeño (qué es la misma regla, qué es ambiguo, qué entra en la N) |
| Programador | Sonnet | Pruebas primero y luego código; un encargo, un informe con lo que no comprobó |
| Ejecutor | Haiku | Lanza lotes, transcribe cifras, verifica datos de webs |
| Auditor de hechos | Haiku (`auditor-hechos`) | Cada cifra de cada propuesta contra el repo y el almacén |
| Auditor de método | Sonnet (papel en `.claude/agents/auditor-metodo.md`) | Lookahead, estadística, fugas del holdout, **antes de cada medida** |
| Auditor de diseño | Opus (`auditor-diseno`) | Abogado del diablo de cada plan de fase y cada ADR |

Reglas del relevo:
- **Nada se da por verificado sin su auditoría** (`docs/auditores.md`). Si el coordinador es Opus,
  el auditor de diseño es otra sesión de Opus sin el contexto del plan.
- Lo que cortó esta fase tres veces fue el cupo: los lotes largos se lanzan con órdenes
  reanudables y en segundo plano, y los agentes reciben encargos que caben en una sesión.
- Si algo de este plan no se puede cumplir, se para y se pregunta a Adrián. No se rebaja un
  criterio para que algo pase.

## 8. Lo que queda de la fase 15 (para quien siga mañana)

Estado al escribir esto: banco congelado (`dfe857d`, 24 fichas, 39 reglas), matriz fijada y
registro previo (`d42d775`, 4390 pruebas), calibración real en marcha.

1. Calibración: `docs/banco/calibracion.json`. **Criterio:** como mucho 1 de las 20 pasadas al
   azar con alguna confirmada o candidata. Si no se cumple, **no se mide**: se para y se avisa.
   Orden para reanudar: `uv run forja banco-campana calibrar azar --workers 4` y luego
   `uv run forja banco-campana calibrar plantada --workers 4`.
2. Campaña: `uv run forja banco-campana medir --workers 4` (reanudable). No abre ningún holdout.
3. Informe: `uv run forja banco-campana informe` → `docs/banco/campana-binaria.md`.
4. Lo esperable (auditoría): que nada pase el listón; lo que pase es una hipótesis para
   seguimiento, no una confirmación. Las candidatas necesitan el permiso de Adrián para el examen.
5. Batería (`uv run pytest`), `uv run ruff check . && uv run mypy core`, marcar los criterios de
   §15 de la especificación (los que se cumplen; el PDF y QuantConnect quedan aplazados y se dice),
   cerrar `docs/plan-fase-15.md` y fusionar en `main` en local.
6. Pendiente anotado: habilitar el seguimiento con el contrato 4 (definir lo exigido de la prueba
   de Wald) y la convención de hora de los EA que miran `Hour()` dentro de la barra.

## 9. Riesgos que pueden tumbar el objetivo

- **No aparece la ventaja.** Es el más probable. Lo mide la puerta P1.
- **Sobreajuste:** una cartera elegida entre miles de reglas parece buena por selección. Por eso
  la cartera se mide una sola vez en la confirmación y luego en el holdout y en demo.
- **La empresa:** cambia las reglas, niega un cobro o cierra (entre 2024 y 2025 cerraron de 80 a
  100). Por eso tres empresas, y cobrar cada vez que se pueda.
- **Cuentas correlacionadas:** todas operan lo mismo; una mala racha las quema a la vez. La
  escalera lo simula así a propósito.
- **Operabilidad:** en una cuenta de 5.000 el lote mínimo pesa (fase 14). `forja fondeo` lo mide.

Resultados sobre datos pasados.

## Apéndice A. La simulación de §2

Guiones de referencia en `docs/objetivo-1m/referencia/` (`escalera.py` y
`escalera_varias_cuentas.py`, que recibe la ruta del primero): son los que E1 debe reproducir y
sustituir. Supuestos:
rentabilidad diaria normal con media `Sharpe × vol / √252`; reto de 2 fases (10 % y 5 %), pérdida
máxima del 10 % fija y diaria del 5 %; fondeada con reparto del 80 % y cobro cada 10 días hábiles
si hay beneficio, tras lo cual el saldo vuelve al inicial; todas las cuentas reciben la misma
rentabilidad cada día; cuotas de 40, 90, 200, 300, 540 y 1.080 $ para 5k, 10k, 25k, 50k, 100k y
200k; con la caja se compra siempre el reto más grande que se pueda pagar, hasta 1,4 M
comprometidos; si no queda ninguna cuenta viva, Adrián vuelve a comprar las cuentas de 5.000 del
principio; éxito si la suma de las fondeadas llega a 1 M en algún día de los 252. Semillas
20261116 y 7; 3000 y 2000 caminos por celda.

## Auditoría

Pendiente al escribir esta versión; el resultado se añade aquí.
