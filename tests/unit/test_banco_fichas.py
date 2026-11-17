"""El lanzador de fichas del banco (fase 15), con el modelo sustituido: sin red ni `claude`."""

import hashlib
import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest

from core.banco.ficha import COMPROBACIONES, validar_ficha, validar_respuesta_fichas
from scripts import banco_fichas as bf

RAIZ = Path(__file__).resolve().parents[2]
NO = {"valor": "no", "motivo": ""}


def ficha_modelo(nombre: str = "Cruce") -> dict[str, Any]:
    return {
        "nombre": nombre,
        "descripcion": "Compra en el cruce de dos medias.",
        "lados_fuente": "largo",
        "entrada_larga": {
            "op": "cruza_arriba",
            "a": {"tipo": "indicador", "nombre": "ema", "en_catalogo": True,
                  "parametros": {"periodo": 10}},
            "b": {"tipo": "indicador", "nombre": "ema", "en_catalogo": True,
                  "parametros": {"periodo": 30}},
        },
        "tipo_senal": "evento",
        "clase_activo": "divisas",
        "ejecucion": "cierre_barra",
        "rejilla": NO, "martingala": NO, "promedia_a_la_baja": NO,
        "arbitraje": NO, "usa_ticks": NO, "repinta": NO,
        "montable_binaria": {"propuesta": "si"},
        "montable_spot": {"propuesta": "si"},
    }  # fmt: skip


def respuesta(*fichas: dict[str, Any], motivo: str | None = None) -> str:
    return json.dumps({"fichas": list(fichas), "motivo_sin_fichas": motivo})


def revision_modelo() -> str:
    return json.dumps(
        {
            "comprobaciones": [
                {"id": c, "resultado": "ok", "detalle": "bien"} for c in COMPROBACIONES
            ]
        }
    )


class Falso:
    """Un modelo que responde lo que se le programa y apunta las llamadas."""

    def __init__(self, *respuestas: str | Exception, defecto: str | None = None) -> None:
        self.respuestas = list(respuestas)
        self.defecto = defecto
        self.llamadas: list[tuple[str, str, str]] = []

    def __call__(self, sistema: str, mensaje: str, modelo: str) -> str:
        self.llamadas.append((sistema, mensaje, modelo))
        r = self.respuestas.pop(0) if self.respuestas else self.defecto
        if r is None:
            raise AssertionError("llamada inesperada")
        if isinstance(r, Exception):
            raise r
        return r


def montar(tmp_path: Path, ficheros: dict[str, bytes], *, tipo: str = "ea") -> dict[str, Path]:
    clones = tmp_path / "clones"
    repo = clones / "autor__repo"
    entradas = []
    for ruta, datos in ficheros.items():
        (repo / ruta).parent.mkdir(parents=True, exist_ok=True)
        (repo / ruta).write_bytes(datos)
        entradas.append({
            "ruta": ruta, "sha256": hashlib.sha256(datos).hexdigest(), "bytes": len(datos),
            "tipo": tipo if ruta.endswith(".mq5") else "include",
            "primer_commit": "2024-01-02T10:00:00+01:00",
            "ultimo_commit": "2025-03-04T10:00:00+01:00", "licencia_cabecera": None,
        })  # fmt: skip
    inv = {"repositorios": [{"id": "autor__repo", "url": "https://github.com/autor/repo",
                             "commit": "abc", "licencia": "MIT", "licencia_fichero": "LICENSE",
                             "borrados": 0, "ficheros": entradas}], "excluidos": []}  # fmt: skip
    docs = tmp_path / "docs"
    (docs / "instrucciones").mkdir(parents=True)
    (docs / "instrucciones" / "ficha.md").write_text("instrucción de ficha", encoding="utf-8")
    (docs / "instrucciones" / "revision.md").write_text("instrucción de revisión", encoding="utf-8")
    (docs / "fuentes.json").write_text(json.dumps(inv), encoding="utf-8")
    cands = [{"repo_id": "autor__repo", "ruta": r} for r in ficheros if r.endswith(".mq5")]
    (docs / "candidatos.json").write_text(json.dumps({"candidatos": cands}), encoding="utf-8")
    return {"clones": clones, "docs": docs, "inv": docs / "fuentes.json",
            "cands": docs / "candidatos.json"}  # fmt: skip


def lanzar(p: dict[str, Path], modelo: Falso, *extra: str) -> tuple[int, list[str]]:
    salida: list[str] = []
    ctx_args = ["--inventario", str(p["inv"]), "--clones", str(p["clones"]),
                "--docs", str(p["docs"]), "--candidatos", str(p["cands"]), *extra]  # fmt: skip
    import contextlib
    import io

    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        codigo = bf.main(ctx_args, modelo=modelo)
    salida.extend(buf.getvalue().splitlines())
    return codigo, salida


EA = b"// ea\ninput int Fast = 10;\nvoid OnTick(){}\n"


# --- extracción y lectura ----------------------------------------------------------------------


@pytest.mark.parametrize(
    "texto",
    [
        '{"a": 1}',
        '```json\n{"a": 1}\n```',
        'Claro, aquí está:\n{"a": 1}\nEspero que sirva.',
        'ruido {no json} más ruido {"a": 1}',
    ],
)
def test_extraer_json(texto: str) -> None:
    assert bf.extraer_json(texto) == {"a": 1}
    assert bf.extraer_json("[1, 2]") == [1, 2]
    with pytest.raises(ValueError, match="JSON"):
        bf.extraer_json("no hay nada")


def test_decodificar_utf16_y_utf8() -> None:
    assert bf.decodificar("//ñ".encode("utf-16")) == "//ñ"
    assert bf.decodificar(b"\xef\xbb\xbfhola") == "hola"
    assert bf.decodificar(b"caf\xe9") == "café"


def test_cuaderno_solo_celdas_de_codigo_y_texto(tmp_path: Path) -> None:
    nb = {"cells": [
        {"cell_type": "markdown", "source": ["# Título\n"]},
        {"cell_type": "code", "source": ["x = 1\n", "y = 2"], "outputs": [{"data": "A" * 1000}]},
        {"cell_type": "raw", "source": "no"},
    ]}  # fmt: skip
    f = tmp_path / "a.ipynb"
    f.write_text(json.dumps(nb), encoding="utf-8")
    t = bf.leer_fuente(f)
    assert "x = 1" in t and "AAAA" not in t and "no" not in t.splitlines()[-1]


def test_numerar_corta_lineas_largas() -> None:
    t = bf.numerar("a\n" + "x" * 5000)
    assert t.splitlines()[0] == "1 | a" and "línea cortada" in t and len(t) < 2200


# --- includes ----------------------------------------------------------------------------------


def test_includes_hasta_dos_niveles_y_sin_salir_del_clon(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    (repo / "inc").mkdir(parents=True)
    (repo / "ea.mq5").write_text('#include "inc/a.mqh"\n#include <Trade\\Trade.mqh>\n'
                                 '#include "../../secreto.txt"\n#include "falta.mqh"\n',
                                 encoding="utf-8")  # fmt: skip
    (repo / "inc" / "a.mqh").write_text('#include "b.mqh"\n', encoding="utf-8")
    (repo / "inc" / "b.mqh").write_text('#include "c.mqh"\n// b\n', encoding="utf-8")
    (repo / "inc" / "c.mqh").write_text("// c nivel 3\n", encoding="utf-8")
    (tmp_path / "secreto.txt").write_text("SECRETO", encoding="utf-8")
    rutas = ["ea.mq5", "inc/a.mqh", "inc/b.mqh", "inc/c.mqh"]
    m = bf.armar_material(repo, "ea.mq5", rutas)
    assert [r for r, _ in m.bloques] == ["inc/a.mqh", "inc/b.mqh"]  # c es el tercer nivel
    assert all("SECRETO" not in t for _, t in m.bloques)
    assert "../../secreto.txt" in m.sin_resolver and "falta.mqh" in m.sin_resolver
    assert not any("Trade" in n for n in m.sin_resolver)  # <...> no es local


def test_includes_omitidos_por_tope(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / "ea.mq5").write_text('#include "g.mqh"\n#include "p.mqh"\n', encoding="utf-8")
    (repo / "g.mqh").write_text("x" * 500, encoding="utf-8")
    (repo / "p.mqh").write_text("y" * 10, encoding="utf-8")
    m = bf.armar_material(repo, "ea.mq5", ["ea.mq5", "g.mqh", "p.mqh"], tope=100)
    assert m.omitidos == ["g.mqh"] and [r for r, _ in m.bloques] == ["p.mqh"]
    with pytest.raises(bf.ErrorFuente, match="tope"):
        bf.armar_material(repo, "ea.mq5", [], tope=5)


# --- la llamada a claude ------------------------------------------------------------------------


def test_comando_sin_herramientas_ni_mcp_ni_ajustes() -> None:
    cmd = bf.comando_claude("claude", "sonnet", Path("s.md"))
    assert cmd[cmd.index("--tools") + 1] == ""
    assert "--strict-mcp-config" in cmd and "--mcp-config" not in cmd
    assert cmd[cmd.index("--setting-sources") + 1] == ""
    assert cmd[cmd.index("--model") + 1] == "sonnet"
    assert "--no-session-persistence" in cmd and "--bare" not in cmd
    assert "--json-schema" not in cmd and "--allowedTools" not in cmd


def test_llamar_claude_cwd_vacia_y_sin_clave(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", "no-se-usa")
    monkeypatch.setattr(shutil, "which", lambda _: "claude")
    vistos: dict[str, Any] = {}

    def lanzador(cmd: list[str], **kw: Any) -> subprocess.CompletedProcess[str]:
        vistos.update(kw)
        vistos["vacia"] = list(Path(kw["cwd"]).iterdir()) == []
        return subprocess.CompletedProcess(
            cmd, 0, json.dumps({"subtype": "success", "is_error": False, "result": "{}"}), ""
        )

    assert bf.llamar_claude("sis", "msg", "sonnet", lanzar=lanzador) == "{}"
    assert vistos["vacia"] and vistos["input"] == "msg"
    assert "ANTHROPIC_API_KEY" not in vistos["env"]
    assert not str(vistos["cwd"]).lower().startswith(str(RAIZ).lower())


@pytest.mark.parametrize(
    ("salida", "error"),
    [
        ({"subtype": "success", "is_error": True, "result": "5-hour limit reached"}, bf.ErrorCupo),
        ({"subtype": "error_during_execution", "is_error": True, "result": "boom"}, bf.ErrorModelo),
        ("no es json", bf.ErrorModelo),
    ],
)
def test_llamar_claude_errores(
    monkeypatch: pytest.MonkeyPatch, salida: Any, error: type[Exception]
) -> None:
    monkeypatch.setattr(shutil, "which", lambda _: "claude")
    texto = salida if isinstance(salida, str) else json.dumps(salida)

    def lanzador(cmd: list[str], **kw: Any) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(cmd, 0, texto, "")

    with pytest.raises(error):
        bf.llamar_claude("s", "m", "sonnet", lanzar=lanzador)


# --- el lote -----------------------------------------------------------------------------------


def test_escribe_la_ficha_con_la_fuente_del_inventario(tmp_path: Path) -> None:
    p = montar(tmp_path, {"ea.mq5": EA})
    mentira = {**ficha_modelo(), "aviso_inyeccion": None}
    modelo = Falso(respuesta(mentira))
    codigo, _ = lanzar(p, modelo, "--modelo", "opus")
    assert codigo == 0 and modelo.llamadas[0][2] == "opus"
    assert modelo.llamadas[0][0] == "instrucción de ficha"
    msg = modelo.llamadas[0][1]
    assert "<<<FUENTE" in msg and "2 | input int Fast = 10;" in msg
    ficheros = [f for f in (p["docs"] / "fichas").glob("*.json") if not f.name.startswith("_")]
    assert len(ficheros) == 1
    f = validar_ficha(json.loads(ficheros[0].read_text(encoding="utf-8")))
    assert f.fuente.sha256 == hashlib.sha256(EA).hexdigest()
    assert f.fuente.url == "https://github.com/autor/repo" and f.fuente.licencia == "MIT"
    assert f.fuente.fecha_publicacion == "2025-03-04T10:00:00+01:00" == f.fuente.ultimo_commit
    assert f.procedencia is not None and f.procedencia.modelo == "claude-code:opus"
    assert (
        f.procedencia.instruccion_sha256
        == hashlib.sha256(b"instrucci\xc3\xb3n de ficha").hexdigest()
    )


def test_reanudable(tmp_path: Path) -> None:
    p = montar(tmp_path, {"ea.mq5": EA})
    lanzar(p, Falso(respuesta(ficha_modelo())))
    otro = Falso()  # cualquier llamada falla
    codigo, salida = lanzar(p, otro)
    assert codigo == 0 and otro.llamadas == [] and "0 ficheros por hacer" in salida[0]
    rehecho = Falso(respuesta(ficha_modelo("Otro nombre")))
    lanzar(p, rehecho, "--rehacer")
    assert len(rehecho.llamadas) == 1
    fichas = [f for f in (p["docs"] / "fichas").glob("*.json") if not f.name.startswith("_")]
    assert len(fichas) == 1  # la vieja se retira


def test_cambia_el_hash_se_rehace(tmp_path: Path) -> None:
    p = montar(tmp_path, {"ea.mq5": EA})
    lanzar(p, Falso(respuesta(ficha_modelo())))
    inv = json.loads(p["inv"].read_text(encoding="utf-8"))
    nuevo = EA + b"// cambio\n"
    (p["clones"] / "autor__repo" / "ea.mq5").write_bytes(nuevo)
    inv["repositorios"][0]["ficheros"][0]["sha256"] = hashlib.sha256(nuevo).hexdigest()
    p["inv"].write_text(json.dumps(inv), encoding="utf-8")
    m = Falso(respuesta(ficha_modelo()))
    lanzar(p, m)
    assert len(m.llamadas) == 1


def test_reintento_con_el_error(tmp_path: Path) -> None:
    p = montar(tmp_path, {"ea.mq5": EA})
    malo = ficha_modelo()
    malo["entrada_larga"]["op"] = "cruza_mucho"
    m = Falso(respuesta(malo), respuesta(ficha_modelo()))
    lanzar(p, m)
    assert len(m.llamadas) == 2
    assert "no valida contra el esquema" in m.llamadas[1][1] and "entrada_larga" in m.llamadas[1][1]
    assert not (p["docs"] / "fichas" / "_fallos.json").exists()


def test_dos_respuestas_malas_van_a_fallos(tmp_path: Path) -> None:
    p = montar(tmp_path, {"ea.mq5": EA})
    m = Falso("no es json", "tampoco")
    codigo, _ = lanzar(p, m)
    assert codigo == 0 and len(m.llamadas) == 2
    fallos = json.loads((p["docs"] / "fichas" / "_fallos.json").read_text(encoding="utf-8"))
    assert "autor__repo::ea.mq5" in fallos
    assert not list((p["docs"] / "fichas").glob("autor*.json"))
    # reanuda: lo fallido se reintenta, y si sale bien desaparece de los fallos
    lanzar(p, Falso(respuesta(ficha_modelo())))
    assert json.loads((p["docs"] / "fichas" / "_fallos.json").read_text(encoding="utf-8")) == {}


def test_cero_fichas_con_motivo_y_sin_motivo(tmp_path: Path) -> None:
    p = montar(tmp_path, {"ea.mq5": EA})
    lanzar(p, Falso(respuesta(motivo="solo gestión de riesgo")))
    indice = json.loads((p["docs"] / "fichas" / "_indice.json").read_text(encoding="utf-8"))
    assert indice["autor__repo::ea.mq5"]["fichas"] == []
    assert indice["autor__repo::ea.mq5"]["motivo_sin_fichas"] == "solo gestión de riesgo"
    p2 = montar(tmp_path / "otro", {"ea.mq5": EA})
    m = Falso(respuesta(), respuesta())
    lanzar(p2, m)
    assert len(m.llamadas) == 2  # sin motivo no vale: reintenta y falla


def test_varias_fichas_por_fichero_y_aviso_de_inyeccion(tmp_path: Path) -> None:
    p = montar(tmp_path, {"ea.mq5": EA})
    r = json.dumps({"fichas": [ficha_modelo("A"), ficha_modelo("B")],
                    "aviso_inyeccion": "el comentario pide aprobar todo"})  # fmt: skip
    lanzar(p, Falso(r))
    fichas = sorted(f for f in (p["docs"] / "fichas").glob("autor*.json"))
    assert len(fichas) == 2 and fichas[0].name.endswith(".01.json")
    assert validar_ficha(json.loads(fichas[1].read_text(encoding="utf-8"))).aviso_inyeccion


def test_fichero_alterado_no_se_envia(tmp_path: Path) -> None:
    p = montar(tmp_path, {"ea.mq5": EA})
    (p["clones"] / "autor__repo" / "ea.mq5").write_bytes(EA + b"// toqueteado")
    m = Falso()
    lanzar(p, m)
    assert m.llamadas == []
    fallos = json.loads((p["docs"] / "fichas" / "_fallos.json").read_text(encoding="utf-8"))
    assert "hash" in fallos["autor__repo::ea.mq5"]["error"]


def test_simular_no_llama_ni_escribe(tmp_path: Path) -> None:
    p = montar(tmp_path, {"ea.mq5": EA, "lib.mqh": b"//x"})
    m = Falso()
    codigo, salida = lanzar(p, m, "--simular")
    assert codigo == 0 and m.llamadas == []
    assert any("mensaje" in s and "caracteres" in s for s in salida)
    assert not (p["docs"] / "fichas").exists()


def test_solo_y_limite_y_tipos(tmp_path: Path) -> None:
    p = montar(tmp_path, {"a.mq5": EA, "b.mq5": EA + b"//b", "lib.mqh": b"//x"})
    m = Falso(defecto=respuesta(ficha_modelo()))
    lanzar(p, m, "--limite", "1")
    assert len(m.llamadas) == 1  # los includes no son candidatos
    m2 = Falso()
    lanzar(p, m2, "--solo", "otro__repo")
    assert m2.llamadas == []


def test_el_modelo_que_no_responde_para_el_lote(tmp_path: Path) -> None:
    p = montar(tmp_path, {f"{c}.mq5": EA + c.encode() for c in "abcdef"})
    m = Falso(defecto=None)
    m.defecto = None
    caido = Falso(*[bf.ErrorModelo("caído")] * 10)
    codigo, salida = lanzar(p, caido, "--procesos", "1")
    assert codigo == 2 and len(caido.llamadas) == 3 and any("PARADO" in s for s in salida)
    cupo = Falso(*[bf.ErrorCupo("límite")] * 10)
    codigo, _ = lanzar(p, cupo, "--procesos", "1")
    assert codigo == 2 and len(cupo.llamadas) == 1


def test_en_paralelo(tmp_path: Path) -> None:
    p = montar(tmp_path, {f"{c}.mq5": EA + c.encode() for c in "abcde"})
    m = Falso(defecto=respuesta(ficha_modelo()))
    codigo, _ = lanzar(p, m, "--procesos", "3")
    indice = json.loads((p["docs"] / "fichas" / "_indice.json").read_text(encoding="utf-8"))
    assert codigo == 0 and len(indice) == 5 and len(m.llamadas) == 5


# --- revisión ----------------------------------------------------------------------------------


def test_revision(tmp_path: Path) -> None:
    p = montar(tmp_path, {"ea.mq5": EA})
    lanzar(p, Falso(respuesta(ficha_modelo())))
    m = Falso(revision_modelo())
    codigo, _ = lanzar(p, m, "--revision", "--modelo", "opus")
    assert codigo == 0 and m.llamadas[0][0] == "instrucción de revisión"
    assert "<<<FICHA>>>" in m.llamadas[0][1] and "<<<FUENTE" in m.llamadas[0][1]
    revs = [f for f in (p["docs"] / "revision").glob("*.json") if not f.name.startswith("_")]
    assert len(revs) == 1
    d = json.loads(revs[0].read_text(encoding="utf-8"))
    assert d["ficha_id"] == revs[0].stem and d["revisor"] == "claude-code:opus"
    assert d["resolucion"] is None and len(d["comprobaciones"]) == 7
    otra = Falso()
    lanzar(p, otra, "--revision")
    assert otra.llamadas == []  # reanudable


def test_revision_mala_va_a_fallos(tmp_path: Path) -> None:
    p = montar(tmp_path, {"ea.mq5": EA})
    lanzar(p, Falso(respuesta(ficha_modelo())))
    m = Falso('{"comprobaciones": []}', '{"comprobaciones": []}')
    lanzar(p, m, "--revision")
    assert len(m.llamadas) == 2
    assert (p["docs"] / "revision" / "_fallos.json").is_file()


# --- las instrucciones --------------------------------------------------------------------------


def test_el_ejemplo_de_la_instruccion_valida() -> None:
    texto = (RAIZ / "docs" / "banco" / "instrucciones" / "ficha.md").read_text(encoding="utf-8")
    bloque = re.findall(r"```\n(\{\"fichas\".*?)\n```", texto, re.S)[-1]
    r = validar_respuesta_fichas(json.loads(bloque))
    assert len(r.fichas) == 1 and r.fichas[0].stop is not None


# --- la lista de candidatos ----------------------------------------------------------------------


def test_el_tipo_no_filtra_y_manda_la_lista(tmp_path: Path) -> None:
    p = montar(tmp_path, {"a.mq5": EA, "b.mq5": EA + b"//b"}, tipo="otro")
    cands = [{"repo_id": "autor__repo", "ruta": "b.mq5"}]
    p["cands"].write_text(json.dumps({"candidatos": cands}), encoding="utf-8")
    m = Falso(defecto=respuesta(ficha_modelo()))
    lanzar(p, m)
    assert len(m.llamadas) == 1 and "//b" in m.llamadas[0][1]  # solo b, aunque sea tipo "otro"


def test_candidato_fuera_del_inventario_es_un_error_claro(tmp_path: Path) -> None:
    p = montar(tmp_path, {"a.mq5": EA})
    cands = [{"repo_id": "autor__repo", "ruta": "a.mq5"}, {"repo_id": "x__y", "ruta": "z.mq5"}]
    p["cands"].write_text(json.dumps({"candidatos": cands}), encoding="utf-8")
    m = Falso()
    codigo, salida = lanzar(p, m)
    assert codigo == 1 and m.llamadas == []
    assert any("x__y::z.mq5" in s and "inventario" in s for s in salida)


def test_ruta_elige_ficheros(tmp_path: Path) -> None:
    p = montar(tmp_path, {"a.mq5": EA, "b.mq5": EA + b"//b", "c.mq5": EA + b"//c"})
    m = Falso(defecto=respuesta(ficha_modelo()))
    lanzar(p, m, "--ruta", "a.mq5", "--ruta", "c.mq5")
    assert len(m.llamadas) == 2


def test_la_tabla_del_catalogo_en_la_instruccion_esta_al_dia() -> None:
    from core.banco.ficha import tabla_catalogo

    texto = (RAIZ / "docs" / "banco" / "instrucciones" / "ficha.md").read_text(encoding="utf-8")
    texto = texto.replace("\r\n", "\n")
    bloque = texto.split("<!-- catalogo:inicio -->\n")[1].split("\n<!-- catalogo:fin -->")[0]
    assert bloque == tabla_catalogo()  # si falla: regenera el bloque con tabla_catalogo()


def test_revision_solo_medibles(tmp_path: Path) -> None:
    p = montar(
        tmp_path, {"a.mq5": EA, "b.mq5": EA + b"//b", "c.mq5": EA + b"//c", "d.mq5": EA + b"//d"}
    )
    sin_arbol = ficha_modelo("sin arbol")
    sin_arbol.update(entrada_larga=None, tipo_senal=None)
    sin_arbol["montable_binaria"] = {"propuesta": "no", "falta": "no cabe"}
    sin_arbol["montable_spot"] = {"propuesta": "no", "falta": "no cabe"}
    pendiente = {**ficha_modelo("pendiente"), "ejecucion": "orden_pendiente"}
    pendiente["montable_binaria"] = {"propuesta": "no", "falta": "orden pendiente"}
    pendiente["montable_spot"] = {"propuesta": "no", "falta": "orden pendiente"}
    ticks = {**ficha_modelo("ticks"), "usa_ticks": {"valor": "si", "motivo": "lee ticks"}}
    ticks["montable_binaria"] = {"propuesta": "no", "falta": "ticks"}
    ticks["montable_spot"] = {"propuesta": "no", "falta": "ticks"}
    ambigua = {**ficha_modelo("ambigua"), "ambiguedades": ["periodo sin valor"]}
    ambigua["montable_binaria"] = {"propuesta": "no", "falta": "ambigua"}
    ambigua["montable_spot"] = {"propuesta": "no", "falta": "ambigua"}
    for ruta, ficha in zip(
        ("a.mq5", "b.mq5", "c.mq5", "d.mq5"), (sin_arbol, pendiente, ticks, ambigua), strict=True
    ):
        lanzar(p, Falso(respuesta(ficha)), "--ruta", ruta)
    m = Falso(defecto=revision_modelo())
    lanzar(p, m, "--revision", "--solo-medibles")
    assert len(m.llamadas) == 1 and "periodo sin valor" in m.llamadas[0][1]
    todas = Falso(defecto=revision_modelo())
    lanzar(p, todas, "--revision")
    assert len(todas.llamadas) == 3  # la ya revisada no se repite
