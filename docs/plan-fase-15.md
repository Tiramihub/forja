# Plan de la fase 15: banco de reglas y campaña binaria

**Estado:** cerrada (2026-11-16). Aprobada por Adrián el 2026-11-15, con el pago, los vencimientos, los activos y las
fuentes del plan tal como están. Tercera versión: la primera y
la segunda pasaron por los auditores y fueron rechazadas (al final).

## El objetivo y el camino

Todas las estrategias rentables que se puedan encontrar, en todos los activos que se puedan operar,
automatizadas, para cuentas fondeadas y para binarias, cuanto antes.

| Fase | Qué hace | Por qué en ese orden |
|---|---|---|
| **15 (este plan)** | El banco de reglas piloto y su **campaña binaria** | Una binaria solo necesita la señal de entrada: ni stop ni gestión. Es lo más rápido de medir, es lo que Adrián opera a diario y es donde salió la única regla confirmada (AUDNZD) |
| **16** | La campaña **spot** del mismo banco, para cuentas fondeadas | Necesita decidir cómo se valida y se opera una cesta, y un nodo nuevo. Se planifica con el banco ya hecho |
| **17** | Escala: más fuentes, más activos, los nodos que pida el banco | Solo si las dos anteriores dejan algo que escalar |

## Lo que hay que saber antes de aprobar

**Qué puede ver esta fase.** La campaña mide del orden de 25 000 combinaciones, como la campaña
binaria anterior. Con esa cantidad, el listón de cada una sube:

| Contratos de la regla en el descubrimiento | Acierto mínimo para pasar |
|---|---|
| 500 | 65,8 % |
| 2000 | 60,7 % |
| 10 000 | 57,9 % |

El punto de equilibrio con un pago del 80 % es el 55,6 %. Una regla con un 58 % de aciertos y 2000
contratos no se va a ver; AUDNZD (60,6 % con 2424) cabe por poco. La fase encuentra ventajas
grandes o reglas muy frecuentes, y nada más.

**Qué cabe esperar.** Las 26 parejas ya medidas en spot salen todas rechazadas con la medida válida
(`docs/fondeo/diagnostico.md`). Para una regla pública, el auditor de método estima en un 10 % o
menos la probabilidad de confirmarse en spot. En binarias el método ya encontró una regla, pero
tampoco hay que contar con muchas. El valor de la fase es lo que confirme y dejar hecha la cadena
que mide cualquier banco de reglas con la misma vara.

**De dónde salen las reglas.** De lo que se puede leer con un programa sin cuenta y sin saltarse
las condiciones de nadie:

| Fuente | Reglas útiles de un activo (estimación) |
|---|---|
| Unos 30 repositorios de GitHub con EA de MT4/MT5 y licencia abierta (MIT, GPL, Apache), clonados | De 70 a 100 después de quitar rejillas y repetidas |
| `je-suis-tm/quant-trading` y `QuantConnect/Tutorials` (GitHub, Apache-2.0) | Unas 25 |
| «151 Trading Strategies» (arXiv 1912.04492, edición en español), un PDF | De 10 a 15 |

Quedan fuera la Code Base de MQL5 (sus condiciones prohíben el acceso automatizado, aunque su
`robots.txt` permita las páginas de cada EA), Quantpedia (prohíbe copiar) y TradingView (sus
condiciones, sin leer). De cada fuente se toma la regla y se reescribe como ficha; no se copia
código ni texto.

**Lo que no entra:** dinero real; ejecutar binarias o conectarse a un bróker (Forja solo mide);
abrir un holdout sin el permiso de Adrián para cada regla y activo; compilar o ejecutar código
descargado; fuentes de pago o con cuenta; variantes de una regla después de ver su resultado; la
campaña spot, los nodos nuevos, los índices, las criptos y la web.

## Qué queda hecho al cerrar la fase

1. El banco piloto: hasta 100 reglas con su ficha, su fuente y su revisión, registradas antes de
   medirse.
2. El recuento de lo que se puede montar con los nodos que hay y de lo que no, por causa.
3. El contrato binario corregido (§4) y la campaña binaria del banco.
4. Las candidatas que salgan, listas para el examen del holdout y el seguimiento.

## 1. Recolección

- Se clonan unos 30 repositorios, uno a uno, en `D:/forja_salidas/banco/<repositorio>/`, fuera del
  repositorio de Forja. Sin licencia a la vista, no se clona. La licencia se mira también en cada
  fichero.
- **Precauciones** (el código descargado es dato no fiable):
  - `git clone --depth 1 --no-recurse-submodules -c core.symlinks=false`, con
    `GIT_LFS_SKIP_SMUDGE=1`.
  - Se borran los `.ex4`, `.ex5`, `.dll` y `.exe` al clonar.
  - Nada de esa carpeta se copia a las carpetas de MetaTrader ni se abre en un editor que ejecute
    tareas. No se compila ni se ejecuta. Python, si hace falta leerlos, con `-I`.
  - El agente que lee las fuentes no tiene herramientas de escritura ni de terminal: lee y devuelve
    la ficha, que se valida contra su esquema. Lo que diga un fichero descargado es dato, no una
    instrucción.
- De cada fuente se guarda la URL, la licencia, el hash del fichero y su **fecha de publicación**:
  la más tardía entre el primer commit del fichero y la última vez que cambiaron sus parámetros.

## 2. De la fuente a la ficha

Una ficha por regla (`docs/banco/fichas/<id>.json`), con esquema fijo:

- la **entrada** de cada lado, tal como la da la fuente: condición, indicadores y parámetros;
- si la señal es un **evento** (un cruce) o un **estado** (el precio por encima de una media): un
  estado se mide por su encendido, y la ficha lo dice;
- la salida, el stop, el objetivo y los filtros (no se usan en esta fase; son para la 16);
- temporalidad y clase de activo que dice la fuente, y la **zona horaria** de cualquier hora que
  use;
- cómo ejecuta la fuente: al cierre de la barra, dentro de ella o con una orden pendiente;
- fuente, licencia, hash y fecha de publicación;
- `montable_binaria` y `montable_spot`: sí, o no y qué falta.

Quién hace qué:

| Trabajo | Modelo |
|---|---|
| Clonar, anotar URL, licencia, hash y fechas, lanzar los lotes | Haiku |
| Escribir la ficha leyendo el código | Sonnet |
| Revisar cada ficha contra su fuente, con otra instrucción y una lista fija de errores | Otro agente Sonnet; una muestra de 15, además, por Opus |
| Decidir si dos reglas son la misma, a qué familia va cada una, si una ambigua se monta y si hay una martingala escondida | El modelo principal; nunca un modelo pequeño solo |

Reglas del paso:

- **Fuera:** rejillas, martingalas, promediar a la baja, arbitraje y lo que lee ticks o el libro de
  órdenes. Se cuentan.
- **Señal al cierre.** Forja decide al cierre de la barra y ejecuta en la apertura de la siguiente.
  Una regla que entra dentro de la barra se monta con su condición evaluada al cierre y la ficha lo
  marca como cambio. Si el cambio la desnaturaliza (un scalper de ticks), no se monta.
- **Entradas con orden pendiente en un nivel** (comprar si el precio toca el máximo del rango):
  evaluadas al cierre son otra apuesta. En esta fase se marcan «no equivalente» y no se miden.
- **Indicadores que repintan:** no se montan.
- **Parámetros:** los que trae el código por defecto. Los ficheros `.set` no se usan.
- **Temporalidad:** la campaña mide en M5 y M15. Una regla escrita para una de las dos se mide en
  esa. Una regla sin temporalidad se mide en las dos. Las de otras temporalidades no se miden en
  esta fase y se cuentan.
- **Repetidas:** misma lógica y mismos parámetros, una sola ficha. Misma lógica con otros
  parámetros: se queda la de fecha de publicación más antigua y las otras se anotan como variantes
  no medidas.
- **Ambigua:** no se monta. No se completa una regla con lo que «seguramente quería decir».
- **La revisión** deja un fichero por ficha (`docs/banco/revision/<id>.json`) con cada discrepancia
  y cómo se resolvió. Errores que se comprueban siempre: zona horaria, ejecución dentro de la barra,
  repintado, parámetros por defecto frente a `.set`, un lado frente a los dos, evento frente a
  estado, y periodos o desplazamientos de barra mal leídos.

## 3. De la ficha al grafo de señal

Un generador determinista (`core/banco/`), una función por familia, convierte la entrada de cada
lado de una ficha en un grafo con una sola orden de ese lado. La IA escribe fichas; no escribe
grafos.

- Solo con los nodos que hay. Lo que no se pueda montar se cuenta por la pieza que falta: ese
  recuento decide los nodos de las fases 16 y 17.
- Cada familia del generador lleva una prueba con un caso conocido: una ficha de ejemplo y el grafo
  exacto que debe salir.
- Mínimo para medir: 50 reglas con entrada montable. Si no se llega, la fase se cierra con el
  recuento.

## 4. El contrato binario, corregido

La auditoría encontró cuatro cosas en el método actual que hay que arreglar antes de usarlo con
reglas. Son un cambio del contrato (versión 4) y van en el ADR de la fase:

1. **La tasa base, por hora.** Hoy lo exigido es el mayor entre el punto de equilibrio y el acierto
   de entrar en **cualquier** barra del mismo lado. Una regla que solo entra en la apertura de una
   sesión puede superarlo con la deriva de esa hora. La tasa base pasa a calcularse con las barras
   de las mismas horas del servidor en que entra la regla, en su proporción.
2. **Sin huecos.** Un contrato solo vale si entre su entrada y su vencimiento no falta ninguna
   barra. Hoy un contrato abierto el viernes puede liquidarse el domingo.
3. **Solo en su dirección.** La campaña actual mide cada señal en los dos sentidos. Una señal de
   compra del banco se mide como compra; su inversa no es una regla publicada.
4. **El examen, igual que la campaña.** El examen del holdout binario no quita los contratos de
   barras con spread anómalo, y la campaña y el seguimiento sí. Se iguala.

Antes de tocar nada se reproducen, con el contrato de hoy, las cifras de la campaña anterior
(25 054 pruebas, 27 hipótesis y 1 confirmada) y la medida de AUDNZD, para saber que el cambio no
rompe lo que había. Después se dice cuánto cambian con el contrato nuevo.

## 5. La campaña binaria

- **Qué se mide:** cada regla, por lado, en cada activo, en M5 o M15 según su ficha, con
  vencimientos de 1, 3 y 5 barras. Sin combinaciones de dos reglas.
- **Activos:** los 28 pares de divisas y el oro, que son los que el método binario ya mide. Los
  índices nunca pasaron por él y las criptos no tienen precio de compra en los datos.
- **El contrato:** cada encendido de la señal, sin solapes, sobre el precio medio; entra en la
  apertura de la barra siguiente y se liquida al cierre de la del vencimiento. Sin los contratos de
  barras con spread anómalo.
- **La matriz, fijada antes de medir.** Para cada combinación se cuentan, solo con las señales y
  sin mirar ningún resultado, los contratos que tendría en el descubrimiento. Las que no llegan a
  1500 salen. El número de pruebas queda escrito en el registro previo.
- **Descubrimiento y confirmación.** El tramo anterior al holdout se parte en descubrimiento (60 %)
  y confirmación (40 %). En el descubrimiento pasa lo que supera lo exigido con la prueba binomial
  y Benjamini-Hochberg (q < 0,05) sobre toda la campaña, y además es estable en tercios. Lo que
  pasa se registra como hipótesis **antes** de mirar la confirmación, se mide ahí una sola vez y se
  corrige otra vez entre las hipótesis.
- **La fecha de publicación manda.** Si una regla se publicó después de que empiece el tramo de
  confirmación de un activo, su autor pudo afinarla con esos datos: esa confirmación se marca
  «contaminada» y no cuenta. La regla solo es candidata en ese activo si el tramo posterior a su
  fecha tiene 300 contratos o más con un acierto por encima de lo exigido. Si no los tiene, lo
  único que la puede respaldar es el seguimiento.
- **Registro previo:** las fichas, sus revisiones, los grafos con su hash, la instrucción de cada
  agente, las decisiones sobre reglas repetidas y ambiguas y la matriz de pruebas van en un commit
  **antes** de la primera medida.
- Todo va al registro de pruebas. La campaña se puede parar y reanudar.

**Las candidatas no son resultados.** Con una o dos confirmadas, que una sea falsa es un riesgo
real. El camino de cada una:

1. **El examen del holdout,** con el permiso de Adrián, una vez. Con varias candidatas, el umbral
   de cada examen se divide entre el número de candidatas examinadas.
2. **El seguimiento hacia delante** con la prueba de Wald, como AUDNZD. Cinco seguimientos nuevos
   como mucho, elegidos por el orden de su confirmación (el orden queda fijado antes de congelar
   ninguno), cada uno con la quinta parte del nivel de error y un tope de 1500 contratos. No se
   congela una regla que, a su ritmo de contratos, tardaría más de 24 meses en decidirse.

## 6. Calibración y tiempos, antes de medir el banco

1. **Tiempos:** cuánto tarda una regla en un activo, medido con 20 reglas. Con eso se fija el
   tamaño del lote y el de la calibración.
2. **Sin ventaja no se confirma nada.** La matriz del banco con señales al azar que entran con la
   misma frecuencia por hora que cada regla, sobre los datos reales, con 20 semillas. Como mucho
   una de las 20 pasadas puede confirmar algo. Estas pruebas van marcadas como calibración y no
   cuentan en la N de ninguna familia. Si los tiempos no dan para la matriz entera, se usa una
   muestra de ella fijada antes de correr.
3. **Con ventaja, cuánto se confirma.** Se planta en los precios un sesgo a una hora fija (una
   función nueva: la calibración que hay planta una reversión tras una racha) que da aciertos del
   55, 58, 60 y 65 %, y se mide cuántas veces la cadena entera lo confirma con los contratos reales
   de la matriz. Esa tabla va en el informe antes de abrir los resultados del banco.

## 7. Lo que hay que programar

Por orden; lo que no depende de las fichas va en paralelo con la recolección.

1. La reproducción de la campaña anterior y de AUDNZD como prueba de regresión.
2. El contrato versión 4: tasa base por hora, sin huecos, una dirección, y el examen sin barras
   anómalas.
3. El esquema de la ficha y el de la revisión, con su validador.
4. El generador de grafos de señal por familia, con su caso conocido.
5. La campaña binaria sobre grafos: la matriz con el recuento previo, la fecha de publicación y la
   marca de contaminada. Reutiliza la partición, las dos correcciones, la estabilidad y el registro
   previo de hipótesis que ya existen.
6. El lote reanudable y en paralelo por activo.
7. El seguimiento con nivel de error y tope configurables.
8. La calibración: las señales al azar por hora, la ventaja plantada a una hora y las pruebas
   marcadas como calibración.
9. El informe: el embudo (fuentes, fichas, montables, matriz, hipótesis, confirmadas, candidatas) y
   el recuento de lo no montable.

## Criterios de cierre (para §15)

- [ ] Repositorios y PDF en `D:/forja_salidas/banco/`, con su inventario en `docs/banco/fuentes.json`
- [ ] Una ficha y un fichero de revisión por regla del piloto, válidos contra su esquema
- [ ] Muestra de 15 fichas revisada por Opus, con su informe
- [ ] Generador de grafos de señal, con un caso conocido por familia
- [ ] Recuento de montables y no montables por causa en `docs/banco/recuento.md`
- [ ] Las cifras de la campaña anterior y de AUDNZD reproducidas con el contrato de hoy
- [ ] Contrato versión 4 con sus pruebas, y cuánto cambia lo anterior
- [ ] Registro previo del lote, con la matriz y su número de pruebas, en un commit anterior a la primera medida
- [ ] Tiempos medidos con 20 reglas
- [ ] Calibración: como mucho 1 de 20 pasadas al azar con alguna confirmación, y la tabla de la ventaja plantada
- [ ] Campaña binaria: descubrimiento, hipótesis registradas, confirmación y su informe en `docs/banco/campana-binaria.md`
- [ ] Las candidatas, con su fecha de publicación y su tramo posterior, listas para el examen

El examen del holdout y el seguimiento de las candidatas dependen del permiso de Adrián y no
cierran la fase.

## Lo que queda fijado para la fase 16 (spot)

- La prueba confirmatoria, en la clase de activo de la fuente; las otras clases, como réplica
  descriptiva. El oro y las criptos no forman cesta.
- La referencia no es el retorno de la clase sino la misma regla con las entradas repartidas por
  hora y trimestre (ADR-0005 y ADR-0055).
- Una regla confirmada en una cesta rinde poco en cada activo y la validación activo a activo la
  tumbaría: hay que decidir, con su ADR, cómo se valida y se opera una cesta como una sola cuenta, y
  qué pasa con el holdout, que hoy es por activo.
- Un stop en pips no se traslada de un par a un índice sin cambiar la regla: la traducción entre
  clases es una transformación registrada o no se hace.
- El p-valor, por remuestreo en bloques; la calibración, plantando el efecto en los precios.
- Fuera las reglas diarias de un solo lado en índices y las que tienen un stop de pocos
  diferenciales (lo que enseñó el diagnóstico de la fase 14).
- El nodo `salida.stop_nivel` y las entradas con orden pendiente en un nivel.

## Decisiones que son de Adrián

1. **El pago y los vencimientos de su bróker de binarias.** El plan usa un pago del 80 % y
   vencimientos de 1, 3 y 5 barras en M5 y M15 (de 5 a 75 minutos), los de la campaña anterior. Si
   su bróker paga otra cosa o no ofrece esos vencimientos, cambia lo que se mide.
2. **Los activos:** los 28 pares de divisas y el oro. Si quiere índices o criptos en binarias, van
   después, con su propia calibración.
3. **Las fuentes:** repositorios de GitHub con licencia y el PDF. La Code Base de MQL5, Quantpedia
   y TradingView, fuera.
4. **Rejillas y martingalas:** fuera. Las reglas sin stop sí entran, porque una binaria no lo usa.
5. **Cupo de la suscripción:** escribir y revisar unas 100 fichas con Sonnet, y una muestra con
   Opus.

## Precisiones al implementar (2026-11-15)

- **Clonado:** `--filter=blob:none` en vez de `--depth 1`, porque las fechas de publicación salen
  del historial. Las demás precauciones no cambian.
- **Fecha de publicación:** la del último commit que tocó el fichero. Es más tardía que la del plan
  (el último cambio de parámetros), así que marca «contaminada» de más, nunca de menos.
- **Ficha y generador:** la entrada de cada lado se escribe como un árbol de condición con
  vocabulario fijo (operadores y operandos), y el generador lo traduce pieza a pieza. «Una función
  por familia» pasa a ser una por tipo de pieza, con su caso conocido; lo no montable se cuenta por
  la pieza que falta.
- **Quién lee las fuentes:** un lanzador (`scripts/banco_fichas.py`) mete el fichero en el mensaje
  y llama a Claude Code sin ninguna herramienta, desde una carpeta vacía. La respuesta se valida
  contra el esquema y el hash, la URL y las fechas se toman del inventario, no del modelo.

- **Fuentes aplazadas a la fase 16:** la Strategy Library de `QuantConnect/Tutorials` (es texto
  HTML, no código) y el PDF de las 151 estrategias. Sus reglas son diarias o mensuales, de acciones
  y ETF, y esta campaña mide M5 y M15 en divisas y oro: leerlas ahora gastaría cupo en reglas que
  la fase no mide. El PDF no se descarga en esta fase. Lista de ficheros que se leen:
  `docs/banco/candidatos.json` (172, fijada antes de leer ninguno).

- **Rejilla o martingala como gestión, no como entrada:** un EA con una regla de entrada normal y
  una rejilla o martingala que añade posiciones después se marca, queda fuera del spot y **sí** se
  mide en binarias por su primera entrada, que es lo único que una binaria usa. Si la entrada no
  existe sin la rejilla, queda fuera de todo. Decidido al ver el piloto de 8 fichas (0 montables),
  antes de leer el resto y de medir nada.

- **Hueco entre la señal y la entrada:** el contrato 4 exige barras seguidas desde la barra de la
  señal hasta el vencimiento, no solo desde la entrada. Una señal del viernes que entra el domingo
  no es la regla.
- **Horas de servidor:** una hora que la fuente da en hora del servidor se interpreta como la de un
  servidor MetaTrader habitual (EET, UTC+2 o UTC+3) y se convierte a la zona de los datos. Es una
  suposición declarada en el grafo y en el recuento; las horas en hora local del PC o de zona
  desconocida no se montan.
- **La cifra de AUDNZD:** el «60,6 % con 2424 contratos» es la medida sin el filtro de spread. Con
  el contrato 3 (sin barras anómalas) son 1305 de 2182 (59,8 %) en el descubrimiento y 971 de 1619
  (60,0 %) en la confirmación.

- **El mínimo de 50 reglas (decisión de Adrián, 2026-11-16):** el banco de los 29 repositorios
  dio 14 fichas montables (28 reglas contando cada lado). Adrián decide: intentar llegar a 50 y,
  si no se llega, medir lo que haya. Para acercarse se añade una fuente con licencia,
  `freqtrade/freqtrade-strategies` (GPL-3.0): estrategias en Python que deciden con la vela
  cerrada, casi todas en 5 minutos, escritas para cripto y medidas aquí en divisas y oro. Sus
  candidatos se fijan antes de leerlos y todo queda registrado antes de la primera medida.
- **Lo que limita la fecha de publicación:** el tramo de confirmación empieza hacia 2014-2015 y el
  holdout entre 2022 y 2024 según el activo. Una regla publicada después solo puede ser candidata
  por su tramo posterior a la fecha, y si se publicó después del holdout, solo por el seguimiento.

## Resultado (2026-11-16)

- **Banco:** 235 ficheros leídos de 30 repositorios con licencia, 227 fichas, **24 montables (39
  reglas contando cada lado)**. El plan pedía 50; Adrián decidió medir lo que hubiera.
- **Campaña** (`docs/banco/campana-binaria.md`): 4390 pruebas, **20 hipótesis, ninguna confirmada
  y ninguna candidata.** Todas quedan «solo seguimiento»: sus reglas se publicaron después del
  inicio del tramo de confirmación y no tienen 300 contratos posteriores a su fecha.
- **Qué son las 20:** dos reglas de reversión (el rebote en la banda de Bollinger de 2,5 con RSI
  extremo, y el cruce del RSI por 30 y 70), en M5 y en cruces del AUD, el NZD y el CHF. Aciertan
  del 59 al 61 % en el descubrimiento y del 52 al 59 % en la confirmación: casi todas se desinflan.
- **La que mejor aguanta** es el rebote de Bollinger en AUDNZD M5 a 3 barras, largo: 61,1 % (2125
  contratos) y 59,0 % (1520). Es el mismo efecto, en el mismo par y con la misma duración, que la
  regla ya confirmada en la fase 10: una fuente pública independiente lo vuelve a encontrar, pero no
  es una ventaja nueva.
- **Calibración:** 0 de 20 pasadas al azar con alguna hipótesis. Una ventaja plantada del 60 % se
  detecta 0, 6 y 10 veces de 10 con 1500, 7094 y 24 791 contratos; una del 58 %, casi nunca.
- **Lo que enseña:** leer reglas públicas rinde poco (una de cada diez es montable) y lo que sale
  no se puede confirmar por su fecha. La búsqueda sigue con reglas generadas (ADR-0062).
- **Pendiente, fuera del cierre:** habilitar el seguimiento con el contrato 4 si Adrián quiere
  seguir alguna de las 20; la convención de hora de los EA que miran `Hour()` dentro de la barra.

## Auditoría (2026-11-15)

**Primera versión** (banco, campaña spot por cestas, binarias, un nodo y la web): rechazada por los
tres auditores.

- **Hechos (Haiku):** las cifras de las fuentes eran estimaciones; TradingView, sin comprobar; diez
  estrategias medidas, no nueve; la potencia en índices era peor de lo escrito.
- **Método (Sonnet):** quien publicó la regla ya la optimizó, así que sí hace falta un tramo de
  confirmación; la cesta y la validación por activo eran incompatibles; regresar sobre el retorno
  de la clase no controla la deriva; el diseño por cesta no habría encontrado AUDNZD.
- **Diseño (Opus):** partir la fase y empezar por las binarias; el plan tomaba por Adrián el pago,
  los vencimientos y los activos; faltaban el fichero de revisión por ficha y las precauciones al
  clonar.

**Segunda versión** (banco y campaña binaria «sin cambios» respecto al método anterior): rechazada
por el auditor de método.

- **Método (Sonnet):** el método no se podía reutilizar sin cambios. La tasa base no vale para
  reglas con hora; la confirmación no descuenta el afinado de una regla publicada después de su
  frontera; con 25 000 pruebas solo se ven aciertos del 61 % con 2000 contratos; la campaña medía
  cada señal en los dos sentidos; el examen no excluía las barras anómalas; los contratos podían
  cruzar un hueco; el método solo cubre 29 activos; repartir el nivel de error entre cinco
  seguimientos no cabía en el tope de 800 contratos.
- **Hechos (Haiku):** la calibración binaria que hay planta una reversión tras una racha, no un
  sesgo a una hora; el seguimiento no admite hoy otro nivel de error; `filtro.azar` no reparte por
  hora; de los repositorios salen de 70 a 100 reglas, no de 150 a 250.

Esta tercera versión incorpora las dos vueltas y **no ha pasado una tercera**.

**Auditoría de método del código, antes de medir (Sonnet, 2026-11-16).** Veredicto: se puede medir
tras corregir cuatro cosas. Sin lookahead ni fuga del holdout; el contrato 4 hace lo que dice el
ADR; las 6 traducciones de ficha a grafo comparadas con su código fuente son correctas.

- **Todas las reglas del banco son «contaminadas»:** la frontera de la confirmación cae entre
  2014 y 2016 y la regla más antigua es de 2020. Ninguna puede acabar confirmada: solo candidata
  por su tramo posterior o seguimiento.
- **La candidata contaminada era un umbral sin control de error** (una regla sin ventaja lo pasaba
  la mitad de las veces). Se cambia: p < 0,05 dividido entre las hipótesis contaminadas con tramo
  posterior, y que la confirmación no la contradiga.
- **La tasa base no descontaba la reversión de una barra:** apostar contra la barra anterior
  acierta entre el 51 y el 54 % en el precio medio, sin regla alguna. La base se estratifica
  también por el signo de la barra de la señal. El auditor sospecha, sin comprobarlo, que la regla
  de AUDNZD sea en parte ese efecto.
- **Faltaban la calibración, los tiempos y la matriz en un commit**, que el plan pone antes de la
  primera medida.
- Menores: la corrección entre hipótesis no debe incluir las contaminadas; el umbral del examen no
  se dividía entre las candidatas; la hora de un EA que mira `Hour()` dentro de la barra va una
  barra por delante (ningún grafo actual usa horas).

**Sin comprobar todavía:** las condiciones de uso de TradingView y de arXiv, la licencia fichero a
fichero de cada repositorio (se mira al clonar) y los tiempos de la campaña.

Resultados sobre datos pasados.
