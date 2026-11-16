# ruff: noqa
"""Simulación de la escalera de fondeo: de retos de 5.000 a 1.000.000 de capital fondeado.
Supuestos: reto de 2 fases (10 % y 5 %), pérdida máxima 10 % fija, diaria 5 %; reparto 80 %,
retiro cada 10 días hábiles; todas las cuentas operan la misma estrategia (misma rentabilidad
diaria); con lo cobrado se compra el reto más grande que se pueda pagar (hasta 200k por cuenta)."""
import numpy as np, sys
TAM = [5_000, 10_000, 25_000, 50_000, 100_000, 200_000]
FEE = {5_000: 40, 10_000: 90, 25_000: 200, 50_000: 300, 100_000: 540, 200_000: 1080}
def camino(rng, sharpe, vol, dias=252, objetivo=1_000_000):
    mu = sharpe * vol / np.sqrt(252)
    r = rng.normal(mu, vol, dias)
    cuentas = []  # [tam, fase(1,2,3=fondeada), equity_rel, dias_desde_retiro]
    caja = 0.0; bolsillo = 0.0; primer_cobro = None; max_fond = 0; cobrado = 0.0
    for d in range(dias):
        comprometido = sum(c[0] for c in cuentas)
        # compras
        while True:
            op = [t for t in TAM if FEE[t] <= caja and comprometido + t <= 1_400_000]
            if op:
                t = max(op); caja -= FEE[t]; cuentas.append([t, 1, 0.0, 0]); comprometido += t
            elif not cuentas:
                bolsillo += FEE[5_000]; cuentas.append([5_000, 1, 0.0, 0]); comprometido += 5_000
            else: break
        vivas = []
        for c in cuentas:
            if r[d] <= -0.05: continue
            c[2] += r[d]
            if c[2] <= -0.10: continue
            if c[1] == 1 and c[2] >= 0.10: c[1], c[2] = 2, 0.0
            elif c[1] == 2 and c[2] >= 0.05: c[1], c[2], c[3] = 3, 0.0, 0
            elif c[1] == 3:
                c[3] += 1
                if c[3] >= 10 and c[2] > 0:
                    pago = 0.8 * c[2] * c[0]; caja += pago; cobrado += pago; c[2] = 0.0; c[3] = 0
                    if primer_cobro is None: primer_cobro = d
            vivas.append(c)
        cuentas = vivas
        fond = sum(c[0] for c in cuentas if c[1] == 3)
        max_fond = max(max_fond, fond)
        if fond >= objetivo: return True, d, bolsillo, primer_cobro, max_fond, cobrado
    return False, None, bolsillo, primer_cobro, max_fond, cobrado
rng = np.random.default_rng(20261116)
N = 3000
print("sharpe vol_dia | P(1M en 12m) | mediana dias a 1M | P(algun cobro) | mediana max fondeado | mediana cobrado | bolsillo medio")
for vol in (0.005, 0.01, 0.015):
    for sh in (0.0, 0.5, 1.0, 1.5, 2.0, 3.0):
        R = [camino(rng, sh, vol) for _ in range(N)]
        ok = [x for x in R if x[0]]
        print(f"{sh:4.1f} {vol*100:4.1f}% | {len(ok)/N*100:5.1f}% | {int(np.median([x[1] for x in ok])) if ok else '-':>4} | {np.mean([x[3] is not None for x in R])*100:5.1f}% | {int(np.median([x[4] for x in R])):>8} | {int(np.median([x[5] for x in R])):>7} | {np.mean([x[2] for x in R]):6.0f}")
