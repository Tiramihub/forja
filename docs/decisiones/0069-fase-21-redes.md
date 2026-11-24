# ADR-0069: la fase 21 mide las estrategias de redes y las fuentes pendientes; la escalera pasa a la 22

**Fecha:** 2026-11-24. **Estado:** aceptada (Adrián la aprobó el 2026-11-24, con el plan de la fase 21). Segunda versión
tras la auditoría.

**Contexto.**
- Las fases 15 a 20 no encontraron ninguna ventaja que aguante los costes, la ejecución real y la
  confirmación. El papel de cripto corre hacia delante (ADR-0068).
- Adrián pide medir lo que prometen las redes sociales y los cursos, y no rendirse.
- Las condiciones de X y de Reddit prohíben el rastreo automático sin permiso, y sus API piden
  cuenta. Forja no rastrea sitios que lo prohíben ni crea cuentas.

**Decisión.**
- La **fase 21** empieza con un **paso 0**:
  - una convención de lectura commiteada antes de leer (dos lecturas razonables: no montable);
  - el recuento de las fuentes estructuradas;
  - 20 fichas piloto y la tabla de potencia.

  Si la potencia no llega al 50 % con un efecto realista, la fase se queda solo con la tabla
  descriptiva.
- **Las fuentes,** en un orden fijado antes de medir:
  1. lo que copia Adrián de X, Reddit, YouTube o sus cursos;
  2. las páginas web públicas que lo permitan, comprobadas sitio por sitio;
  3. *151 Trading Strategies* y QuantConnect, si encajan con los datos.

  X y Reddit nunca de forma automática. Los estudios de cripto de sección cruzada, fuera.
- **El entregable** es la tabla «lo que dicen / lo que da», con una marca de comparable, medida solo
  en el descubrimiento. Solo nodos existentes. Las binarias, solo con vencimientos de 30 minutos o más
  y con ejecución degradada.
- **La inferencia** solo para fichas publicadas antes de la confirmación de su activo:
  - spot, con el método de la fase 18;
  - binaria, con el de la fase 15;
  - cada una con su número de pruebas en el registro previo;
  - fecha de publicación la más tardía; lo posterior al corte del holdout, solo a seguimiento.
- La «escalera y reto» pasa a la **fase 22** y la «operación» a la **23**.

**Consecuencias.**
- §15 marca el cambio. Se reutilizan el banco de la fase 15 y el flujo spot de la fase 18.
- La lectura de cada sitio deja constancia de sus condiciones (como en la fase 16).
