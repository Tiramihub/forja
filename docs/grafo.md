# Grafo de estrategia v1

Código: `core/graph/`. Decisiones: ADR-0013. Una estrategia es un grafo dirigido sin
ciclos, guardado como JSON. Es la única fuente de verdad: lo edita el lienzo, lo ejecuta
el motor y lo traduce el generador MQL.

## Ejemplo (el grafo de §5 completado)

`tests/fixtures/grafos/valido_cruce_ema.json`:

```json
{
  "schema_version": "1.0",
  "id": "cruce-ema-sar",
  "nombre": "Cruce EMA + Parabolic SAR",
  "simbolo_por_defecto": "XAUUSD",
  "timeframe": "H1",
  "nodos": [
    {"id": "ema_rapida", "tipo": "indicador.ema", "entradas": {"serie": "precio.close"},
     "params": {"periodo": {"valor": 20, "min": 5, "max": 100, "paso": 1, "optimizable": true}}},
    {"id": "ema_lenta", "tipo": "indicador.ema", "entradas": {"serie": "precio.close"},
     "params": {"periodo": {"valor": 50, "min": 20, "max": 300, "paso": 5, "optimizable": true}}},
    {"id": "cruce", "tipo": "logica.cruza_arriba", "entradas": {"a": "ema_rapida", "b": "ema_lenta"}},
    {"id": "entrada", "tipo": "orden.mercado", "entradas": {"senal": "cruce"},
     "params": {"direccion": {"valor": "largo"}}},
    {"id": "stop", "tipo": "salida.stop_atr", "entradas": {"orden": "entrada"},
     "params": {"multiplo": {"valor": 2.0, "min": 0.5, "max": 5, "paso": 0.25, "optimizable": true}}},
    {"id": "riesgo", "tipo": "riesgo.porcentaje", "entradas": {"orden": "entrada"},
     "params": {"riesgo_pct": {"valor": 1.0}}}
  ]
}
```

## Campos

**Grafo:** `schema_version` ("1.0"), `id` (`^[a-z0-9][a-z0-9_-]{0,63}$`), `nombre`,
`simbolo_por_defecto`, `timeframe` (M1, M5, M15, M30, H1, H4, D1), `nodos` (al menos uno),
`excepcion_sin_stop` (justificación si no hay stop), `propietario` (ADR-0010) y `lienzo`.

**Lienzo (ADR-0039), opcional:** `grupos` (macro-nodos: `id`, `nombre`, `nodos`, `plegado` y
`posicion`) y `notas` (`id`, `texto` y `posicion`). Es solo vista: los nodos siguen todos en
`nodos`, y el motor y el generador no lo leen.

**Nodo:** `id` (`^[a-z][a-z0-9_]{0,40}$`), `tipo` (`categoria.nombre` del catálogo),
`entradas` (puerto → referencia), `params`, `nota` y `posicion` (del lienzo).

**Parámetros:**
- Numérico: `{"valor", "min", "max", "paso", "optimizable"}`.
- Opción: `{"valor": "largo"}`. Desde el grafo 1.1 (ADR-0024), también
  `{"valor": "largo", "optimizable": true, "candidatos": ["largo", "corto", "ambos"]}`: al
  menos dos candidatos, todos válidos, sin repetir y con el `valor` entre ellos.
- `direccion = "ambos"` (OCO) solo existe en `orden.stop` y `orden.limite`. En
  `orden.mercado` no es una opción del catálogo, así que G10 lo rechaza, como valor y como
  candidato. Si se colara, el motor lo ejecutaría como corto.
- Un optimizable necesita `min`, `max` y `paso`, y `valor` debe estar en la rejilla
  `min + k·paso`, con una tolerancia de 1e-9 pasos.
- `true` no es un número, y NaN e infinito no se admiten.

## Referencias

- `"ema_rapida"`: la salida por defecto del nodo, que es la primera que declara el catálogo.
- `"bollinger.superior"`: un puerto concreto.
- Fuentes de sistema, que no son nodos del grafo:
  - `precio.close|open|high|low|tipico|mediano` (PRECIO; `"precio"` a secas es el cierre);
  - `tiempo.hora|dia_semana` (ENTERO);
  - `mercado.spread|volumen_ticks` (SERIE).

  Ningún nodo puede llamarse `precio`, `tiempo` ni `mercado`.
- **Órdenes.** La orden expone el puerto `orden` (tipo ORDEN). Cada salida y el riesgo lo
  reciben: `"entradas": {"orden": "entrada"}`. Una orden puede tener varias salidas y
  exactamente un riesgo.

## Tipos de puerto y compatibilidad (G05)

SERIE, SENAL, EVENTO, PRECIO, TAMANO, ENTERO y ORDEN.

- Igual con igual.
- SENAL ↔ EVENTO, en los dos sentidos.
- **PRECIO es un subtipo de SERIE.**
  - Una entrada SERIE admite una salida SERIE o PRECIO: una EMA del cierre vale.
  - Una entrada PRECIO solo admite PRECIO. Un oscilador (RSI...) nunca puede alimentar un
    precio de stop.
- El resto, exacto. Por ejemplo, ENTERO no entra en SERIE.

## Reglas de validación

`validar_datos(dict)` devuelve la lista de errores (código, id del nodo y mensaje en
español). `cargar(dict | texto)` migra, valida y lanza `GrafoInvalido` con todos ellos.

| Código | Regla |
|---|---|
| G00 | Estructura inválida: el esquema Pydantic, el JSON roto o una versión sin migración. Se juntan en un único error. |
| G01 | Ids únicos, con formato válido (el patrón entero: un `
` final no pasa) y distintos de los nombres de fuente. Un nombre de fuente siempre resuelve a la fuente. |
| G02 | `tipo` existe en el catálogo y no es una fuente de sistema. |
| G03 | Cada entrada del tipo está conectada y no hay entradas desconocidas. |
| G04 | Cada referencia apunta a un nodo (o fuente) y a un puerto existentes. |
| G05 | Tipos de puerto compatibles (sección anterior). |
| G06 | Sin ciclos; el mensaje da el recorrido (`a -> b -> a`). |
| G07 | Sin nodos sueltos: todo nodo llega a una orden o a una salida visual. Una salida o un riesgo enganchados a una orden cuentan como destino. |
| G08 | Cada orden tiene exactamente un nodo de riesgo. |
| G09 | Cada orden tiene al menos un stop (`es_stop` en el catálogo), o el grafo tiene `excepcion_sin_stop` no vacío. Un riesgo con `requiere_stop` (como `riesgo.porcentaje`, que calcula el tamaño desde la distancia al stop) exige stop aunque haya excepción. |
| G10 | Parámetros: conocidos, del tipo correcto, enteros si el catálogo lo pide, dentro del rango del catálogo (valor, min y max) y coherentes consigo mismos. Un parámetro sin valor por defecto es obligatorio. Los números van dentro de ±1e12. Un optimizable necesita al menos dos puntos en su rejilla y un paso que se pueda representar con exactitud (como mucho 2^52 · 1e-9 pasos). |
| G11 | Ningún nodo que repinta. El catálogo obliga a declarar su variante confirmada, y el error la nombra. |
| G17 | **(ADR-0070)** `salida.stop_nivel`, `salida.objetivo_nivel` y `guardian.rr_minimo` solo cuelgan de un `orden.mercado`; cada nivel lleva la entrada que pide la dirección de su orden (`nivel_largo` para los largos, `nivel_corto` para los cortos); `guardian.rr_minimo` exige un stop y un objetivo en la misma orden. |

**Evitar errores en cadena:**
- Un nodo de tipo desconocido no genera además errores de puertos.
- Un id duplicado solo da G01.
- Las entradas desconocidas (G03) o mal referenciadas (G04) no crean aristas: no generan ciclos ni nodos sueltos falsos.
- `validar_datos` y `cargar` nunca lanzan otra cosa que `GrafoInvalido`. Las causas de G00 son: JSON roto, no UTF-8, demasiado anidado, con claves repetidas o que no es un objeto, y una migración que falla.
- Los errores salen ordenados por código y, dentro del mismo código, por posición del nodo.

## Catálogo

`TipoNodo` tiene estos campos: `tipo`, `categoria`, `entradas` (todas obligatorias),
`salidas` (la primera es la de por defecto), `params` (`EspecParam`: int, float u opción,
con rango, opciones y valor por defecto), `repinta`, `variante_confirmada`, `es_stop`, `requiere_stop` y
`descripcion`.

En la Fase 0 solo están:
- las fuentes `precio`, `tiempo` y `mercado`;
- los nodos `indicador.ema`, `logica.cruza_arriba`, `orden.mercado`, `salida.stop_atr` y
  `riesgo.porcentaje`.

Las fórmulas llegan en la fase 1.

### Stop y objetivo en un precio (fase 22, ADR-0070)

- **`salida.stop_nivel` y `salida.objetivo_nivel`:** el stop o el objetivo en el precio que da un puerto
  PRECIO del grafo (ADR-0013: nunca un oscilador), leído al cierre de la barra de la señal y fijo
  durante la operación. Solo con `orden.mercado`.
  - Si al llenar queda del lado equivocado (un largo con el stop en la entrada o por encima; un
    objetivo en la entrada o detrás), la orden no entra: descarte `nivel_del_lado_equivocado`.
  - Sin valor (el calentamiento): descarte `orden_sin_nivel`, como hasta ahora.
  - El nivel mínimo de stops del bróker se aplica como en los demás stops.
- **`guardian.rr_minimo`** (`minimo`): no entra si la distancia al objetivo es menor que `minimo` veces la
  distancia al stop, con el precio real de llenado y el stop ya ajustado. Descarte
  `beneficio_riesgo_minimo`. Es un nodo aparte, no un parámetro de la orden, para no cambiar el hash
  de ningún grafo.
- **`nivel.dia.medio`:** (máximo + mínimo) / 2 del día, PRECIO. El EA solo lo calcula si alguien lo
  lee.

## Hashes

Se calculan sobre el grafo que devuelve `cargar()`, ya normalizado:
- los parámetros con valor por defecto se escriben explícitos;
- `"nodo"` se convierte en `"nodo.puerto"`.

`excepcion_sin_stop` vacía o con solo espacios se normaliza a `null`.

**JSON canónico.** Claves ordenadas, sin espacios, UTF-8 y números con `repr` de Python.
Un float entero se escribe como entero (`2.0` → `2`). Los nodos se ordenan por id.

| Hash | Qué excluye | Uso |
|---|---|---|
| `hash_logica` | `schema_version`, `nombre`, `propietario`, `nota`, `posicion`, `lienzo` | Registro de pruebas |
| `hash_completo` | nada (`lienzo` solo si existe: sin él, el hash de siempre) | Versionar |
| `hash_familia` | lo mismo que `hash_logica`, más el `id`, el `simbolo_por_defecto`, la justificación sin stop y el `valor` de todos los parámetros, fijos u optimizables (los rangos y los candidatos se quedan; ADR-0027) | PBO (ADR-0007) y N del Deflated Sharpe |

El `hash_logica` del ejemplo está fijado en `tests/unit/test_grafo.py`. Si cambia, cambió
la forma canónica, y los hashes del registro de pruebas dejan de ser comparables.

## Migraciones

`MIGRACIONES` asocia una versión de origen con la función que lleva el JSON a la versión
siguiente. En la v1 está vacío. `cargar()` aplica las migraciones en cadena hasta
`VERSION_ACTUAL`, sin mutar la entrada. Falla con G00 en tres casos: si falta una
migración, si la versión es futura o si una migración no avanza.
