# Plan de la fase 17: campaña spot con reglas generadas y una cartera para la cuenta

**Estado:** aprobado por Adrián (2026-11-17), junto con ADR-0063 y P0b. Segunda versión. La primera versión pasó por dos auditores (método y hechos; diseño) y no se aprobó; esta
incorpora sus correcciones (al final) y **no ha pasado una segunda vuelta**.

> **Entrada:** no se programa nada de esta fase hasta que Adrián firme P0b
> (`docs/objetivo-1m/p0.md`) en un commit. Sin P0b firmada no se abre la confirmación.

## Lo que se puede esperar, dicho antes

La escalera con The5ers, Blue Guardian y FXIFY pide una cuenta con un Sharpe real de 2 a 3 para el
millón. Con 10 reglas poco correlacionadas (correlación media 0,1), eso exige que cada una tenga un
Sharpe real de 1,2 a 1,5 en la confirmación. Más de 91.000 pruebas no han encontrado nada así, y
estas familias son las que ya fallaron en las fases 9, 12 y 13.

**Lo más probable (más del 90 %) es no llegar al Sharpe del millón.** Lo que esta fase mide de
verdad es si hay una cartera de Sharpe cercano a 1 que pase **un** reto y cobre. Con Sharpe de 1 a
1,5, la escalera da del 7 al 12 % de llegar al millón (10 cuentas, riesgo del 1,5 %, 190 días), y
es optimista. Por eso la fase tiene dos puertas, fijadas aquí y no con el resultado delante.

## El diseño

### 1. El universo
- **Activos (8):** EURUSD, GBPUSD, USDJPY, USDCHF, USDCAD, AUDUSD, NZDUSD y XAUUSD. Los baratos que
  pide el plan del objetivo (§4.1); los cruces y los índices, fuera.
- **Temporalidad:** H1. Swap activo.
- **Tramos:** descubrimiento desde el inicio fiable de cada activo (fijado por activo en el
  registro previo, por densidad: divisas 2004, oro 2006) hasta el 2017-12-31; confirmación del
  2018-01-01 al corte del holdout de cada activo; holdout intacto.

### 2. Las reglas: 13 entradas, 2 lados, 2 salidas, 8 activos = 416 combinaciones
Todas las entradas son **eventos** (ocurren en una barra), evaluadas al cierre y ejecutadas en la
apertura de la siguiente:

| Familia | Entrada larga (la corta es la simétrica) | Variantes |
|---|---|---|
| Cruce de medias | la EMA rápida cruza por encima de la lenta | (10, 50), (20, 100), (50, 200) |
| Ruptura de canal | el cierre supera el máximo de las N barras anteriores | N = 20, 55 |
| Momento | el ROC de N barras cruza 0 hacia arriba | N = 24, 120 |
| Reversión a bandas | el cierre vuelve dentro de Bollinger (20, k) tras cerrar fuera por abajo | k = 2,0; 2,5 |
| RSI | RSI(2) cruza 10 hacia arriba con el cierre sobre la SMA(200); RSI(14) cruza 30 hacia arriba con el mismo filtro | 2 |
| Barra grande | la barra anterior tuvo un rango de más de 2,5 ATR(14) y cerró a la baja | 1 |
| Rango asiático | el cierre supera el máximo del rango de 02:00 a 09:00 (hora del bróker), en barras que abren de 09:00 a 12:00 | 1 |

**Rango asiático, definición exacta (decisión de Adrián, 2026-11-17).** Las horas van en hora del
bróker, que es Nueva York + 7 (`core/data/tiempo.py`) y equivale a Londres + 2 salvo unas 3 semanas
al año, en que los cambios de horario de EE. UU. y de Europa no coinciden: esas semanas la ventana
va una hora corrida respecto a Londres, y se acepta. El rango es el de `nivel.rango_sesion` de
02:00 a 09:00 (vale desde que cierra la barra de las 08:00; antes está vacío). La ruptura es el
cierre cruzando el máximo del rango (el mínimo, en el corto) y solo cuenta en barras que abren de
09:00 a 12:00 del bróker. Sin nodo nuevo: `nivel.rango_sesion` y `filtro.horario` con el reloj del
bróker.

Salidas, iguales para todas: (a) stop 2 ATR y objetivo 3 ATR; (b) salida a las 24 barras con stop
2 ATR. No puede haber a la vez una posición larga y otra corta en el mismo activo (cobertura): la
segunda señal se ignora.

### 3. El descubrimiento: candidatos con control de error
Con lotes exactos, costes activos (comisión ya corregida) y swap, una combinación es candidata si:
- tiene más de 150 operaciones en el tramo;
- su Sharpe es mayor que 0,3 en la primera y en la segunda mitad del tramo, por separado;
- le gana a su referencia de ADR-0005 (la misma regla con las entradas repartidas por hora y
  trimestre, y «entrar cada día a la misma hora»), con el p-valor por bloques corregido por
  Benjamini-Hochberg a q = 0,10 sobre las 416;
- el coste es menos del 15 % de la ganancia bruta media, y sigue en positivo con el diferencial ×1,5.

Por azar, con Sharpe real 0, se esperan unas 2 o 3 candidatas de 416.

### 4. La cartera, con una regla escrita antes de medir (hasta 10 componentes)
- Se ordenan las candidatas por el **mínimo** de los Sharpe de las dos mitades.
- Se toma la siguiente si: su correlación con cada elegida (con signo, sobre los rendimientos
  diarios de los días en que alguna de las dos tiene posición, con al menos 60 días comunes; si
  hay menos, se considera correlación alta) es menor que 0,3; no hay ya otra del mismo activo,
  lado y familia; y la exposición neta a cada divisa no pasa de 3 componentes en el mismo sentido.
- Se para en 10 componentes o cuando no quedan.
- **El mismo riesgo por componente**, igualando su volatilidad en el descubrimiento, escalado para
  que la cartera tenga la volatilidad diaria de P0b. Capital y redondeo de lote, fijados en el
  registro previo; la cartera se simula como **una cuenta** con capital y margen compartidos.

### 4b. Todo opcional: Adrián elige (cambio del 2026-11-17)
Adrián decide que **ninguna combinación se excluye** y que **él elige** las estrategias de la cartera.
Para que la confirmación siga valiendo:
- **Se miden las 416.** Las 8 parejas activo-familia ya miradas desde 2018 (`numeros.md`, versión 2:
  52 combinaciones) se miden y se pueden elegir, pero van marcadas «ya mirada»: su resultado en la
  confirmación es **descriptivo** y no cuenta para pasar P1-a ni P1-b.
- **Benjamini-Hochberg sobre las 416**, no sobre 364: es lo más prudente con todas dentro.
- **La regla mecánica de §4 queda como propuesta**, no como obligación. Adrián ve el informe del
  descubrimiento (todas las combinaciones con sus métricas, solo del tramo de descubrimiento) y
  elige la cartera: la propuesta, otra, o la propuesta con cambios. Cualquier combinación vale,
  sea candidata o no; si no cumple los filtros de §3 o las restricciones de §4, el informe lo avisa.
- **La elección se registra en un commit antes de abrir la confirmación.** La cartera que se
  confirma una vez es la que eligió Adrián. Si después de ver la confirmación quiere cambiarla, la
  nueva cartera es descriptiva: para confirmarla hace falta otro tramo (el holdout, con su permiso).
- Si la cartera elegida lleva componentes «ya mirada», el contraste de P1-a se calcula también sin
  ellos, y la puerta se juzga con esa versión.

### 5. La confirmación: una sola prueba y dos puertas
La cartera se mide **una vez** en la confirmación. Contraste: la diferencia diaria entre la cartera
y su **cartera de referencia** (los mismos componentes con sus referencias de ADR-0005), con
remuestreo en bloques de 10 días hábiles, 10.000 remuestreos, una cola.

- **Puerta P1-a, «la cuenta que cobra»:** el contraste da p < 0,01 **y** `forja fondeo`, con las
  operaciones de la confirmación y el perfil de la empresa fijado en P0b, da la cartera por **apta**
  según la definición de ADR-0063.
- **Puerta P1-b, «el millón»:** además, el Sharpe de la confirmación da en la escalera con empresas
  la probabilidad mínima de P0b, sin recorte (es una sola prueba de una cartera fija: no tiene
  sesgo de selección; el recorte al 60 % del plan del objetivo se queda solo para el decaimiento en
  vivo, y lo aplica la fase 19).
- Un Sharpe de confirmación mayor que 2,5 dispara antes una auditoría de artefactos (costes, swap,
  huecos, lookahead).

### 6. La calibración (no mira los precios de la confirmación)
- **Sin ventaja:** la cadena entera sobre el descubrimiento partido en dos (descubrimiento hasta
  2010, «confirmación» de 2011 a 2017), con las señales barajadas en el tiempo, 200 semillas: el
  p-valor final tiene que salir uniforme (prueba de Kolmogorov-Smirnov a 0,01).
- **Con ventaja:** sobre el mismo tramo partido, plantando en la serie de rendimientos de 10
  componentes (copia en memoria) un efecto de Sharpe 0,6, 1,0 y 1,5: cuántos elige la selección y
  con qué Sharpe sale la cartera. Tabla en el informe antes de abrir la confirmación real.
- Si la calibración sin ventaja falla, se repite una vez con 200 semillas nuevas escritas antes; si
  vuelve a fallar, se para y se avisa.

**Cambio tras el primer intento de calibración (2026-11-23).** *Qué falló:* la calibración sin
ventaja, con las señales barajadas y 200 semillas, dio KS p = 5e-21: los p finales de la cadena
salían sesgados hacia 1 (media 0,71; el 31 % por encima de 0,9; el 1 % por debajo de 0,05). *Por
qué:* la referencia de ADR-0005 que construye `medida_spot` llevaba el diferencial y el slippage,
pero no la comisión ni el swap, que la regla sí paga; con señales al azar la regla siempre perdía
frente a su referencia (en las 40 primeras semillas de ese intento, la diferencia media diaria de la
cartera contra su referencia era de -3,5e-4, un error estándar por debajo de cero) y el contraste salía
conservador, no calibrado. *Qué se cambió:* la referencia (azar y diaria) paga ahora, en cada
entrada y en las mismas unidades (R × riesgo), la **comisión más el swap medios por operación de su
regla en el mismo tramo**, calculados de las operaciones del motor (`medida_spot.coste_medio_r`,
opción `referencia_con_costes`). Se probó antes el coste de cada gemelo con sus noches y su stop: la
comisión sale idéntica, pero el swap no, porque los gemelos de las reglas de stop y objetivo salen
también por el tiempo que duró la posición real y pagan casi la mitad; la media por operación no
depende de eso y iguala por construcción lo que paga la regla. El motor, el control de beta de las
demás fases y la propia regla no cambian. *Cuándo:* antes de medir nada del descubrimiento (la
calibración solo usa el descubrimiento partido; no hay descubrimiento, elección ni confirmación).
*Cómo no se mezcla:* los parámetros de la matriz llevan `medida: {version: 2, referencia_con_costes:
true}`, así que su huella cambia (una matriz sin esa clave es de la versión 1); `forja spot-campana
matriz --rehacer` la rehace solo cuando cambia la versión y nada más, avisa y guarda la matriz, los
tiempos y la calibración anteriores en `docs/spot/anteriores/`; se niega a rehacerla si ya hay
descubrimiento, elección o confirmación. Las pruebas de las referencias llevan la versión anotada
en el registro. *Qué sigue:* la calibración fallida (versión 1) cuenta como la primera vuelta del
plan, y la repetición que este permite (`calibrar --repeticion`) se hace con las 200 semillas
nuevas ya escritas en el registro previo (`semilla_base_repeticion` = 50000), con el método nuevo.
**Si vuelve a fallar, se para** y se avisa: no hay tercera vuelta.

*La prueba rápida* (`tests/unit/test_referencia_con_costes.py`, universo sintético con comisión y
swap distintos de cero y señales barajadas, semilla fija, unos 20 s): con la referencia de antes, el
p por combinación (media 0,72; KS 9e-5) y el de la cadena (media 0,80; KS 5e-9; el 42 % por encima
de 0,9) salen sesgados hacia 1; con la nueva, uniformes (combinación: media 0,47, KS 0,30; cadena:
media 0,55, KS 0,47). Anotación: la referencia diaria (el control de beta de ADR-0005, que no se
toca) tiene un desvío propio en esos datos (la regla le gana en media, p medio 0,29), que ya estaba
antes del cambio y no viene de los costes; como `p_referencia` es el mayor de los dos p, no vuelve
liberal el filtro por combinación, y la cadena solo usa la referencia al azar.

*Una rareza del primer intento, explicada.* Con efecto plantado de Sharpe 0,6 la cartera salió con
Sharpe medio -0,10 y el contraste «detectaba» el 44 %. No es un error: (1) el Sharpe de la cartera es
absoluto y las entradas al azar pierden por costes (con las señales barajadas, la cartera de 10 sale
con Sharpe -1,2; cifras de las 40 primeras semillas); (2) plantar 0,6 en unos 5 de los 10 componentes sube el Sharpe de la cartera unos
+1,1, no 0,6, porque son componentes poco correlacionados (5,4 × 0,6 / √10 ≈ 1,0), así que
-1,2 + 1,1 ≈ -0,1; (3) el contraste no mide el Sharpe, mide la diferencia con la referencia, que
también pierde por diferencial y slippage (media diaria -8,7e-4; su «Sharpe» de -2,9 es solo que su
desviación es tres veces menor): la diferencia pasa de -3,5e-4 (sin efecto) a +7,8e-4 (con efecto,
t = 2,15), y de ahí el p mediano de 0,013. Con la referencia corregida, el efecto 0,6 se detectará
más (la diferencia ya no parte de un déficit de costes): es lo que dirá la repetición, no lo que se
supone aquí.

**Decisión de Adrián tras la repetición (2026-11-23).** La repetición, con la referencia con costes
y las semillas nuevas, tampoco pasa la prueba de Kolmogorov-Smirnov (p = 0,001; media del p 0,44),
y la fase se paró como manda el plan. Adrián decide **aceptar la calibración por el umbral**: el
criterio pasa a ser que, sin ventaja, el contraste no rechace más del 1 % a p < 0,01 ni más del 5 %
a p < 0,05. En la repetición rechaza el 0,5 % (1 de 200) y el 1 % (2 de 200): se cumple. El
desajuste está en el centro de la distribución (sobran p entre 0,1 y 0,3), no en la cola que decide
P1-a; además las 200 semillas comparten los mismos precios y sus p no son independientes, lo que
endurece la prueba KS. La decisión se toma **después de ver la calibración y antes de medir nada
del descubrimiento o de la confirmación**, y queda dicha en el informe. Con ventaja: Sharpe 0,6 se
detecta el 76 %, 1,0 y 1,5 el 100 %.

### 7. Después de abrir la confirmación
- Los resultados de cada componente son **descriptivos**: no se quita ni se cambia nada con ellos.
- Si aparece un error después de abrirla, la repetición cuenta como segundo uso y se publican las
  dos.
- Una ampliación (P1b del plan del objetivo) sobre el mismo tramo usa α/2.
- Si pasa P1-a y no P1-b: es una cartera para una cuenta fondeada que cobre; se lleva a Adrián.
- Si no pasa ninguna: la fase cierra con su informe y se replantea con Adrián.

## Lo que hay que hacer, en orden

1. **P0b firmada por Adrián** y en un commit.
2. **La comisión** cobrada en la divisa de beneficio: ADR, prueba, y comprobar golden y paridad
   (cambian los pares que no cotizan en dólares).
3. **Los números, rehechos** para los 8 activos con la comisión corregida: lo ya mirado desde 2018
   por familia y activo (las parejas ya miradas se excluyen y se dice), y el coste frente al ATR
   en H1.
4. **ADR-0063:** la cartera como una cuenta (modifica ADR-0062: la cartera pasa de la fase 18 a la
   17, con hasta 10 miembros); qué validación sustituye a la suite para la cartera y qué es «apta»
   para ella; cómo cuenta en el registro; el examen del holdout de la cartera entera, una vez, con
   permiso, registrado por estrategia y por activo.
5. **El generador:** ampliar el de la fase 15 a H1, con `salida.stop_atr`, `salida.objetivo_atr`,
   `salida.tiempo` y riesgo por stop; un caso conocido y una prueba de lookahead por familia.
6. **La cartera como cuenta, el contraste por bloques, el nulo barajado y la función que planta el
   efecto**, con sus pruebas.
7. **Tiempos** con 20 combinaciones, y el lote.
8. **Registro previo** en un commit: las 416 combinaciones, los tramos, el inicio fiable, los
   filtros, la regla de la cartera, el capital y el redondeo, el perfil de la empresa.
9. **La calibración**, y su tabla.
10. **Descubrimiento y cartera**; luego **la confirmación**, una vez.

## Quién hace qué

| Trabajo | Quién |
|---|---|
| El plan, ADR-0063, revisar lo entregado | Opus (coordinador) |
| Comisión, generador, cartera, contraste, calibración | Sonnet, con pruebas primero |
| Lanzar lotes y transcribir | Haiku |
| Auditar antes de medir | Haiku, Sonnet y Opus |
| P0b, aprobar el plan y el ADR, el examen del holdout y la demo | **Adrián** |

## Criterios de cierre

- [x] P0b firmada (`docs/objetivo-1m/p0.md`)
- [x] Comisión corregida con su ADR (ADR-0064, propuesta); golden y paridad comprobados
- [x] Números rehechos para los 8 activos (`numeros.md`, versión 2)
- [x] ADR-0063 aprobado
- [x] Generador con caso conocido y prueba de lookahead por familia (`core/banco/generador_spot.py`: 13 entradas, 52 grafos por activo, 416 con los ocho)
- [x] Cartera como cuenta, contraste por bloques y calibración programados con pruebas
- [x] El flujo de la campaña (`forja spot-campana`, pasos 7 a 10) programado con pruebas sobre un almacén sintético; sin ejecutar nada sobre datos reales
- [x] Registro previo en un commit anterior a la primera medida (c319792; rehecho en daa9a78 con el método v2, antes del descubrimiento)
- [x] Calibración con su tabla (dos intentos que no pasan KS; aceptada por el umbral por Adrián, §6)
- [x] Descubrimiento, cartera y confirmación, con su informe y las puertas P1-a y P1-b contestadas (0 candidatas; Adrián decide no abrir la confirmación: P1-a y P1-b, no)

## El flujo de la campaña: `forja spot-campana`

Programado y probado con un almacén sintético (`tests/unit/test_flujo_spot_campana.py`); todavía no
se ha lanzado nada sobre datos reales. Cada paso lee solo de la matriz fijada y de lo que dejó el
anterior (todos los JSON que enlazan pasos llevan su hash):

| Comando | Qué escribe |
|---|---|
| `matriz` | `docs/spot/matriz.json`: las 416 combinaciones con el hash de su grafo, los tramos por activo (el corte del holdout sale de `asegurar_corte`), la marca «ya mirada» de las 52 de las 8 parejas y **todos los parámetros del registro previo**, entre ellos la versión del método de medida. No se puede sobrescribir con otra, salvo `--rehacer` si solo cambia esa versión (guarda la anterior en `anteriores/`). |
| `tiempos` | `docs/spot/tiempos.json`: 20 combinaciones con semilla, extrapolación a 416, a la calibración y a la confirmación. Como no selección. |
| `calibrar` | `docs/spot/calibracion.json`: nulo barajado sobre el grafo real y efecto plantado, solo sobre el descubrimiento partido en 2011. `--repeticion`, una vez, con las semillas nuevas fijadas en la matriz. Como no selección. |
| `descubrir` | `docs/spot/descubrimiento.{json,md}`: las 416 con sus métricas del descubrimiento (selección), filtros del §3, BH sobre las 416, candidatas, «ya mirada» y la cartera propuesta (con y sin «ya mirada»). |
| `elegir` | `docs/spot/eleccion.json`, sellado, con avisos. Hay que commitearlo antes de confirmar. |
| `confirmar` | `docs/spot/confirmacion.json`: contraste por bloques con y sin «ya mirada», cuenta única, `fondeo` con el perfil de P0b, P1-a y P1-b. Se niega sin la elección commiteada y si ya hay un resultado; `--segundo-uso` lo repite, marcado, y publica las dos. |
| `informe` | `docs/spot/campana-spot.md`, con una sola nota. |

**Lectura de §4b que hay que confirmar:** si la cartera elegida lleva «ya mirada», las puertas P1-a
y P1-b se juzgan con **la cartera sin ellas** (contraste, cuenta con `fondeo`, Sharpe y escalera,
con el riesgo reigualado); la cartera completa se publica como descriptiva.

Resultados sobre datos pasados.

## Auditoría de la primera versión (2026-11-17)

**Método y hechos (Sonnet): aceptar con cambios.** Las cifras estaban bien copiadas. El p-valor era
decorativo frente al listón de Sharpe 3,3; con 9.000 combinaciones se esperaban de 30 a 55
candidatas de ruido, y el filtro de correlación favorecía al ruido; el generador no hace H1 ni
salidas; la calibración leía la confirmación; el riesgo por componente no cabía en el lote mínimo;
el contraste tenía que ser contra la referencia de ADR-0005; la comisión mal cobrada afecta a 24
de 28 pares.

**Diseño (Opus): no aprobable tal cual.** Contradecía ADR-0062 (la cartera estaba en la fase 18,
hasta 10 miembros) y la puerta P1 (que exige «apta»); se saltaba el control de beta en la
confirmación; lo ya mirado solo estaba contado en 4 activos; tomaba P0b por Adrián; el Sharpe 3,3
no es alcanzable y no lo decía; la regla de la cartera elegía lo más sobreajustado; la calibración
pasaba siempre; reglas demasiado vagas; largo y corto a la vez es cobertura; faltaban reglas para
después de abrir la confirmación.

Todo lo anterior está corregido en esta versión, salvo lo que depende de Adrián (P0b) y de ADR-0063.

## Resultado (2026-11-23)

**La fase 17 cierra sin estrategia.** Las 416 combinaciones (13 entradas de evento × 2 lados × 2
salidas × 8 activos, H1, costes con la comisión corregida y swap) se midieron en el tramo de
descubrimiento (inicio fiable a 2017-12-31): **ninguna pasa los filtros del §3**. 388 tienen más de
150 operaciones; ninguna de ellas tiene Sharpe > 0,3 en las dos mitades. Solo 69 de 416 ganan
dinero; la mediana del Sharpe es −0,36; en las mejores, el coste se come del 60 % al 100 % de la
ganancia bruta. Lo más cercano (EURUSD, RSI(14) en corto, salida a las 24 barras: 0,52 y 0,73 por
mitades) tiene 123 operaciones en 14 años y q de BH 0,195. Por azar se esperaban 2 o 3 candidatas
falsas; salieron 0. Informe: `docs/spot/descubrimiento.md` y `docs/spot/campana-spot.md`.

- **La confirmación no se abrió**, por decisión de Adrián: el tramo de 2018 al corte del holdout
  queda limpio para la próxima hipótesis. P1-a y P1-b: no.
- **Calibración:** el primer intento descubrió que la referencia no pagaba comisión ni swap (contraste
  conservador); se corrigió antes de medir. La repetición no pasó KS (p = 0,001) pero rechaza el
  0,5 % a p < 0,01 sin ventaja; Adrián la aceptó por el umbral (§6). Detecta un Sharpe 0,6 el 76 %.
- **Lo que queda hecho y sirve después:** la comisión en divisa de la cuenta (ADR-0064, en propuesta),
  el generador spot en H1, la cartera como una cuenta con flotante intradía, el contraste por bloques
  con la referencia con costes, el flujo `forja spot-campana`, el límite de cuentas a la vez por
  empresa en la escalera.
- **Según ADR-0062**, la fase 18 (escalera y reto) solo va si la 17 cumple P1: no va. Se replantea
  con Adrián.

Resultados sobre datos pasados.

