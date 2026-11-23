# Plan de la fase 18: segunda campaña spot, en D1, con pocas hipótesis fundadas

**Estado:** borrador para Adrián (2026-11-23), **sin auditar todavía**. Va con ADR-0065 (propuesta),
que cambia §15: esta fase sustituye a la «escalera y reto» de ADR-0062, que pasa a la 19.

## Por qué esta fase y no otra

Las fases 15, 16 y 17 no encontraron nada en spot. La 17 lo dejó claro: 416 reglas técnicas en H1
sobre 8 activos, **0 candidatas**, mediana del Sharpe −0,36 y unos costes que se comían del 60 al
100 % de la ganancia bruta de las mejores. Hay dos lecciones, y esta fase cambia solo esas dos cosas:

1. **El marco temporal.** En H1, una operación media mueve poco frente al diferencial. En D1 mueve
   del orden de diez veces más con el mismo coste. La fase 17 también enseñó que la referencia tiene
   que pagar los mismos costes que la regla (§6 de su plan); eso ya está en el código.
2. **El número de hipótesis.** Con 416 pruebas, la corrección por comparaciones múltiples se come
   cualquier efecto pequeño. Aquí van **8 hipótesis**, cada una con una razón económica escrita y
   publicada antes de 2018, y cada una se mide **como una cartera** sobre su universo, no regla a
   regla. Ocho pruebas, no cuatrocientas.

## Lo que se puede esperar, dicho antes

- La literatura da al seguimiento de tendencia en divisas un Sharpe de 0,3 a 0,6 por mercado antes
  de 2010, y peor después; diversificado entre mercados, de 0,5 a 0,9. Las estacionalidades de
  calendario en índices son pequeñas y discutidas. **Nada de esto se acerca al Sharpe de más de 2
  que pide el millón** (P0b con límite de cuentas: Sharpe 2 da el 17,4 % con 190 días).
- **La potencia es el problema.** La confirmación dura de 4 a 6 años según el activo. Con p < 0,01
  en una cola, una cartera necesita un Sharpe real de alrededor de 1,0 a 1,2 en la confirmación para
  pasar P1-a la mitad de las veces. Con 0,6, casi nunca.
- **Lo más probable (del orden del 80 al 90 %) es que la fase cierre sin cartera.** Lo que puede dar
  es una cartera diversificada de Sharpe cercano a 1 para **una** cuenta de fondeo, si existe en estos
  datos. El millón queda como segunda puerta y solo se mira si P1-a pasa.

## El diseño

### 1. El universo
- **Divisas y metales (10):** EURUSD, GBPUSD, USDJPY, USDCHF, USDCAD, AUDUSD, NZDUSD, EURGBP, XAUUSD y
  XAGUSD. Los mismos 8 de la fase 17, más un cruce líquido y la plata. Desde su inicio fiable
  (divisas 2004, AUDUSD 2008, oro 2006; la plata se fija por densidad en `numeros`).
- **Índices (para H6 y H7):** los 10 de `data_m15_otros` con datos desde 2013 (DJI, NDX, SPC, GDAXI,
  FTSE, FCHI, SX5E, N225, AS51, HSI). Descubrimiento corto (2013–2017): sus hipótesis tienen menos
  potencia y se dice.
- **Temporalidad:** D1 con el día del bróker (17:00 de Nueva York), salvo H8, que necesita H4.
- **Tramos:** descubrimiento hasta 2017-12-31; confirmación de 2018-01-01 al corte del holdout de
  cada activo (los que aún no lo tienen lo fijan con `asegurar_corte`, el último 20 %); holdout intacto.

### 2. Las 8 hipótesis (todas por activo, sumadas como una cartera de su universo)

| # | Hipótesis | Regla (señal al cierre de *t*, entrada en la apertura de *t+1*) | Universo | Por qué |
|---|---|---|---|---|
| H1 | Momento de 12 meses | Largo si el rendimiento de 252 días es positivo, corto si es negativo; se revisa el primer día de cada mes | Divisas y metales | Moskowitz, Ooi y Pedersen (2012) |
| H2 | Momento de 3 meses | Igual con 63 días | Divisas y metales | Mismo trabajo; horizonte corto |
| H3 | Cruce lento | Largo con EMA 50 > EMA 200 en D1, corto al revés; siempre en el mercado | Divisas y metales | Reglas de tendencia clásicas (Faith, 2003) |
| H4 | Ruptura de 55 días | Entra al superar el máximo (mínimo) de 55 días; sale al tocar el mínimo (máximo) de 20 días | Divisas y metales | Reglas tortuga |
| H5 | Ruptura de 20 días | Entra al superar 20 días; sale con 10 | Divisas y metales | Variante corta de las tortuga |
| H6 | Cambio de mes en índices | Largo del último día hábil del mes al tercero del siguiente | Índices | Ariel (1987); Lakonishok y Smidt (1988) |
| H7 | Reversión corta en índices | Largo cuando RSI(2) < 10 con el cierre sobre la SMA(200); sale con RSI(2) > 70 o a los 5 días | Índices | Connors y Alvarez (2008) |
| H8 | Flujo de fin de mes en divisas | En H4, el último día hábil del mes: corto del USD frente a cada divisa si el S&P 500 subió en el mes, largo si bajó; sale al cierre del día | Las 7 divisas contra el dólar | Rebalanceo de carteras internacionales (Melvin y Prins, 2015) |

- **Riesgo:** cada posición arriesga lo mismo en volatilidad (ATR(20) de D1); la cartera de cada
  hipótesis se escala a la volatilidad diaria de P0b (1,5 %). Sin stop fijo en H1–H3 (salen por la
  propia señal); con stop de emergencia de 3 ATR en todas, para la regla de pérdida diaria.
- **H8 necesita leer otro activo** (el S&P 500 desde el gráfico de una divisa). El motor no tiene
  hoy un nodo así: es la única pieza nueva de la fase (ver §5). Si no se puede hacer bien, H8 sale
  de la matriz antes del registro previo y se dice.
- **Carry: fuera.** Cobrar el diferencial de tipos es la hipótesis con más fundamento en divisas,
  pero las fichas solo tienen el swap de hoy, no el histórico: usarlo sería mirar el futuro. Si
  Adrián quiere, se puede añadir con una fuente de tipos de interés históricos aprobada por él
  (decisión aparte, con su ADR por ADR-0008).

### 3. La prueba: una por hipótesis
- Cada hipótesis es **una prueba**: su cartera (simulada como una cuenta, con el flotante intradía de
  la fase 17) contra su **cartera de referencia** de ADR-0005 (las mismas posiciones con las entradas
  repartidas al azar por mes y día de la semana, pagando los mismos costes medios).
- **Descubrimiento:** contraste por bloques de 20 días hábiles, 10.000 remuestreos, una cola.
  Candidata si: Sharpe > 0,3 en las dos mitades del descubrimiento, q de Benjamini-Hochberg < 0,10
  sobre las 8, el coste por debajo del 25 % de la ganancia bruta y en positivo con el diferencial ×1,5.
- **Todo opcional (como en la 17, §4b):** Adrián ve las 8 con sus métricas del descubrimiento y elige
  qué hipótesis confirmar (una, varias como una sola cartera, o ninguna). La elección se commitea
  antes de abrir la confirmación. Si no elige ninguna, la confirmación no se abre y el tramo queda
  limpio.

### 4. La confirmación y las puertas
- Lo elegido se mide **una vez** en la confirmación, como una prueba del registro con sus miembros.
- **P1-a, «la cuenta que cobra» (la puerta principal):** p < 0,01 contra la referencia **y**
  `forja fondeo` con el perfil de P0b (FXIFY Two Phase Classic de 5.000) la da por apta.
- **P1-b, «el millón» (secundaria):** solo si pasa P1-a; la escalera con empresas y límite de cuentas
  da con el Sharpe de la confirmación la probabilidad mínima de P0b (20 %).
- Sharpe de confirmación > 2 dispara una auditoría de artefactos antes de dar nada por bueno.
- Después de abrirla, los resultados por activo son descriptivos; una repetición por error cuenta
  como segundo uso y se publican las dos.

### 5. Lo que hay que construir
- **Generador D1** (`generador_spot` ampliado o uno hermano) para H1–H7 con nodos que ya existen
  (ROC, EMA, máximo y mínimo de N, RSI, SMA, calendario, `logica.primera_barra_dia`), caso conocido y
  prueba de lookahead por hipótesis. Comprobar que «primer día del mes» y «último día hábil» se
  pueden expresar con `filtro.calendario`; si no, es un nodo nuevo con sus pruebas, plantilla MQL,
  golden y paridad.
- **Nodo «otro activo»** para H8 (`datos.otro_activo`: la serie de cierre de otro símbolo alineada al
  día del bróker, sin mirar el futuro): prueba de lookahead, plantilla MQL (`iClose` de otro
  símbolo), golden y paridad. Es la parte cara.
- **Carteras por hipótesis**: la cartera como una cuenta de la fase 17 ya admite hasta 10 miembros;
  los índices son 10 y las divisas y metales también.
- **Flujo** `forja spot-campana` reutilizado con una matriz nueva (8 hipótesis en vez de 416
  combinaciones) y bloques de 20 días.

### 6. La calibración
- Igual que en la 17, con su criterio final: sobre el descubrimiento partido en 2011 (índices: en
  2016), señales barajadas y 200 semillas; sin ventaja, el contraste no rechaza más del 1 % a
  p < 0,01 ni más del 5 % a p < 0,05 (y se informa la prueba KS). Con ventaja: efecto plantado de
  Sharpe 0,5, 0,8 y 1,2 en la cartera; cuántas veces lo detecta.
- **Potencia de la confirmación, antes de abrirla:** con la duración real del tramo de cada
  hipótesis, qué Sharpe hace falta para pasar P1-a el 50 % y el 80 % de las veces. Va en el informe
  para que Adrián elija sabiendo lo que puede salir.

## Lo que hay que hacer, en orden

1. **ADR-0065 y este plan, aprobados por Adrián.** ADR-0064 (comisión) también, que sigue en propuesta.
2. **Números:** lo ya mirado desde 2018 por hipótesis y activo (H1–H7 en D1, H8 en H4); el coste
   frente al ATR en D1 para los 20 activos; el inicio fiable de la plata y de los índices.
3. **Generador D1** con caso conocido y lookahead por hipótesis.
4. **Nodo `datos.otro_activo`** con sus pruebas, plantilla MQL, golden y paridad (o H8 fuera).
5. **Matriz y registro previo** en un commit, antes de cualquier medida.
6. **Tiempos y calibración**, con la tabla de potencia.
7. **Descubrimiento** y el informe para que Adrián elija.
8. **Confirmación**, una vez, si Adrián elige algo.

## Quién hace qué

| Trabajo | Quién |
|---|---|
| El plan, ADR-0065, revisar lo entregado | Opus (coordinador) |
| Generador, nodo nuevo, matriz, calibración | Sonnet, con pruebas primero |
| Auditar antes de medir | auditor-hechos y auditor-diseno |
| Aprobar el plan y los ADR, elegir qué confirmar, el holdout y la demo | **Adrián** |

## Criterios de cierre

- [ ] ADR-0065 y el plan aprobados; ADR-0064 aprobado
- [ ] Números rehechos para el universo nuevo
- [ ] Generador D1 con caso conocido y prueba de lookahead por hipótesis
- [ ] `datos.otro_activo` con lookahead, plantilla MQL, golden y paridad (o H8 fuera, dicho)
- [ ] Registro previo en un commit anterior a la primera medida
- [ ] Calibración y tabla de potencia
- [ ] Descubrimiento con su informe, la elección de Adrián y, si la hay, la confirmación con P1-a y
  P1-b contestadas

Resultados sobre datos pasados.
