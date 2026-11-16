# ruff: noqa
import numpy as np, importlib.util, sys
spec = importlib.util.spec_from_file_location("esc", sys.argv[1]); 
src = open(sys.argv[1], encoding="utf-8").read().split("rng = np.random.default_rng")[0]
exec(src)
def camino_n(rng, sharpe, vol, n0, dias=252, objetivo=1_000_000):
    mu = sharpe * vol / np.sqrt(252); r = rng.normal(mu, vol, dias)
    cuentas = [[5_000, 1, 0.0, 0] for _ in range(n0)]; caja = 0.0; bolsillo = n0 * 40.0; cobrado = 0.0; max_fond = 0
    for d in range(dias):
        comprometido = sum(c[0] for c in cuentas)
        while True:
            op = [t for t in TAM if FEE[t] <= caja and comprometido + t <= 1_400_000]
            if op: t = max(op); caja -= FEE[t]; cuentas.append([t, 1, 0.0, 0]); comprometido += t
            elif not cuentas:
                bolsillo += n0 * 40.0; cuentas += [[5_000, 1, 0.0, 0] for _ in range(n0)]; comprometido += 5_000 * n0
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
                    p = 0.8 * c[2] * c[0]; caja += p; cobrado += p; c[2] = 0.0; c[3] = 0
            vivas.append(c)
        cuentas = vivas
        fond = sum(c[0] for c in cuentas if c[1] == 3); max_fond = max(max_fond, fond)
        if fond >= objetivo: return True, d, bolsillo, max_fond, cobrado
    return False, None, bolsillo, max_fond, cobrado
rng = np.random.default_rng(7); N = 2000
print("n0 sharpe vol | P(1M en 12m) | mediana dias | mediana max fondeado | mediana cobrado | bolsillo medio")
for n0 in (1, 5, 10, 20):
    for vol in (0.01, 0.015):
        for sh in (1.0, 2.0, 3.0):
            R = [camino_n(rng, sh, vol, n0) for _ in range(N)]; ok = [x for x in R if x[0]]
            print(f"{n0:2d} {sh:3.1f} {vol*100:3.1f}% | {len(ok)/N*100:5.1f}% | {int(np.median([x[1] for x in ok])) if ok else '-':>4} | {int(np.median([x[3] for x in R])):>8} | {int(np.median([x[4] for x in R])):>7} | {np.mean([x[2] for x in R]):6.0f}")
