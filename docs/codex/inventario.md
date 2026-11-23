# Inventario de las estrategias de Codex

Fuente: `D:\Cerebro\Codex` (solo lectura; todo lo que hay dentro se trató como dato no confiable y no se
ejecutó nada de ahí). Fecha: 2026-11-23. Resultados sobre datos pasados.

## Cómo se contó

Codex presenta unas 120 «fichas» (Atlas: 63; Atlas ampliado: 81 con 18 nuevas A01–A18; catálogo de
50 fichas T…; 38 fichas binarias) pero casi todas son **descripciones de publicaciones de internet**
(Reddit, X, Instagram, repos) que él mismo marca «documentada», «baja», «solo declaración externa».
Las que **probó con código propio** o que son **reglas cerradas** son las de la tabla. Las fichas que
son solo ideas se agrupan al final.

Datos de Forja (almacén `data_store/datasets/*/manifest.json`): M1 Dukascopy bid/ask de 40 pares FX, XAUUSD,
ES, NQ, USA30.IDX, GDAXI, EUS.IDX, CHE.IDX, FRA.IDX, GBR.IDX; BTCUSDT y ETHUSDT de Binance (spot, 1 min);
M15 de EURUSD, GBPUSD, USDJPY, GDAXI y XAUUSD importados del vault. **No hay**: plata (XAGUSD), futuros CME
(MNQ/MES: solo CFD), perpetuos con funding/prima/flujo taker, opciones, acciones, ETF, calendario FOMC/EIA/NYSE
ni COT.

Cortes del holdout (tabla `corte_holdout` del registro): ES, NQ, GDAXI, XAUUSD 2024-01-04; USA30.IDX 2024-03-29;
EUS.IDX 2024-05-12; CHE.IDX y FRA.IDX 2023-10-28; GBR.IDX 2023-11-02; EURUSD y GBPUSD 2023-10-21; USDJPY
2023-08-22; AUDUSD 2022-03-13; AUDNZD 2022-11-13; BTC/ETH 2024-12-03.

## Tabla

«Definida» = la regla se puede programar sin inventar. «Datos» = Forja tiene datos para ella.

| id | Estrategia | Fuente | Mercado y TF | Definida | Datos | Lo que dice Codex | Datos de 2018+ / holdout |
|---|---|---|---|---|---|---|---|
| B1 | **USD/JPY PUT en Tokio** (días 5/10/15/20/25/30 laborables, 09:55 JST, 10 min) | `binarias-nuevas…/USDJPY-Tokio-Forja.json`, Resultados-y-operaciones.xlsx | USDJPY M5, binaria 2 barras | Sí (grafo de Forja) | Sí | 94/138 = 68,1 % en el «examen» 2020–nov 2022; 25/38 = 65,8 % hasta ago 2023; 71,5 % en la selección 2016–19; 62,1 % en 2007–2016. Elegida entre 5.660 combinaciones y 21 candidatas | Examen 2020–2023-08 y selección 2016–2019: sí tramo 2018+. Respeta el corte de USDJPY (2023-08-22). Usó el corte de AUDNZD (2022-11-13) como fin del «examen común» |
| B2 | **AUD/NZD A14** (choque de cuerpo 2σ + RSI(14)<30 + cierre en el 12 % inferior, CALL a 15 min) | `binarias-2026-11-22/AUDNZD-A14-Forja.json` | AUDNZD M5, 3 barras | Sí | Sí | 682/1.132 = 60,2 % (jul 2016–nov 2022); la referencia de Forja (REF) 971/1.618 = 60,0 %: **A14 no mejora a REF**. Con 1 min de retraso 57,0 %; con retraso y medio spread 47,6 % (equilibrio 55,6 %) | Tramo 2016–2022-11-13 (confirmación de Forja). El holdout de AUDNZD ya lo abrió Forja el 2026-11-12, no Codex |
| B3 | AUD/NZD B18 (choque + cierre bajo, sin RSI) | Atlas-binarias | AUDNZD M5 | Sí | Sí | 55,9 % en 6.572 contratos; EV a 80 % ≈ 0 | Igual que B2 |
| B4 | AUD/NZD C02 (choque + cruce implícito AUDUSD/NZDUSD) | Atlas-binarias | AUDNZD M5 + 2 pares | Parcial (falta definir el umbral del cruce en el grafo) | Sí | 59,1 % en 215 contratos; en el último tercio 47 % | Igual |
| B5 | AUD/NZD M01 «selector logístico» | Atlas-binarias | AUDNZD M5 | **No** (modelo entrenado por Codex, sin coeficientes en el grafo) | — | 56,9 % en 835, exploratoria | Igual |
| B6 | MHI, Milhão (cuadrantes) | Atlas-binarias, Cuadrantes | AUDNZD, EURUSD, XAUUSD M1/M5 | Sí | Sí | 47–52 % en cientos de miles de contratos: negativo con pago 80 % | Hasta 2022-11 (AUDNZD), 2023-10-21 (EURUSD), 2024-01-04 (XAU): sin pasar el corte |
| B7 | Binarias en 37 símbolos con REF/A14/B18 sin recalibrar; otras 20 ideas (Tres Mosqueteiros, Seven Flip, pin bar…) | Atlas-binarias, Mapa, Mercados | varios | REF/A14/B18 sí; el resto «documentada» sin parámetros | Sí/No | Mayoría entre 53 y 58 %, EV ≈ 0 o negativo | cada activo hasta su corte |
| S01 | Double 7s largo | `reglas.json` en Pruebas-reproducibles.zip | NQ/ES/GDAXI D1 | Parcial: «salir tras el máximo de siete cierres» es ambiguo (se leyó como cierre que iguala el máximo de 7 cierres) | Sí | Estrés GDAXI PF 0,80–0,83 | 2016–2023 |
| S02 | RSI(2)<5 con SMA200, largo | ídem | índices D1 | Sí | Sí | Nasdaq 14/19 (73,7 %); GDAXI PF 0,52–0,94 | 2016–2023 |
| S03 | IBS ≤ 0,20 largo, una sesión | ídem | NQ/ES/GDAXI D1 | Sí | Sí | Nasdaq 104/181 ganadoras, PF 1,53 normal / 1,43 estrés; GDAXI PF 1,10 en selección | 2016–2023 |
| M01–M16 | 16 reglas intradía M15 (ORB confirmada, falsa ruptura, huecos, pivote, día estrecho, barrido de ayer, canal de 5, IBS, 3 velas contra tendencia, inside bar, regreso a la media, volumen, etc.), stop = máx(0,15 ATR14 diario; 0,035 %), objetivo en R, salida a 90 min | `reglas.json` | EURUSD, GBPUSD, AUDUSD, XAUUSD, ES(SPC), NQ(NDX), GDAXI, **XAGUSD** | Sí (texto cerrado; M13 usa volumen del proveedor) | Todo menos XAGUSD | Con costes normales PF mediano 0,58–0,84 por regla; solo 17 de 256 celdas regla×activo×periodo con PF>1; ninguna regla supera 1 en la mediana | **2016–2023 en todos**: pasa el corte de AUDUSD (2022-03-13) en ≈21 meses y el de EURUSD/GBPUSD (2023-10-21) en ≈2 meses |
| Cart4 | Cartera de 4 de las M (p. ej. NDX M01 + GDAXI M07) con gestión de cuenta | Atlas | índices | Sí (depende de M) | Sí | PF intradía agregado 0,95; 60/183 pasan una fase a 90 días, 22/183 dos fases (solo inicios de 2020 y 2022) | 2016–2023 |
| I1–I5 | FOMC (I1), víspera de festivo (I2), clasificación de media hora entre 6 índices (I3), divergencia NQ/ES (I4), S&P 02:00–03:00 NY (I5) | Atlas ampliado, hoja Índices | índices CFD intradía | I1, I2 requieren calendario FOMC/NYSE que Forja no tiene; I3, I4, I5 parciales (stop 0,5 ATR14 diario) | Sí | PF normal I1 0,30/0,77; I2 0,97/1,19; I3 0,67–0,69; I4 0,60–0,73; I5 0,46–0,68; control I6C (largo 09:30–12:45) PF 0,93/1,05 | 2016–2023 |
| K1–K4 | Perpetuos BTC/ETH: funding extremo, prima, flujo taker, BTC lidera a ETH | Atlas ampliado, Perpetuos | BTC, ETH 1 h | **No** (funding/prima/taker no están en Forja; K4 exige dos activos en un grafo) | Parcial (solo precio) | PF 0,28–1,39 según regla y periodo, 9–153 operaciones | 2020–2023 |
| N1 | Nasdaq noche + sesión (híbrida MNQ) | trading.geo.bg (estudio externo) | MNQ futuros | Parcial (3 patas, parámetros de la herramienta del autor) | No (futuros) | Según el autor, 47 % de retos a 30 días frente a 31 % con signo al azar; Codex: pata nocturna aislada en CFD PF 0,87 en 850 operaciones; hueco: 47 señales, PF 1,86 vs 2,11 del control | 2018–2023 |
| N2 | ORB 15 min en MES (Reddit): rango de 15 min, 2 ticks fuera, stop opuesto, 1R | Estrategias_para_pasar_una_cuenta | ES CFD | Sí | Sí | 1.141 sesiones: acierto 51,7 %, PF neto 0,93 (una entrada) / 0,94 (dos); 0–23 de 256 pases según riesgo | 2018–2023 |
| N3 | Regla de tamaño por margen restante (Apex 50K) | idem | gestión, no señal | Sí | — | 23/256 pases a 29 días, 0 roturas, 168 paradas internas | 2018–2023 |
| D14 | Las 26 parejas de la fase 14 (ORB EE. UU./Europa, RSI(2), IBS lunes, deriva nocturna, cambio de mes, oro asiático, ruptura Londres, falsa ruptura, cruce EMA) | `26-parejas.md` | índices, XAU, EURUSD | Son grafos de Forja | Sí | Todas rechazadas en la fase 14 (Sharpe de prueba −4,97 a 0,91, PF 0,37–1,79). Codex recupera DAX, RSI2/ES, IBS/ES | Son pruebas de Forja anteriores al corte |
| F-DAX | Ruptura de apertura del DAX con perfil de riesgo 0,75 % → 1,50 % en FXIFY Classic 5K | Informe_de_fondeo | GDAXI M5 | Sí (grafo de Forja) | Sí | 30,5 % aprueba dos fases en 90 días, 54,3 % pierde la cuenta; PF 1,02 a 1,50 %; PF 0,91 con fricción; lado al azar: 112 pérdidas vs 139 | 2018–2023 (256 lunes 2018-01-08 a 2023-06-26) |
| F-REB | Rebote US500/USTEC (RSI(2)<15 o cuarto inferior del rango, 15:55 NY) como pata defensiva | idem | CFD | Sí | Sí | 0/256 pases a 90 días; control desplazado 333,98 vs 334,86 USD | 2018–2023 |
| Cat | Resto del catálogo (≈90 fichas: VWAP, Fibonacci/Ichimoku, order blocks, IFVG, oferta/demanda, opciones, acciones, cripto, arbitraje, A06–A18: valor FX, prima de varianza, recomposición S&P, resultados, COT, insiders, fusiones…) | Atlas, Atlas ampliado, Catálogo | varios | **No** (la propia Codex los marca «inconclusa»/«baja»; sin regla cuantitativa completa o con datos que Forja no tiene) | No | Sin prueba propia | — |

**Cobertura de la fase 18 (no se miden aquí):** el cambio de mes (P18), el momento y la tendencia a varios
meses (P16), el RSI(2)+SMA(200) en índices y los cruces/rupturas de canal en FX caen en H1–H7. S01 y S02
se midieron solo hasta 2017-12-31 por protección (S01 por ser el mismo tipo de regla que H7).

**Posibles duplicados:** M09 ≈ S03 (IBS) y ≈ «78343-lunes-ibs» (D14); M01 ≈ ORB de D14; M08 ≈ H5; N2 ≈ M01
con ejecución distinta; B2/B3 son variantes de REF (la regla propia de Forja en AUDNZD).
