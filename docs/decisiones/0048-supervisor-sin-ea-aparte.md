# ADR-0048: el supervisor de cartera, en cada EA y con el kill switch compartido

**Fecha:** 2026-11-10. **Estado:** aceptada (cambia la respuesta 3 del plan de la fase 6).

**Contexto.**
- La respuesta 3 del plan de la fase 6 proponía un EA supervisor que calculase el régimen y el
  drawdown de la cuenta y diese permiso a cada bot por variables globales del terminal.
- Al aterrizarlo: el Strategy Tester corre **un EA cada vez**. Un EA supervisor que da permisos a
  otros no se puede comprobar con la paridad real, justo en lo que protege la cuenta. Además, cada
  bot opera su propio activo, y el supervisor tendría que calcular el régimen de activos de otros
  gráficos.

**Decisión.**
- **Encendido por régimen en cada EA.** El supervisor (`core/portfolio/supervisor.py`) le pone a
  cada estrategia un `guardian.pausa_regimen` según su estilo (el de su huella): tendencia solo en
  tendencias; reversión en rangos y reversivo; híbridas en todo menos el choque. Cada EA calcula el
  régimen de su activo, como ya hacía, con la paridad comprobada (fase 5).
- **Reparto por estilo** (40 % tendencia, 40 % reversión y 20 % híbridos por defecto), dividido
  entre las estrategias de cada estilo, como pesos del portafolio.
- **Kill switch compartido.** `guardian.kill_switch` guarda su estado (el máximo de la equity, el
  escalón, si está detenida) en variables globales del terminal con el **número de la cuenta**, no
  con el número mágico: todos los EA de Forja de la cuenta lo comparten. Así se cumple lo que pedía
  la respuesta 3 (una sola lectura del drawdown de la cuenta, por variables globales) sin un EA
  aparte.
- El estudio de portafolio compara la cartera supervisada con la misma sin supervisar y deja las
  estrategias supervisadas listas para exportar.

**Consecuencias.**
- Todo lo que hace el supervisor tiene paridad real (refs. 21 y 23 para el régimen, 42 para el
  kill switch). Sin un EA más que puede caerse.
- En el estudio, el kill switch de la cartera se aplica por días sobre la equity del conjunto; el
  EA lo mira en cada barra con la equity real de la cuenta.
