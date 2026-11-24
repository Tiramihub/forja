# Fase 19, parte A: la ejecución real de las binarias y el examen de Tokio

2026-11-24. Plan: `docs/plan-fase-19.md` (aprobado por Adrián). Medida degradada commiteada en
`2fcb0ff`, antes de abrir nada.

**Ejecución degradada:** se entra 1 minuto tarde (en la apertura de la M1 siguiente) pagando medio
diferencial en contra, y el vencimiento se cuenta desde esa entrada. El equilibrio con pago del 80 %
es el 55,6 %.

## AUDNZD (`campana-momentum-senales-largo`, CALL de 3 barras M5, contrato 3)

Datos anteriores al corte (2022-11-13). Su holdout no se ha vuelto a mirar: el registro solo admite
una prueba del holdout por estrategia y activo, la 34622.

| Tramo | Precio exacto | Con retraso y medio diferencial |
|---|---|---|
| Descubrimiento | 60,6 % (2.424) | 45,0 % (2.394) |
| Confirmación | 60,5 % (2.002) | 43,2 % (1.962) |
| Todo | 60,5 % (4.426) | **44,2 %** (4.356) |

Para ver qué la hunde, todo el tramo antes del corte (descriptivo):

| Caso | Acierto |
|---|---|
| Precio exacto | 60,5 % |
| Solo el minuto de retraso | 57,8 % |
| Solo medio diferencial | 45,6 % |
| Los dos | 44,2 % |

**Lectura:** la regla acierta el signo de movimientos más pequeños que medio diferencial de AUDNZD a
esa hora. Con el criterio acordado de antemano, **no es operable**: la recomendación es no operarla
y parar su seguimiento.

**Queda abierta una duda, que no cambia el criterio:** en una binaria de pago fijo, el precio de
ejercicio es la cotización del bróker en el momento de entrar. Si esa cotización fuera el precio medio
de Dukascopy, no se pagaría diferencial y quedaría el caso «solo retraso» (57,8 %). Eso solo lo
contesta `forja broker` con el historial real de tu bróker.

## Tokio (`usdjpy-tokio-calendario-put-10m`, PUT de 2 barras M5, contrato 4)

### Antes del corte (2023-08-22)

| Tramo | Precio exacto | Con retraso y medio diferencial |
|---|---|---|
| Descubrimiento | 64,3 % (600) | 57,8 % (600) |
| Confirmación | 67,7 % (387) | 59,7 % (387) |
| Todo | 65,7 % (987) | **58,6 %** (987), p 0,031 |

Para ver qué la degrada, todo el tramo antes del corte (descriptivo): solo el retraso deja el 61,7 % y
solo el diferencial el 63,1 %. Como la degradada quedaba por encima del equilibrio, el plan permitía
abrir el holdout.

### El examen del holdout (una apertura, la 2 del registro; prueba 263540)

Del 2023-08-22 al 2026-10-29, umbral 0,05 (`--candidatas 1`):

| | Contratos | Aciertos | Acierto | Tasa base | p |
|---|---|---|---|---|---|
| **Precio exacto** | 146 | 94 | **64,4 %** | 49,8 % | **0,019: superado** |
| Con retraso y medio diferencial (descriptivo) | 146 | 74 | **50,7 %** | 47,1 % | 0,90 |

- **El efecto es real y se sostiene en datos que nadie había mirado:** 64,4 %, igual que antes del
  corte. El fixing de Tokio sigue funcionando al precio exacto.
- **Con ejecución degradada, pierde dinero:** 50,7 % frente a un equilibrio del 55,6 %, es decir −8,8 %
  por unidad apostada. Antes del corte la degradación costaba unos 7 puntos; en el holdout (2023–2026)
  cuesta casi 14. El movimiento después del fixing parece concentrarse más en los primeros segundos.
  No se ha descompuesto el holdout en retraso y diferencial, porque sería otra mirada al holdout
  fuera del registro.
- **Recomendación, según el criterio acordado:** no operarla con ejecución manual normal. Solo
  tendría sentido si se puede entrar exactamente a las 09:55:00 JST, con el precio de ejercicio del
  bróker pegado al precio medio. Esto se comprueba antes de arriesgar dinero:
  - con `forja broker`, comparando el historial del bróker con Dukascopy;
  - o con operaciones de prueba en la demo del bróker, anotando la hora de entrada y el precio de
    ejercicio de cada contrato.

## Lo que deja la parte A

- Forja ya mide la ejecución degradada en cada binaria con datos M1, y la apunta en la misma prueba
  del examen.
- Las dos binarias con evidencia tienen ventaja al precio exacto, pero ninguna sobrevive a 1 minuto de
  retraso con medio diferencial. **Su ventaja está en una ejecución que un operador manual
  normalmente no consigue.**
- Ni el holdout de USDJPY ni el de AUDNZD se pueden volver a usar para estas reglas.

Resultados sobre datos pasados.
