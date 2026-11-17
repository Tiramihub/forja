# F1a: qué se pudo leer en las webs oficiales (2026-11-16)

Cada empresa la leyó un agente sin herramientas de escritura, solo dentro de su dominio oficial,
empezando por `robots.txt` y los términos de uso. Lo de abajo es el **informe del lector**; todavía
no lo ha comprobado un segundo modelo en su URL, así que nada está «verificado».

## Resumen

| Empresa | Resultado | Motivo |
|---|---|---|
| FTMO | **Leída** | Ni `robots.txt` ni los términos de la web lo prohíben |
| FXIFY | **Leída a medias** | Permitido, pero en diez páginas no apareció nada sobre EA ni el tope por operador |
| The5ers | **Copia manual, por prudencia** | Sus términos (2.4) prohíben reunir información de la web para usarla comercialmente. No prohíben el acceso automatizado de forma expresa; se deja a Adrián |
| FundedNext | **Copia manual** | Sus términos (13.3 c) prohíben el acceso con robots, scripts o sistemas automatizados |
| Blue Guardian | **Copia manual** | Sus términos prohíben expresamente el scraping y el rastreo |
| E8 Markets | **Copia manual** | El servidor rechaza la lectura automatizada (error 403 en la portada) |
| FundingPips | **Pendiente de reintentar** | El servidor contestó «demasiadas peticiones» (429) dos veces; no es una prohibición |

Cuatro de siete quedan para Adrián: es más de las tres que el plan ponía como límite para avisarle.

## FTMO (dominio `ftmo.com`)

| Pregunta | Lo leído | URL | Extracto |
|---|---|---|---|
| Cuentas y tope | Sin límite de número de cuentas; 400.000 $ por operador o por estrategia, sumando todas las cuentas y productos, antes del escalado. Una sola cuenta Instant | https://ftmo.com/en/faq/how-many-accounts-can-i-have/ | «limited to $400,000 per trader or strategy» |
| Mismas operaciones en cuentas propias | No hay prohibición directa. Prohíben combinar cuentas con fines manipulativos y registrarse varias veces para saltarse el tope | https://ftmo.com/en/forbidden-trading-practices/ | «Circumventing these limits through different registrations is strictly prohibited.» |
| Lo mismo en otra empresa | No encontrado. Lo copiado de una misma fuente externa cuenta para el tope | https://ftmo.com/en/faq/how-many-accounts-can-i-have/ | «trades copied from or based on the same third-party source» |
| EA | Permitido. Prohíben el EA que haga más de 2.000 peticiones al servidor al día, aprovechar errores de precio y el gap trading. MT5 disponible. No aparece aprobación previa, envío de código ni tarifa | https://ftmo.com/en/faq/which-instruments-can-i-trade-and-what-strategies-am-i-allowed-to-use/ | «we have no reason for limiting or restricting your trading strategy» |
| Países y cobro | No admite Irán, Siria, Myanmar ni Corea del Norte, y hay una tabla larga de países y regiones. EE. UU. y Australia van por entidades afiliadas. Métodos de cobro: no leído | https://ftmo.com/en/faq/who-can-join-ftmo/ | «Persons (both nationals and residents) from Iran, Syria, Myanmar, and North Korea» |
| Otros | Opera desde 2015. Tamaño mínimo y precios: no leídos | https://ftmo.com/ | «Modern Prop Trading — Since 2015» |

Sin leer: el PDF de condiciones generales, la tabla completa de países y las páginas de cobro.

## FXIFY (dominio `fxify.com`)

| Pregunta | Lo leído | URL | Extracto |
|---|---|---|---|
| Cuentas y tope | No encontrado. Un solo perfil por operador | https://fxify.com/faqs/rules/ | «We only allow traders to register a single profile with FXIFY» |
| Mismas operaciones en cuentas propias | Sí, entre cuentas propias de FXIFY, salvo en Instant Funding, Lightning y 2 Phase PRO | https://fxify.com/faqs/all-faqs/is-copy-trading-allowed/ | «You can copy trades between your FXIFY accounts» |
| Lo mismo en otra empresa | No encontrado. Copiar de un tercero va contra sus términos | https://fxify.com/faqs/all-faqs/is-copy-trading-allowed/ | «copying from a third party is in violation of our terms and conditions» |
| EA | **No encontrado** (el listado de preguntas tiene 72 páginas y solo se leyó la primera) | — | — |
| Países y cobro | No abre cuentas a residentes de 36 jurisdicciones, entre ellas EE. UU., Venezuela y Rusia. Retirada mínima de 50 $; menciona Rise y cripto | https://fxify.com/faqs/general | «We do not establish accounts to residents of certain jurisdictions including the United States» |
| Otros | Cuenta de 5.000 en el programa One Phase: 250 $ | https://fxify.com/programs/one-phase/ | «For $5k account» |

Sin leer: su página de condiciones generales (devolvió un error 404) y las preguntas sobre EA.

## Lo que esto cambia

- **La vía realista para las cinco preguntas es el correo a soporte**
  (`docs/fondeo/preguntas-soporte.md`), no la lectura: en cuatro empresas no se puede leer y en
  las dos leídas faltan justo las respuestas que deciden (operar lo mismo en otra empresa, y el EA
  en FXIFY).
- **Para los precios y los tamaños**, Adrián puede mirar la página de precios de cada empresa y
  copiar la tabla: es una página por empresa.
- En FXIFY, la cuenta de 5.000 de una fase cuesta 250 $, bastante más que los 35 a 66 $ que
  suponía el plan del objetivo. Si se confirma, FXIFY no sirve para el primer escalón.

Resultados sobre datos pasados.

## Comprobación (2026-11-17)

Un segundo modelo volvió a abrir cada URL de FTMO y FXIFY. Discrepancias con el informe del lector:

- **FTMO, «Circumventing these limits through different registrations is strictly prohibited.»:**
  no está en `https://ftmo.com/en/forbidden-trading-practices/`. En esa página sí se prohíbe operar
  de concierto entre cuentas conectadas o de distintos proveedores con fines manipulativos. El
  extracto del lector no se ha podido comprobar y no se usa.
- **FTMO, EA:** las 2.000 peticiones al día están en `forbidden-trading-practices`, no en la página
  de estrategias, que habla de «2000 max positions per day». MT5 no aparece en el cuerpo de la página
  de estrategias, solo en un enlace del menú («How do I log in to MT5?»).
- **FTMO, cobro (nuevo):** transferencia, Visa Direct / Mastercard Send, Skrill y cripto; desde el
  día 14; mínimo 20 $ (50 $ en cripto); 80 % en 2-Step y 90 % en 1-Step. La página de precios no
  trae cifras: los precios por tamaño siguen sin verificar.
- **FXIFY, `faqs/general`:** no menciona retirada mínima ni Rise, contra lo que decía el informe. Salen
  de `https://fxify.com/faqs/payouts` (50 $; Rise principal; cripto donde no hay Rise). La cifra de
  36 jurisdicciones no se ha comprobado; el extracto sobre EE. UU. sí.
- **FXIFY, 250 $:** «$250 For $5k account» está en las páginas de One Phase y de Two Phase (misma
  cuadrícula): no se puede saber si el precio es de un programa o de ambos.
- **FXIFY, copia entre cuentas propias:** confirmado, con más excepciones (Instant Funding LITE) y
  la exigencia de 30 días de extracto.
- **FXIFY, EA:** sigue sin aparecer en las categorías generales, de inicio, trading, reglas y pagos.
  Nuevo: 2 Phase PRO tiene asignación máxima de 785.000 $, con una cuenta activa por tamaño.
- **Anotación sobre contenido dirigido a una IA:** la lectura de `https://fxify.com/faqs/trading`
  informó de «una línea en español dirigida a una IA». Lo más probable es que fuera mi propia
  consulta devuelta por la herramienta de lectura, no texto de la página; no se obedeció nada.
