# Auditores: quién revisa lo que propone el modelo principal

Regla: **nada de lo que propone el modelo principal se da por verificado hasta que lo revisa otro
modelo**, y lo que cambia la especificación lo sigue aprobando Adrián. Todo corre con la
suscripción de Claude Code (sin clave de API). Las definiciones están en `.claude/agents/`.

| Papel | Modelo | Cuándo entra | Qué entrega |
|---|---|---|---|
| Principal | el de la sesión (el más capaz) | Siempre | El plan, el código, la medida y la propuesta. No se audita a sí mismo |
| `auditor-hechos` | Haiku | Antes de dar por buena cualquier cifra, tabla o «está hecho» | Cada afirmación: confirmada, falsa o no comprobable, con la evidencia |
| `auditor-metodo` | Sonnet | Antes de tocar el motor, la validación o una medida; al cerrar cada fase | Por propuesta: aceptar, aceptar con cambios o rechazar. Busca lookahead, fugas del holdout, sesgo de selección y efectos secundarios |
| `auditor-diseno` | Opus | Solo en planes de fase y ADR, antes de que los lea Adrián | Contradicciones con la especificación, criterios que no se pueden comprobar, alcance que sobra y decisiones que son de Adrián |

## Cómo se usa

1. El principal escribe la propuesta en un fichero (un plan, un ADR, un informe) con las cifras y de
   dónde salen.
2. Lanza a `auditor-hechos` y a `auditor-metodo` en paralelo, cada uno con el encargo de **refutar**.
   Si es un plan o un ADR, también a `auditor-diseno`.
3. Lo que los auditores tumban se corrige antes de enseñárselo a Adrián. El documento lleva una
   sección «Auditoría» con lo que se encontró y lo que se cambió.
4. Si el principal y un auditor no se ponen de acuerdo, las dos posturas van a Adrián. No se elige
   en silencio.

## Límites de los auditores

- Solo lectura: no editan el repo ni hacen commits.
- No suman pruebas al registro, no abren holdouts, no operan, no tocan `D:\Cerebro`, no compilan ni
  ejecutan ficheros descargados.
- Un auditor no sustituye a la batería: `uv run pytest`, `ruff` y `mypy` siguen siendo obligatorios.

## Por qué modelos más pequeños

Un modelo distinto no comparte los puntos ciegos del que escribió la propuesta, y comprobar es más
fácil que proponer: un modelo pequeño puede repetir un `grep` o una cuenta sin fallar. El coste es
bajo (Haiku y Sonnet gastan mucho menos del plan que el principal). Lo que un auditor pequeño no
puede hacer es juzgar una decisión de diseño difícil: para eso está Opus, y al final, Adrián.
