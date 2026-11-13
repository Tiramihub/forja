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

Resultados sobre datos pasados.
