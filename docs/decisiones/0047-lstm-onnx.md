# ADR-0047: el LSTM, entrenado con PyTorch en CPU y exportado a ONNX

**Fecha:** 2026-11-10. **Estado:** aceptada (respuesta 5 del plan de la fase 5; concreta ADR-0017).

**Contexto.** ADR-0017 pide un LSTM que en MT5 corra como modelo ONNX. La respuesta 5 del plan de la
fase 5 eligió PyTorch en CPU, determinista, con ONNX y su ADR. MT5 ejecuta ONNX de forma nativa;
MQL4 no.

**Decisión.**
- **Dependencias:** `torch` (solo CPU, del índice de PyTorch), `onnx` y `onnxruntime`, con versión
  fija como el resto.
- **Modelo:** las últimas «secuencia» barras de los rasgos (`x1` a `x4`), estandarizadas con la
  media y la desviación del entrenamiento dentro del propio modelo; una capa LSTM de «ocultas»
  unidades y una salida sigmoide: la probabilidad de que el cierre suba en «horizonte» barras, con
  la misma etiqueta que el perceptrón (ADR-0043).
- **Entrenamiento:** Adam y entropía cruzada, «epocas» pasadas por lotes barajados con la semilla,
  en un solo hilo y con los algoritmos deterministas de PyTorch: misma entrada, mismo modelo.
  Walk-forward como el resto de los nodos de IA y congelado al exportar (`forja congelar`).
- **Congelado:** el modelo ONNX (opset 17) va en el grafo, en base64, junto a su forma. El motor lo
  evalúa con onnxruntime en un solo hilo, en `float32` como MT5.
- **EA:** el modelo va como array de bytes y se carga con `OnnxCreateFromBuffer`. Solo MT5: el
  generador rechaza el LSTM en MQL4 con un error claro (ADR-0017).

**Consecuencias.**
- La instalación crece unos cientos de MB (PyTorch); el resto de Forja no lo importa hasta que un
  grafo usa el LSTM.
- Entre onnxruntime de Python y el de MT5 puede haber diferencias en el último bit de `float32`: la
  probabilidad se compara en el golden con tolerancia, y una señal justo en el umbral puede cambiar.
