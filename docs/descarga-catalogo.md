# Manual de la descarga masiva del catálogo (para la sesión de Haiku)

Objetivo: descargar en **M1** los 518 mercados de `core/data/descargar/catalogo_mercados.json`
al almacén (`data_store/`), en orden de prioridad. Sigue este manual al pie de la letra. **Ante
cualquier cosa que no esté aquí, para y pregunta a Adrián.** No inventes soluciones.

Contexto: ADR-0023, `docs/datos.md` (sección «Fase 2: descarga del catálogo amplio»).

## Reglas que no se rompen

1. Todo se baja completo: **sin `--desde` ni `--hasta`**. El primer dataset de un activo fija su
   holdout para siempre (ADR-0003); un trozo suelto lo fijaría mal. Si el comando te rechaza
   un rango parcial, no uses `--rango-parcial`: pregunta.
2. Nunca escribas en `D:\Cerebro` (ADR-0008). Nunca toques `core/`, `tests/` ni la caché a
   mano. Solo ejecutas comandos y anotas.
3. No cambies el catálogo, los divisores ni los umbrales de alerta.
4. Con una alerta, un error o poco disco: **paras y preguntas** (ver «Cuándo parar»).
5. No cambies de `--backend`: el valor por defecto (`jetta`) es el que funciona.

## 0. Antes de empezar (una vez)

```bash
cd D:/forja
git pull
uv sync
uv run pytest
```

Todo debe pasar (las pruebas `red` se omiten solas). Si algo falla, para.

Comprueba el disco (necesitas unos 80 GB para los datasets y otros tantos para la caché; hay
1,5 TB libres en D:):

```bash
uv run python -c "import shutil; print(shutil.disk_usage('D:/').free/1e9, 'GB libres')"
```

## 1. Ver qué falta

```bash
uv run forja datos descargar --todos --prioridad 1 --simulacro
```

Lista los mercados por descargar (los que ya tienen un dataset «Descargado» se saltan solos).
Cambia `--prioridad` a 2 y 3 para ver el resto. El orden de trabajo es **1, 2, 3, y dentro de
cada prioridad el orden de la lista**.

## 2. Descargar

### Prioridad 1 (los 7 del almacén) y prioridad 2 (hasta 44)

```bash
uv run forja datos descargar --todos --prioridad 2
```

### Prioridad 3 (el resto)

```bash
uv run forja datos descargar --todos --prioridad 3
```

Un mercado concreto (para repetir uno que falló, o probar):

```bash
uv run forja datos descargar --fuente dukascopy --simbolo EURUSD
uv run forja datos descargar --fuente binance --simbolo BTCUSDT
```

Opciones útiles: `--hilos 4` (por defecto), `--intervalo 0.1` (segundos entre peticiones),
`--minimo-disco-gb 20`. Si Dukascopy responde mucho con 429, **no bajes el intervalo**: sube
`--intervalo` a 0.3 y `--hilos` a 2.

Cada mercado imprime, al terminar: el dataset, las barras, el rango, los segundos y un resumen
de calidad. Lleva mucho tiempo (decenas de horas en total): déjalo correr en segundo plano
(`run_in_background`) y revisa solo cuando termine o falle. No hagas sondeos.

## 3. Cómo reanudar

Es seguro **volver a lanzar el mismo comando** tras cualquier parada, corte, reinicio o error:

- los mercados ya guardados se saltan solos (`--todos`);
- dentro de un mercado, todo lo ya bajado está en `data_store/descargas/` y no se vuelve a
  pedir (los días sin datos también quedan anotados);
- un fichero a medias nunca queda en la caché (escritura atómica).

No borres `data_store/descargas/` mientras estés trabajando. Para liberar disco al final de
una prioridad, pregunta antes.

## 4. Qué anotar por mercado

El programa ya añade una línea por mercado a `data_store/descargas/registro.jsonl` (símbolo,
dataset, filas, rango, segundos, alertas y resumen de calidad). Tú **no lo edites**.

Al terminar cada prioridad, escribe en `docs/descarga-resultado.md` (créalo si no existe) una
tabla con una fila por mercado, copiada del registro:

| Símbolo | Dataset | Barras | Desde | Hasta | Cobertura % | Días sin datos | Días por ticks | Huecos largos | Alertas |
|---|---|---|---|---|---|---|---|---|---|

Y debajo, tres líneas: mercados guardados, mercados parados y por qué, GB usados. Haz commit
de ese fichero (mensaje en español, `git -c user.name="Adrian Hidalgo" -c
user.email="adrian.hidalgo5400@gmail.com"`, terminando con la línea `Co-Authored-By` que te
den). **Nunca hagas commit de `data_store/`** (está en `.gitignore`).

## 5. Cuándo parar y preguntar

El programa devuelve un código de salida; **cualquier valor distinto de 0 es una parada**:

| Código | Qué pasó | Qué haces |
|---|---|---|
| 2 | Argumentos o símbolo mal | Revisa el comando; si no es evidente, pregunta |
| 3 | **Alerta de calidad** (OHLC incoherente, precios cero, saltos anómalos > 2 %, > 1 % de barras sin ask, precio que varía > 1000 veces, cierres ≤ 0) | Para. Copia las líneas `ALERTA` y el resumen y pregunta. No sigas con el siguiente mercado |
| 5 | Uno o más mercados sin datos en la fuente | Ver sección 6; no es una parada de calidad |
| 4 | Fallo de descarga, **falta de disco** o **divisor distinto** (`EscalaInconsistente`) | Para. Copia el error y pregunta |

Además, para y pregunta siempre que:

- **Falte disco:** menos de 100 GB libres en D: (el programa para por sí solo a 20 GB).
- **Discrepancia:** un mercado devuelve muchas menos barras de lo esperado (por ejemplo,
  cobertura < 50 % o más de 30 % de días sin datos en un mercado con historia larga).
- **Errores repetidos:** el mismo mercado falla dos veces seguidas tras reanudar.
- **Dukascopy no responde** (todo son errores 429/503/timeouts durante más de 30 minutos).
- **Algo raro en los precios** que veas al leer el resumen, aunque no haya alerta.
- Ocurra **cualquier cosa que no esté en este manual**.

Un dato que ayuda a preguntar bien: el mercado, el comando exacto, el código de salida y las
últimas 20 líneas de salida.

## 6. Lo que no cubre Dukascopy

Si un mercado no tiene datos en la fuente, el programa lo avisa con `SIN DATOS`, **sigue con
el siguiente** y al final sale con código 5 listando esos mercados. **No lo arregles**: anótalo en `docs/descarga-resultado.md` como «sin datos en
Dukascopy». Esos mercados se cubrirán después con yfinance en D1 (ADR-0023), en una tarea
aparte con su propia instrucción. Por ahora, no descargues nada de yfinance.

## 7. Cuando termines una prioridad

1. `uv run forja datos listar` y comprueba que aparecen los mercados nuevos.
2. `uv run python -c "from core.data.almacen import Almacen; a=Almacen('data_store'); print(sum(a.verificar(m.dataset_id) for m in a.listar()), len(a.listar()))"`
   — los dos números deben ser iguales.
3. Actualiza `docs/descarga-resultado.md`, haz el commit, y **avisa a Adrián** con el
   resumen antes de empezar la prioridad siguiente.
