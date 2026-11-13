# Cambio de mes en índices

**Registrada:** 2026-11-13, antes de medir.

**Idea y fuente:** los índices suben más alrededor del cambio de mes (nóminas, aportaciones a
fondos). Documentado durante décadas (Ariel, *A Monthly Effect in Stock Returns*, 1987; Lakonishok
y Smidt, 1988; McConnell y Xu, 2008; Quantpedia, «Turn of the Month in Equity Indexes»).

**Regla (D1):**
- **Ventana:** del último día hábil del mes al 3.º día hábil del siguiente, con el campo nuevo
  `habil_mes` de `filtro.calendario` (de -1 a 3). Día hábil: de lunes a viernes según el calendario
  (los festivos cuentan como hábiles: así no hace falta saber el futuro).
- **Entrada:** largo a mercado en la apertura del último día hábil (la señal: la barra siguiente
  está en la ventana).
- **Salida:** en la apertura del primer día que ya no está en la ventana (el 4.º hábil).
- **Stop:** 3 ATR(14) desde la entrada (de seguridad).
- Solo largos. Una posición como mucho.

**Optimizable (margen fijado ahora):** el final de la ventana, del 2.º al 4.º día hábil.

**Activos:** ES, NQ, USA30.IDX y GDAXI.
