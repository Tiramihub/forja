# ruff: noqa: E501
"""El catálogo único de estrategias de Forja: todas las que se han revisado, medido o recogido, en
una sola base SQLite (`estrategias.sqlite`) y su copia en CSV (`estrategias.csv`).

Se reconstruye desde los documentos del repo (nunca se edita a mano) y no sustituye a nada:
- la lógica de cada estrategia sigue en su grafo o en su ficha (la única fuente de verdad);
- las medidas siguen en el registro de pruebas (`data_store/forja.sqlite`).

Aquí se junta qué se ha visto, de dónde salió, si se puede montar, si se midió y qué dio.

Las campañas de las fases 9 a 12 viven en el almacén (fuera de git): `exportar_campanas.py` las deja
en `campanas-9-12.jsonl`, que este script lee.

Uso: uv run python docs/catalogo/construir.py
"""

from __future__ import annotations

import csv
import gzip
import json
import re
import sqlite3
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
DOCS = RAIZ / "docs"
SALIDA = DOCS / "catalogo"
COLUMNAS = ("id", "coleccion", "fase", "nombre", "origen", "url", "fecha_publicacion", "activo",
            "temporalidad", "lado", "tipo", "licencia", "montable", "motivo", "estado", "resultado",
            "veredicto", "duplicada", "ruta", "hash_logica")  # fmt: skip


def fila(**k: object) -> dict[str, object]:
    return {c: k.get(c) for c in COLUMNAS}


def leer(p: Path) -> object:
    return json.loads(p.read_text(encoding="utf-8"))


def rel(p: Path) -> str:
    return p.relative_to(RAIZ).as_posix()


def _piloto23() -> dict[str, dict]:
    """Lo que dijo el piloto de la fase 23 de cada fichero leído (montable y piezas)."""
    f = DOCS / "bots23" / "paso0.json"
    if not f.exists():
        return {}
    out: dict[str, dict] = {}
    for r in leer(f)["filas"]:
        x = out.setdefault(r["fichero"], {"montable": r["montable_spot"], "piezas": set()})
        if r["montable_spot"] == "si":
            x["montable"] = "si"
        x["piezas"].update(r["grupos_de_piezas"])
    return out


def _muestra23b() -> dict[str, dict]:
    """Lo que dijo la muestra de 40 de freqtrade (fase 23, parte B; esquema 2 y generador nuevo)."""
    f = DOCS / "bots23" / "informe285.json"  # la lectura entera; si no, la muestra de 40
    if not f.exists():
        f = DOCS / "bots23" / "muestra40-informe.json"
    if not f.exists():
        return {}
    out: dict[str, dict] = {}
    for r in leer(f)["filas"]:
        x = out.setdefault(r["fichero"], {"montable": "no", "piezas": set()})
        if r.get("cuenta"):
            x["montable"] = "si"
        x["piezas"].update(c for c in r.get("causas") or [] if not r.get("cuenta"))
        if r.get("estado"):
            x["piezas"].add(r["estado"])
    return out


def de_bots() -> list[dict]:
    piloto = _piloto23()
    muestra = _muestra23b()
    out = []
    for f in sorted((DOCS / "bots-abiertos" / "extraido").glob("*.jsonl")):
        for linea in f.read_text(encoding="utf-8").splitlines():
            r = json.loads(linea)
            if r["tipo"] in ("apoyo", "demo de la librería", "descripción"):
                continue
            dup = (
                "contenido"
                if r.get("duplicado_de")
                else ("nombre" if r.get("mismo_nombre_que") else None)
            )
            i = f"bots:{r['fuente']}/{r['ruta']}"
            out.append(fila(
                id=i, coleccion="bots de código abierto", fase="catálogo 2026-11-29",
                nombre=r["nombre"], origen=f"{r['fuente']} ({r['plataforma']})", url=r["url"],
                temporalidad=r.get("temporalidad"), lado="corto y largo" if r.get("corto") == "True" else None,
                tipo=r["tipo"], licencia=r["licencia"],
                montable=(muestra[i]["montable"] + " (freqtrade leído con el esquema 2, fase 23B)") if i in muestra
                else (piloto[i]["montable"] + " (piloto de la fase 23)") if i in piloto else "sin revisar",
                motivo=", ".join(sorted((muestra.get(i) or piloto.get(i) or {}).get("piezas", []))) or None,
                estado="sin medir",
                duplicada=dup, ruta=rel(f)))  # fmt: skip
    return out


def de_banco() -> list[dict]:
    indice = leer(DOCS / "banco" / "grafos" / "_indice.json")["reglas"]
    medidas = {r["ficha_id"] for r in indice}
    out = []
    for f in sorted((DOCS / "banco" / "fichas").glob("[!_]*.json")):
        d = leer(f)
        fu = d.get("fuente") or {}
        mb = (d.get("montable_binaria") or {}).get("decision")
        ms = (d.get("montable_spot") or {}).get("decision")
        medida = d["id"] in medidas
        out.append(fila(
            id=f"banco15:{d['id']}", coleccion="banco de reglas públicas (EA de GitHub)", fase="15",
            nombre=d.get("nombre"), origen=fu.get("repo_id"), url=fu.get("url"),
            fecha_publicacion=(fu.get("fecha_publicacion") or "")[:10] or None,
            activo=", ".join(d.get("simbolos") or []) or d.get("clase_activo"), temporalidad=d.get("temporalidad"),
            lado=d.get("lados_fuente"), tipo="binaria y spot", licencia=fu.get("licencia"),
            montable=f"binaria: {mb or '—'}; spot: {ms or '—'}",
            motivo=(d.get("montable_binaria") or {}).get("falta"),
            estado="medida (campaña binaria de la fase 15)" if medida else "no medida",
            resultado="campaña de 4.390 pruebas: 20 hipótesis, ninguna confirmada" if medida else None,
            veredicto="no confirmada" if medida else None, ruta=rel(f)))  # fmt: skip
    return out


def de_fondeo() -> list[dict]:
    out = []
    remedida = leer(DOCS / "fondeo" / "remedida-fase14.json")
    for clave, d in remedida.items():
        est, activo = clave.split("|")
        t = d.get("tramos") or {}
        res = (f"{t.get('total', {}).get('operaciones')} operaciones; factor {t.get('total', {}).get('pf', 0):.2f}; "
               f"Sharpe de prueba {t.get('prueba', {}).get('sharpe', 0):.2f}") if t else None  # fmt: skip
        out.append(fila(
            id=f"fondeo14:{clave}", coleccion="hipótesis de fondeo y Code Base", fase="13-14", nombre=est,
            origen="fase 13 (hipótesis propias)" if not est[:1].isdigit() else "Code Base de MQL5 (fase 14)",
            activo=activo, tipo="spot (cuenta de fondeo)", montable="sí", estado="medida",
            resultado=res, veredicto=d.get("veredicto"), motivo=d.get("explicacion"),
            ruta="docs/fondeo/remedida-fase14.json"))  # fmt: skip
    return out


def de_codex() -> list[dict]:
    out = []
    texto = (DOCS / "codex" / "inventario.md").read_text(encoding="utf-8")
    for linea in texto.splitlines():
        m = re.match(
            r"^\| ([A-Za-z][\w/–-]*) \| (.+?) \| (.+?) \| (.+?) \| (.+?) \| (.+?) \| (.+?) \|",
            linea,
        )
        if not m or m.group(1) == "id":
            continue
        out.append(fila(
            id=f"codex:{m.group(1)}", coleccion="ideas de Codex", fase="19 (inventario)",
            nombre=re.sub(r"\*\*", "", m.group(2))[:200], origen=m.group(3)[:200], activo=m.group(4)[:80],
            tipo="binaria o spot", montable=m.group(5)[:40], estado="ver informe de Codex",
            resultado=m.group(7)[:400], ruta="docs/codex/inventario.md"))  # fmt: skip
    return out


def de_spot17() -> list[dict]:
    d = leer(DOCS / "spot" / "descubrimiento.json")
    return [fila(
        id=f"spot17:{r['id']}", coleccion="campaña spot H1 (reglas de evento)", fase="17", nombre=r["entrada"],
        origen="matriz propia", activo=r["activo"], temporalidad="H1", lado=r["lado"], tipo="spot",
        montable="sí", estado="medida (descubrimiento)",
        resultado=f"{r['n_operaciones']} operaciones; Sharpe {r['sharpe']:.2f} ({r['sharpe_a']:.2f} y {r['sharpe_b']:.2f} por mitades); q {r['q_bh']:.2f}",
        veredicto="candidata" if r["candidata"] else "no candidata", motivo=", ".join(r.get("motivos") or []),
        ruta="docs/spot/descubrimiento.json", hash_logica=r.get("hash_grafo")) for r in d["filas"]]  # fmt: skip


def de_spot18() -> list[dict]:
    d = leer(DOCS / "spot18" / "descubrimiento.json")
    out = []
    for r in d["filas"]:
        ver = "elegida por Adrián; no confirmada (Sharpe −0,21 en la confirmación)" if r["hipotesis"] == "H2" else (
            "candidata" if r["candidata"] else "no candidata")  # fmt: skip
        out.append(fila(
            id=f"spot18:{r['hipotesis']}", coleccion="hipótesis spot D1", fase="18", nombre=r["nombre"],
            origen=r.get("fuente"), activo=f"{r.get('universo')} ({r.get('n_miembros')} activos)", temporalidad="D1",
            tipo="spot (cartera)", montable="sí", estado="medida",
            resultado=f"{r['n_operaciones']} operaciones; Sharpe {r['sharpe']:.2f}; p {r['p']:.2f}; q {r['q_bh']:.2f}",
            veredicto=ver, motivo=", ".join(r.get("motivos") or []), ruta="docs/spot18/descubrimiento.json"))  # fmt: skip
    return out


def de_rescate() -> list[dict]:
    d = leer(DOCS / "fase19" / "rescate.json")
    out = []
    for r in d["filas"]:
        t = r["todo"]
        out.append(fila(
            id=f"rescate19:{r['origen']}:{r['simbolo']}:{r['tf']}:{r['nombre']}:{r['direccion']}:{r['vencimiento']}",
            coleccion="binarias confirmadas de las fases 10-15 (rescate)", fase="19", nombre=r["nombre"],
            origen=r["origen"], activo=r["simbolo"], temporalidad=r["tf"],
            lado="call" if r["direccion"] > 0 else "put", tipo=f"binaria ({r['vencimiento']} barras)", montable="sí",
            estado="medida con ejecución degradada",
            resultado=f"acierto {100 * t['acierto']:.1f} % al precio exacto y {100 * t['degradada']:.1f} % con la ejecución real (equilibrio 55,6 %)",
            veredicto="no sobrevive", ruta="docs/fase19/rescate.json"))  # fmt: skip
    return out


def de_redes21() -> list[dict]:
    out = []
    for f in sorted((DOCS / "redes21" / "fichas").glob("*/*.json")):
        d = leer(f)
        fu = d.get("fuente") or {}
        reg = d.get("regla") or {}
        col = f.parent.name
        out.append(fila(
            id=f"redes21:{d['id']}", coleccion={"piloto": "bots comunitarios (piloto freqtrade)",
                                                "quantconnect": "QuantConnect Strategy Library",
                                                "youtube": "YouTube (Jack's Backtesting)"}.get(col, col),
            fase="21" if col != "youtube" else "21-22", nombre=d["id"], origen=fu.get("canal") or fu.get("origen"),
            url=fu.get("url"), fecha_publicacion=fu.get("fecha_publicacion"),
            activo=reg.get("activo"), temporalidad=reg.get("temporalidad"), lado=reg.get("lado"),
            tipo="spot", licencia=fu.get("licencia"), montable="sí" if d.get("montable") else "no",
            motivo=d.get("motivo"), estado="medida" if d.get("pruebas") else "no medida",
            resultado=d.get("resultado") or d.get("lo_que_dice"),
            veredicto="no aguanta los costes" if d.get("pruebas") else None, ruta=rel(f)))  # fmt: skip
    return out


# Lo que se midió y no tiene una ficha propia en el repo, con su informe.
SUELTAS = [
    dict(
        id="estudio:denicola-2021",
        coleccion="estudios académicos",
        fase="21",
        nombre="Contra la vela anterior (De Nicola, 2021)",
        origen="Ledger, vol. 6",
        activo="BTC, ETH",
        temporalidad="M5 a H4",
        tipo="spot",
        montable="sí (umbral 0)",
        estado="medida",
        resultado="+0,003 a +0,055 % sin costes; −0,16 a −0,22 % con costes por operación",
        veredicto="no aguanta los costes",
        ruta="docs/redes21/tabla.md",
    ),
    dict(
        id="estudio:caporale-plastun-2017",
        coleccion="estudios académicos",
        fase="21",
        nombre="Efecto lunes en BitCoin (Caporale y Plastun, 2017)",
        origen="CESifo WP 6716",
        activo="BTC",
        temporalidad="D1",
        lado="largo",
        tipo="spot",
        montable="sí",
        estado="medida y en papel hacia delante",
        resultado="+0,29 % por lunes con costes, p = 0,18 (2017-2021); papel desde 2026-11-30",
        veredicto="sin significación; en papel",
        ruta="docs/redes21/tabla.md",
    ),
    dict(
        id="estudio:shen-urquhart-wang-2021",
        coleccion="estudios académicos",
        fase="21",
        nombre="Momento intradía de Bitcoin (Shen, Urquhart y Wang, 2021)",
        origen="Financial Review",
        activo="BTC",
        tipo="spot",
        montable="no",
        motivo="apertura por volumen y «EST» con dos lecturas",
        estado="no medida",
        resultado="su propio equilibrio de costes es de 3 a 10 pb; Binance cobra unos 20",
        veredicto="no aguantaría los costes",
        ruta="docs/redes21/tabla.md",
    ),
    dict(
        id="estudio:ccg-2008-es",
        coleccion="estudios académicos",
        fase="21",
        nombre="Solo la noche, 16:00-9:30 (Cooper, Cliff y Gulen, 2008)",
        origen="SSRN 1004081",
        activo="ES",
        temporalidad="M30",
        lado="largo",
        tipo="spot",
        montable="sí",
        estado="medida",
        resultado="+0,040 % sin costes; −0,029 % con costes por noche (975 noches)",
        veredicto="no aguanta los costes",
        ruta="docs/redes21/grafos/ccg-noche.json",
    ),
    dict(
        id="estudio:ccg-2008-nq",
        coleccion="estudios académicos",
        fase="21",
        nombre="Solo la noche, 16:00-9:30 (Cooper, Cliff y Gulen, 2008)",
        origen="SSRN 1004081",
        activo="NQ",
        temporalidad="M30",
        lado="largo",
        tipo="spot",
        montable="sí",
        estado="medida",
        resultado="+0,074 % sin costes; −0,014 % con costes por noche (963 noches)",
        veredicto="no aguanta los costes",
        ruta="docs/redes21/grafos/ccg-noche.json",
    ),
    dict(
        id="estudio:nyfed-2a3",
        coleccion="estudios académicos",
        fase="21",
        nombre="Deriva de 2:00 a 3:00 (Boyarchenko, Larsen y Whelan, 2020)",
        origen="Fed de Nueva York, SR 917",
        activo="ES, NQ",
        temporalidad="M30",
        lado="largo",
        tipo="spot",
        montable="sí",
        estado="medida",
        resultado="+0,009 % sin costes; −0,035 % (ES) y −0,081 % (NQ) con costes",
        veredicto="no aguanta los costes",
        ruta="docs/redes21/grafos/nyfed-deriva-2a3.json",
    ),
    dict(
        id="estudio:nyfed-130a330",
        coleccion="estudios académicos",
        fase="21",
        nombre="Deriva de 1:30 a 3:30 (Boyarchenko, Larsen y Whelan, 2020)",
        origen="Fed de Nueva York, SR 917",
        activo="ES, NQ",
        temporalidad="M30",
        lado="largo",
        tipo="spot",
        montable="sí",
        estado="medida",
        resultado="+0,009 a +0,012 % sin costes; −0,035 y −0,083 % con costes",
        veredicto="no aguanta los costes",
        ruta="docs/redes21/grafos/nyfed-deriva-130a330.json",
    ),
    dict(
        id="estudio:wei-2026-asia",
        coleccion="estudios académicos",
        fase="21",
        nombre="Oro en la sesión de Asia (Wei, 2026)",
        origen="SSRN 7257240",
        activo="XAUUSD",
        temporalidad="M30",
        lado="largo",
        tipo="spot",
        montable="sí (lectura directa)",
        estado="medida",
        resultado="+0,030 % sin costes (12 de 15 años); −0,044 % con costes por día (2003-2017)",
        veredicto="no aguanta los costes",
        ruta="docs/redes21/grafos/wei-oro-asia.json",
    ),
    dict(
        id="estudio:caminschi-heaney-2014",
        coleccion="estudios académicos",
        fase="21",
        nombre="Fixing de Londres de la tarde (Caminschi y Heaney, 2014)",
        origen="Journal of Futures Markets",
        activo="XAUUSD",
        tipo="spot",
        montable="no",
        motivo="hace falta el flujo de órdenes del fixing; el fixing cambió en 2015",
        estado="no medida",
        ruta="docs/redes21/tabla.md",
    ),
    dict(
        id="estudio:151-trading-strategies",
        coleccion="estudios académicos",
        fase="21",
        nombre="151 Trading Strategies (índice, unas 150)",
        origen="Kakushadze y Serur",
        tipo="varias",
        montable="no",
        motivo="casi todo acciones, ETF y sección cruzada, sin datos en Forja",
        estado="no medida",
        ruta="docs/redes21/paso0.md",
    ),
    dict(
        id="fase22:crt-oro-d1-b",
        coleccion="YouTube (Jack's Backtesting)",
        fase="22",
        nombre="CRT en oro D1, lectura B (principal)",
        origen="Jack's Backtesting",
        url="https://www.youtube.com/watch?v=ZsORCSZml7s",
        fecha_publicacion="2026-11-19",
        activo="XAUUSD",
        temporalidad="D1",
        lado="largo y corto",
        tipo="spot",
        montable="sí (fase 22)",
        estado="medida",
        resultado="169 operaciones; factor 1,24 sin costes y 0,79 con costes (2004-2017)",
        veredicto="no aguanta los costes",
        ruta="docs/redes21/grafos/crt-oro-d1-b.json",
    ),
    dict(
        id="fase22:crt-oro-d1-a",
        coleccion="YouTube (Jack's Backtesting)",
        fase="22",
        nombre="CRT en oro D1, lectura A (secundaria)",
        origen="Jack's Backtesting",
        url="https://www.youtube.com/watch?v=ZsORCSZml7s",
        fecha_publicacion="2026-11-19",
        activo="XAUUSD",
        temporalidad="D1",
        lado="largo y corto",
        tipo="spot",
        montable="sí (fase 22)",
        estado="medida",
        resultado="220 operaciones; factor 0,96 sin costes y 0,34 con costes",
        veredicto="pierde",
        ruta="docs/redes21/grafos/crt-oro-d1-a.json",
    ),
    dict(
        id="binaria:tokio-usdjpy-put",
        coleccion="binarias propias",
        fase="10-19",
        nombre="USD/JPY PUT en Tokio (09:55 JST, 10 min, días 5/10/15...)",
        origen="Codex (fase 19)",
        activo="USDJPY",
        temporalidad="M5",
        lado="put",
        tipo="binaria (10 min)",
        montable="sí",
        estado="medida con ticks y ejecución degradada",
        resultado="57 % al precio exacto; 42 % con la ejecución real (equilibrio 55,6 %)",
        veredicto="no aguanta la ejecución real",
        ruta="tests/fixtures/grafos/tokio-put-10m.json",
    ),
    dict(
        id="binaria:audnzd-ref",
        coleccion="binarias propias",
        fase="10-19",
        nombre="AUDNZD M5 rebote (REF), CALL 15 min",
        origen="campaña binaria de la fase 10",
        activo="AUDNZD",
        temporalidad="M5",
        lado="call",
        tipo="binaria (15 min)",
        montable="sí",
        estado="medida y en seguimiento",
        resultado="60 % al precio medio exacto; por debajo del equilibrio con el diferencial real",
        veredicto="no aguanta la ejecución real",
        ruta="docs/plan-fase-19.md",
    ),
    dict(
        id="cripto:k1-papel",
        coleccion="cartera cripto",
        fase="20 (papel)",
        nombre="K1: momento de 20 días en 10 monedas, revisión los viernes",
        origen="propia (ADR-0068)",
        activo="10 criptomonedas",
        temporalidad="D1",
        tipo="spot (cartera)",
        montable="sí",
        estado="en papel hacia delante desde 2026-11-30",
        resultado="veredicto a las 52 y 104 semanas",
        veredicto="en curso",
        ruta="docs/papel-cripto/congelado.md",
    ),
    dict(
        id="cripto:fase20-tendencia",
        coleccion="cartera cripto",
        fase="20",
        nombre="Tendencia en cripto D1 (campaña)",
        origen="propia",
        activo="10 criptomonedas",
        temporalidad="D1",
        tipo="spot",
        montable="sí",
        estado="no medida",
        motivo="cerrada en el paso 0: potencia del 27 % (< 50 %)",
        ruta="docs/cripto20/paso0.md",
    ),
]


def de_campanas() -> list[dict]:
    """Las campañas de las fases 9 a 12, sacadas del almacén con `exportar_campanas.py`."""
    f = SALIDA / "campanas-9-12.jsonl"
    if not f.exists():
        return []
    return [fila(**json.loads(x)) for x in f.read_text(encoding="utf-8").splitlines() if x.strip()]


def de_antigravity() -> list[dict]:
    """Lo que recogió Antigravity en el cerebro (2026-11-29): metadatos, sin código
    (`exportar_antigravity.py`). Sin revisar en Forja; sus carteras, con sus cifras sin verificar."""
    f = DOCS / "catalogo" / "antigravity.jsonl.gz"
    if not f.exists():
        return []
    out = []
    for linea in gzip.decompress(f.read_bytes()).decode("utf-8").splitlines():
        r = json.loads(linea)
        if r.get("cartera"):
            out.append(fila(
                id=r["id"], coleccion="antigravity: carteras propias", fase="Antigravity 2026-11-24",
                nombre=r["nombre"], origen="Antigravity (proyecto en el cerebro)", activo=r["activo"],
                temporalidad=r["temporalidad"], lado=r["lado"], tipo="cartera", montable="no", motivo=r["motivo"],
                estado="sin medir en Forja (Antigravity dio cifras)", resultado=r["resultado"], veredicto="sin verificar en Forja",
                ruta=r["ruta"]))  # fmt: skip
            continue
        if r["martingala"]:
            montable = "no (martingala o rejilla, según Antigravity)"
        elif r["mira_futuro"]:
            montable = "no (mira el futuro, según Antigravity)"
        else:
            montable = "sin revisar"
        extra = [x for x, si in (("con stop", r["stop"]), ("con objetivo", r["objetivo"])) if si]
        out.append(fila(
            id=r["id"], coleccion="antigravity: repos abiertos", fase="Antigravity 2026-11-29",
            nombre=r["nombre"], origen=r["origen"], url=r["url"], licencia=r["licencia"],
            temporalidad=r["temporalidad"], tipo=r["plataforma"], montable=montable,
            motivo="; ".join([f"Antigravity: {r['familia']}, {r['prioridad']}", *extra, *([r["toxica"]] if r.get("toxica") else [])]),
            estado="sin medir", duplicada=r.get("duplicada"), ruta=r["ruta"]))  # fmt: skip
    return out


def construir() -> list[dict]:
    filas: list[dict] = []
    for f in (
        de_campanas,
        de_spot17,
        de_spot18,
        de_fondeo,
        de_banco,
        de_codex,
        de_rescate,
        de_redes21,
        de_bots,
        de_antigravity,
    ):
        filas += f()
    filas += [fila(**x) for x in SUELTAS]
    vistos = set()
    unicas = []
    for r in filas:
        if r["id"] in vistos:
            continue
        vistos.add(r["id"])
        unicas.append(r)
    return unicas


def main() -> int:
    filas = construir()
    db = SALIDA / "estrategias.sqlite"
    db.unlink(missing_ok=True)
    with sqlite3.connect(db) as c:
        c.execute(
            f"CREATE TABLE estrategias ({', '.join(f'{x} TEXT' for x in COLUMNAS)}, PRIMARY KEY (id))"
        )
        c.executemany(f"INSERT INTO estrategias VALUES ({', '.join('?' for _ in COLUMNAS)})",
                      [tuple(None if r[x] is None else str(r[x]) for x in COLUMNAS) for r in filas])  # fmt: skip
        c.execute("CREATE INDEX i_coleccion ON estrategias (coleccion)")
        c.execute("CREATE INDEX i_estado ON estrategias (estado)")
        resumen = c.execute("SELECT coleccion, fase, COUNT(*), SUM(estado LIKE 'medida%' OR estado LIKE 'en papel%'), "
                            "SUM(duplicada IS NULL) FROM estrategias GROUP BY coleccion, fase ORDER BY COUNT(*) DESC").fetchall()  # fmt: skip
    with open(SALIDA / "estrategias.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNAS)
        w.writeheader()
        w.writerows(filas)
    (SALIDA / "resumen.json").write_text(json.dumps(
        [{"coleccion": a, "fase": b, "estrategias": n, "medidas": m, "sin_duplicar": u} for a, b, n, m, u in resumen],
        indent=1, ensure_ascii=False) + "\n", encoding="utf-8")  # fmt: skip
    print(f"{len(filas)} estrategias")
    for a, b, n, m, u in resumen:
        print(f"  {n:5d}  medidas {m:4d}  sin duplicar {u:5d}  {a} (fase {b})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
