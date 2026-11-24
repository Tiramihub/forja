# Papel cripto: congelado (registro previo)

- **Carpeta:** `data_store/resultados/papel-cartera-bd8524f4720fd2fb/` (fuera de git; el estado y las
  barras viven ahí).
- **Congelado:** 2026-11-24 15:07 UTC, con el código de `cbc1c9b` (`forja papel-cartera nuevo`).
- **Primer lunes medido:** 2026-11-30. Las barras anteriores (calentamiento) solo sirven para la
  señal y el tamaño.
- **Regla:** K1, momento de 20 barras D1 con revisión los viernes y entrada el lunes. Huella de la
  lógica `2b43934b99016ef6…`; los grafos de las diez monedas están en la carpeta.
- **Universo:** BTC, ETH, SOL, XRP, BNB, ADA, DOGE, LTC, LINK y AVAX (USDT).
- **Riesgo y costes:** 5 % de volatilidad anual, tope de nominal bruto de 1,0, diferencial del 0,1 % y
  del 0,3 %, swap del 20 % anual (mínimos que nunca bajan).
- **Veredicto:** alfa frente a comprar y mantener con el mismo riesgo (Newey-West, 4 retardos), a una
  cola. Verificada si p < 0,01 en la semana 52 (2027-11-29) o si p < 0,04 en la 104 (2028-11-27).
  Ninguna otra mirada cuenta.
- **Cada lunes:** `uv run forja papel-cartera` (tarea programada), que va al registro.

Resultados sobre datos pasados.
