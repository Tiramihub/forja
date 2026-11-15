# Plan de la fase 14: medida válida

**Estado:** cerrada (2026-11-15). Aprobado el 2026-11-14, con el 10 % como frontera de «no
operable» y la tarea semanal del seguimiento. Segunda versión, rehecha tras la auditoría (al final).

## El objetivo y el camino

El objetivo de Adrián es tener **todas las estrategias rentables que se puedan encontrar, en todos
los activos que se puedan operar**, automatizadas, para cuentas fondeadas y para binarias, cuanto
antes. No tres: las que salgan.

Hoy hay 77 727 pruebas en el registro y una sola regla confirmada (AUDNZD M5 en binarias, en
seguimiento). Solo se han medido nueve reglas completas, a mano, sobre 10 de los 39 activos del
almacén. Y la medida tiene un fallo (`docs/revision-plan-2026-11-14.md`).

El primer borrador metía todo en una fase. Los auditores lo tumbaron por grande y por método. El
camino queda en tres fases, cada una con su plan y su aprobación:

| Fase | Qué hace | Tamaño |
|---|---|---|
| **14 (este plan)** | Arregla la medida, repite lo medido mal, diagnostica por qué cayó cada regla y deja el seguimiento de AUDNZD automático | Días |
| **15** | Banco de reglas piloto (hasta 100 reglas de fuentes públicas) medido sobre los 39 activos, en spot y en binarias | Se planifica al cerrar la 14 |
| **16** | Escala: más fuentes, más activos (los 60 mercados que faltan de divisas, índices, metales y materias primas), los nodos que pida el banco | Solo si el piloto deja reglas que medir |

Sin la fase 14, lo que midan la 15 y la 16 saldría con el mismo fallo.

## Lo que hay que saber antes de aprobar

**Cuánta ventaja se puede detectar.** Distinguir una ventaja de la suerte depende de los años de
datos y de cuántas cosas se prueban a la vez. Con lo que hay antes del holdout (unos 20 años en
divisas y oro, de 10 a 12 en índices) y cientos de pruebas, una regla necesita un Sharpe neto anual
de 0,8 a 1,4 para confirmarse; con miles, más. Una regla con Sharpe 0,5 no se puede separar de la
suerte con ningún método: es el límite de los datos. Las cifras son aproximadas; la fase 15 las
mide con un control (una ventaja inyectada a propósito) antes de buscar nada.

Consecuencia práctica: la búsqueda apunta a ventajas fuertes, y donde es más probable encontrarlas
es en reglas intradía y en binarias de vencimiento corto, que es donde salió AUDNZD.

**El scraping tiene un límite que no es técnico.** El `robots.txt` de mql5.com prohíbe a los
programas las rutas de ver y descargar el código de la Code Base (`/*/code/viewcode/*` y
`/*/code/download/*/`). Las páginas de cada EA, con su descripción, sí están permitidas. Así que de
la Code Base se pueden leer en masa las descripciones, no el código. El código abierto a escala
sale de GitHub (repositorios con licencia, clonados). TradingView prohíbe el acceso automatizado y
queda fuera.

**Lo que no entra en esta fase:** el banco de reglas y las descargas (fases 15 y 16); operar con
dinero real; abrir un holdout o poner un EA en la demo sin el permiso de Adrián.

## Qué queda hecho al cerrar la fase 14

1. La validación mide con el riesgo exacto.
2. Nada de lo que el motor descarta pasa en silencio.
3. `forja fondeo` dice si la regla se puede operar con el lote real, además de si tiene ventaja.
4. Las 26 parejas ya medidas, repetidas con la medida válida.
5. Un diagnóstico de por qué cayó cada una.
6. El seguimiento de AUDNZD, automático cada semana.

## 1. Lotes exactos en la validación

La validación corre en un modo en el que el lote no se redondea ni tiene mínimo: cada operación
arriesga exactamente lo que pide el grafo. Mide la ventaja de la regla, sin el ruido del redondeo y
sin perder entradas.

- Es un campo de `Config` del motor (`lotes: "reales" | "exactos"`), con `"reales"` por defecto.
  En modo exacto el motor recibe lote mínimo 0 y un paso despreciable en el vector de la cuenta
  (`core/engine/nucleo.py`); el código del núcleo no cambia.
- El backtest suelto, la paridad con MT5, el EA generado y la simulación del challenge **siguen con
  lotes reales**.
- El margen y el lote máximo se aplican en los dos modos. Con lotes exactos y stops muy cortos el
  lote crece y puede ser el margen el que descarte: se cuenta y se enseña (punto 2).
- **Identidad de la prueba:** `lotes` entra en los parámetros de la prueba solo cuando no es el de
  por defecto, igual que ya hace el capital (`params_cuenta`, `core/flujos/backtest.py`).
  `MOTOR_VERSION` **no sube**: las 77 727 pruebas con lotes reales conservan su identidad y una
  medida con lotes exactos es una prueba nueva.

## 2. Descartes contados y a la vista

- El motor cuenta cada descarte por tipo (lote mínimo, margen, OCO ambiguo, orden sin nivel, máximo
  de posiciones, cancelada) en contadores propios. Hoy solo van a una tabla de eventos que se corta
  sin avisar cuando se llena.
- Lote y margen se cuentan además por **episodio**: una señal que se repite barra a barra es un
  solo episodio.
- El recuento va a `metricas.json`, al informe de validación y a la salida de `forja backtest`,
  `validar` y `fondeo`.

## 3. Ventaja y operabilidad, por separado

`forja fondeo` pasa a contestar dos preguntas:

- **¿Tiene ventaja?** La validación, con lotes exactos.
- **¿Se puede operar?** La simulación del challenge, con el capital del perfil y lotes reales. Hoy
  esa simulación también pierde entradas en silencio cuando ajusta el riesgo. Pasa a contar los
  episodios descartados por lote o por margen y, si pasan del **10 % de las entradas**, la regla
  sale «no operable con este capital y esta ficha». El umbral queda fijado aquí, antes de medir; el
  informe enseña siempre la fracción exacta.

Mientras no estén las fichas de la empresa de fondeo, la operabilidad se calcula con las fichas por
clase y el informe lo dice.

## 4. Repetir lo medido

Condiciones, fijadas antes de medir:

- Las **26 parejas**: las 20 de la fase 13 y 6 de la Code Base. La variante
  `78343-lunes-ibs-riesgo1` no se repite: con lotes exactos es la misma prueba que la original.
- Mismos grafos y mismos márgenes de optimización que se registraron.
- Se repiten todas, tuvieran o no descartes: no se elige mirando nada.
- La medida nueva sustituye a la antigua como resultado, salga lo que salga. Las dos se quedan en el
  registro y las dos cuentan en la N.
- Los documentos de la fase 13 y de la Code Base marcan como «medida no válida» las antiguas con
  descartes por lote.
- No se abre ningún holdout.

## 5. Diagnóstico

Después de repetir, `docs/fondeo/diagnostico.md`: una fila por pareja con las operaciones, el
resultado antes y después de costes, la capa de la validación que la paró y cuánto le faltó. Incluye
el caso del oro: si la cuenta se hunde por la regla o por los datos escasos de 2003-2004, leído de
la curva guardada. Dice qué familias y qué activos mueren por coste y cuáles por falta de ventaja, y
con eso se ordena el banco de la fase 15.

## 6. Seguimiento de AUDNZD automático

Una tarea programada, los lunes: descarga los datos nuevos de AUDNZD (Dukascopy), corre `forja
seguimiento` y deja el estado (contratos, aciertos, veredicto de Wald). Aprobar este plan es
aprobar esa tarea. Es la única regla confirmada que hay.

## Pruebas que se escriben primero

- Con lotes exactos no hay ningún descarte por lote mínimo y el riesgo de cada operación es el
  pedido (caso a mano).
- Con lotes reales, las referencias de paridad, los golden y las instantáneas pasan sin regenerar
  nada.
- La identidad de una prueba con la configuración por defecto es la misma que antes; con lotes
  exactos es otra.
- Los contadores coinciden con un caso a mano, también cuando hay más descartes que hueco en la
  tabla de eventos, y los episodios no cuentan los reintentos.
- La simulación del challenge marca «no operable» en un caso construido para perder más del 10 % de
  las entradas.
- Calibración: los seis grafos de la fase 13 sobre un paseo aleatorio siguen saliendo «no apta» con
  lotes exactos.

## Criterios de cierre (para §15)

- [ ] Modo de lotes exactos en la validación; con lotes reales, paridad y golden sin regenerar
- [ ] `lotes` en la identidad de la prueba solo cuando no es el de por defecto; `MOTOR_VERSION` sin cambiar
- [ ] Descartes del motor por tipo y por episodio en `metricas.json`, en el informe y en la CLI
- [ ] `forja fondeo`: ventaja con lotes exactos y operabilidad con lotes reales («no operable» por encima del 10 %)
- [ ] Las 26 parejas medidas otra vez y los documentos antiguos marcados
- [ ] `docs/fondeo/diagnostico.md`, con el caso del oro
- [ ] Calibración con lotes exactos
- [ ] Tarea semanal del seguimiento de AUDNZD, con su primera ejecución comprobada

## Lo que viene después (cada fase, con su plan)

Lo que los auditores dejaron fijado para cuando se planifiquen:

**Fase 15, banco piloto.**
- Fuentes: repositorios de GitHub con licencia (clonados, sin cuenta) y las descripciones de la Code
  Base. Hasta 100 reglas. Si no salen al menos 50 que se puedan montar con los nodos que hay, la
  fase lo dice y eso decide qué nodos hacen falta.
- Un modelo escribe la ficha de cada regla y un generador determinista hace el grafo. La ficha, el
  hash de la fuente y la versión de la instrucción se congelan antes de medir; ninguna decisión
  (quitar repetidas, elegir parámetros) se toma viendo resultados. En el piloto se revisan todas
  las fichas contra su fuente, no una muestra.
- La prueba estadística se define y se audita **antes** de medir: una sola prueba formal sobre todo
  el tramo anterior al holdout (las reglas no se optimizan, así que partirlo en dos solo quita
  datos), con el control de beta de ADR-0005 y ADR-0055, y agrupando por regla y clase de activo
  para probar primero la cesta.
- Binarias: solo las reglas intradía, en su temporalidad, con un vencimiento fijado antes, contra
  el mayor entre el punto de equilibrio y la tasa base del mismo lado (ADR-0056). El reparto del
  nivel de significación entre spot y binarias se fija de antemano.
- Calibración: la cadena entera sobre series sin ventaja que conserven la volatilidad y la
  correlación entre activos, y un control con una ventaja inyectada para medir la potencia.
- La validación de las supervivientes no optimiza.

**Fase 16, escala.** Más fuentes (el PDF de «151 Trading Strategies», QuantConnect si su licencia
lo permite, la parte gratuita de Quantpedia leída a mano), los nodos que más reglas desbloqueen
(con tope), las descargas de los mercados que faltan y el inicio fiable de los datos como dataset
derivado, calculado antes de fijar el holdout de cada activo nuevo.

## Decisiones que son de Adrián

Para esta fase:

1. **El 10 %** de entradas perdidas como frontera de «no operable».
2. **La tarea semanal** del seguimiento de AUDNZD.

Para la fase 15 (se pueden contestar ya o al planificarla):

3. **Empresa de fondeo:** con cuál se va a operar, para traer las fichas de sus símbolos desde su
   MT5. El script de exportación ya saca el lote mínimo, el paso, el contrato y el swap; la comisión
   hay que apuntarla a mano.
4. **Reglas sin stop, rejillas y martingalas:** el primer borrador las dejaba fuera. Las empresas de
   fondeo suelen prohibir la martingala y una regla sin stop no se puede dimensionar por riesgo,
   pero es una decisión de alcance.
5. **Cupo de la suscripción:** escribir cientos de fichas con un modelo gasta parte del plan de
   Claude Code.
6. **Criptos:** solo si la empresa de fondeo o el bróker de binarias las ofrecen.

## Avance

- Los lotes exactos y los contadores de descartes están en el motor. La batería pasa con 1491 pruebas, con golden, instantáneas MQL y paridad con lotes reales sin regenerar.
- `forja validar`, `forja fondeo`, la validación por lotes y la cartera miden la ventaja con lotes exactos y la operabilidad con lotes reales.
- Una auditoría de método del código encontró seis fallos (el más grave, que `forja validar` seguía con lotes reales). Se corrigieron antes de medir.
- Las 26 parejas se repitieron y las 26 salen rechazadas. Ninguna perdió entradas por el lote
  mínimo salvo la falsa ruptura en el oro, donde la cuenta llega a cero (876 entradas después de
  eso). Por margen se perdieron 3 entradas en la ORB de Europa en GDAXI y 1 en la deriva nocturna
  en ES.
- El diagnóstico está en `docs/fondeo/diagnostico.md` y el caso del oro en `docs/fondeo/diagnostico-oro.md`.
- La tarea semanal `forja-seguimiento-audnzd` está creada. Su primera ejecución dejó el seguimiento en 8 contratos y 6 aciertos, en curso.

## Auditoría (2026-11-14)

El primer borrador (una sola fase con banco de 500 reglas, campaña y binarias) pasó por los tres
auditores de `docs/auditores.md`. Esta versión incorpora sus correcciones y **no ha pasado una
segunda vuelta**.

**Hechos (Haiku):** confirmó 10 de 15 afirmaciones. Corrigió: el capital sí entra en la identidad
de la prueba cuando no es 10 000; las reglas del grafo son G01-G16, no 14; la campaña binaria
anterior usó M5 y M15, no M1; las reglas completas se midieron sobre 10 activos, no 40; la fase 13
son cinco estrategias en seis grafos; el script de exportación no saca la comisión.

**Método (Sonnet):** rechazó la campaña como estaba. El estadístico propuesto no existe para
estrategias completas y calcularlo por simulación era inviable; con miles de pruebas la potencia
era casi nula; subir la versión del motor habría roto la identidad de las 77 727 pruebas; la
simulación del challenge también pierde entradas en silencio; optimizar en la validación ensuciaba
la confirmación; añadir lotes después invalidaba la corrección; la calibración con paseos
aleatorios no probaba nada; medir señales de spot como binarias de minutos era otra hipótesis.

**Diseño (Opus):** la fase era demasiado grande y la partió en tres. Señaló que las binarias se
saltaban la tasa base de ADR-0056, que el control de beta no era el de ADR-0005, que varios
criterios de cierre no se podían comprobar, que faltaba el seguimiento de AUDNZD y que el plan
tomaba por Adrián decisiones de alcance.

**Comprobado por el principal:** `params_cuenta` en el código, el vector de la cuenta del núcleo y
el `robots.txt` de mql5.com. **Sin comprobar:** las condiciones de uso de GitHub, QuantConnect y
Quantpedia (se miran al planificar la fase 15) y las cifras de potencia, que son una cuenta
aproximada (t = Sharpe × raíz de los años).

Resultados sobre datos pasados.
