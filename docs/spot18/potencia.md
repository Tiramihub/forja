# Tabla de potencia de la confirmación (fase 18, plan §6)

Fecha: 2026-11-24. Antes de abrir nada: sirve para que Adrián elija sabiendo qué puede salir.

## Sharpe real que hace falta para pasar P1-a (p < 0,01, una cola)

Aproximación: el contraste de la cartera contra su referencia se comporta como una prueba del Sharpe anual del exceso sobre la referencia, con estadístico ≈ Sharpe × √años. La referencia de rotación es la media de muchos desplazamientos, con poca varianza propia, así que el Sharpe que cuenta es casi el de la cartera frente a esa media.

| Años de confirmación | Pasa el 50 % de las veces | Pasa el 80 % de las veces |
|---|---|---|
| 4,2 | 1,14 | 1,55 |
| 5,0 | 1,04 | 1,42 |
| 5,8 | 0,97 | 1,32 |

Las divisas tienen de 4,2 a 5,8 años de confirmación y el oro unos 6 (`numeros.md`); la cartera de una hipótesis vive sobre todo en el tramo común, así que la fila de 4,2 a 5 años es la realista.

## Lo que dice la calibración (efecto plantado en el descubrimiento partido)

Fracción de veces que la cadena detecta el efecto a p < 0,01 (`calibracion.json`, 200 semillas):

| Hipótesis | Sharpe 0,5 | Sharpe 0,8 | Sharpe 1,2 |
|---|---|---|---|
| H1 | 10 % | 36 % | 78 % |
| H2 | 14 % | 35 % | 77 % |
| H3 | 9 % | 30 % | 65 % |
| H4 | 18 % | 53 % | 87 % |
| H5 | 15 % | 39 % | 79 % |
| H6 | 0 % | 0 % | 0 % |
| H7 | 0 % | 0 % | 0 % |

## Lectura

- **H1–H5:** en la calibración (mitades de unos 7 años), un Sharpe real de 0,5 (lo que da la literatura después de 2010) se detecta del 9 al 18 % de las veces y uno de 0,8 del 30 al 53 %. La confirmación es más corta (4 a 6 años), así que allí algo menos: hace falta un Sharpe real de 1,0–1,1 para pasar P1-a la mitad de las veces y de 1,3–1,5 para pasarla con seguridad.
- **H6 y H7:** la calibración no detecta ni un efecto de Sharpe 1,2 (0 %). Con los pocos datos de índices, su prueba no tiene potencia: elegirlas es casi seguro no pasar P1-a.

Resultados sobre datos pasados.
