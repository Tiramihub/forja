# ADR-0043: el modelo congelado de un nodo de IA va en el grafo

**Fecha:** 2026-11-09. **Estado:** aceptada (respuesta 5 y ADR-0017, plan de la fase 5).

**Contexto.**
- Los nodos de IA se entrenan solo en walk-forward y se congelan al exportar (ADR-0017): el EA no
  aprende. La fase 3 dejó las formas de congelar un modelo en MQL (`core/mql/modelos.py`).
- El grafo es la única fuente de verdad: si el modelo que usa el EA no está en el grafo, el motor
  no puede evaluar lo mismo y la paridad no tiene sentido.

**Decisión.**
- `Nodo` gana el campo opcional `modelo`: el modelo congelado (pesos y medias del perceptrón, o los
  árboles del bosque), en JSON.
- **Sin modelo**, el nodo se evalúa en walk-forward (cada `reentreno` barras, con las `ventana`
  anteriores cuya etiqueta ya se conoce). **Con modelo**, el motor y el EA evalúan ese modelo en
  todas las barras.
- `forja congelar <grafo> --data SÍMBOLO` entrena cada nodo de IA con todas las barras anteriores
  al corte del holdout y escribe el grafo congelado. Un nodo de IA sin modelo no se exporta.
- El modelo entra en `hash_logica` (otro modelo es otra estrategia) y no en `hash_familia` (los
  pesos son valores, como los de un parámetro). Sin modelo, los hashes no cambian.
- Los modelos se entrenan en numpy, deterministas por semilla: no hace falta scikit-learn.

**Consecuencias.**
- Primeros nodos: `ia.perceptron` (regresión logística) e `ia.bosque` (bosque aleatorio CART), con
  golden en el tester y la referencia 34 con paridad real.
- Los resultados del modelo congelado sobre el periodo con el que se entrenó son dentro de muestra:
  para medir la ventaja vale el walk-forward, o el tramo posterior al congelado.
