# Fase 21: la convención de lectura (commiteada antes de leer ninguna fuente)

2026-11-24. La aplican el agente que escribe las fichas y el que las revisa. No cambia después de
leer.

1. **Dos lecturas razonables, no montable** (ADR-0061). Si una pieza (entrada, salida, stop, activo,
   temporalidad, sesión, umbral) admite más de una interpretación razonable, la ficha queda «no
   montable» con el motivo. No se elige la que parece mejor.
2. **Falta una pieza, no montable.** No se completa con valores típicos.
   - **Excepciones,** solo estas tres, escritas aquí antes de leer:
     - sin stop declarado → sin stop (solo la salida de la regla);
     - sin sesión declarada → todas las horas;
     - sin dirección explícita pero con la simétrica obvia escrita por el autor («al revés para
       ventas») → los dos lados.
3. **Sin temporalidad declarada:** se mide en todas las que el almacén tiene para ese activo (M5, M15,
   H1 y D1), y cada una cuenta como una prueba.
4. **Sin activo declarado:** «forex» sin más → los pares del almacén; «cripto» sin más → BTC y ETH.
   Cada activo es una prueba.
5. **Parámetros:** los del autor, exactos. Si da un rango, no montable (son varias reglas). Si da
   «por ejemplo X», X.
6. **Solo nodos que ya existen.** Si una pieza necesita un nodo que no hay, no montable, y se cuenta
   la pieza.
7. **Fecha de publicación:** la de la versión con los parámetros que se miden; si hay duda, la más
   tardía.
8. **Lo que dice:** se copia la promesa tal cual (cifra, periodo, activo, apalancamiento). Sin cifra,
   «sin cifra».
9. **Binarias:** solo vencimientos de 30 minutos o más; las de menos se cuentan y no se miden.
10. **Una sola variante por estrategia.** Si el autor da varias, cada una es una ficha y una prueba.
