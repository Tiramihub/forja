# Informe: ¿son rentables las estrategias que buscó Codex?

2026-11-23. Resultados sobre datos pasados. Inventario en `docs/codex/inventario.md`; grafos en
`docs/codex/grafos/`; guiones en `scripts/codex/`; salidas en `docs/codex/resultados/`.

## Resumen

- Unas 120 fichas; **≈20 reglas con regla cerrada o probadas por Codex**, el resto son ideas sin parámetros.
- **Medidas en Forja: 2 binarias, 3 reglas swing (S01, S02, S03) en 4 índices.** M01–M16, I1–I5, MHI/Milhão,
  fondeo: según Codex, sin reproducir (negativas con claridad). K1–K4, opciones, acciones, futuros: no medibles.
- **Nada es rentable con evidencia.** Solo una candidata merece seguimiento: **USD/JPY PUT en Tokio**.

## Lo medido en Forja

Costes activos por defecto, sin holdout (el motor corta en el corte del registro), cada prueba en el registro.

### Binarias (contrato 4, pago 80 %, equilibrio 55,6 %)

| Regla | Tramo | Contratos | Acierto | Base (hora y signo) | p (sin ajustar) | Rendimiento |
|---|---|---:|---:|---:|---:|---:|
| Tokio USDJPY PUT 10 min | descubrimiento (hasta 2015-07) | 600 | 64,3 % | 49,0 % | 7,7e-6 | +15,8 % |
| | confirmación (2015-07 a 2023-08-22) | 387 | 67,7 % | 49,6 % | 7,1e-7 | +21,9 % |
| AUDNZD A14 CALL 15 min | descubrimiento (hasta 2016-07) | 1.340 | 61,0 % | 53,2 % | 2,7e-5 | +9,9 % |
| | confirmación (hasta 2022-11-13) | 1.132 | 60,2 % | 51,5 % | 7,9e-4 | +8,4 % |

Contrato 4 válido en ambas (sin huecos relevantes, spread anómalo 4 % y 15 %, «no depende de ellas»).
Tokio sigue por encima del equilibrio con pagos de 59 % o más; A14, con 70 % o más.

Lectura honesta:
- **Tokio.** Es un efecto de calendario (el fixing de las 09:55 JST) con razón económica y base de
  hora de 49 %. Pero Codex lo eligió entre 5.660 combinaciones y 21 candidatas, usando datos hasta 2019. El
  único tramo no usado para elegir es su «examen» 2020–ago 2023: 119/176 (67,6 %), p = 7e-4, que con la
  corrección por 21 candidatas queda en ≈0,015. La «confirmación» de Forja (2015–2023) **se solapa con los
  datos con que Codex buscó**, así que no es independiente. Con retraso de 1 min y medio spread adverso Codex
  obtiene 63 % (sigue sobre el equilibrio). Evidencia buena, no concluyente; el holdout de USDJPY (desde
  2023-08-22) sigue sin abrir.
- **AUDNZD A14.** Es la regla propia de Forja (REF) con un filtro más; no le gana a REF (+0,2 puntos, intervalo
  que incluye 0). Forja ya abrió su holdout y lo superó, pero Codex mide que con 1 min de retraso baja a 57 %
  y con retraso y medio spread a 47,6 %, por debajo del equilibrio: la ventaja depende de ejecutar al precio
  medio exacto de la barra, algo que un bróker real no da.

### Swing en índices (D1, solo largos, stop 2 ATR14, riesgo 1 %)

**S03 (IBS ≤ 0,20, una sesión), hasta el corte, validación completa de Forja (capas 1–8):**

| Activo | Operaciones | PF | Sharpe | Sharpe prueba | t control de beta | Veredicto |
|---|---:|---:|---:|---:|---:|---|
| NQ (2011–2024) | 517 | 1,32 | 0,66 | 0,44 | 1,87 | rechazada: deriva del activo |
| ES | 537 | 1,15 | 0,36 | 0,21 | 0,68 | rechazada |
| USA30.IDX | 458 | 1,05 | 0,13 | 0,02 | 0,11 | rechazada |
| GDAXI | 456 | 0,73 | −0,74 | −1,61 | −1,41 | rechazada |

El rendimiento anual medio es de 0,3 a 1,8 % con DD 3–7 % (20 % en GDAXI). En NQ queda cerca (t = 1,87
frente a 2 exigido) pero el espejo (corto) pierde −1,24 de Sharpe: es la deriva alcista del Nasdaq.
Codex daba PF 1,53 en 2016–2023; con 12 años, sube menos.

**S01 y S02, solo hasta 2017-12-31 (protección de la fase 18; aviso: tramos pequeños, sin potencia):**

| Regla | Activo | Operaciones | PF | Sharpe | t beta |
|---|---|---:|---:|---:|---:|
| S01 | NQ / ES / GDAXI / USA30 | 78 / 87 / 42 / 50 | 1,79 / 1,88 / 1,08 / 1,13 | 0,85 / 0,91 / 0,11 / 0,16 | 1,19 / 1,92 / 0,07 / −0,31 |
| S02 | NQ / ES / GDAXI / USA30 | 21 / 24 / 12 / 19 | 2,28 / 2,29 / 1,91 / 2,23 | 0,60 / 0,53 / 0,33 / 0,52 | 0,90 / 1,07 / 0,72 / 0,39 |

Ninguna pasa el control de beta (t < 2); S02 tiene 12–24 operaciones: no hay veredicto. **Veredicto: no
concluyente, no se mira más allá de 2017 aquí.** (Son los datos de 2011–2017 que H7 de la fase 18 también usa
para descubrimiento.)

### Reproducidas indirectamente
Las 26 parejas de la fase 14 son grafos y registros de Forja: sus cifras (p. ej. ORB USA30 Sharpe de prueba −1,10)
coinciden con las de `docs/fondeo/remedida-fase14.json`. No se repitió nada.

## Veredictos

| Estrategia | Veredicto |
|---|---|
| Tokio USDJPY PUT | **Prometedora sin evidencia suficiente** |
| AUDNZD A14 / B18 / REF | No rentable en ejecución realista (según Codex; edge solo sobre precio medio exacto) |
| S03 IBS (NQ, ES, USA30, GDAXI) | No rentable con evidencia: deriva del activo (medida en Forja) |
| S01, S02 | No medible con rigor (protección ≤2017; tramos pequeños) |
| M01–M16, Cart4, I1–I5, MHI/Milhão, N2, F-REB | No rentable, según Codex, sin reproducir (PF mediano 0,6–0,85; casi todas <1 con costes) |
| F-DAX (fondeo) | No rentable: PF 1,02 a 1,50 %, 0,91 con fricción; lado al azar casi igual |
| K1–K4, N1, opciones, acciones, A06–A18 y el resto del catálogo | No medible en Forja |
| Las 26 parejas | Ya rechazadas en la fase 14 |

## Lo que se puede lograr

- **Fondeo / el millón:** nada de esto lo sostiene. Codex mismo concluye que ninguna combinación llega a 40 %
  de pases con ≤15 % de roturas, y que desde la compra solo 1 de 256 cobró. Coincide con las fases 15–17.
- **Tokio:** si el efecto es real, son ≈66 contratos al año a ≈+20 % por unidad (con 80 % de pago): del orden de
  13 unidades de apuesta al año. Con una apuesta de 10 USD son ≈130 USD/año; es un complemento, no una vía al
  millón, y depende de que el bróker pague 80 %+ y entre al precio del fixing. Lo razonable: seguimiento hacia
  delante con `forja seguimiento` (contrato 3) y, si hace falta, abrir el holdout de USDJPY **una vez**.
- **Lo que sí aporta Codex:** la comprobación de ejecución (retraso + medio spread) que desmonta el AUDNZD, y un
  catálogo de ideas descartadas con costes.

## Preocupante

1. **Codex leyó 2016–2023 completos en 8 mercados** (vault `data_m15`): pasa el corte del holdout de **AUDUSD
   (2022-03-13) por ≈21 meses** y el de **EURUSD y GBPUSD (2023-10-21) por ≈2 meses**. Dice que mantuvo cerrado
   el examen final; para esos tres activos no es cierto según el registro.
2. **Tramo de confirmación de la fase 18:** sus resultados de 2018–2023 en índices, oro y FX (incluido
   RSI(2)+SMA200 y el IBS en NQ/ES/GDAXI) ya están a la vista de quien decide; no son datos de Forja, pero
   resumen justo lo que H6/H7 deben confirmar sin mirar.
3. **Pruebas fuera del registro:** ≈1.028 planes intradía, 5.660 combinaciones de Tokio, 49 candidatas binarias
   y 37 símbolos se corrieron con guiones propios; el registro no tiene huella de ellos (no hay pruebas del
   22-11 y las del 23-11 se mezclan con la calibración). La multiplicidad real de Tokio es alta.
4. **Binarias:** el «examen» de Tokio termina en 2022-11-13, el corte de AUDNZD, no el de USDJPY; el
   solapamiento entre su búsqueda y la confirmación de Forja hace que mi tabla de confirmación sea optimista.
5. **No se tocó** el holdout de ningún activo en este informe; se leyeron cifras de Codex como dato.

Una sola nota: Resultados sobre datos pasados.
