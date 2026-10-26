# ADR-0006 — Al menos 300 operaciones para Robusto

Fecha: 2026-10-26 · Estado: aceptada

**Contexto.** La especificación pide al menos 30 operaciones fuera de muestra y 100 en
total. El protocolo del vault (skill `investigar-trading`) pide al menos 300 para dar algo
por bueno. Con 100 operaciones y un acierto del 55 %, el intervalo del 95 % va del 45 % al
65 %.

**Decisión.**

| Operaciones en total | Veredicto máximo |
|---|---|
| Menos de 100 | Rechazado por muestra |
| 100 a 299 | Moderado |
| 300 o más (y al menos 60 fuera de muestra) | Robusto |

Los umbrales son configurables, pero estos son los valores por defecto.

**Consecuencias.** Las estrategias de baja frecuencia (swing, diarias) necesitan
multiactivo o históricos largos para llegar a Robusto, y el reporte lo explica.
