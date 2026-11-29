# ruff: noqa  (herramienta de una vez de la búsqueda de bots abiertos; se lee como texto, no ejecuta nada descargado)
import json
import re
import subprocess
import sys
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

arbol = json.load(open(sys.argv[1], encoding="utf-8"))
destino = Path(sys.argv[2])
extra = {
    "nautechsystems/nautilus_trader": r"^crates/trading/src/examples/strategies/[^/]+/(README\.md|strategy\.rs|config\.rs)$",
    "Haehnchen/crypto-trading-bot": r"^src/strategy/strategies/.+\.(ts|md)$",
}
for repo, pat in extra.items():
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
    arbol[repo] = {
        "rama": rama,
        "truncado": t.get("truncated"),
        "licencia": (meta.get("license") or {}).get("spdx_id"),
        "rutas": sorted(
            x["path"] for x in t["tree"] if x["type"] == "blob" and re.search(pat, x["path"])
        ),
    }
json.dump(arbol, open(sys.argv[1], "w", encoding="utf-8"), indent=1)
trabajos = [(repo, d["rama"], p) for repo, d in arbol.items() for p in d["rutas"]]


def uno(t):
    repo, rama, p = t
    f = destino / repo.replace("/", "__") / p
    if f.exists():
        return 0
    url = f"https://raw.githubusercontent.com/{repo}/{rama}/" + urllib.parse.quote(p)
    try:
        b = urllib.request.urlopen(url, timeout=60).read()
    except Exception as e:
        return f"{repo}/{p}: {e}"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_bytes(b)
    return 0


with ThreadPoolExecutor(8) as ex:
    errores = [r for r in ex.map(uno, trabajos) if r]
print(len(trabajos), "ficheros;", len(errores), "errores")
print("\n".join(errores[:10]))
