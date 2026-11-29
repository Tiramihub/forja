# ruff: noqa  (herramienta de una vez de la búsqueda de bots abiertos; se lee como texto, no ejecuta nada descargado)
import json
import re
import subprocess
import sys

FUENTES = {
    "freqtrade/freqtrade-strategies": r"^user_data/strategies/.+\.py$",
    "davidzr/freqtrade-strategies": r"^strategies/.+\.py$",
    "paulcpk/freqtrade-strategies-that-work": r"^[^/]+\.py$",
    "iterativv/NostalgiaForInfinity": r"^NostalgiaForInfinityX\d*\.py$",
    "jesse-ai/example-strategies": r"__init__\.py$",
    "ysdede/jesse_strategies": r"__init__\.py$",
    "gabrielweich/jesse-strategies": r"__init__\.py$",
    "Drakkar-Software/OctoBot-Tentacles": r"^(Evaluator|Trading/Mode)/.+/[^/]+\.py$",
    "hummingbot/hummingbot": r"^(scripts/[^/]+\.py|controllers/.+\.py)$",
    "Superalgos/Superalgos": r"Trading-Systems/.+\.json$",
    "DeviaVir/zenbot": r"^extensions/strategies/[^/]+/strategy\.js$",
    "askmike/gekko": r"^strategies/[^/]+\.js$",
    "xFFFFF/Gekko-Strategies": r"\.js$",
    "mementum/backtrader": r"^samples/.+\.py$",
    "Lumiwealth/lumibot": r"^lumibot/example_strategies/[^/]+\.py$",
    "Lumiwealth/lumibot-strategies": r"\.py$",
    "nautechsystems/nautilus_trader": r"^nautilus_trader/examples/strategies/[^/]+\.py$",
    "Haehnchen/crypto-trading-bot": r"strateg.+\.js$",
    "Ekliptor/WolfBot": r"^src/Strategies/[^/]+\.ts$",
    "kernc/backtesting.py": r"^(doc/examples/.+\.py|backtesting/test/_test\.py)$",
    "Open-Trader/opentrader": r"bot-templates/src/.+\.ts$",
    "enzoampil/fastquant": r"^python/fastquant/strategies/[^/]+\.py$",
    "CryptoSignal/Crypto-Signal": r"^app/analyzers/(indicators|informants)/[^/]+\.py$",
}
out = {}
for repo, pat in FUENTES.items():
    meta = json.loads(
        subprocess.run(
            ["gh", "api", f"repos/{repo}"], capture_output=True, text=True, encoding="utf-8"
        ).stdout
    )
    rama = meta["default_branch"]
    t = json.loads(
        subprocess.run(
            ["gh", "api", f"repos/{repo}/git/trees/{rama}?recursive=1"],
            capture_output=True,
            text=True,
            encoding="utf-8",
        ).stdout
    )
    paths = [
        x["path"]
        for x in t.get("tree", [])
        if (x["type"] == "blob" and re.search(pat, x["path"]) and "/test" not in x["path"].lower())
        or (x["type"] == "blob" and repo == "kernc/backtesting.py" and re.search(pat, x["path"]))
    ]
    paths = sorted(set(p for p in paths if re.search(pat, p)))
    out[repo] = {
        "rama": rama,
        "truncado": t.get("truncated"),
        "licencia": (meta.get("license") or {}).get("spdx_id"),
        "rutas": paths,
    }
    print(f"{repo}: {len(paths)} (truncado={t.get('truncated')})", flush=True)
json.dump(out, open(sys.argv[1], "w", encoding="utf-8"), indent=1)
