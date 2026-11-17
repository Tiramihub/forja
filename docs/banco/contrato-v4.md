# Contrato binario versión 4: qué cambia (fase 15, ADR-0061)

Resultados sobre datos pasados. Todo con datos anteriores al corte del holdout; no se abrió ningún
holdout.

## Qué es el contrato 4

| Cambio | Dónde |
|---|---|
| Tasa base por hora: se calcula solo con las barras cuya entrada cae en las mismas horas del servidor que las de la regla, ponderadas por la parte de sus contratos de cada hora (mismo lado). Lo exigido sigue siendo el mayor entre el equilibrio y esa base | `core/binarias/__init__.py`: `medir_v4`, `hora_de_entrada` |
| Sin huecos: el contrato solo vale si desde la barra de la señal (*t*) hasta la de vencimiento (*t+N*) las marcas de tiempo van seguidas a la distancia de la temporalidad (cuenta también el salto de la señal a la entrada: una señal del viernes que entra el domingo es una señal de 48 horas). Los descartados se cuentan (`huecos`) | `hay_hueco`, `resultados(..., sin_huecos=True)` |
| Tasa base también por el signo de la barra de la señal (control de reversión de una barra, tipo ADR-0005): la barra *t* cerró a favor, en contra o plana respecto al lado del contrato; la base pondera por los contratos de la regla en cada celda hora × signo. `base_hora` guarda la antigua (solo por hora) | `Estratos`, `estratos`, `medir_v4` |
| Una dirección: `cb.descubrir(..., direcciones=(1,))` mide solo ese lado; `medir_v4` ya mide un lado | `core/binarias/campana.py` |
| El examen del holdout quita los contratos de barras anómalas (y los huecos), como la campaña | `medida_examen` en `core/flujos/binarias.py` |

**Versión.** El contrato lleva versión (`CONTRATO_3`, `CONTRATO_4`; el 3 es el valor por defecto en
todo). Con el 4: la huella de la campaña la incluye (como ya hacía con el 3), la carpeta de una
regla (`binaria-<hash>`) y los `params` de su prueba (`binaria.contrato`) la llevan, y `binaria.json`
guarda `contrato`, que el examen lee. Con el 3 nada de eso cambia: mismas carpetas, mismos hashes,
mismas pruebas. La medida v4 es `MedidaV4` (añade `huecos` y `contrato`). CLI: `--contrato 3|4` en
`forja binaria` y `forja binarias`.

**El seguimiento sigue con el 3.** `forja seguimiento` no se ha tocado en su medida y da exactamente lo
mismo que antes (ver abajo). `nuevo_seguimiento` se niega a congelar una regla medida con el 4: no se
mezclan dos medidas en una misma prueba de Wald. El bloqueo es provisional: se habilita cuando haya candidatas del banco, y entonces se decide lo
exigido de la prueba de Wald.

**Sobre la versión.** La tasa base por signo se añadió al contrato 4 después de escribir lo anterior:
la versión sigue siendo «4» porque aún no se ha medido nada del banco con él. Las cifras de la
campaña entera de abajo son de la versión anterior del 4 (solo por hora, continuidad de *t+1* a
*t+N*) y no se repiten; con la base por signo lo exigido sube en más filas. Además, `medir_v4` y
`estable` rechazan resultados que no vengan de `resultados_de(m, v, "4")`.

## Cuánto cambian las cifras anteriores

### AUDNZD M5 (descubrimiento y confirmación, sin holdout)

Misma regla, largo a 3 barras, pago del 80 %:

| Tramo | Contrato 3 | Contrato 4 |
|---|---|---|
| Descubrimiento | 1305 / 2182 = 59,81 %, base 49,71 %, p 3,31e-5 | 1303 / 2178 = 59,83 %, base 53,25 % (solo por hora 49,70 %), p 3,13e-5 (40 descartados por hueco) |
| Confirmación | 971 / 1619 = 59,98 %, base 49,95 %, p 1,81e-4 | 971 / 1618 = 60,01 %, base 51,55 % (solo por hora 49,92 %), p 1,62e-4 (73 descartados por hueco) |

Unos pocos contratos menos por tramo (4 y 1). La base nueva (por hora y por signo de la barra de la
señal) es de 53,3 % en el descubrimiento y 51,6 % en la confirmación, frente a 49,7 % y 49,9 % de la
base solo por hora: de 3,5 y 1,6 puntos, es lo que AUDNZD «compra» por apostar al alza tras una barra
grande a la baja (reversión de una barra). Lo exigido sigue siendo el equilibrio (55,6 %): la base
no lo supera, así que AUDNZD no cambia (p 3,1e-5 y 1,6e-4).

### La campaña entera con el contrato 4

**Aviso:** esta comparación se hizo con la continuidad de *t+1* a *t+N* (la primera versión del
contrato 4, antes de contar también el salto de la señal a la entrada) y **no se repite**. Con la
continuidad desde *t* se descartan algo más de contratos (en AUDNZD, 40 en vez de 10 en el
descubrimiento); lo demás de esta sección es de aquella versión.

Los patrones de la fase 9 sobre los mismos datos, midiendo todavía los dos lados (para poder
compararla con la anterior; la «una dirección» es para las señales del banco). Huella
`74287747482ca43a`, 6614 s en paralelo con otras cargas. Almacén y registro temporales, fuera del
repositorio.

| Etapa | Contrato 3 | Contrato 4 |
|---|---|---|
| Contratos mirados | 25 054 | 25 054 |
| Hipótesis | 27 (más 3 parejas) | 27 (más 3 parejas) |
| Confirmadas | 1 | 1 |
| Con rendimiento positivo | 1 | 1 |

- La confirmada es la misma, AUDNZD M5: en confirmación 60,0 % (1618) con q = 0,0048 (con el 3,
  0,0054).
- Cambia el número de contratos en 11 244 de las 25 054 filas (45 %): siempre a la baja, de media
  17 menos por fila y hasta 4826 menos. Son los contratos que cruzaban un hueco (sobre todo el fin de
  semana) y, de rebote, los que el no solape reordena.
- Lo exigido sube en solo 9 filas (hasta 2,6 puntos) y no baja en ninguna. Con patrones que no
  dependen de la hora, la tasa base por hora casi no cambia nada. Importará con reglas del banco que
  entren a una hora fija.
- Una hipótesis cambia: sale `NZDUSD M5 RSI > 70, corto, 3 barras` (q de descubrimiento 0,046, ya al
  borde) y entra `GBPNZD M5 barra grande al alza, corto, 3 barras` (q 0,049, también al borde).
  Ninguna de las dos se confirma. Son entradas y salidas por el umbral q < 0,05, no un cambio de
  fondo.

## Pruebas

`tests/unit/test_contrato_v4.py`: una regla que solo entra a una hora con deriva no supera lo
exigido solo por la deriva (v3 la da por buena, p < 1e-3; v4, p > 0,05); la ponderación a mano
(0,75·0,7 + 0,25·0,5 = 0,65); el viernes que se liquidaría el domingo queda fuera; los huecos se
cuentan; un solo lado sin medir el inverso; el examen con spread anómalo (datos sintéticos); la
versión en la identidad (carpeta, registro, campaña, examen). Seguimiento con alfa y tope:
`tests/unit/test_seguimiento_alfa_tope.py`.

## El seguimiento de AUDNZD, antes y después

`uv run forja seguimiento` antes de cambiar nada y después de los tres commits: salida idéntica,
`AUDNZD M5 largo a 3 barras: en curso, 8 contratos desde 2026-11-06, acierto 75.0 % (sin ventaja
55.6 %, con ventaja 60.0 %); 3 fuera por spread anómalo`. `seguimiento.json` igual en todo salvo el
campo `actualizado`.

## Lo que no se ha hecho

- La campaña sobre grafos del banco y su matriz (otro trabajo).
- No hay prueba del contrato 4 sobre el holdout real (a propósito).
