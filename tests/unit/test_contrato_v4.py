"""El contrato binario versión 4 (plan de la fase 15, §4, ADR-0061): la tasa base por hora, los
contratos sin huecos, una sola dirección y el examen sin barras de spread anómalo. El contrato 3 no
cambia: su regresión está en `test_regresion_contrato_v3.py`."""

from pathlib import Path

import numpy as np
import pytest

from core.binarias import (
    Estratos,
    Resultados,
    estable,
    estratos,
    hay_hueco,
    hora_de_entrada,
    medir,
    medir_de,
    medir_v4,
    resultados,
    resultados_de,
)
from core.binarias import campana as cb
from core.campana import medir as cm
from core.campana.patrones import patrones
from core.data.ficha import fichas_ejemplo
from core.data.remuestreo import TF_NS
from core.engine.mercado import construir
from core.validate.sinteticas import serie_sintetica
from tests.unit.test_cotizacion import SPREAD, _antes_de, _con_rollover, _mercado

# --- 1. La tasa base, por hora ------------------------------------------------------------------


def _por_horas() -> tuple[Resultados, np.ndarray, np.ndarray]:
    """400 días de 24 barras. A las 10, acierta el 70 % de las barras del día (7 de cada 10); a las
    11, el 50 %; en las demás, el 50 %. Devuelve los resultados, la hora de entrada y los días."""
    dias = 400
    n = 24 * dias
    t = np.arange(n)
    hora, dia = t % 24, t // 24
    gana = np.where(hora == 10, dia % 10 < 7, dia % 2 == 0)
    r = Resultados(gana, ~gana, np.ones(n, bool), np.minimum(t + 1, n - 1), 1, None,
                   np.zeros(n, bool), True)  # fmt: skip
    return r, hora, dia


def test_una_regla_que_solo_entra_a_una_hora_con_deriva_no_supera_esa_deriva() -> None:
    r, hora, dia = _por_horas()
    senal = (hora == 10) & (dia % 4 < 2)  # la mitad de los días, a las 10 (acierta el 70 %)
    todo = np.ones(len(hora), bool)
    v3 = medir(r, senal, +1, 0.8, todo)
    assert v3.base < 0.52 and v3.exigido == pytest.approx(1 / 1.8)  # la deriva no se ve
    assert v3.acierto > 0.65 and v3.p < 1e-3  # y la regla «supera» lo exigido
    v4 = medir_v4(r, senal, +1, 0.8, todo, Estratos.solo_hora(hora))
    assert v4.base == pytest.approx(0.7, abs=0.01) and v4.exigido == pytest.approx(v4.base)
    assert v4.p > 0.05  # lo que gana es la deriva de esa hora
    assert (v4.n, v4.aciertos) == (v3.n, v3.aciertos)  # los contratos son los mismos


def test_la_tasa_base_se_pondera_por_los_contratos_de_cada_hora() -> None:
    r, hora, dia = _por_horas()
    # Tres cuartas partes de los contratos a las 10 (base 0,7) y una cuarta a las 11 (base 0,5).
    senal = ((hora == 10) & (dia % 4 != 3)) | ((hora == 11) & (dia % 4 == 3))
    v4 = medir_v4(r, senal, +1, 0.8, np.ones(len(hora), bool), Estratos.solo_hora(hora))
    assert v4.n == 400
    assert v4.base == pytest.approx(0.75 * 0.7 + 0.25 * 0.5, abs=1e-12)
    assert v4.exigido == pytest.approx(0.65, abs=1e-12)


def test_lo_exigido_sigue_siendo_el_mayor_del_equilibrio_y_la_base() -> None:
    r, hora, dia = _por_horas()
    senal = (hora == 12) & (dia % 2 == 0)  # a las 12 la base es el 50 %: manda el equilibrio
    v4 = medir_v4(r, senal, +1, 0.8, np.ones(len(hora), bool), Estratos.solo_hora(hora))
    assert v4.base == pytest.approx(0.5) and v4.exigido == pytest.approx(1 / 1.8)


def test_la_hora_es_la_de_la_barra_de_entrada() -> None:
    m = _mercado(serie_sintetica(dias=5, semilla=1, precio0=1.1, spread=SPREAD))
    h = hora_de_entrada(m)
    assert (h[:-1] == m.barra.hora_broker[1:] // 60).all() and h[-1] == -1


# --- 2. Sin huecos ------------------------------------------------------------------------------


def test_hay_hueco_a_mano() -> None:
    paso = 10
    ts = np.array([0, 10, 20, 30, 100, 110, 120, 130])  # falta de la 30 a la 100
    # El contrato va de la barra de la señal t a la de vencimiento t + N (señal, entrada y salida).
    f, v = False, True
    assert hay_hueco(ts, paso, 1).tolist() == [f, f, f, v, f, f, f, f]
    assert hay_hueco(ts, paso, 2).tolist() == [f, f, v, v, f, f, f, f]
    assert hay_hueco(ts, paso, 3).tolist() == [f, v, v, v, f, f, f, f]


def test_el_contrato_del_viernes_que_se_liquida_el_domingo_queda_fuera() -> None:
    m = _mercado(serie_sintetica(dias=30, semilla=2, precio0=1.1, spread=SPREAD))
    ts, dow = m.barra.ts, m.barra.dia_semana
    viernes = np.flatnonzero((dow[:-1] == 4) & (dow[1:] != 4))  # la última barra de cada viernes
    assert len(viernes) >= 3
    t = int(viernes[1]) - 1  # entra en la última barra del viernes y vence tres barras después
    assert ts[t + 3] - ts[t + 1] > 2 * TF_NS["H1"]  # cruza el fin de semana
    v3, v4 = resultados(m, 3), resultados(m, 3, sin_huecos=True)
    assert v3.valido[t] and not v4.valido[t]
    # La señal de la última barra del viernes entra el domingo: tampoco vale (48 horas de señal).
    t = int(viernes[1])
    assert ts[t + 1] - ts[t] > TF_NS["H1"] and v3.valido[t] and not v4.valido[t]
    # Solo cambian los contratos que cruzan un hueco: v por cada hueco.
    huecos = int((np.diff(ts) != TF_NS["H1"]).sum())
    assert huecos >= 3
    assert int((v3.valido & ~v4.valido).sum()) == 3 * huecos
    assert (v4.huecos == (v3.valido & ~v4.valido)).all()
    assert (v4.gana_largo == (v3.gana_largo & v4.valido)).all()


def test_los_contratos_con_hueco_se_descartan_y_se_cuentan() -> None:
    n = 100
    gana = np.ones(n, bool)
    huecos = np.zeros(n, bool)
    huecos[[10, 20, 30]] = True
    valido = ~huecos
    r = Resultados(gana & valido, ~gana & valido, valido, np.arange(n), 1, None, huecos, True)
    senal = np.zeros(n, bool)
    senal[[5, 10, 20, 40, 50]] = True  # dos de ellos caen en un hueco; el 30 no está encendido
    x = medir_v4(r, senal, +1, 0.8, np.ones(n, bool), Estratos.solo_hora(np.zeros(n, int)))
    assert (x.n, x.huecos, x.contrato) == (3, 2, "4")
    assert "huecos" in x.a_dict()


# --- 3. Una dirección ---------------------------------------------------------------------------


def test_se_mide_un_solo_lado_sin_medir_el_inverso() -> None:
    from tests.unit.test_campana import con_reversion_tras_racha

    t = con_reversion_tras_racha(
        serie_sintetica(dias=500, semilla=5, tf="M15", precio0=1.1, spread=SPREAD), 3, 0.0004
    )
    m = construir(t, "M15", "M15", fichas_ejemplo()["EURUSD"])
    pats = [p for p in patrones("M15") if p.clave.startswith("rachas:tras 3 barras")]
    assert pats
    tr = cm.tramos(m, cm.REPARTO)
    sen = cm.senales(m, pats)
    ambos = cb.descubrir(m, pats, tr, sen, (1,), 0.8)
    assert {f.direccion for f in ambos} == {1, -1}  # el contrato 3 sigue midiendo los dos
    solo_corto = cb.descubrir(m, pats, tr, sen, (1,), 0.8, direcciones=(-1,), contrato="4")
    assert solo_corto and {f.direccion for f in solo_corto} == {-1}
    assert all(f.medida.n == 0 or f.medida.a_dict().get("contrato") == "4" for f in solo_corto)
    # El lado medido es el mismo que el del contrato 3 salvo por los huecos y la tasa base por hora.
    c = {(f.patron, f.direccion): f for f in ambos}
    for f in solo_corto:
        assert (f.patron, -1) in c


# --- 4. El examen, sin barras de spread anómalo ------------------------------------------------


def test_el_examen_del_contrato_4_excluye_las_barras_anomalas() -> None:
    from core.flujos.binarias import medida_examen

    m = _mercado(_con_rollover(serie_sintetica(dias=200, semilla=3, precio0=1.1, spread=SPREAD)))
    senal = _antes_de(m, 0)
    corte = int(m.barra.ts[len(m.barra.ts) // 2])
    v3 = medida_examen(m, senal, -1, 1, 0.8, corte, "3")
    v4 = medida_examen(m, senal, -1, 1, 0.8, corte, "4")
    assert v3.acierto > 0.7 and v3.p < 1e-3  # el artefacto del rollover, como en el examen de hoy
    assert v4.n < 10 and v4.p == 1.0  # sin esas barras no queda nada
    # Solo cuenta el tramo del examen: nada anterior al corte.
    r = resultados_de(m, 1, "4")
    assert not r.valido[m.barra.ts < corte].all()


def test_medir_de_elige_el_contrato() -> None:
    m = _mercado(serie_sintetica(dias=60, semilla=9, precio0=1.1, spread=SPREAD))
    senal = np.arange(m.barra.n) % 7 == 0
    todo = np.ones(m.barra.n, bool)
    a = medir_de(m, resultados_de(m, 3, "3"), senal, 1, 0.8, todo, "3")
    b = medir(resultados(m, 3), senal, 1, 0.8, todo)
    assert a.a_dict() == b.a_dict() and "contrato" not in a.a_dict()
    c = medir_de(m, resultados_de(m, 3, "4"), senal, 1, 0.8, todo, "4")
    assert c.a_dict()["contrato"] == "4" and c.n <= a.n
    assert isinstance(estable(resultados_de(m, 3, "4"), senal, 1, 0.8, todo, estratos(m)), bool)
    with pytest.raises(ValueError):
        resultados_de(m, 3, "9")


# --- La versión entra en la identidad -----------------------------------------------------------


def test_la_version_del_contrato_entra_en_la_identidad(tmp_path: Path) -> None:
    """Medir la misma regla con el contrato 3 y con el 4 da dos carpetas y dos pruebas del registro
    (no se mezclan); medirla otra vez con el 4 no suma otra. El examen sigue el contrato de la
    medida y con datos sintéticos (nunca el holdout real)."""
    from core.campana.patrones import grafo
    from core.data.almacen import Almacen
    from core.flujos.binarias import binaria_regla, examen_binario
    from core.trials.registro import HoldoutYaAbierto, Registro
    from tests.unit.test_campana import con_reversion_tras_racha

    a = Almacen(tmp_path)
    serie = serie_sintetica(dias=700, semilla=1, tf="M15", precio0=1.1, spread=0.00015)
    a.escribir({("EURUSD", "M15"): con_reversion_tras_racha(serie, 3, 0.0004)}, fuente="dukascopy")
    p = next(x for x in patrones("M15") if x.clave == "rachas:tras 3 barras al alza")
    ruta = tmp_path / "regla.json"
    ruta.write_text(grafo(p, "corto", "M15").model_dump_json(exclude_none=True), encoding="utf-8")

    def n_pruebas(reg: Registro) -> int:
        return int(reg._con.execute("SELECT COUNT(*) FROM prueba").fetchone()[0])

    with Registro(a.raiz / "forja.sqlite") as reg:
        r3 = binaria_regla(ruta, "EURUSD", "M15", almacen=a, registro=reg, vencimiento=3)
        r4 = binaria_regla(
            ruta, "EURUSD", "M15", almacen=a, registro=reg, vencimiento=3, contrato="4"
        )
        assert r3.carpeta != r4.carpeta and "contrato" not in r3.datos
        assert r4.datos["contrato"] == "4" and n_pruebas(reg) == 2
        todo = r4.datos["medidas"]["todo"]
        assert todo["contrato"] == "4" and todo["huecos"] > 0  # los cruces de fin de semana
        assert r4.datos["medidas"]["todo"]["n"] <= r3.datos["medidas"]["todo"]["n"]
        binaria_regla(ruta, "EURUSD", "M15", almacen=a, registro=reg, vencimiento=3, contrato="4")
        assert n_pruebas(reg) == 2
        ex = examen_binario(r4.carpeta, almacen=a, registro=reg)
        assert ex.datos["examen"]["veredicto"] == "superado"
        assert ex.datos["examen"]["medida"]["contrato"] == "4"
        with pytest.raises(
            HoldoutYaAbierto
        ):  # el holdout de la regla es uno, sea cual sea el contrato
            examen_binario(r3.carpeta, almacen=a, registro=reg)


def test_la_campana_con_el_contrato_4_tiene_su_huella_y_se_reanuda(tmp_path: Path) -> None:
    from core.data.almacen import Almacen
    from core.flujos.binarias import campana_binaria
    from core.trials.registro import Registro
    from tests.unit.test_campana import con_reversion_tras_racha

    a = Almacen(tmp_path)
    serie = serie_sintetica(dias=700, semilla=1, tf="M15", precio0=1.1, spread=0.00015)
    a.escribir({("EURUSD", "M15"): con_reversion_tras_racha(serie, 3, 0.0004)}, fuente="dukascopy")

    def n_pruebas(reg: Registro) -> int:
        return int(reg._con.execute("SELECT COUNT(*) FROM prueba").fetchone()[0])

    with Registro(a.raiz / "forja.sqlite") as reg:
        r3 = campana_binaria(almacen=a, registro=reg, tfs=["M15"], vencimientos=(1,))
        n3 = n_pruebas(reg)
        r4 = campana_binaria(almacen=a, registro=reg, tfs=["M15"], vencimientos=(1,), contrato="4")
        assert r4.carpeta != r3.carpeta and r4.datos["contrato"] == "4"
        assert "contrato" not in r3.datos
        assert n_pruebas(reg) > n3  # las pruebas del 4 se suman aparte, no se mezclan con las del 3
        n4 = n_pruebas(reg)
        otra = campana_binaria(
            almacen=a, registro=reg, tfs=["M15"], vencimientos=(1,), contrato="4"
        )
        assert n_pruebas(reg) == n4 and otra.datos == r4.datos
    assert r4.datos["embudo"]["confirmadas"] >= 1


# --- La referencia de reversión de una barra (control tipo ADR-0005) ----------------------------


def _con_reversion(n: int = 24 * 400, p: float = 0.6) -> tuple[Resultados, Estratos, np.ndarray]:
    """Tras una barra que baja, el largo acierta el `p` de las veces; tras una que sube, el
    (1 - p), sin ninguna regla: solo reversión de una barra. La hora no importa."""
    rng = np.random.default_rng(3)
    t = np.arange(n)
    signo = rng.choice(np.array([-1, 1], np.int8), n)
    gana = rng.random(n) < np.where(signo < 0, p, 1 - p)
    r = Resultados(gana, ~gana, np.ones(n, bool), np.minimum(t + 1, n - 1), 1, None,
                   np.zeros(n, bool), True)  # fmt: skip
    return r, Estratos(t % 24, signo), signo


def test_apostar_contra_la_barra_anterior_no_supera_lo_exigido_solo_por_la_reversion() -> None:
    r, est, signo = _con_reversion()
    senal = signo < 0  # largo tras una barra a la baja: «contra la barra anterior»
    todo = np.ones(len(signo), bool)
    solo_hora = medir_v4(r, senal, +1, 0.8, todo, Estratos.solo_hora(est.hora))
    assert solo_hora.base < 0.52 and solo_hora.p < 1e-6  # con la base antigua parece una ventaja
    v4 = medir_v4(r, senal, +1, 0.8, todo, est)
    assert v4.base == pytest.approx(0.6, abs=0.02) and v4.exigido == pytest.approx(v4.base)
    assert v4.p > 0.05 and v4.base_hora < 0.52  # la antigua queda guardada
    assert v4.a_dict()["base_hora"] == v4.base_hora


def test_el_signo_es_el_de_la_barra_de_la_senal_frente_a_la_apuesta() -> None:
    e = Estratos(np.zeros(4, np.int64), np.array([-1, 0, 1, 1], np.int8))
    assert e.celdas(+1).tolist() == [0, 1, 2, 2]  # en contra, plana, a favor, a favor
    assert e.celdas(-1).tolist() == [2, 1, 0, 0]
    m = _mercado(serie_sintetica(dias=5, semilla=1, precio0=1.1, spread=SPREAD))
    b = m.barra
    assert (estratos(m).signo == np.sign(b.mc() - b.mo())).all()


def test_medir_v4_y_estable_rechazan_resultados_que_no_son_del_contrato_4() -> None:
    m = _mercado(serie_sintetica(dias=30, semilla=4, precio0=1.1, spread=SPREAD))
    senal = np.arange(m.barra.n) % 9 == 0
    todo = np.ones(m.barra.n, bool)
    est = estratos(m)
    for malo in (resultados(m, 3), resultados(m, 3, sin_anomalas=True),
                 resultados(m, 3, sin_huecos=True)):  # fmt: skip
        with pytest.raises(ValueError, match="contrato 4"):
            medir_v4(malo, senal, 1, 0.8, todo, est)
        with pytest.raises(ValueError, match="contrato 4"):
            estable(malo, senal, 1, 0.8, todo, est)
    medir_v4(resultados_de(m, 3, "4"), senal, 1, 0.8, todo, est)
