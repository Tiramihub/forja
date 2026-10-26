# Plan de la Fase 0 — cimientos

Fecha: 2026-10-26. Estado: **borrador para que Adrián lo revise**. No se escribe código
hasta que este plan esté aprobado y las preguntas del final tengan respuesta.

## Qué queda hecho al cerrar la fase

Son los criterios de §15 y los que añaden los ADR:

1. Repositorio con la estructura de §3, `CLAUDE.md`, `docs/spec.md` y `docs/decisiones/`.
   *Ya está, salvo el código.*
2. Entorno `uv` con Python 3.14 y dependencias fijadas. `uv sync` funciona en limpio y una
   función `@njit` compila (ADR-0002).
3. Integración continua escrita (`.github/workflows/ci.yml`) con ruff, mypy estricto en
   `core/` y pytest, en verde en local. En GitHub, cuando haya remoto (ADR-0001).
4. Esquema Pydantic del grafo v1 con validación, hash canónico y migrador, y sus pruebas.
5. Formato Parquet y ficha de símbolo definidos, documentados (`docs/datos.md`) y con
   pruebas de ida y vuelta.
6. Registro de pruebas (SQLite), incluida la tabla de aperturas del holdout por activo
   (ADR-0003), y manifiesto de reproducibilidad definidos y probados.

**Lo que no entra:** ningún indicador, ningún motor y ningún importador real. Todo eso es
la fase 1. La Fase 0 define los contratos que el resto va a usar.

## Ficheros que se crean

```
pyproject.toml                 # proyecto "forja", Python >=3.14,<3.15, dependencias fijadas
uv.lock
.gitignore                     # data_store/, .venv/, *.parquet fuera de tests/, .env
.env.example                   # vacío de valores
.github/workflows/ci.yml
docs/datos.md                  # formato canónico, ficha de símbolo, versiones de dataset
docs/grafo.md                  # esquema del grafo v1 con ejemplos
docs/registro.md               # registro de pruebas y manifiesto
core/__init__.py               # versión del motor (forja.__version__)
core/graph/esquema.py          # modelos Pydantic del grafo
core/graph/tipos.py            # tipos de puerto y compatibilidad
core/graph/catalogo.py         # modelo de "tipo de nodo" + registro (vacío salvo 6 nodos de ejemplo)
core/graph/validar.py          # reglas de validación (las que no caben en Pydantic)
core/graph/hash.py             # JSON canónico y hashes
core/graph/migrar.py           # registro de migraciones vN -> vN+1
core/data/formato.py           # esquema Arrow del dataset canónico y su hash
core/data/ficha.py             # ficha de símbolo (Pydantic)
core/data/almacen.py           # rutas del data_store y escritura inmutable por hash
core/trials/registro.py        # registro de pruebas en SQLite
core/trials/manifiesto.py      # manifiesto de reproducibilidad
cli/__init__.py, cli/main.py   # comando "forja" con "forja version" y "forja validar-grafo"
tests/unit/...                 # pruebas de todo lo anterior
tests/fixtures/grafos/*.json   # grafos válidos e inválidos de ejemplo
```

Las carpetas del resto de módulos (`engine/`, `validate/`...) se crean vacías con un
`README.md` de una línea, para que la estructura exista desde el principio.

## 1. Esquema del grafo v1

### Modelos

```python
class TipoPuerto(StrEnum):           # core/graph/tipos.py
    SERIE = "serie"        # serie numérica por barra
    SENAL = "senal"        # booleana por barra
    EVENTO = "evento"      # pulso: True solo en la barra en que ocurre
    PRECIO = "precio"      # serie numérica en unidades de precio
    TAMANO = "tamano"      # lotes
    ENTERO = "entero"
    ORDEN = "orden"        # nuevo: une salidas y riesgo a su orden (pregunta 1)

class ParamNumerico(BaseModel):
    valor: float | int
    min: float | int | None = None
    max: float | int | None = None
    paso: float | int | None = None
    optimizable: bool = False
    # validación: min <= valor <= max; si optimizable, min, max y paso obligatorios;
    # (valor - min) múltiplo de paso con tolerancia 1e-9; enteros si el tipo de nodo lo pide

class ParamOpcion(BaseModel):          # p. ej. direccion: "largo" | "corto" | "ambos"
    valor: str                          # se valida contra las opciones del catálogo

class Nodo(BaseModel):
    id: str                             # ^[a-z][a-z0-9_]{0,40}$, único en el grafo
    tipo: str                           # "categoria.nombre", debe existir en el catálogo
    entradas: dict[str, str] = {}       # nombre de puerto -> referencia (ver abajo)
    params: dict[str, ParamNumerico | ParamOpcion] = {}
    nota: str | None = None             # no entra en el hash de lógica
    posicion: tuple[float, float] | None = None   # del lienzo; no entra en el hash de lógica

class Grafo(BaseModel):
    schema_version: Literal["1.0"]
    id: str
    nombre: str
    simbolo_por_defecto: str | None = None
    timeframe: Literal["M1","M5","M15","M30","H1","H4","D1"]
    nodos: list[Nodo]
    excepcion_sin_stop: str | None = None   # texto de justificación si no hay stop (§5)
    propietario: str | None = None          # ADR-0010
```

### Referencias entre nodos

- `"ema_rapida"`: la salida por defecto del nodo.
- `"bollinger.superior"`: un puerto concreto de un nodo con varias salidas (pregunta 2).
- Fuentes implícitas, sin nodo: `precio.open|high|low|close|tipico|mediano`, `tiempo.hora`,
  `tiempo.dia_semana`, `mercado.spread`, `mercado.volumen_ticks`. Se declaran en el
  catálogo como "nodos fuente" de sistema.

### Catálogo (en esta fase, solo el modelo y 6 nodos de ejemplo)

```python
class TipoNodo(BaseModel):
    tipo: str                        # "indicador.ema"
    categoria: str
    entradas: dict[str, TipoPuerto]
    salidas: dict[str, TipoPuerto]   # la primera es la salida por defecto
    params: dict[str, EspecParam]    # tipo (int/float/opcion), rango permitido, por defecto
    repinta: bool = False            # si True, el nodo solo puede existir en versión confirmada
    descripcion: str
```

Los 6 nodos de ejemplo son los del grafo de §5: `indicador.ema`, `logica.cruza_arriba`,
`orden.mercado`, `salida.stop_atr`, `riesgo.porcentaje` y la fuente `precio`. Sirven para
probar la validación; las fórmulas llegan en la fase 1.

### Reglas de validación (`validar.py`)

Cada error devuelve un código, el id del nodo y un mensaje en español.

| Código | Regla |
|---|---|
| G01 | ids únicos y con formato válido |
| G02 | `tipo` existe en el catálogo |
| G03 | cada entrada obligatoria del tipo está conectada; no hay entradas desconocidas |
| G04 | cada referencia apunta a un nodo y puerto existentes |
| G05 | tipos de puerto compatibles (SENAL ↔ EVENTO convertible; PRECIO es subtipo de SERIE: una entrada SERIE admite PRECIO, una entrada PRECIO solo admite PRECIO; el resto, exacto). **Corregido el 2026-10-26 (ADR-0013):** antes decía "PRECIO acepta SERIE", que era ambiguo |
| G06 | sin ciclos (orden topológico; el ciclo se informa con su recorrido) |
| G07 | sin nodos sueltos: todo nodo llega a alguna orden o salida visual |
| G08 | cada orden tiene exactamente un nodo de riesgo |
| G09 | cada orden tiene al menos una salida de tipo stop, o `excepcion_sin_stop` no vacío |
| G10 | parámetros dentro del rango del catálogo y del propio parámetro |
| G11 | ningún nodo con `repinta=True` sin su variante confirmada |

### Hashes (`hash.py`)

- **JSON canónico:** claves ordenadas, sin espacios, números con `repr` de Python y
  nodos ordenados por id.
- `hash_logica`: sha256 del JSON canónico **sin** `nombre`, `nota`, `posicion` ni
  `propietario`. Dos grafos que operan igual tienen el mismo hash aunque cambie el
  lienzo. Es el que va al registro de pruebas.
- `hash_completo`: sha256 de todo, para versionar.
- `hash_familia`: como `hash_logica`, pero con los **valores** de los parámetros
  optimizables quitados (se mantienen sus rangos). Agrupa las variantes de una misma
  estrategia para el PBO (ADR-0007) y para el N del Deflated Sharpe.

### Migrador (`migrar.py`)

- Un registro `{"1.0": migrar_1_0_a_1_1, ...}` vacío en la v1.
- `cargar(json)` aplica las migraciones en cadena hasta la versión actual y valida.
- Prueba: una migración de juguete en `tests/` que renombra un parámetro y comprueba que un
  grafo viejo carga y que el `hash_logica` cambia solo si cambia la lógica.

## 2. Formato canónico de datos

### Rutas

```
data_store/
  datasets/<dataset_id>/                       # dataset_id = hash (16 primeros hex) del contenido
    manifest.json
    calidad.json                               # reporte de calidad (lo rellena la fase 1)
    <simbolo>/<tf>/<año>.parquet
  catalogo.duckdb                              # índice de datasets (vista sobre los manifest)
```

Un dataset es inmutable. Una corrección crea otro `dataset_id` cuyo `manifest.json`
apunta al anterior en `padre`.

### Columnas (esquema Arrow fijo)

| Columna | Tipo | Notas |
|---|---|---|
| `ts` | int64 | ns UTC, apertura de la barra; ordenada y sin duplicados |
| `open`, `high`, `low`, `close` | float64 | **bid** |
| `ask_open`, `ask_high`, `ask_low`, `ask_close` | float64, anulable | cuando la fuente da barras ask (Dukascopy sí) — pregunta 3 |
| `tick_volume` | float64 | |
| `spread` | int32, anulable | en puntos, cuando la fuente lo da en vez de ask |

Compresión zstd, sin índice de pandas.

### Hash del dataset

Sha256 de las columnas en el orden de la tabla, fila a fila, en binario little-endian,
para cada (símbolo, tf), concatenado en orden. **No** se hashea el fichero Parquet, porque
dos escrituras idénticas pueden dar bytes distintos (metadatos). Prueba: escribir, leer,
reescribir con otra compresión y obtener el mismo hash.

### Manifiesto del dataset

`dataset_id`, `fuente` (dukascopy | mt5:<broker> | binance | yfinance | csv), `simbolos`,
`timeframes`, `desde`, `hasta`, `filas`, `version_formato`, `padre`, `creado`,
`origen` (rutas o URL de los ficheros de entrada y sus sha256) y `nota`.

## 3. Ficha de símbolo (`ficha.py`)

```python
class FichaSimbolo(BaseModel):
    simbolo: str                  # "XAUUSD"
    fuente_ficha: str             # "manual" | "mt5:<broker>"
    clase: Literal["forex","metal","indice","materia_prima","cripto","accion","etf"]
    punto: float                  # 0.01 en XAUUSD, 0.00001 en EURUSD
    digitos: int
    contrato: float               # unidades por lote (100 oz, 100.000 EUR...)
    divisa_base: str | None
    divisa_beneficio: str         # "USD"
    lote_min: float; lote_max: float; lote_paso: float
    stops_nivel_min_puntos: int
    swap_modo: Literal["puntos","dinero_por_lote","pct_anual"]
    swap_largo: float; swap_corto: float
    triple_swap_dia: Literal["lunes","martes","miercoles","jueves","viernes"]
    comision_modo: Literal["por_lote_ida_vuelta","pct_nominal_ida_vuelta","ninguna"]
    comision: float
    zona_sesion: str              # "America/New_York"
    sesiones: list[Sesion]        # días y horas de cotización en esa zona
    cierre_diario: str = "17:00"  # en zona_sesion (§4)
    apalancamiento: float | None
    vigente_desde: date           # las fichas también se versionan
```

Se incluyen dos fichas de ejemplo (XAUUSD y EURUSD) con los costes que usaron las notas
76 y 86. Llevan la marca `fuente_ficha="manual"` hasta que haya broker.

## 4. Registro de pruebas (`core/trials/`, SQLite en `data_store/forja.sqlite`)

```sql
CREATE TABLE prueba (
  id INTEGER PRIMARY KEY,
  creada TEXT NOT NULL,              -- ISO UTC
  clave TEXT NOT NULL UNIQUE,        -- sha256 de la identidad de la prueba (dedupe)
  hash_logica TEXT NOT NULL,
  hash_familia TEXT NOT NULL,
  dataset_id TEXT NOT NULL,
  simbolo TEXT NOT NULL, timeframe TEXT NOT NULL,
  tramo TEXT NOT NULL,               -- is | oos | wf_k | holdout | fresco | completo
  desde TEXT, hasta TEXT,
  tipo TEXT NOT NULL,                -- backtest | optimizacion | sensibilidad | montecarlo | azar | genoma | quantlab | paridad
  cuenta_seleccion INTEGER NOT NULL, -- 1 si es una prueba entre las que se elige (entra en N); 0 si es de robustez
  params_json TEXT NOT NULL,
  costes_hash TEXT NOT NULL,
  semilla INTEGER,
  motor_version TEXT NOT NULL,
  metricas_json TEXT,                -- resumen (n, PF, Sharpe, t...)
  retornos_ruta TEXT,                -- Parquet con retornos por barra o por operación (para PBO/DSR)
  manifiesto_ruta TEXT NOT NULL
);
CREATE TABLE apertura_holdout (       -- ADR-0003
  id INTEGER PRIMARY KEY,
  creada TEXT NOT NULL,
  simbolo TEXT NOT NULL, timeframe TEXT NOT NULL,
  corte TEXT NOT NULL,               -- fecha de inicio del holdout de ese activo
  hash_logica TEXT NOT NULL,
  prueba_id INTEGER REFERENCES prueba(id),
  veredicto TEXT
);
CREATE TABLE corte_holdout (           -- la fecha de corte se fija una vez por activo
  simbolo TEXT, timeframe TEXT, corte TEXT NOT NULL, fijado TEXT NOT NULL,
  PRIMARY KEY (simbolo, timeframe)
);
```

- **Identidad de una prueba (`clave`):** `hash_logica`, parámetros, `dataset_id`, símbolo,
  tf, tramo, `costes_hash`, `motor_version` y semilla. Repetir exactamente la misma prueba
  no suma al conteo (pregunta 4).
- **API mínima:** `registrar(prueba) -> id`, `contar(hash_familia, cuenta_seleccion=True)`,
  `abrir_holdout(...)` (falla si la estrategia ya lo abrió para ese activo; devuelve el
  número de aperturas previas del activo), `aperturas(simbolo, tf)`.
- El N efectivo (agrupando variantes correlacionadas) se calcula en la fase 2; aquí solo
  se guarda lo necesario.

## 5. Manifiesto de reproducibilidad (`manifiesto.py`)

JSON junto a cada resultado:

```json
{
  "forja_version": "0.0.1",
  "motor_version": "0.0.1",
  "creado": "2026-10-26T12:00:00Z",
  "plataforma": {"sistema": "Windows-11", "arquitectura": "AMD64", "python": "3.14.7",
                 "numpy": "...", "numba": "...", "polars": "..."},
  "estrategia": {"hash_logica": "...", "hash_completo": "...", "ruta": "..."},
  "dataset": {"dataset_id": "...", "simbolo": "XAUUSD", "timeframe": "H1",
              "desde": "...", "hasta": "..."},
  "ficha": {"simbolo": "XAUUSD", "vigente_desde": "...", "hash": "..."},
  "costes": {"hash": "...", "spread": "real", "comision": "...", "swap": "...", "slippage": "..."},
  "params": {"ema_rapida.periodo": 20},
  "semilla": 86,
  "comando": "forja backtest ...",
  "prueba_id": 123
}
```

- **Prueba:** de un manifiesto se reconstruye la llamada exacta, y `forja` lo puede
  validar (todos los hashes existen en el almacén).
- La reejecución completa llega con el motor, en la fase 1.

## 6. Integración continua

`.github/workflows/ci.yml` en `windows-latest` (la plataforma real), con Python 3.14
mediante `astral-sh/setup-uv`. Pasos:

1. `uv sync --frozen`
2. `uv run ruff check .`
3. `uv run ruff format --check .`
4. `uv run mypy core`
5. `uv run pytest --cov=core --cov-fail-under=85`

Mientras no haya remoto, el mismo script corre en local con `uv run python -m
scripts.ci` (o un `Makefile`/`justfile`, pregunta 6).

## 7. Pruebas de la Fase 0 (se escriben antes del código)

| Prueba | Qué comprueba |
|---|---|
| `test_grafo_valido` | el grafo de §5 (completado según la pregunta 1) valida y su `hash_logica` es estable entre ejecuciones |
| `test_grafo_invalido_*` | un fixture por código G01-G11, cada uno da exactamente su error |
| `test_hash_invariante` | cambiar `nombre`, `nota` o `posicion` no cambia `hash_logica`; cambiar un parámetro sí |
| `test_hash_familia` | dos grafos que solo difieren en valores optimizables comparten `hash_familia` |
| `test_migrador` | migración de juguete en cadena; un grafo viejo carga en la versión actual |
| `test_parquet_ida_vuelta` | escribir, leer y reescribir con otra compresión: mismo hash y mismas filas |
| `test_dataset_inmutable` | escribir dos veces el mismo `dataset_id` falla; una corrección crea otro con `padre` |
| `test_ts_ns` | se rechaza cualquier `ts` que no sea int64 en ns UTC (lección de pandas 3, ADR-0011) |
| `test_ficha` | las fichas de ejemplo validan; lote_paso y digitos coherentes; triple swap válido |
| `test_registro_dedupe` | la misma prueba dos veces suma 1; con otra semilla o tramo suma 2 |
| `test_holdout` | el corte se fija una vez por activo; la misma estrategia no abre dos veces; se cuentan las aperturas por activo |
| `test_manifiesto` | ida y vuelta JSON; un hash inexistente en el almacén se detecta |
| `test_numba_humo` | una función `@njit` compila y devuelve lo esperado (ADR-0002) |

## Orden de trabajo y commits

1. `pyproject.toml`, `uv.lock`, `.gitignore`, `.env.example`, carpetas vacías con README y CI
   en vacío. Commit.
2. Pruebas del grafo y fixtures; después `tipos.py`, `esquema.py`, `catalogo.py`,
   `validar.py`, `hash.py`, `migrar.py` hasta verde. Commit.
3. Pruebas de datos; después `formato.py`, `almacen.py`, `ficha.py` y `docs/datos.md`.
   Commit.
4. Pruebas del registro y del manifiesto; después `registro.py`, `manifiesto.py` y
   `docs/registro.md`. Commit.
5. `cli/main.py` con `forja version` y `forja validar-grafo <fichero>`. Commit.
6. Repaso de los criterios de cierre uno por uno, con la salida de las pruebas, y revisión
   por un subagente buscando huecos en las reglas de validación. Commit de cierre.

## Preguntas antes de escribir código

1. **Cómo se unen salidas y riesgo a una orden.** En el ejemplo de §5, `stop` y `riesgo`
   no están conectados a nada.
   - **Propuesta:** la orden expone un puerto `orden`. Cada salida y el riesgo lo reciben
     como entrada: `"entradas": {"orden": "entrada"}`.
   - Una orden puede tener varias salidas (stop, objetivo, trailing, tiempo) y exactamente
     un riesgo.
2. **Puertos con varias salidas.** MACD (línea, señal, histograma), Bollinger (superior,
   media, inferior), ADX (+DI, −DI, ADX).
   - **Propuesta:** se referencian con `"nodo.puerto"`, y `"nodo"` a secas da la salida por
     defecto.
3. **Barras ask en el Parquet.** La especificación pide `spread` en barras y bid/ask solo
   con ticks. Dukascopy da barras ask completas, que son más precisas que un spread por
   barra (el spread varía dentro de la barra).
   - **Propuesta:** columnas `ask_*` opcionales; el motor usa ask si existe, y si no, el
     bid + spread.
4. **Qué suma al número de pruebas N.**
   - **Propuesta:** suma toda prueba de selección distinta (una combinación optimizada, una
     variante genética, cada idea probada a mano).
   - No suman las repeticiones exactas, ni las pruebas de robustez (sensibilidad, Monte
     Carlo, azar), ni la paridad.
   - Las de robustez se registran igual, para el reporte.
5. **El 20 % del holdout se mide en tiempo, no en barras.**
   - **Propuesta:** en tiempo de calendario. Se calcula sobre el dataset con el que se
     registra el activo por primera vez y se congela (ADR-0003).
   - Para un activo con huecos grandes, mejor en tiempo, para que el examen sea "los
     últimos N meses" y no "las últimas N barras".
6. **Remoto y tareas.**
   - ¿Creo ya el repositorio privado `Tiramihub/forja` en GitHub (así la CI corre allí)?
   - ¿Uso un `justfile` para los comandos o basta con `uv run`? **Propuesta:** solo
     `uv run`, sin herramientas extra.
7. **Licencia.** **Propuesta:** privado y sin licencia de código abierto por ahora.

## Respuestas aprobadas (2026-10-26)

Adrián aprobó el plan con **todas las propuestas** de las 7 preguntas:

1. La orden expone un puerto `orden`. Las salidas y el riesgo se conectan a él con
   `"entradas": {"orden": "<id_orden>"}`. Varias salidas por orden y exactamente un riesgo.
2. Puertos múltiples con `"nodo.puerto"`; `"nodo"` a secas da la salida por defecto.
3. Columnas `ask_open/ask_high/ask_low/ask_close` opcionales en el Parquet. El motor usa ask
   si existe, y si no, bid + spread.
4. Al N suma toda prueba de selección distinta. No suman las repeticiones exactas, ni las
   pruebas de robustez (sensibilidad, Monte Carlo, azar), ni la paridad; se registran
   igual.
5. El holdout se mide en tiempo de calendario y se congela al registrar el activo por
   primera vez.
6. Repositorio privado en GitHub, `Tiramihub/forja`, y la CI corre allí. Los comandos van
   solo con `uv run`.
7. Privado, sin licencia de código abierto.

## Cierre de la fase (2026-10-26)

Criterios de "Qué queda hecho al cerrar la fase", uno por uno:

| # | Criterio | Evidencia |
|---|---|---|
| 1 | Estructura de §3, `CLAUDE.md`, `docs/spec.md`, `docs/decisiones/` | Carpetas de §3 con su README de una línea; ADR 0001-0015 |
| 2 | `uv` con Python 3.14 y dependencias fijadas; `uv sync` en limpio; `@njit` compila | `pyproject.toml` con `==` y `uv.lock`; un clon nuevo con `uv sync --frozen` pasa todas las pruebas; `test_numba_humo` comprueba que hay firma nativa |
| 3 | CI con ruff, mypy estricto en `core/` y pytest, en verde en local y en GitHub | `.github/workflows/ci.yml` en `windows-latest`, verde en `Tiramihub/forja` (run 40308352642: 163 pruebas, cobertura del 96,52 %) |
| 4 | Esquema del grafo v1 con validación, hash canónico y migrador | `core/graph/`, `docs/grafo.md`, ADR-0013; fixtures G01-G11 con un único error cada uno; hash de lógica fijado en la prueba |
| 5 | Formato Parquet y ficha de símbolo, documentados y con ida y vuelta | `core/data/`, `docs/datos.md`, ADR-0014; `test_parquet_ida_vuelta`, `test_ficha` |
| 6 | Registro de pruebas con aperturas del holdout por activo, y manifiesto | `core/trials/`, `docs/registro.md`, ADR-0015; `test_registro_dedupe`, `test_holdout`, `test_manifiesto` |

Las 13 pruebas de §7 existen y pasan:
- `test_grafo_valido`;
- `test_grafo_invalido_*` (G00-G11);
- `test_hash_invariante` y `test_hash_familia`;
- `test_migrador`;
- `test_parquet_ida_vuelta`, `test_dataset_inmutable` y `test_ts_ns`;
- `test_ficha`;
- `test_registro_dedupe` y `test_holdout`;
- `test_manifiesto`;
- `test_numba_humo`.

**Revisión independiente de las reglas del grafo** (subagente, 40 casos ejecutados):
- **Corregido, con su prueba de regresión** en `tests/unit/test_grafo_revision.py`:
  - excepciones sin controlar (desbordamiento, recursión en G06, carga y migración);
  - ids con `\n` final;
  - cascadas por nombres de fuente y por aristas de entradas inválidas;
  - `optimizable` laxo;
  - claves JSON repetidas;
  - rejillas de un punto o con un paso que no se puede representar;
  - `riesgo.porcentaje` sin stop amparado por la excepción;
  - `""` frente a `null` en `excepcion_sin_stop`.
- **Abierto, para decidir con Adrián** (cambian el diseño del hash o del catálogo):
  - `hash_logica` cambia al renombrar ids de nodos o el `id` del grafo, al añadir
    `min`/`max` a un parámetro no optimizable o con un valor desviado 1e-10 de la rejilla;
  - si `riesgo_pct` puede ser optimizable y su tope del 100 %;
  - un hash de estructura (sin valores) para que el ajuste manual de un parámetro no
    optimizable sume a la N de su familia.

**Concreciones respecto al plan:**
- G00 para los errores de estructura;
- cabecera (símbolo, timeframe, filas) en el hash del dataset;
- tipo y periodo en la identidad de una prueba;
- rango plausible de `ts` (1971-2100) para detectar segundos o microsegundos;
- `requiere_stop` en el catálogo;
- `tzdata` como dependencia, porque Windows no trae base de husos horarios.

Están documentadas en `docs/` y en los ADR 0013-0015.
