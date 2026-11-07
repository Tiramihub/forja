"""Resultados ligados, resumen de proyectos y proyecto en ZIP (core/proyectos/paquete.py)."""

import io
import json
import zipfile
from pathlib import Path

import pytest

from core.graph.hash import hash_completo, hash_logica
from core.graph.migrar import cargar, cargar_fichero
from core.proyectos import ErrorProyectos, Proyectos
from core.proyectos.paquete import (
    exportar,
    importar,
    indice_resultados,
    resumen,
    tipo_resultado,
)

ESTRATEGIAS = Path("tests/paridad/estrategias")


def grafo(nombre: str = "01_cruce_ema") -> object:
    return cargar_fichero(ESTRATEGIAS / f"{nombre}.json")


def con_param(g: object, nodo: str, param: str, valor: float) -> object:
    d = g.model_dump(mode="json")  # type: ignore[attr-defined]
    for n in d["nodos"]:
        if n["id"] == nodo:
            n["params"][param]["valor"] = valor
    return cargar(d)


def resultado(
    raiz: Path, carpeta: str, g: object, creado: str, veredicto: str | None = None
) -> None:
    """Un backtest de `g`, o con `veredicto` una validación de `g`. Como la de verdad, la
    validación guarda en el manifiesto la combinación elegida (otros parámetros) y el hash de
    la estrategia lanzada en `informe.json`."""
    d = raiz / carpeta
    d.mkdir(parents=True)
    en_manifiesto = con_param(g, "rapida", "periodo", 77) if veredicto else g
    (d / "manifest.json").write_text(
        json.dumps(
            {
                "creado": creado,
                "comando": "forja validar x.json",
                "estrategia": {
                    "hash_completo": hash_completo(en_manifiesto),  # type: ignore[arg-type]
                    "hash_logica": hash_logica(en_manifiesto),  # type: ignore[arg-type]
                    "ruta": "x.json",
                },
                "dataset": {"simbolo": "XAUUSD", "timeframe": "H1"},
            }
        ),
        encoding="utf-8",
    )
    if veredicto:
        informe = {
            "veredicto": veredicto,
            "simbolo": "XAUUSD",
            "estrategia": {"hash_logica": hash_logica(g)},  # type: ignore[arg-type]
        }
        (d / "informe.json").write_text(json.dumps(informe), encoding="utf-8")
    (d / "metricas.json").write_text("{}", encoding="utf-8")


@pytest.fixture
def pr(tmp_path: Path) -> Proyectos:
    with Proyectos(tmp_path / "proyectos.sqlite") as p:
        yield p


def test_tipo_por_prefijo() -> None:
    assert tipo_resultado("opt-1") == "optimizacion"
    assert tipo_resultado("validacion-1") == "validacion"
    assert tipo_resultado("2f4aa88c40c1b093") == "backtest"


def test_indice_salta_manifiestos_rotos(tmp_path: Path) -> None:
    res = tmp_path / "resultados"
    resultado(res, "a", grafo(), "2026-11-01T00:00:00Z")
    (res / "roto").mkdir()
    (res / "roto" / "manifest.json").write_text("{", encoding="utf-8")
    assert [e.carpeta for e in indice_resultados(res)] == ["a"]
    assert indice_resultados(tmp_path / "no-existe") == []


def test_resumen_liga_por_hash_y_da_la_ultima_actividad(pr: Proyectos, tmp_path: Path) -> None:
    res = tmp_path / "resultados"
    p = pr.crear_proyecto("Oro")
    e = pr.crear_estrategia(p.id, "Cruce")
    otra = pr.crear_estrategia(p.id, "Vacía")
    g1, g2 = grafo(), con_param(grafo(), "rapida", "periodo", 30)
    pr.guardar(e.id, g1, "uno", creada="2026-11-01T00:00:00+00:00")
    pr.guardar(e.id, g2, "dos", creada="2026-11-02T00:00:00+00:00")
    resultado(res, "2f4aa88c40c1b093", g1, "2026-11-03T00:00:00Z")
    resultado(res, "validacion-aa", g2, "2026-11-04T00:00:00Z", veredicto="rechazado")
    resultado(res, "validacion-bb", grafo("03_rsi_media"), "2026-11-05T00:00:00Z", "frágil")
    vistos: list[str] = []

    def pruebas(g: object) -> int:
        vistos.append(hash_completo(g))  # type: ignore[arg-type]
        return 7

    [r] = resumen(pr, indice_resultados(res), res, pruebas)
    assert r["nombre"] == "Oro"
    cruce, vacia = r["estrategias"]
    assert cruce["versiones"] == 2 and cruce["resultados"] == 2
    assert cruce["ultima_version"]["numero"] == 2
    assert cruce["pruebas"] == 7 and vistos == [hash_completo(g2)]  # type: ignore[arg-type]
    assert cruce["validacion"]["carpeta"] == "validacion-aa"
    assert cruce["validacion"]["veredicto"] == "rechazado"
    assert cruce["ultimo_resultado"]["tipo"] == "validacion"
    # La estrategia se crea hoy: su alta cuenta como actividad, y aquí es lo último.
    assert cruce["ultima_actividad"] == max(e.creada.replace("+00:00", "Z"), "2026-11-04T00:00:00Z")
    assert vacia["id"] == otra.id and vacia["versiones"] == 0 and vacia["pruebas"] is None
    assert vacia["validacion"] is None and vacia["ultima_actividad"] == otra.creada.replace(
        "+00:00", "Z"
    )


def test_exportar_e_importar_conserva_versiones_y_hashes(pr: Proyectos, tmp_path: Path) -> None:
    res = tmp_path / "resultados"
    p = pr.crear_proyecto("Oro")
    e = pr.crear_estrategia(p.id, "Cruce EMA")
    g1, g2 = grafo(), con_param(grafo(), "rapida", "periodo", 30)
    pr.guardar(e.id, g1, "uno", creada="2026-11-01T00:00:00+00:00")
    pr.guardar(e.id, g2, "dos")
    resultado(res, "validacion-aa", g2, "2026-11-04T00:00:00Z", veredicto="rechazado")
    resultado(res, "ajeno", grafo("03_rsi_media"), "2026-11-04T00:00:00Z")

    datos = exportar(pr, p.id, res, pruebas=lambda g: 3)
    with zipfile.ZipFile(io.BytesIO(datos)) as z:
        nombres = set(z.namelist())
        meta = json.loads(z.read("proyecto.json"))
    assert "manifiestos/validacion-aa.json" in nombres
    assert "manifiestos/ajeno.json" not in nombres  # no es de este proyecto
    assert not any(n.startswith("resultados/") for n in nombres)
    assert meta["estrategias"][0]["pruebas_en_origen"] == 3
    assert "no viajan" in meta["aviso"]

    with pytest.raises(ErrorProyectos, match="ya existe"):
        importar(pr, datos, res)
    imp = importar(pr, datos, res, nombre="Oro (copia)")
    assert (imp.estrategias, imp.versiones) == (1, 2)
    assert imp.pruebas_en_origen == {"Cruce EMA": 3}
    [nueva] = pr.estrategias(imp.proyecto.id)
    vs = pr.versiones(nueva.id)
    assert [v.hash for v in vs] == [hash_completo(g1), hash_completo(g2)]  # type: ignore[arg-type]
    assert vs[0].creada == "2026-11-01T00:00:00+00:00" and vs[0].comentario == "uno"


def test_importar_con_resultados_no_pisa_los_que_ya_hay(pr: Proyectos, tmp_path: Path) -> None:
    res, otro = tmp_path / "resultados", tmp_path / "otro" / "resultados"
    p = pr.crear_proyecto("Oro")
    e = pr.crear_estrategia(p.id, "A")
    g = grafo()
    pr.guardar(e.id, g, "uno")
    resultado(res, "validacion-aa", g, "2026-11-04T00:00:00Z", veredicto="rechazado")
    datos = exportar(pr, p.id, res, con_resultados=True)
    with zipfile.ZipFile(io.BytesIO(datos)) as z:
        assert "resultados/validacion-aa/informe.json" in z.namelist()

    with Proyectos(tmp_path / "otro" / "proyectos.sqlite") as pr2:
        imp = importar(pr2, datos, otro)
        assert imp.resultados_copiados == ["validacion-aa"]
        assert (otro / "validacion-aa" / "importado.json").is_file()  # marcado como importado
        assert json.loads((otro / "validacion-aa" / "informe.json").read_text())["veredicto"]
        imp2 = importar(pr2, datos, otro, nombre="Otra vez")
        assert imp2.resultados_existentes == ["validacion-aa"]
        assert not list(otro.glob(".tmp-*"))


def _zip(ficheros: dict[str, str | bytes]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for n, d in ficheros.items():
            z.writestr(n, d)
    return buf.getvalue()


def test_importar_rechaza_zip_danado_sin_escribir_nada(pr: Proyectos, tmp_path: Path) -> None:
    res = tmp_path / "resultados"
    p = pr.crear_proyecto("Oro")
    e = pr.crear_estrategia(p.id, "A")
    pr.guardar(e.id, grafo(), "uno")
    pr.guardar(e.id, con_param(grafo(), "rapida", "periodo", 30), "dos")
    bueno = exportar(pr, p.id, res)
    with zipfile.ZipFile(io.BytesIO(bueno)) as z:
        ficheros = {n: z.read(n) for n in z.namelist()}
    # La versión 2 cambiada: no cuadra con su hash, y la 1 tampoco se guarda.
    v2 = next(n for n in ficheros if n.endswith("/v2.json"))
    otro = json.loads(ficheros[v2])
    otro["nombre"] = "tocado"
    ficheros[v2] = json.dumps(otro).encode()
    with pytest.raises(ErrorProyectos, match="hash"):
        importar(pr, _zip(ficheros), res, nombre="Dañado")
    assert [x.nombre for x in pr.proyectos()] == ["Oro"]

    with pytest.raises(ErrorProyectos, match="no es un ZIP"):
        importar(pr, b"hola", res)
    with pytest.raises(ErrorProyectos, match=r"proyecto\.json"):
        importar(pr, _zip({"a.json": "{}"}), res)
    with pytest.raises(ErrorProyectos, match="formato"):
        importar(pr, _zip({"proyecto.json": json.dumps({"formato": 99})}), res)


@pytest.mark.parametrize("ruta", ["../fuera.json", "resultados/../../x", "/abs.json", "a\\..\\b"])
def test_importar_rechaza_rutas_que_salen(pr: Proyectos, tmp_path: Path, ruta: str) -> None:
    datos = _zip({"proyecto.json": json.dumps({"formato": 1}), ruta: "x"})
    with pytest.raises(ErrorProyectos, match="ruta no admitida"):
        importar(pr, datos, tmp_path / "resultados")
    assert not (tmp_path / "fuera.json").exists()


def test_versiones_con_logica(pr: Proyectos) -> None:
    p = pr.crear_proyecto("Oro")
    a, b = pr.crear_estrategia(p.id, "A"), pr.crear_estrategia(p.id, "B")
    g = grafo()
    pr.guardar(a.id, g, "uno")
    pr.guardar(b.id, g, "el mismo grafo")
    # Solo cambia una posición: otra versión, la misma lógica.
    d = g.model_dump(mode="json")  # type: ignore[attr-defined]
    d["nodos"][0]["posicion"] = [5.0, 5.0]
    pr.guardar(a.id, cargar(d), "movido")
    pr.guardar(a.id, con_param(g, "rapida", "periodo", 30), "otra lógica")
    pares = pr.versiones_con_logica(hash_logica(g))  # type: ignore[arg-type]
    assert [(e.nombre, v.numero) for e, v in pares] == [("A", 1), ("A", 2), ("B", 1)]
    assert pr.versiones_con_logica("0" * 64) == []


def test_una_validacion_se_liga_por_la_estrategia_lanzada(tmp_path: Path) -> None:
    """Su manifiesto lleva la combinación elegida, que no es ninguna versión guardada."""
    from core.proyectos.paquete import hash_origen

    res = tmp_path / "resultados"
    g = grafo()
    resultado(res, "validacion-aa", g, "2026-11-04T00:00:00Z", veredicto="rechazado")
    m = json.loads((res / "validacion-aa" / "manifest.json").read_text())
    assert m["estrategia"]["hash_logica"] != hash_logica(g)  # type: ignore[arg-type]
    assert hash_origen(res / "validacion-aa", m) == hash_logica(g)  # type: ignore[arg-type]
    [e] = indice_resultados(res)
    assert e.hash_logica == hash_logica(g)  # type: ignore[arg-type]
