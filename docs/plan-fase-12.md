# Plan de la fase 12: de la ventaja a la cuenta fondeada

**Estado:** aprobado (2026-11-13), con todas las propuestas.

## Por qué esta fase

Adrián quiere operar cuentas fondeadas en MT5. Forja tiene casi todas las piezas: el módulo prop
firm de la fase 6 (perfiles con las reglas del challenge, simulación de la probabilidad de pasar,
ajuste del riesgo por operación y coste por pase), la gestión prop dentro del EA, la importación de
EA, la validación completa y el papel. Lo que **no** tiene es una estrategia que llevar:

1. **La campaña spot terminó con 0 candidatas** (4330 patrones sobre el precio medio, 37 activos en
   H1 y H4). Los efectos confirmados son reales, pero de una barra: el spread se come el
   movimiento.
2. **AUDNZD M5 no se traslada a MT5.** Su ventaja existe porque la binaria paga un porcentaje fijo y
   no cobra spread. En spot, esa reversión de 15 minutos no paga el coste.
3. **Un challenge tiene reglas propias.** La pérdida diaria y el drawdown máximo tumban estrategias
   que serían rentables en una cuenta normal. Lo que importa es la probabilidad de pasar sin romper
   ninguna regla, no el Sharpe.

Esta fase busca ventajas que paguen el coste (más horizonte, temporalidades más largas) y las mide
contra las reglas de la empresa de Adrián. También deja un flujo de un solo comando para pasar por
el mismo filtro cualquier estrategia o EA suyo. Al final, nada llega a un challenge pagado sin haber
pasado antes por la cuenta demo.

**Lo que no entra:** operar con dinero real (Forja sigue usando solo la cuenta demo), pagar
challenges, entrar en la web de ninguna empresa de fondeo, o prometer que se pasa: una probabilidad
de pasar calculada sobre datos pasados no es una garantía.

## Qué queda hecho al cerrar la fase

1. **Campaña spot orientada a fondeo:** los patrones medidos a varios horizontes (no solo la barra
   siguiente) y en D1 además de H1 y H4, con el mismo descubrimiento, confirmación y corrección.
2. **Criterio de fondeo:** cada candidata validada se simula contra el perfil del challenge. Es
   «apta» si la probabilidad de pasar todas las fases y la de no romper ninguna regla superan unos
   mínimos fijados de antemano. El riesgo por operación sale del ajuste, no de una suposición.
3. **Cartera para el challenge:** varias candidatas poco correlacionadas, juntas, simuladas como
   una sola cuenta. Una ventaja pequeña rara vez pasa sola un challenge; tres que no se mueven a la
   vez suavizan el drawdown.
4. **`forja fondeo`:** un solo comando para cualquier estrategia o EA de Adrián. Encadena la
   validación, la simulación contra el perfil y el ajuste del riesgo, y da un informe con «apta» o
   «no apta», el riesgo que usar y el coste esperado por pase.
5. **Demo antes de pagar:** el EA apto, con su gestión prop, corre en la cuenta demo de MT5 durante
   un periodo fijado. Se compara con lo que esperaba el backtest antes de dar el visto bueno.

## Lo que ya hay y se reutiliza

- `core/propfirm`: perfiles (objetivo por fase, pérdida diaria y total con sus variantes,
  consistencia, fin de semana, noticias, apalancamiento, tarifa, reparto), `simular` y `ajustar`.
- La campaña spot (`core/campana`, `core/flujos/campana.py`), con la vigilancia de la cotización de
  la fase 11 (en spot marca, no quita).
- La validación completa (la suite de 10 capas), el examen del holdout y el portafolio de la fase 6.
- `forja importar-ea` (de un .mq5 a un grafo), el generador MQL5 y la gestión prop en el EA.
- La cuenta demo 115035362 en MetaQuotes-Demo, que Forja ya usa.

## 1. Campaña spot orientada a fondeo (patrones v3)

- **Horizonte:** el retorno de la señal a 1, 3 y 6 barras, no solo a la siguiente. El ruido crece
  con la raíz del horizonte y el spread se paga una vez: a 6 barras, el coste pesa unas 2,4 veces
  menos frente al movimiento que a 1.
- **Temporalidades:** H1, H4 y D1 (pregunta 2).
- **Activos:** los 37 del almacén (forex, oro e índices). Los índices y el oro suelen tener el
  spread más pequeño en relación con lo que se mueven.
- **La plantilla de la estrategia** mantiene la posición el horizonte del patrón (`salida.tiempo`,
  que ya existe) con su stop de 2 ATR, y entra en la validación igual que en la fase 9.
- Es otra campaña (patrones v3, otra huella): lo que mire suma a la N.

## 2. Criterio de fondeo

- Cada candidata (robusta o moderada) pasa por `ajustar`, que prueba varios riesgos por operación,
  y por `simular` con el riesgo elegido. El tramo es el de prueba, antes del holdout.
- **Apta** si (pregunta 3): probabilidad de pasar todas las fases ≥ 40 %, probabilidad de romper
  alguna regla ≤ 15 % y coste esperado por pase por debajo del primer pago esperado.
- El examen del holdout llega después y una sola vez, como siempre: «apta» antes del corte y
  confirmada en el holdout.

## 3. Cartera para el challenge

- Entre las candidatas validadas (no solo las aptas por separado), las combinaciones de 2 a 4 con
  correlación diaria baja (el Correlation Lab de la fase 6), simuladas como una sola cuenta contra
  el perfil.
- Cada cartera evaluada cuenta en la N, como las parejas de la fase 10.
- El EA de la cartera es uno por estrategia en la misma cuenta, cada uno con su número mágico, y
  la gestión prop compartida mira la equity de la cuenta entera (pregunta 5).

## 4. `forja fondeo <estrategia o EA> --perfil <perfil.json>`

- Acepta un grafo o un .mq5 (pasa por `importar-ea`). Valida, ajusta el riesgo, simula contra el
  perfil y comprueba las reglas que no se simulan (fin de semana y noticias) sobre las operaciones.
- El informe dice «apta» o «no apta» y por qué: qué regla rompe más, con qué riesgo pasaría y
  cuánto cuesta de media llegar a cobrar.
- No abre el holdout: eso sigue siendo `forja examen`, aparte.

## 5. Demo antes de pagar

- El EA apto (con la gestión prop del perfil) corre en la cuenta demo 115035362 durante un
  periodo fijado (pregunta 6). Forja recoge las operaciones y compara con lo que el backtest
  esperaba para ese periodo: número de operaciones, deslizamiento y resultado dentro del abanico de
  la validación (como el papel de la fase 7).
- **Esto abre operaciones en la cuenta demo** (dinero ficticio). Solo se hace con el permiso
  explícito de Adrián para cada EA.

## 6. Pruebas

- **Campaña v3:** calibración sobre paseos aleatorios (como mucho un 5 % de hipótesis
  confirmadas). Un efecto plantado a 6 barras se encuentra a 6 barras y no a 1. Sin lookahead: el
  retorno a *N* barras empieza en la apertura de *t + 1*.
- **Criterio de fondeo:** una estrategia sintética con ventaja y drawdown pequeño sale apta; la
  misma con el riesgo doblado rompe la pérdida diaria y sale no apta.
- **Cartera:** dos estrategias sin correlación dan menos drawdown juntas que solas, y la
  simulación conjunta lo refleja. Cada cartera suma a la N.
- **`forja fondeo`:** de punta a punta con un grafo y con un .mq5 de ejemplo; nunca abre el holdout.
- **Demo:** la comparación con el backtest, con operaciones de prueba. La parte que abre operaciones
  en la cuenta demo no entra en la batería (como la prueba FORJA_PRUEBA_DEMO).

## Orden de trabajo

1. ADR-0058 y el cambio marcado en `docs/spec.md`.
2. El perfil de la empresa de Adrián (pregunta 1).
3. `forja fondeo` y el criterio de fondeo (pasos 2 y 4): es lo primero que sirve para estrategias
   propias.
4. La campaña spot v3 (paso 1) y su calibración.
5. La cartera para el challenge (paso 3).
6. La campaña v3 de verdad, con su resultado en este documento.
7. La web.
8. La demo de lo que salga apto, si sale algo y Adrián lo permite (paso 5).
9. Cierre con revisión y fusión en `main`.

Lo esperable, siendo honesto: puede volver a salir 0. Si la campaña no encuentra nada que pague el
coste y las reglas, lo que queda es `forja fondeo` para pasar por el filtro las ideas de Adrián, y
saber de antemano qué no funciona antes de pagar un challenge.

## Preguntas antes de escribir código

1. **La empresa de fondeo.** ¿Con cuál vas a operar, y qué challenge (capital, fases)? Copiaré sus
   reglas al perfil desde lo que me pases (objetivo por fase, pérdida diaria y si es sobre el saldo
   inicial o el del día, drawdown máximo fijo o trailing, días mínimos, consistencia, fin de semana
   y noticias). Mientras tanto, propuesta: un **perfil genérico de 2 fases** que no es de ninguna
   empresa (8 % y 5 % de objetivo, 5 % de pérdida diaria, 10 % de drawdown máximo fijo, 4 días
   mínimos).
2. **Temporalidades y horizontes.** Propuesta: **H1, H4 y D1**, con horizontes de **1, 3 y 6
   barras**.
3. **Mínimos de «apta».** Propuesta: probabilidad de pasar todas las fases **≥ 40 %**, de romper
   alguna regla **≤ 15 %**, y coste esperado por pase por debajo del primer pago esperado.
4. **Tus estrategias.** ¿Tienes algún EA o estrategia propia que quieras pasar por `forja fondeo`
   en cuanto esté? Si es un .mq5, déjalo en una carpeta y dime la ruta.
5. **Cartera.** Propuesta: de **2 a 4 estrategias** por cuenta, con correlación diaria por debajo
   de 0,3. Tu empresa tiene que permitir varios EA en la misma cuenta (casi todas lo permiten, pero
   conviene comprobarlo).
6. **Demo.** Propuesta: **4 semanas o 30 operaciones** en la cuenta demo, lo que llegue después,
   antes de dar el visto bueno. Esto abre operaciones ficticias en la demo: ¿te parece bien que lo
   haga cuando haya algo apto, pidiéndote permiso para cada EA?
7. **ADR.** La campaña v3 y el criterio de fondeo amplían §12 (prop firm) y §15: un ADR nuevo lo
   dice.
8. **Sesiones.** Como siempre, con la revisión al cierre.

## Respuestas aprobadas (2026-11-13)

Todas las propuestas. De la empresa de fondeo no hay todavía reglas: se usa el perfil genérico de
2 fases (que no es de ninguna empresa) y se cambia en cuanto Adrián pase las suyas. Tampoco hay
todavía un EA propio que pasar por `forja fondeo`.

## Avance

- **Perfil genérico de 2 fases** en `docs/fondeo/perfil-generico-2-fases.json` (no es de ninguna
  empresa: 100 000, 8 % y 5 %, 5 % diario, 10 % total fijo, 4 días mínimos, tarifa de referencia
  de 500).
- **`forja fondeo`** (`core/flujos/fondeo.py`): un grafo o un .mq5 → validación completa → estudio
  prop firm de la combinación elegida en su tramo de prueba → criterio de fondeo. Sin una validación
  robusta o moderada no simula el challenge. Con `--rapida` la validación es la reducida y el
  resultado solo orienta (nunca sale apta). No abre el holdout.
- **Campaña spot v3**: el retorno a 1, 3 y 6 barras y D1. A más de una barra, los retornos de barras
  seguidas se pisan; el grupo y el resto se toman sin solapes (como los contratos de la fase 10),
  porque si no la t de Welch los contaría como independientes. La calibración lo comprueba: sobre
  paseos aleatorios, con los tres horizontes, no se confirma de más. Y un sesgo pequeño repartido
  en seis horas se confirma a 6 barras cubriendo el coste. La estrategia de un horizonte de varias
  barras sale con `salida.tiempo`; la de una barra conserva el mismo grafo (y la misma identidad)
  que en la fase 9.
- **Cartera para el challenge** (`forja cartera-fondeo`): de 2 a 4 validaciones robustas o
  moderadas con correlación diaria por debajo de 0,3, juntadas por días del bróker. Lo peor de cada
  día se suma como si coincidiera (lo prudente). Cada cartera evaluada queda en el registro.
- **Web:** las pantallas de fondeo y de cartera, su lista («Cuentas fondeadas») y el horizonte de
  cada patrón en la tabla de la campaña.

## La campaña spot v3 de verdad (2026-11-13)

`forja campana --procesos 4` (huella `0049f4c71bebef57`, 42 min): 37 activos (BTCUSDT y ETHUSDT no
entran: tienen barras sin ask ni spread), H1, H4 y D1, horizontes de 1, 3 y 6 barras.

| Etapa | Fase 10 (1 barra, H1 y H4) | Fase 12 (v3) |
|---|---|---|
| Patrones mirados | 4330 | 17 071 |
| Significativos (Benjamini-Hochberg global) | 389 | 550 |
| Hipótesis | 367 | 527 |
| Confirmadas | 144 | 200 |
| Cubren 1,5 veces el coste | 4 | **10** |
| Candidatas (robusta o moderada) | 0 | **0** |

- **El horizonte ayuda, pero no basta.** Las que cubren el coste pasan de 4 a 10, y la mitad son a
  3 barras. Las 200 confirmadas: 103 en H1 a 1 barra, 57 en H1 a 3, 17 en H1 a 6 y 23 en H4 a 1.
  **D1 no confirma nada.**
- **Las 10 caen en la validación completa,** casi todas por el rendimiento fuera de muestra (una
  también por la deriva del activo y otra por los costes). Son efectos de hora: cortos en EURUSD
  entre las 09:00 y las 12:00 del servidor (la mañana europea) y en USDJPY a las 04:00 y 05:00 (la
  sesión asiática), y el largo de USDJPY tras 5 barras a la baja. Ninguna sale sospechosa por la
  cotización.
- **Sin candidatas no hay cartera ni demo:** `forja cartera-fondeo` necesita al menos dos
  validaciones robustas o moderadas, y la demo, algo apto.

**Lo que dice, sin rodeos:** con los patrones de la campaña (calendario, horas, rachas, velas,
momentum, señales clásicas), los datos de Dukascopy y los costes de un bróker normal, no hay una
ventaja spot que sobreviva a la validación completa, ni a 1, ni a 3, ni a 6 barras, ni en D1. No es
que Forja no busque bien: la calibración comprueba que encuentra lo que se planta. Es que esos
patrones, públicos y fáciles de medir, no dejan dinero después del spread. Para una cuenta fondeada
hace falta otra fuente de ventaja (una idea propia, otra información) y pasarla por `forja fondeo`
antes de pagar un challenge.

## Cierre de la fase 12 (2026-11-13)

| Criterio | Estado |
|---|---|
| Perfil del challenge (el genérico de 2 fases mientras no esté el de la empresa) | Hecho |
| Criterio de fondeo y `forja fondeo` para cualquier estrategia o EA | Hecho |
| Campaña spot v3: horizontes de 1, 3 y 6 barras en H1, H4 y D1, con su calibración | Hecho |
| Cartera para el challenge: de 2 a 4 estrategias poco correlacionadas como una sola cuenta | Hecho |
| Informe y web | Hecho |
| Demo de lo que salga apto | Pendiente: no ha salido nada apto |

**Revisión de cierre:** 2 hallazgos, corregidos.
1. El criterio de fondeo daba «no apta» justo en el límite del 15 %: 0,10 + 0,05 suma
   0,15000000000000002 en coma flotante. Ahora redondea antes de comparar (lo destapó su prueba).
2. Los EA que importa `forja fondeo` se guardaban dentro de `resultados/`, donde parecerían un
   resultado. Ahora van a `fondeo/importados/`.

**Baterías:** Python 1448 en verde (1 omitida: la calibración completa, solo a mano); web 123
pruebas, eslint (sin errores) y tsc limpios; ruff, formato y mypy limpios. MT5 no hace falta: no hay
nodos nuevos ni cambios en el generador (la plantilla de varias barras usa `salida.tiempo`, que ya
tenía su plantilla MQL y su golden; su prueba comprueba que se genera).

**Queda para Adrián:**
- Las reglas de su empresa de fondeo, para cambiar el perfil genérico por el suyo.
- Una idea o un EA propio que pasar por `forja fondeo` (un .mq5 vale tal cual).
- Lo de siempre: aceptar la actualización de MT5 (build 6316), MT4, Docker, Oracle y Telegram.

Resultados sobre datos pasados.
