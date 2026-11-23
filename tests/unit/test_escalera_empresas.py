"""La escalera con las empresas (plan de la fase 16, tarea 6): comprobación de cordura contra
`escalera.py`/`salida.txt` con una empresa ficticia, y las propiedades del guion."""

import importlib.util
import json
import math
from pathlib import Path

import numpy as np
import pytest

from core.propfirm.empresa import PerfilEmpresa, validar_carpeta

REF = Path(__file__).resolve().parents[2] / "docs" / "objetivo-1m" / "referencia"
_spec = importlib.util.spec_from_file_location("escalera_empresas", REF / "escalera_empresas.py")
ee = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ee)

FEE = {5_000: 40, 10_000: 90, 25_000: 200, 50_000: 300, 100_000: 540, 200_000: 1080}


def v(valor):
    return {
        "estado": "verificado", "valor": valor, "url": "https://ficticia.example/reglas",
        "fecha": "2026-11-17", "extracto": "x",
    }


def sv():
    return {"estado": "sin_verificar", "valor": None, "url": "https://ficticia.example/reglas"}


def programa(nombre="Dos fases", fees=FEE, dev="No reembolsable", minimo=None, frec=10):
    return {
        "nombre": nombre,
        "ea": {
            k: sv()
            for k in ("permitido", "aprobacion_previa", "codigo_fuente", "tarifa", "tamano_max")
        },
        "mt5": v(True),
        "cobro": {
            "primer_dia": v(10), "frecuencia_dias": v(frec),
            "minimo": v(minimo) if minimo else sv(), "reparto": v(80.0),
        },
        "devolucion_cuota": v(dev),
        "inactividad_dias": sv(), "lote_max": sv(), "riesgo_max_operacion": sv(),
        "noticias": sv(), "fin_de_semana": sv(), "comision_por_lote": sv(),
        "aproximaciones": [],
        "tamanos": [
            {
                "capital": cap, "precio": v(float(fee)),
                "perfil": {
                    "nombre": f"{nombre} {cap}", "capital": cap,
                    "fases": [
                        {"objetivo_pct": 10, "dias_min": 4},
                        {"objetivo_pct": 5, "dias_min": 4},
                    ],
                    "perdida_diaria_pct": 5.0, "perdida_total_pct": 10.0,
                    "tarifa": float(fee), "reparto_pct": 80.0,
                },
            }
            for cap, fee in fees.items()
        ],
    }


def empresa(nombre="Ficticia", tope=1_400_000.0, incluye=True, retos="sin_limite",
            fond="sin_limite", programas=None):
    return {
        "nombre": nombre, "moneda": "USD", "dominios_oficiales": ["ficticia.example"],
        "tope_operador": v(tope), "tope_incluye_retos": v(incluye),
        "max_cuentas_retos": v(retos), "max_cuentas_fondeadas": v(fond),
        "tope_por_estrategia": sv(), "copia_cuentas_propias": sv(),
        "misma_estrategia_otra_empresa": sv(), "paises_excluidos": sv(), "metodos_cobro": sv(),
        "programas": programas or [programa()],
    }


def mundo_de(*dicts):
    return ee.preparar([PerfilEmpresa.model_validate(d) for d in dicts])


def referencia():
    out = {}
    for ln in (REF / "salida.txt").read_text(encoding="utf-8").splitlines()[2:]:
        izq, *der = [x.strip() for x in ln.split("|")]
        di, n0, sh, vol = izq.split()
        pct = [float(x.rstrip("%")) / 100 for x in der[:3]]
        out[(int(di), int(n0), float(sh), float(vol.rstrip("%")) / 100)] = (*pct, float(der[4]))
    return out


CELDAS = [
    (252, 20, 3.0, 0.015), (252, 10, 2.0, 0.015), (252, 5, 2.0, 0.010), (190, 10, 1.0, 0.010),
    (165, 5, 0.0, 0.010), (190, 20, 2.0, 0.015), (252, 1, 3.0, 0.015), (165, 10, 3.0, 0.015),
]
N = 400


def test_cordura_reproduce_salida_txt():
    mundo, _, fuera = mundo_de(empresa())
    assert not fuera
    ref = referencia()
    for celda in CELDAS:
        c = ee.simular_celda(mundo, *celda, N)
        for i, clave in enumerate(("toca", "mantiene", "cobro")):
            pr, po = ref[celda][i], c[clave]
            pm = max((pr + po) / 2, 1 / N)
            se = math.sqrt(pm * (1 - pm) * (1 / 2000 + 1 / N))
            assert abs(pr - po) <= 3 * se + 0.0006, (celda, clave, pr, po, se)
        se_b = c["bolsillo_sd"] * math.sqrt(1 / 2000 + 1 / N)
        assert abs(ref[celda][3] - c["bolsillo_medio"]) <= 3 * se_b + 1, (celda, ref[celda][3], c)


def test_determinismo_y_celda_independiente_de_la_rejilla():
    mundo, _, _ = mundo_de(empresa())
    a = ee.simular_celda(mundo, 100, 5, 2.0, 0.015, 30)
    assert a == ee.simular_celda(mundo, 100, 5, 2.0, 0.015, 30)
    g1 = ee.rejilla(mundo, (100,), (5,), (2.0,), (0.015,), 30)
    g2 = ee.rejilla(mundo, (100, 80), (1, 5), (1.0, 2.0), (0.010, 0.015), 30)
    assert g1[0] == a
    assert a in g2
    assert ee.semilla_celda(1, 2, 3, 1.0, 0.01) == ee.semilla_celda(1, 2, 3, 1.0, 0.01)
    assert ee.semilla_celda(1, 2, 3, 1.0, 0.01) != ee.semilla_celda(2, 2, 3, 1.0, 0.01)


def test_salida_identica_dos_veces(tmp_path):
    (tmp_path / "f.json").write_text(json.dumps(empresa()), encoding="utf-8")
    args = ["--carpeta", str(tmp_path), "--caminos", "5", "--dias", "40", "--cuentas", "2",
            "--sharpe", "1", "--vol", "0.01"]
    textos = []
    for i in range(2):
        s = tmp_path / f"s{i}.txt"
        assert ee.main([*args, "--salida", str(s)]) == 0
        textos.append(s.read_text(encoding="utf-8"))
    assert textos[0] == textos[1]
    assert "Ficticia / Dos fases" in textos[0]


def test_dato_sin_verificar_deja_fuera_su_programa_y_tamano():
    d = empresa(programas=[programa("A"), programa("B")])
    d["programas"][1]["cobro"]["frecuencia_dias"] = sv()
    d["programas"][0]["tamanos"][1]["precio"] = sv()
    d["programas"][0]["tamanos"][1]["perfil"]["tarifa"] = 0.0
    d["programas"][0]["tamanos"][2]["perfil"] = None
    d["programas"][0]["aproximaciones"] = ["no cabe"]
    mundo, _, fuera = mundo_de(d)
    assert {(p.programa, p.capital) for p in mundo.productos} == {
        ("A", c) for c in FEE if c not in (10_000, 25_000)
    }
    texto = " ".join(f"{q} {m}" for q, ms in fuera for m in ms)
    assert "B (programa entero)" in texto and "cobro.frecuencia_dias sin verificar" in texto
    assert "A 10000" in texto and "A 25000" in texto


def test_empresa_sin_tope_verificado_queda_fuera_y_sin_nada_sale_con_error(tmp_path):
    d = empresa()
    d["tope_incluye_retos"] = sv()
    mundo, _, fuera = mundo_de(d)
    assert not mundo.productos and "tope_incluye_retos sin verificar" in fuera[0][1][0]
    (tmp_path / "f.json").write_text(json.dumps(d), encoding="utf-8")
    s = tmp_path / "s.txt"
    assert ee.main(["--carpeta", str(tmp_path), "--salida", str(s)]) == 2
    assert "No queda nada simulable" in s.read_text(encoding="utf-8")


def test_devolucion_no_interpretable_deja_fuera():
    mundo, _, fuera = mundo_de(empresa(programas=[programa(dev="Depende")]))
    assert not mundo.productos and "no interpretable" in fuera[0][1][0]


def _auditor(mundo, estado):
    emp = mundo.empresas

    def f(d, cuentas, caja):
        assert caja >= -1e-9
        for i, e in enumerate(emp):
            mias = [c for c in cuentas if c.p.e == i]
            fond = [c for c in mias if c.fase == len(c.p.fases)]
            comprometido = sum(c.p.capital for c in (mias if e.incluye_retos else fond))
            assert comprometido <= e.tope + 1e-9
            if e.max_retos is not None:
                assert len(mias) - len(fond) <= e.max_retos
            if e.max_fondeadas is not None:
                assert len(fond) <= e.max_fondeadas
            estado[i] = max(estado.get(i, 0), comprometido)

    return f


def test_topes_nunca_se_superan_y_dinero_se_conserva():
    mundo, _, _ = mundo_de(
        empresa("A", tope=150_000, incluye=True, retos=6, fond=3,
                programas=[programa(dev="Se devuelve con el primer cobro", minimo=20)]),
        empresa("B", tope=120_000, incluye=False, retos=4, fond=2),
    )
    estado: dict = {}
    for sd in range(25):
        rng = np.random.default_rng(sd)
        res = ee.camino(mundo, rng, 3.0, 0.015, 10, 190, auditar=_auditor(mundo, estado))
        assert res.min_caja >= -1e-9
        assert res.cuotas + res.caja == pytest.approx(res.cobrado + res.reembolsos + res.bolsillo)
    assert estado[0] > 0 and estado[1] > 0


def test_compra_en_la_empresa_con_mas_margen():
    mundo, _, _ = mundo_de(empresa("A", tope=12_000), empresa("B", tope=14_000))
    vistos = []
    ee.camino(mundo, np.random.default_rng(1), 0.0, 0.0001, 4, 1,
              auditar=lambda d, cs, caja: vistos.append(sorted(c.p.empresa for c in cs)))
    assert vistos[0] == ["A", "A", "B", "B"]


def test_perfiles_reales_cargan_y_se_explican():
    reales = validar_carpeta(REF.parents[2] / "docs" / "fondeo" / "empresas")
    _, _, fuera = ee.preparar(list(reales.values()))
    assert all(ms for _, ms in fuera)


def test_supuesto_no_pisa_dato_verificado_y_sale_en_la_cabecera():
    d = empresa()
    d["tope_operador"] = sv()  # sin verificar: el supuesto lo rellena
    d["max_cuentas_retos"] = v(7)  # verificado: el supuesto no lo toca
    sup = {
        "Ficticia": {
            "empresa": {
                "tope_operador": {"valor": 400_000, "motivo": "prueba"},
                "max_cuentas_retos": {"valor": 99, "motivo": "no debe aplicarse"},
            },
            "programas": {
                "Dos fases": {"cobro.primer_dia": {"valor": 99, "motivo": "no debe aplicarse"}}
            },
        }
    }
    aplicados: list[str] = []
    perfil = PerfilEmpresa.model_validate(d)
    mundo, _, fuera = ee.preparar([perfil], supuestos=sup, aplicados=aplicados)
    assert not fuera
    assert mundo.empresas[0].tope == 400_000
    assert mundo.empresas[0].max_retos == 7
    assert mundo.productos[0].primer == 10
    assert len(aplicados) == 1 and "tope_operador" in aplicados[0] and "prueba" in aplicados[0]
    cab = ee.informe(["ficticia"], [], [], mundo, ee.INICIAL, aplicados)
    assert any("Supuestos aplicados" in ln for ln in cab)
    assert any("tope_operador" in ln for ln in cab)
    # sin supuestos el dato sin verificar deja la empresa fuera, como antes
    _, _, fuera2 = ee.preparar([PerfilEmpresa.model_validate(d)])
    assert fuera2


def test_supuesto_fase_2_completa_un_perfil_de_una_fase_y_se_declara():
    p = programa()
    p["aproximaciones"] = ["Fase 2 sin ver: el perfil trae solo la fase 1"]
    for t in p["tamanos"]:
        t["perfil"]["fases"] = t["perfil"]["fases"][:1]
    perfil = PerfilEmpresa.model_validate(empresa(programas=[p]))
    # sin supuesto: el programa queda fuera, no se inventa la fase 2
    mundo0, _, fuera0 = ee.preparar([perfil])
    assert not mundo0.productos
    assert "fase 2 sin ver y sin supuesto" in " ".join(m for _, ms in fuera0 for m in ms)
    sup = {"Ficticia": {"programas": {"Dos fases": {"fase_2": {
        "valor": {"objetivo_pct": 5, "dias_min": 4, "dias_max": 0}, "motivo": "prueba fase 2"}}}}}
    aplicados: list[str] = []
    mundo, _, fuera = ee.preparar([perfil], supuestos=sup, aplicados=aplicados)
    assert not fuera and len(mundo.productos) == len(FEE)
    assert all(len(x.fases) == 2 and x.fases[1].objetivo == 0.05 and x.fases[1].dias_min == 4
               for x in mundo.productos)
    assert len(aplicados) == 1 and "fase 2" in aplicados[0] and "prueba fase 2" in aplicados[0]


def test_supuesto_fase_2_no_toca_un_perfil_completo():
    sup = {"Ficticia": {"programas": {"Dos fases": {"fase_2": {
        "valor": {"objetivo_pct": 9, "dias_min": 9, "dias_max": 0},
        "motivo": "no debe aplicarse"}}}}}
    aplicados: list[str] = []
    perfil = PerfilEmpresa.model_validate(empresa())
    mundo, _, _ = ee.preparar([perfil], supuestos=sup, aplicados=aplicados)
    assert all(len(x.fases) == 2 and x.fases[1].objetivo == 0.05 for x in mundo.productos)
    assert not aplicados


def test_fxify_real_con_supuestos_entra_con_trailing_que_se_fija():
    reales = validar_carpeta(REF.parents[2] / "docs" / "fondeo" / "empresas")
    sup = json.loads((REF.parent / "supuestos.json").read_text(encoding="utf-8"))["empresas"]
    mundo, _, _ = ee.preparar([reales["fxify"]], supuestos=sup)
    por = {(x.programa, x.capital): x for x in mundo.productos}
    std = por[("Two Phase Standard", 100_000.0)]
    assert std.trailing and std.total == 0.10 and std.diaria == 0.04 and std.diaria_sobre_inicio
    assert [f.objetivo for f in std.fases] == [0.10, 0.05]
    assert len(por[("Two Phase Pro", 10_000.0)].fases) == 2
    assert len(por[("One Phase Standard", 400_000.0)].fases) == 1
    assert mundo.empresas[0].tope == 805_000 and mundo.empresas[0].incluye_retos
    # sin supuestos no entra nada de Two Phase
    sin, _, _ = ee.preparar([reales["fxify"]])
    assert not sin.productos


def _con_limites(d, limites):
    d = dict(d)
    d["limites_cuentas"] = {
        "estado": "verificado", "valor": limites, "url": "correo de soporte, 2026-11-17",
        "fecha": "2026-11-17", "extracto": "x",
    }
    return d


def test_limite_de_cuentas_a_la_vez_reparte_entre_empresas():
    # A tiene más margen, pero solo admite una de 5.000 a la vez: las otras tres van a B.
    a = _con_limites(empresa("A", tope=1_000_000), [{"capitales": [5000], "maximo": 1}])
    mundo, entran, _ = mundo_de(a, empresa("B", tope=100_000))
    assert any("A: cuentas a la vez: 1 a la vez de 5000" in x for x in entran)
    assert any("B: límite de cuentas a la vez sin leer" in x for x in entran)
    vistos = []
    ee.camino(mundo, np.random.default_rng(1), 0.0, 0.0001, 4, 1,
              auditar=lambda d, cs, caja: vistos.append(sorted(c.p.empresa for c in cs)))
    assert vistos[0] == ["A", "B", "B", "B"]


def test_limite_por_programa_y_grupo_de_tamanos():
    progs = [programa("P1"), programa("P2")]
    a = _con_limites(
        empresa("A", programas=progs),
        [{"programas": ["P1"], "capitales": [5000], "maximo": 2}],
    )
    mundo, _, _ = mundo_de(a)
    vistos = []
    ee.camino(mundo, np.random.default_rng(1), 0.0, 0.0001, 5, 1,
              auditar=lambda d, cs, caja: vistos.append(sorted(c.p.programa for c in cs)))
    assert vistos[0].count("P1") <= 2 and len(vistos[0]) == 5


def test_limite_nunca_se_supera_y_se_libera_al_morir():
    a = _con_limites(empresa("A", tope=1_000_000), [{"capitales": [5000, 10000], "maximo": 3}])
    mundo, _, _ = mundo_de(a, empresa("B", tope=60_000))
    maximo = 0
    altas_a = []

    def aud(d, cs, caja):
        nonlocal maximo
        n = sum(1 for c in cs if c.p.empresa == "A" and c.p.capital in (5000, 10000))
        maximo = max(maximo, n)
        altas_a.append(n)

    for sd in range(20):
        ee.camino(mundo, np.random.default_rng(sd), 2.0, 0.02, 10, 190, auditar=aud)
    assert maximo == 3
    assert 0 in altas_a  # alguna vez se vacía (mueren) y se vuelve a llenar
    assert altas_a.count(3) > 0


def test_limite_de_un_programa_inexistente_falla():
    a = _con_limites(empresa("A"), [{"programas": ["No existe"], "capitales": [5000], "maximo": 1}])
    with pytest.raises(ValueError, match="programa que no existe"):
        PerfilEmpresa.model_validate(a)
