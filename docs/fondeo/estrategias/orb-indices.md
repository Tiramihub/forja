# ORB en índices (ruptura del rango de apertura)

**Registrada:** 2026-11-13, antes de medir.

**Idea y fuente:** los primeros minutos de la sesión de contado marcan un rango; romperlo tiende a
continuar en el día. Estudiada en futuros de índices desde los años 90 (Toby Crabel, *Day Trading
with Short Term Price Patterns and Opening Range Breakout*, 1990) y en muchas replicaciones
posteriores con ventanas de 5 a 60 minutos.

**Regla (M5, hora del servidor):**
- **Rango:** máximo y mínimo de la franja de apertura (`nivel.rango_sesion`): de 16:30 a 17:00 en
  los índices de EE. UU. (9:30-10:00 de Nueva York); de 10:00 a 10:30 en los europeos (9:00-9:30
  de Madrid).
- **Entrada:** órdenes stop en los dos extremos a la vez (OCO: la que salta cancela la otra), desde
  el cierre de la franja hasta el cierre de contado (23:00 en EE. UU.; 18:30 en Europa). Una
  posición como mucho; las órdenes se cancelan al final del día.
- **Stop:** 2 ATR(14) del M5 desde la entrada.
- **Salida:** al final del día del bróker (o en el stop).

**Optimizable (margen fijado ahora):** el final de la franja, de 15 a 60 minutos tras la apertura
(15, 30, 45 o 60); el múltiplo del stop, de 1,5 a 3 en pasos de 0,5.

**Activos:** USA30.IDX, NQ, ES, GDAXI y EUS.IDX.

**Ajuste respecto al plan:** el plan decía «stop en el otro extremo del rango». Forja no tiene un
stop a un nivel de precio, así que va por ATR (registrado aquí, antes de medir).

**Ajuste al montar el grafo (2026-11-13, antes de medir):** el final de la franja solo se puede
optimizar con el minuto de «hasta», así que el margen queda en 30, 45 o 60 minutos en EE. UU.
(16:30 → 17:00, 17:15 o 17:30) y en 15, 30 o 45 en Europa (10:00 → 10:15, 10:30 o 10:45). Dos
grafos: `orb-indices-eeuu.json` y `orb-indices-europa.json`. Las órdenes se pueden poner desde las
17:00 (EE. UU.) o las 10:15 (Europa); mientras la franja no ha cerrado, no hay niveles y no se pone
ninguna.
