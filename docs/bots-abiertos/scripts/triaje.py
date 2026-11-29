# ruff: noqa
"""Fase 23, paso 0: aplica las reglas del triaje (`docs/bots23/triaje.md`) y busca los patrones de
«mira el futuro» (`docs/bots23/mira-futuro.md`) en el fichero entero de cada estrategia fijada. Lee
los ficheros como texto; nunca los ejecuta. También saca la temporalidad declarada donde la plataforma
la pone fuera de freqtrade (Zenbot `period`, Gekko/WolfBot `candleSize` en su configuración).

Uso: uv run python docs/bots-abiertos/scripts/triaje.py
"""

import json
import re
from collections import Counter
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[3]
FIJADOS = RAIZ / "docs" / "bots-abiertos" / "fijados.jsonl"
SALIDA = RAIZ / "docs" / "bots23" / "triaje.jsonl"

FUTURO = {
    "desplazamiento_negativo": r"\.shift\(\s*-\s*\d",
    "ventana_centrada": r"center\s*=\s*True",
    "relleno_atras": r"\.bfill\(|fillna\(\s*method\s*=\s*['\"]bfill",
    "remuestreo_interpolado": r"resample\([^)]*\)\s*\.\s*interpolate\(",
    "extremos_serie": r"argrelextrema|\]\.max\(\)\s*[-+*/]|\]\.min\(\)\s*[-+*/]",
    "ultima_vela": r"\.iloc\[\s*-1\s*\]",
    "fusion_manual": r"informative[^\n]*\.(merge|join)\(",
    "zigzag_fractal": r"zigzag|fractal",
}


def leer(local):
    p = RAIZ / local
    return p.read_text(encoding="utf-8", errors="replace") if p.exists() else ""


def triaje(r, t):
    plat, ruta, low = r["plataforma"], r["ruta"], t.lower()
    if plat == "hummingbot" and "controllers/directional_trading/" not in ruta:
        return "T1"
    if plat == "nautilus" and re.search(r"market_maker|delta_neutral|orderbook_imbalance|hurst_vpin|grid_mm", ruta):
        return "T1"
    if plat == "superalgos":
        return "T1"
    if plat in ("wolfbot", "gekko") and re.search(r"arbitrage|marketmak|market_mak", ruta.lower() + " " + low[:3000]):
        return "T1"
    if re.search(r"grid|dca", ruta.lower()) and plat in ("opentrader", "octobot", "wolfbot", "gekko"):
        return "T2"
    if re.search(r"position_adjustment_enable\s*=\s*true", low):
        return "T2"
    if plat in ("octobot", "crypto-signal"):
        return "T3"
    if re.search(r"freqai|\.predict\(|sklearn|tensorflow|torch\b|neataptic|neural|convnet", low):
        return "T4"
    if re.search(r"twitter|reddit|sentiment|news_?api|telegram_signal", low):
        return "T5"
    m = re.search(r"def informative_pairs\(.*?\n(.*?)(?:\n    def |\Z)", t, re.S)
    if m and re.search(r"['\"][A-Z0-9]{2,10}/[A-Z]{3,5}['\"]", m.group(1)):
        return "T6"
    m = re.search(r"def confirm_trade_entry\(.*?\n(.*?)(?:\n    def |\Z)", t, re.S)
    if m and re.sub(r"\s|#.*|\"\"\".*?\"\"\"", "", m.group(1), flags=re.S) not in ("returnTrue", ""):
        return "T7"
    if plat in ("backtrader", "backtesting.py", "fastquant") or (plat == "lumibot" and "example_strategies" in ruta):
        return "T8"
    if plat == "wolfbot" and re.search(r"extends\s+(Abstract(Stop|TakeProfit|Orderer)\w*|\w*(StopLoss|TakeProfit|Stop)\w*Strategy)", t):
        return "T9"
    return None


def temporalidad(r, t):
    plat = r["plataforma"]
    if plat == "freqtrade":
        m = re.search(r"^\s*(?:timeframe|ticker_interval)\s*=\s*['\"](\w+)['\"]", t, re.M)
        return m.group(1) if m else None
    if plat == "zenbot":
        m = re.search(r"this\.option\(\s*['\"]period['\"][^)]*?['\"](\d+[mhd])['\"]", t)
        return m.group(1) if m else None
    if plat in ("gekko", "wolfbot"):
        for p in r.get("parametros") or []:
            tp = leer(f"data_store/bots-abiertos/codigo/{r['fuente'].replace('/', '__')}/{p}")
            m = re.search(r"candle_?size\s*[=:]\s*(\d+)", tp, re.I)
            if m:
                return f"{m.group(1)}m"
    return None


def main():
    filas = [json.loads(x) for x in FIJADOS.read_text(encoding="utf-8").splitlines()]
    out = []
    for r in filas:
        t = leer(r["local"])
        futuro = sorted(k for k, p in FUTURO.items() if re.search(p, t, re.I))
        out.append({"id": r["id"], "plataforma": r["plataforma"], "regla_triaje": triaje(r, t),
                    "temporalidad_declarada": temporalidad(r, t), "patrones_futuro": futuro,
                    "fecha_publicacion": r.get("fecha_publicacion"), "leido": bool(t)})
    SALIDA.write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in out) + "\n", encoding="utf-8")
    dentro = [x for x in out if not x["regla_triaje"]]
    print(f"{len(out)} leídas; dentro {len(dentro)}; fuera {len(out) - len(dentro)}")
    print("por regla:", dict(Counter(x["regla_triaje"] for x in out if x["regla_triaje"])))
    print("dentro por plataforma:", dict(Counter(x["plataforma"] for x in dentro)))
    print("dentro con fecha < 2022:", Counter(x["plataforma"] for x in dentro if (x["fecha_publicacion"] or "9") < "2022-01-01"))
    print("con algún patrón de futuro (dentro):", sum(1 for x in dentro if x["patrones_futuro"]))
    print("temporalidad declarada (dentro):", Counter(x["temporalidad_declarada"] or "—" for x in dentro).most_common(10))


if __name__ == "__main__":
    main()
