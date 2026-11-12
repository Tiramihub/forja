"""El filtro de calendario (plan de la fase 9, §5): campos del reloj del bróker de esta barra o de
la siguiente, con rangos que dan la vuelta."""

from typing import Any

import numpy as np

from core.data.ficha import fichas_ejemplo
from core.engine.mercado import construir
from core.engine.series import EVALUADORES
from core.validate.sinteticas import serie_sintetica

DIA = 86_400 * 10**9


def _mercado(tf: str = "H1") -> Any:
    return construir(serie_sintetica(dias=90, semilla=4), "H1", tf, fichas_ejemplo()["EURUSD"])


def _senal(m: Any, campo: str, desde: int, hasta: int, barra: str = "esta") -> np.ndarray:
    p = {"campo": campo, "desde": desde, "hasta": hasta, "barra": barra}
    return np.asarray(EVALUADORES["filtro.calendario"](m, {}, p)["senal"], bool)


def _reloj(m: Any, siguiente: bool = False) -> np.ndarray:
    local = m.calendario.broker(m.barra.ts) + (m.paso_ns if siguiente else 0)
    return np.asarray(local).astype("datetime64[ns]")


def test_hora_de_esta_barra_y_de_la_siguiente() -> None:
    m = _mercado()
    for siguiente in (False, True):
        hora = (_reloj(m, siguiente).astype("datetime64[h]").astype(np.int64)) % 24
        s = _senal(m, "hora", 9, 16, "siguiente" if siguiente else "esta")
        assert (s == ((hora >= 9) & (hora <= 16))).all()
    # Con barras de 1 h, la siguiente de las 13:00 es la de las 14:00.
    assert (_senal(m, "hora", 14, 14, "siguiente") == _senal(m, "hora", 13, 13)).all()


def test_el_rango_da_la_vuelta() -> None:
    m = _mercado()
    noche = _senal(m, "hora", 22, 2)
    hora = _reloj(m).astype("datetime64[h]").astype(np.int64) % 24
    assert (noche == ((hora >= 22) | (hora <= 2))).all()


def test_dia_mes_y_dia_del_mes() -> None:
    m = _mercado()
    f = _reloj(m)
    dia = (f.astype("datetime64[D]").astype(np.int64) + 3) % 7
    assert (_senal(m, "dia_semana", 0, 0) == (dia == 0)).all()  # lunes
    assert not _senal(m, "dia_semana", 5, 6).any()  # sin barras en fin de semana
    mes = f.astype("datetime64[M]").astype(np.int64) % 12 + 1
    assert (_senal(m, "mes", 11, 1) == ((mes >= 11) | (mes <= 1))).all()
    dmes = (f.astype("datetime64[D]") - f.astype("datetime64[M]")).astype(np.int64) + 1
    assert (_senal(m, "dia_mes", 26, 31) == (dmes >= 26)).all()


def test_la_siguiente_en_h4_suma_cuatro_horas() -> None:
    m = _mercado("H4")
    hora = _reloj(m).astype("datetime64[h]").astype(np.int64) % 24
    for h in range(0, 24, 4):
        assert (_senal(m, "hora", (h + 4) % 24, (h + 4) % 24, "siguiente") == (hora == h)).all()
