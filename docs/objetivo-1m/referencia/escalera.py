# ruff: noqa
"""Simulación de referencia de la escalera de fondeo (objetivo 1 M). Es un guion de planificación,
no parte de Forja: la tarea E1 lo reproduce y lo sustituye.

Supuestos: rentabilidad diaria normal de media Sharpe*vol/raiz(252); reto de 2 fases (10 % y 5 %),
con 4 días mínimos por fase; pérdida máxima del 10 % fija y diaria del 5 % (al cierre); fondeada
con reparto del 80 % y cobro cada 10 días hábiles si hay beneficio (el saldo vuelve al inicial);
todas las cuentas reciben la misma rentabilidad; con la caja se compra el reto más grande que se
pueda pagar (hasta 200k por cuenta y 1,4 M comprometidos); si mueren todas las cuentas, se
recompran las n0 de 5.000 del principio, como mucho RONDAS veces en total (tope de bolsillo).
Dos medidas de éxito: tocar 1 M fondeado algún día, y mantenerlo 20 días hábiles seguidos.

Uso: uv run python -I docs/objetivo-1m/referencia/escalera.py > docs/objetivo-1m/referencia/salida.txt
"""
import numpy as np

TAM = [5_000, 10_000, 25_000, 50_000, 100_000, 200_000]
FEE = {5_000: 40, 10_000: 90, 25_000: 200, 50_000: 300, 100_000: 540, 200_000: 1080}
RONDAS = 3
OBJ = 1_000_000


def camino(rng, sharpe, vol, n0, dias):
    r = rng.normal(sharpe * vol / np.sqrt(252), vol, dias)
    cuentas = [[5_000, 1, 0.0, 0] for _ in range(n0)]  # tamaño, fase (3 = fondeada), equity, días
    caja, bolsillo, rondas, cobrado = 0.0, n0 * 40.0, 1, 0.0
    toca, seguidos, mantiene, max_fond = False, 0, False, 0
    for d in range(dias):
        comprometido = sum(c[0] for c in cuentas)
        while True:
            op = [t for t in TAM if FEE[t] <= caja and comprometido + t <= 1_400_000]
            if op:
                t = max(op); caja -= FEE[t]; cuentas.append([t, 1, 0.0, 0]); comprometido += t
            elif not cuentas and rondas < RONDAS:
                rondas += 1; bolsillo += n0 * 40.0
                cuentas += [[5_000, 1, 0.0, 0] for _ in range(n0)]; comprometido += 5_000 * n0
            else:
                break
        vivas = []
        for c in cuentas:
            if r[d] <= -0.05:
                continue
            c[2] += r[d]; c[3] += 1
            if c[2] <= -0.10:
                continue
            if c[1] == 1 and c[2] >= 0.10 and c[3] >= 4:
                c[1], c[2], c[3] = 2, 0.0, 0
            elif c[1] == 2 and c[2] >= 0.05 and c[3] >= 4:
                c[1], c[2], c[3] = 3, 0.0, 0
            elif c[1] == 3 and c[3] >= 10 and c[2] > 0:
                p = 0.8 * c[2] * c[0]; caja += p; cobrado += p; c[2], c[3] = 0.0, 0
            vivas.append(c)
        cuentas = vivas
        fond = sum(c[0] for c in cuentas if c[1] == 3)
        max_fond = max(max_fond, fond)
        if fond >= OBJ:
            toca = True; seguidos += 1; mantiene = mantiene or seguidos >= 20
        else:
            seguidos = 0
    return toca, mantiene, bolsillo, max_fond, cobrado


def main():
    rng = np.random.default_rng(20261116)
    N = 2000
    print(f"N={N} caminos por celda; RONDAS={RONDAS}; semilla 20261116")
    print("dias n0 sharpe vol | toca 1M | mantiene 20d | algun cobro | mediana max fondeado | bolsillo medio | bolsillo p90")
    for dias in (252, 190, 165):
        for n0 in (1, 5, 10, 20):
            for sh in (0.0, 1.0, 1.5, 2.0, 3.0):
                for vol in (0.010, 0.015):
                    R = [camino(rng, sh, vol, n0, dias) for _ in range(N)]
                    b = np.array([x[2] for x in R])
                    print(f"{dias} {n0:2d} {sh:3.1f} {vol*100:3.1f}% | {np.mean([x[0] for x in R])*100:5.1f}% | "
                          f"{np.mean([x[1] for x in R])*100:5.1f}% | {np.mean([x[4] > 0 for x in R])*100:5.1f}% | "
                          f"{int(np.median([x[3] for x in R])):>8} | {b.mean():6.0f} | {np.percentile(b, 90):6.0f}")


if __name__ == "__main__":
    main()
