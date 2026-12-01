# Forja: plataforma de bots de trading

La especificación completa está en `docs/spec.md`. Léela antes de cualquier tarea. Las
decisiones que la cambian están en `docs/decisiones/` (una por fichero, numeradas).
La referencia de producto es StratOS en su plan Power AI: `docs/contraste-stratos.md` y
las capturas de `docs/referencia/stratos/` (ADR-0016 a ADR-0023).

Empieza cada respuesta con "Adrián:" (canario de contexto del usuario).

## Reglas que nunca se rompen

- Sin lookahead: señal al cierre de t, ejecución en la apertura de t+1.
- El holdout final no se usa salvo en el examen final, y cada uso se registra por
  estrategia **y por activo**.
- Toda prueba (backtest, combinación, variante) se anota en el registro de pruebas.
- Determinismo: semilla registrada; misma entrada, mismo resultado.
- Costos activos por defecto.
- Una sola fuente de verdad: el grafo JSON. Nunca lógica duplicada a mano.
- El generador MQL es determinista y no usa IA.
- `core/` no depende de la API ni de la web.
- Toda estrategia de un solo lado pasa el control de beta (ADR-0005), que veta el veredicto de
  dinero propio; en el de fondeo se publica y lo sustituyen los criterios de ADR-0073. El uso se
  declara en el registro previo, antes de medir.
- Forja busca las mejores ventajas (ADR-0042): nada presenta un resultado pasado como garantía,
  con una sola nota discreta («Resultados sobre datos pasados»), sin repetirla en cada mensaje.

## Forma de trabajar

- Una fase a la vez, según `docs/spec.md` §15.
- Primero el plan (`docs/plan-fase-N.md`, que revisa Adrián), luego las pruebas, luego el
  código.
- Commits pequeños con mensaje en español.
- Todo en local (ADR-0041): se fusiona en `main` con la batería local en verde; GitHub es solo
  una copia privada, sin PRs ni CI de pago.
- Cada indicador nuevo llega con su prueba golden.
- Cada nodo nuevo llega con su prueba de lookahead y su plantilla MQL.
- Si algo de la especificación no se puede cumplir, se detiene y se pregunta.
- Si una decisión cambia la especificación: nuevo ADR en `docs/decisiones/` y se actualiza
  `docs/spec.md` marcando el cambio.

## Entorno

- Windows 11, Python 3.14 en un entorno `uv` (ADR-0002). MetaTrader 5 instalado en
  `C:\Program Files\MetaTrader 5`.
- Datos de partida: el histórico de Dukascopy del vault, en `D:\Cerebro\Claude\backtest\`
  (`data_m15`, `data_m15_otros`, `data_idx`, con bid y ask). Solo se lee; nunca se escribe
  ahí (ADR-0008).
- Referencias de motor ya probadas en el vault (ADR-0011): `Claude/backtest/nota86/techain.py`
  y `pruebas.py` (rama `claude/techain-trading-bots-97a7b8`) y `Claude/backtest/nota76/motor.py`
  (rama `claude/hobbiecode-channel-content-ef6fc1`). Se usan como referencia y como
  oráculo de pruebas, no se copian sin pruebas.

## Comandos

- Entorno: `uv sync`
- Pruebas: `uv run pytest`
- Lint y tipos: `uv run ruff check . && uv run mypy core`
- Backtest (desde la fase 1): `uv run forja backtest <estrategia.json> --data <SIMBOLO> --tf <TF>`
