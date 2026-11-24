# ADR-0065: segunda campaña spot en D1 con pocas hipótesis; referencia de signo al azar; la escalera pasa a la fase 19

**Fecha:** 2026-11-23. **Estado:** aceptada (Adrián la aprobó el 2026-11-23, con el plan de la fase 18). Segunda versión tras la auditoría.

**Contexto.**
- La fase 17 (ADR-0062, ADR-0063) cerró con 0 candidatas de 416 reglas técnicas en H1: los costes se
  comían la ganancia y la corrección por 416 pruebas no dejaba pasar efectos pequeños. Adrián decidió
  no abrir la confirmación, que sigue limpia.
- ADR-0062 decía que sin P1 no hay fase 18 («escalera y reto») y que el objetivo se replantea con
  Adrián. Adrián pide preparar una segunda campaña con la dirección propuesta tras la fase 17.
- La referencia de ADR-0005 conserva la dirección y la duración de cada posición y solo mueve la
  entrada. Para una regla de tendencia de dos lados, cuya ventaja está en la dirección, esa
  referencia gana casi lo mismo que la regla y la prueba no tiene potencia.

**Decisión.**
- La **fase 18** pasa a ser una segunda campaña spot en D1: 7 hipótesis con razón económica publicada
  antes de 2018, cada una medida como **una cartera** de su universo (como una cuenta, hasta 10
  miembros, ADR-0063), con el método de la fase 17 (contraste por bloques, calibración por el umbral,
  todo opcional, una sola hipótesis elegida por Adrián antes de confirmar). Plan:
  `docs/plan-fase-18.md`.
- **Amplía ADR-0005:** para las reglas de dos lados cuya ventaja es la dirección, la referencia es
  **la misma posición con el signo al azar**, pagando los mismos costes. Para las reglas de un solo
  lado sigue la referencia de ADR-0005 (en D1, estratificada por trimestre y día de la semana) y el
  control de beta. Comprar y mantener se informa siempre, como descriptivo.
- **P1-a es la puerta principal** (una cuenta de fondeo que cobre) y tiene que pasar con el swap de la
  ficha y con swap cero, porque no hay swap histórico. P1-b (el millón) solo se mira si P1-a pasa.
- La antigua fase 18 («escalera y reto») pasa a ser la **19**, y la antigua 19 («operación») la
  **20**, con las mismas condiciones: sin P1-a no hay fase 19.
- El carry queda fuera mientras no haya tipos de interés históricos aprobados por Adrián.

**Cambio (2026-11-23, aprobado por Adrián antes del registro previo).** La referencia de H1–H5
deja de ser la moneda al 50 % y pasa a ser la **rotación**: el calendario de posiciones de la regla,
con sus signos y duraciones, desplazado en bloque un número de días al azar. La moneda no conserva
los días que la regla pasa larga frente a corta, y con deriva la regla le ganaba sin saber nada
(7 % de rechazos a 0,01 con señales barajadas); la rotación cumple el criterio en los cuatro nulos
sintéticos y detecta mejor un efecto real (92 % frente a 62 %). Detalle en `docs/plan-fase-18.md`
§3b.

**Consecuencias.**
- §15 de la especificación marca el cambio, y ADR-0005 lleva una nota que remite aquí.
- La probabilidad de pasar P1-a es baja (del orden del 5 % o menos) y P1-b es prácticamente
  inalcanzable con estas hipótesis; está dicho en el plan antes de medir.
- La fecha de ADR-0062 para replantear el objetivo (2027-02-28 sin ninguna estrategia que cumpla
  P1) sigue en pie.
- Si la fase 18 tampoco da nada, el siguiente paso no es otra campaña parecida sino replantear con
  Adrián qué se busca (otros datos, otros mercados o dejar el spot).
