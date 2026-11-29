# Fase 23, paso 0: lo que dice el piloto

2026-11-29. Datos: `fijados.jsonl`, `triaje.jsonl` y `piloto.json` (sorteado antes del triaje); 60
fichas de Sonnet sin herramientas (`fichas/`) revisadas por Opus (`revision/`); análisis en
`paso0.py` y `paso0.json`. Todo con la convención y las reglas commiteadas antes de leer.

## Las cifras

- **Fijadas al commit:** las 1.097, todas con fecha. **430 tienen la última fecha antes de 2022.**
- **El triaje** deja 732 dentro y saca 365:

| Regla | Fuera |
|---|---|
| T6, pares informativos de otro activo | 116 |
| T8, ejemplos de librería | 71 |
| T1, creación de mercado o arbitraje | 50 |
| T3, modos configurables y señales | 32 |
| T7, confirmación propia de la entrada | 28 |
| T4, aprendizaje automático | 20 |
| T2, rejilla o DCA | 18 |
| T5, señales sociales | 17 |
| T9, gestión, no entrada | 13 |

- **Las anteriores a 2022 que quedan dentro (368):** Gekko 194, WolfBot 92, Zenbot 39, Jesse 38 y
  freqtrade 5. Freqtrade migró de interfaz en 2022 y su última fecha es casi siempre posterior.
- **Error del triaje** (medido en el piloto):
  - **saca mal 1 de 19:** un sistema de Superalgos descrito en su documentación con licencia Apache;
  - **deja dentro 7 de 41** que no son estrategias: clases abstractas, utilidades, una cartera 60/40.
    No sesgan nada: el agente las lee y devuelve cero fichas.
- **Las fichas del piloto: 57.**
  - **Montables con los nodos de hoy: 1** (de Gekko).
  - En duda: 2. Freqtrade: 0 de 24.
  - Extrapolado a las 732 de dentro, con pesos por plataforma: **unas 16, con un intervalo de 0 a 47.**
- **¿Mira el futuro?** 51 no y 6 en duda.
- **La revisión de Opus:** 42 de 57 fichas con alguna discrepancia. Casi todas son menores:
  omisiones en la descripción, ambigüedades no declaradas, mezclas de temporalidades. Ninguna cambia
  el «no montable» de las que lo eran. Pasa del umbral del 10 %, así que se revisarían todas (en el
  piloto ya se revisaron todas).
- **Las piezas que más aparecen:**
  - indicadores que no están (21): Choppiness, EWO, CTI, RMI, PMAX, Elder…;
  - el ROI escalonado (14);
  - el trailing en % o un stop que sube (12);
  - las opciones de salida de freqtrade: solo con beneficio e ignorar el ROI con señal.

  **Como único bloqueo,** ninguna llega a 30 estrategias extrapoladas: el ROI escalonado y el
  trailing aparecen 2 veces de 57 cada uno, unas 26.
- **Tiempo:** unos 2 segundos por prueba en M5 con base M1 de BTC (2017-2021). El cálculo no limita.
- **Potencia:** como se dijo antes, la confirmación del cripto (2,9 años) da un 27 % de potencia a un
  Sharpe de 1 para una sola hipótesis. **La puerta está cerrada: solo tabla.**

## El problema que destapa el piloto

- **El esquema de fichas y el generador de la fase 15 solo montan entradas.** La fase 15 medía
  binarias, que no tienen salida. En su esquema, `salida`, `stop` y `objetivo` son una frase de texto
  («no se usan en esta fase»). El generador spot de la fase 17 añade salidas, pero las suyas (ATR y
  tiempo), no las del autor.
- **Así, la vía determinista aprobada no puede medir ninguna estrategia con sus propias salidas.** En
  freqtrade, además, la salida es la mitad de la estrategia: el ROI, el stop, el trailing y las
  opciones de salida.
- **Los auditores no lo vieron,** y el plan lo daba por resuelto.

## Las tres salidas posibles

1. **Ampliar el esquema y el generador con salidas estructuradas,** como una fase corta con su ADR,
   antes de medir:
   - stop en %, ROI (de un tramo o escalonado, neto de comisiones), trailing en %, salida por señal
     con sus opciones y salida por tiempo;
   - los nodos que falten: objetivo en %, ROI escalonado y trailing en %.

   Es lo único que permite comparar con lo que dicen los autores. Desbloquearía sobre todo freqtrade
   (330 dentro), aunque cuántas no se puede saber bien con 24 fichas.
2. **Medir solo las entradas con una salida estándar** (la de la fase 17: stop y objetivo en ATR, o
   salida por tiempo). Se puede hacer ya con lo que hay, pero mide otra cosa, no lo que publica el
   autor: la tabla diría qué entradas tienen ventaja, sin compararlas con sus cifras.
3. **Cerrar la fase con el catálogo, el triaje y el piloto,** y medir solo las unas 16 montables (casi
   todas de Gekko) cuando haya salidas estructuradas.

**Las decisiones pendientes del plan:**
- la 7 (la confirmación): no, porque la puerta está cerrada;
- la 8 (las piezas): ninguna llega al umbral como único bloqueo. El bloqueo de verdad es estructural:
  las salidas.

Resultados sobre datos pasados: aún ninguno.
