# ADR-0057: la fase 11, de la medida al bróker

**Fecha:** 2026-11-12. **Estado:** aceptada (plan de la fase 11, aprobado con todas las propuestas).

**Contexto.**
- En la fase 10 se confirmó «AUDJPY jueves» con un 63 % de acierto, y era un artefacto. Entraba en
  la barra del rollover, con el spread 2,4 veces el normal y abierto más por un lado: el precio
  medio quita la parte simétrica del rollover, pero no la asimétrica.
- AUDNZD M5 superó su examen del holdout sobre el precio medio de Dukascopy, con un pago supuesto
  del 80 %. Su holdout ya está gastado: lo único limpio que queda son los datos que lleguen después.

**Decisión.**
- Se añade la **fase 11** a §15.
- **Barra anómala:** la que tiene un spread más de 2 veces la mediana de las medianas diarias del
  spread en los 20 días anteriores (solo mira hacia atrás). **Cambio al implementarla** (aprobado
  por Adrián): el plan decía «la mediana de la misma hora», pero el rollover pasa cada día a esa
  hora y se compararía consigo mismo, así que nunca saldría anómalo. Con la referencia diaria se
  marcan entre el 1 % y el 6 % de las barras, casi todas en el rollover y en las noticias.
- La campaña binaria (contrato versión 3) no cuenta los contratos que entran o vencen en una barra
  anómala. `forja binaria` da la medida con y sin esos contratos, y marca como sospechosa la regla
  con más del 20 % de contratos afectados. La campaña spot solo los marca.
- **Seguimiento hacia delante:** una regla binaria se congela en la fecha de su última barra y se
  mide solo con los datos posteriores. El veredicto lo da una prueba secuencial de Wald fijada al
  congelar: el punto de equilibrio frente al 60 %, con un 5 % de falsos positivos, un 20 % de
  falsos negativos y un tope de 800 contratos. Cada actualización queda en el registro (tramo
  «adelante»).
- **Comparación con el bróker:** Forja lee el historial de operaciones que Adrián exporta de su
  bróker (CSV con un mapa de columnas) y lo compara con el M1 de Dukascopy. Leer un fichero
  exportado no es conectarse al bróker: Forja sigue sin ejecutar contratos ni conectarse a ningún
  bróker de binarias (ADR-0056).

**Consecuencias.**
- §15 y §16 marcan el cambio. La campaña binaria v3 es otra campaña, con otra huella, y lo que mira
  suma a la N.
- El seguimiento es lento a propósito: para AUDNZD M5, unos 11 meses. Una prueba que se mira cada
  semana sin corrección acabaría «superando» con cualquier regla.
- El tramo «adelante» es nuevo en el registro: no es descubrimiento, ni confirmación, ni holdout.
