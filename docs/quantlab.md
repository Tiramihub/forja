# Quant Lab de indicadores

Qué pasa después de una señal, siempre frente a la tasa base del activo (§5, ADR-0005, ADR-0019).
El código está en `core/quantlab/` y el flujo, con el registro, en `core/flujos/quantlab.py`.

Forja no promete rentabilidad: el Quant Lab enseña lo que pasó, con su tasa base y su N, no lo que
va a pasar.

## Uso

```
uv run forja quantlab estrategia.json --puerto senal_largo --data XAUUSD
uv run forja quantlab estrategia.json --puerto rsi_bajo --puerto cruce --modo votos --minimo 2 --data XAUUSD
uv run forja inversa estrategia.json --puerto cruce --data XAUUSD --marca 2024-03-04T10:00:00Z --marca ...
```

Desde la API son trabajos de tipo `quantlab` e `inversa` (`POST /api/trabajos`), con las mismas
opciones. `POST /api/quantlab/puertos` da los puertos de señal de un grafo y
`POST /api/quantlab/recrear` devuelve la estrategia de «Recrear como EA»; con `estrategia_origen`, la
guarda como una estrategia nueva del mismo proyecto.

## Qué mide

- **La señal** se ve al cierre de t y se entra en la apertura de t + 1, como en el motor. El retorno
  a h barras sale al cierre de t + h, con el signo de la dirección.
- **Cuenta cada encendido** de la señal, no cada barra en que sigue encendida: las barras de una
  racha no son señales independientes (revisión del cierre de la 5a).
- **Horizontes:** 1, 5, 10 y 20 barras (`--horizontes` los cambia).
- **Tasa base:** el retorno de todas las barras del activo a la misma hora del bróker, con el peso
  de las horas de la señal. La ventaja es la media de la señal menos la de la base, y lo mismo con
  el acierto.
- **Contra el azar:** una permutación con señales al azar del mismo número por hora (la misma
  frecuencia, dirección y horas). p = (1 + nº de medias del azar ≥ la observada) / (1 + N).
- **Corrección:** Šidák por las variantes de la familia del indicador y por los horizontes, sobre
  el horizonte con el valor p más bajo **dentro de muestra**, que es el del veredicto. Fuera de
  muestra solo confirma.
- **MAE y MFE** en el horizonte más largo, en ATR al entrar. Propuesta: stop en el percentil 75 del
  MAE de las ganadoras; objetivo en la mediana de su MFE.
- **Dentro y fuera de muestra:** el 70 % y el 30 % del tiempo anterior al corte. Cada tramo, cada
  año y cada régimen se comparan con la tasa base y con el azar **de su propio tramo**: si no, la
  tendencia del tramo pasaría por ventaja.
- **Por año** (los que tienen al menos 5 señales) y **por régimen** (los 7 estados). La
  estabilidad es la fracción de años en que la ventaja sobre la base es positiva.
- **Coste:** spread mediano al entrar más la comisión de ida y vuelta de la ficha, como fracción del
  precio.

## Veredictos (§10)

| Veredicto | Regla |
|---|---|
| sin_ventaja | Dentro de muestra, el valor p corregido no baja de 0,05 |
| sobreajustada | Significativa dentro de muestra, pero fuera el valor p no baja de 0,05 o la ventaja no es positiva |
| fragil | La ventaja sobre la base no se mantiene en al menos el 70 % de los años |
| fina | Se mantiene, pero la ventaja media no cubre el coste |
| real | Lo cumple todo |

**Edge Score** (0 a 100) = 100 × (1 − p corregido) × estabilidad × cobertura del coste, donde la
cobertura es la ventaja entre dos veces el coste, de 0 a 1.

## La N (respuesta 7 del plan)

Cada estudio y cada combinación de la ingeniería inversa es una prueba de selección `quantlab` en
una familia propia del indicador: el hash de («quantlab», familia del grafo, puertos). Repetir el
mismo estudio no suma, ni con más permutaciones; otra dirección, otros horizontes, otros puertos u
otro modo de fusión sí.

## Fusionador, ingeniería inversa y «Recrear como EA»

- **Fusionador:** varios `--puerto` se juntan con `--modo todas`, `alguna` o `votos`. La nota de
  diversidad es el número efectivo de señales independientes: (Σλ)² / Σλ² con los autovalores de la
  matriz de correlación de las señales.
- **Ingeniería inversa:** busca, en los parámetros optimizables del grafo, los que dan eventos de la
  señal más cerca de las marcas (F1, con `--tolerancia` barras de margen). Prueba como mucho
  `--presupuesto` combinaciones (Sobol, o la rejilla si cabe). Todas cuentan en la N.
- **Recrear como EA:** se queda con los nodos de los que depende la señal y añade una orden a
  mercado, un lote fijo de 0,01, un stop y un objetivo en ATR (los que propuso el MAE/MFE, o 2 y 3).
  El usuario completa el riesgo y las salidas en el lienzo.

## El holdout

El Quant Lab solo lee las barras anteriores al corte del activo (ADR-0003, ADR-0037). Las marcas de la
ingeniería inversa tampoco pueden caer después.
