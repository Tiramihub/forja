# Rango asiático en el oro

**Registrada:** 2026-11-13, antes de medir.

**Idea y fuente:** el oro se mueve poco en la sesión asiática y mucho en la apertura de Londres; la
ruptura del rango asiático en esa apertura es una regla muy extendida entre operadores de oro y de
divisas («London breakout»). Sin una fuente académica de referencia: es la más débil de las cinco
en ese sentido.

**Regla (M15, hora del servidor):**
- **Rango:** máximo y mínimo de 2:00 a 9:00 (0:00-7:00 de Londres) con `nivel.rango_sesion`.
- **Entrada:** órdenes stop en los dos extremos a la vez (OCO), de 9:00 a 13:00. Una posición como
  mucho; se cancelan al final del día.
- **Stop:** 1,5 ATR(14) del M15 desde la entrada.
- **Salida:** al final del día del bróker (o en el stop).

**Optimizable (margen fijado ahora):** el final del rango, de 8:00 a 10:00 (cada hora); el múltiplo
del stop, de 1 a 2 en pasos de 0,25.

**Activos:** XAUUSD.
