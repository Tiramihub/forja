# ADR-0064: la comisión por lote se expresa en la divisa de la cuenta

**Fecha:** 2026-11-17. **Estado:** propuesta (pendiente de que Adrián la apruebe).

**Contexto.**
- El motor (`core/engine/nucleo.py`, `coste_operacion`) cobraba `comision * lotes` (modo
  `por_lote_ida_vuelta`) tal cual en la **divisa de beneficio** del símbolo, y luego convertía el
  neto entero a la divisa de la cuenta con la serie de conversión.
- Las fichas ponen `comision: 6.0` pensando en dólares por lote (nota 76 y 86 del vault). En un
  par que gana en dólares es correcto; en USDJPY se cobraban 6 yenes por lote (unos 0,04 USD) en
  vez de unos 6 USD. Lo mismo, en menor grado, para los pares que ganan en GBP, CHF, CAD, AUD o NZD.
- Se encontró al calcular los números de la fase 17 (`docs/plan-fase-16.md`, «Hallazgo al calcular
  los números»). Un coste de menos solo podía hacer que algo pareciera mejor; ningún rechazo
  anterior cambia por eso.

**Decisión.**
- La comisión del modo `por_lote_ida_vuelta` está **en la divisa de la cuenta** (USD), no en la de
  beneficio. El motor la convierte a la divisa de beneficio dividiendo por la conversión de la
  barra de salida (`com = comision * lotes / conv[k]`) antes de restarla del bruto. Como el neto
  se multiplica después por esa misma `conv[k]`, el cargo en cuenta es exactamente
  `comision * lotes`. La columna `comision` de la tabla de operaciones sigue en divisa de beneficio,
  como `bruto` y `swap`.
- El modo `pct_nominal_ida_vuelta` **no cambia**: el porcentaje se aplica al nominal
  `p_ent * contrato * lotes`, que ya está en divisa de beneficio, y se convierte con el neto.
- Con la cuenta en la divisa de beneficio (`conv = 1`) nada cambia.

**Alternativa descartada: un campo de divisa explícito en la ficha** (`comision_divisa`).
Habría permitido fichas con comisión en la divisa del bróker, pero obliga a migrar las miles de
fichas existentes, añade un estado que se puede olvidar (una ficha con `comision_divisa` mal puesto
repetiría el mismo fallo en silencio) y las comisiones de los brókers de CFD y de las empresas de
fondeo se publican en la divisa de la cuenta. Si algún día hace falta otra divisa, se añade
entonces con su propio ADR.

**Consecuencias.**
- **Cambia el modelo de costes.** La huella de identidad (`hash_costes`) parte del texto de la
  comisión que arma `costes_de` (`core/flujos/backtest.py`). Para que distinga los resultados con
  la comisión antigua y con la corregida, en el modo por lote y solo cuando la divisa de beneficio
  no es USD el texto pasa a `"por_lote_ida_vuelta 6.0 USD"`. Así los pares que ganan en USD (EURUSD,
  XAUUSD, índices de EE. UU.), cuyo resultado no cambia, conservan su huella; los pares que sí
  cambian tienen otra. Los manifiestos y filas del registro antiguos no se reescriben. Las filas
  de binarias de un par no-USD reciben también la huella nueva aunque su resultado no cambie (se
  miden sin comisión): es solo un identificador de costes.
- **Resultados antiguos afectados:** solo los backtests, validaciones y campañas en **spot con
  `por_lote_ida_vuelta` en pares cuya divisa de beneficio no es la de la cuenta** (USDJPY, EURJPY,
  GBPJPY, EURGBP, USDCHF, USDCAD, etc.: los que no ganan en USD). Los pares y activos
  que ganan en USD (EURUSD, XAUUSD, índices de EE. UU.) salen igual. Las **binarias no cambian**:
  se miden sin comisión. La comisión de los vistazos de coste frente al movimiento
  (`core/campana/medir.py`, `core/flujos/quantlab.py`) usaba el mismo supuesto y se corrige igual.
- **Golden y paridad:** ver el apartado siguiente. La paridad con MT5 usa fichas sin comisión
  (`core/mql/paridad.py`), así que no puede cambiar; el EA generado no cobra comisión propia, la
  cobra el bróker.
- §«Comisión y swap» de `docs/spec.md` marca el cambio.

## Comprobación de golden y paridad

Batería completa (`uv run pytest -q`): 1751 pasan, 7 se saltan, ninguna falla; `ruff` y
`mypy core` en verde. **Ninguna golden cambió** y no hizo falta actualizar ninguna: las golden y
los oráculos usan fichas sin comisión o en pares que ganan en USD, donde `conv = 1` y el resultado
es idéntico bit a bit. La paridad con MT5 usa fichas sin comisión (`core/mql/paridad.py`) y no se
toca; el EA no cobra comisión propia. Los 7 saltos son pruebas que necesitan datos que no están en
este equipo (oráculo de la nota 86 con XAUUSD y EURUSD, perf de optimización, AUDNZD del contrato
v3): no se ejecutaron y no tocan la comisión. Pruebas nuevas en `tests/unit/test_motor.py`
(USDJPY, EURUSD, EURGBP, porcentaje y huella), que fallaban antes del cambio (0,039 y 7,5 en vez
de 6 USD).
