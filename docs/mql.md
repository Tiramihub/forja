# Generador MQL y paridad (Fase 3)

Código: `core/mql/` y plantillas en `mql/templates/`. Plan: `docs/plan-fase-3.md`. Este
documento crece con la fase.

Un EA generado **no se da por bueno hasta pasar la paridad** con el Strategy Tester (§11).
Hoy el circuito llega hasta la compilación: todavía no hay paridad medida.

| Pieza | Estado |
|---|---|
| Representación intermedia y generador determinista | Hecho |
| Compilación con MetaEditor | Hecha |
| Plantillas de nodos | 6: los de la estrategia 01 (`indicador.ema`, los dos cruces, `orden.mercado`, `salida.stop_fijo` y `riesgo.lote_fijo`) |
| Tester, volcado y paridad | Pendiente (paso 3) |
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

## Pruebas

- **En la CI:** `tests/unit/test_mql_generador.py` y `tests/paridad/test_estrategias.py`.
  Lo que aún no está cubierto va con `xfail(strict=True)`.
- **En local, con MT5** (`uv run pytest -m mt5`): `tests/paridad/test_compilacion.py` compila
  de verdad. Se exige que no haya errores ni advertencias, y un error bloquea la entrega.
