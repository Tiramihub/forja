"""La paridad de verdad, con el Strategy Tester (marca `mt5`; ADR-0009). Necesita el terminal
con una cuenta que entre en el servidor. Se lanza con `uv run pytest -m mt5` y MT5 cerrado."""

from datetime import date
from pathlib import Path

import pytest

from core.flujos.paridad import paridad_estrategia
from core.graph.migrar import cargar_fichero
from core.mql.terminal import hay_terminal
from core.mql.tester import ErrorTerminal, terminal_abierto
from core.trials.registro import Registro

pytestmark = [
    pytest.mark.mt5,
    pytest.mark.skipif(not hay_terminal(), reason="no hay MT5 en este PC"),
]

ESTRATEGIAS = Path(__file__).parent / "estrategias"
CUBIERTAS = sorted(f.stem for f in ESTRATEGIAS.glob("*.json"))
DESDE, HASTA = date(2024, 1, 1), date(2025, 12, 31)  # plan de la fase 3, §6: dos años


@pytest.mark.parametrize("nombre", CUBIERTAS)
def test_paridad(nombre: str, tmp_path: Path) -> None:
    if terminal_abierto():
        pytest.skip("MT5 está abierto: el tester lo arranca por línea de comandos")
    g = cargar_fichero(ESTRATEGIAS / f"{nombre}.json")
    with Registro(tmp_path / "forja.sqlite") as reg:
        try:
            p = paridad_estrategia(
                g, g.simbolo_por_defecto or "", DESDE, HASTA, raiz=tmp_path, registro=reg
            )
        except ErrorTerminal as e:
            if "cuenta" in str(e):
                pytest.skip(str(e))
            raise
    r = p.resultado
    assert r.n_mt5 > 0, "el tester no operó"
    assert r.pasa, (
        f"{r.pct_coincidencia:.1f} % de coincidencia, neto {r.neto_motor:.2f} frente a "
        f"{r.neto_mt5:.2f}. {r.primera_divergencia}"
    )
