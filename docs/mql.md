# Generador MQL y paridad (Fase 3)

Código: `core/mql/` y plantillas en `mql/templates/`. Plan: `docs/plan-fase-3.md`. Este
documento crece con la fase.

Un EA generado **no se da por bueno hasta pasar la paridad** con el Strategy Tester (§11).

**Última medida (2026-11-05, build 6296).** Las 20 estrategias de referencia, dos años (2024-2025),
MetaQuotes-Demo, «1 minuto OHLC». El neto compara solo las posiciones cerradas.

| Estrategia | Posiciones (motor / MT5) | Coinciden | Neto motor | Neto MT5 | Diferencia | ¿Cumple? |
|---|---|---|---|---|---|---|
| 01 cruce EMA | 71 / 71 | 100 % | −1.068,23 | −1.069,45 | 0,11 % | Sí |
| 02 SMA, objetivo en R | 185 / 185 | 100 % | 161,51 | 161,88 | 0,23 % | Sí |
| 03 RSI | 95 / 95 | 100 % | 121,05 | 120,85 | 0,17 % | Sí |
| 04 MACD, trailing | 376 / 376 | 100 % | 21,69 | 15,48 | 40,09 %, **0,06 %** de lo movido | Sí |
| 05 Bollinger, breakeven | 284 / 284 | 100 % | 254,34 | 253,37 | 0,38 % | Sí |
| 06 estocástico, parcial | 245 / 245 | 100 % | 72,97 | 125,51 | 41,86 %, **0,85 %** de lo movido | Sí |
| 07 ADX | 770 / 771 | 99,9 % | 1.568,72 | 1.531,46 | 2,43 % | Sí |
| 08 SAR, contraria | 1.074 / 1.075 | 98,0 % | −2.762,72 | −2.799,25 | 1,30 % | Sí |
| 09 CCI, tiempo | 351 / 351 | 100 % | 4,29 | 2,60 | 64,92 %, **0,03 %** de lo movido | Sí |
| 10 medias | 204 / 204 | 100 % | −608,44 | −619,98 | 1,86 % | Sí |
| 11 ruptura OCO | 361 / 360 | 99,7 % | 338,30 | 347,03 | 2,51 % | Sí |
| 12 límite | 159 / 159 | 98,7 % | 331,32 | 331,25 | 0,02 % | Sí |
| 13 primera barra | 814 / 814 | 100 % | 611,75 | 605,00 | 1,12 % | Sí |
| 14 rango de días | 328 / 327 | 99,7 % | −388,50 | −419,30 | 7,35 %, **0,31 %** de lo movido | Sí |
| 15 filtros | 47 / 47 | 100 % | −117,57 | −117,62 | 0,04 % | Sí |
| 16 otro timeframe | 340 / 340 | 100 % | −259,96 | −269,58 | 3,57 % | Sí |
| 17 viernes y día | 509 / 508 | 99,8 % | 1.262,17 | 1.262,23 | 0,00 % | Sí |
| 18 stop en %, riesgo en dinero | 233 / 233 | 100 % | 723,72 | 722,80 | 0,13 % | Sí |
| 19 varias posiciones | 370 / 370 | 100 % | 200,78 | 200,52 | 0,13 % | Sí |
| 20 dos lados | 239 / 239 | 100 % | −330,86 | −331,00 | 0,04 % | Sí |

**El criterio de neto (ADR-0031):** menos del 5 % del neto, o hasta el 1 % del dinero movido. Cuatro
cumplen solo por lo segundo, y la diferencia tiene causas distintas:
- **04 y 09:** el neto está cerca de 0. La diferencia es de 6,21 y 1,69 unidades de la cuenta en 376 y
  351 posiciones. Sale de pequeñas diferencias de spread en la entrada.
- **06:** el parcial. Con «1 minuto OHLC» el EA solo ve cuatro precios por minuto, y cierra la parte
  en el primero que pasa el nivel, a veces bastante más allá. El motor lo cierra en el nivel. **Es
  una diferencia real, y la que más cerca queda del límite.**
- **14:** un solo objetivo, tocado por muy poco en el motor y no en el tester, que además cambia lo
  que viene después (unas 31 unidades).

**Con «Cada tick real»** (informativo, junio y julio de 2025; no cuenta para los criterios):

| Estrategia | Modelo | Posiciones (motor / MT5) | Coinciden | Neto motor | Neto MT5 |
|---|---|---|---|---|---|
| 01 | 1 minuto OHLC | 13 / 13 | 100 % | −185,02 | −185,17 |
| 01 | Cada tick real | 13 / 13 | 100 % | −185,02 | −189,84 |
| 06 | 1 minuto OHLC | 23 / 23 | 100 % | 86,59 | 112,71 |
| 06 | Cada tick real | 23 / 24 | 95,8 % | 86,59 | 175,83 |

| Pieza | Estado |
|---|---|
| Representación intermedia y generador determinista | Hecho, para MQL5 y MQL4 |
| Compilación con MetaEditor | Hecha. Las 20 de MQL5 con 0 errores y 0 advertencias |
| Plantillas de nodos | Todas, salvo `filtro.azar`, que no se exporta nunca |
| Golden de nodos en MT5 | 8 familias, todas pasan (`tests/paridad/familias/`) |
| Tester, volcado y comparación | Hecho y medido. `forja paridad --suite` corre las 20 |
| Modelos congelados | Bosque, pesos, tabla Q y ONNX. MT5 da lo mismo que Python (`core/mql/modelos.py`) |
| Gestor de operaciones manuales | Hecho y medido (`gestion.*`, `tests/paridad/test_gestor_real.py`) |
| MQL4 | Generado, con instantáneas. **Sin compilar ni medir**: aquí no hay MT4 |

**Lo que no se exporta a MQL, con error claro:**
- el precio medio (`precio = medio`), que no tiene equivalente exacto en las barras de MT5;
- `filtro.horario` en un reloj distinto del bróker;
- un indicador sobre una serie que no sea el precio o un indicador de una sola salida;
- en MQL4: un gestor, ONNX, DEMA y TEMA fuera del cierre, y otra cosa que SMA o LWMA sobre un
  indicador.

**La cuenta debe ser hedging.** Cada orden del grafo es una posición con su mágico. En una cuenta
netting, el EA no arranca.

**Reinicios.** En su primer tick, no al iniciarse, el EA recupera sus posiciones y pendientes por el
número mágico, y no decide en la barra en curso. Si el stop ya está en beneficio, da por hechos el
breakeven y el parcial. En `OnInit` no se puede: tras una caída, el historial aún va atrasado.

**Medido en vivo, en la demo** (`tests/paridad/test_reinicio_demo.py`, EURUSD M1, con mercado abierto;
pide `FORJA_PRUEBA_DEMO=1`), tras un cierre forzado y tras uno normal, con una posición y un OCO:
- recuerda lo mismo que hay en el servidor, y el OCO sigue siendo un OCO;
- no abre de más ni decide en la barra en que arranca;
- la posición anterior sale por tiempo en su barra, ni antes ni después.

**Sin probar tras un reinicio:** breakeven, parcial, trailing y señal contraria, el gestor, y una
reconexión sin reinicio.

**El Guardian en el EA** guarda su estado en variables globales del terminal (rachas, pausas, pico
del balance, la hora y los tickets del último cierre contado), así que un reinicio no lo borra.
Diferencias que quedan con el motor:
- La pausa por **spread anómalo** necesita la media de las barras anteriores que el EA ha visto:
  tras arrancar, durante esas barras solo aplica el máximo fijo.
- El **drawdown** se mide con el balance de la cuenta: en real, una retirada o los cierres de
  otros EA de la misma cuenta lo mueven. En el motor no existen.
- El **riesgo en %** (también el modo recuperación) redondea el lote al paso del símbolo. Con
  lotes de 0,01 a 0,03, unos céntimos de diferencia en el capital cambian el lote un 30 %, y el
  neto se separa aunque las operaciones coincidan: la referencia 33 usa EURUSD, con lotes de
  0,04 a 1,07.
- El **Kelly** y el **Self-Healer** guardan los netos de los últimos cierres de cada orden (y, el
  Self-Healer, las condiciones activas al entrar) en variables globales del terminal: un reinicio
  no los borra. El Self-Healer anota las condiciones con el ticket de la posición; una posición
  abierta antes de arrancar el EA cuenta sin condiciones. Solo se exporta a MQL5, de momento.
- El **LSTM** (ADR-0047) va en el EA como bytes de su ONNX y se carga con `OnnxCreateFromBuffer`.
  Solo MT5: MQL4 no ejecuta ONNX.
- Los **límites de prop firm** (`guardian.prop_firm`) y el **kill switch** se miran en el primer
  tick de cada minuto, con la equity de la cuenta (lo flotante, el swap acumulado y la comisión ya
  cobrada), como hace el motor al abrir cada barra base. **No** se miran en cada tick: la empresa
  sí lo hace, así que el nodo se configura con margen por debajo de sus límites. La equity es la
  de toda la cuenta (otros EA la mueven). Un límite que cae justo entre dos resultados posibles
  (por ejemplo, dos stops del 1 % frente a un 2 % diario) depende de unos dólares de ejecución y
  puede saltar en el EA y no en el motor: la referencia 41 usa un 1,5 % diario y un 40 % total,
  que en el periodo de la paridad no se alcanza (la parada total la cubren las pruebas del motor).
- Mientras un límite pida estar fuera (prop firm parada, el día bloqueado, o el kill switch en
  «cerrar todo» o «detener»), el EA cierra en **cada tick** lo que le quede abierto y borra sus
  pendientes: si un cierre falla (recotización, desconexión), se reintenta.
- El objetivo de la prop firm espera a sus **días operados** (`dias_min`): un día operado es un día
  con alguna entrada del EA. El EA los cuenta y los guarda en variables globales.
- El **kill switch** comparte por cuenta el máximo de equity, el factor de riesgo, el bloqueo y si
  está detenido (`Forja_KS_<cuenta>_*`; en el tester, `Forja_KS_T<cuenta>_*`, que nunca tocan las de
  la cuenta). El escalón con que cada EA ya cerró es suyo. Con «sin entradas nuevas» y sin
  posiciones la equity no se recupera: se reactiva a mano con `ForjaKsReactivar=true` (borra el
  estado de la cuenta y el máximo vuelve a ser la equity de ese momento).
- El **watchdog**: con `ForjaVigilancia=true`, el EA escribe en una cuenta
  `Common\Files\Forja\vigilancia_<id>_<símbolo>_<cuenta>.csv`, solo con sus operaciones de ese
  símbolo; en el tester sigue escribiendo el `volcado_<id>.csv` de la paridad.
- La **coma en papel** se revisa al empezar cada minuto con la barra de M1 que acaba de cerrar,
  como hace el motor en el tester: sale al nivel y, si se tocan el stop y el objetivo en la misma
  barra, decide el recorrido del modelo de 1 minuto OHLC (ver abajo).
- **Stop y objetivo en la misma barra de M1.** En un backtest gana el stop, por prudencia. En el
  modo del tester (`como_tester`, la paridad), el motor sigue el recorrido que genera el modelo
  de 1 minuto OHLC: apertura, mínimo, máximo y cierre en una barra alcista; apertura, máximo,
  mínimo y cierre en las demás. Antes se daba el stop también ahí, y una sola barra así (el IPC
  de EE. UU. del 2024-01-11) separaba el neto de las referencias 33 y 37. Una barra con el cierre
  igual a la apertura se trata como bajista: falta comprobar en el tester qué hace MT5 ahí.
- Los cierres en papel de una barra se cuentan con los reales al abrir la siguiente, en orden de
  hora (el motor los cuenta en el orden de sus casillas: en la misma barra puede cambiar la racha).

**Diferencias que quedan entre el EA y el motor:**
- **OCO ambiguo.** Si las dos patas se tocan en el mismo minuto, el motor aplica `oco_ambiguo`. El EA
  llena la primera que toca: en vivo no hay ambigüedad.
- **Caducidad con gap.** Si una pendiente caduca y el primer tick del día ya la toca, el tester la
  llena antes de que el EA la cancele. El motor la cancela antes.
- **Objetivo en la barra de llenado de una límite.** El motor lo ignora, y el servidor no.
- **Tamaño de una pendiente con riesgo.** El EA lo fija al colocarla; el motor, al llenarse. Lo
  mismo pasa con el recorte del lote y del stop del Self-Healer en una pendiente.
- **Tamaño de tick.** Los precios se normalizan a `_Digits`, no al tick: un índice con tick 0,25
  podría rechazar órdenes. Hay que medirlo cuando se exporte el primero.

## Comando

```
forja exportar <estrategia.json> [--mql5 | --mql4] [--compilar] [--salida CARPETA]
```

Por defecto deja el código en `resultados/ea-<hash>/` del almacén. Con `--compilar` deja
también el `.ex5`, y cualquier error o advertencia bloquea la entrega.

## Del grafo al código

1. **Representación intermedia** (`core/mql/ir.py`): series en orden topológico, con
   desempate por id; órdenes ordenadas por id, con su riesgo, su stop y su objetivo; un `input`
   por parámetro; y la profundidad, las barras cerradas que hacen falta en cada array.
2. **Plantillas** (`mql/templates/mql5/`): `ea.j2` es el esqueleto, y hay una por tipo de nodo
   en `nodos/`, con sus macros (`globales`, `iniciar`, `calcular` y `liberar` en las series;
   `distancia` en las salidas; `lotes` en el riesgo).
3. **`.mq5`.** ASCII, con la cabecera `// forja-id`, los hashes y el grafo en Base64.

**Exportable** quiere decir que tiene plantilla: `EXPORTABLES` en `core/graph/nodos_fase1.py`
debe coincidir con los ficheros de `nodos/`, y una prueba lo exige. Un grafo con un nodo sin
plantilla no se exporta. `filtro.azar` no será exportable nunca: solo sirve para calibrar.

**Determinismo.** El mismo grafo da los mismos bytes, en otro proceso y con los nodos del JSON
en otro orden. Las instantáneas de `tests/paridad/mq5/` hacen visible cualquier cambio. Tras
un cambio voluntario se reescriben con `FORJA_ACTUALIZAR_INSTANTANEAS=1` y se revisa el diff.

**Vuelta completa.** `grafo_de_mq` recupera el grafo de la cabecera de un EA de Forja.

## La misma semántica que el motor

- **Sin lookahead.** El EA decide una vez por barra, en su primer tick, con barras cerradas:
  el índice 0 de cada array es la última cerrada (`Copy*` desde la barra 1). La señal es la del
  cierre de t y la orden sale en la apertura de t+1.
- **Cruces.** `d[t-1] <= 0` y `d[t] > 0`. Un valor sin calcular no cruza.
- **Stop.** Se mide desde el precio de entrada, con el nivel mínimo de stops del bróker.
- **Lote.** Hacia abajo, al paso del símbolo. Por debajo del mínimo, o sin margen, la orden no
  se envía.
- **Una posición por orden.** Cada orden del grafo tiene su número mágico: el del EA, que sale
  del `hash_logica`, más su índice.
- **Indicadores nativos.** Se usan los de MT5 (`iMA`), que ya cuadran con los de Python
  (golden de la fase 1).

## Paridad (`core/mql/paridad.py`, `core/mql/tester.py`, `core/flujos/paridad.py`)

```
forja paridad <estrategia.json> [--data XAUUSD] --desde AAAA-MM-DD --hasta AAAA-MM-DD
              [--modelo 1m_ohlc|ticks_reales] [--zona-servidor eet]
```

Con MT5 cerrado, porque el tester arranca el terminal por línea de comandos:

1. **Datos.** Exporta las barras M1 del bróker a un almacén aparte, `<almacén>/paridad`, para
   que no pasen a ser «el dataset más reciente» de `backtest` o `validar`.
2. **Ficha del bróker.** Sale de `SymbolInfo`, en la cabecera de la exportación. El día del
   motor es el del servidor. `SymbolInfo` no da la comisión: la ficha no lleva ninguna.
3. **Motor.** Sobre esas barras, sin slippage, con el mismo capital y apalancamiento. Las barras
   anteriores (200 días) solo calientan los indicadores: `Config.operar_desde_ns` no abre nada
   hasta el inicio del periodo.
4. **Tester.** `.ini` y `.set` generados, «1 minuto OHLC» por defecto, y el EA con
   `ForjaVolcado=true` escribe sus operaciones en `Common\Files\Forja\`.
5. **Comparación.**
   - Por posiciones: las parciales se juntan.
   - Se empareja por dirección y entrada, a ±1 barra de la estrategia.
   - Hace falta ≥ 95 % de coincidencia, sobre el lado con más posiciones, y una diferencia de neto
     menor del 5 % o de hasta el 1 % del dinero movido (ADR-0031).
   - Si no se cumple, da la primera divergencia. El nodo y su valor llegan con el modo
     diagnóstico (paso 4).
   - Una posición aún abierta en el volcado la cierra después el tester: cuenta para coincidir,
     pero su neto no se compara en ningún lado.
6. **Registro.** Una prueba `paridad`, que no suma a la N, y `resultados/paridad-<clave>/`.

**El holdout.** El tester corre sobre datos reales. Si el periodo cae dentro del holdout del
activo, el comando avisa: el resultado se ve igual que un examen, y mirar el beneficio de una
estrategia que aún se puede cambiar gasta el holdout.

**Si el terminal no deja resultado,** se lee su registro para decir por qué: por ejemplo, que
la cuenta ya no entra.

**Confirmado con el tester real:**
- el `.ini` y el `.set` valen, y el `.ini` lleva `[Common] Login=` sin contraseña: la toma de la base
  de cuentas del terminal;
- `FILE_COMMON` funciona desde el agente;
- `OnDeinit` corre **antes** de que el tester cierre lo abierto. Por eso el volcado no ve ese cierre,
  y con una posición abierta el neto del informe no se puede cruzar;
- el tester acaba al empezar `ToDate`: el `.ini` lleva el día siguiente al último;
- el informe se lee con el terminal en inglés. En otro idioma, el cruce se omite y se avisa;
- «Máx. barras en la ventana» debe superar las barras pedidas.

**El motor en modo tester (ADR-0030).** La paridad corre con `Config.como_tester`, que reproduce lo
que hace el tester y no hace un backtest normal: stops y objetivos en su nivel aunque haya gap, y nada
con el mercado cerrado según las sesiones del bróker. **El tester es optimista en los gaps.**

**Desde Claude Desktop.** Es una app empaquetada de Windows: sus procesos ven una copia aparte
de `%APPDATA%\MetaQuotes`, sin las cuentas ni el histórico del terminal real. Las pruebas `mt5`
se lanzan allí con `scripts/sin_paquete.ps1`, como un proceso normal de Windows. Desde una terminal
normal no hay que hacer nada.

## Pruebas

- **En la CI:** `tests/unit/test_mql_generador.py` y `tests/paridad/test_estrategias.py`.
  Lo que aún no está cubierto va con `xfail(strict=True)`.
- **En local, con MT5** (`uv run pytest -m mt5`):
  - `tests/paridad/test_compilacion.py` compila de verdad. Se exige que no haya errores ni
    advertencias, y un error bloquea la entrega.
  - `tests/paridad/test_paridad_real.py` pasa la suite por el tester. Sin una cuenta que entre
    en el servidor, se omite y dice por qué.
- **En la CI, sin terminal:** `tests/unit/test_paridad.py` prueba el `.ini`, la lectura del
  volcado, la ficha del bróker y la comparación con operaciones escritas a mano.
