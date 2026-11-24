# ADR-0067: la fase 20 es una campaña de tendencia en criptomonedas en D1; la escalera pasa a la 21

**Fecha:** 2026-11-24. **Estado:** aceptada (Adrián la aprobó el 2026-11-24, con el plan de la fase 20; la ficha de cripto
de FXIFY la lee el agente de su página oficial). Segunda versión tras la auditoría.

**Contexto.**
- Las fases 17 y 18 no encontraron ninguna ventaja spot en divisas, oro ni índices. La fase 19 mostró
  que las binarias con ventaja al precio exacto no aguantan una ejecución real.
- El registro no tiene ninguna prueba sobre BTCUSDT ni ETHUSDT: es el único campo con la confirmación
  limpia y datos desde 2017.
- La literatura anterior a 2022 documenta un momento fuerte en cripto (Liu y Tsyvinski, 2021).
- Adrián pidió el 2026-11-24 buscar en cripto después del rescate de las binarias.

**Decisión.**
- La **fase 20** empieza con un **paso 0** barato: la ficha de cripto de la empresa y las cuentas de
  coste y potencia con BTC y ETH, sin medir ninguna regla. Si no hay sitio para un Sharpe neto de 1,0
  o la potencia con Sharpe 1,0 no llega al 50 %, la fase cierra ahí.
- Si da paso, es una campaña de **2 hipótesis de tendencia** (momento de 4 semanas revisado los lunes,
  y la ruptura de 20/10 días de H5) en un universo fijado con información del 2021-12-31. Usa el
  método de la fase 18, con cuatro cambios:
  - **el día D1 del servidor del bróker,** con el fin de semana si la empresa lo cotiza (cambio en el
    remuestreo, con lookahead y paridad);
  - **sin límite por divisa,** y el riesgo escalado por covarianza;
  - **anualización de 365 días** para el cripto;
  - **una rotación con desplazamiento común** a todos los miembros.
- **Costes:** el filtro del 15 % va sin swap; P1-a, con todos los costes del CFD de la empresa.
- Este cambio es de **mercado**, no una tercera campaña de reglas parecida en los mismos activos
  (ADR-0065).
- La «escalera y reto» pasa a la **fase 21** y la «operación» a la **22**: sin P1-a, no hay fase 21.

**Consecuencias.**
- §15 y ADR-0066 marcan el cambio.
- Si hay paso, se descargan monedas de Binance (datos públicos) con el permiso de Adrián, cada una con
  su corte (ADR-0003). La confirmación acaba en 2024-12-03 para todas.
- La confirmación dura 2,9 años: la potencia es baja y lo más probable es que la fase cierre en el
  paso 0.
