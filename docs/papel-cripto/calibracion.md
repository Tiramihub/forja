# Calibración del veredicto del papel cripto (antes de congelar)

2026-11-24. Guiones: `calibracion.py` (rotación) y `calibracion_alfa.py` (alfa). Universos
sintéticos de 10 monedas con la configuración del papel.

- **Nulo:** sin memoria en el signo, con deriva constante (±100 % anual), colas gordas (t con 3
  grados), volatilidad en racimos (GARCH) y correlación de 0,8.
- **Con tendencia:** regímenes de ±100 % anual que duran de 100 a 250 barras.

| Veredicto | Mirada | Nulo: rechaza a 0,01 | Nulo: rechaza a 0,05 | Con tendencia: a 0,01 | Con tendencia: a 0,05 |
|---|---|---|---|---|---|
| Rotación (el del plan) | 52 semanas | 0,0 % | **7,5 %** (pasa de 5 %) | 0,0 % | 12 % |
| | 104 semanas | 0,0 % | 5,0 % | 0,0 % | 12 % |
| Alfa frente a comprar y mantener | 52 semanas | 0,5 % | 2,5 % | 4 % | 4 % |
| | 104 semanas | 0,0 % | 2,0 % | 2 % | 4 % |

**Qué dice:**
- **La rotación no cumple el criterio a las 52 semanas** a 0,05 (7,5 %). A 0,01, que es el umbral que
  el plan usa en esa mirada, rechaza el 0 %.
- **El alfa cumple los dos criterios** en las dos miradas.
- **La potencia es muy baja con los dos.** Con regímenes de tendencia como estos, K1 tiene un Sharpe de
  alrededor de 0,3–0,5 neto: en dos años no se distingue del azar.

Resultados sobre datos pasados.
