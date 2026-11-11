"""GenomeLab (plan de la fase 7, §1): cada hijo valida, la búsqueda es determinista con su
semilla, la penalización frena la complejidad y el genético mejora un objetivo conocido."""

from pathlib import Path
from typing import Any

import numpy as np

from core.genome import ConfigGenoma, Evaluado, buscar, cruzar, mutar
from core.graph.esquema import Grafo
from core.graph.migrar import cargar_fichero
from core.graph.validar import validar_datos

REF = Path(__file__).resolve().parents[1] / "paridad" / "estrategias" / "01_cruce_ema.json"


def base() -> Grafo:
    return cargar_fichero(REF)


def test_cada_hijo_valida() -> None:
    datos = base().model_dump(mode="json", exclude_none=True)
    rng = np.random.default_rng(0)
    hechas: set[str] = set()
    for _ in range(200):
        r = mutar(datos, rng, veces=2)
        if r is None:
            continue
        hijo, nombres = r
        assert validar_datos(hijo) == [], nombres
        hechas.update(nombres)
    assert {"media", "salida", "filtro +", "parametro"} <= hechas


def test_quitar_un_filtro_deshace_el_que_puso() -> None:
    datos = base().model_dump(mode="json", exclude_none=True)
    rng = np.random.default_rng(3)
    for _ in range(300):
        r = mutar(datos, rng)
        if r and "filtro +" in r[1]:
            datos = r[0]
            break
    n = len(datos["nodos"])
    for _ in range(300):
        r = mutar(datos, rng)
        if r and r[1] == ["filtro −"]:
            assert len(r[0]["nodos"]) < n and validar_datos(r[0]) == []
            return
    raise AssertionError("no quitó el filtro")


def test_el_cruce_mezcla_parametros() -> None:
    a = base().model_dump(mode="json", exclude_none=True)
    b = base().model_dump(mode="json", exclude_none=True)
    for n in b["nodos"]:
        if n["id"] == "rapida":
            n["params"]["periodo"]["valor"] = 7
    vistos = {cruzar(a, b, np.random.default_rng(s))["nodos"][0]["params"]["periodo"]["valor"]
              for s in range(20)}  # fmt: skip
    assert vistos == {20, 7}


def _periodo(g: Grafo, nodo: str) -> float:
    n = next((x for x in g.nodos if x.id == nodo), None)
    return float(n.params["periodo"].valor) if n and "periodo" in n.params else 0.0


def objetivo_conocido(g: Grafo) -> Evaluado:
    """Gana con la media rápida cerca de 8 y un stop por ATR en la compra."""
    p = _periodo(g, "rapida")
    atr = any(n.tipo == "salida.stop_atr" for n in g.nodos)
    return Evaluado(max(0.0, 2 - abs(p - 8) / 20) + (0.5 if atr else 0.0), {"p": p})


def test_mejora_un_objetivo_conocido_y_es_determinista() -> None:
    cfg = ConfigGenoma(poblacion=16, generaciones=8)
    r = buscar(base(), objetivo_conocido, cfg, semilla=11)
    r2 = buscar(base(), objetivo_conocido, cfg, semilla=11)
    assert [i.hash_logica for i in r.individuos] == [i.hash_logica for i in r2.individuos]
    assert r.top[0].aptitud > r.base.aptitud
    assert r.historia[-1]["mejor"] >= r.historia[0]["mejor"]
    assert len({i.hash_familia for i in r.top}) == len(r.top)  # estructuras distintas
    assert len({i.hash_logica for i in r.individuos}) == len(r.individuos)  # cada uno, una vez


def test_la_penalizacion_frena_la_complejidad() -> None:
    """Con la misma puntuación para todos, gana lo más simple: la base."""

    def plano(g: Grafo) -> Evaluado:
        return Evaluado(1.0)

    r = buscar(base(), plano, ConfigGenoma(poblacion=12, generaciones=3, lambda_nodo=0.05))
    assert r.top[0].nodos == len(base().nodos)
    assert all(i.aptitud < 1.0 for i in r.individuos if i.nodos > len(base().nodos))


def test_el_avance(tmp_path: Any) -> None:
    vistos: list[tuple[int, int]] = []
    buscar(base(), objetivo_conocido, ConfigGenoma(poblacion=6, generaciones=2),
           al_generar=lambda g, t: vistos.append((g, t)))  # fmt: skip
    assert vistos == [(0, 2), (1, 2), (2, 2)]


def test_cada_hijo_corre_en_el_motor() -> None:
    """Validar no basta: el motor pide el grafo normalizado (cada referencia con su puerto)."""
    from core.data.ficha import fichas_ejemplo
    from core.engine.mercado import construir
    from core.engine.motor import Config, ejecutar
    from core.genome import _grafo
    from core.validate.sinteticas import serie_sintetica

    m = construir(serie_sintetica(dias=60, semilla=2), "H1", "H1", fichas_ejemplo()["XAUUSD"])
    datos = base().model_dump(mode="json", exclude_none=True)
    rng = np.random.default_rng(5)
    hechas: set[str] = set()
    for _ in range(60):
        r = mutar(datos, rng, veces=2)
        if r is None:
            continue
        ejecutar(_grafo(r[0]), m, Config())
        hechas.update(r[1])
    assert "filtro +" in hechas and "media" in hechas
