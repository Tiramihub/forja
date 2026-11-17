# ADR-0061: la fase 15, banco de reglas y campaña binaria

**Fecha:** 2026-11-15. **Estado:** aceptada (Adrián aprobó el plan de la fase 15 el 2026-11-15).

**Contexto.**
- Solo se han medido diez reglas completas, a mano, y con la medida válida de la fase 14 las 26
  parejas salen rechazadas. La única regla confirmada es binaria (AUDNZD M5).
- Una binaria solo necesita la señal de entrada. Es lo más rápido de medir a escala.
- La auditoría del plan encontró cuatro debilidades en el contrato binario de ADR-0056 y ADR-0057
  cuando se usa con reglas completas en vez de patrones de una barra.

**Decisión.**
- Se añade la **fase 15** a §15: el banco de reglas piloto y su campaña binaria. La campaña spot
  del banco es la fase 16 y la escala, la 17, cada una con su plan y su ADR.
- **Banco de reglas:** reglas de repositorios públicos con licencia abierta (clonados, sin cuenta,
  sin compilar ni ejecutar nada) y de un PDF, escritas como fichas por un modelo, revisadas todas
  contra su fuente por otro, y convertidas en grafos de señal por un generador determinista. Las
  decisiones de qué es la misma regla, qué es ambiguo y qué se queda fuera se registran antes de
  medir.
- **Contrato binario, versión 4** (cambia ADR-0056 y ADR-0057):
  - la tasa base se calcula con las barras de las mismas horas del servidor en que entra la regla;
  - un contrato solo vale si no falta ninguna barra entre su entrada y su vencimiento;
  - cada señal del banco se mide solo en su dirección;
  - el examen del holdout excluye los contratos de barras con spread anómalo, como la campaña y el
    seguimiento.
- **La matriz de pruebas se fija antes de medir:** las combinaciones con menos de 1500 contratos en
  el descubrimiento (contados solo con las señales) no se miden.
- **Fecha de publicación:** una confirmación en un tramo que la regla pudo ver al publicarse se
  marca contaminada y no cuenta.
- **Candidatas:** el umbral del examen se divide entre las candidatas examinadas; como mucho cinco
  seguimientos nuevos, con la quinta parte del nivel de error y un tope de 1500 contratos.
- Activos de la campaña: los 28 pares de divisas y el oro. Temporalidades: M5 y M15.

**Cambios tras la auditoría del código (2026-11-16), antes de medir nada.**
- La tasa base del contrato 4 se estratifica por hora **y por el signo de la barra de la señal**
  respecto a la apuesta (a favor, en contra o plana): apostar contra la barra anterior acierta
  entre el 51 y el 54 % sin ninguna regla, y lo exigido tiene que descontarlo (control del tipo de
  ADR-0005).
- Un contrato solo vale si no falta ninguna barra desde la barra de la **señal** hasta el
  vencimiento.
- Una confirmación contaminada solo da una candidata si el tramo posterior a la publicación tiene
  300 contratos o más con p < 0,05 dividido entre las hipótesis contaminadas con tramo posterior,
  y la confirmación no la contradice. La corrección entre hipótesis no incluye las contaminadas.

**Consecuencias.**
- §15 marca el cambio (las binarias y el seguimiento solo se describen ahí y en §16).
- Las medidas binarias hechas con el contrato anterior no son comparables con las nuevas; antes de
  cambiarlo se reproducen las cifras de la campaña anterior y de AUDNZD, y se dice cuánto cambian.
  El seguimiento de AUDNZD, ya congelado, sigue con su contrato.
- Si la campaña no confirma nada, ese es el resultado.
- **Cambio (Adrián, 2026-11-16):** el mínimo de 50 reglas montables deja de cerrar la fase: se
  intenta llegar a 50 con una fuente más y, si no se llega, se mide lo que haya.
