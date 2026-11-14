# Revisión del plan (2026-11-14)

Revisión de `docs/spec.md` §15 y de los planes de fase contra lo que hay de verdad en el repo y en
el almacén. Las propuestas de abajo **no están aplicadas**: cada una que cambie la especificación
necesita su plan y su ADR, que revisa Adrián.

## Estado

- Las 14 fases (0 a 13) están cerradas. En §15 quedan tres casillas sin marcar: el generador MQL4
  (generado, sin compilar: falta un MT4), la demo de la fase 12 y el examen y demo de la fase 13
  (nada apto que llevar).
- Registro de pruebas: 77 727 pruebas, 1 apertura de holdout (AUDNZD), 39 cortes de holdout.
- Seguimiento de AUDNZD M5 (binaria, Wald): 6 contratos, 4 aciertos, en curso, actualizado el
  2026-11-13 (los datos nuevos viven en la carpeta del seguimiento). Va al día, pero a mano.
- Decisiones abiertas de §16: bróker y tipo de cuenta para costes reales; nombre del proyecto.
- `main` va 2 commits por delante de la copia de GitHub. Hay 9 worktrees en `.claude/worktrees`
  (uno marcado como «prunable») y 35 ramas ya fusionadas.

## Hallazgo principal: medidas truncadas por el lote mínimo

La validación corre con una cuenta de 10 000 (`core/engine/motor.py`, `capital = 10_000`) aunque el
perfil del challenge sea de 100 000. Con el 0,5 % de riesgo son 50 de riesgo por operación. En los
índices (lote mínimo 0,1, contrato 1) y en el oro, cuando el stop es ancho el lote sale por debajo
del mínimo y el motor **descarta la orden** (`rechazo_lote_minimo`, `core/engine/nucleo.py`). El
evento queda en la tabla de eventos y en el reporte HTML, pero ni la CLI, ni el veredicto, ni
`forja fondeo` avisan.

Recuento con un registro temporal (no suma pruebas a la N), sobre los grafos tal como se midieron:

| Estrategia | Activo | Operaciones | Rechazos por lote mínimo |
|---|---|---|---|
| RSI(2) (fase 13) | ES | 101 | 0 |
| RSI(2) | FRA.IDX | 87 | 0 |
| RSI(2) | NQ | 72 | 44 |
| RSI(2) | USA30.IDX | 26 | 107 |
| RSI(2) | GDAXI | 28 | 67 |
| Cambio de mes (fase 13) | ES | 140 | 1 |
| Cambio de mes | NQ | 92 | 47 |
| Cambio de mes | USA30.IDX | 31 | 94 |
| Cambio de mes | GDAXI | 37 | 88 |
| Deriva nocturna (fase 13) | USA30.IDX | 2019 | 62 |
| ORB EE. UU. (fase 13) | USA30.IDX | 2638 | 29 |
| Rango asiático en el oro (fase 13) | XAUUSD | 1139 | 41 627 |
| Ruptura de Londres (Code Base) | XAUUSD | 2098 | 2184 |
| Lunes con IBS (Code Base) | GBR.IDX | 0 | todas |

Qué significa:

- En USA30.IDX y GDAXI, el RSI(2) y el cambio de mes se midieron con entre una de cada cinco y una
  de cada tres señales (una señal que dura varios días cuenta un rechazo por día, así que la
  fracción exacta de entradas perdidas es algo menor). Lo de «pocas operaciones» de la fase 13 en
  esos activos es un artefacto, y el subconjunto que quedó no es al azar: el lote depende de la
  distancia del stop, del precio y del saldo en ese momento, así que tras una mala racha se
  rechazan más entradas y el drawdown sale subestimado.
- En el oro el lote mínimo es 0,01: ahí el rechazo no es la causa sino la consecuencia de que la
  cuenta ya se había hundido. Y los 41 627 no son entradas: la orden OCO se vuelve a poner en cada
  barra de la ventana y cada intento cuenta. Falta comprobar si la cuenta se hunde por la regla o
  por un ATR roto con los datos escasos de los primeros años.
- Se valida con 10 000 y el challenge se simula con el capital del perfil (100 000): no es la misma
  estrategia medida en los dos pasos.
- El lote mínimo de 0,1 de los índices sale de una ficha genérica por clase, no de una empresa de
  fondeo. Si la empresa permite 0,01, buena parte del problema desaparece.
- **No hay que esperar que esto saque una apta**: en ES y FRA.IDX no hubo rechazos y las reglas
  cayeron igual. Pero el registro dice «rechazada» donde debería decir «medida no válida».
- Además, con lotes de 0,1 a 0,3 el redondeo hacia abajo deja el riesgo real hasta un 50 % por
  debajo del pedido y distinto en cada operación, lo que mete ruido en el Sharpe diario.

## Propuestas, ordenadas hacia el objetivo

El objetivo de Adrián es llegar cuanto antes a unas 3 estrategias automatizadas en activos
distintos que se puedan operar (cuentas fondeadas y binarias). El orden de abajo es el que más
acerca a eso. Ya está corregido con lo que encontraron los auditores.

1. **Fichas reales de la empresa de fondeo** (antes era la 6; es requisito de todo lo demás). El
   lote mínimo, el tamaño del contrato, el diferencial, la comisión y el swap de los símbolos con
   los que se va a operar el challenge. Es la decisión abierta de §16 y solo la puede traer Adrián:
   exportarlas desde el MT5 de la empresa (una prueba gratuita basta).
2. **Medida válida.** La validación mide la ventaja con el riesgo exacto (lotes sin redondear), y
   la operabilidad con el capital y el lote reales se comprueba en la simulación del challenge, que
   ya usa el capital del perfil. Los descartes del motor (lote, margen, OCO ambiguo, sin nivel,
   máximo de posiciones) salen como aviso en la CLI y en el informe, y el recuento deja de cortarse
   en silencio cuando hay muchos. El modo de lotes tiene que entrar en la identidad de la prueba
   para que la nueva medida cuente en la N (el capital ya entra cuando no es 10 000; subir la
   versión del motor rompería la identidad de las pruebas antiguas). Plan: `docs/plan-fase-14.md`.
3. **Volver a medir, con condiciones.** Misma regla y mismo espacio de parámetros; las parejas se
   eligen solo por la fracción de rechazos, sin mirar el rendimiento; se miden todas las afectadas,
   también las que hubieran pasado; la medida antigua queda marcada como no válida; no se abre
   ningún holdout. Sin esas condiciones sería dar una segunda oportunidad a hipótesis ya rechazadas.
4. **Diagnóstico de lo ya medido (gratis).** Con los informes guardados, una tabla de por qué cayó
   cada regla de muestra grande (ORB con 2638 operaciones, deriva nocturna con 2019, Londres con
   2098), capa por capa: la mata el coste, la falta de potencia o que no hay ventaja. Dice dónde
   buscar antes de medir nada más.
5. **Fase 14: tres clases de activo, hipótesis intradía.** Las reglas diarias no pueden llegar al
   mínimo de 100 operaciones por activo. Hipótesis registradas de antemano con 300 operaciones o más
   por activo, en tres clases distintas (un índice, el oro, una divisa) y no en tres índices, con un
   presupuesto de variantes fijado antes. Luego, la correlación entre ellas y la probabilidad
   conjunta de pasar con `forja cartera-fondeo`. Puede que ninguna pase: ese resultado se prepara
   sin mover los umbrales.
6. **Nodos que faltan**, los que pida la fase 14: `salida.stop_nivel` (stop en un precio), el precio
   de apertura de una sesión y que sumar una constante a un precio siga siendo un precio. Cada uno
   con su prueba de lookahead, plantilla MQL, golden y paridad.
7. **Inicio fiable de los datos y ruina explícita.** El recorte sale del reporte de calidad, como
   dataset nuevo y para todos los activos; «ruina» se define antes de medir.
8. **Seguimiento de AUDNZD automático.** Va al día, pero a mano: una tarea semanal que descargue,
   corra `forja seguimiento` y deje el estado. Es la única regla confirmada que hay hoy, y es de
   binarias.
9. **Panel de índices** (antes la 5): prioridad baja. ES, NQ y USA30 son un solo bloque y GDAXI y
   FRA otro, así que hay unas dos observaciones independientes, no cinco. Solo valdría con el día
   como unidad y contado como una hipótesis; no da tres estrategias independientes.
10. **Orden.** Subir `main` a la copia de GitHub, limpiar worktrees y las 35 ramas fusionadas, y
    decidir si el MQL4 sigue en el plan.

## Auditoría (2026-11-14)

Dos auditores revisaron la primera versión de este documento (`docs/auditores.md`).

**Hechos (Haiku).** Confirmó las tres casillas abiertas, los 2 commits sin subir, los 9 worktrees,
el capital de 10 000 sin pasar a la validación, que el rechazo por lote no llega a ningún aviso, las
77 727 pruebas y 14 de las 15 filas de la tabla (la de GBR.IDX no la pudo repetir sin sumar
pruebas). Corrigió tres cosas: el seguimiento **no** estaba parado (estaba al día, lo que falta es
automatizarlo); «una de cada cuatro o cinco» era en GDAXI una de cada tres; las ramas fusionadas
son 35, no 30.

**Método (Sonnet).** Tumbó la propuesta de volver a medir tal como estaba: la identidad de una
prueba no incluye el capital, así que la nueva medida no habría contado en la N. Añadió que el
recuento del oro son reintentos por barra y no entradas, que el oro tiene lote mínimo 0,01 (el
rechazo es consecuencia de la ruina, no su causa), que se valida y se simula con capitales
distintos, que hay más descartes silenciosos (margen, OCO ambiguo, sin nivel, máximo de posiciones)
y que el umbral del 5 % era arbitrario. Rechazó el panel de índices como estaba (unas dos
observaciones independientes). Propuso lo que hoy son los puntos 1, 4 y 5.

Comprobado después por el principal en el código: la identidad de la prueba
(`core/trials/registro.py`, `clave`), el lote mínimo del oro (0,01) y la fecha del seguimiento.
Sin comprobar todavía: si la cuenta del oro se hunde por la regla o por los datos de 2003-2004.

Resultados sobre datos pasados.
