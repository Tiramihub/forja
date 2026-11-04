# Generador MQL y paridad (Fase 3)

Código: `core/mql/` y plantillas en `mql/templates/`. Plan: `docs/plan-fase-3.md`. Este
documento crece con la fase.

Un EA generado **no se da por bueno hasta pasar la paridad** con el Strategy Tester (§11).

**Primera medida real (2026-11-04, build 6296).** Estrategia 01, XAUUSD H1, 2025, MetaQuotes-Demo,
«1 minuto OHLC»: 41 posiciones en cada lado, 100 % de coincidencia, y el neto de las cerradas
difiere un 0,002 % (−605,69 frente a −605,68).

| Pieza | Estado |
|---|---|
| Representación intermedia y generador determinista | Hecho |
| Compilación con MetaEditor | Hecha |
| Plantillas de nodos | 6: los de la estrategia 01 (`indicador.ema`, los dos cruces, `orden.mercado`, `salida.stop_fijo` y `riesgo.lote_fijo`) |
| Tester, volcado y comparación | Hecho y medido con la estrategia 01 |
| Resto de nodos, órdenes pendientes y salidas | Pendiente (pasos 4 y 5) |
| MQL4 | Pendiente (paso 7) |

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
   - Hace falta ≥ 95 % de coincidencia, sobre el lado con más posiciones, y < 5 % de diferencia
     de neto.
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
- el `.ini` y el `.set` valen, y el `.ini` debe llevar `[Common] Login=` sin contraseña: la
  toma de la base de cuentas del terminal. Sin `Login`, el tester no arranca (`the account is
  not specified`);
- `FILE_COMMON` funciona desde el agente;
- `OnDeinit` corre **antes** de que el tester cierre lo abierto. Por eso el volcado no ve ese
  cierre, y con una posición abierta el neto del informe no se puede cruzar;
- el informe se lee con el terminal en inglés. En otro idioma, el cruce se omite y se avisa;
- el histórico M1 hace falta con «Máx. barras en la ventana» por encima de las barras pedidas.

**Desde Claude Desktop.** Es una app empaquetada de Windows: sus procesos ven una copia aparte
de `%APPDATA%\MetaQuotes`, sin las cuentas ni el histórico del terminal real. Las pruebas `mt5`
se lanzan allí como un proceso normal de Windows (un `.cmd` abierto con `explorer.exe`), no como
hijas de la sesión. Desde una terminal normal no hay que hacer nada.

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
