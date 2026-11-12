# ADR-0056: la fase 10, opciones binarias medidas sobre el precio medio

**Fecha:** 2026-11-12. **Estado:** aceptada (plan de la fase 10, aprobado con todas las propuestas).

**Contexto.**
- Forja es una plataforma de bots de MetaTrader (§1). Adrián opera opciones binarias a diario.
- La campaña de la fase 9 confirmó 260 efectos que el spread se come al contado. Los de más
  acierto eran artefactos del bid en el rollover; los reales aciertan entre el 52 % y el 55 %.
- Una opción binaria no paga spread: paga un porcentaje fijo si acierta la dirección al
  vencimiento. Con un pago del 80 %, el punto de equilibrio es acertar el 55,6 %.

**Decisión.**
- Se añade la **fase 10** a §15. Forja **mide** contratos binarios (dirección, vencimiento en
  barras y pago): nunca los ejecuta ni se conecta a un bróker de binarias (§16).
- La radiografía y la campaña miden los retornos sobre el **precio medio** (bid + ask) / 2. Las
  señales siguen saliendo de los grafos sobre el bid, como en el EA.
- Un contrato entra en la apertura de *t + 1* y se liquida al cierre de *t + N*, sobre el precio
  medio. Un empate es una pérdida. Su prueba es binomial a una cola frente al mayor de el punto de
  equilibrio y el acierto de entrar en todas las barras del mismo lado (la tasa base, idea del
  ADR-0005). Cuenta cada encendido de la señal, no cada barra.
- La campaña binaria usa el descubrimiento, la confirmación y la corrección de la fase 9 (ADR-0054).
  Las combinaciones de dos patrones se forman con hipótesis del descubrimiento y se confirman en el
  tramo siguiente, como cualquier hipótesis.

**Consecuencias.**
- §1 y §16 marcan el cambio. Los patrones de la campaña pasan a la versión 2 (otra campaña, otra
  huella; lo que mire suma a la N).
- Los datos son los de Dukascopy, no la cotización de cada bróker de binarias: el acierto es una
  aproximación, y el bróker puede liquidar a un precio algo distinto.
