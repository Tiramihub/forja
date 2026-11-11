# ADR-0050: el clasificador HMM, propio y con memoria finita

**Fecha:** 2026-11-11. **Estado:** aceptada (respuesta 3 del plan de la fase 7; cambia §10).

**Contexto.**
- §10 pedía para la v2 del régimen un modelo oculto de Markov con `hmmlearn`, reentrenado en
  ventana creciente y usado en modo filtrado (algoritmo forward), nunca suavizado.
- La respuesta 3 del plan de la fase 7 eligió una implementación propia en NumPy, con `hmmlearn`
  solo como oráculo de las pruebas. Al instalarlo, `hmmlearn` 0.3.3 no tiene paquete para
  Python 3.14 en Windows: habría que compilarlo con MSVC.
- El EA tiene que dar el mismo estado que el motor. Un forward desde la primera barra depende de
  dónde empiece cada uno, y el EA no empieza donde el motor.

**Decisión.**
- **Implementación propia** (`core/regime/hmm.py`), en NumPy y Numba: HMM gaussiano con covarianza
  diagonal sobre el retorno y la volatilidad (raíz de la media de los retornos al cuadrado de
  «ventana» barras), estandarizados con la muestra de entrenamiento. Baum-Welch con un arranque
  determinista (los estados empiezan en los cuantiles de la volatilidad) y los estados ordenados
  de menos a más volátil.
- **Filtrado con memoria finita:** el estado de la barra t es el más probable del forward
  arrancado en π en la barra t − «memoria» + 1. Nunca se suaviza. Con la memoria fija, el motor y
  el EA dan lo mismo empiecen donde empiecen (como el Supertrend, ADR-0038). Las sumas van en el
  mismo orden en los dos.
- **Sin modelo congelado**, ventana creciente (cada «reentreno» barras, con todas las anteriores);
  **congelado** (ADR-0043), el mismo modelo en el motor y en el EA. Nodo `filtro.regimen_hmm`.
- **El oráculo** de las pruebas es otra implementación, directa y en espacio logarítmico, más
  casos a mano y la recuperación de un HMM conocido; no `hmmlearn`.

**Consecuencias.**
- Sin dependencias nuevas. El estado y su probabilidad se calculan una vez por mercado (el
  optimizador los reutiliza): unos 15 s en ventana creciente sobre 50.000 barras y 0,2 s con el
  modelo congelado.
- Familia de golden `regimen_hmm` y referencia 43 con paridad real.
