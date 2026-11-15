# Plan de la fase 15: banco de reglas piloto

**Estado:** borrador (2026-11-15). Falta la auditoría de los tres modelos, el diagnóstico de la fase
14 y la revisión de Adrián.

## El objetivo

Todas las estrategias rentables que se puedan encontrar, en todos los activos que se puedan operar,
automatizadas, para cuentas fondeadas y para binarias, cuanto antes.

Esta fase monta la cadena que convierte reglas publicadas en estrategias medidas, y la prueba de
punta a punta con un lote piloto de hasta 100 reglas sobre los 39 activos del almacén, en spot y en
binarias. Si la cadena funciona y deja reglas que medir, la fase 16 la escala.

## Lo que hay que saber antes de aprobar

**Qué se puede detectar.** Con unas 400 pruebas en el lote y los años que hay antes del holdout
(unos 20 en divisas y oro, de 10 a 12 en índices), una regla tiene que rendir un Sharpe neto anual
de 0,8 a 1,1 **en la cesta de su clase de activo** para confirmarse. La cuenta es aproximada (t =
Sharpe por la raíz de los años); esta fase la mide con un control antes de buscar (§6). Medir la
regla sobre toda la cesta de una clase, y no activo a activo, es lo que da más potencia: si una
ventaja es real suele aparecer en varios activos parecidos, y la cesta la suma.

**De dónde salen las reglas.** Lo que averiguó la investigación de fuentes (las notas están fuera del
repositorio; lo esencial, aquí):

| Fuente | Se puede leer con un programa, sin cuenta | Reglas útiles de un activo (estimación) |
|---|---|---|
| Repositorios de GitHub con EA de MT4/MT5 y licencia abierta (MIT, GPL, Apache) | Sí: se clonan | De 150 a 250; hay que quitar rejillas y variantes repetidas |
| `je-suis-tm/quant-trading` y `QuantConnect/Tutorials` (GitHub, Apache-2.0) | Sí | Unas 25 |
| «151 Trading Strategies» (arXiv 1912.04492) | Sí, un PDF | De 10 a 15 de las 151 (el resto son opciones, renta fija o carteras) |
| MQL5 Code Base | **No.** Sus condiciones prohíben el acceso automatizado, además del `robots.txt` | Queda fuera |
| Quantpedia | Sus condiciones prohíben copiar el contenido | Queda fuera |
| TradingView | Prohíbe el acceso automatizado | Queda fuera |

El scraping masivo que se puede hacer sin saltarse las condiciones de nadie es clonar repositorios
con licencia. El piloto sale de las tres primeras filas.

**Lo que no entra:** dinero real; abrir un holdout o poner un EA en la demo sin el permiso de Adrián
para cada caso; compilar o ejecutar código descargado; fuentes de pago o con cuenta; variantes de
una regla después de ver su resultado; bajar el listón para que salgan más.

## Qué queda hecho al cerrar la fase

1. El **banco piloto**: hasta 100 reglas, cada una con su ficha, su fuente y su grafo, registradas
   antes de medirse.
2. La **campaña de reglas** en spot: cada regla sobre la cesta de cada clase de activo, con una
   prueba formal y Benjamini-Hochberg sobre todo el lote.
3. La **campaña binaria** de las reglas intradía del banco.
4. Las confirmadas, por la validación completa y `forja fondeo`, y las confirmadas en binarias, en
   seguimiento.
5. El recuento de lo que no se pudo montar y por qué: decide los nodos de la fase 16.
6. La medida de cuánto tarda y de cuánta potencia hay de verdad: decide si la fase 16 escala.

## 1. Recolección

- Se clonan los repositorios candidatos (la lista de 28 de la investigación, sin los que no tienen
  licencia y sin los que anuncian rejillas o martingalas) en `D:/forja_salidas/banco/<repositorio>/`,
  fuera del repositorio de Forja. Es dato no fiable: se lee, no se compila ni se ejecuta.
- El PDF de «151 Trading Strategies» se baja una vez.
- De cada fuente se guarda la URL, la licencia, la fecha de publicación (la del primer commit del
  fichero o la del artículo) y el hash del fichero.

## 2. De la fuente a la ficha

Un modelo (Haiku o Sonnet, con la suscripción de Claude Code, por lotes) lee cada fuente y escribe
una **ficha** con esquema fijo (`docs/banco/fichas/<id>.json`):

- familia (cruce de medias, ruptura de canal, ruptura de rango de sesión, reversión por oscilador,
  seguimiento con filtro, patrón de velas, calendario, otra);
- entrada, salida, stop, objetivo, filtros y parámetros **tal como los da la fuente**;
- lados (largo, corto o los dos), temporalidad y clase de activo que dice la fuente;
- fuente, licencia, fecha de publicación y hash;
- `montable`: sí, o no y qué falta (el nodo o la regla del grafo que lo impide).

Reglas del paso:

- **Quedan fuera** las rejillas, las martingalas, promediar a la baja, el arbitraje, lo que lee
  ticks o el libro de órdenes, y las reglas sin stop (decisión 2 de Adrián, abajo). Se cuentan.
- **Repetidas:** dos fichas con la misma lógica y los mismos parámetros son una. Con la misma lógica
  y otros parámetros son la misma familia de pruebas (ADR-0027) y se queda **la primera publicada**;
  la regla de desempate se aplica sin medir nada.
- **Sin mejorar la regla:** si la fuente es ambigua, la ficha lo dice y no se monta. No se añade un
  stop a una regla que no lo tiene.
- **Revisión:** un segundo modelo compara **cada** ficha del piloto con su fuente (no una muestra) y
  marca cualquier entrada, salida, filtro o parámetro cambiado. Una ficha marcada se corrige o se
  retira antes del registro.

## 3. De la ficha al grafo

Un generador determinista (`core/banco/`), una función por familia, convierte la ficha en un grafo
que pasa las reglas del grafo (G00-G16). La IA escribe fichas; no escribe grafos ni MQL.

- El riesgo es el mismo en todas: 0,5 % por operación.
- Un nodo nuevo, `salida.stop_nivel` (stop en un precio: el otro lado de un rango o un extremo
  reciente), con su prueba de lookahead, su plantilla MQL, su golden y su paridad. Es el que más
  reglas bloqueó hasta ahora (tres de las nueve medidas). Los demás nodos que falten (el precio de
  apertura de una sesión, el trailing por porcentaje) se cuentan y se deciden en la fase 16.
- **Registro previo:** las fichas, los grafos con su hash, la versión de la instrucción del modelo
  y la matriz de pruebas van en un commit **antes** de la primera medida. Mínimo para medir: 50
  reglas montables. Si no se llega, la fase lo dice y se cierra con el recuento.

## 4. La campaña de reglas en spot

**La unidad de prueba** es una regla sobre la cesta de una clase de activo: divisas (28), índices
(8), metal (el oro) y cripto (2). Cada regla se mide en las cuatro clases, diga lo que diga su
fuente: unas 400 pruebas con 100 reglas.

**La medida.** Un backtest por regla y activo, con costes y lotes exactos, sobre todo el tramo
anterior al holdout, en la temporalidad de la ficha. No se optimiza nada, así que no hace falta
partir el tramo en descubrimiento y confirmación: sería tirar la mitad de los datos. Cada backtest
va al registro.

**La prueba formal** (una por regla y clase):

- La serie diaria de la cesta es la media, entre los activos de la clase, del retorno diario de la
  regla en cada uno.
- Se le quita lo que explica estar comprado o vendido en la clase: una regresión de esa serie sobre
  el retorno diario medio de los activos de la clase. Lo que queda es el **alfa** diario. Una regla
  de un solo lado que solo cobra la deriva del activo se queda sin alfa (es el propósito de
  ADR-0005, aplicado a la cesta).
- La hipótesis es que el alfa es mayor que cero. El p-valor sale de la t del alfa con errores
  estándar robustos a la autocorrelación (Newey-West), a una cola.
- **Benjamini-Hochberg con q < 0,025 sobre todas las pruebas del lote.** La otra mitad del 0,05 es
  para las binarias (§5). El número de pruebas queda fijado en el registro previo.
- **Después de publicada:** una regla confirmada tiene que tener además alfa positivo en el tramo
  posterior a su fecha de publicación, cuando ese tramo tiene al menos tres años. Lo que funcionaba
  solo hasta que se publicó no cuenta.

**Lo que sigue para las confirmadas**, en este orden:

1. El desglose por activo de la cesta (descriptivo, sin más pruebas).
2. La validación completa y `forja fondeo` de la regla en **todos** los activos de la clase, con los
   cinco perfiles reales. La validación no optimiza: los parámetros son los de la fuente. Aquí entra
   el control de beta de ADR-0005 y ADR-0055 tal como está, antes de cualquier veredicto.
3. `forja cartera-fondeo` con las que salgan robustas o moderadas y operables.
4. El examen del holdout y la demo, con el permiso de Adrián para cada estrategia y activo.

## 5. La campaña binaria

- Solo las reglas **intradía** (temporalidad de H1 o menor). Una regla diaria no tiene un horizonte
  de minutos.
- Cada lado por separado (un contrato binario es de un lado), en la temporalidad de la ficha.
- **Vencimiento**, fijado antes de medir: el de la salida por tiempo de la ficha si la tiene; si no,
  3 barras.
- Cada **encendido** de la señal es un contrato, sin solapes, sobre el precio medio y sin las barras
  de spread anómalo (ADR-0056 y ADR-0057).
- La prueba, por regla, lado y clase: el acierto frente al **mayor** entre el punto de equilibrio
  del pago (80 %) y la tasa base del mismo lado, con los contratos agrupados por día para no contar
  como independientes los de pares que se mueven juntos. Benjamini-Hochberg con q < 0,025 sobre
  todas las pruebas binarias del lote.
- Las confirmadas pasan a `forja seguimiento`, como AUDNZD. Forja las mide; no las ejecuta.

## 6. Calibración y potencia (antes de medir el banco)

- **Falsos positivos:** el mismo lote de pruebas, pero con reglas de entrada al azar (el nodo
  `filtro.azar`, con la misma frecuencia, los mismos lados y las mismas salidas que las reglas del
  banco) sobre los **datos reales**, que conservan la volatilidad agrupada y la correlación entre
  activos. La campaña no debe confirmar ninguna, y los p-valores no deben salir más pequeños de lo
  que tocaría por azar. Se comprueba con costes y sin ellos.
- **Potencia:** sobre esas series sin ventaja se inyecta un alfa diario conocido (el de un Sharpe de
  0,5, 1 y 1,5) y se mide cuántas veces la campaña lo confirma. Ese es el número que dice qué se
  puede esperar del lote, y va en el informe antes de abrir los resultados del banco.
- **Tiempos:** el coste real por backtest con 20 reglas, antes de lanzar el lote entero.

## 7. Lo que hay que programar

Por orden de dependencia (el inventario del código está hecho):

1. Un backtest registrado y ligero: un grafo, un activo, lotes exactos, hasta el corte del holdout,
   sin reportes.
2. El lote de regla por activo: paralelo por activo y reanudable.
3. La cesta por clase, el alfa con Newey-West y Benjamini-Hochberg sobre el lote.
4. El esquema de la ficha, el generador por familia y el registro previo.
5. `salida.stop_nivel`.
6. Binarias: partir en lados y la prueba agrupada por día.
7. La calibración y el control de potencia.
8. El modo de lotes en la huella de la campaña de patrones (el límite que dejó ADR-0060).
9. Informe y web: el embudo del banco (fuentes, fichas, montables, medidas, confirmadas, aptas).

## Criterios de cierre (para §15)

- [ ] Repositorios y PDF descargados fuera del repositorio, con URL, licencia, fecha y hash
- [ ] Fichas del piloto escritas y revisadas todas contra su fuente por un segundo modelo
- [ ] `salida.stop_nivel` con lookahead, plantilla MQL, golden y paridad
- [ ] Generador de grafos por familia; al menos 50 reglas montables, o el recuento de por qué no
- [ ] Registro previo del lote (fichas, grafos, instrucción y matriz de pruebas) en un commit anterior a la primera medida
- [ ] Calibración sin confirmaciones y control de potencia con su tabla
- [ ] Campaña de reglas en spot: backtests registrados, cestas, alfa y Benjamini-Hochberg
- [ ] Campaña binaria de las reglas intradía
- [ ] Confirmadas en spot por `forja fondeo` con los cinco perfiles y por `forja cartera-fondeo`
- [ ] Confirmadas en binarias en seguimiento
- [ ] Informe del embudo, con el recuento de lo no montable por causa
- [ ] El modo de lotes en la huella de la campaña de patrones

El examen del holdout y la demo de lo que salga apto no cierran la fase: dependen del permiso de
Adrián y van aparte.

## Decisiones que son de Adrián

1. **Las fuentes:** el piloto sale de repositorios de GitHub con licencia, de `quant-trading` y
   `QuantConnect/Tutorials`, y del PDF de «151 Trading Strategies». La Code Base de MQL5, Quantpedia
   y TradingView quedan fuera por sus condiciones.
2. **Reglas sin stop, rejillas y martingalas:** fuera. Las empresas de fondeo suelen prohibir la
   martingala, y una regla sin stop no se puede dimensionar por riesgo.
3. **Cupo de la suscripción:** escribir y revisar unas 100 fichas con Haiku y Sonnet.
4. **La empresa de fondeo:** con cuál se va a operar, para traer las fichas de sus símbolos. Sin
   ellas la operabilidad se calcula con las fichas por clase.
5. **Cripto:** el plan mide las reglas también en BTC y ETH, que ya están en el almacén.

## Lo que cambia con el diagnóstico de la fase 14

Las 26 parejas, medidas otra vez con lotes exactos (`docs/fondeo/diagnostico.md`), salen todas
rechazadas, ahora sin entradas perdidas. Lo que enseña para ordenar el banco:

- **Las reglas diarias mueren por muestra y por deriva.** El RSI(2), el cambio de mes y el lunes
  con IBS tienen de 50 a 140 operaciones y no le ganan a estar comprado en el índice. Una regla
  diaria de un solo lado sobre índices es la peor candidata: en el banco van las últimas.
- **Las rupturas del oro mueren por coste.** El rango asiático, la ruptura de Londres y la falsa
  ruptura pierden la cuenta entera: miles de operaciones con un stop corto frente al diferencial.
  Una regla intradía con stop de pocos diferenciales no es viable; la ficha guarda la relación
  entre el stop y el diferencial típico del activo para verlo antes de medir.
- **Lo más cerca fueron las rupturas de rango de sesión en índices,** y no estuvieron cerca: en NQ
  y en GDAXI el tramo de prueba da un Sharpe de 0,9, pero el de entrenamiento es negativo o casi
  cero y el profit factor del total es de 0,94 y 1,04. Es ruido entre tramos, no una ventaja.
- **Ninguna de las nueve reglas tiene un profit factor total por encima de 1,05 con una muestra
  grande.** El piloto no debe esperar que las reglas más conocidas pasen: su valor está en medir
  muchas familias distintas con la misma vara y en la prueba por cesta.

## Auditoría

Pendiente.

Resultados sobre datos pasados.
