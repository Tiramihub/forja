"""El clasificador HMM (plan de la fase 7, §2): el filtrado contra una implementación directa en
espacio logarítmico, Baum-Welch recuperando un modelo conocido, el orden de los estados por
volatilidad, el determinismo y que nada mira el futuro."""

import numpy as np
import pytest

from core.regime import hmm


def _logpdf(x: np.ndarray, mu: np.ndarray, var: np.ndarray) -> np.ndarray:
    return -0.5 * (np.log(2 * np.pi * var) + (x - mu) ** 2 / var).sum(axis=-1)


def filtrado_directo(
    z: np.ndarray, m: dict[str, object], memoria: int
) -> tuple[np.ndarray, np.ndarray]:
    """El forward en logaritmos, barra a barra y sin trucos: el oráculo."""
    pi = np.log(np.asarray(m["pi"]))
    la = np.log(np.asarray(m["a"]))
    mu, var = np.asarray(m["mu"]), np.asarray(m["var"])
    n = len(z)
    estado = np.full(n, -1)
    prob = np.full(n, np.nan)
    for t in range(memoria - 1, n):
        ventana = z[t - memoria + 1 : t + 1]
        if not np.isfinite(ventana).all():
            continue
        la_t = pi + _logpdf(ventana[0][None, :], mu, var)
        for u in range(1, memoria):
            la_t = np.logaddexp.reduce(la_t[:, None] + la, axis=0) + _logpdf(
                ventana[u][None, :], mu, var
            )
        p = np.exp(la_t - np.logaddexp.reduce(la_t))
        estado[t] = int(np.argmax(p))
        prob[t] = p[estado[t]]
    return estado, prob


def serie_dos_regimenes(n: int = 3000, semilla: int = 1) -> tuple[np.ndarray, np.ndarray]:
    """Cierres de un HMM conocido: tranquilo (σ 0,2 %) y agitado (σ 1,2 %), con permanencia 0,98."""
    rng = np.random.default_rng(semilla)
    s = np.zeros(n, int)
    for t in range(1, n):
        s[t] = s[t - 1] if rng.random() < 0.98 else 1 - s[t - 1]
    r = rng.normal(0, np.where(s == 0, 0.002, 0.012))
    return 100 * np.exp(np.cumsum(r)), s


def test_rasgos() -> None:
    c = np.array([100.0, 101.0, 99.0, 99.0, 102.0])
    x = hmm.rasgos(c, 2)
    r = np.log(c[1:] / c[:-1])
    assert np.isnan(x[0, 0]) and x[1, 0] == pytest.approx(r[0])
    assert np.isnan(x[:2, 1]).all()
    assert x[2, 1] == pytest.approx(np.sqrt((r[0] ** 2 + r[1] ** 2) / 2))
    assert x[4, 1] == pytest.approx(np.sqrt((r[2] ** 2 + r[3] ** 2) / 2))


def test_recupera_un_modelo_conocido_y_ordena_por_volatilidad() -> None:
    c, s = serie_dos_regimenes()
    x = hmm.rasgos(c, 10)
    m = hmm.entrenar(x, 2)
    assert np.asarray(m["mu"])[0, 1] < np.asarray(m["mu"])[1, 1]  # el 0 es el tranquilo
    assert min(np.diag(np.asarray(m["a"]))) > 0.9  # aprende la permanencia
    estado, _ = hmm.filtrar(x, m, 200)
    ok = estado >= 0
    assert (estado[ok] == s[ok]).mean() > 0.85


def test_el_filtrado_coincide_con_el_directo() -> None:
    c, _ = serie_dos_regimenes(800, semilla=3)
    x = hmm.rasgos(c, 10)
    m = hmm.entrenar(x, 3)
    estado, prob = hmm.filtrar(x, m, 60)
    z = (x - np.asarray(m["media"])) / np.asarray(m["desv"])
    e2, p2 = filtrado_directo(z, m, 60)
    np.testing.assert_array_equal(estado, e2)
    np.testing.assert_allclose(prob, p2, rtol=1e-9, atol=1e-12)


def test_determinista_y_sin_mirar_el_futuro() -> None:
    c, _ = serie_dos_regimenes(2500, semilla=5)
    x = hmm.rasgos(c, 10)
    e1, p1 = hmm.walk_forward(x, 2, 100, 600, 400)
    e2, p2 = hmm.walk_forward(x, 2, 100, 600, 400)
    np.testing.assert_array_equal(e1, e2)
    np.testing.assert_array_equal(p1, p2)
    assert (e1[:601] == -1).all() and (e1[700:] >= 0).all()
    for corte in (1200, 1800):
        ec, pc = hmm.walk_forward(x[:corte], 2, 100, 600, 400)
        np.testing.assert_array_equal(ec, e1[:corte])
        np.testing.assert_allclose(pc, p1[:corte])


def test_la_memoria_finita_no_depende_de_donde_empieza() -> None:
    """Como el EA, que empieza en otra barra: con la misma memoria, el mismo estado."""
    c, _ = serie_dos_regimenes(1000, semilla=7)
    x = hmm.rasgos(c, 10)
    m = hmm.entrenar(x, 2)
    e_todo, _ = hmm.filtrar(x, m, 80)
    e_tarde, _ = hmm.filtrar(x[300:], m, 80)
    np.testing.assert_array_equal(e_tarde[80:], e_todo[380:])


def test_pocas_barras() -> None:
    with pytest.raises(ValueError, match="suficientes"):
        hmm.entrenar(hmm.rasgos(np.linspace(100, 101, 30), 10), 3)
