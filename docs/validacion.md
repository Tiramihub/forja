# Suite de validación (Fase 2)

Código: `core/validate/`. La suite se construye capa a capa, en el orden del plan de la
fase 2. Este documento crece con ella.

| Capa | Estado |
|---|---|
| 1. Partición | Hecha |
| 2. Walk-forward | Hecho |
| 3. Embudo | Hecho |
| 4-10 | Pendientes (pasos 4 a 6 del plan) |

## Lo que la suite ve: el `Contexto`

`core/validate/contexto.py` reúne lo que la suite sabe de un activo:
- la serie base **hasta el corte del holdout**: si la tabla trae una barra que termina
  después del corte, el contexto no se crea;
- la ficha y los costes;
- el registro de pruebas.

Hace dos cosas:
- **`optimizar(desde, hasta, tramo)`** optimiza en un tramo y anota cada combinación como
  prueba de selección. Deja la matriz de retornos de las variantes. Es el mismo código que
  usa `forja optimizar`.
- **`ejecutar(combinación, desde, hasta)`** ejecuta la estrategia sobre un periodo.

## Capa 1: partición (`particion.py`)

- **Holdout.** Es el 20 % final del activo, desde su corte (ADR-0003, ADR-0015).
- **El tramo anterior** se parte en tiempo de calendario:
  - entrenamiento, el primer 75 %;
  - prueba, el 25 % restante.

  Es decir, 60/20/20 del total.
- **Fronteras.** Una barra base entra en un tramo solo si termina dentro de él.

## Métricas por tramo (`tramos.py`)

Una ejecución sobre entrenamiento + prueba se parte por tiempo:
- las operaciones, por su entrada;
- los retornos diarios, por su día del bróker.

Así los tramos se miden igual, y la prueba hereda los indicadores ya calentados con datos
pasados.

De cada tramo salen:
- operaciones, neto y PF;
- Sharpe (con la anualización de la clase del activo) y retorno anualizado;
- drawdown máximo;
- beneficio sin el mejor año y sin el 5 % de mejores operaciones.

## Capa 2: walk-forward (`walkforward.py`)

- **Ventanas.** Rodantes y ancladas, por defecto 4 años de entrenamiento y 1 de prueba,
  avanzando 1 año. Van alineadas al final del tramo anterior al corte, y las pruebas son
  seguidas, sin huecos ni solapes.
- **Si la historia es corta.** Si no caben 3 ventanas (`min_ventanas`), se encogen
  manteniendo la proporción 4:1, y el resultado lo dice (`reducidas`).
- **Cada ventana:**
  1. se reoptimiza en su entrenamiento con la regla de meseta: se queda el centro de la
     mejor meseta, la primera del Top 5;
  2. sus combinaciones van al registro con el tramo `wf_k` (son de selección);
  3. se mide en su prueba.
- **Curva fuera de muestra.** Las pruebas se unen en una sola curva.
- **WFE.** Es la media del retorno anualizado fuera de muestra entre la media dentro de
  muestra. Si el retorno dentro de muestra no es positivo, la WFE no existe, y el filtro
  falla.

## Capa 3: embudo (`embudo.py`)

Los filtros van en el orden de la tabla de §9. La estrategia muere en el primero que falla,
y los siguientes no se evalúan. Las advertencias no matan, pero llegan al veredicto. Los
umbrales están en `ConfigValidacion.umbrales` (`config.py`).

| Filtro | Mide | Por defecto |
|---|---|---|
| Rendimiento fuera de muestra | Sharpe de la prueba | > 0,5 |
| Riesgo | DD máximo de entrenamiento + prueba | < 35 % |
| Sospecha de suerte | Sharpe de la prueba > 3 con menos de 100 operaciones | Advertencia |
| Antisobreajuste (arriba) | Sharpe fuera / dentro | Advertencia si > 1,5 |
| Antisobreajuste (abajo) | WFE (la del peor modo) | ≥ 0,5 |
| Tamaño de muestra | Operaciones | ≥ 30 en la prueba y ≥ 100 en total |
| Base | Sharpe del entrenamiento | > 0 |
| Costes | PF con costes | ≥ 1,2 |
| Concentración | Beneficio sin el mejor año y sin el 5 % de mejores operaciones | Los dos > 0 |
| Walk-forward | Ventanas de prueba rentables (el peor modo) | ≥ 60 % |

Sin walk-forward, como en una variante de sensibilidad, sus dos filtros no aplican.

## Configuración

- **`ConfigValidacion()`** es la de verdad: optimización `auto` con 9.000 combinaciones, que
  hace la rejilla completa si cabe y si no, Sobol.
- **`ConfigValidacion.rapida()`** tiene los mismos umbrales y menos cálculo (150
  combinaciones). Es para la CI y las pruebas, nunca para un veredicto.

## Nodo `filtro.azar`

Da señales al azar para la calibración (§14) y para comparar contra el azar. El azar de cada
barra sale de su fecha y de la semilla (splitmix64), no de su posición. Así:
- la misma barra da lo mismo en cualquier ventana de datos;
- cortar en t no cambia nada antes de t, como comprueba la prueba de lookahead.
