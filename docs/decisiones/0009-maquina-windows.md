# ADR-0009 — El PC de Adrián es la máquina Windows

Fecha: 2026-10-26 · Estado: aceptada

**Decisión.** El PC (Windows 11, con MT5 ya instalado en `C:\Program Files\MetaTrader 5`)
se usa para tres cosas:
- la compilación con MetaEditor;
- el Strategy Tester para la paridad;
- las cuentas demo.

Un VPS Windows queda como opción para cuando haga falta tener la demo funcionando 24/5.

**Consecuencias.** La paridad no corre en la integración continua de GitHub, porque no hay
runner Windows con MT5. Se ejecuta a mano con un comando y su resultado se guarda como
artefacto.
