# Recuento del banco de reglas (generado por `scripts/banco_grafos.py`)

No se edita a mano: se regenera con las fichas y las decisiones.

## Ficheros

| Concepto | Ficheros |
|---|---|
| Candidatos | 172 |
| Leídos | 172 |
| Pendientes | 0 |
| Con alguna regla | 150 |
| Sin regla | 22 |
| Con fallo | 0 |

Sin regla, por motivo (clasificado por palabras clave del motivo que dio el modelo):

| Motivo | Ficheros |
|---|---|
| visual | 8 |
| gestion | 7 |
| analisis | 4 |
| otro | 2 |
| libreria | 1 |

## Fichas

| Concepto | Valor |
|---|---|
| Fichas válidas | 160 |
| Fichas que no validan | 0 |
| Lados con árbol de entrada (largo) | 70 |
| Lados con árbol de entrada (corto) | 62 |
| Fuente de lados «ambos» | 142 |
| Fuente de lados «largo» | 16 |
| Fuente de lados «corto» | 2 |

## Montables

| Concepto | Valor |
|---|---|
| Fichas con algún lado montado | 15 |
| Reglas (lados montados) | 29 |
|   largo | 15 |
|   corto | 14 |
|   en M5+M15 | 25 |
|   en M15 | 4 |
| Fichas en duda (sin decidir, fuera pero contadas) | 0 |

## No montables, por causa (la primera de cada ficha; excluyentes)

| Causa | Fichas | Lados con árbol |
|---|---|---|
| ambiguedad | 114 | 69 |
| marca:usa_ticks | 12 | 2 |
| decision:no | 5 | 10 |
| temporalidad:D1 | 4 | 6 |
| marca:repinta | 2 | 2 |
| marca:arbitraje | 1 | 0 |
| orden_pendiente | 1 | 2 |
| pieza_falta | 1 | 2 |
| temporalidad:H1 | 1 | 2 |
| temporalidad:H4 | 1 | 2 |
| temporalidad:M1 | 1 | 2 |
| temporalidad:MN1 | 1 | 2 |
| temporalidad:W1 | 1 | 2 |

Todas las causas de cada ficha (no excluyentes):

| Causa | Fichas |
|---|---|
| ambiguedad | 128 |
| propuesta:no | 101 |
| sin_arbol | 90 |
| decision:no | 34 |
| orden_pendiente | 18 |
| marca:usa_ticks | 12 |
| temporalidad:D1 | 11 |
| marca:repinta | 5 |
| temporalidad:M1 | 3 |
| marca:arbitraje | 1 |
| pieza_falta | 1 |
| temporalidad:H1 | 1 |
| temporalidad:H4 | 1 |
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
| constante:unidad puntos | 8 | 4 |
| indicador_en_otra_temporalidad:sma@H1 | 8 | 4 |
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
