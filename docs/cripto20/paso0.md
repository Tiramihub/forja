# Fase 20, paso 0: la ficha de cripto de FXIFY y las cuentas con BTC y ETH

2026-11-24. Guion: `docs/cripto20/paso0.py`, salida en `paso0.json`. Solo datos anteriores al
2022-01-01 y ninguna regla medida.

## 1. La ficha de cripto de FXIFY

Leída de la web oficial (`fxify.com`) el 2026-11-24. Solo lectura, sin cuenta: la lectura automática
está permitida (`docs/fondeo/lectura-f1a.md`).

| Dato | Valor | Fuente |
|---|---|---|
| Dónde se opera | **Solo en las cuentas Crypto**: las de Forex no pueden operar cripto | `/faqs/all-faqs/crypto-accounts/which-accounts-can-i-trade-crypto-on/` |
| Plataforma | **DXtrade** (no MT5: el asesor de Forja no corre ahí; se operaría a mano) | `/blog/fxify-crypto-instant-vs-standard/` |
| Monedas | 81 contra USDT (lista del 2025-10-27): BTC, ETH, SOL, XRP, BNB, ADA, DOGE, LTC, BCH, LINK, XLM, TRX, ETC, DOT, AVAX… | `/faqs/all-faqs/crypto-accounts/crypto-account-what-instruments-crypto-do-you-offer/` |
| Apalancamiento | 5:1 en BTC, ETH y SOL; 2:1 en las demás | `/blog/best-prop-firms-for-crypto-trading/` |
| Horario | 24 horas, 7 días | ídem |
| Reto (Crypto Standard, 1 fase) | Objetivo del **9 %** en al menos 4 días; **pérdida diaria del 3 %**; **drawdown máximo del 6 % que se arrastra**; sin límite de tiempo publicado; desde 59 $ en 5.000 | ídem |
| Cuenta fondeada | Mismas reglas de pérdida; consistencia del 25 %; al menos 7 días de operación; reparto del 80 % quincenal o del 100 % mensual | `/blog/fxify-crypto-instant-vs-standard/` |
| Cuentas a la vez | 1 Instant Funded y 1 reto de cada tamaño | `/faqs/crypto-accounts/` |
| Comisión | Ninguna en el precio All-In | `/blog/what-is-a-swap-fee-in-trading/` |
| **Diferencial y swap** | **No están publicados.** «Standard swap fees» al cambio de día (17:00 EST). Las cifras reales solo se ven entrando con un usuario de prueba, y eso no lo hago | ídem; `/faqs/crypto-accounts/` |

## 2. BTC y ETH, de 2018 a 2021 (sin signo)

| | BTC | ETH |
|---|---|---|
| Volatilidad anual (365 días) | 79 % | 102 % |
| Curtosis en exceso | 16,9 | 12,5 |
| Peor día | −50 % | −59 % |
| Días con más del 10 % | 46 | 89 |

Con una cuenta al 10 % de volatilidad anual, el nominal medio es de 0,13 veces el capital en BTC y de
0,10 en ETH. Lo que eso le resta al Sharpe de la cuenta:

| Coste (supuesto, porque FXIFY no lo publica) | BTC | ETH |
|---|---|---|
| Swap del 10 % anual | −0,13 | −0,10 |
| Swap del 20 % anual | −0,25 | −0,20 |
| Swap del 30 % anual | −0,38 | −0,29 |
| Diferencial del 0,1 % con 12 cambios al año | −0,03 | −0,02 |

**Coste:** para un Sharpe neto de 1,0 hace falta uno bruto de alrededor de 1,25, con un swap del 20 %.
Está dentro de lo publicado para el cripto antes de 2022, así que **esta parte de la puerta no
cierra la fase**.

## 3. La potencia: aquí cierra

Confirmación del 2022-01-01 al 2024-12-03 (2,92 años), con p < 0,01 a una cola:

| Sharpe real | 0,5 | **1,0** | 1,37 | 1,5 | 2,0 |
|---|---|---|---|---|---|
| Pasa | 7 % | **27 %** | 51 % | 59 % | 86 % |

**Con un Sharpe real de 1,0, la prueba lo detecta solo el 27 % de las veces, por debajo del 50 % de la
puerta aprobada. La fase cierra aquí**, sin descargar ni construir nada.

## 4. Lo que sí deja

**Las reglas de FXIFY Crypto le vienen bien a una tendencia tranquila.** No hay límite de tiempo, así
que pasar el reto es llegar al +9 % antes de caer un 6 %. Aproximación con movimiento browniano con
deriva:

| | Volatilidad de la cuenta 5 % | 10 % | 20 % |
|---|---|---|---|
| Sin ventaja (Sharpe 0) | 40 % | 40 % | 40 % |
| Sharpe 0,5 | 74 % | 58 % | 49 % |
| Sharpe 1,0 | 91 % | 74 % | 58 % |

Sin ventaja se pasa el 40 % de las veces solo por la asimetría del 9 frente al 6. Con un 5 % de
volatilidad y Sharpe 1, se tardaría alrededor de 1,8 años de media. La pérdida diaria del 3 % no entra
en estas cuentas; con un 5 % de volatilidad anual, un día del −3 % es muy raro.

**Lo que no se puede hacer con los datos que hay es demostrar que la ventaja existe.** La confirmación
dura 2,9 años y solo detectaría un Sharpe de 1,4 o más. ADR-0066 dice que no se compran retos sin una
ventaja verificada.

Resultados sobre datos pasados.
