"""La campaña binaria sobre grafos del banco (plan de la fase 15, §5 y §7.5 a §7.9, ADR-0061).

Todo con datos y grafos sintéticos, en un almacén y un registro temporales: ningún holdout, ninguna
fuente real. Dos activos de 700 días en M15: EURUSD con una reversión plantada tras tres barras
seguidas (la regla «tras 3 barras al alza, corto» tiene ventaja) y GBPUSD sin nada."""

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from cli.main import main
from core.banco import campana as bc
from core.binarias import validez
from core.campana import medir as cm
from core.campana.patrones import grafo, patrones
from core.data.almacen import Almacen
from core.data.ficha import fichas_ejemplo
from core.engine.mercado import construir
from core.flujos import banco_campana as fb
from core.graph.hash import hash_logica
from core.trials.registro import Registro
from core.validate.sinteticas import serie_sintetica
from tests.unit.test_campana import con_reversion_tras_racha

REGLAS = {  # id: (patrón, lado, publicación)
    "r.sube3.corto": ("rachas:tras 3 barras al alza", "corto", "2015-06-01T00:00:00+00:00"),
    "r.baja3.largo": ("rachas:tras 3 barras a la baja", "largo", "2016-08-01T00:00:00+00:00"),
    "r.sube3.largo": ("rachas:tras 3 barras al alza", "largo", "2015-06-01T00:00:00+00:00"),
    "r.hora10.largo": ("hora:10:00", "largo", "2015-06-01T00:00:00+00:00"),
}


def _serie(semilla: int) -> Any:
    return serie_sintetica(dias=700, semilla=semilla, tf="M15", precio0=1.1, spread=0.00015)


def _escribir_indice(raiz: Path, reglas: dict[str, tuple[str, str, str]]) -> Path:
    (raiz / "grafos").mkdir(parents=True, exist_ok=True)
    filas = []
    for rid, (clave, lado, fecha) in reglas.items():
        p = next(x for x in patrones("M15") if x.clave == clave)
        g = grafo(p, lado, "M15")
        ruta = raiz / "grafos" / f"{rid}.json"
        ruta.write_text(g.model_dump_json(exclude_none=True), encoding="utf-8")
        filas.append(
            {
                "id": rid,
                "ficha_id": rid.rsplit(".", 1)[0],
                "lado": lado,
                "grafo": f"grafos/{rid}.json",
                "hash": hash_logica(g),
                "temporalidades": ["M15"],
                "fecha_publicacion": fecha,
            }
        )
    ruta_indice = raiz / "grafos" / "_indice.json"
    ruta_indice.write_text(json.dumps({"reglas": filas}), encoding="utf-8")
    return ruta_indice


@pytest.fixture(scope="module")
def entorno(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Any]:
    raiz = tmp_path_factory.mktemp("banco")
    a = Almacen(raiz / "almacen")
    a.escribir(
        {("EURUSD", "M15"): con_reversion_tras_racha(_serie(1), 3, 0.0004)}, fuente="dukascopy"
    )
    a.escribir({("GBPUSD", "M15"): _serie(2)}, fuente="dukascopy")
    indice = _escribir_indice(raiz, REGLAS)
    return {"raiz": raiz, "almacen": a, "indice": indice}


@pytest.fixture(scope="module")
def corrida(entorno: dict[str, Any]) -> dict[str, Any]:
    """La matriz y la campaña enteras, una vez (los tests miran lo que dejan)."""
    a, raiz = entorno["almacen"], entorno["raiz"]
    with Registro(a.raiz / "forja.sqlite") as reg:
        mz = fb.matriz(almacen=a, registro=reg, indice=entorno["indice"], raiz=raiz,
                       salida=raiz / "matriz.json", activos=["EURUSD", "GBPUSD"])  # fmt: skip
        n_matriz = _n(reg)
        r = fb.campana(almacen=a, registro=reg, indice=entorno["indice"], raiz=raiz,
                       matriz_ruta=raiz / "matriz.json", activos=["EURUSD", "GBPUSD"])  # fmt: skip
        filas = reg._con.execute(
            "SELECT id, tramo, hash_logica, simbolo, timeframe, params_json AS params,"
            " cuenta_seleccion FROM prueba"
            " ORDER BY id"
        ).fetchall()
        aperturas = reg._con.execute("SELECT COUNT(*) FROM apertura_holdout").fetchone()[0]
    return {"matriz": mz, "n_matriz": n_matriz, "r": r, "filas": filas, "aperturas": aperturas}


def _n(reg: Registro) -> int:
    return int(reg._con.execute("SELECT COUNT(*) FROM prueba").fetchone()[0])


# --- El índice ----------------------------------------------------------------------------------


def test_el_indice_se_lee_y_se_valida(entorno: dict[str, Any], tmp_path: Path) -> None:
    reglas = bc.cargar_indice(entorno["indice"], entorno["raiz"])
    assert [r.id for r in reglas] == sorted(REGLAS)
    r = next(x for x in reglas if x.id == "r.sube3.corto")
    assert (r.lado, r.direccion, r.temporalidades) == ("corto", -1, ("M15",))
    assert r.publicacion_ns == int(datetime(2015, 6, 1, tzinfo=UTC).timestamp() * 1e9)
    datos = json.loads(entorno["indice"].read_text(encoding="utf-8"))

    def con(**cambios: Any) -> Path:
        d = json.loads(json.dumps(datos))
        d["reglas"][0].update(cambios)
        ruta = tmp_path / "malo.json"
        ruta.write_text(json.dumps(d), encoding="utf-8")
        return ruta

    for cambios in (
        {"lado": "ambos"},
        {"temporalidades": ["M7"]},
        {"temporalidades": []},
        {"fecha_publicacion": "ayer"},
        {"fecha_publicacion": None},
        {"hash": "0" * 64},  # no es el hash del grafo
        {"grafo": "grafos/no_existe.json"},
    ):
        with pytest.raises(bc.ErrorBanco):
            bc.cargar_indice(con(**cambios), entorno["raiz"])
    d = json.loads(json.dumps(datos))
    d["reglas"].append(d["reglas"][0])
    ruta = tmp_path / "doble.json"
    ruta.write_text(json.dumps(d), encoding="utf-8")
    with pytest.raises(bc.ErrorBanco, match="repetid"):
        bc.cargar_indice(ruta, entorno["raiz"])


def test_la_orden_del_grafo_tiene_que_ser_del_lado_del_indice(
    entorno: dict[str, Any], tmp_path: Path
) -> None:
    datos = json.loads(entorno["indice"].read_text(encoding="utf-8"))
    datos["reglas"][0]["lado"] = "largo" if datos["reglas"][0]["lado"] == "corto" else "corto"
    ruta = tmp_path / "lado.json"
    ruta.write_text(json.dumps(datos), encoding="utf-8")
    reglas = bc.cargar_indice(ruta, entorno["raiz"])
    m = _mercado(entorno["almacen"], "EURUSD")
    cambiada = next(r for r in reglas if r.id == datos["reglas"][0]["id"])
    with pytest.raises(bc.ErrorBanco, match="lado"):
        bc.SenalesDeGrafos(reglas, entorno["raiz"]).senal(cambiada, m)


def _mercado(a: Almacen, simbolo: str) -> Any:
    ds = a.listar()[0].dataset_id if simbolo == "EURUSD" else a.listar()[-1].dataset_id
    ds = next(d.dataset_id for d in a.listar() if simbolo in d.simbolos)
    return construir(a.leer(ds, simbolo, "M15"), "M15", "M15", fichas_ejemplo()[simbolo])


# --- La matriz ----------------------------------------------------------------------------------


def test_la_matriz_cuenta_solo_con_las_senales(
    entorno: dict[str, Any], corrida: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    mz = corrida["matriz"]
    assert mz["contrato"] == "4" and mz["minimo"] == 1500
    assert len(mz["filas"]) == len(REGLAS) * 2 * 3  # reglas × activos × una TF × tres vencimientos
    assert mz["pruebas"] == sum(f["mide"] for f in mz["filas"]) > 0
    # Cada recuento es el de las señales: encendidos, sin solapes, válidos, en el descubrimiento.
    reglas = bc.cargar_indice(entorno["indice"], entorno["raiz"])
    fuente = bc.SenalesDeGrafos(reglas, entorno["raiz"])
    m = bc.construir_mercados(
        entorno["almacen"], "EURUSD", ["M15"], mz["datasets"]["EURUSD"], mz["cortes"]["EURUSD"]
    )["M15"]
    t = cm.tramos(m, cm.REPARTO)
    from core.binarias import contratos, tramo_de_contratos

    for f in mz["filas"]:
        if f["simbolo"] != "EURUSD":
            continue
        r = next(x for x in reglas if x.id == f["regla"])
        v = f["vencimiento"]
        valido, _, _ = validez(m, v, sin_anomalas=True, sin_huecos=True)
        esperado = int(
            contratos(fuente.senal(r, m), valido & tramo_de_contratos(m, t.descubrimiento,
                      t.frontera_ns, True, v), v).sum()
        )  # fmt: skip
        assert f["contratos"] == esperado, f
        assert f["mide"] == (esperado >= 1500)
        assert (f["motivo"] is None) == f["mide"]
        assert f["motivo"] is None or "1500" in f["motivo"]
    hora = [f for f in mz["filas"] if f["regla"] == "r.hora10.largo"]
    assert hora and not any(f["mide"] for f in hora)  # una al día: no llega a 1500


def test_la_matriz_no_mide_ni_registra_nada(corrida: dict[str, Any]) -> None:
    assert corrida["n_matriz"] == 0  # tras la matriz, ninguna prueba en el registro


def test_la_matriz_no_calcula_resultados(
    entorno: dict[str, Any], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import core.binarias as b

    def prohibido(*a: Any, **k: Any) -> None:
        raise AssertionError("la matriz no puede calcular resultados")

    monkeypatch.setattr(b, "resultados", prohibido)
    monkeypatch.setattr(b, "resultados_de", prohibido)
    monkeypatch.setattr(bc, "resultados_de", prohibido)
    monkeypatch.setattr(bc.Activo, "resultados", prohibido)
    a = entorno["almacen"]
    with Registro(a.raiz / "forja.sqlite") as reg:
        mz = fb.matriz(almacen=a, registro=reg, indice=entorno["indice"], raiz=entorno["raiz"],
                       salida=tmp_path / "m.json", activos=["GBPUSD"])  # fmt: skip
    assert mz["filas"]


def test_la_matriz_es_determinista_y_reanudable(
    entorno: dict[str, Any], corrida: dict[str, Any], tmp_path: Path
) -> None:
    a = entorno["almacen"]
    with Registro(a.raiz / "forja.sqlite") as reg:
        otra = fb.matriz(almacen=a, registro=reg, indice=entorno["indice"], raiz=entorno["raiz"],
                         salida=tmp_path / "otra.json", activos=["EURUSD", "GBPUSD"])  # fmt: skip
    assert otra == corrida["matriz"]
    assert json.loads((tmp_path / "otra.json").read_text(encoding="utf-8")) == otra


def test_sin_matriz_o_con_otra_no_se_mide(entorno: dict[str, Any], tmp_path: Path) -> None:
    a = entorno["almacen"]
    with Registro(a.raiz / "forja.sqlite") as reg:
        with pytest.raises(bc.ErrorBanco, match="matriz"):
            fb.campana(almacen=a, registro=reg, indice=entorno["indice"], raiz=entorno["raiz"],
                       matriz_ruta=tmp_path / "no_hay.json", activos=["EURUSD"])  # fmt: skip
        # Una matriz de otros activos no es la de esta campaña: otra huella.
        fb.matriz(almacen=a, registro=reg, indice=entorno["indice"], raiz=entorno["raiz"],
                  salida=tmp_path / "solo_gbp.json", activos=["GBPUSD"])  # fmt: skip
        with pytest.raises(bc.ErrorBanco, match="huella"):
            fb.campana(almacen=a, registro=reg, indice=entorno["indice"], raiz=entorno["raiz"],
                       matriz_ruta=tmp_path / "solo_gbp.json",
                       activos=["EURUSD", "GBPUSD"])  # fmt: skip
        assert _n(reg) == corrida_n_previo(entorno)


def corrida_n_previo(entorno: dict[str, Any]) -> int:
    with Registro(entorno["almacen"].raiz / "forja.sqlite") as reg:
        return _n(reg)


# --- El descubrimiento y la confirmación --------------------------------------------------------


def _hip(r: Any, rid: str, simbolo: str = "EURUSD", v: int | None = None) -> list[dict[str, Any]]:
    return [
        h
        for h in r.datos["hipotesis"]
        if h["regla"] == rid and h["simbolo"] == simbolo and (v is None or h["vencimiento"] == v)
    ]


def test_la_campana_encuentra_lo_plantado_y_no_lo_que_no_hay(corrida: dict[str, Any]) -> None:
    r = corrida["r"]
    e = r.datos["embudo"]
    assert e["pruebas"] == corrida["matriz"]["pruebas"]
    assert e["hipotesis"] >= 1 and e["confirmadas"] >= 1
    buenas = _hip(r, "r.sube3.corto")
    assert buenas and all(h["estado"] == "confirmada" for h in buenas if h["vencimiento"] == 1)
    assert not [h for h in r.datos["hipotesis"] if h["simbolo"] == "GBPUSD"]
    assert not [h for h in r.datos["hipotesis"] if h["regla"] == "r.sube3.largo"]  # el lado malo
    assert e["candidatas"] >= 1
    assert len(r.datos["candidatas"]) == e["candidatas"]


def test_la_confirmacion_usa_el_contrato_4_y_un_solo_lado(corrida: dict[str, Any]) -> None:
    h = _hip(corrida["r"], "r.sube3.corto", v=1)[0]
    assert h["direccion"] == -1 and h["contrato"] == "4"
    assert h["descubrimiento"]["contrato"] == "4" and h["confirmacion"]["contrato"] == "4"
    # La base de lo exigido es por hora: no es la tasa de entrar en cualquier barra.
    assert h["confirmacion"]["exigido"] >= 1 / 1.8 - 1e-12


def test_la_fecha_de_publicacion_marca_la_confirmacion_contaminada(
    corrida: dict[str, Any],
) -> None:
    r = corrida["r"]
    tardias = _hip(r, "r.baja3.largo")  # publicada en 2016-08, tras el inicio de la confirmación
    assert tardias
    for h in tardias:
        assert h["contaminada"] and h["estado"] in ("contaminada", "solo_seguimiento")
        assert h["posterior"] is not None and h["posterior"]["n"] > 0
    # Su confirmación no cuenta: ni confirmada ni candidata por ella.
    assert not any(h["estado"] == "confirmada" for h in tardias)
    pronto = _hip(r, "r.sube3.corto", v=1)[0]
    assert not pronto["contaminada"] and pronto["posterior"] is None
    e = r.datos["embudo"]
    assert e["contaminadas"] == sum(h["contaminada"] for h in r.datos["hipotesis"]) >= 1


def test_candidata_contaminada_con_las_tres_condiciones() -> None:
    from core.banco.campana import MIN_POSTERIOR, es_candidata

    assert MIN_POSTERIOR == 300
    post = {"n": 300, "acierto": 0.62, "exigido": 0.6, "p": 0.001}
    conf = {"acierto": 0.61, "exigido": 0.6}
    u = 0.05 / 4
    assert es_candidata(True, post, False, conf, u)
    assert not es_candidata(True, {**post, "n": 299}, False, conf, u)  # (a) tramo corto
    assert not es_candidata(True, {**post, "p": 0.0125}, False, conf, u)  # (b) justo en el umbral
    assert not es_candidata(True, {**post, "p": 0.2}, False, conf, u)  # acierto > exigido sin p
    assert not es_candidata(True, post, False, {**conf, "acierto": 0.6}, u)  # (c) la contradice
    assert not es_candidata(True, post, False, None, u)
    assert not es_candidata(True, None, False, conf, u) and not es_candidata(
        True, post, False, conf, None
    )
    assert es_candidata(False, None, confirmada=True)  # sin contaminar: la confirmación manda
    assert not es_candidata(False, post, confirmada=False)


def _h(
    regla: str, p_conf: float, contaminada: bool, post_p: float | None = None
) -> tuple[dict, dict]:
    hip = {"regla": regla, "simbolo": "EURUSD", "tf": "M15", "vencimiento": 1,
           "medida": {"n": 2000}}  # fmt: skip
    post = None
    if contaminada:
        post = {"n": 400 if post_p is not None else 10, "acierto": 0.62, "exigido": 0.58,
                "p": post_p}  # fmt: skip
    conf = {"regla": regla, "simbolo": "EURUSD", "tf": "M15", "vencimiento": 1,
            "confirmacion": {"p": p_conf, "acierto": 0.6, "exigido": 0.57},
            "contaminada": contaminada, "frontera": "2016-01-01T00:00:00Z",
            "posterior": post}  # fmt: skip
    return hip, conf


def test_la_correccion_de_la_confirmacion_es_solo_entre_las_limpias() -> None:
    from core.banco.campana import Regla, resolver

    pares = [_h("a", 0.02, False), _h("b", 0.03, False)]
    # Cuatro contaminadas con p muy pequeñas que, si entraran, aflojarían el umbral de las limpias.
    pares += [_h(f"c{i}", 1e-9, True, post_p=1e-6) for i in range(4)]
    reglas = {
        h["regla"]: Regla(
            h["regla"], h["regla"], "largo", None, "0" * 64, ("M15",), "2020-01-01T00:00:00Z", 0
        )
        for h, _ in pares
    }
    out = resolver([h for h, _ in pares], [c for _, c in pares], reglas)
    por = {o["regla"]: o for o in out}
    # BH entre solo a y b: q(b) = 0,03 · 2 / 2 y q(a) = mín(0,02 · 2 / 1, q(b)) (con las otras
    # saldrían q mucho menores).
    assert por["a"]["confirmacion"]["q"] == pytest.approx(0.03)
    assert por["b"]["confirmacion"]["q"] == pytest.approx(0.03)
    assert por["a"]["estado"] == por["b"]["estado"] == "confirmada"
    for i in range(4):
        c = por[f"c{i}"]
        assert c["confirmacion"]["q"] is None and c["estado"] == "contaminada" and c["candidata"]
        assert c["candidatura"]["m"] == 4 and c["candidatura"]["umbral"] == pytest.approx(0.0125)
        assert c["candidatura"]["posterior_p"] == 1e-6


def test_bonferroni_de_las_contaminadas_con_tramo_posterior_medible() -> None:
    from core.banco.campana import Regla, resolver

    # m = 2 (solo dos tienen tramo posterior medible): umbral 0,025; p = 0,03 no pasa, 0,01 sí.
    pares = [_h("x", 0.5, True, 0.01), _h("y", 0.5, True, 0.03), _h("z", 0.5, True, None)]
    reglas = {h["regla"]: Regla(h["regla"], h["regla"], "largo", None, "0" * 64, ("M15",),
                                "2020-01-01T00:00:00Z", 0) for h, _ in pares}  # fmt: skip
    por = {o["regla"]: o for o in resolver([h for h, _ in pares], [c for _, c in pares], reglas)}
    assert por["x"]["estado"] == "contaminada" and por["x"]["candidatura"]["m"] == 2
    assert por["y"]["estado"] == "solo_seguimiento" and por["z"]["estado"] == "solo_seguimiento"
    assert por["z"]["candidatura"]["tramo_medible"] is False
    assert por["y"]["candidatura"]["umbral"] == pytest.approx(0.025)


def test_la_publicacion_posterior_al_corte_no_tiene_tramo_posterior(
    entorno: dict[str, Any], tmp_path: Path
) -> None:
    reglas = {"r.tarde.corto": ("rachas:tras 3 barras al alza", "corto", "2030-01-01T00:00:00Z")}
    indice = _escribir_indice(tmp_path, reglas)
    a = entorno["almacen"]
    with Registro(tmp_path / "forja.sqlite") as reg:
        # El mismo corte que el de los demás: se copia del registro de la corrida.
        with Registro(a.raiz / "forja.sqlite") as origen:
            for s in ("EURUSD", "GBPUSD"):
                reg.fijar_corte(s, "M15", datetime.fromisoformat(origen.corte(s)))
        fb.matriz(almacen=a, registro=reg, indice=indice, raiz=tmp_path,
                  salida=tmp_path / "m.json", activos=["EURUSD"])  # fmt: skip
        r = fb.campana(almacen=a, registro=reg, indice=indice, raiz=tmp_path,
                       matriz_ruta=tmp_path / "m.json", activos=["EURUSD"])  # fmt: skip
    hs = r.datos["hipotesis"]
    assert hs and all(h["estado"] == "solo_seguimiento" and h["posterior"]["n"] == 0 for h in hs)
    assert r.datos["embudo"]["candidatas"] == 0


# --- El registro --------------------------------------------------------------------------------


def test_todo_va_al_registro_con_su_identidad(
    entorno: dict[str, Any], corrida: dict[str, Any]
) -> None:
    filas = corrida["filas"]
    hashes = {json.loads(entorno["indice"].read_text(encoding="utf-8"))["reglas"][i]["hash"]
              for i in range(len(REGLAS))}  # fmt: skip
    assert {f["hash_logica"] for f in filas} <= hashes
    por_tramo: dict[str, int] = {}
    for f in filas:
        por_tramo[f["tramo"]] = por_tramo.get(f["tramo"], 0) + 1
        p = json.loads(f["params"])
        assert p["binaria.contrato"] == "4" and p["binaria.vencimiento"] in (1, 3, 5)
        assert p["direccion"] in (1, -1) and p["binaria.regla"]
        assert f["timeframe"] == "M15" and f["simbolo"] in ("EURUSD", "GBPUSD")
    assert por_tramo["is"] == corrida["matriz"]["pruebas"]  # una por fila medida de la matriz
    assert por_tramo["oos"] >= corrida["r"].datos["embudo"]["hipotesis"]
    assert "holdout" not in por_tramo and corrida["aperturas"] == 0  # el holdout, intacto
    # La confirmación no cuenta como selección; el descubrimiento sí.
    assert all(f["cuenta_seleccion"] == (f["tramo"] == "is") for f in filas)


def test_las_hipotesis_se_registran_antes_de_mirar_la_confirmacion(
    entorno: dict[str, Any], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    a = entorno["almacen"]
    visto: dict[str, Any] = {}
    original = bc.confirmar_activo

    def espia(*args: Any, **kw: Any) -> Any:
        with Registro(tmp_path / "forja.sqlite") as reg:
            visto["oos"] = reg._con.execute(
                "SELECT COUNT(*) FROM prueba WHERE tramo = 'oos'"
            ).fetchone()[0]
            visto["is"] = reg._con.execute(
                "SELECT COUNT(*) FROM prueba WHERE tramo = 'is'"
            ).fetchone()[0]
        visto["hipotesis_json"] = list(
            (tmp_path / "almacen" / "resultados").glob("*/hipotesis.json")
        )
        return original(*args, **kw)

    monkeypatch.setattr(bc, "confirmar_activo", espia)
    a2 = Almacen(tmp_path / "almacen")
    for d in a.listar():
        a2.escribir({(s, "M15"): a.leer(d.dataset_id, s, "M15") for s in d.simbolos},
                    fuente="dukascopy")  # fmt: skip
    with Registro(tmp_path / "forja.sqlite") as reg:
        with Registro(a.raiz / "forja.sqlite") as origen:
            reg.fijar_corte("EURUSD", "M15", datetime.fromisoformat(origen.corte("EURUSD")))
        fb.matriz(almacen=a2, registro=reg, indice=entorno["indice"], raiz=entorno["raiz"],
                  salida=tmp_path / "m.json", activos=["EURUSD"])  # fmt: skip
        r = fb.campana(almacen=a2, registro=reg, indice=entorno["indice"], raiz=entorno["raiz"],
                       matriz_ruta=tmp_path / "m.json", activos=["EURUSD"])  # fmt: skip
    assert visto["is"] > 0 and visto["hipotesis_json"]
    e = r.datos["embudo"]
    assert visto["oos"] == e["hipotesis"] + e["contaminadas"]  # ya registradas, sin medir


# --- Reanudar, paralelo y señales dadas ---------------------------------------------------------


def test_se_reanuda_sin_repetir_ni_duplicar(
    entorno: dict[str, Any], corrida: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    a = entorno["almacen"]
    llamadas: list[str] = []
    for nombre in ("descubrir_activo", "confirmar_activo"):
        original = getattr(bc, nombre)
        monkeypatch.setattr(bc, nombre, lambda *x, _o=original, _n=nombre, **k: (
            llamadas.append(_n), _o(*x, **k))[1])  # fmt: skip
    with Registro(a.raiz / "forja.sqlite") as reg:
        antes = _n(reg)
        otra = fb.campana(almacen=a, registro=reg, indice=entorno["indice"], raiz=entorno["raiz"],
                          matriz_ruta=entorno["raiz"] / "matriz.json",
                          activos=["EURUSD", "GBPUSD"])  # fmt: skip
        assert _n(reg) == antes  # nada nuevo
    assert llamadas == []  # y no se mide otra vez: está todo en los ficheros por activo
    assert otra.datos == corrida["r"].datos


def test_parado_a_medias_sigue_donde_lo_dejo(
    entorno: dict[str, Any], corrida: dict[str, Any], tmp_path: Path
) -> None:
    """Se borra lo de un activo (como si se hubiera cortado) y al relanzar solo se rehace ese."""
    import shutil

    a = entorno["almacen"]
    carpeta = corrida["r"].carpeta
    copia = tmp_path / "copia"
    shutil.copytree(a.raiz, copia)
    carpeta2 = copia / carpeta.relative_to(a.raiz)
    (carpeta2 / "descubrimiento" / "GBPUSD.json").unlink()
    (carpeta2 / "confirmacion" / "EURUSD.json").unlink()
    (carpeta2 / "campana.json").unlink()
    a2 = Almacen(copia)
    with Registro(copia / "forja.sqlite") as reg:
        antes = _n(reg)
        r = fb.campana(almacen=a2, registro=reg, indice=entorno["indice"], raiz=entorno["raiz"],
                       matriz_ruta=entorno["raiz"] / "matriz.json",
                       activos=["EURUSD", "GBPUSD"])  # fmt: skip
        assert _n(reg) == antes  # las mismas pruebas, sin duplicar
    assert r.datos == corrida["r"].datos


def test_en_paralelo_da_lo_mismo_que_en_serie(
    entorno: dict[str, Any], corrida: dict[str, Any], tmp_path: Path
) -> None:
    a = entorno["almacen"]
    a2 = Almacen(tmp_path / "almacen")
    for d in a.listar():
        a2.escribir({(s, "M15"): a.leer(d.dataset_id, s, "M15") for s in d.simbolos},
                    fuente="dukascopy")  # fmt: skip
    with Registro(tmp_path / "forja.sqlite") as reg:
        with Registro(a.raiz / "forja.sqlite") as origen:
            for s in ("EURUSD", "GBPUSD"):
                reg.fijar_corte(s, "M15", datetime.fromisoformat(origen.corte(s)))
        fb.matriz(almacen=a2, registro=reg, indice=entorno["indice"], raiz=entorno["raiz"],
                  salida=tmp_path / "m.json", activos=["EURUSD", "GBPUSD"], workers=2)  # fmt: skip
        r = fb.campana(almacen=a2, registro=reg, indice=entorno["indice"], raiz=entorno["raiz"],
                       matriz_ruta=tmp_path / "m.json", activos=["EURUSD", "GBPUSD"],
                       workers=2)  # fmt: skip
    assert r.datos["embudo"] == corrida["r"].datos["embudo"]
    assert r.datos["hipotesis"] == corrida["r"].datos["hipotesis"]


def test_con_senales_ya_calculadas_da_lo_mismo_que_con_grafos(
    entorno: dict[str, Any], corrida: dict[str, Any], tmp_path: Path
) -> None:
    """La calibración pasará matrices booleanas en vez de grafos."""
    a = entorno["almacen"]
    reglas = bc.cargar_indice(entorno["indice"], entorno["raiz"])
    grafos = bc.SenalesDeGrafos(reglas, entorno["raiz"])
    mz = corrida["matriz"]
    datos = {}
    for s in ("EURUSD", "GBPUSD"):
        # Las señales son las del mercado de la campaña (cortado en el corte del holdout).
        m = bc.construir_mercados(a, s, ["M15"], mz["datasets"][s], mz["cortes"][s])["M15"]
        for r in reglas:
            datos[(r.id, s, "M15")] = grafos.senal(r, m)
    fuente = bc.SenalesDadas(datos)
    a2 = Almacen(tmp_path / "almacen")
    for d in a.listar():
        a2.escribir({(s, "M15"): a.leer(d.dataset_id, s, "M15") for s in d.simbolos},
                    fuente="dukascopy")  # fmt: skip
    with Registro(tmp_path / "forja.sqlite") as reg:
        with Registro(a.raiz / "forja.sqlite") as origen:
            for s in ("EURUSD", "GBPUSD"):
                reg.fijar_corte(s, "M15", datetime.fromisoformat(origen.corte(s)))
        fb.matriz(almacen=a2, registro=reg, indice=entorno["indice"], raiz=entorno["raiz"],
                  salida=tmp_path / "m.json", fuente=fuente,
                  activos=["EURUSD", "GBPUSD"])  # fmt: skip
        r = fb.campana(almacen=a2, registro=reg, indice=entorno["indice"], raiz=entorno["raiz"],
                       matriz_ruta=tmp_path / "m.json", fuente=fuente,
                       activos=["EURUSD", "GBPUSD"])  # fmt: skip
    assert r.datos["embudo"] == corrida["r"].datos["embudo"]
    assert [h["confirmacion"] for h in r.datos["hipotesis"]] == [
        h["confirmacion"] for h in corrida["r"].datos["hipotesis"]
    ]


def test_las_senales_dadas_tienen_que_ser_de_la_longitud_del_mercado(
    entorno: dict[str, Any],
) -> None:
    reglas = bc.cargar_indice(entorno["indice"], entorno["raiz"])
    m = _mercado(entorno["almacen"], "EURUSD")
    fuente = bc.SenalesDadas({(reglas[0].id, "EURUSD", "M15"): np.zeros(10, bool)})
    with pytest.raises(bc.ErrorBanco, match="longitud"):
        fuente.senal(reglas[0], m)
    with pytest.raises(bc.ErrorBanco, match="falta"):
        fuente.senal(reglas[1], m)


# --- Tiempos, informe y CLI ---------------------------------------------------------------------


def test_los_tiempos_se_miden_y_se_escriben(entorno: dict[str, Any], tmp_path: Path) -> None:
    a = entorno["almacen"]
    with Registro(a.raiz / "forja.sqlite") as reg:
        antes = _n(reg)
        t = fb.tiempos(almacen=a, registro=reg, indice=entorno["indice"], raiz=entorno["raiz"],
                       activo="EURUSD", n_reglas=2, salida=tmp_path / "tiempos.json")  # fmt: skip
        assert _n(reg) == antes  # medir tiempos no registra nada
    assert t["reglas"] == 2 and t["activo"] == "EURUSD"
    assert t["segundos"]["total"] > 0 and t["segundos"]["por_regla"] > 0
    assert set(t["segundos"]) >= {"mercado", "senales", "matriz", "descubrimiento", "total"}
    assert json.loads((tmp_path / "tiempos.json").read_text(encoding="utf-8")) == t


def test_el_informe_sale_del_programa(
    entorno: dict[str, Any], corrida: dict[str, Any], tmp_path: Path
) -> None:
    r = corrida["r"]
    salida = tmp_path / "campana-binaria.md"
    fb.escribir_informe(r.carpeta, salida, recuento=None, calibracion=None)
    texto = salida.read_text(encoding="utf-8")
    e = r.datos["embudo"]
    for k in ("matriz", "hipotesis", "confirmadas", "contaminadas", "candidatas"):
        assert str(e[k]) in texto
    assert texto.count("Resultados sobre datos pasados.") == 1
    for h in r.datos["candidatas"]:
        assert h["regla"] in texto and h["publicacion"][:10] in texto
    assert "fichas" in texto.lower()  # sin recuento, esa parte sale vacía (con un guion)
    recuento = tmp_path / "recuento.json"
    recuento.write_text(json.dumps({"fuentes": 29, "fichas": 87, "montables_binaria": 61}))
    fb.escribir_informe(r.carpeta, salida, recuento=recuento, calibracion=None)
    con = salida.read_text(encoding="utf-8")
    assert "87" in con and "61" in con and "29" in con
    assert con == fb.informe_md(json.loads((r.carpeta / "campana.json").read_text("utf-8")),
                                json.loads(recuento.read_text()))  # fmt: skip


def test_la_cli(entorno: dict[str, Any], tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
                capsys: Any) -> None:  # fmt: skip
    monkeypatch.setenv("FORJA_DATA_STORE", str(entorno["almacen"].raiz))
    base = ["banco-campana"]
    comun = ["--indice", str(entorno["indice"]), "--raiz", str(entorno["raiz"]),
             "--activos", "GBPUSD"]  # fmt: skip
    assert main([*base, "matriz", *comun, "--salida", str(tmp_path / "m.json")]) == 0
    assert (tmp_path / "m.json").exists()
    assert main([*base, "medir", *comun, "--matriz", str(tmp_path / "m.json")]) == 0
    salida = capsys.readouterr().out
    assert "Resultados sobre datos pasados." in salida
    assert main([*base, "medir", *comun, "--matriz", str(tmp_path / "no.json")]) == 1


def test_la_temporalidad_la_pone_la_campana_no_el_grafo(
    entorno: dict[str, Any], tmp_path: Path
) -> None:
    """Un grafo con `timeframe` M5 (el de las fichas sin temporalidad) se mide en la del mercado."""
    p = next(x for x in patrones("M15") if x.clave == "rachas:tras 3 barras al alza")
    g5 = grafo(p, "corto", "M5")
    (tmp_path / "g.json").write_text(g5.model_dump_json(exclude_none=True), encoding="utf-8")
    indice = tmp_path / "i.json"
    indice.write_text(json.dumps({"reglas": [{
        "id": "x.corto", "ficha_id": "x", "lado": "corto", "grafo": "g.json",
        "hash": hash_logica(g5), "temporalidades": ["M15"],
        "fecha_publicacion": "2015-06-01T00:00:00+00:00"}]}), encoding="utf-8")  # fmt: skip
    [r] = bc.cargar_indice(indice, tmp_path)
    m = _mercado(entorno["almacen"], "EURUSD")
    esperada = bc.SenalesDeGrafos(
        bc.cargar_indice(entorno["indice"], entorno["raiz"]), entorno["raiz"]
    ).senal(next(x for x in bc.cargar_indice(entorno["indice"], entorno["raiz"])
                 if x.id == "r.sube3.corto"), m)  # fmt: skip
    assert (bc.SenalesDeGrafos([r], tmp_path).senal(r, m) == esperada).all()


def test_el_informe_lee_el_recuento_real_y_dice_lo_de_la_calibracion(
    corrida: dict[str, Any], tmp_path: Path
) -> None:
    rec = {"ficheros": {"candidatos": 235, "leidos": 230}, "fichas": {"total": 227,
           "invalidas": ["a", "b"]}, "montables": {"fichas": 41, "reglas": 53}}  # fmt: skip
    cal = {
        "azar": {"semillas": 20, "pasadas_con_alguna": 1, "maximo": 1, "cumple": True,
                 "muestra": None, "por_semilla": [{"semilla": 0, "hipotesis": 2, "confirmadas": 0,
                                                   "candidatas": 1}]},
        "plantada": {"activo": "EURUSD", "tf": "M5", "hora": 10, "repeticiones": 10,
                     "familia": 24000, "filas": [{"acierto_objetivo": 0.6, "acierto_medio": 0.598,
                                                  "contratos": 2000, "detectadas": 7,
                                                  "repeticiones": 10}]},
    }  # fmt: skip
    texto = fb.informe_md(corrida["r"].datos, rec, cal)
    assert "| Ficheros de fuentes leídos | 230 |" in texto and "| Fichas válidas | 225 |" in texto
    assert (
        "| Fichas montables | 41 |" in texto
        and "| Reglas montables (un grafo por lado) | 53 |" in texto
    )
    assert "## Calibración" in texto and "7 de 10" in texto and "1 de 20 pasadas" in texto
    assert "al cierre de la barra" in texto and "regla derivada" in texto
    assert "solo por hora" in texto and texto.count("Resultados sobre datos pasados.") == 1


# --- Calibración (plan §6, punto 8) ------------------------------------------------------------


def test_la_senal_al_azar_conserva_los_encendidos_por_hora(entorno: dict[str, Any]) -> None:
    from core.banco import calibracion as cal
    from core.binarias import encendidos, hora_de_entrada

    m = _mercado(entorno["almacen"], "EURUSD")
    t = cm.tramos(m, cm.REPARTO)
    reglas = bc.cargar_indice(entorno["indice"], entorno["raiz"])
    real = bc.SenalesDeGrafos(reglas, entorno["raiz"]).senal(reglas[1], m)
    hora = hora_de_entrada(m)
    a = cal.senal_al_azar(real, hora, t, np.random.default_rng(1))
    b = cal.senal_al_azar(real, hora, t, np.random.default_rng(1))
    c = cal.senal_al_azar(real, hora, t, np.random.default_rng(2))
    assert (a == b).all() and not (a == c).all() and not (a == real).all()
    for tramo in (t.descubrimiento, t.confirmacion):
        er, ea = encendidos(real) & tramo, encendidos(a) & tramo
        por_hora_real = np.bincount(hora[er], minlength=24)
        por_hora_azar = np.bincount(hora[a & tramo], minlength=24)  # las elegidas, por hora
        assert (por_hora_real == por_hora_azar).all()
        assert abs(int(ea.sum()) - int(er.sum())) <= 0.05 * int(er.sum())  # las que se pegan
    assert not (a & ~(t.descubrimiento | t.confirmacion)).any()


def test_la_fuente_al_azar_es_determinista_por_semilla(entorno: dict[str, Any]) -> None:
    from core.banco import calibracion as cal

    reglas = bc.cargar_indice(entorno["indice"], entorno["raiz"])
    base = bc.SenalesDeGrafos(reglas, entorno["raiz"])
    m = _mercado(entorno["almacen"], "EURUSD")
    x = cal.FuenteAzar(base, 3).senal(reglas[0], m)
    assert (x == cal.FuenteAzar(base, 3).senal(reglas[0], m)).all()
    assert not (x == cal.FuenteAzar(base, 4).senal(reglas[0], m)).all()
    assert not (x == cal.FuenteAzar(base, 3).senal(reglas[1], m)).all()  # otra regla, otra señal


def test_calibrar_azar_sin_ventaja_no_confirma_nada_y_se_reanuda(
    entorno: dict[str, Any], corrida: dict[str, Any], tmp_path: Path
) -> None:
    from core.flujos import banco_calibracion as fc

    a = entorno["almacen"]
    salida = tmp_path / "calibracion.json"
    kw = dict(almacen=a, indice=entorno["indice"], raiz=entorno["raiz"],
              matriz_ruta=entorno["raiz"] / "matriz.json", salida=salida,
              activos=["EURUSD", "GBPUSD"], semillas=3)  # fmt: skip
    with Registro(a.raiz / "forja.sqlite") as reg:
        antes = _n(reg)
        az = fc.calibrar_azar(registro=reg, **kw)  # type: ignore[arg-type]
        despues = _n(reg)
        assert despues > antes
        otra = fc.calibrar_azar(registro=reg, **kw)  # type: ignore[arg-type]
        assert _n(reg) == despues  # reanudar no duplica pruebas
        filas = reg._con.execute(
            "SELECT params_json, cuenta_seleccion FROM prueba WHERE id > ?", (antes,)
        ).fetchall()
    assert otra == az
    assert az["semillas"] == 3 and len(az["por_semilla"]) == 3 and az["maximo"] == 1
    assert az["pasadas_con_alguna"] == 0 and az["cumple"]
    assert all(x["candidatas"] == 0 and x["confirmadas"] == 0 for x in az["por_semilla"])
    # Marcadas como calibración y fuera de la N de selección.
    assert all(
        '"calibracion":"azar-s' in f["params_json"] and f["cuenta_seleccion"] == 0 for f in filas
    )
    assert json.loads(salida.read_text(encoding="utf-8"))["azar"] == az


def test_la_muestra_de_la_matriz_se_fija_por_hash_antes_de_correr(
    corrida: dict[str, Any],
) -> None:
    from core.banco import calibracion as cal

    mz = corrida["matriz"]
    m1 = cal.muestra_de_la_matriz(mz, 4)
    assert m1 == cal.muestra_de_la_matriz(mz, 4) and len(m1["claves"]) == 4
    assert set(m1["claves"]) <= {cal.clave_fila(f) for f in mz["filas"] if f["mide"]}
    assert "4 de" in m1["descripcion"]
    assert cal.muestra_de_la_matriz(mz, None) is None


def test_plantar_una_ventaja_da_el_acierto_pedido_sin_tocar_el_original(
    entorno: dict[str, Any],
) -> None:
    from core.banco import calibracion as cal
    from core.binarias import contratos, estratos, medir_v4, resultados_de

    m = _mercado(entorno["almacen"], "GBPUSD")
    original = m.barra.c.copy()
    rng = np.random.default_rng(0)
    entradas = cal.elegir_entradas(m, 10, 1000, rng)
    assert entradas.sum() == 1000
    for objetivo in (0.55, 0.65):
        p = cal.plantar_ventaja(m, entradas, objetivo)
        assert (m.barra.c == original).all()  # el original, intacto
        r = resultados_de(p, 1, "4")
        med = medir_v4(r, entradas, +1, 0.8, np.ones(m.barra.n, bool), estratos(p))
        assert abs(med.acierto - objetivo) < 0.04 and med.n > 700
    assert contratos is not None


def test_calibrar_plantada_detecta_lo_grande_y_no_lo_inexistente(
    entorno: dict[str, Any], corrida: dict[str, Any], tmp_path: Path
) -> None:
    from core.flujos import banco_calibracion as fc

    a = entorno["almacen"]
    with Registro(a.raiz / "forja.sqlite") as reg:
        antes = _n(reg)
        pl = fc.calibrar_plantada(
            almacen=a, registro=reg, matriz_ruta=entorno["raiz"] / "matriz.json",
            salida=tmp_path / "cal.json", activo="EURUSD", tf="M15", hora=10,
            aciertos=(0.50, 0.70), contratos=(500,), repeticiones=3,
        )  # fmt: skip
        assert _n(reg) == antes  # no anota pruebas: son copias en memoria
    por = {(f["acierto_objetivo"], f["contratos"]): f for f in pl["filas"]}
    assert por[(0.7, 500)]["detectadas"] == 3 and por[(0.5, 500)]["detectadas"] == 0
    assert pl["activo"] == "EURUSD" and pl["familia"] == corrida["matriz"]["pruebas"]
    assert json.loads((tmp_path / "cal.json").read_text(encoding="utf-8"))["plantada"] == pl
