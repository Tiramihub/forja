# Deriva nocturna de los índices

**Registrada:** 2026-11-13, antes de medir.

**Idea y fuente:** buena parte de la subida histórica de los índices de EE. UU. se ha dado entre el
cierre y la apertura de la sesión de contado (Cooper, Cliff y Gulen, *Return Differences between
Trading and Non-trading Hours*, 2008; Quantpedia, «Overnight Anomaly»; replicado en la Strategy
Library de QuantConnect).

**Regla (M15, hora del servidor):**
- **Entrada:** largo a mercado en la apertura de la barra de las 23:00 (16:00 de Nueva York), es
  decir, con la señal en la barra que abre a las 22:45, de lunes a jueves (sin fin de semana).
- **Salida:** en la apertura de la barra de las 16:30 del día siguiente (9:30 de Nueva York).
- **Stop:** 3 ATR(14) del M15 desde la entrada (de seguridad).
- Una posición como mucho.

**Optimizable:** nada.

**Activos:** ES, NQ y USA30.IDX.

**Aviso:** el swap de una noche en un índice puede comerse la deriva entera. La ficha de cada activo
tiene que llevar uno realista (se comprueba antes de medir).
