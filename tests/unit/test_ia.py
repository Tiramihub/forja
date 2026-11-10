"""Nodos de IA (ADR-0017, ADR-0043): walk-forward sin mirar el futuro, determinismo, que aprenden
un patrón plantado y que el modelo congelado da lo mismo que su evaluación."""

import numpy as np
import pytest

from core import ia
from core.engine.series import EVALUADORES

P = {
    "horizonte": 5,
    "umbral": 0.55,
    "ventana": 300,
    "reentreno": 60,
    "semilla": 3,
    "arboles": 8,
    "profundidad": 3,
}


def _datos(n: int = 1500, semilla: int = 1) -> tuple[np.ndarray, np.ndarray]:
    """Un rasgo que anticipa la dirección de las 5 barras siguientes, y ruido."""
    rng = np.random.default_rng(semilla)
    rasgo = rng.normal(0, 1, n)
    pasos = rng.normal(0, 1, n)
    for t in range(n - 5):
        pasos[t + 1 : t + 6] += 0.4 * rasgo[t]
    return np.column_stack([rasgo, rng.normal(0, 1, n)]), 100 + np.cumsum(pasos)


@pytest.mark.parametrize("tipo", ["ia.perceptron", "ia.bosque"])
def test_walk_forward_no_mira_el_futuro(tipo: str) -> None:
    x, c = _datos()
    entero = ia.walk_forward(tipo, x, c, P)
    for corte in (700, 1000, 1300):
        parcial = ia.walk_forward(tipo, x[:corte], c[:corte], P)
        np.testing.assert_array_equal(entero[:corte], parcial)


@pytest.mark.parametrize("tipo", ["ia.perceptron", "ia.bosque"])
def test_aprende_el_patron_plantado_y_es_determinista(tipo: str) -> None:
    x, c = _datos()
    prob = ia.walk_forward(tipo, x, c, P)
    assert np.array_equal(prob, ia.walk_forward(tipo, x, c, P), equal_nan=True)
    y = ia.etiquetas(c, 5)
    ok = np.isfinite(prob) & np.isfinite(y)
    acierto = ((prob[ok] > 0.5) == (y[ok] == 1)).mean()
    assert acierto > 0.6, acierto


@pytest.mark.parametrize("tipo", ["ia.perceptron", "ia.bosque"])
def test_el_modelo_congelado_se_evalua_igual(tipo: str) -> None:
    x, c = _datos()
    m = ia.congelar(tipo, x, c, P)
    assert m["muestras"] > 1000
    prob = ia.predecir(m, x)
    assert np.isfinite(prob[:-5]).all() and ((prob >= 0) & (prob <= 1)).all()
    # El evaluador del nodo usa el modelo congelado si viene en los parámetros.
    from tests.lookahead.test_lookahead_nodos import _mercado

    mer = _mercado("M15")
    n = mer.barra.n
    e = {"x1": x[:n, 0], "x2": x[:n, 1]}
    out = EVALUADORES[tipo](mer, e, {**P, "modelo": m, "congelado_siempre": True})
    np.testing.assert_array_equal(out["probabilidad"], ia.predecir(m, x[:n]))
    assert (out["senal"] == (out["probabilidad"] > 0.55)).all()


P_ENJ = {**P, "modelos": 5, "votos": 3}


def test_enjambre_sin_mirar_el_futuro_aprende_y_se_congela() -> None:
    x, c = _datos()
    entero = ia.walk_forward("ia.enjambre", x, c, P_ENJ)
    for corte in (700, 1300):
        np.testing.assert_array_equal(
            entero[:corte], ia.walk_forward("ia.enjambre", x[:corte], c[:corte], P_ENJ)
        )
    y = ia.etiquetas(c, 5)
    ok = np.isfinite(entero) & np.isfinite(y)
    assert ((entero[ok] > 0.5) == (y[ok] == 1)).mean() > 0.6
    m = ia.congelar("ia.enjambre", x, c, P_ENJ)
    assert len(m["modelos"]) == 5 and {s["tipo"] for s in m["modelos"]} == {"perceptron", "bosque"}
    votos, _ = ia.votos_enjambre(m, x)
    assert set(np.unique(votos[np.isfinite(votos)])) <= {0, 1, 2, 3, 4, 5}
    from tests.lookahead.test_lookahead_nodos import _mercado

    mer = _mercado("M15")
    n = mer.barra.n
    out = EVALUADORES["ia.enjambre"](
        mer, {"x1": x[:n, 0], "x2": x[:n, 1]}, {**P_ENJ, "modelo": m, "congelado_siempre": True}
    )
    np.testing.assert_array_equal(out["votos"], votos[:n])
    assert (out["senal"] == (votos[:n] >= 3)).all()


def test_puerta_de_confianza() -> None:
    from tests.lookahead.test_lookahead_nodos import _mercado

    mer = _mercado("M15")
    n = mer.barra.n
    senal = np.ones(n, bool)
    prob = np.linspace(0.0, 1.0, n)
    prob[5] = np.nan
    e = {"senal": senal, "probabilidad": prob}
    puerta = EVALUADORES["ia.puerta_confianza"]
    largo = puerta(mer, e, {"umbral": 0.7, "lado": "largo"})["senal"]
    corto = puerta(mer, e, {"umbral": 0.7, "lado": "corto"})["senal"]
    assert (largo == (np.nan_to_num(prob, nan=0.0) >= 0.7)).all()
    assert (corto == (np.nan_to_num(1.0 - prob, nan=0.0) >= 0.7)).all()
    assert not largo[5] and not corto[5]


def test_smart_router_toma_la_senal_del_regimen() -> None:
    from core.engine.motor import regimen_de_barras
    from tests.lookahead.test_lookahead_nodos import _mercado

    mer = _mercado("M15")  # en H1, los datos de prueba no salen del calentamiento
    n = mer.barra.n
    estado = regimen_de_barras(mer)
    uno, otro = np.ones(n, bool), np.arange(n) % 2 == 0
    out = EVALUADORES["ia.smart_router"](mer, {"s_tendencia_alcista": uno, "s_reversivo": otro}, {})
    esperado = ((estado == 0) & uno) | ((estado == 5) & otro)
    assert esperado.any() and (estado == 5).any()
    np.testing.assert_array_equal(out["senal"], esperado)
    assert not out["senal"][estado < 0].any()


def test_el_modelo_congelado_no_se_evalua_sobre_sus_datos_de_entrenamiento() -> None:
    """Revisión del cierre de la 5b. Sobre un paseo aleatorio, un bosque congelado con todas las
    barras «acierta» sobre ellas (dentro de muestra). Las barras anteriores a su «hasta» van en
    walk-forward; las de después, con el congelado. La paridad pide el congelado en todas."""
    from datetime import UTC, datetime

    from tests.lookahead.test_lookahead_nodos import _mercado

    mer = _mercado("M15")
    n = mer.barra.n
    rng = np.random.default_rng(5)
    x = rng.normal(0, 1, (n, 3))
    p = {**P, "ventana": 200, "reentreno": 50, "arboles": 8, "profundidad": 6}
    corte = n * 2 // 3
    m = ia.congelar("ia.bosque", x[:corte], mer.barra.c[:corte], p)
    m["hasta"] = datetime.fromtimestamp(int(mer.barra.ts[corte]) / 1e9, UTC).isoformat()
    e = {f"x{i + 1}": x[:, i] for i in range(3)}
    out = EVALUADORES["ia.bosque"](mer, e, {**p, "modelo": m})["probabilidad"]
    wf = ia.walk_forward("ia.bosque", x, mer.barra.c, p)
    np.testing.assert_array_equal(out[:corte], wf[:corte])
    np.testing.assert_array_equal(out[corte:], ia.predecir(m, x)[corte:])
    todo = EVALUADORES["ia.bosque"](mer, e, {**p, "modelo": m, "congelado_siempre": True})
    np.testing.assert_array_equal(todo["probabilidad"], ia.predecir(m, x))
    # Lo que se evitaba: el congelado sobre sus propias barras parece tener ventaja.
    y = ia.etiquetas(mer.barra.c, 5)[:corte]
    dentro = ia.predecir(m, x)[:corte]
    ok = np.isfinite(y) & np.isfinite(dentro)
    assert ((dentro[ok] > 0.5) == (y[ok] == 1)).mean() > 0.6


def test_g15_el_modelo_encaja_con_su_nodo() -> None:
    """Revisión del cierre de la 5b: conectar un rasgo más después de congelar daba en el EA un
    índice fuera del array. El validador lo rechaza."""
    import json
    from pathlib import Path

    import pytest

    from core.graph.migrar import GrafoInvalido, cargar

    datos = json.loads(Path("tests/paridad/estrategias/34_ia.json").read_text(encoding="utf-8"))
    cargar(datos)  # tal como se congeló: vale
    for n in datos["nodos"]:
        if n["id"] == "perceptron":
            n["entradas"]["x4"] = "wpr.valor"
    with pytest.raises(GrafoInvalido) as e:
        cargar(datos)
    assert any(x.codigo == "G15" for x in e.value.errores)
