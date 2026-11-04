# ADR-0029 — El SAR del motor es el que ve un EA, no el de un cálculo de una pasada

Fecha: 2026-11-04 · Estado: aceptada (respuesta 8 del plan de la fase 3: el motor cambia si rompe
la paridad, con su ADR). Adrián la revisa al leer el cierre de la fase.

**Contexto.**
- La fase 1 ajustó `_sar` hasta dar los valores del `iSAR` nativo con error < 1e-6. Esos valores
  salieron de un script, que calcula toda la historia de una pasada.
- El golden de la fase 3 midió el `iSAR` dentro del Strategy Tester, donde se calcula barra a
  barra, como en vivo: **XAUUSD H1, enero a junio de 2025, 21 barras de 2.888 distintas**.
- La causa es la barra siguiente a un giro. En una pasada, MT5 comprueba el giro con un tope que
  no incluye la barra del giro. Barra a barra, sí la incluye. Ejemplo, 2025-03-28 15:00 UTC: el
  motor giró con el máximo 3085,68 frente al tope 3085,60, y MT5 siguió en 3086,77.
- Medido con las dos reglas sobre los dos conjuntos:

| Regla | Script, Dukascopy 2023-2024 | Tester, MetaQuotes 2025 |
|---|---|---|
| La de la fase 1 | 0 distintas | 21 distintas |
| Barra a barra | 283 distintas | **0 distintas** |

**Decisión.**
- `_sar` usa la regla de barra a barra: la que ve un EA al decidir, en el tester y en vivo. Es la
  que importa para la paridad, y además es más simple: desaparece el segundo tope.
- El golden del SAR pasa a ser el del tester (`tests/paridad/familias/sar.json`). Sale del golden
  de indicadores por script, que queda con 14.
- `MOTOR_VERSION` sube: cambian los resultados de las estrategias con SAR. Las que no lo usan dan
  exactamente lo mismo.

**Consecuencias.**
- Un backtest con SAR anterior a esta versión no es comparable con uno nuevo. Las estrategias con
  SAR hay que volver a pasarlas. El manifiesto dice con qué motor se hizo cada una.
- En vivo y en el tester, las barras calculadas al adjuntar el EA siguen siendo las de una pasada.
  Solo cuentan para calentar: el SAR se resincroniza en cada giro y las decisiones usan barras
  nuevas.
- Puede pasar lo mismo con otros nodos de MT5 con estado. El golden de la fase 3 los mide todos en
  el tester y no ha encontrado otro.
