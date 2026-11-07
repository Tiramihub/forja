# ADR-0038: el Supertrend de Forja tiene memoria finita

**Fecha:** 2026-11-07. **Estado:** aceptada (pregunta 7 del plan de la Fase 4: nodo nuevo con su
golden, su lookahead y su plantilla MQL). Adrián la revisa al leer el cierre de la fase.

**Contexto.**
- MT5 no trae Supertrend: el EA lo tiene que calcular con las barras que pide, no con un
  indicador nativo.
- El Supertrend de siempre es recursivo y su memoria no tiene fin. Cada banda solo se estrecha
  hasta que el cierre la cruza, así que el valor de hoy puede depender de barras muy viejas. El
  motor lo calcula desde el principio del histórico; un EA, desde donde empiecen sus barras. Los
  dos pueden dar valores distintos sin que ninguno esté mal.
- Ya pasó con el SAR, el otro indicador con estado (ADR-0029).

**Decisión.**
- `indicador.supertrend`: bandas en el precio mediano ± multiplicador × ATR de MT5 (media simple
  del rango verdadero, el de `iATR`), con la recursión de siempre. La tendencia arranca alcista.
- **El valor de la barra t sale de recorrer las últimas `max(50, 10 × periodo)` barras hasta t**
  (`ventana_supertrend` en `core/indicators/tendencia.py`). La plantilla MQL hace la misma
  cuenta, con el ATR de `iATR` y la profundidad ampliada en esa ventana.
- Salidas: `linea` (precio) y `alcista` (señal). El periodo va de 1 a 200, para que la ventana
  no pase de 2.000 barras.
- Su golden es el del tester (`tests/paridad/familias/supertrend.json`), como el SAR. La
  estrategia de referencia 7 lo usa, para que la paridad real lo cubra.

**Consecuencias.**
- No coincide exactamente con el Supertrend de TradingView, que usa el ATR de Wilder y memoria
  infinita. Donde la ventana pierde el estado viejo pueden diferir unas pocas barras. El nombre
  del nodo lo dice: es el Supertrend de Forja.
- La tendencia es exactamente la misma empiece donde empiece el histórico. La línea, salvo el
  redondeo de la suma móvil del ATR, igual que en MT5.
- Cuesta `ventana` operaciones por barra en el motor y en el EA (en el EA, solo en las barras que
  leen los nodos de después).
- No cambia ningún resultado anterior: es un nodo nuevo. `MOTOR_VERSION` no sube.
