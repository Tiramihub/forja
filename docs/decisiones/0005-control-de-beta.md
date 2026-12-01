# ADR-0005 — Control de beta obligatorio

Fecha: 2026-10-26 · Estado: aceptada

**Contexto.** En las notas 75-87 del vault, casi todas las ventajas "demostradas" de
HobbieCode y Techain eran deriva del activo: compras en oro o Nasdaq durante 2020-2026.
Por ejemplo, el "75 % de acierto" del SuperTrend en oro a 68 días era la tasa base de
comprar cualquier día. La especificación original compara con entradas al azar, pero no
dice cómo estratificarlas.

**Decisión.**
1. Las entradas al azar se estratifican **por trimestre y por hora del día** de la entrada
   real. Llevan la misma dirección, la misma distancia de stop y objetivo y la misma salida
   por tiempo (como en la nota 86).
2. En las estrategias de un solo lado se añade **"entrar todos los días a la misma hora"**
   (la hora mediana de las entradas reales) con las mismas salidas.
   - La regla debe ganarle con t ≥ 2 en el total y ser positiva en el tramo fuera de
     muestra.
   - Si no lo consigue, el veredicto es "deriva del activo", aunque pase lo demás.
3. Siempre se informa del **espejo** (la misma regla del otro lado) y del reparto por lado.
4. El Quant Lab muestra siempre, junto al acierto de una señal, la tasa base incondicional
   al mismo horizonte y a la misma hora.
5. La calibración incluye una **deriva plantada**: con una serie con tendencia, una regla
   sin ventaja debe salir rechazada.

**Consecuencias.** Es un requisito de diseño del motor desde la Fase 1: tiene que poder
simular en lote, vectorizado, entradas arbitrarias con la misma maquinaria de salida que
la estrategia.

> **Cambio (ADR-0066, 2026-11-24):** para las reglas con la hora fija cuya ventaja está en el signo
> (el fixing de Londres de la fase 19), la referencia son los signos barajados entre días dentro de
> cada activo, con los mismos costes; la calibración tiene que mostrar que no es anticonservadora.

> **Cambio (ADR-0065, 2026-11-23):** para las reglas de dos lados cuya ventaja es la dirección, la
> referencia es la misma posición con el signo al azar, pagando los mismos costes. Para las de un
> solo lado sigue esta referencia (en D1, por trimestre y día de la semana) y el control de beta.

> **Cambio (ADR-0073, 2026-12-01):** este veto decide el veredicto de **dinero propio**. En el de
> **fondeo** (solo reglas de un solo lado), el control de beta y los gemelos se publican sin vetar por
> rentabilidad. Su lugar lo ocupan los criterios de ADR-0073:
> - mejorar a los gemelos en el reto;
> - una t robusta sobre retornos diarios;
> - aguantar en los meses contrarios;
> - costes CFD con swap.
