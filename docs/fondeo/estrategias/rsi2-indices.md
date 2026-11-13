# RSI(2) en índices (reversión en tendencia)

**Registrada:** 2026-11-13, antes de medir.

**Idea y fuente:** en un índice en tendencia alcista, una caída fuerte de dos o tres días tiende a
recuperarse. Popularizada por Larry Connors y Cesar Alvarez (*Short Term Trading Strategies That
Work*, 2008) y replicada muchas veces en el S&P 500.

**Regla (D1):**
- **Entrada:** largo a mercado en la apertura siguiente si el cierre está por encima de la media
  simple de 200 días y el RSI de 2 periodos (Wilder) baja de 10.
- **Salida:** en la apertura siguiente a un cierre por encima de la media simple de 5 días, o a los
  10 días, lo que llegue antes.
- **Stop:** 3 ATR(14) desde la entrada.
- Solo largos. Una posición como mucho.

**Optimizable (margen fijado ahora):** el umbral del RSI, de 5 a 15 en pasos de 5.

**Activos:** ES, NQ, USA30.IDX, GDAXI, EUS.IDX, FRA.IDX y CHE.IDX.
