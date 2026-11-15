# Plan de la fase 13: ventajas para el challenge, registradas de antemano

**Estado:** aprobado (2026-11-13), con todas las propuestas.

## Por qué esta fase

Las campañas de las fases 9, 10 y 12 midieron 17 071 combinaciones de patrones sueltos (calendario,
horas, rachas, velas, momentum, señales) y ninguna sobrevive a la validación después del spread.
Las [ideas de ventaja](fondeo/ideas-de-ventaja.md) apuntan a otro sitio: reglas compuestas, muy
documentadas, en activos con poco coste frente a su movimiento (índices y oro).

Esta fase las monta como estrategias y las pasa por `forja fondeo` contra el perfil del challenge.
La diferencia con las campañas es de método: no se busca entre miles de patrones. Son **cinco
hipótesis concretas, escritas y registradas antes de mirar un solo resultado**, con sus parámetros
de la literatura y un margen de optimización pequeño fijado de antemano. Así la N es pequeña y un
resultado positivo significa algo.

**Lo que no entra:** operar con dinero real; inventar variantes cuando una idea falla (cada variante
contaría en la N y sería volver a la minería de datos); y prometer nada: si las cinco salen «no
apta», ese es el resultado.

## Qué queda hecho al cerrar la fase

1. **Un nodo nuevo, `nivel.rango_sesion`:** el máximo, el mínimo y el rango de una franja horaria
   del día (por ejemplo, de 9:30 a 10:00 en Nueva York), congelados desde que la franja cierra
   hasta el final del día. Con su prueba de lookahead, su plantilla MQL, su golden y su paridad
   en MT5.
2. **Cinco estrategias registradas de antemano**, cada una con su ficha (fuente, regla, parámetros,
   márgenes, activos y temporalidad), escrita y registrada antes de medir:
   1. Ruptura del rango de apertura en índices (ORB).
   2. Reversión con RSI(2) en índices con filtro de tendencia.
   3. Ruptura del rango asiático en el oro.
   4. Deriva nocturna de los índices.
   5. Cambio de mes en índices.
3. **Cada una por `forja fondeo`** en sus activos, con el perfil del challenge, y las robustas o
   moderadas por `forja cartera-fondeo`.
4. **Las cinco en la biblioteca** (fase 4) como plantillas, con su ficha y su resultado.
5. **Para lo que salga apto:** el examen del holdout y la demo, cada uno con el permiso de Adrián.

## Lo que ya hay y se reutiliza

- `forja fondeo` y `forja cartera-fondeo` (fase 12), el perfil genérico de 2 fases y el criterio de
  fondeo.
- Los nodos: `orden.stop` (con OCO en los dos sentidos y cancelación al final del día),
  `filtro.horario` (con reloj de Nueva York, Londres o Madrid), `salida.tiempo` (al final del día),
  `salida.stop_atr`, `salida.senal_contraria`, `indicador.rsi`, `indicador.sma`, `filtro.calendario`
  (día del mes) y `filtro.regimen`.
- Los datos: ES, NQ, GDAXI, EUS.IDX, CHE.IDX y FRA.IDX en M1, y XAUUSD. USA30.IDX (el Dow) y
  GBR.IDX (el FTSE) se pueden descargar de Dukascopy (están en el catálogo de descargas).

## 1. El nodo `nivel.rango_sesion`

- **Parámetros:** desde y hasta (hora y minuto), reloj (bróker, UTC, Nueva York, Londres, Madrid) y
  precio (bid o medio).
- **Salidas:** máximo, mínimo y rango de la franja del día en curso. **NaN hasta que la franja
  cierra** (sin lookahead: el máximo de 9:30 a 10:00 no se conoce hasta las 10:00) y fijo después,
  hasta el final del día del bróker.
- **Pruebas:** lookahead (cambiar lo de después de la franja no cambia el valor), golden con casos
  a mano (cambio de horario de verano en Nueva York, días sin la franja, franja que cruza la
  medianoche del bróker) y paridad real en MT5, una a una, como en las fases anteriores.

## 2. Las cinco estrategias

Cada ficha va a `docs/fondeo/estrategias/<nombre>.md` y su grafo a
`docs/fondeo/estrategias/<nombre>.json`, y queda en el registro (una familia por idea) **antes** de
la primera medida.

| # | Estrategia | Regla (parámetros de la literatura; entre paréntesis, el margen de optimización) | Activos y TF |
|---|---|---|---|
| 1 | **ORB en índices** | El rango de los primeros 30 min (15-60) de la sesión de contado; orden stop OCO en sus dos extremos; stop en el otro extremo; salida al final del día; un intento al día | USA30, NQ, ES (9:30 Nueva York); GDAXI, EUS.IDX (9:00 Madrid); M5 |
| 2 | **RSI(2) en índices** | Largo si el cierre está sobre la media de 200 días y el RSI(2) baja de 10 (5-15); sale al cerrar sobre la media de 5 días (o tras 10 días); stop de 3 ATR | ES, NQ, USA30, GDAXI, EUS.IDX, FRA.IDX, CHE.IDX; D1 |
| 3 | **Rango asiático en el oro** | El rango de 0:00 a 7:00 de Londres (6:00-8:00 de cierre); orden stop OCO en sus extremos de 7:00 a 11:00; stop en el otro extremo o 1,5 ATR (1-2); salida al final del día | XAUUSD; M15 |
| 4 | **Deriva nocturna** | Largo al cierre de contado (16:00 Nueva York) y salida en la apertura (9:30); solo de lunes a jueves (sin fin de semana) | ES, NQ, USA30; M15 |
| 5 | **Cambio de mes** | Largo desde el último día hábil del mes hasta el 3.º del siguiente (2-4) | ES, NQ, USA30, GDAXI; D1 |

- **Los costes:** spread y comisión de la ficha de cada activo, y el swap en las que pasan la
  noche (2, 4 y 5). El swap de los índices puede comerse la deriva nocturna entera: la ficha tiene
  que llevar uno realista.
- **El «último día hábil»** no lo da hoy `filtro.calendario` (solo el día del mes). Propuesta: un
  campo nuevo, `habil_mes` (el n-ésimo día hábil desde el principio o desde el final del mes), con
  su prueba de lookahead, su plantilla MQL y su paridad (pregunta 3).

## 3. La medida

- **`forja fondeo`** de cada estrategia en cada uno de sus activos, con el perfil del challenge (el
  genérico mientras no esté el de la empresa). La validación completa optimiza solo dentro de los
  márgenes fijados y cuenta cada combinación en la N de su familia.
- **`forja cartera-fondeo`** con todas las robustas o moderadas, aptas o no por separado.
- **Lo que salga apto:** su examen del holdout (una apertura por activo, con el permiso de Adrián
  para cada una) y, si lo supera, la demo de 4 semanas o 30 operaciones (también con su permiso).

## 4. Pruebas

- **El nodo:** lookahead, golden y paridad real en MT5 (sección 1).
- **`habil_mes`**, si se aprueba: lookahead, golden (meses que acaban en fin de semana o en festivo
  del calendario del bróker) y paridad.
- **Las estrategias:** cada grafo valida, se genera en MQL5 y su backtest en Forja coincide con el
  del tester de MT5 en una muestra (paridad, como las 46 referencias).
- **Calibración:** cada estrategia sobre paseos aleatorios con la misma estructura sale «no apta»
  (la medida no se inventa ventajas).
- La batería completa en verde antes de fusionar.

## Orden de trabajo

1. ADR-0059 y el cambio marcado en `docs/spec.md`.
2. Las cinco fichas escritas y registradas (antes de cualquier medida).
3. El nodo `nivel.rango_sesion` (y `habil_mes` si se aprueba), con sus pruebas y su paridad en MT5.
4. Descargar USA30.IDX y GBR.IDX si se aprueba, con sus fichas.
5. Los cinco grafos, su paridad y su calibración.
6. `forja fondeo` de verdad y `forja cartera-fondeo`, con el resultado en este documento.
7. La biblioteca.
8. El examen y la demo de lo que salga apto, con permiso.
9. Cierre con revisión y fusión en `main`.

## Preguntas antes de escribir código

1. **Las cinco ideas.** ¿Te parecen bien estas cinco, o quieres cambiar alguna? Propuesta: estas
   cinco y ninguna más en esta fase (añadir ideas después de ver resultados sería minería).
2. **Datos nuevos.** Propuesta: descargar **USA30.IDX** (el Dow, el índice más operado en las
   cuentas fondeadas) y **GBR.IDX** (el FTSE) de Dukascopy, con sus fichas de costes.
3. **El cambio de mes.** Propuesta: añadir a `filtro.calendario` el campo **`habil_mes`**, con su
   paridad. La alternativa, sin tocar el nodo, es aproximarlo con «días 1 a 3 del mes», que pierde
   el último día hábil (la mitad del efecto).
4. **Los márgenes de optimización.** Propuesta: los de la tabla, pequeños y fijados ahora. La
   validación cuenta cada combinación en la N.
5. **El holdout y la demo.** Propuesta: como en las fases 10 y 12, el examen y la demo solo con tu
   permiso para cada estrategia y activo.
6. **El perfil.** Propuesta: el genérico de 2 fases, salvo que me pases las reglas de tu empresa
   antes de medir.
7. **ADR.** El nodo nuevo, el campo nuevo y el método (hipótesis registradas de antemano) van en un
   ADR nuevo (0059).
8. **Sesiones.** Como siempre, con la revisión al cierre.

## Respuestas aprobadas (2026-11-13)

Todas las propuestas: las cinco ideas y ninguna más; descargar USA30.IDX y GBR.IDX; el campo
`habil_mes`; los márgenes de la tabla; examen y demo solo con permiso; el perfil genérico; ADR-0059.

**Un ajuste al implementarlo:** el nodo `nivel.rango_sesion` va en la hora del bróker, no con reloj
elegible. En MQL los nodos horarios solo se exportan en la hora del servidor (el generador rechaza
otros relojes para no divergir de MT5). Con el servidor a la hora de Nueva York + 7, las franjas
de las fichas se escriben en esa hora: 9:30 de Nueva York son las 16:30; 9:00 de Madrid son las
10:00 (salvo las semanas en que Europa y EE. UU. cambian de horario en fechas distintas); 0:00-7:00
de Londres son las 2:00-9:00.

## Avance

- **Registro previo:** las cinco fichas, en un commit antes de la primera medida
  (`docs/fondeo/estrategias/`, commit 941a89e). Los ajustes al montarlas (el stop por ATR en la ORB,
  porque Forja no tiene stop a un nivel; los márgenes de la franja; el día hábil por calendario)
  quedaron escritos en las fichas, también antes de medir.
- **`nivel.rango_sesion`** y el campo **`habil_mes`**: prueba de lookahead, casos a mano (las 9:30 de
  Nueva York en invierno y en verano, días sin franja, un mes que empieza en domingo y acaba en
  lunes), plantillas MQL5, golden medido en MT5 (familia `fase13`) y **paridad real** en el Strategy
  Tester con la referencia 47 (rango asiático con OCO y día hábil), todo a la primera. La referencia
  47 destapó un caso que faltaba en `habil_mes` (de 4 a -4, el centro del mes), añadido con su
  prueba.
- **Datos nuevos:** USA30.IDX (2013-09 a hoy, holdout desde 2024-03-29) y GBR.IDX (2011-09 a hoy).
- **Calibración:** las seis estrategias, con su misma estructura, sobre un paseo aleatorio salen «no
  apta».
- **Biblioteca:** las seis (la ORB va en dos grafos) con el origen «Fase 13 (fondeo)», su idea, su
  fuente y su resultado (`resultados.json`). No entran en la cantera del multi-régimen: son de un
  activo y una sesión.

## La medida de verdad (2026-11-13)

`forja fondeo` con la validación completa y el perfil genérico de 2 fases, en las 20 parejas de
estrategia y activo:

| Estrategia | Activos | Veredicto | Por qué cae |
|---|---|---|---|
| ORB en EE. UU. | USA30.IDX, NQ, ES | rechazada | Sharpe fuera de muestra de -1,14, 0,33 y 0,26 (mínimo 0,5) |
| ORB en Europa | GDAXI, EUS.IDX | rechazada | GDAXI: profit factor con costes 1,04 (mínimo 1,2); EUS.IDX: Sharpe -1,63 |
| RSI(2) | ES, NQ, USA30.IDX, GDAXI, EUS.IDX, FRA.IDX, CHE.IDX | rechazada | Sharpe fuera de muestra de -0,75 a 0,34; pocas operaciones (54 en ES en diez años); deriva del activo |
| Rango asiático en el oro | XAUUSD | rechazada | Profit factor 0,14: la cuenta se pierde en 2003-2004 (1000 operaciones en dos años, con datos de oro muy escasos) |
| Deriva nocturna | ES, NQ, USA30.IDX | rechazada | Sharpe fuera de muestra de -1,09, -0,37 y -1,28: el swap de los índices (-5,5 % anual) se come la deriva |
| Cambio de mes | ES, NQ, USA30.IDX, GDAXI | rechazada | Sharpe fuera de muestra de -0,45 a 0,28; pocas operaciones; deriva del activo |

**Medida no válida (fase 14, 2026-11-15).** Esta medida se hizo con lotes reales y una cuenta de 10 000, y en estas parejas perdió entradas por el lote mínimo: RSI(2) en NQ, USA30.IDX y GDAXI; cambio de mes en NQ, USA30.IDX y GDAXI; deriva nocturna en USA30.IDX; ORB de EE. UU. en USA30.IDX; y el rango asiático en el oro (los recuentos están en `docs/revision-plan-2026-11-14.md`). Esas filas quedan como «medida no válida». Las demás conservan su cifra, pero también se repitieron (abajo).

### La medida repetida (fase 14, 2026-11-15)

Las 20 parejas, con lotes exactos (`docs/plan-fase-14.md`, ADR-0060). El resumen por pareja está en [`docs/fondeo/diagnostico.md`](fondeo/diagnostico.md).

| Estrategia | Activo | Operaciones | Sharpe de la prueba | Veredicto | Por qué cae |
|---|---|---|---|---|---|
| ORB en EE. UU. | USA30.IDX | 2602 | -1,10 | rechazado | Rendimiento fuera de muestra: Sharpe del tramo de prueba -1,10 (mínimo 0,5) |
| ORB en EE. UU. | NQ | 2945 | 0,91 | rechazado | Riesgo: Drawdown máximo 70,2 % (máximo 35 %) |
| ORB en EE. UU. | ES | 3009 | 0,27 | rechazado | Rendimiento fuera de muestra: Sharpe del tramo de prueba 0,27 (mínimo 0,5) |
| ORB en Europa | GDAXI | 2609 | 0,88 | rechazado | Costes: Profit factor con costes 1,04 (mínimo 1,2) |
| ORB en Europa | EUS.IDX | 2537 | -1,66 | rechazado | Rendimiento fuera de muestra: Sharpe del tramo de prueba -1,66 (mínimo 0,5) |
| RSI(2) | ES | 54 | 0,80 | rechazado | Tamaño de muestra: 15 operaciones fuera de muestra (mínimo 30) y 54 en total (mínimo 100) |
| RSI(2) | NQ | 50 | 0,28 | rechazado | Rendimiento fuera de muestra: Sharpe del tramo de prueba 0,28 (mínimo 0,5) |
| RSI(2) | USA30.IDX | 49 | 0,10 | rechazado | Rendimiento fuera de muestra: Sharpe del tramo de prueba 0,10 (mínimo 0,5) |
| RSI(2) | GDAXI | 103 | -0,03 | rechazado | Rendimiento fuera de muestra: Sharpe del tramo de prueba -0,03 (mínimo 0,5) |
| RSI(2) | EUS.IDX | 83 | -0,36 | rechazado | Rendimiento fuera de muestra: Sharpe del tramo de prueba -0,36 (mínimo 0,5) |
| RSI(2) | FRA.IDX | 124 | 0,30 | rechazado | Rendimiento fuera de muestra: Sharpe del tramo de prueba 0,30 (mínimo 0,5) |
| RSI(2) | CHE.IDX | 90 | -0,47 | rechazado | Rendimiento fuera de muestra: Sharpe del tramo de prueba -0,47 (mínimo 0,5) |
| Rango asiático en el oro | XAUUSD | 7530 | -1,63 | rechazado | Rendimiento fuera de muestra: Sharpe del tramo de prueba -1,63 (mínimo 0,5) |
| Deriva nocturna | ES | 2185 | -1,05 | rechazado | Rendimiento fuera de muestra: Sharpe del tramo de prueba -1,05 (mínimo 0,5) |
| Deriva nocturna | NQ | 2110 | -0,31 | rechazado | Rendimiento fuera de muestra: Sharpe del tramo de prueba -0,31 (mínimo 0,5) |
| Deriva nocturna | USA30.IDX | 2079 | -1,28 | rechazado | Rendimiento fuera de muestra: Sharpe del tramo de prueba -1,28 (mínimo 0,5) |
| Cambio de mes | ES | 144 | 0,35 | rechazado | Rendimiento fuera de muestra: Sharpe del tramo de prueba 0,35 (mínimo 0,5) |
| Cambio de mes | NQ | 142 | 0,19 | rechazado | Rendimiento fuera de muestra: Sharpe del tramo de prueba 0,19 (mínimo 0,5) |
| Cambio de mes | USA30.IDX | 125 | 0,27 | rechazado | Rendimiento fuera de muestra: Sharpe del tramo de prueba 0,27 (mínimo 0,5) |
| Cambio de mes | GDAXI | 123 | -0,08 | rechazado | Rendimiento fuera de muestra: Sharpe del tramo de prueba -0,08 (mínimo 0,5) |

Ninguna cambia de veredicto: las 20 siguen rechazadas. Ningún holdout abierto.

**Ninguna es robusta ni moderada**, así que no hay cartera que probar (`forja cartera-fondeo` necesita
al menos dos) ni nada que llevar al examen del holdout o a la demo. Los holdouts de esos activos
siguen sin abrir.

**La corrección de la ORB.** La primera medida de la ORB se hizo con un grafo que volvía a poner las
órdenes OCO tras cada stop (de 2 a 3 entradas al día), cuando el plan aprobado decía «un intento al
día». Se corrigió (`logica.primera_vez_dia`: las órdenes se ponen una vez al día) y se volvió a
medir: también rechazada en los cinco activos, ahora con una operación al día. Las dos medidas
quedan en el registro y cuentan en la N. No es una variante buscada tras ver resultados: es la regla
del plan, mal montada la primera vez (lo destapó revisar por qué el oro y la ORB perdían tanto).

**Lo que dice, sin rodeos:** cinco reglas clásicas de la literatura, en los índices y el oro, con
datos de Dukascopy, los costes de un bróker normal (incluido el swap) y la validación completa: ninguna
sobrevive fuera de muestra. Algunas se quedan cerca (la ORB en NQ y ES, el RSI(2) en FRA.IDX, el
cambio de mes en ES y GDAXI, con Sharpe de 0,26 a 0,34), pero ninguna llega al mínimo. Es lo que
predice la idea de que las anomalías publicadas se degradan cuando se conocen y se operan. Junto con
las campañas de las fases 9, 10 y 12, Forja ya ha descartado lo fácil: lo que quede tiene que salir de
una idea con información que no sea pública, o de una estrategia propia que Adrián ya opere y quiera
pasar por `forja fondeo`.

## Cierre de la fase 13 (2026-11-13)

| Criterio | Estado |
|---|---|
| Las cinco fichas escritas y en un commit antes de la primera medida | Hecho |
| Nodo `nivel.rango_sesion` y campo `habil_mes`, con lookahead, plantilla MQL, golden y paridad | Hecho |
| USA30.IDX y GBR.IDX en el almacén, con sus fichas | Hecho |
| Las cinco por `forja fondeo` y las robustas o moderadas por `forja cartera-fondeo` | Hecho (ninguna robusta ni moderada: sin cartera) |
| Las cinco en la biblioteca, con su ficha y su resultado | Hecho |
| Examen y demo de lo que salga apto | No aplica: nada apto |

**Revisión de cierre:** 3 hallazgos, corregidos.
1. La ORB no hacía «un intento al día», como decía el plan: volvía a entrar tras cada stop. Corregido
   y medida otra vez (ver arriba).
2. `habil_mes` no daba ningún día con «desde» positivo y «hasta» negativo (el centro del mes). Lo
   destapó la referencia 47; añadido en el motor y en la plantilla, con su prueba y su paridad.
3. `np.busday_count` con un incremento sin unidad daba un aviso que será error en NumPy: ahora con
   unidades explícitas.

**Baterías:** Python 1465 en verde (1 omitida: la calibración completa, solo a mano); web 123 pruebas, eslint sin errores y tsc limpio; ruff, formato y mypy
limpios. MT5, una a una: golden de las familias `fase13` y `calendario`, compilación y paridad real de
las referencias 46 y 47, en verde.

**Queda para Adrián:**
- Las reglas de su empresa de fondeo (el perfil sigue siendo el genérico).
- Una estrategia o un EA propio que pasar por `forja fondeo`, o una idea con información propia.
- Lo de siempre: aceptar la actualización de MT5 (build 6316), MT4, Docker, Oracle y Telegram.

Resultados sobre datos pasados.
