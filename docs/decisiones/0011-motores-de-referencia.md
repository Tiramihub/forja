# ADR-0011 — Los motores del vault como referencia y oráculo

Fecha: 2026-10-26 · Estado: aceptada

**Contexto.** El vault tiene dos motores de backtest, `nota76/motor.py` y
`nota86/techain.py`, con sus `pruebas.py`. Ya están probados y usan el mismo modelo de
ejecución que pide la especificación:
- señal al cierre de la vela;
- precios bid y ask;
- stop primero si una vela toca stop y objetivo;
- control con entradas al azar;
- pruebas de recorte contra el lookahead.

**Decisión.** Forja no los copia. Se reescriben con la arquitectura de la especificación
(grafo, Numba, Parquet), pero se usan como **oráculo**: las reglas T12, T13 y T34 de la
nota 86, ejecutadas en Forja sobre los mismos datos, deben dar las mismas operaciones.
Esa prueba de regresión cruzada entra en la fase 1.

**Consecuencias.** Las lecciones ya aprendidas entran como pruebas desde el principio:
- la resolución de tiempo de pandas 3 (hay que forzar nanosegundos);
- las series sintéticas generadas desde un camino continuo;
- la noche de swap que no se cobra en una salida exacta a las 17:00 NY.
