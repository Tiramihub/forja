# Preguntas a soporte (fase 16)

Para que Adrián las envíe **desde su correo**, una por empresa. Forja no envía correos ni entra en
ninguna web con usuario. Están en inglés porque el soporte de las siete atiende en inglés. Cuando
llegue una respuesta, se copia al fichero de la empresa con su fecha
(`url: "correo de soporte, AAAA-MM-DD"`).

Antes de enviar: cambiar lo que va entre corchetes y **no incluir nada que no quieras compartir**
(basta con el país; no hace falta más).

## El correo, para las siete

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
> 5. **Country and payouts.** I am a resident of [country]. Can I open an account and receive
>    payouts? Which payout methods are available for my country, when can the first payout be
>    requested, and how often after that?
>
> Thank you very much.
>
> [Name]

## Lo que añadir según la empresa

| Empresa | Añadir al correo | Por qué |
|---|---|---|
| The5ers | «I understand an EA needs prior written approval and must be my own code. What exactly do I need to send, and how long does approval take?» | El catálogo dice que piden el código y aprobación por escrito |
| FXIFY | «Is the EA approval needed for each account or once per strategy?» y «What is the maximum allocation per trader across all programs?» | En su web no apareció nada sobre EA ni sobre el tope |
| E8 Markets | «How does your consistency rule apply to an EA that trades every day?» | Tiene una regla de consistencia propia |
| FTMO | «Your limit is $400,000 per trader or strategy. If I trade my own EA only on my own accounts, does the per-strategy limit affect me?» | El tope es por operador o por estrategia |
| FundingPips | Nada más | — |
| FundedNext | «I read that EAs are only allowed on accounts below $50,000. Is that still the case, and is there an EA fee?» | Lo dice el catálogo; decide si sirve para escalar |
| Blue Guardian | Nada más | — |

## Lo que Adrián puede copiar a mano (una página por empresa)

De la página de precios de cada una: los tamaños de cuenta, el precio de cada uno y, por programa,
los objetivos de cada fase y la pérdida diaria y máxima. Con eso basta para la escalera; el resto
lo contesta soporte. Se pega en `docs/fondeo/empresas/<empresa>-precios.txt` tal cual, con la fecha
y la dirección de la página, y un agente lo pasa al formato.

Empresas que hay que copiar a mano porque no se pueden leer: The5ers, FundedNext, Blue Guardian,
E8 Markets y FundingPips (su servidor rechazó la lectura dos veces). FTMO y FXIFY se leyeron,
pero sus páginas de precios no traen las cifras en el texto: también hay que copiarlas.

## Lo que falta para poder simular cada empresa (2026-11-17)

Lo dice el programa de la escalera (`docs/objetivo-1m/referencia/escalera_empresas.py`), que deja
fuera todo lo que no está verificado en vez de inventarlo:

- **FTMO:** si el tope de 400.000 cuenta también los retos; cada cuánto se cobra después del primer
  cobro; y, de cada tamaño, el precio, los objetivos de cada fase, los días mínimos y las pérdidas
  diaria y máxima (su página de precios no trae las cifras en el texto: hay que copiarlas).
- **FXIFY:** el tope por operador, si cuenta los retos, cuántas cuentas a la vez; el primer cobro,
  la frecuencia, el reparto y cuándo devuelve la cuota; y los tamaños, precios y reglas del reto
  de una y dos fases.
- **Las otras cinco:** todo, porque no se pueden leer (ver arriba).
