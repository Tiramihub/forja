# Fase 21: qué fuentes se pueden leer (constancia, 2026-11-24)

| Fuente | Condiciones | Decisión |
|---|---|---|
| **X** (`x.com`) | Sus condiciones (versión del 2026-04-10, `legal.x.com`): no se puede «scrape» sin su permiso expreso por escrito | **Solo lo que copie Adrián** a mano. Tampoco a través de servicios de terceros que lo rastreen |
| **Reddit** | Acuerdo de usuario, §7: prohibido reunir datos por medios automáticos sin permiso; rastreo condicionado a `robots.txt`; el «scraping» necesita su consentimiento por escrito; su API pide cuenta | **Solo lo que copie Adrián** a mano |
| **QuantifiedStrategies.com** | `robots.txt` lo permite, pero sus condiciones (`/disclaimer/`) piden acceder «manualmente y no por medios automáticos» y prohíben reproducir el contenido | **Fuera** de la lectura automática; solo lo que copie Adrián |
| ***151 Trading Strategies*** (arXiv 1912.04492) | Licencia no exclusiva de distribución de arXiv: se puede leer; no se copia el texto | Leído el índice. **Recuento: 0 montables** con los datos del almacén (abajo) |
| **QuantConnect/Tutorials, Strategy Library** (GitHub, Apache-2.0) | Licencia abierta; se lee como texto y se reescribe la regla | 84 estrategias; **unas 8 encajan** con divisas, índices u oro (abajo) |
| **freqtrade/freqtrade-strategies** (GitHub, GPL-3.0) | Licencia abierta; se lee como texto y no se ejecuta nada | Clonado aparte, solo lectura. **Fuente del piloto** (las primeras 20 de `berlinguyinca/` por orden alfabético) |

## Recuento de *151 Trading Strategies* (índice de la edición en español)

| Capítulo | Estrategias | ¿Encaja con el almacén? |
|---|---|---|
| Divisas | Medias móviles con filtro HP, carry (tres variantes), combo de momento y carry, arbitraje triangular | No. El filtro HP de dos lados mira el futuro, el carry necesita tipos de interés que no hay y el arbitraje triangular no se puede hacer con barras |
| Índices | Cash & carry, dispersión, arbitraje entre ETF, objetivo de volatilidad | No: futuros, componentes y ETF que no hay |
| Futuros y materias primas | Cobertura, diferenciales de calendario, *roll yield*, presión de cobertura, valor, asimetría | No: curvas de futuros y COT que no hay |
| Criptomonedas | Red neuronal; sentimiento con naïve Bayes | No: no hay nodo de red neuronal ni datos de sentimiento |
| Macro global | Momento macro, inflación, renta fija | No: datos macro que no hay |

**Resultado: 0 montables. Sale de la fase.**

## Recuento de la Strategy Library de QuantConnect

De 84, las que piden datos que hay en el almacén son:
- 02 Reversión y momento en divisas
- 04 Dynamic Breakout II
- 05 Dual Thrust
- 08 Momento por la componente de baja frecuencia en divisas (filtro: comprobar que no mire el futuro)
- 16 Anomalía nocturna (índices)
- 17 Momento en divisas (sección cruzada)
- 102 Semana de vencimiento de opciones (índices)
- 118 Momento de series temporales

Ya se miraron o duplican la fase 18:
- 35 Cambio de mes en índices (H6)
- 12 y 13 Tendencia por clase de activo

El resto son acciones, ETF, materias primas, VIX o datos fundamentales.
