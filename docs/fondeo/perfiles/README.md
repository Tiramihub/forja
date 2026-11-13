# Perfiles de challenges reales

**Leídos el 2026-11-13** de las webs y centros de ayuda de cada empresa (y, donde lo indico, de
un comparador). Las reglas cambian: compruébalas antes de pagar. Se usan con
`forja fondeo <estrategia> --data S --perfil docs/fondeo/perfiles/<perfil>.json`.

| Perfil | Fases (objetivo, días mín.) | Pérdida diaria | Pérdida total | Tarifa | Fuente |
|---|---|---|---|---|---|
| `ftmo-2-step-100k` | 10 % (4) y 5 % (4) | 5 % del capital inicial, desde el saldo de las 00:00 CE(S)T | 10 % fija | 540 € (precio de lista) | [ftmo.com/en/trading-objectives](https://ftmo.com/en/trading-objectives/); precio: traderssecondbrain.com |
| `ftmo-1-step-100k` | 10 % (sin mínimo) | 3 % del capital inicial | 10 % con trailing al cierre del día | 499 € | ftmo.com (objetivos y página del 1-Step) |
| `the5ers-high-stakes-100k` | 10 % (3) y 5 % (3) | 5 % | 10 % fija | 545 $ | [the5ers.com/high-stakes](https://the5ers.com/high-stakes/); precio: myfxbook.com |
| `fundednext-stellar-2-step-25k` | 8 % (5) y 5 % (5) | 5 % del saldo inicial | 10 % fija | 199,99 $ | [help.fundednext.com](https://help.fundednext.com/en/articles/17255124-stellar-2-step-challenge), fundednext.com/cfds |
| `fxify-two-phase-standard-100k` | 10 % y 5 % | 4 % del saldo de cierre del día anterior (17:00 de Nueva York) | 10 % con trailing que se para en el capital inicial | **sin verificar (0)** | [fxify.com](https://fxify.com/blog/1-step-vs-2-step-prop-firm-challenges/) |

## Aproximaciones del modelo (dilo antes de fiarte)

- **The5ers** pide 3 días **rentables** por fase (cerrar al menos un 0,5 % del capital ese día). El
  modelo de Forja cuenta días **operados**: es más permisivo que la regla real.
- **FTMO 1-Step** tiene la regla de consistencia del 50 % (el mejor día no puede pasar del 50 % del
  beneficio total): el modelo la aplica para pasar la fase.
- **FundedNext** solo permite EA en cuentas de menos de 50 000 (por eso el perfil es de 25K) y cobra
  una tarifa aparte por usar EA, que no está en la tarifa del perfil.
- **FXIFY**: su tarifa de 100K no aparecía en las páginas leídas. Con tarifa 0, el criterio de coste
  por pase siempre sale bien: mírala tú antes de decidir.
- **E8 Markets** no tiene perfil: sus programas actuales tienen un tope de beneficio diario (solo
  cuenta un 2 % al día) y drawdown dinámico, que el modelo de Forja no representa.
- **Noticias y fin de semana**: ninguno de estos perfiles las marca como prohibidas (los cinco
  programas permiten mantener el fin de semana según sus páginas); si tu cuenta las prohíbe, pon
  `fin_de_semana` o `noticias` a `true`.
