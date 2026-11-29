# Fase 23: patrones de «el original mira el futuro» (commiteados antes de leer)

2026-11-29. Se buscan por expresión regular en el fichero entero de cada estrategia
(`docs/bots-abiertos/scripts/triaje.py`). Un patrón encontrado marca la ficha para revisar. El
agente dice si de verdad mira el futuro y el revisor lo comprueba (convención, §5).

| Patrón | Expresión | Por qué |
|---|---|---|
| Desplazamiento negativo | `\.shift\(\s*-\s*\d` | Trae valores de velas futuras |
| Ventana centrada | `center\s*=\s*True` | La media centrada usa velas posteriores |
| Relleno hacia atrás | `\.bfill\(` o `fillna\(\s*method\s*=\s*['"]bfill` | Rellena con valores futuros |
| Remuestreo interpolado | `resample\(.*\)\.interpolate\(` | Interpola entre velas que aún no han cerrado |
| Extremos de toda la serie | `\.max\(\)\s*[-+*/]` o `\.min\(\)\s*[-+*/]` sobre columnas, `argrelextrema` | Normaliza con datos de todo el histórico |
| Última vela en indicadores | `\.iloc\[\s*-1\s*\]` dentro de `populate_indicators` | Usa la última vela del conjunto, que en backtest es el futuro |
| Fusión informativa manual | `merge\(` o `join\(` de un `informative` sin `merge_informative_pair` | Puede alinear la vela informativa sin desplazar |
| Picos de ZigZag o fractales sin confirmar | `zigzag`, `fractal` sin desplazamiento | Repintan |
