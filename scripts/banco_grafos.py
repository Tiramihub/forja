"""De las fichas del banco a los grafos de señal y al recuento (fase 15, plan §3; ADR-0061).

Lee `docs/banco/fichas/*.json`, monta con `core/banco/generador.py` cada lado de las que entran
(sin bloqueos duros para binarias y con la decisión, o la propuesta mientras no haya decisión, en
`si`) y escribe:

- `docs/banco/grafos/<ficha_id>.<largo|corto>.json`: un grafo por lado montado;
- `docs/banco/grafos/_indice.json`: `{"reglas": [{id, ficha_id, lado, grafo, hash, temporalidades,
  fecha_publicacion}]}`, lo que consume la campaña;
- `docs/banco/recuento.json` y `docs/banco/recuento.md`: lo leído, lo que no se monta y por qué,
  las piezas que faltan y los grafos idénticos entre fichas distintas.

Es determinista (mismas fichas, mismos ficheros, byte a byte) y se puede volver a pasar cuando
cambian las fichas o las decisiones: los grafos que dejan de existir se borran. No modifica las
fichas.

    uv run python -m scripts.banco_grafos
"""

import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from core.banco.ficha import ErrorFicha, Ficha, validar_ficha
from core.banco.generador import (
    LADOS,
    SUPUESTO_SERVIDOR,
    EvaluacionFicha,
    Montaje,
    evaluar_ficha,
    hash_sin_temporalidad,
    montar_lado,
    temporalidades_de,
)

RAIZ = Path(__file__).resolve().parents[1]
DOCS_BANCO = RAIZ / "docs" / "banco"
CATEGORIAS_MOTIVO = (
    ("gestion", ("gestión", "gestion", "riesgo", "lote", "trailing", "stop")),
    ("libreria", ("librería", "libreria", "biblioteca", "utilidad", "helper", "include", "clase")),
    ("visual", ("panel", "dibuja", "visual", "gráfico", "grafico", "alerta", "dashboard")),
    ("indicador", ("indicador", "buffer", "sin señal", "sin senal")),
    ("analisis", ("análisis", "analisis", "datos", "cuaderno", "descarga", "estadíst", "simula")),
)


def categoria_motivo(texto: str | None) -> str:
    """Una categoría gruesa del motivo con que un fichero no tiene regla (por palabras clave)."""
    t = (texto or "").lower()
    for cat, claves in CATEGORIAS_MOTIVO:
        if any(c in t for c in claves):
            return cat
    return "otro"


def _leer(ruta: Path, defecto: Any) -> Any:
    return json.loads(ruta.read_text(encoding="utf-8")) if ruta.is_file() else defecto


def _escribir(ruta: Path, datos: Any) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    texto = json.dumps(datos, ensure_ascii=False, indent=2) + "\n"
    ruta.write_text(texto, encoding="utf-8", newline="\n")


def cargar_fichas(carpeta: Path) -> tuple[list[Ficha], list[dict[str, str]]]:
    fichas: list[Ficha] = []
    invalidas: list[dict[str, str]] = []
    for ruta in sorted(carpeta.glob("*.json")):
        if ruta.name.startswith("_"):
            continue
        try:
            fichas.append(validar_ficha(json.loads(ruta.read_text(encoding="utf-8"))))
        except (ValueError, ErrorFicha) as e:
            invalidas.append({"fichero": ruta.name, "error": str(e).splitlines()[0][:200]})
    fichas.sort(key=lambda f: f.id)
    return fichas, invalidas


def _ordenado(c: Counter[str]) -> dict[str, int]:
    return dict(sorted(c.items(), key=lambda kv: (-kv[1], kv[0])))


def _n_lados(f: Ficha) -> int:
    return int(f.entrada_larga is not None) + int(f.entrada_corta is not None)


def recuento(
    fichas: list[Ficha],
    invalidas: list[dict[str, str]],
    evaluaciones: list[EvaluacionFicha],
    indice_fuentes: dict[str, Any],
    fallos: dict[str, Any],
    candidatos: int | None,
    reglas: list[dict[str, Any]],
    montajes: dict[str, Montaje],
) -> dict[str, Any]:
    por_id = {f.id: f for f in fichas}
    # Los ficheros leídos y los que no tienen regla.
    sin_regla = {k: v for k, v in indice_fuentes.items() if not v.get("fichas")}
    motivos = Counter(categoria_motivo(v.get("motivo_sin_fichas")) for v in sin_regla.values())
    leidos = len(indice_fuentes)
    # Las causas, la primera de cada ficha (excluyentes) y todas (no excluyentes).
    primera: Counter[str] = Counter()
    primera_lados: Counter[str] = Counter()
    todas: Counter[str] = Counter()
    duda: list[str] = []
    for ev in evaluaciones:
        f = por_id[ev.ficha_id]
        if ev.estado == "duda":
            duda.append(ev.ficha_id)
        elif ev.estado == "fuera" and ev.causa:
            primera[ev.causa] += 1
            primera_lados[ev.causa] += _n_lados(f)
        for c in ev.causas:
            todas[c] += 1
    # Las piezas que faltan: en las fichas que solo se quedan fuera por eso, y en todas las que
    # tienen árbol y temporalidad medida (lo que haría falta si se levantara lo demás).
    reales: dict[str, set[tuple[str, str]]] = defaultdict(set)
    potenciales: dict[str, set[tuple[str, str]]] = defaultdict(set)
    for ev in evaluaciones:
        if ev.causa == "pieza_falta":
            for lado, m in ev.lados.items():
                for p in m.faltas:
                    reales[p].add((ev.ficha_id, lado))
    for f in fichas:
        if temporalidades_de(f) is None:
            continue
        for lado in LADOS:
            if (f.entrada_larga if lado == "largo" else f.entrada_corta) is None:
                continue
            m = montar_lado(f, lado)
            for p in m.faltas:
                potenciales[p].add((f.id, lado))

    def tabla(d: dict[str, set[tuple[str, str]]]) -> dict[str, dict[str, int]]:
        filas = {p: {"lados": len(s), "fichas": len({i for i, _ in s})} for p, s in d.items()}
        return dict(sorted(filas.items(), key=lambda kv: (-kv[1]["lados"], kv[0])))

    montables = [ev for ev in evaluaciones if ev.estado == "montable"]
    por_lado = Counter(r["lado"] for r in reglas)
    tfs: Counter[str] = Counter()
    for r in reglas:
        tfs["+".join(r["temporalidades"])] += 1
    servidor = sorted(
        ev.ficha_id
        for ev in montables
        if any(SUPUESTO_SERVIDOR in m.supuestos for m in ev.montados)
    )
    grupos: dict[str, list[str]] = defaultdict(list)
    sin_tf: dict[str, list[str]] = defaultdict(list)
    for r in reglas:
        grupos[r["hash"]].append(r["id"])
        h2 = hash_sin_temporalidad(montajes[r["id"]])
        if h2:
            sin_tf[h2].append(r["id"])
    identicos: list[dict[str, Any]] = [
        {"hash": h, "reglas": sorted(ids)}
        for h, ids in grupos.items()
        if len({i.rsplit(".", 1)[0] for i in ids}) > 1
    ]
    identicos.sort(key=lambda g: str(g["reglas"]))
    otra_tf: list[dict[str, Any]] = [
        {"reglas": sorted(ids)}
        for ids in sin_tf.values()
        if len(ids) > 1 and len({montajes[i].hash for i in ids}) > 1
    ]
    otra_tf.sort(key=lambda g: str(g["reglas"]))
    return {
        "ficheros": {
            "candidatos": candidatos,
            "leidos": leidos,
            "pendientes": None if candidatos is None else max(candidatos - leidos, 0),
            "con_fichas": leidos - len(sin_regla),
            "sin_regla": len(sin_regla),
            "sin_regla_por_motivo": _ordenado(motivos),
            "con_fallo": len(fallos),
        },
        "fichas": {
            "total": len(fichas),
            "invalidas": invalidas,
            "por_lados_de_la_fuente": _ordenado(Counter(f.lados_fuente for f in fichas)),
            "lados_con_arbol": {
                "largo": sum(f.entrada_larga is not None for f in fichas),
                "corto": sum(f.entrada_corta is not None for f in fichas),
            },
        },
        "no_montables_por_causa": {
            c: {"fichas": n, "lados_con_arbol": primera_lados[c]}
            for c, n in _ordenado(primera).items()
        },
        "causas_no_excluyentes": _ordenado(todas),
        "en_duda": {"fichas": len(duda), "ids": sorted(duda)},
        "montables": {
            "fichas": len(montables),
            "reglas": len(reglas),
            "por_lado": {"largo": por_lado["largo"], "corto": por_lado["corto"]},
            "por_temporalidad": _ordenado(tfs),
        },
        "piezas_que_faltan": tabla(reales),
        "piezas_que_faltarian_si_se_levantara_lo_demas": tabla(potenciales),
        "supuesto_hora_de_servidor": {"texto": SUPUESTO_SERVIDOR, "fichas": servidor},
        "grafos_identicos_entre_fichas": identicos,
        "misma_logica_con_otra_temporalidad": otra_tf,
    }


def _md_tabla(cab: list[str], filas: list[list[Any]]) -> list[str]:
    out = ["| " + " | ".join(cab) + " |", "|" + "|".join("---" for _ in cab) + "|"]
    out += ["| " + " | ".join(str(x) for x in f) + " |" for f in filas]
    return out


def a_markdown(r: dict[str, Any]) -> str:
    fi, fc = r["ficheros"], r["fichas"]
    L = ["# Recuento del banco de reglas (generado por `scripts/banco_grafos.py`)", ""]
    L += ["No se edita a mano: se regenera con las fichas y las decisiones.", ""]
    L += ["## Ficheros", ""]
    L += _md_tabla(
        ["Concepto", "Ficheros"],
        [
            ["Candidatos", fi["candidatos"]],
            ["Leídos", fi["leidos"]],
            ["Pendientes", fi["pendientes"]],
            ["Con alguna regla", fi["con_fichas"]],
            ["Sin regla", fi["sin_regla"]],
            ["Con fallo", fi["con_fallo"]],
        ],
    )
    if fi["sin_regla_por_motivo"]:
        L += [
            "",
            "Sin regla, por motivo (clasificado por palabras clave del motivo que dio el modelo):",
            "",
        ]
        filas = [[k, v] for k, v in fi["sin_regla_por_motivo"].items()]
        L += _md_tabla(["Motivo", "Ficheros"], filas)
    L += ["", "## Fichas", ""]
    L += _md_tabla(
        ["Concepto", "Valor"],
        [
            ["Fichas válidas", fc["total"]],
            ["Fichas que no validan", len(fc["invalidas"])],
            ["Lados con árbol de entrada (largo)", fc["lados_con_arbol"]["largo"]],
            ["Lados con árbol de entrada (corto)", fc["lados_con_arbol"]["corto"]],
            *[[f"Fuente de lados «{k}»", v] for k, v in fc["por_lados_de_la_fuente"].items()],
        ],
    )
    L += ["", "## Montables", ""]
    m = r["montables"]
    L += _md_tabla(
        ["Concepto", "Valor"],
        [
            ["Fichas con algún lado montado", m["fichas"]],
            ["Reglas (lados montados)", m["reglas"]],
            ["  largo", m["por_lado"]["largo"]],
            ["  corto", m["por_lado"]["corto"]],
            *[[f"  en {k}", v] for k, v in m["por_temporalidad"].items()],
            ["Fichas en duda (sin decidir, fuera pero contadas)", r["en_duda"]["fichas"]],
        ],
    )
    L += ["", "## No montables, por causa (la primera de cada ficha; excluyentes)", ""]
    L += _md_tabla(
        ["Causa", "Fichas", "Lados con árbol"],
        [[c, v["fichas"], v["lados_con_arbol"]] for c, v in r["no_montables_por_causa"].items()],
    )
    L += ["", "Todas las causas de cada ficha (no excluyentes):", ""]
    L += _md_tabla(["Causa", "Fichas"], [[k, v] for k, v in r["causas_no_excluyentes"].items()])
    L += ["", "## Piezas que faltan", ""]
    L += ["De las fichas que solo se quedan fuera por una pieza que falta (por lado):", ""]
    L += _md_tabla(
        ["Pieza", "Lados", "Fichas"],
        [[p, v["lados"], v["fichas"]] for p, v in r["piezas_que_faltan"].items()],
    )
    L += ["", "Lo que faltaría en todas las fichas con árbol y temporalidad medida, aunque hoy "
          "las bloquee otra causa (orienta los nodos de las fases 16 y 17):", ""]  # fmt: skip
    L += _md_tabla(
        ["Pieza", "Lados", "Fichas"],
        [
            [p, v["lados"], v["fichas"]]
            for p, v in r["piezas_que_faltarian_si_se_levantara_lo_demas"].items()
        ],
    )
    L += ["", "## Supuesto de la hora de servidor", ""]
    L += [r["supuesto_hora_de_servidor"]["texto"] + ".", ""]
    L += [f"Fichas montadas que lo usan: {len(r['supuesto_hora_de_servidor']['fichas'])}."]
    for i in r["supuesto_hora_de_servidor"]["fichas"]:
        L.append(f"- `{i}`")
    L += ["", "## Grafos idénticos entre fichas distintas (mismo hash de lógica)", ""]
    if not r["grafos_identicos_entre_fichas"]:
        L.append("Ninguno.")
    for g in r["grafos_identicos_entre_fichas"]:
        L.append(f"- hash `{g['hash'][:16]}`: " + ", ".join(f"`{i}`" for i in g["reglas"]))
    L += ["", "No se decide aquí cuál se queda.", ""]
    L += ["## Misma lógica medida en otra temporalidad", ""]
    if not r["misma_logica_con_otra_temporalidad"]:
        L.append("Ninguna.")
    for g in r["misma_logica_con_otra_temporalidad"]:
        L.append("- " + ", ".join(f"`{i}`" for i in g["reglas"]))
    L += ["", "Resultados sobre datos pasados.", ""]
    return "\n".join(L)


def generar(
    fichas_dir: Path,
    salida: Path,
    *,
    ruta_relativa: str = "docs/banco",
    candidatos_json: Path | None = None,
    escribir: bool = True,
) -> dict[str, Any]:
    """Monta todo y escribe los grafos, el índice y el recuento. Devuelve el recuento."""
    fichas, invalidas = cargar_fichas(fichas_dir)
    evaluaciones = [evaluar_ficha(f) for f in fichas]
    reglas: list[dict[str, Any]] = []
    montajes: dict[str, Montaje] = {}
    por_id = {f.id: f for f in fichas}
    carpeta = salida / "grafos"
    escritos: set[str] = set()
    for ev in evaluaciones:
        f = por_id[ev.ficha_id]
        for lado, m in ev.lados.items():
            if m.grafo is None or m.hash is None:
                continue
            id_ = f"{f.id}.{lado}"
            montajes[id_] = m
            nombre = f"{id_}.json"
            if escribir:
                texto = m.grafo.model_dump_json(indent=2, exclude_none=True) + "\n"
                (carpeta).mkdir(parents=True, exist_ok=True)
                (carpeta / nombre).write_text(texto, encoding="utf-8", newline="\n")
            escritos.add(nombre)
            reglas.append(
                {
                    "id": id_,
                    "ficha_id": f.id,
                    "lado": lado,
                    "grafo": f"{ruta_relativa}/grafos/{nombre}",
                    "hash": m.hash,
                    "temporalidades": ev.temporalidades,
                    "fecha_publicacion": f.fuente.fecha_publicacion,
                }
            )
    reglas.sort(key=lambda r: r["id"])
    cands = None
    if candidatos_json is not None and candidatos_json.is_file():
        cands = len(_leer(candidatos_json, {}).get("candidatos", []))
    r = recuento(
        fichas, invalidas, evaluaciones,
        _leer(fichas_dir / "_indice.json", {}), _leer(fichas_dir / "_fallos.json", {}),
        cands, reglas, montajes,
    )  # fmt: skip
    if escribir:
        for viejo in carpeta.glob("*.json") if carpeta.is_dir() else []:
            if viejo.name not in escritos and viejo.name != "_indice.json":
                viejo.unlink()
        _escribir(carpeta / "_indice.json", {"reglas": reglas})
        _escribir(salida / "recuento.json", r)
        (salida / "recuento.md").write_text(a_markdown(r), encoding="utf-8", newline="\n")
    return r


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    p.add_argument("--fichas", type=Path, default=DOCS_BANCO / "fichas")
    p.add_argument("--salida", type=Path, default=DOCS_BANCO, help="carpeta docs/banco")
    p.add_argument("--candidatos", type=Path, default=DOCS_BANCO / "candidatos.json")
    p.add_argument("--simular", action="store_true", help="no escribe: solo imprime el recuento")
    a = p.parse_args(argv)
    r = generar(
        a.fichas, a.salida, candidatos_json=a.candidatos, escribir=not a.simular,
        ruta_relativa=(
            a.salida.resolve().relative_to(RAIZ).as_posix()
            if a.salida.resolve().is_relative_to(RAIZ)
            else a.salida.as_posix()
        ),
    )  # fmt: skip
    m = r["montables"]
    print(f"{r['fichas']['total']} fichas, {m['fichas']} montables, {m['reglas']} reglas")
    return 0


if __name__ == "__main__":
    sys.exit(main())
