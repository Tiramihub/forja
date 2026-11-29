# ruff: noqa  (herramienta de una vez de la búsqueda de bots abiertos; se lee como texto, no ejecuta nada descargado)
"""Extrae de cada fichero de estrategia (datos no confiables: solo se leen como texto) lo que hace
falta para escribir su ficha después: nombre, temporalidad, indicadores, stop, objetivo y el código
de entrada y salida. Nunca ejecuta nada."""

import hashlib
import json
import re
import sys
from pathlib import Path

arbol = json.load(open(sys.argv[1], encoding="utf-8"))
datos = Path(sys.argv[2])
salida = Path(sys.argv[3])
salida.mkdir(parents=True, exist_ok=True)

PLATAFORMA = {
    "freqtrade/freqtrade-strategies": "freqtrade",
    "davidzr/freqtrade-strategies": "freqtrade",
    "paulcpk/freqtrade-strategies-that-work": "freqtrade",
    "iterativv/NostalgiaForInfinity": "freqtrade",
    "jesse-ai/example-strategies": "jesse",
    "ysdede/jesse_strategies": "jesse",
    "gabrielweich/jesse-strategies": "jesse",
    "Drakkar-Software/OctoBot-Tentacles": "octobot",
    "hummingbot/hummingbot": "hummingbot",
    "Superalgos/Superalgos": "superalgos",
    "Superalgos/Algorithmic-Trading-Plugins": "superalgos",
    "DeviaVir/zenbot": "zenbot",
    "askmike/gekko": "gekko",
    "xFFFFF/Gekko-Strategies": "gekko",
    "mementum/backtrader": "backtrader",
    "Lumiwealth/lumibot": "lumibot",
    "Lumiwealth/lumibot-strategies": "lumibot",
    "nautechsystems/nautilus_trader": "nautilus",
    "Haehnchen/crypto-trading-bot": "crypto-trading-bot",
    "Ekliptor/WolfBot": "wolfbot",
    "kernc/backtesting.py": "backtesting.py",
    "Open-Trader/opentrader": "opentrader",
    "enzoampil/fastquant": "fastquant",
    "CryptoSignal/Crypto-Signal": "crypto-signal",
}
FUNCIONES = {
    "freqtrade": [
        "populate_entry_trend",
        "populate_buy_trend",
        "populate_exit_trend",
        "populate_sell_trend",
        "custom_stoploss",
        "custom_exit",
        "custom_sell",
    ],
    "jesse": [
        "should_long",
        "should_short",
        "go_long",
        "go_short",
        "update_position",
        "should_cancel_entry",
        "should_cancel",
        "on_open_position",
    ],
    "octobot": [
        "eval_impl",
        "ohlcv_callback",
        "create_new_orders",
        "set_final_eval",
        "_trigger_evaluation",
        "evaluate",
    ],
    "hummingbot": [
        "on_tick",
        "create_proposal",
        "get_signal",
        "update_processed_data",
        "determine_executor_actions",
        "create_actions_proposal",
        "get_executor_config",
    ],
    "zenbot": ["onPeriod", "calculate"],
    "gekko": ["check", "update", "init"],
    "backtrader": ["next", "__init__", "notify_order"],
    "lumibot": ["on_trading_iteration", "initialize"],
    "crypto-trading-bot": ["execute", "period", "getDefaultOptions"],
    "wolfbot": ["checkIndicators", "tick", "candleTick", "checkTrend"],
    "backtesting.py": ["next", "init"],
    "opentrader": [],
    "fastquant": ["buy_signal", "sell_signal", "next", "__init__"],
    "crypto-signal": ["analyze"],
    "nautilus": [],
    "superalgos": [],
}
INDICADORES = [
    "rsi",
    "ema",
    "sma",
    "wma",
    "tema",
    "dema",
    "hma",
    "kama",
    "macd",
    "bollinger",
    "bbands",
    "atr",
    "adx",
    "cci",
    "stoch",
    "mfi",
    "obv",
    "vwap",
    "ichimoku",
    "sar",
    "supertrend",
    "williams",
    "willr",
    "roc",
    "mom",
    "aroon",
    "cmo",
    "keltner",
    "donchian",
    "heikin",
    "fisher",
    "ewo",
    "vwma",
    "zlema",
    "trix",
    "ppo",
    "ultosc",
    "chop",
    "hurst",
    "ssl",
    "wavetrend",
    "pivot",
    "fibonacci",
    "volume",
    "awesome",
    "tdi",
    "pmax",
    "stochrsi",
    "dmi",
    "plus_di",
    "minus_di",
    "linreg",
    "slope",
    "zscore",
    "grid",
    "dca",
    "spread",
    "orderbook",
    "imbalance",
    "fvg",
]


def bloque_py(texto, nombre):
    m = re.search(rf"^([ \t]*)(?:async\s+)?def {re.escape(nombre)}\s*\(", texto, re.M)
    if not m:
        return None
    ind = len(m.group(1))
    lineas = texto[m.start() :].splitlines()
    out = [lineas[0]]
    for linea in lineas[1:]:
        if (
            linea.strip()
            and (len(linea) - len(linea.lstrip())) <= ind
            and not linea.lstrip().startswith((")", "]", "}"))
        ):
            break
        out.append(linea)
    return "\n".join(out).rstrip()


def bloque_llaves(texto, nombre):
    m = re.search(
        rf"(?:\b{re.escape(nombre)}\s*[:=]\s*(?:async\s*)?function\s*\([^)]*\)"
        rf"|\b(?:async\s+)?{re.escape(nombre)}\s*\([^)]*\)\s*(?::\s*[\w<>\[\]|, ]+)?)\s*\{{",
        texto,
    )
    if not m:
        return None
    i = texto.find("{", m.end() - 1)
    prof = 0
    for k in range(i, len(texto)):
        if texto[k] == "{":
            prof += 1
        elif texto[k] == "}":
            prof -= 1
            if prof == 0:
                return texto[m.start() : k + 1]
    return texto[m.start() : m.start() + 3000]


def cabecera(texto, lenguaje):
    if lenguaje == "py":
        m = re.search(r'("""|\'\'\')(.+?)\1', texto, re.S)
        com = [x for x in texto.splitlines()[:40] if x.strip().startswith("#")]
    else:
        m = re.search(r"/\*(.+?)\*/", texto, re.S)
        com = [x for x in texto.splitlines()[:40] if x.strip().startswith("//")]
    cuerpo = m.group(2 if lenguaje == "py" else 1).strip() if m else ""
    return (cuerpo + ("\n" + "\n".join(com) if com else "")).strip()[:2500]


def recortar(s, n=80):
    if not s:
        return None
    lineas = s.splitlines()
    return "\n".join(lineas[:n]) + (
        f"\n# … ({len(lineas) - n} líneas más)" if len(lineas) > n else ""
    )


def campo(texto, patron):
    m = re.search(patron, texto, re.M | re.S)
    return m.group(1).strip() if m else None


vistos = {}
total = 0
for repo, d in arbol.items():
    plat = PLATAFORMA[repo]
    lic = d.get("licencia") or "sin licencia"
    copia = lic not in ("sin licencia", "NOASSERTION")
    filas = []
    for p in d["rutas"]:
        f = datos / repo.replace("/", "__") / p
        if not f.exists():
            continue
        texto = f.read_text(encoding="utf-8", errors="replace")
        lenguaje = "py" if f.suffix == ".py" else f.suffix.lstrip(".")
        h = hashlib.sha256(re.sub(r"\s+", "", texto).encode()).hexdigest()[:16]
        if lenguaje == "py":
            nombre = campo(texto, r"^class\s+(\w+)\s*\(")
        else:
            nombre = campo(texto, r"\bname\s*[:=]\s*['\"]([^'\"]+)['\"]")
        if Path(p).stem in ("__init__", "strategy", "README", "config") or plat == "superalgos":
            nombre = Path(p).parent.name if plat != "superalgos" else Path(p).stem
        r = {
            "fuente": repo,
            "plataforma": plat,
            "licencia": lic,
            "ruta": p,
            "url": f"https://github.com/{repo}/blob/{d['rama']}/{p}",
            "nombre": nombre or Path(p).stem,
            "huella": h,
            "duplicado_de": vistos.get(h),
        }
        vistos.setdefault(h, f"{repo}/{p}")
        low = texto.lower()
        r["indicadores"] = sorted({i for i in INDICADORES if re.search(rf"\b{re.escape(i)}", low)})
        if plat == "freqtrade":
            r["temporalidad"] = campo(
                texto, r"^\s*(?:timeframe|ticker_interval)\s*=\s*['\"](\w+)['\"]"
            )
            r["stoploss"] = campo(texto, r"^\s*stoploss\s*=\s*([-\d.]+)")
            r["minimal_roi"] = recortar(campo(texto, r"^\s*minimal_roi\s*=\s*(\{.*?\})"), 15)
            r["trailing_stop"] = campo(texto, r"^\s*trailing_stop\s*=\s*(\w+)")
            r["corto"] = campo(texto, r"^\s*can_short\s*=\s*(\w+)")
        elif plat == "zenbot":
            r["descripcion"] = campo(texto, r"description:\s*['\"]([^'\"]+)['\"]")
            r["opciones"] = recortar(bloque_llaves(texto, "getOptions"), 30)
        elif plat == "superalgos":
            try:
                j = json.loads(texto)
                nombres, codigos = [], []

                def andar(n):
                    if isinstance(n, dict):
                        if n.get("name") and n.get("type") in ("Trading Strategy", "Strategy"):
                            nombres.append(n["name"])
                        cod = n.get("code")
                        if isinstance(cod, str) and cod.strip():
                            codigos.append(
                                f"{n.get('type')} «{n.get('name', '')}»: {cod.strip()[:400]}"
                            )
                        for v in n.values():
                            andar(v)
                    elif isinstance(n, list):
                        for v in n:
                            andar(v)

                andar(j)
                if j.get("paragraphs"):
                    textos = [x.get("text", "") for x in j["paragraphs"] if isinstance(x, dict)]
                    r["descripcion"] = "\n".join(t for t in textos if t)[:3000] if copia else None
                r["estrategias_internas"] = nombres[:40]
                r["condiciones"] = codigos[:80] if copia else None
            except Exception as e:
                r["error_json"] = str(e)[:100]
        if p.endswith(".md"):
            r["descripcion"] = texto[:3000] if copia else None
        r["cabecera"] = (
            cabecera(texto, lenguaje) if copia and not p.endswith((".md", ".json")) else None
        )
        logica = {}
        for fn in FUNCIONES.get(plat, []):
            b = bloque_py(texto, fn) if lenguaje == "py" else bloque_llaves(texto, fn)
            if b:
                logica[fn] = recortar(b, 120 if plat == "freqtrade" else 80)
        r["logica"] = (
            logica if copia else {k: "(sin licencia: no se copia el código)" for k in logica}
        )
        if plat in ("opentrader", "nautilus") and copia and lenguaje in ("ts", "rs"):
            r["logica"] = {"codigo": recortar(texto, 150)}
        r["lineas"] = texto.count("\n") + 1
        filas.append(r)
    total += len(filas)
    with open(salida / (repo.replace("/", "__") + ".jsonl"), "w", encoding="utf-8") as o:
        for r in filas:
            o.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"{repo}: {len(filas)} ({sum(1 for r in filas if r['duplicado_de'])} duplicados)")
print("total", total)
