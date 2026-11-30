# Catálogo único de estrategias

**Todas las estrategias que Forja ha revisado, medido o recogido, en una sola base:**
`estrategias.sqlite`, con su copia en `estrategias.csv` (se abre en Excel). A día de 2026-11-30 tiene
**18550 estrategias, 1984 de ellas medidas.** 14846 vienen de la recogida de Antigravity, sin revisar.

- **Las campañas de las fases 9 a 12** están en el almacén (fuera de git):
  `uv run python docs/catalogo/exportar_campanas.py` las copia a `campanas-9-12.jsonl` antes de
  reconstruir.
- **Lo que recogió Antigravity** está en el cerebro (`D:/Cerebro/Antigravity`), que solo se lee:
  `uv run python -I docs/catalogo/exportar_antigravity.py` copia sus metadatos, sin código, a
  `antigravity.jsonl.gz`. Quita las que son copia exacta (mismo sha256) de un fichero de nuestros
  inventarios. Sus dos carteras propias entran con sus cifras, «sin verificar en Forja».
- **Se reconstruye, no se edita a mano:** `uv run python docs/catalogo/construir.py` lee las
  colecciones del repo y vuelve a escribir la base.
- **Cada estrategia nueva que se revise** entra en su colección (una ficha, un grafo, una fila de la
  tabla de la fase 21 o la lista `SUELTAS` del script) y se reconstruye la base en el mismo commit.
- **No sustituye a nada:**
  - la lógica sigue en el grafo o en la ficha de cada estrategia, la única fuente de verdad;
  - las medidas, con sus métricas, siguen en el registro de pruebas (`data_store/forja.sqlite`).

  Esta base dice qué se ha visto, de dónde salió, si se puede montar, si se midió, qué dio y dónde
  está el detalle.

## Lo que hay

| Colección | Fase | Estrategias | Medidas |
|---|---|---|---|
| antigravity: repos abiertos | Antigravity 2026-11-29 | 14841 | 0 |
| bots de código abierto | catálogo 2026-11-29 | 1463 | 0 |
| antigravity: carteras propias (cifras sin verificar en Forja) | Antigravity 2026-11-24 | 5 | 0 |
| campaña spot v3 (horizontes de 1, 3 y 6 barras) | 12 | 527 | 527 |
| radiografía spot (patrones v1) | 9 | 450 | 450 |
| campaña spot H1 (reglas de evento) | 17 | 416 | 416 |
| radiografía spot sobre el precio medio (patrones v2) | 10 | 367 | 367 |
| banco de reglas públicas (EA de GitHub) | 15 | 227 | 24 |
| binarias confirmadas de las fases 10-15 (rescate) | 19 | 73 | 73 |
| campaña binaria | 10 | 51 | 51 |
| campaña binaria v3 (sin barras anómalas) | 11 | 30 | 30 |
| hipótesis de fondeo y Code Base | 13-14 | 26 | 26 |
| ideas de Codex | 19 (inventario) | 21 | 0 |
| bots comunitarios (piloto freqtrade) | 21 | 20 | 0 |
| estudios académicos | 21 | 10 | 7 |
| QuantConnect Strategy Library | 21 | 8 | 0 |
| hipótesis spot D1 | 18 | 7 | 7 |
| YouTube (Jack's Backtesting) | 21-22 | 2 | 1 |
| YouTube (Jack's Backtesting) | 22 | 2 | 2 |
| binarias propias | 10-19 | 2 | 2 |
| cartera cripto | 20 | 1 | 0 |
| cartera cripto | 20 (papel) | 1 | 1 |

## Las columnas

| Columna | Qué es |
|---|---|
| `id` | Identificador estable: la colección y su clave de origen |
| `coleccion`, `fase` | De dónde viene y en qué fase se vio |
| `nombre`, `origen`, `url`, `fecha_publicacion`, `licencia` | La estrategia y su fuente |
| `activo`, `temporalidad`, `lado`, `tipo` | Dónde y cómo opera (spot, binaria, cartera, señal…) |
| `montable`, `motivo` | Si Forja la puede montar con sus nodos, y por qué no |
| `estado` | Sin medir, no medida, medida, en papel o en seguimiento |
| `resultado`, `veredicto` | Lo que dio, en una frase, y la conclusión |
| `duplicada` | En los bots abiertos: copia de otra por contenido o por nombre |
| `ruta`, `hash_logica` | Dónde está el detalle en el repo, y el hash del grafo si lo hay |

## Consultas útiles

```sql
-- Lo medido, con su veredicto
SELECT nombre, activo, temporalidad, resultado, veredicto FROM estrategias
WHERE estado LIKE 'medida%' ORDER BY fase;

-- Lo que falta por revisar (los bots abiertos sin duplicar)
SELECT nombre, origen, temporalidad, url FROM estrategias
WHERE coleccion = 'bots de código abierto' AND duplicada IS NULL;
```

Para verla sin programar, [DB Browser for SQLite](https://sqlitebrowser.org/) o el CSV en Excel.

Resultados sobre datos pasados.
