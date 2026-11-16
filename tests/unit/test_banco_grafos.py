"""El script que genera los grafos, el índice y el recuento del banco (fase 15)."""

import json
from pathlib import Path
from typing import Any

from scripts.banco_grafos import categoria_motivo, generar, main
from tests.unit.test_banco_generador import NO_MONTABLE, cmp, cte, ficha, ind, px


def escribir(carpeta: Path, f: Any) -> None:
    carpeta.mkdir(parents=True, exist_ok=True)
    (carpeta / f"{f.id}.json").write_text(json.dumps(f.model_dump(mode="json")), encoding="utf-8")


def banco(tmp_path: Path) -> tuple[Path, Path]:
    fichas = tmp_path / "docs" / "banco" / "fichas"
    cruce = cmp(
        "cruza_arriba",
        ind("ema", parametros={"periodo": 10}),
        ind("ema", parametros={"periodo": 30}),
    )
    escribir(fichas, ficha(cruce, id="a__r.uno.11111111.01"))
    escribir(fichas, ficha(cruce, id="b__r.dos.22222222.01", nombre="Otra"))  # el mismo grafo
    escribir(
        fichas, ficha(cruce, id="c__r.tres.33333333.01", temporalidad="M15")
    )  # otra temporalidad
    escribir(
        fichas,
        ficha(
            cmp("mayor", px("cierre"), cte(1)),
            corto=cmp("menor", px("cierre"), cte(1)),
            id="d__r.cuatro.44444444.01",
        ),
    )
    escribir(
        fichas,
        ficha(
            cruce,
            id="e__r.cinco.55555555.01",
            ambiguedades=["duda"],
            montable_binaria=NO_MONTABLE,
            montable_spot=NO_MONTABLE,
        ),
    )
    tsi = cmp("mayor", ind("TSI_CD", en_catalogo=False), cte(0))
    escribir(fichas, ficha(tsi, id="f__r.seis.66666666.01"))
    escribir(
        fichas,
        ficha(
            cruce,
            id="g__r.siete.77777777.01",
            montable_binaria={"propuesta": "duda", "falta": "revisar"},
        ),
    )
    indice = {
        "a__r::uno.mq5": {"fichas": ["a__r.uno.11111111.01"]},
        "a__r::lib.mqh": {"fichas": [], "motivo_sin_fichas": "Es una librería de utilidades"},
    }
    (fichas / "_indice.json").write_text(json.dumps(indice), encoding="utf-8")
    (fichas / "_fallos.json").write_text(json.dumps({"x::y": {"error": "e"}}), encoding="utf-8")
    return fichas, tmp_path / "docs" / "banco"


def test_indice_grafos_y_recuento(tmp_path: Path) -> None:
    fichas, salida = banco(tmp_path)
    r = generar(fichas, salida, ruta_relativa="docs/banco")
    indice = json.loads((salida / "grafos" / "_indice.json").read_text(encoding="utf-8"))
    assert list(indice) == ["reglas"]
    ids = [x["id"] for x in indice["reglas"]]
    assert (
        ids == sorted(ids)
        and "a__r.uno.11111111.01.largo" in ids
        and "d__r.cuatro.44444444.01.corto" in ids
    )
    assert not any(i.startswith(("e__", "f__", "g__")) for i in ids)
    regla = next(x for x in indice["reglas"] if x["id"] == "a__r.uno.11111111.01.largo")
    assert list(regla) == [
        "id",
        "ficha_id",
        "lado",
        "grafo",
        "hash",
        "temporalidades",
        "fecha_publicacion",
    ]
    assert regla["grafo"] == "docs/banco/grafos/a__r.uno.11111111.01.largo.json"
    assert regla["temporalidades"] == ["M5", "M15"] and regla["fecha_publicacion"].startswith(
        "2025-03-04"
    )
    assert (salida / "grafos" / "a__r.uno.11111111.01.largo.json").is_file()
    # recuento
    assert (
        r["ficheros"]["leidos"] == 2
        and r["ficheros"]["sin_regla"] == 1
        and r["ficheros"]["con_fallo"] == 1
    )
    assert r["ficheros"]["sin_regla_por_motivo"] == {"libreria": 1}
    assert r["fichas"]["total"] == 7
    assert r["montables"] == {
        "fichas": 4,
        "reglas": 5,
        "por_lado": {"largo": 4, "corto": 1},
        "por_temporalidad": {"M5+M15": 4, "M15": 1},
    }
    assert r["no_montables_por_causa"]["ambiguedad"]["fichas"] == 1
    assert r["no_montables_por_causa"]["pieza_falta"]["fichas"] == 1
    assert r["en_duda"] == {"fichas": 1, "ids": ["g__r.siete.77777777.01"]}
    assert r["piezas_que_faltan"] == {"indicador:TSI_CD": {"lados": 1, "fichas": 1}}
    # a y b tienen el mismo grafo; c, la misma lógica con otra temporalidad
    assert [g["reglas"] for g in r["grafos_identicos_entre_fichas"]] == [
        ["a__r.uno.11111111.01.largo", "b__r.dos.22222222.01.largo"]
    ]
    assert len(r["misma_logica_con_otra_temporalidad"]) == 1
    md = (salida / "recuento.md").read_text(encoding="utf-8")
    assert "## Piezas que faltan" in md and "indicador:TSI_CD" in md and "Grafos idénticos" in md


def test_se_puede_repetir_y_limpia_lo_que_ya_no_existe(tmp_path: Path) -> None:
    fichas, salida = banco(tmp_path)
    generar(fichas, salida)
    antes = {
        p.name: p.read_bytes() for p in salida.rglob("*") if p.is_file() and "fichas" not in p.parts
    }
    generar(fichas, salida)
    despues = {
        p.name: p.read_bytes() for p in salida.rglob("*") if p.is_file() and "fichas" not in p.parts
    }
    assert antes == despues  # mismo resultado, byte a byte
    # una ficha pasa a no montarse (cambia una decisión): su grafo desaparece
    (fichas / "b__r.dos.22222222.01.json").unlink()
    r = generar(fichas, salida)
    assert not (salida / "grafos" / "b__r.dos.22222222.01.largo.json").exists()
    assert r["grafos_identicos_entre_fichas"] == []
    # las fichas no se tocan
    assert (fichas / "a__r.uno.11111111.01.json").is_file()


def test_main_y_motivos(tmp_path: Path, capsys: Any) -> None:
    fichas, salida = banco(tmp_path)
    assert (
        main(
            [
                "--fichas",
                str(fichas),
                "--salida",
                str(salida),
                "--candidatos",
                str(tmp_path / "no.json"),
            ]
        )
        == 0
    )
    assert "7 fichas, 4 montables, 5 reglas" in capsys.readouterr().out
    assert categoria_motivo("Solo gestión de riesgo") == "gestion"
    assert categoria_motivo("") == "otro"
