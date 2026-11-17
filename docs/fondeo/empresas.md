# Empresas de fondeo: lo que decide la puerta P0 (2026-11-17)

Estados: **comprobado** = leído en su URL oficial por un segundo modelo (el JSON de la empresa lleva
URL, fecha y extracto); **sin verificar** = no apareció en lo leído, el JSON lo deja vacío (nunca un
cero) y apunta a la página donde se buscó; **copia manual** = esa web no se pudo leer
automáticamente (ver `lectura-f1a.md`) y falta que Adrián copie la página o mande el correo a
soporte (`preguntas-soporte.md`). Solo FTMO y FXIFY están leídas; las otras cinco, no. Detalle en
`docs/fondeo/empresas/ftmo.json` y `fxify.json`.

## 1. Cuentas a la vez y tope de capital por operador

| Empresa | Estado | Lo leído |
|---|---|---|
| The5ers | copia manual o correo a soporte | Sus términos (2.4) prohíben reunir información de la web |
| FXIFY | sin verificar | Un solo perfil por operador («We only allow traders to register a single profile with FXIFY»). Número de cuentas y tope por operador: no aparecen. En 2 Phase PRO, 785.000 $ con una cuenta activa por tamaño (no es tope por operador de la empresa) |
| E8 Markets | copia manual o correo a soporte | El servidor da 403 |
| FTMO | comprobado | Sin límite de número de cuentas; 400.000 $ por operador o estrategia, sumando todas las cuentas y productos, antes del escalado («limited to $400,000 per trader or strategy»). Si el tope cuenta los retos: sin verificar. Instant: una sola activa. https://ftmo.com/en/faq/how-many-accounts-can-i-have/ |
| FundingPips | copia manual o correo a soporte | Su servidor rechazó la lectura dos veces (429) |
| FundedNext | copia manual o correo a soporte | Sus términos (13.3 c) prohíben el acceso automatizado |
| Blue Guardian | copia manual o correo a soporte | Sus términos prohíben el scraping |

## 2. Mismas operaciones en varias cuentas propias

| Empresa | Estado | Lo leído |
|---|---|---|
| The5ers | copia manual o correo a soporte | |
| FXIFY | comprobado | Permitido entre cuentas propias («You can copy trades between your FXIFY accounts»), salvo en Instant Funding LITE, Instant Funding, 2 Phase PRO (salvo la cuenta Master) y Lightning; exige 30 días de extracto de la cuenta de origen. https://fxify.com/faqs/all-faqs/is-copy-trading-allowed/ |
| E8 Markets | copia manual o correo a soporte | |
| FTMO | sin verificar | Sin prohibición directa; prohíben operar de concierto entre cuentas conectadas con fines manipulativos y vigilan operaciones idénticas entre cuentas. https://ftmo.com/en/forbidden-trading-practices/ |
| FundingPips | copia manual o correo a soporte | |
| FundedNext | copia manual o correo a soporte | |
| Blue Guardian | copia manual o correo a soporte | |

## 3. Lo mismo que en otra empresa

| Empresa | Estado | Lo leído |
|---|---|---|
| The5ers | copia manual o correo a soporte | |
| FXIFY | sin verificar | Copiar de un tercero va contra sus términos («copying from a third party is in violation of our terms and conditions»); operar lo mismo en otra empresa por cuenta propia: no aparece |
| E8 Markets | copia manual o correo a soporte | |
| FTMO | sin verificar | Vigilan operaciones «copied from or based on the same third-party source» y cuentas de distintos proveedores; ninguna regla sobre operar lo mismo en otra empresa. https://ftmo.com/en/faq/how-many-accounts-can-i-have/ |
| FundingPips | copia manual o correo a soporte | |
| FundedNext | copia manual o correo a soporte | |
| Blue Guardian | copia manual o correo a soporte | |

## 4. EA propio

| Empresa | Estado | Lo leído |
|---|---|---|
| The5ers | copia manual o correo a soporte | |
| FXIFY | sin verificar | No aparece ni permiso ni prohibición en las preguntas frecuentes leídas (de 72 páginas de all-faqs solo la primera) |
| E8 Markets | copia manual o correo a soporte | |
| FTMO | permiso comprobado; el resto sin verificar | Estrategia libre, también con EA («Your trading style is up to you.»); prohibido el EA con más de 2.000 peticiones al servidor al día; un EA de terceros puede dar cuenta denegada. Aprobación previa, código fuente y tarifa: no aparecen. https://ftmo.com/en/faq/which-instruments-can-i-trade-and-what-strategies-am-i-allowed-to-use/ |
| FundingPips | copia manual o correo a soporte | |
| FundedNext | copia manual o correo a soporte | |
| Blue Guardian | copia manual o correo a soporte | |

## 5. Países y cobro

| Empresa | Estado | Lo leído |
|---|---|---|
| The5ers | copia manual o correo a soporte | |
| FXIFY | EE. UU. comprobado; lista completa sin verificar | «We do not establish accounts to residents of certain jurisdictions including the United States»; entre las excluidas, Irán, Cuba, Rusia, Venezuela, Kenia y Ghana. Cobro: mínimo 50 $; método principal Rise y cripto USDC/USDT donde Rise no está. https://fxify.com/faqs/payouts |
| E8 Markets | copia manual o correo a soporte | |
| FTMO | cobro comprobado; lista de países sin verificar | No admite a nacionales ni residentes de Irán, Siria, Myanmar y Corea del Norte (hay tabla larga sin leer); EE. UU. y Australia por entidades afiliadas. Cobro por transferencia, Visa Direct / Mastercard Send, Skrill y cripto; desde el día 14; mínimo 20 $ (50 $ en cripto). https://ftmo.com/en/faq/how-do-i-withdraw-my-profits/ |
| FundingPips | copia manual o correo a soporte | |
| FundedNext | copia manual o correo a soporte | |
| Blue Guardian | copia manual o correo a soporte | |

## Precios y tamaños (decide la primera cuenta)

| Empresa | Lo leído |
|---|---|
| FTMO | Precios por tamaño: sin verificar (la página de precios no trae cifras en el texto). El reto 2-Step devuelve la cuota con el primer cobro; el 1-Step no |
| FXIFY | Cuenta de 5.000: 250 $ (One Phase; la cuadrícula compartida con Two Phase no distingue el programa). Otros tamaños y precios de 2 fases: no aparecen |

Resultados sobre datos pasados.
