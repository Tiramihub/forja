# Recuento del banco de reglas (generado por `scripts/banco_grafos.py`)

No se edita a mano: se regenera con las fichas y las decisiones.

## Ficheros

| Concepto | Ficheros |
|---|---|
| Candidatos | 235 |
| Leídos | 235 |
| Pendientes | 0 |
| Con alguna regla | 211 |
| Sin regla | 24 |
| Con fallo | 0 |

Sin regla, por motivo (clasificado por palabras clave del motivo que dio el modelo):

| Motivo | Ficheros |
|---|---|
| gestion | 9 |
| visual | 8 |
| analisis | 4 |
| otro | 2 |
| libreria | 1 |

## Fichas

| Concepto | Valor |
|---|---|
| Fichas válidas | 227 |
| Fichas que no validan | 0 |
| Lados con árbol de entrada (largo) | 109 |
| Lados con árbol de entrada (corto) | 69 |
| Fuente de lados «ambos» | 151 |
| Fuente de lados «largo» | 74 |
| Fuente de lados «corto» | 2 |

## Montables

| Concepto | Valor |
|---|---|
| Fichas con algún lado montado | 24 |
| Reglas (lados montados) | 39 |
|   largo | 24 |
|   corto | 15 |
|   en M5+M15 | 24 |
|   en M5 | 8 |
|   en M15 | 7 |
| Fichas en duda (sin decidir, fuera pero contadas) | 0 |

## No montables, por causa (la primera de cada ficha; excluyentes)

| Causa | Fichas | Lados con árbol |
|---|---|---|
| ambiguedad | 150 | 81 |
| marca:usa_ticks | 12 | 2 |
| decision:no | 8 | 15 |
| temporalidad:H1 | 8 | 10 |
| propuesta:no | 5 | 5 |
| marca:repinta | 4 | 3 |
| temporalidad:D1 | 4 | 6 |
| temporalidad:H4 | 4 | 5 |
| temporalidad:M1 | 3 | 4 |
| marca:arbitraje | 1 | 0 |
| orden_pendiente | 1 | 2 |
| pieza_falta | 1 | 2 |
| temporalidad:MN1 | 1 | 2 |
| temporalidad:W1 | 1 | 2 |

Todas las causas de cada ficha (no excluyentes):

| Causa | Fichas |
|---|---|
| ambiguedad | 166 |
| propuesta:no | 139 |
| sin_arbol | 118 |
| decision:no | 40 |
| temporalidad:H1 | 21 |
| orden_pendiente | 18 |
| marca:usa_ticks | 12 |
| temporalidad:D1 | 12 |
| temporalidad:M1 | 9 |
| marca:repinta | 7 |
| temporalidad:H4 | 7 |
| propuesta:duda | 2 |
| marca:arbitraje | 1 |
| pieza_falta | 1 |
| temporalidad:H12 | 1 |
| temporalidad:MN1 | 1 |
| temporalidad:W1 | 1 |

## Piezas que faltan

De las fichas que solo se quedan fuera por una pieza que falta (por lado):

| Pieza | Lados | Fichas |
|---|---|---|
| maximo_n:serie distinta del maximo del precio | 1 | 1 |
| minimo_n:serie distinta del minimo del precio | 1 | 1 |

Lo que faltaría en todas las fichas con árbol y temporalidad medida, aunque hoy las bloquee otra causa (orienta los nodos de las fases 16 y 17):

| Pieza | Lados | Fichas |
|---|---|---|
| indicador:TSI_CD | 12 | 6 |
| indicador_en_otra_temporalidad:sma@H1 | 10 | 5 |
| constante:unidad puntos | 8 | 4 |
| hora:comparación que no es la hora de la barra con una hora fija | 6 | 3 |
| indicador:AndeanOscillator | 4 | 2 |
| indicador_en_otra_temporalidad:smma@H1 | 4 | 2 |
| indicador:AverageForce | 2 | 1 |
| indicador:ChandelierExit | 2 | 1 |
| indicador:LinearRegressionCandles | 2 | 1 |
| indicador:UTBot | 2 | 1 |
| indicador:ZLSMA | 2 | 1 |
| indicador:fractales:temporalidad propia M1 | 2 | 1 |
| indicador:sma:temporalidad propia M6 | 2 | 1 |
| indicador:smma:temporalidad propia M6 | 2 | 1 |
| indicador_en_otra_temporalidad:ema@H4 | 2 | 1 |
| indicador_en_otra_temporalidad:rsi@D1 | 2 | 1 |
| indicador:cmf | 1 | 1 |
| indicador:cmo | 1 | 1 |
| indicador:stochf | 1 | 1 |
| maximo_n:serie distinta del maximo del precio | 1 | 1 |
| minimo_n:serie distinta del minimo del precio | 1 | 1 |
| parametro:sma.periodo sin valor | 1 | 1 |

## Supuesto de la hora de servidor

hora de servidor = servidor MetaTrader habitual (EET: UTC+2 en invierno y UTC+3 en verano, con el cambio de horario de EE. UU.), el reloj broker de Forja (NY+7); los datos están en UTC.

Fichas montadas que lo usan: 0.

## Grafos idénticos entre fichas distintas (mismo hash de lógica)

Ninguno.

No se decide aquí cuál se queda.

## Misma lógica medida en otra temporalidad

Ninguna.

Resultados sobre datos pasados.
