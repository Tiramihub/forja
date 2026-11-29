# ruff: noqa  (herramienta del paso 0 de la fase 23; lo descargado se lee como texto y nunca se ejecuta)
"""Fase 23, paso 0: fija cada estrategia única del catálogo a un commit y la baja entera.

- `sha_repo`: el commit de la rama por defecto en el momento de bajar; la URL fijada no cambia.
- `fecha_publicacion`: la del último commit que toca el fichero (convención 7: la más tardía).
- `parametros`: los ficheros hermanos con los parámetros (el `.json` de hyperopt de freqtrade, el
  `.toml`/`.js` de configuración de Gekko y WolfBot con el mismo nombre).
- Lo bajado va a `data_store/bots-abiertos/codigo/` (fuera de git, datos no confiables). En el repo
  queda `fijados.jsonl`, con el que se puede volver a bajar exactamente lo mismo.

Uso: uv run python docs/bots-abiertos/scripts/fijar.py
"""

import json
import subprocess
import sys
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[3]
EXTRAIDO = RAIZ / "docs" / "bots-abiertos" / "extraido"
SALIDA = RAIZ / "docs" / "bots-abiertos" / "fijados.jsonl"
CODIGO = RAIZ / "data_store" / "bots-abiertos" / "codigo"
NO_ESTRATEGIA = ("apoyo", "demo de la librería", "descripción")


def gh(ruta):
    r = subprocess.run(["gh", "api", ruta], capture_output=True, text=True, encoding="utf-8")
    if r.returncode != 0:
        raise RuntimeError(f"{ruta}: {r.stderr[:200]}")
    return json.loads(r.stdout)


def unicas():
    out = []
    for f in sorted(EXTRAIDO.glob("*.jsonl")):
        for linea in f.read_text(encoding="utf-8").splitlines():
            r = json.loads(linea)
            if r["tipo"] in NO_ESTRATEGIA or r.get("duplicado_de") or r.get("mismo_nombre_que"):
                continue
            out.append(r)
    return out


def main():
    filas = unicas()
    repos = sorted({r["fuente"] for r in filas})
    info = {}
    for repo in repos:
        meta = gh(f"repos/{repo}")
        rama = meta["default_branch"]
        sha = gh(f"repos/{repo}/commits/{rama}")["sha"]
        arbol = gh(f"repos/{repo}/git/trees/{sha}?recursive=1")
        info[repo] = {"rama": rama, "sha": sha, "licencia": (meta.get("license") or {}).get("spdx_id"),
                      "blobs": {x["path"] for x in arbol["tree"] if x["type"] == "blob"}}
        print(repo, sha[:10], len(info[repo]["blobs"]), flush=True)

    def hermanos(repo, ruta):
        p = Path(ruta)
        cand = [p.with_suffix(".json"), p.with_suffix(".toml"), p.parent / (p.stem + ".toml"),
                p.parent / (p.stem + "_params.json")]
        if p.name in ("__init__.py", "strategy.js"):
            cand += [p.parent / "config.toml", p.parent / "params.json"]
        return sorted({c.as_posix() for c in cand if c.as_posix() in info[repo]["blobs"] and c.as_posix() != ruta})

    def una(r):
        repo, ruta = r["fuente"], r["ruta"]
        i = info[repo]
        try:
            c = gh(f"repos/{repo}/commits?path={urllib.parse.quote(ruta)}&sha={i['sha']}&per_page=1")
            ultimo = c[0] if c else None
        except Exception as e:  # noqa: BLE001
            ultimo = None
        params = hermanos(repo, ruta)
        bajados = []
        for p in [ruta, *params]:
            url = f"https://raw.githubusercontent.com/{repo}/{i['sha']}/" + urllib.parse.quote(p)
            destino = CODIGO / repo.replace("/", "__") / p
            if not destino.exists():
                destino.parent.mkdir(parents=True, exist_ok=True)
                destino.write_bytes(urllib.request.urlopen(url, timeout=60).read())
            bajados.append(p)
        return {"id": f"bots:{repo}/{ruta}", "fuente": repo, "plataforma": r["plataforma"], "nombre": r["nombre"],
                "licencia": i["licencia"] or "sin licencia", "ruta": ruta, "sha_repo": i["sha"],
                "url_fijada": f"https://github.com/{repo}/blob/{i['sha']}/{urllib.parse.quote(ruta)}",
                "commit_fichero": ultimo["sha"] if ultimo else None,
                "fecha_publicacion": (ultimo["commit"]["committer"]["date"] if ultimo else None),
                "parametros": params, "local": f"data_store/bots-abiertos/codigo/{repo.replace('/', '__')}/{ruta}"}

    with ThreadPoolExecutor(4) as ex:
        res = list(ex.map(una, filas))
    with open(SALIDA, "w", encoding="utf-8") as o:
        for x in res:
            o.write(json.dumps(x, ensure_ascii=False) + "\n")
    sin_fecha = sum(1 for x in res if not x["fecha_publicacion"])
    antes = sum(1 for x in res if x["fecha_publicacion"] and x["fecha_publicacion"] < "2022-01-01")
    print(f"{len(res)} fijadas; {antes} con última fecha anterior a 2022; {sin_fecha} sin fecha; "
          f"{sum(1 for x in res if x['parametros'])} con fichero de parámetros")


if __name__ == "__main__":
    sys.exit(main())
