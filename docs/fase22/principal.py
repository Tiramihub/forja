"""Fase 22: la lectura principal de la CRT, con la regla del registro previo y sin mirar resultados
(nada posterior a la barra de la señal). Escribe `principal.json` y lo imprime.

Uso: uv run python docs/fase22/principal.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ))

from cli.config import raiz_almacen  # noqa: E402
from core.data.almacen import Almacen  # noqa: E402
from core.data.ficha import fichas_ejemplo  # noqa: E402
from core.engine.compilar import evaluar_series  # noqa: E402
from core.engine.mercado import construir  # noqa: E402
from core.flujos.backtest import elegir_dataset  # noqa: E402
from core.graph.catalogo import CATALOGO  # noqa: E402
from core.graph.hash import hash_logica  # noqa: E402
from core.graph.migrar import cargar_fichero  # noqa: E402

DESDE = np.datetime64("2004-01-01T00:00", "ns").astype(np.int64)
HASTA = np.datetime64("2018-01-01T00:00", "ns").astype(np.int64)
GRAFOS = RAIZ / "docs" / "redes21" / "grafos"


def main() -> int:
    almacen = Almacen(raiz_almacen())
    ficha = fichas_ejemplo()["XAUUSD"]
    ds = elegir_dataset(almacen, "XAUUSD", None)
    t = almacen.leer(ds.dataset_id, "XAUUSD", "M1")
    ts = t.column("ts").to_numpy()
    t = t.filter((ts >= DESDE) & (ts < HASTA))
    m = construir(t, "M1", "D1", ficha, divisa_cuenta="USD")
    anos = (int(m.barra.ts[-1]) - int(m.barra.ts[0])) / (365.25 * 86_400e9)
    out = {"desde": "2004-01-01", "hasta": "2018-01-01", "anos": anos, "lecturas": {}}
    for lectura in ("a", "b"):
        g = cargar_fichero(GRAFOS / f"crt-oro-d1-{lectura}.json")
        ev = evaluar_series(g, m, CATALOGO)
        c2 = ev.resolver("precio.close")
        medio = ev.resolver("v1.medio")
        rr = []
        por_lado = {}
        for lado, d in (("largo", 1.0), ("corto", -1.0)):
            senal = np.nan_to_num(ev.resolver(f"senal_{lado}.senal"), nan=0.0) != 0.0
            nodo_stop = next(n for n in g.nodos if n.id == f"stop_{lado}")
            stop_ref = nodo_stop.entradas["nivel_largo" if d > 0 else "nivel_corto"]
            stop = ev.resolver(stop_ref)
            d_obj = d * (medio - c2)
            d_stop = d * (c2 - stop)
            ok = senal & (d_obj > 0) & (d_stop > 0)
            plan = np.where(ok, d_obj / np.where(d_stop > 0, d_stop, np.nan), np.nan)
            pasa = ok & (plan >= 0.5)
            rr.extend(plan[pasa].tolist())
            por_lado[lado] = {"senales": int(senal.sum()), "pasan_el_filtro": int(pasa.sum())}
        media = float(np.mean(rr)) if rr else float("nan")
        out["lecturas"][lectura] = {
            "hash_logica": hash_logica(g),
            "senales_que_pasan": len(rr),
            "senales_al_ano": len(rr) / anos,
            "rr_planeado_medio": media,
            "distancia_relativa_a_1_5": abs(media - 1.5) / 1.5,
            "por_lado": por_lado,
        }
    a, b = out["lecturas"]["a"], out["lecturas"]["b"]
    da, db = a["distancia_relativa_a_1_5"], b["distancia_relativa_a_1_5"]
    if abs(da - db) < 0.05:
        principal = min(("a", "b"), key=lambda x: abs(out["lecturas"][x]["senales_al_ano"] - 12))
        motivo = "empate en el beneficio/riesgo planeado: decide la más cercana a 12 señales al año"
    else:
        principal = "a" if da < db else "b"
        motivo = "la media de beneficio/riesgo planeado más cercana a 1,5"
    out["principal"] = principal
    out["motivo"] = motivo
    (RAIZ / "docs" / "fase22" / "principal.json").write_text(
        json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(json.dumps(out, indent=1, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
