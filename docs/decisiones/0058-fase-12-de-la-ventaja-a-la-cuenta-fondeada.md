# ADR-0058: la fase 12, de la ventaja a la cuenta fondeada

**Fecha:** 2026-11-13. **Estado:** aceptada (plan de la fase 12, aprobado con todas las propuestas).

**Contexto.**
- Adrián quiere operar cuentas fondeadas en MT5. El módulo prop firm de la fase 6 simula un
  challenge, pero Forja no tiene ninguna estrategia spot que pague el coste: la campaña de la fase 9
  (repetida sobre el precio medio en la fase 10) terminó con 0 candidatas, porque sus efectos son
  de una barra y el spread se los come.
- La ventaja de AUDNZD M5 (fase 10) es de una opción binaria: sin spread y con pago fijo. No se
  traslada a una cuenta de MT5.

**Decisión.**
- Se añade la **fase 12** a §15.
- **Patrones v3 de la campaña spot:** el retorno de la señal a 1, 3 y 6 barras (el spread se paga
  una vez; el movimiento crece con el horizonte), en H1, H4 y D1. La plantilla sale por tiempo al
  final del horizonte. Es otra campaña, con otra huella, y lo que mira suma a la N.
- **Criterio de fondeo:** una estrategia es **apta** para un perfil si su validación es robusta o
  moderada, la probabilidad de pasar todas las fases es al menos del 40 %, la de romper la regla
  diaria o la total no pasa del 15 %, y el coste esperado por pase queda por debajo del primer pago
  esperado. Se mide en el tramo de prueba, antes del holdout, con el riesgo que da el ajuste.
- **Cartera:** de 2 a 4 estrategias validadas con correlación diaria por debajo de 0,3, simuladas
  como una sola cuenta. Cada cartera evaluada cuenta en la N.
- **`forja fondeo`:** valida una estrategia (o un .mq5, por `importar-ea`), la simula contra el
  perfil y da «apta» o «no apta». No abre el holdout.
- **Demo:** lo que salga apto corre en la cuenta demo 4 semanas o 30 operaciones (lo que llegue
  después) antes del visto bueno, y solo con el permiso de Adrián para cada EA. Nunca dinero real.
- Mientras Adrián no pase las reglas de su empresa, se usa un **perfil genérico de 2 fases** que no
  es de ninguna empresa (8 % y 5 %, 5 % diario sobre el saldo inicial, 10 % total fijo, 4 días
  mínimos; capital de 100 000 y una tarifa de referencia de 500 por intento).

**Consecuencias.**
- §12 (prop firm) y §15 marcan el cambio.
- Una probabilidad de pasar calculada sobre datos pasados no es una garantía: el informe lo dice
  una vez.

> **Cambio (ADR-0073, 2026-12-01):** «apta» usa el veredicto de **fondeo**, con su validación
> calculada por uso. El control de beta y «Contra el azar» son informativos y entran los criterios de
> ADR-0073. El uso se declara en el registro previo, antes de medir.
