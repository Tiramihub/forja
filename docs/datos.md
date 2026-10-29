# Datos: formato canónico, almacén y ficha de símbolo

Código: `core/data/`. Decisiones: ADR-0008 (Dukascopy en la fase 1) y ADR-0014 (barras
ask). En la Fase 0 se definen los contratos. Los importadores y el reporte de calidad
llegan en la fase 1.

## Barras: esquema Arrow fijo (`formato.py`)

| Columna | Tipo | Notas |
|---|---|---|
| `ts` | int64 | ns UTC, apertura de la barra; ordenada de forma estricta (sin duplicados) |
| `open`, `high`, `low`, `close` | float64 | **bid**; obligatorias y finitas |
| `ask_open`, `ask_high`, `ask_low`, `ask_close` | float64, anulable | cuando la fuente da barras ask (Dukascopy sí); en cada barra vienen las cuatro o ninguna |
| `tick_volume` | float64 | obligatoria |
| `spread` | int32, anulable | en puntos, cuando la fuente lo da en vez de ask |

**Cómo usa el motor estas columnas:** ask si existe; si no, bid + spread; si no hay
ninguno de los dos, el modelo de spread configurado (§4).

`a_canonico(tabla)` valida la tabla y la devuelve con este esquema exacto. Las columnas
opcionales que faltan se rellenan con nulos. Rechaza:
- columnas desconocidas o con otro tipo, sin conversiones silenciosas: un float32 no se
  convierte a float64;
- nulos, NaN o infinitos en las columnas obligatorias;
- un `ts` que no sea int64 en ns UTC.
  - Se acepta `timestamp[ns, UTC]` de Arrow, que se pasa a int64.
  - Se rechazan `timestamp` en otra unidad o en otra zona, float e int32.
  - Un int64 fuera de 1971-2100 se rechaza: casi seguro son segundos o microsegundos. Es
    la lección de pandas 3 (ADR-0011).

Los Parquet se escriben con zstd y sin índice de pandas.

## Hash del contenido

- **Qué se hashea.** Sha256 de las particiones (símbolo, timeframe) en orden. Cada una
  lleva una cabecera `símbolo␟timeframe␟filas\n` seguida de sus filas.
- **Cómo se escriben las filas.** En binario little-endian, con las columnas en el orden
  del esquema. Cada columna anulable va precedida de un byte de validez, y sus nulos se
  escriben como 0.
- **Prefijo.** Todo empieza por `forja-dataset-v1\n`.
- **Qué no se hashea.** El fichero Parquet: dos escrituras idénticas pueden dar bytes
  distintos. Reescribir con otra compresión da el mismo hash.
- **Por qué hay cabecera.** El plan pedía solo las filas. La cabecera evita que dos
  símbolos con las mismas barras compartan id.
- **`dataset_id`.** Son los 16 primeros caracteres hexadecimales del hash.

## Almacén (`almacen.py`)

```
data_store/
  datasets/<dataset_id>/
    manifest.json
    calidad.json                 # reporte de calidad (lo rellena la fase 1)
    <simbolo>/<tf>/<año>.parquet # año UTC de la apertura de la barra
  catalogo.duckdb                # índice, reconstruido desde los manifest
```

- **Inmutable.** `escribir()` falla con `DatasetExistente` si ese contenido ya está en el
  almacén.
- **Correcciones.** Una corrección es otro dataset, con `padre` apuntando al anterior. El
  padre tiene que existir.
- **Escritura atómica.** Se escribe en una carpeta temporal y se renombra al final.
- `verificar(id)` recalcula el hash desde los Parquet y lo compara con el id.
- `actualizar_catalogo()` reconstruye `catalogo.duckdb` (tabla `datasets`), y
  `consultar(sql)` lo lee en solo lectura.

### Manifiesto del dataset

| Campo | Contenido |
|---|---|
| `dataset_id` | 16 hex |
| `fuente` | `dukascopy`, `mt5:<broker>`, `binance`, `yfinance` o `csv` |
| `simbolos`, `timeframes` | ordenados |
| `desde`, `hasta` | ISO UTC de la primera y la última apertura |
| `filas` | total |
| `version_formato` | 1 |
| `padre` | dataset corregido, o `null` |
| `creado` | ISO UTC |
| `origen` | lista de `{ruta, sha256}` de los ficheros de entrada |
| `nota` | texto libre |

## Ficha de símbolo (`ficha.py`)

Modelo `FichaSimbolo`, con los campos de §4 de la especificación más `nota`.

**Validaciones:**
- `punto` = 10^-`digitos`;
- `lote_min` ≤ `lote_max`, y `lote_min` es múltiplo de `lote_paso`;
- `zona_sesion` existe en tzdata;
- `cierre_diario` en formato HH:MM;
- con `comision_modo = "ninguna"`, la comisión es 0;
- sesiones con inicio antes del fin ("24:00" cierra el día).

**Modos de coste:**
- `swap_modo`:
  - `puntos`: puntos por lote y noche;
  - `dinero_por_lote`: divisa de beneficio por lote y noche;
  - `pct_anual`: % anual del nominal, prorrateado por noche.
- `comision_modo`:
  - `por_lote_ida_vuelta`: dinero por lote, entrada + salida;
  - `pct_nominal_ida_vuelta`: % del nominal, donde 0.005 = 0,005 %;
  - `ninguna`.

`hash_ficha()` da el sha256 de su JSON canónico, que es el que va al manifiesto de
reproducibilidad.

### Fichas de ejemplo (`core/data/fichas/`)

Son los costes de las notas 76 y 86 del vault, **provisionales hasta tener broker**, con
`fuente_ficha = "manual"`. El spread real se toma de las velas bid/ask.

| | XAUUSD | EURUSD |
|---|---|---|
| Punto, dígitos | 0.01, 2 | 0.00001, 5 |
| Contrato | 100 oz | 100.000 EUR |
| Comisión (ida y vuelta) | 0,005 % del nominal | 6 USD por lote |
| Swap | largos −28 USD por lote y noche; cortos 0 (prudencia) | pendiente de broker (0) |
| Triple swap | miércoles | miércoles |
| Sesión (Nueva York) | dom 18:00 – vie 17:00, con pausa diaria de 17:00 a 18:00 | dom 17:00 – vie 17:00 |
| Cierre diario | 17:00 NY | 17:00 NY |

Los índices CFD no tienen ficha en la Fase 0. Cuando la tengan, su financiación será:
largos al 5,5 % anual prorrateado por noche (÷360), viernes ×3, cortos sin abono.

`vigente_desde` es 2000-01-01 porque el mismo modelo de costes se aplica a todo el
histórico. El nivel mínimo de stops y el apalancamiento quedan pendientes de broker.

## Fase 1: importación, calidad, calendario y remuestreo

### Importar (`core/data/importar/`)

- **Dukascopy** (`dukascopy.py`): lee los CSV del vault (`SIMBOLO_<periodo>_bid.csv` y
  `_ask.csv`) en solo lectura (ADR-0008).
  - Junta el bid y el ask por `ts`. Una barra sin ask lleva las `ask_*` nulas.
  - Quita los duplicados idénticos. Un `ts` repetido con datos distintos es un error.
  - Elimina las **barras de relleno** (planas y con volumen 0) y las cuenta.
  - Guarda en `origen` la ruta y el sha256 de cada fichero.
- **Comando:** `forja datos importar --fuente dukascopy --simbolo XAUUSD [--desde --hasta]`.
  - La carpeta y el timeframe salen solos: `data_m15` y `data_m15_otros` son M15;
    `data_idx`, M1.
  - Importar dos veces el mismo contenido no duplica el dataset.
  - Si el activo aún no tiene corte del holdout, lo fija con este dataset (ADR-0003; vale
    para todas las fuentes). Uno ya fijado no se mueve con datos nuevos.
- **Rutas:** `FORJA_DUKASCOPY` (por defecto `D:\Cerebro\Claude\backtest`) y
  `FORJA_DATA_STORE` (por defecto `./data_store`).

### Calidad (`calidad.py`)

`calidad.json` guarda un informe por partición (`"XAUUSD/M15"`). El informe solo detecta y
registra: no corrige nada. Contiene:

- filas, desde y hasta;
- **huecos** dentro del día del bróker (número, barras que faltan y los mayores);
- **huecos largos** (más de 3,5 días);
- cortes entre días;
- **OHLC incoherente** y **precios cero**, con ejemplos;
- **saltos anómalos**: retornos de más de 10 desviaciones robustas (MAD × 1,4826);
- **cobertura %** frente a los días laborables del bróker;
- barras de fin de semana;
- **spread medio por hora del bróker**, en puntos si hay ficha;
- lo que contó el importador: relleno eliminado, duplicados y barras sin ask.

Comandos: `forja datos calidad <dataset_id>` y `forja datos listar`.

### Calendario del bróker (`tiempo.py`)

- El día del bróker cierra a `cierre_diario` en `zona_sesion` (de la ficha). Por defecto,
  a las 17:00 de Nueva York, con el horario de verano.
- La hora del bróker es la local desplazada para que ese cierre sea las 00:00. Con 17:00
  NY es NY+7, como un servidor EET-NY.
- El sábado y el domingo del bróker son fin de semana. El domingo a las 17:00 NY ya es
  lunes del bróker.

### Remuestreo (`remuestreo.py`)

1. **Fin de semana.** Antes de agregar se quitan las barras del fin de semana del bróker.
2. **Alineación.** Las barras se alinean al reloj del bróker: H4 empieza a las 00, 04,
   08... del bróker, y D1 es el día del bróker.
3. **Reglas de cada columna.**

   | Columna | Regla |
   |---|---|
   | OHLC | Las estándar |
   | `ask_*` | Las mismas, y nulas si falta alguna en la barra |
   | `tick_volume` | La suma |
   | `spread` | El máximo |

4. **Enlace con la serie base.** Cada barra agregada guarda `i0` (su primera barra base) e
   `i1` (la primera barra base tras su cierre). Una señal al cierre de la barra j se
   ejecuta en la apertura de la barra base `i1[j]`: así se ejecuta sobre la base sin mirar
   al futuro.

### MT5 y Binance

- **MT5** (`importar/mt5.py`). Lee el CSV de `mql/export_scripts/exportar_datos.mq5`, que
  se ejecuta con `uv run python -m scripts.exportar_mt5 EURUSD M15`.
  - **Barras.** Son bid y traen `spread` en puntos; no traen ask.
  - **Hora.** MT5 da la hora del servidor, que se pasa a UTC con `--zona-servidor`. Las
    opciones son:
    - `ny+7`, por defecto: el día cierra a las 17:00 NY y cambia de hora con EE. UU.;
    - `eet`: Europe/Athens, cambia con la UE;
    - `fijo:<horas>`.
  - **Cómo elegir la zona.** Se comparan las barras con las de Dukascopy en las fechas
    comunes. En la prueba del 2026-10-28, MetaQuotes-Demo es `eet`: diferencia mediana de
    1 punto con Dukascopy y p90 de 4. Con `ny+7`, el p90 sube a 11 en las semanas en que la
    UE y EE. UU. cambian de hora en fechas distintas.
  - **Comando:** `forja datos importar --fuente mt5 --fichero EURUSD_M15.csv
    --zona-servidor eet`.
  - **Ticks.** El script también vuelca ticks (`InpTicks`); su importador llega con la
    paridad de la fase 3.
- **Binance** (`importar/binance.py`). Lee los klines mensuales públicos, en CSV o ZIP.
  - La hora viene en ms, o en µs desde 2025, y se detecta sola.
  - No hay ask ni spread: el motor necesitará un spread fijo para estos datos.
  - **Comando:** `forja datos importar --fuente binance --fichero BTCUSDT-1h-*.zip
    --simbolo BTCUSDT --tf H1`.
