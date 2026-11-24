# ruff: noqa: E501
"""Los números de B2 del plan de la fase 19 (docs/plan-fase-19.md): lo ya mirado, el universo, la
amplitud frente al coste a la hora del fixing de Londres y la potencia.

Solo lectura. Del registro solo se leen simbolo, tipo, timeframe, desde, hasta, cuenta_seleccion y
params_json (nunca métricas). Del almacén solo se leen barras M1 anteriores al 2018-01-01 (el
descubrimiento). La amplitud es **sin signo** (|cambio| de 16:05 a 16:35 Londres): no mide ninguna
regla. Determinista, sin azar.

Uso: uv run python docs/sesiones19/numeros.py
"""

from __future__ import annotations

import collections
import importlib.util
import json
import math
import sqlite3
import sys
from pathlib import Path

import numpy as np
from scipy import stats

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ))

from cli.config import raiz_almacen  # noqa: E402
from core.data.almacen import Almacen  # noqa: E402
from core.data.ficha import fichas_ejemplo  # noqa: E402
from core.data.tiempo import DIA_NS, Calendario  # noqa: E402
from core.flujos.backtest import elegir_dataset  # noqa: E402

_spec = importlib.util.spec_from_file_location("n18", RAIZ / "docs" / "spot18" / "numeros.py")
n18 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(n18)

DIVISAS_USD = ["EURUSD", "GBPUSD", "USDJPY", "USDCHF", "USDCAD", "AUDUSD", "NZDUSD"]
CODEX = {"EURUSD": "reglas intradía M01–M16 (2016–2023)", "GBPUSD": "reglas intradía M01–M16 (2016–2023)",
         "AUDUSD": "reglas intradía M01–M16 (2016–2023)", "USDJPY": "5.660 combinaciones de Tokio"}
INICIO = "2004-01-01"  # inicio fiable de las divisas (fase 18), AUDUSD 2008
FIN_DESC = "2018-01-01"
ENTRADA, SALIDA = (16, 5), (16, 34)  # M1 de entrada (apertura) y última M1 (cierre): 16:05 a 16:35
DIR = RAIZ / "docs" / "sesiones19"


def lo_mirado(con: sqlite3.Connection) -> dict:
    cortes = dict(con.execute("SELECT simbolo, corte FROM corte_holdout").fetchall())
    desde = n18.ns(FIN_DESC + "T00:00:00Z")
    out = {}
    for s in DIVISAS_USD:
        c = n18.ns(cortes[s])
        sel, cal, marca = collections.Counter(), 0, 0
        for tipo, _tf, cs, d, h, pj in con.execute(
            "SELECT tipo, timeframe, cuenta_seleccion, desde, hasta, params_json FROM prueba WHERE simbolo = ?", (s,)
        ):
            if not d or not h:
                continue
            try:
                dn, hn = n18.ns(d), n18.ns(h)
            except ValueError:
                continue
            if dn >= c or hn <= desde:
                continue
            if cs != 1:
                cal += 1
                continue
            fam, motivo = n18.familia_f18(tipo, json.loads(pj))
            sel[fam or f"sin_familia:{motivo}"] += 1
            if fam is None:
                marca += 1
        out[s] = {"corte": cortes[s], "seleccion": dict(sel), "calibracion": cal,
                  "marca_forja": marca, "codex": CODEX.get(s),
                  "limpio": marca == 0 and s not in CODEX,
                  "anios_confirmacion": round((c - desde) / (365.25 * 86400e9), 2)}
    return out


def amplitud(almacen: Almacen, s: str) -> dict:
    ficha = fichas_ejemplo()[s]
    ds = elegir_dataset(almacen, s, None)
    tab = almacen.leer(ds.dataset_id, s, "M1")
    col = {k: tab.column(k).to_numpy() for k in ("ts", "open", "close", "ask_open", "ask_close")}
    ts = np.asarray(col["ts"], np.int64)
    m = (ts >= n18.ns(INICIO + "T00:00:00Z")) & (ts < n18.ns(FIN_DESC + "T00:00:00Z"))
    col = {k: np.asarray(v)[m] for k, v in col.items()}
    loc = Calendario("Europe/London", "00:00").local(col["ts"])
    dia = loc // DIA_NS
    hm = (loc % DIA_NS) // (60 * 10**9)
    dow = (dia + 3) % 7
    ie = np.flatnonzero((hm == ENTRADA[0] * 60 + ENTRADA[1]) & (dow < 5))
    ix = np.flatnonzero(hm == SALIDA[0] * 60 + SALIDA[1])
    pos = {int(d): i for d, i in zip(dia[ix], ix, strict=True)}
    pares = [(i, pos[int(dia[i])]) for i in ie if int(dia[i]) in pos]
    e = np.array([p[0] for p in pares])
    x = np.array([p[1] for p in pares])
    pip = ficha.punto * 10
    medio_e = (col["open"][e] + col["ask_open"][e]) / 2
    medio_x = (col["close"][x] + col["ask_close"][x]) / 2
    amp = np.abs(medio_x - medio_e) / pip
    dif = ((col["ask_open"][e] - col["open"][e]) + (col["ask_close"][x] - col["close"][x])) / 2 / pip
    # Valor del pip por lote, en la divisa de beneficio y luego en USD (las siete llevan USD).
    pip_benef = ficha.contrato * pip
    valor_pip = pip_benef if ficha.divisa_beneficio == "USD" else pip_benef / medio_e
    com = ficha.comision / valor_pip * np.ones(len(e))
    coste = dif + com
    dias = dia[e]
    meses = np.array([np.datetime64(int(d), "D").astype("datetime64[M]").astype(int) for d in dias])
    ultimo = np.zeros(len(e), bool)
    for mm in np.unique(meses):
        idx = np.flatnonzero(meses == mm)
        ultimo[idx[np.argmax(dias[idx])]] = True  # último día hábil con datos del mes
    # Forma binaria (15 min): con la entrada degradada (16:06) y el vencimiento a las 16:21, la parte
    # de los contratos cuyo |cambio| no supera medio diferencial pierde se apueste al lado que se
    # apueste. Sin signo: no mide ninguna regla.
    pos06 = {int(d): i for d, i in zip(dia[hm == 16 * 60 + 6], np.flatnonzero(hm == 16 * 60 + 6), strict=True)}
    pos20 = {int(d): i for d, i in zip(dia[hm == 16 * 60 + 20], np.flatnonzero(hm == 16 * 60 + 20), strict=True)}
    bin_e = np.array([pos06.get(int(d), -1) for d in dias])
    bin_x = np.array([pos20.get(int(d), -1) for d in dias])
    okb = (bin_e >= 0) & (bin_x >= 0)
    mb_e = (col["open"][bin_e[okb]] + col["ask_open"][bin_e[okb]]) / 2
    mb_x = (col["close"][bin_x[okb]] + col["ask_close"][bin_x[okb]]) / 2
    hs = (col["ask_open"][bin_e[okb]] - col["open"][bin_e[okb]]) / 2
    dentro = np.abs(mb_x - mb_e) <= hs
    res = {}
    for nombre, sel in (("L1", np.ones(len(e), bool)), ("L2", ultimo)):
        a, c = amp[sel], coste[sel]
        res[nombre] = {"dias": int(sel.sum()), "amplitud_media": round(float(a.mean()), 2),
                       "amplitud_mediana": round(float(np.median(a)), 2),
                       "coste_medio": round(float(c.mean()), 2),
                       "diferencial_medio": round(float(dif[sel].mean()), 2),
                       "comision_pips": round(float(com[sel].mean()), 2),
                       "amplitud_entre_coste": round(float(a.mean() / c.mean()), 2),
                       "binaria_dentro_medio_dif": round(float(dentro[sel[okb]].mean()), 3),
                       "binaria_acierto_necesario_fuera": round(float((1 / 1.8) / (1 - dentro[sel[okb]].mean())), 3)}
    return res


def potencia_binaria(n_efectivo: float, acierto: float, alfa: float = 0.01, eq: float = 1 / 1.8) -> float:
    se0 = math.sqrt(eq * (1 - eq) / n_efectivo)
    crit = eq + stats.norm.ppf(1 - alfa) * se0
    se1 = math.sqrt(acierto * (1 - acierto) / n_efectivo)
    return float(1 - stats.norm.cdf((crit - acierto) / se1))


def potencia_spot(sharpe: float, anios: float, alfa: float = 0.01) -> float:
    return float(1 - stats.norm.cdf(stats.norm.ppf(1 - alfa) - sharpe * math.sqrt(anios)))


def main() -> int:
    con = sqlite3.connect(f"file:{raiz_almacen() / 'forja.sqlite'}?mode=ro", uri=True)
    mirado = lo_mirado(con)
    almacen = Almacen(raiz_almacen())
    amp = {s: amplitud(almacen, s) for s in DIVISAS_USD}
    limpios = [s for s in DIVISAS_USD if mirado[s]["limpio"]]
    anios = min(mirado[s]["anios_confirmacion"] for s in limpios) if limpios else 0.0
    pot = {}
    for h, por_anio in (("L1", 250), ("L2", 12)):
        n = len(limpios) * por_anio * anios
        pot[h] = {"contratos": round(n), "binaria": {}, "spot": {}}
        for factor, etiqueta in ((1.0, "independientes"), (0.5, "mitad efectivos (mismo día)")):
            pot[h]["binaria"][etiqueta] = {f"{a:.2f}": round(potencia_binaria(n * factor, a), 3)
                                           for a in (0.57, 0.58, 0.60, 0.62, 0.65)}
        pot[h]["spot"] = {f"{sr}": round(potencia_spot(sr, anios), 3) for sr in (0.5, 0.8, 1.0, 1.2, 1.5)}
    datos = {"lo_mirado": mirado, "limpios": limpios, "anios_confirmacion": anios,
             "amplitud": amp, "potencia": pot}
    (DIR / "numeros.json").write_text(json.dumps(datos, indent=1, ensure_ascii=False, default=str), encoding="utf-8")
    print(json.dumps(datos, indent=1, ensure_ascii=False, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
