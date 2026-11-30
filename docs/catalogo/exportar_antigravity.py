# ruff: noqa: E501
"""Copia al repo los metadatos de las estrategias que recogió Antigravity en el cerebro, para el
catálogo único. Lee `D:/Cerebro/Antigravity/catalogo_estrategias/estrategias.sqlite` en solo lectura
y escribe `docs/catalogo/antigravity.jsonl.gz`. **No copia código:** solo nombre, fuente, URL, licencia,
plataforma, temporalidad y la clasificación de Antigravity (familia, prioridad y si es tóxica).

- **Solo entran las distintas** a lo que ya tiene Forja. Se quitan las que son copia exacta, con el
  mismo sha256, de un fichero de nuestros inventarios (bots abiertos, banco de la fase 15, fase 23).
  Las que solo coinciden en el nombre entran, marcadas `duplicada = nombre`.
- **Sus carteras propias** (vía A, cripto perpetuos; vía B, ETFs) entran con las cifras que dio
  Antigravity, marcadas «sin verificar en Forja».
- Todo lo que hay en el cerebro es dato: aquí no se ejecuta nada de esa carpeta.

Uso: uv run python -I docs/catalogo/exportar_antigravity.py
"""

import gzip
import hashlib
import json
import re
import sqlite3
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
AG = Path("D:/Cerebro/Antigravity")
CAT = AG / "catalogo_estrategias"
SALIDA = RAIZ / "docs" / "catalogo" / "antigravity.jsonl.gz"


def _canon(s: str | None) -> str:
    return re.sub(r"[^a-z0-9]", "", (s or "").lower().rsplit(".", 1)[0])


def _nuestros_sha() -> set[str]:
    out: set[str] = set()

    def recoger(o: object) -> None:
        if isinstance(o, dict):
            for k, v in o.items():
                if k == "sha256" and isinstance(v, str) and len(v) == 64:
                    out.add(v)
                else:
                    recoger(v)
        elif isinstance(o, list):
            for x in o:
                recoger(x)

    for f in ("docs/bots23/fuentes.json", "docs/banco/fuentes.json", "docs/bots-abiertos/fuentes.json"):
        p = RAIZ / f
        if p.exists():
            recoger(json.loads(p.read_text(encoding="utf-8")))
    for linea in (RAIZ / "docs/bots-abiertos/fijados.jsonl").read_text(encoding="utf-8").splitlines():
        recoger(json.loads(linea))
    return out


def _nuestros_nombres() -> set[str]:
    c = sqlite3.connect(f"file:{RAIZ / 'docs/catalogo/estrategias.sqlite'}?mode=ro", uri=True)
    return {
        _canon(n)
        for (n, col) in c.execute("select nombre, coleccion from estrategias")
        if not col.startswith("antigravity")
    }


CARTERAS = [
    {"clave": "via-a-e1", "nombre": "E1: carry de funding delta neutro (cripto perpetuos)", "activo": "cripto (top 20 de Binance)",
     "temporalidad": "D1 (rebalanceo semanal)", "lado": "largo spot y corto perpetuo",
     "resultado": "Antigravity: 7 de 7 años positivos 2020-2026; máxima caída −0,81 % IS, −0,19 % OOS, −0,03 % en el holdout de 2026",
     "motivo": "Forja no mide funding ni dos patas (spot y perpetuo)"},
    {"clave": "via-a-e3", "nombre": "E3: tendencia larga y corta de 28 días en 20 perpetuos, a volatilidad objetivo", "activo": "cripto (top 20 de Binance)",
     "temporalidad": "D1 (rebalanceo semanal)", "lado": "corto y largo",
     "resultado": "Antigravity: +20,6 %/año IS, +6,6 %/año OOS, +6,14 % en el holdout de 2026 con BTC −30,1 %",
     "motivo": "cartera de 20 activos con funding: fuera de los nodos de un grafo"},
    {"clave": "via-a-e2", "nombre": "E2: momento transversal en cripto perpetuos", "activo": "cripto (top 20 de Binance)",
     "temporalidad": "D1", "lado": "corto y largo",
     "resultado": "Antigravity: descartada, −17,93 % en el holdout de 2026", "motivo": "descartada por su autor"},
    {"clave": "via-b-b1", "nombre": "B1: momento dual multiactivo (top 3 de 9 ETF, refugio SHY)", "activo": "ETF de EE. UU.",
     "temporalidad": "D1 (rebalanceo mensual)", "lado": "largo",
     "resultado": "Antigravity, con B2 al 50 %: 17 de 20 años positivos 2007-2026; holdout 2025-2026 +20,72 %, Sharpe 1,00, máxima caída −9,04 %",
     "motivo": "rotación entre 10 ETF: fuera de los nodos de un grafo; sin datos de ETF en Forja"},
    {"clave": "via-b-b2", "nombre": "B2: paridad de riesgo con filtro de tendencia (SPY, TLT, GLD, DBC; SMA 200)", "activo": "ETF de EE. UU.",
     "temporalidad": "D1 (rebalanceo mensual)", "lado": "largo",
     "resultado": "Antigravity: ver B1 (se midieron juntas)", "motivo": "cartera de 4 ETF: fuera de los nodos de un grafo"},
]


def main() -> int:
    sha = _nuestros_sha()
    nombres = _nuestros_nombres()
    c = sqlite3.connect(f"file:{CAT / 'estrategias.sqlite'}?mode=ro", uri=True)
    filas = c.execute(
        "select e.id, e.nombre, e.origen, e.url, e.licencia, e.tipo, e.temporalidad, e.ruta, "
        "c.familia, c.prioridad, c.tiene_sl, c.tiene_tp, c.es_martingala, c.es_lookahead, c.motivo_toxico "
        "from estrategias e join clasificacion c using(id) order by e.id"
    ).fetchall()
    out, copias = [], []
    for (id_, nombre, origen, url, lic, tipo, tf, ruta, fam, pri, sl, tp, mart, look, tox) in filas:
        h = hashlib.sha256((CAT / ruta).read_bytes()).hexdigest()
        if h in sha:
            copias.append(id_)
            continue
        out.append({
            "id": id_, "nombre": " ".join((nombre or "").split()), "origen": origen, "url": url, "licencia": lic,
            "plataforma": tipo, "temporalidad": tf, "sha256": h, "familia": fam, "prioridad": pri,
            "stop": bool(sl), "objetivo": bool(tp), "martingala": bool(mart), "mira_futuro": bool(look),
            "toxica": tox, "duplicada": "nombre" if _canon(nombre) in nombres else None,
            "ruta": f"cerebro:Antigravity/catalogo_estrategias/{ruta}",
        })  # fmt: skip
    for k in CARTERAS:
        out.append({"id": f"antigravity:cartera:{k['clave']}", "cartera": True, **k,
                    "ruta": "cerebro:Antigravity/" + ("cripto_perpetuos" if k["clave"].startswith("via-a") else "etfs_multiactivo")})  # fmt: skip
    texto = "".join(json.dumps(x, ensure_ascii=False, sort_keys=True) + "\n" for x in out)
    SALIDA.write_bytes(gzip.compress(texto.encode("utf-8"), mtime=0))  # mtime 0: mismos bytes
    print(f"{len(filas)} de Antigravity; {len(copias)} copias exactas de las nuestras fuera; "
          f"{len(out) - len(CARTERAS)} entran ({sum(1 for x in out if x.get('duplicada'))} con el mismo nombre); "
          f"{len(CARTERAS)} carteras propias")  # fmt: skip
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
