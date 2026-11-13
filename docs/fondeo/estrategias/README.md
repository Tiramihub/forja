# Las cinco estrategias de la fase 13 (registradas de antemano)

**Registradas el 2026-11-13, antes de la primera medida** (el commit de estas fichas es el
registro). Plan: `docs/plan-fase-13.md`; decisión: ADR-0059.

Reglas comunes:
- **Hora:** la del servidor del bróker (Nueva York + 7). 9:30 de Nueva York son las 16:30 del
  servidor; 16:00 de Nueva York, las 23:00; 9:00 de Madrid, las 10:00; 17:30 de Madrid, las 18:30;
  0:00-7:00 de Londres, las 2:00-9:00.
- **Costes:** los de la ficha de cada activo (spread, comisión y swap). Riesgo del 0,5 % por
  operación (`riesgo.porcentaje`); el ajuste de `forja fondeo` lo escala.
- **Optimización:** solo los parámetros marcados, dentro de su margen. Todo lo demás, fijo.
- **Medida:** `forja fondeo` en cada activo con el perfil genérico de 2 fases; las robustas o
  moderadas, juntas por `forja cartera-fondeo`.
- **Sin variantes:** si una sale «no apta», no se cambia la regla para volver a probar.

| Ficha | Estrategia | Activos | TF |
|---|---|---|---|
| [orb-indices](orb-indices.md) | Ruptura del rango de apertura | USA30.IDX, NQ, ES, GDAXI, EUS.IDX | M5 |
| [rsi2-indices](rsi2-indices.md) | Reversión con RSI(2) en tendencia | ES, NQ, USA30.IDX, GDAXI, EUS.IDX, FRA.IDX, CHE.IDX | D1 |
| [rango-asiatico-oro](rango-asiatico-oro.md) | Ruptura del rango asiático | XAUUSD | M15 |
| [deriva-nocturna](deriva-nocturna.md) | Deriva nocturna | ES, NQ, USA30.IDX | M15 |
| [cambio-de-mes](cambio-de-mes.md) | Cambio de mes | ES, NQ, USA30.IDX, GDAXI | D1 |
