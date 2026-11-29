# ADR-0072: la fase 23 añade las salidas de los autores (ROI escalonado, trailing en %, salida solo con beneficio) y el esquema de fichas 2; cambia ADR-0071

**Fecha:** 2026-11-29. **Estado:** aceptada (Adrián la aprobó el 2026-11-29, con `docs/plan-fase-23b.md`).
Segunda versión tras la auditoría.

**Contexto.**
- El paso 0 de la fase 23 mostró que el esquema de fichas y el generador de la fase 15 solo montan
  entradas: las salidas son texto.
- En freqtrade la salida es media estrategia: ROI, stop, trailing y opciones de la salida por señal.
- ADR-0071 solo admite una pieza nueva si es el único bloqueo de al menos 30 estrategias. Contadas por
  separado, ninguna lo es; contadas como «las salidas del autor», sí: 8 o 9 de 57 en el piloto, más de
  100 extrapoladas.

**Decisión.**
- **Cambia ADR-0071:** las salidas del autor cuentan como un solo paquete para el umbral de 30.
- **Nodos nuevos,** con su semántica fijada en el plan:
  - `salida.roi`: hasta 6 escalones por minutos desde la entrada, neto de la comisión de la ficha, y
    `mantener`;
  - `salida.trailing_pct`: dos distancias, la del stop inicial y la de después de activar;
  - `salida.senal_con_beneficio`.

  Regla de validación G18: minutos crecientes y pares apagados canónicos.
- **La semántica es la de §7 de la especificación,** no la del backtest de freqtrade:
  - el stop va primero, un hueco sale en la apertura y se usa la base M1;
  - el trailing se mueve con el cierre y actúa desde la barra siguiente.

  De freqtrade se toma el significado de los parámetros (`docs/bots23/lectura-freqtrade.md`, de su
  documentación estable). La comparación con lo que publican los autores lleva la marca «Forja es más
  prudente».
- **El control de beta** usa las mismas salidas: `simular_lote` aprende el ROI y el trailing en %.
- **El esquema de fichas 2** añade un bloque `salidas`. Es compatible con el 1, y la revisión sigue
  en su esquema 1.
- **Un generador nuevo,** `generar_spot_autor`, monta la entrada y las salidas del autor. El de la
  fase 15 sigue montando solo entradas (ADR-0061).
- **La paridad real de la familia** queda aparcada hasta que Adrián entre en MT5. Mientras tanto, los
  nodos van marcados «sin paridad real» y la exportación a EA avisa.
- **Nada cambia en lo que existe:**
  - los hashes, con cero grafos sin cargar;
  - las golden, las instantáneas y los grafos de las fichas de la versión 1;
  - `MOTOR_VERSION`.

**Consecuencias.**
- §5 de la especificación añade los nodos; §15 marca la parte B de la fase 23.
- La relectura se hace con una muestra nueva de 40 fichas de freqtrade. Con su cifra, Adrián decide si
  se leen las 330.
