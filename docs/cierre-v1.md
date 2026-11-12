# Cierre de Forja v1 (2026-11-11)

Las ocho fases de §15 están cerradas, cada una con su plan aprobado, su revisión de cierre y su
fusión en `main` con la batería en verde (ADR-0041). Este documento comprueba los criterios uno
a uno (§17, punto 2) y deja por escrito lo que queda fuera de v1 y por qué.

## Las baterías

| Batería | Qué cubre | Resultado |
|---|---|---|
| `uv run pytest` | Todo lo que corre sin red, sin MT5 y sin IA | 1328 en verde |
| `uv run pytest -m mt5` | Compilación con MetaEditor, golden de los nodos en MT5 y paridad real de las referencias | Todas en verde (113), salvo las 2 de la demo, que se lanzan a mano. El actualizador de MT5 (`liveupdate`) se arranca solo y bloquea el tester mientras dura: las de golden, modelos y paridad se pasaron de una en una, esperando a que acabara |
| `uv run pytest -m red` | Descargas de Dukascopy y Binance de verdad | 11 en verde |
| Web (`npm test`) | Vitest de la interfaz | 114 en verde |
| Lint y tipos | `ruff check`, `ruff format --check`, `mypy core` | Sin errores |

Las de IA (`-m ia`, llaman a Claude Code y Ollama de verdad) se probaron al cerrar la fase 6 y no se
repiten aquí: gastan cuota de la sesión de Claude Code. La prueba que reinicia un EA con
posiciones abiertas en la demo (`FORJA_PRUEBA_DEMO=1`) abre operaciones y pide mercado abierto: se
lanza a mano.

## Los criterios de §15

Todos marcados en `docs/spec.md` salvo uno, el MQL4. Lo que cada fase dejó escrito como parcial:

| Fase | Criterio | Estado |
|---|---|---|
| 3 | Generador MQL4 | Generado y con sus instantáneas, **sin compilar ni medir**: no hay MT4 en el PC |
| 5 | Guardian: hora de noticias | **Hecho en la fase 8**: calendario de MT5 y `guardian.pausa_noticias`, con paridad real (ref. 44) |
| 5 | Indicadores reconstruidos: Pattern Scalp | **Hecho en la fase 8**: `ia.pattern_scalp`, con golden y paridad real (ref. 45) |
| 5 | Market Cipher | Hecho como aproximación, con su nombre honesto |
| 7 | Paper trading en Oracle | Hecho en el PC (ADR-0052); Oracle, cuando exista la cuenta |
| 7 | Docker Compose | Escrito y comprobado sin Docker; **la imagen no se ha construido** (no hay Docker en el PC) |

## Lo que queda para después de v1

**Necesita a Adrián** (cuentas, instalaciones o licencias que Forja no acepta sola):

1. **MT4**, para compilar y medir el generador MQL4 (`uv run pytest -m mt5` lo recoge solo).
2. **Docker Desktop**, para construir la imagen (`uv run pytest -m docker`).
3. **La cuenta de Oracle** (capa Always Free), para el servidor del papel y los workers.
4. **Telegram**, si se quiere: las variables `FORJA_TELEGRAM_TOKEN` y `FORJA_TELEGRAM_CHAT`.

**Necesita un plan** (nodos nuevos; regla del proyecto: plan antes que código):

5. **Pattern Scalp**: el modelo bayesiano y de Markov con patrones por correlación; sus «velas
   del futuro» como proyección medida en el Quant Lab (ADR-0019), nunca como predicción.
6. **Calendario de noticias**: para la regla de la hora de noticias del Guardian y la de las
   prop firms (pregunta 6 del plan de la fase 6).

Los puntos 5 y 6 quedan hechos en la **fase 8** (`docs/plan-fase-8.md`, ADR-0053).

## Cómo arrancar

```
uv sync
uv run forja web            # la interfaz en http://127.0.0.1:8765
uv run forja papel <estrategia.json> --data BTCUSDT --validacion resultados/validacion-…
uv run forja vigilar <estrategia.json> --data XAUUSD --desde AAAA-MM-DD --validacion …
```

Resultados sobre datos pasados.
