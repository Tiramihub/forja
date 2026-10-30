"""Reglas del veredicto (plan de la fase 2, §4), una prueba por fila de la tabla."""

from core.validate.config import ConfigValidacion
from core.validate.veredicto import Capa, decidir

CFG = ConfigValidacion()


def capas(**estados: str) -> list[Capa]:
    """Todas aprobadas, salvo las que se den (clave=estado)."""
    claves = (
        "embudo",
        "beta",
        "azar",
        "dsr",
        "pbo",
        "sensibilidad",
        "montecarlo",
        "multiactivo",
        "regimen",
    )
    return [
        Capa(c, c, estados.get(c, "aprobado"), f"explicación de {c}", motivo=f"motivo_{c}")
        for c in claves
    ]


def test_robusto() -> None:
    d = decidir(capas(), 300, 60, 70.0, CFG)
    assert d.veredicto == "robusto" and d.motivos == []
    assert "no promete rentabilidad" in d.explicacion


def test_rechazado_por_cada_capa_de_rechazo() -> None:
    for c in ("embudo", "beta", "azar", "dsr", "pbo"):
        d = decidir(capas(**{c: "falla"}), 1000, 200, 90.0, CFG)
        assert d.veredicto == "rechazado" and d.motivos == [f"motivo_{c}"], c
        assert f"explicación de {c}" in d.explicacion


def test_rechazado_por_muestra() -> None:
    d = decidir(capas(), 99, 40, 90.0, CFG)  # ADR-0006
    assert d.veredicto == "rechazado" and "muestra" in d.motivos
    # Si ya lo dijo el filtro de muestra del embudo, no se repite.
    embudo = [
        c if c.clave != "embudo" else Capa("embudo", "Embudo", "falla", "x", "muestra")
        for c in capas()
    ]
    d = decidir(embudo, 99, 40, 90.0, CFG)
    assert d.motivos == ["muestra"] and d.explicacion.count("ADR-0006") == 0


def test_fragil() -> None:
    assert decidir(capas(), 1000, 200, 39.9, CFG).veredicto == "fragil"
    for c in ("sensibilidad", "montecarlo", "multiactivo"):
        d = decidir(capas(**{c: "falla"}), 1000, 200, 90.0, CFG)
        assert d.veredicto == "fragil" and f"motivo_{c}" in d.motivos, c


def test_moderado() -> None:
    assert decidir(capas(), 1000, 200, 50.0, CFG).veredicto == "moderado"  # 40-70 %
    d = decidir(capas(regimen="advertencia"), 1000, 200, 90.0, CFG)
    assert d.veredicto == "moderado" and "motivo_regimen" in d.motivos
    assert decidir(capas(), 299, 200, 90.0, CFG).veredicto == "moderado"  # 100-299 (ADR-0006)
    assert decidir(capas(), 1000, 59, 90.0, CFG).veredicto == "moderado"  # < 60 fuera
    assert decidir(capas(), 1000, 200, None, CFG).veredicto == "moderado"  # sin sensibilidad


def test_lo_que_no_aplica_no_cuenta() -> None:
    d = decidir(capas(pbo="no_aplica", beta="no_aplica"), 300, 60, 80, CFG)
    assert d.veredicto == "robusto"


def test_sin_multiactivo_el_techo_es_moderado() -> None:
    """Robusto pide sobrevivir en otros activos (ADR-0027): sin activos relacionados, no."""
    d = decidir(capas(multiactivo="no_aplica"), 1000, 200, 90.0, CFG)
    assert d.veredicto == "moderado" and "sin_multiactivo" in d.motivos


def test_el_rechazo_manda_sobre_la_fragilidad() -> None:
    d = decidir(capas(beta="falla", montecarlo="falla"), 1000, 200, 10.0, CFG)
    assert d.veredicto == "rechazado" and d.motivos == ["motivo_beta"]
