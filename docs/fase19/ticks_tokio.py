# ruff: noqa: E501
"""Tokio con ticks: ¿con qué precisión hay que entrar? (fase 19, tras la parte A).

La regla `usdjpy-tokio-calendario-put-10m` (contrato 4, medida `binaria-648d54fdfdfa01d9`) se mide
otra vez con los **ticks** de Dukascopy, solo en sus contratos **anteriores al corte** del holdout
de USDJPY (2023-08-22): tramo ya visto. El holdout no se toca.

Para cada contrato, la entrada de la regla es T0 (la apertura de la M5 siguiente a la señal, las
00:55 UTC). Con un retraso de `d` segundos:
- precio de entrada: el último tick con hora <= T0 + d (la cotización vigente); medio = (ask+bid)/2;
- vencimiento a T0 + d + 600 s, liquidado con el **M1** del almacén (Dukascopy no deja bajar más
  ticks): el medio de apertura del minuto del vencimiento si cae en sus primeros 30 s, o el del
  minuto siguiente si no (error de 30 s como mucho en la liquidación; la entrada va al segundo);
- PUT: gana si el medio de vencimiento queda por debajo del precio de ejercicio. El precio de
  ejercicio es el medio («al medio») o el medio menos medio diferencial del tick de entrada («medio
  diferencial en contra»).

Cada configuración (retraso × precio) va al registro como una prueba descriptiva (quantlab, no
cuenta como selección). Determinista, sin azar. Los ticks quedan en la caché de descargas.

Solo los `--ultimos` contratos antes del corte (300 por defecto, 2017–2023): Dukascopy limita las
descargas (datafeed 503, jetta 403 en ticks), así que se pide una hora por contrato, con calma.

Uso: uv run python docs/fase19/ticks_tokio.py [--ultimos N] [--solo-bajar]
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
from scipy import stats

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ))

from cli.config import raiz_almacen  # noqa: E402
from core.binarias import CONTRATO_4, contratos, equilibrio, resultados_de  # noqa: E402
from core.data.almacen import Almacen  # noqa: E402
from core.data.descargar import ErrorDescarga, catalogo  # noqa: E402
from core.data.descargar import dukascopy as desc  # noqa: E402
from core.data.ficha import fichas_ejemplo  # noqa: E402
from core.data.formato import ts_a_iso  # noqa: E402
from core.engine.motor import Config  # noqa: E402
from core.flujos.backtest import costes_de, params_de  # noqa: E402
from core.flujos.binarias import senal_y_direccion  # noqa: E402
from core.flujos.quantlab import mercado_hasta_corte  # noqa: E402
from core.graph.hash import hash_familia, hash_logica  # noqa: E402
from core.graph.migrar import cargar_fichero  # noqa: E402
from core.trials.registro import Prueba, Registro  # noqa: E402

MEDIDA = "binaria-648d54fdfdfa01d9"
RETRASOS = (0, 1, 2, 3, 5, 10, 15, 20, 30, 45, 60)
VENCIMIENTO_S = 600
PAGO = 0.8
DIR = RAIZ / "docs" / "fase19"


def entradas_previas(almacen: Almacen, reg: Registro) -> tuple[list[int], str, str, object]:
    carpeta = almacen.raiz / "resultados" / MEDIDA
    g = cargar_fichero(carpeta / "estrategia.json")
    m, _ficha, ds_id, corte, _ = mercado_hasta_corte("USDJPY", "M5", almacen, reg)
    senal, d = senal_y_direccion(g, m)
    assert d == -1
    r = resultados_de(m, 2, CONTRATO_4)
    sel = np.flatnonzero(contratos(senal, r.valido, 2))
    return [int(m.barra.ts[t + 1]) for t in sel], ds_id, corte, g


def bajar(d: desc.Descargador, t0: int) -> tuple[np.ndarray, np.ndarray, np.ndarray] | None:
    """Los ticks de la hora de la entrada (la entrada con retraso cae dentro de ella)."""
    h = datetime.fromtimestamp(t0 / 1e9, UTC).replace(minute=0, second=0, microsecond=0)
    t, _ = d._ticks_hora(h.date(), h.hour)  # la API horaria del descargador de Forja
    if t is None:
        return None
    orden = np.argsort(t.ts_ms, kind="stable")
    return t.ts_ms.astype(np.int64)[orden], t.ask[orden], t.bid[orden]


def vigente(ts: np.ndarray, instante_ms: int) -> int:
    """Índice del último tick con hora <= instante, o -1."""
    return int(np.searchsorted(ts, instante_ms, side="right")) - 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--solo-bajar", action="store_true")
    ap.add_argument("--ultimos", type=int, default=300)
    args = ap.parse_args()
    almacen = Almacen(raiz_almacen())
    with Registro(almacen.raiz / "forja.sqlite") as reg:
        todas, ds_id, corte, g = entradas_previas(almacen, reg)
        m1 = almacen.leer(ds_id, "USDJPY", "M1")
    entradas = todas[-args.ultimos :]
    corte_ns = int(datetime.fromisoformat(corte.replace("Z", "+00:00")).timestamp() * 1e9)
    assert max(entradas) + (VENCIMIENTO_S + 120) * 10**9 < corte_ns, "un contrato toca el holdout"
    m = catalogo.buscar(catalogo.cargar(), "USDJPY", "dukascopy")
    # Los ticks horarios solo responden en `datafeed` (jetta da 403 en ticks): a ritmo prudente.
    d = desc.Descargador(m.codigo, almacen.raiz / "descargas", escala_esperada=m.escala,
                         opciones=desc.Opciones(backend="datafeed", intervalo_s=90.0,
                                                reintentos=4, espera_base_s=120.0,
                                                saltar_sabados=True))  # fmt: skip
    d.escala_vista = m.escala
    ticks = {}
    for i, t0 in enumerate(entradas):
        try:
            ticks[t0] = bajar(d, t0)
        except ErrorDescarga as e:  # tras los reintentos: se para y se puede reanudar (caché)
            print(f"  parado en {i}/{len(entradas)}: {str(e)[:120]}", flush=True)
            return 2
        if i % 20 == 0:
            print(f"  {i}/{len(entradas)}", flush=True)
    if args.solo_bajar:
        return 0
    pip = fichas_ejemplo()["USDJPY"].punto * 10
    m1_ts = m1.column("ts").to_numpy().astype(np.int64)
    m1_medio = (m1.column("open").to_numpy() + m1.column("ask_open").to_numpy()) / 2
    filas = []
    sin_ticks = sum(v is None for v in ticks.values())
    for r_s in RETRASOS:
        for precio in ("medio", "medio_diferencial"):
            gana = n = 0
            mdif = []
            for t0, x in ticks.items():
                if x is None:
                    continue
                ts, ask, bid = x
                e_ms = t0 // 10**6 + r_s * 1000
                i = vigente(ts, e_ms)
                if i < 0 or ts[i] < e_ms - 60_000:  # sin cotización en el último minuto
                    continue
                v_ms = e_ms + VENCIMIENTO_S * 1000
                minuto = (v_ms // 60_000 + (1 if v_ms % 60_000 >= 30_000 else 0)) * 60_000
                k = int(np.searchsorted(m1_ts, minuto * 10**6))
                if k >= len(m1_ts) or m1_ts[k] != minuto * 10**6:
                    continue
                medio_e = (ask[i] + bid[i]) / 2
                hs = (ask[i] - bid[i]) / 2
                strike = medio_e - (hs if precio == "medio_diferencial" else 0.0)
                medio_x = m1_medio[k]
                n += 1
                gana += int(medio_x < strike)
                mdif.append(hs / pip)
            acierto = gana / n if n else float("nan")
            p = float(stats.binomtest(gana, n, equilibrio(PAGO), alternative="greater").pvalue) if n else 1.0
            filas.append({"retraso_s": r_s, "precio": precio, "n": n, "aciertos": gana,
                          "acierto": acierto, "p_equilibrio": p,
                          "medio_diferencial_pips_mediana": float(np.median(mdif)) if mdif else None})  # fmt: skip
    ficha = fichas_ejemplo()["USDJPY"]
    desde, hasta = ts_a_iso(min(entradas)), ts_a_iso(max(entradas) + VENCIMIENTO_S * 10**9)
    with Registro(almacen.raiz / "forja.sqlite") as reg:
        for f in filas:
            reg.registrar(Prueba(
                hash_logica=hash_logica(g), hash_familia=hash_familia(g), dataset_id=ds_id,
                simbolo="USDJPY", timeframe="M5", tramo="is", desde=desde, hasta=hasta,
                tipo="quantlab", cuenta_seleccion=False,
                params=params_de(g) | {"binaria.vencimiento": 2, "binaria.pago": PAGO,
                                       "binaria.contrato": CONTRATO_4,
                                       "ticks.retraso_s": f["retraso_s"], "ticks.precio": f["precio"]},
                costes_hash=costes_de(ficha, Config()).hash, semilla=0,
                metricas={"n": f["n"], "acierto": f["acierto"], "p": f["p_equilibrio"]},
                manifiesto_ruta="docs/fase19/ticks_tokio.json",
            ))  # fmt: skip
    datos = {"medida": MEDIDA, "contratos": len(entradas), "contratos_antes_del_corte": len(todas),
             "sin_ticks": sin_ticks,
             "desde": desde, "hasta": hasta, "corte": corte, "equilibrio": equilibrio(PAGO),
             "filas": filas}  # fmt: skip
    (DIR / "ticks_tokio.json").write_text(json.dumps(datos, indent=1, ensure_ascii=False), encoding="utf-8")
    for f in filas:
        print(f"  {f['retraso_s']:>3} s  {f['precio']:<18} {100 * f['acierto']:.1f} %  (n {f['n']}, p {f['p_equilibrio']:.3g})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
