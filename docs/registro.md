# Registro de pruebas y manifiesto de reproducibilidad

Código: `core/trials/`. Decisiones: ADR-0003 (holdout por activo), ADR-0007 (PBO) y
ADR-0015 (N, holdout en tiempo e identidad de una prueba). La base de datos es SQLite, en
`data_store/forja.sqlite`.

## Tablas

- **`prueba`.** Una fila por prueba distinta, con las columnas del plan de la Fase 0 §4:
  - `clave` única;
  - `hash_logica` y `hash_familia`;
  - `dataset_id`, `simbolo`, `timeframe`;
  - `tramo` (`is`, `oos`, `wf_<k>`, `holdout`, `fresco`, `completo` o `simulado`, el de los
    caminos del Vision Lab), `desde`, `hasta`;
  - `tipo` y `cuenta_seleccion`;
  - `params_json` y `costes_hash`;
  - `semilla` y `motor_version`;
  - `metricas_json`, `retornos_ruta` (Parquet de retornos para el PBO y el DSR) y
    `manifiesto_ruta`.
- **`apertura_holdout`.** Una fila por apertura, con:
  - el activo, el timeframe, el corte y la estrategia;
  - su familia (`hash_familia`; vacía en las anteriores al ADR-0027);
  - la prueba que la usó y el veredicto.

  Cada estrategia abre el holdout de un activo **una sola vez**, en cualquier timeframe.
  Las aperturas se **cuentan por activo**: abrir el holdout del mismo activo en otro
  timeframe suma a la misma cuenta.
- **`corte_holdout`.** La fecha de inicio del holdout de cada **activo**, común a todos sus
  timeframes (si no, un H4 vería el holdout de un H1). Guarda con qué timeframe se fijó,
  como dato. Un registro antiguo, con un corte por (símbolo, timeframe), se migra al abrirlo
  quedándose con el corte más antiguo de cada activo.

## Identidad de una prueba (`clave`)

Es el sha256 canónico de estos campos:
- `hash_logica` y los parámetros;
- `dataset_id`, símbolo y timeframe;
- tramo, **tipo**, **desde** y **hasta**;
- `costes_hash`, `motor_version` y la semilla.

Repetir exactamente la misma prueba devuelve el id que ya tenía y no suma nada.

El tipo y el periodo no estaban en el plan. Se añaden por dos motivos:
- un Monte Carlo y una prueba al azar con la misma semilla son pruebas distintas;
- dos configuraciones de walk-forward dan ventanas distintas con la misma etiqueta `wf_k`.

## Qué suma a N (`contar`)

| Tipo | ¿Suma a N? |
|---|---|
| backtest, optimizacion, genoma, quantlab | Sí, cada prueba distinta. Se puede marcar `cuenta_seleccion=False`, por ejemplo para un multiactivo sin reoptimizar. |
| sensibilidad, montecarlo, azar, paridad | No. Se registran igual, para el reporte, y nunca pueden declararse de selección. |

`contar(hash_familia)` da la N de la familia, es decir, las variantes del mismo grafo
base. `contar(..., cuenta_seleccion=False)` cuenta las de robustez, y `None` cuenta todas.
El N efectivo, que agrupa variantes correlacionadas, se calcula en la fase 2.

## Holdout (ADR-0003)

1. **Corte.**
   - `calcular_corte(desde, hasta)` da el inicio del último 20 % en **tiempo de
     calendario**, no en barras.
   - `fijar_corte(simbolo, tf, corte)` lo fija al registrar el activo por primera vez (lo hace
     `forja datos importar`); `tf` solo se guarda como dato.
     Repetirlo igual no hace nada; moverlo falla (`CorteYaFijado`).
   - Los datos posteriores forman el tramo `fresco`.
2. **Apertura.** `abrir_holdout(simbolo, tf, hash_logica, familia=...)` registra la
   apertura y devuelve `(id, previas)`.
   - Falla si el activo no tiene corte (`HoldoutNoAbierto`).
   - Falla si esa estrategia ya lo abrió en ese activo, en cualquier timeframe
     (`HoldoutYaAbierto`).
   - Falla si otra estrategia de su familia ya suspendió el holdout de ese activo
     (`FamiliaVetada`, ADR-0027): examinar otra sería reoptimizar con el holdout a la vista.
3. **Ejecución.**
   - Toda prueba con `tramo="holdout"` necesita una apertura libre de esa estrategia en
     ese activo, y queda ligada a ella.
   - Sin apertura, falla (`HoldoutNoAbierto`).
   - Una segunda ejecución distinta también falla (`HoldoutYaAbierto`).
4. **Veredicto.** `cerrar_holdout(id, veredicto)` anota el resultado.
5. **Gasto del holdout.**
   - `aperturas(simbolo, tf)` cuenta las aperturas del activo, que entran en el Deflated
     Sharpe del examen final.
   - `holdout_gastado()` avisa a partir de 5 aperturas.

## Manifiesto de reproducibilidad (`manifiesto.py`)

Es un JSON junto a cada resultado:

```json
{
  "forja_version": "0.0.1",
  "motor_version": "0.0.1",
  "creado": "2026-10-26T12:00:00Z",
  "plataforma": {"sistema": "Windows-11", "arquitectura": "AMD64", "python": "3.14.7",
                 "numpy": "2.5.4", "numba": "0.68.0", "polars": "2.1.0"},
  "estrategia": {"hash_logica": "...", "hash_completo": "...", "ruta": "estrategias/cruce_ema.json"},
  "dataset": {"dataset_id": "...", "simbolo": "XAUUSD", "timeframe": "H1",
              "desde": "...", "hasta": "..."},
  "ficha": {"simbolo": "XAUUSD", "vigente_desde": "2000-01-01", "hash": "..."},
  "costes": {"hash": "...", "spread": "real", "comision": "...", "swap": "...", "slippage": "..."},
  "params": {"ema_rapida.periodo": 20},
  "semilla": 86,
  "comando": "forja backtest estrategias/cruce_ema.json --data XAUUSD --tf H1",
  "prueba_id": 123
}
```

- `argumentos()` reconstruye la llamada exacta a partir de `comando`.
- `verificar(almacen=..., base=..., registro=...)` lista los problemas. Comprueba que:
  - el dataset y su partición existen;
  - la estrategia existe y sus hashes coinciden;
  - la ficha existe con ese hash;
  - el hash de los costes cuadra;
  - la prueba existe en el registro.

  Una lista vacía significa que todo cuadra.
- `costes.hash` es el sha256 canónico de `spread`, `comision`, `swap` y `slippage`. El
  modelo de costes detallado llega con el motor.
- La reejecución completa desde el manifiesto llega en la fase 1.

## Repeticiones

Repetir exactamente una prueba (la misma clave) no suma. La excepción es una prueba
registrada antes como robustez y repetida ahora como selección: por ejemplo, una celda del
multiactivo que luego se valida a mano como estrategia. Desde ese momento cuenta. Al
revés, nunca se descuenta.
