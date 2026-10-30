# Costes por clase de activo (aprobada por Adrián el 2026-10-30)

Fichero: `core/data/descargar/costes_por_clase.json` (estado `aprobada`, aprobada tal cual). Las
fichas de los 516 mercados sin ficha se generaron con `forja datos fichas --generar` y están en
`core/data/fichas/`. Los números «sin base» siguen siendo provisionales hasta tener bróker.

| Clase | Contrato | Comisión (ida y vuelta) | Swap largos / cortos | Base del número |
|---|---|---|---|---|
| Forex | 100.000 | 6 USD por lote | 0 / 0 | Ficha EURUSD del vault (notas 76 y 86); swap 0 hasta tener broker |
| Metales | 100 (plata 5.000; platino y paladio 100) | 0,005 % del nominal | −28 USD por lote y noche / 0 | Ficha XAUUSD del vault; **plata, platino y paladio heredan la del oro, sin base propia** |
| Índices | 1 | 0,005 % del nominal | −5,5 % anual (÷360, viernes ×3) / 0 | Financiación: `docs/datos.md`. **Comisión sin base propia: copia la del oro** |
| Materias primas | 1 (WTI y Brent 1.000) | 0,005 % | −5,5 % anual / 0 | **Sin base: copia los índices** |
| Acciones (CFD) | 1 | 0,005 % | −5,5 % anual / 0 | **Sin base: copia los índices** |
| ETF | 1 | 0,005 % | −5,5 % anual / 0 | **Sin base: copia los índices** |
| Cripto (Binance spot) | 1 | 0,2 % (0,1 % por lado) | 0 / 0 | Tarifa pública de Binance sin descuento; spot, sin swap |

Lo que tienes que decidir (lo marcado «sin base»):

1. Comisión de índices, materias primas, acciones y ETF: ¿0,005 % o la de tu futuro bróker?
2. Swap del forex a 0 es optimista para el carry; ¿se deja hasta tener bróker?
3. Contratos de materias primas y plata: convención de MT5, no del bróker.
4. Sesiones: son aproximadas (el motor solo usa la zona y el cierre diario). La cripto usa
   UTC con cierre a las 00:00.
5. Los 5 símbolos del almacén sin ficha (GBPUSD, USDJPY, GDAXI, ES, NQ) se generarían con esta
   misma tabla; EURUSD y XAUUSD conservan sus fichas manuales.
