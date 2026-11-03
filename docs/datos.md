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

## Fase 2: descarga del catálogo amplio (ADR-0023)

Código: `core/data/descargar/`, `core/flujos/descarga.py`, `forja datos descargar`. El manual
para la descarga masiva está en `docs/descarga-catalogo.md`.

### Dukascopy

- **Dos servidores con la misma información** (comprobado el 2026-10-29 con EUR/USD del
  2024-01-02: OHLC idénticos y volumen igual).
  - `jetta` (por defecto): `jetta.dukascopy.com/v1`, la API de exportación. Un JSON por día y
    lado, con los precios en incrementos y el `multiplier` (el divisor del precio). Pide la
    cabecera `Referer` del widget de exportación.
  - `datafeed`: `datafeed.dukascopy.com/datafeed`, los `.bi5` clásicos. Desde 2026-10 responde
    con 429/503, 301 a HTTPS y cortes de conexión: queda como alternativa (`--backend datafeed`).
    No trae divisor: se usa el `priceScale` del catálogo.
- **Formato `.bi5`** (verificado byte a byte contra el JSON): LZMA con registros big-endian.
  - Velas, 24 bytes `>iiiiif`: segundos desde las 00:00 UTC, **open, close, low, high**
    (¡ese orden!) y volumen float32.
  - Ticks, 20 bytes `>iiiff`: ms desde el inicio de la hora, ask, bid, volumen ask y bid.
  - En el JSON, los volúmenes de los ticks vienen ×10^6 respecto al `.bi5`.
- **Divisor.** Es 10^`priceScale` de los metadatos del instrumento: 5 en los pares de 5
  decimales, 3 en los JPY, el oro, los índices, las acciones y el petróleo, 1 en el BTC.
  Con `jetta` se lee del `multiplier` de cada respuesta y se contrasta con el catálogo: si no
  cuadran, el proceso se detiene (`EscalaInconsistente`).
- **Qué baja.** Las velas M1 de bid y de ask por día. Si un día laborable no tiene velas, pide
  los ticks horarios (empieza por las 12:00: sin ticks a mediodía, es festivo y cuesta una
  petición) y los agrega a M1. Los ticks agregados dan exactamente las velas del día
  (comprobado con EUR/USD, 2024-01-03: OHLC y volumen, bid y ask).
- **Caché y reanudación.** Todo lo bajado queda en `data_store/descargas/` (fuera de git), un
  fichero por día y lado. Un 404 se anota como «sin datos» y no se repite. El día en curso no
  se pide ni se guarda. Repetir el comando no hace ninguna petición.
- **Límite de velocidad y reintentos.** Un intervalo mínimo entre peticiones (`--intervalo`,
  0,1 s), reintentos con espera creciente (2, 4, 8... s, tope 120) en 400/408/425/429/5xx y errores
  de red, y respeto de `Retry-After`. Antes de empezar y cada 200 días comprueba que queden
  `--minimo-disco-gb` (20) libres.
- **Origen del manifiesto.** Una huella sha256 por mes de ficheros, no por día.
- **`tick_volume`** es el volumen de las velas bid, igual que el importador del vault.

### Binance

`data.binance.vision/data/spot/monthly/klines/<PAR>/1m/`: un ZIP por mes, con su `.CHECKSUM`
(se verifica). Solo meses cerrados. Un mes inexistente se anota como vacío. El ZIP pasa por
`core/data/importar/binance.py`, el mismo importador de los ZIP locales. Sin ask ni spread.

### Mismo camino que lo importado

`core/flujos/datos.py::guardar_importado`: calidad, `Almacen.escribir`, catálogo y
`asegurar_corte` (holdout, ADR-0003). Lo usan `forja datos importar` y `forja datos descargar`.
Cada descarga añade una línea a `data_store/descargas/registro.jsonl` y marca el dataset con la
nota «Descargado de...».

> **Cuidado con el holdout.** El corte se fija con el primer dataset del activo y ya no se
> mueve. Por eso un `--desde`/`--hasta` parcial en un mercado sin corte se rechaza, salvo con
> `--rango-parcial`.

### Catálogo (`catalogo_mercados.json`)

Lo genera `scripts/generar_catalogo.py` desde Dukascopy y Binance: 518 mercados.

| Clase | Mercados | Fuente |
|---|---|---|
| Forex | 55 | Dukascopy |
| Metales | 12 | Dukascopy |
| Materias primas | 11 | Dukascopy |
| Índices | 19 | Dukascopy |
| Acciones (CFD) | 296 (250 de EE. UU., 46 europeas) | Dukascopy |
| ETF | 25 | Dukascopy |
| Cripto | 100 | Binance (spot USDT) |

Prioridad 1: los 7 del almacén. Prioridad 2: 37 más líquidos (hasta 44, la cifra del plan Elite
de StratOS; **su lista exacta no está documentada**, así que es una estimación). Prioridad 3:
el resto. Dukascopy solo tiene 11 materias primas (StratOS anuncia 30).

### Fichas de los mercados nuevos

`core/data/descargar/fichas.py`. Punto y dígitos salen del `priceScale` de los metadatos. Los
costes salen de `core/data/descargar/costes_por_clase.json`, **aprobada por Adrián el
2026-10-30** (`docs/costes-propuestos.md`). `forja datos fichas --generar` escribió las 516
fichas que faltaban en `core/data/fichas/`; se niega si la tabla vuelve a `propuesta`.

### Comparación con los 7 mercados del vault (2026-10-29)

`uv run python -m scripts.comparar_descarga` (y `pytest -m red`). Se baja un mes en M1, bid y
ask, se remuestrea a M15 (cubos UTC; ES y NQ ya son M1) y se compara con el dataset importado.
Dos meses, 2024-03 y 2015-06:

| Mercado | Barras comunes 2024-03 | Barras comunes 2015-06 | Bid y ask iguales |
|---|---|---|---|
| EURUSD (M15) | 2.020 | 2.112 | 100 % |
| GBPUSD (M15) | 2.020 | 2.112 | 100 % |
| USDJPY (M15) | 2.020 | 2.112 | 100 % |
| XAUUSD (M15) | 1.844 | 2.016 | 100 % |
| GDAXI (M15) | 1.777 | 1.235 | 100 % |
| ES (M1) | 25.874 | 18.333 | 100 % |
| NQ (M1) | 26.643 | 18.428 | 100 % |

Diferencia máxima: 0,0 puntos en las ocho columnas de precio, en todos. Las únicas diferencias
son barras sueltas en las pausas diarias (hasta 13 por mes, el 1 % o menos): el vault conserva
barras M15 con volumen 0 a las 20:00-21:00 UTC que no tienen ninguna barra M1 debajo, y en el
GDAXI de 2015 la descarga tiene 13 barras de volumen casi nulo que el vault no tiene. No hay
discrepancias de precio, de hora ni de lado.

### Pendiente para la sesión principal (motor)

`core/data/remuestreo.py` quita siempre las barras del fin de semana del bróker. Con la cripto
(24/7) eso borraría sábados y domingos al remuestrear. No se ha tocado (`core/engine/` y
compañía no son de esta tarea). Además, el reporte de calidad de la cripto usa el calendario
de lunes a viernes (de ahí una cobertura de 133 %).
