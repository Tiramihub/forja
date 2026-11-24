# ADR-0068: papel hacia delante de una cartera spot (cripto), con veredicto en las semanas 52 y 104

**Fecha:** 2026-11-24. **Estado:** aceptada (Adrián la aprobó el 2026-11-24 con `docs/plan-papel-cripto.md`, opción A: solo
hacia delante).

**Contexto.**
- La fase 20 cerró en el paso 0: el histórico del cripto no tiene potencia para confirmar una
  tendencia (27 % con un Sharpe de 1,0).
- Forja ya sigue hacia delante las binarias (ADR-0057), pero no tiene nada para una cartera spot.
- Adrián pidió el 2026-11-24 el papel de cripto hacia delante.

**Decisión.**
- Forja añade un **papel de cartera spot hacia delante** (`forja papel-cartera`):
  - la regla es un grafo con su hash;
  - el tamaño, por volatilidad con un tope de nominal;
  - los datos, públicos y solo con velas cerradas;
  - cada lunes, una actualización que va al registro.
- **El veredicto** es el alfa de la regresión de los rendimientos semanales netos sobre los de
  comprar y mantener con el mismo riesgo, con errores de Newey-West, y solo mira dos veces: p < 0,01
  a las 52 semanas y p < 0,04 a las 104. Ninguna otra mirada cuenta. (Cambio de Adrián tras la
  calibración: la rotación se pasaba a 0,05 en la semana 52; queda como descriptiva.)
- **Los costes son mínimos que nunca bajan.** La variante con ejecución un día tarde se informa siempre
  al lado (ADR-0066).
- **Calendario:** la ficha de cripto de Forja (día UTC, sin fin de semana en el remuestreo). Se aparta
  de ADR-0067 porque FXIFY Crypto opera en DXtrade, sin asesor de MT5.
- Un veredicto positivo es «ventaja verificada» en el sentido de ADR-0066. Hasta entonces no se compra
  ningún reto.

**Consecuencias.**
- §15 añade una línea de seguimiento fuera de las fases. La tarea de los lunes actualiza el papel.
- Opción A: el tramo de confirmación de BTC y ETH (2022 a 2024-12) sigue sin usar.
