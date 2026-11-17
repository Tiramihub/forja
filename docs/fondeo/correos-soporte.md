# Correos a soporte y páginas para capturar (fase 16)

Para que Adrián los envíe **desde su correo** y mande capturas de las páginas. Forja no envía
correos ni entra en ninguna web con usuario. Las direcciones salen de las páginas de contacto,
privacidad o ayuda de cada dominio oficial, vistas en un buscador el 2026-11-17; antes de enviar,
conviene ver que coinciden con la página de contacto enlazada.

En cada correo hay que cambiar `[country]` (el país de residencia, y si hay que nombrar el previsto
para 2027) y `[Name]`. No hace falta poner ningún otro dato personal.

## Las direcciones y las páginas

| Empresa | Correo de soporte | Página de contacto | Páginas para capturar |
|---|---|---|---|
| The5ers | help@the5ers.com | https://the5ers.com/faqs/who-should-i-contact-for-technical-and-trading-support/ | https://the5ers.com/high-stakes/ · https://the5ers.com/challenge-programs-bootcamp-high-stakes-hyper-growth-explained/ |
| FXIFY | support@fxify.com | https://fxify.com/contact/ | https://fxify.com/programs/one-phase/ · https://fxify.com/programs/two-phase/ · https://fxify.com/faqs/all-faqs/two-phase-pro/2-phase-pro-can-i-use-expert-advisors-eas-or-bots-for-trading/ |
| E8 Markets | support@e8markets.com | https://help.e8markets.com/en/ | https://e8markets.com/compare-simfi-funded-accounts · https://help.e8markets.com/en/collections/10983534-products-rules |
| FTMO | support@ftmo.com | https://ftmo.com/en/contact/ | https://ftmo.com/en/comparison-table/ · https://ftmo.com/en/how-it-works/ |
| FundingPips | support@fundingpips.com | https://help.fundingpips.com/hc/en-us | https://fundingpips.com/trading-objectives · https://help.fundingpips.com/hc/en-us/articles/34501809112081-2-Step-Standard |
| FundedNext | support@fundednext.com | https://fundednext.com/contact | https://help.fundednext.com/en/articles/17255124-stellar-2-step-challenge · https://help.fundednext.com/en/articles/17252927-stellar-1-step-account |
| Blue Guardian | support@blueguardian.com | https://blueguardian.com/contact-us | https://blueguardian.com/ (la tabla de precios) · https://help.blueguardian.com/en/articles/15618204-general-information-rules |

**Qué tiene que salir en las capturas:** todos los tamaños de cuenta con su precio, y por programa
los objetivos de cada fase, la pérdida diaria y la máxima, los días mínimos y el reparto. Si la
tabla cambia con un selector (tamaño, una o dos fases), una captura por cada posición. Las capturas
se guardan en `docs/fondeo/empresas/capturas/<empresa>/` con la fecha en el nombre.

## El correo común

**Asunto:** Questions before purchasing: EA trading, multiple accounts and payouts

> Hello,
>
> I am considering purchasing evaluation accounts with you and I would like written confirmation
> of the following points before I do, so I can be sure I stay within your rules.
>
> 1. **Number of accounts and allocation.** How many evaluation accounts and how many funded
>    accounts may one trader hold at the same time? What is the maximum total allocation per
>    trader, and does it count evaluation accounts or only funded ones?
> 2. **Same trades on my own accounts.** May I run the same strategy, opening the same trades at
>    the same time, on several of my own accounts with you (for example, several $5,000
>    accounts)? May I use a trade copier between my own accounts?
> 3. **Other prop firms.** May I run the same strategy on accounts I hold at other prop firms at
>    the same time? Is copying trades between my account with you and my accounts at other firms
>    allowed?
> 4. **Expert Advisor.** I trade with my own Expert Advisor on MT5, written by me. It trades on
>    closed bars of M15 and H1, places a stop loss on every trade, and does not use martingale,
>    grid, high-frequency trading, latency arbitrage or tick scalping. Is it allowed on every
>    program and every account size, in both the evaluation and the funded stage? Do you require
>    prior approval, the source code, or an additional fee?
> 5. **Country and payouts.** I am a resident of the Dominican Republic. Can I open an account and receive
>    payouts? Which payout methods are available for my country, when can the first payout be
>    requested, and how often after that?
>
> [PUNTO 6 DE CADA EMPRESA]
>
> Thank you very much.
>
> Adrián Hidalgo

## El punto 6 de cada empresa

**The5ers** (help@the5ers.com)
> 6. I understand an EA needs prior written approval and must be my own code. What exactly do I
>    need to send, and how long does the approval take? Is the approval valid for all my accounts?

**FXIFY** (support@fxify.com)
> 6. Is the EA review needed for every program (One Phase and Two Phase), and once per strategy
>    or once per account? What is the maximum allocation per trader across all your programs?

**E8 Markets** (support@e8markets.com)
> 6. How does your consistency rule apply to an EA that trades every day with small, similar
>    trades? Which of your programs have no consistency rule?

**FTMO** (support@ftmo.com)
> 6. Your limit is $400,000 per trader or strategy. If I trade my own EA only on my own accounts,
>    does the per-strategy limit work any differently from the per-trader limit? Does it count
>    Challenge accounts or only FTMO Accounts?

**FundingPips** (support@fundingpips.com)
> 6. Which of your models allow an EA in the funded stage, and is there any limit on account size
>    for EA trading?

**FundedNext** (support@fundednext.com)
> 6. I read that EAs are not permitted on account sizes of $50,000 and above. Is that still the
>    case on every model, and how much is the EA add-on?

**Blue Guardian** (support@blueguardian.com)
> 6. Which of your programs allow an EA, on which account sizes, and in both the evaluation and
>    the funded stage?

## Cuando lleguen las respuestas

Se pegan tal cual, con la fecha, en `docs/fondeo/empresas/respuestas/<empresa>.txt`. Un agente las
pasa al fichero de la empresa con `url: "correo de soporte, AAAA-MM-DD"`.

## Para los correos que ya salieron con «[country]» (2026-11-17)

Responder en el mismo hilo:

> Hello again,
>
> A quick correction to my previous email: in question 5, where it says "[country]", I meant the
> Dominican Republic. I am a resident of the Dominican Republic. Can I open an account and receive
> payouts from here, and which payout methods are available for my country?
>
> Thank you,
>
> Adrián Hidalgo
