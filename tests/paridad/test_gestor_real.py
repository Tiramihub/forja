"""Un gestor en el Strategy Tester (marca `mt5`; plan de la fase 3 §9).

En el tester nadie abre a mano, así que el EA de la prueba abre con el mágico 0 en la barra
siguiente a la primera de cada día, sin stop. Lo demás es del gestor. Se compara con el motor sobre
la estrategia equivalente: la misma entrada, con las mismas salidas como nodos `salida.*`.
"""

from datetime import date
from pathlib import Path
from typing import Any

import pytest

from core.flujos.paridad import paridad_estrategia
from core.graph.migrar import cargar
from core.mql.generador import generar
from core.mql.terminal import hay_terminal
from core.mql.tester import terminal_abierto
from core.trials.registro import Registro

pytestmark = [
    pytest.mark.mt5,
    pytest.mark.skipif(not hay_terminal(), reason="no hay MT5 en este PC"),
]

DESDE, HASTA = date(2025, 1, 1), date(2025, 6, 30)


def _v(x: Any) -> dict[str, Any]:
    return {"valor": x}


def _gestor(id_: str, nodos: list[dict[str, Any]]) -> Any:
    return cargar(
        {
            "schema_version": "1.1",
            "id": id_,
            "nombre": id_,
            "simbolo_por_defecto": "XAUUSD",
            "timeframe": "H1",
            "nodos": nodos,
        }
    )


def _equivalente(id_: str, direccion: str, salidas: list[dict[str, Any]]) -> Any:
    return cargar(
        {
            "schema_version": "1.1",
            "id": id_,
            "nombre": id_,
            "simbolo_por_defecto": "XAUUSD",
            "timeframe": "H1",
            "nodos": [
                {"id": "primera", "tipo": "logica.primera_barra_dia"},
                {
                    "id": "entra",
                    "tipo": "orden.mercado",
                    "entradas": {"senal": "primera"},
                    "params": {"direccion": _v(direccion)},
                },
                {
                    "id": "riesgo",
                    "tipo": "riesgo.lote_fijo",
                    "entradas": {"orden": "entra"},
                    "params": {"lotes": _v(0.01)},
                },
                *salidas,
            ],
        }
    )


CASOS = {
    "stop_objetivo_be_parcial": (
        [
            ("gestion.stop", {"distancia": _v(10.0), "unidad": _v("precio")}),
            ("gestion.objetivo", {"distancia": _v(30.0), "unidad": _v("precio")}),
            ("gestion.breakeven", {"activar_r": _v(1.0), "margen_r": _v(0.1)}),
        ],
        [
            ("salida.stop_fijo", {"distancia": _v(10.0), "unidad": _v("precio")}),
            ("salida.objetivo_fijo", {"distancia": _v(30.0), "unidad": _v("precio")}),
            ("salida.breakeven", {"activar_r": _v(1.0), "margen_r": _v(0.1)}),
        ],
    ),
    "stop_trailing": (
        [
            ("gestion.stop", {"distancia": _v(10.0), "unidad": _v("precio")}),
            ("gestion.trailing", {"multiplo": _v(2.0), "periodo_atr": _v(14)}),
        ],
        [
            ("salida.stop_fijo", {"distancia": _v(10.0), "unidad": _v("precio")}),
            ("salida.trailing_atr", {"multiplo": _v(2.0), "periodo_atr": _v(14)}),
        ],
    ),
}


@pytest.mark.parametrize("caso", sorted(CASOS))
@pytest.mark.parametrize(("direccion", "sentido"), [("largo", 1), ("corto", -1)])
def test_gestor_como_el_motor(caso: str, direccion: str, sentido: int, tmp_path: Path) -> None:
    if terminal_abierto():
        pytest.skip("MT5 está abierto: el tester lo arranca por línea de comandos")
    gestion, salidas = CASOS[caso]
    gestor = _gestor(
        f"gestor-{caso}-{direccion}".replace("_", "-"),
        [{"id": f"g{k}", "tipo": t, "params": p} for k, (t, p) in enumerate(gestion)],
    )
    motor = _equivalente(
        f"eq-{caso}-{direccion}".replace("_", "-"),
        direccion,
        [
            {"id": f"s{k}", "tipo": t, "entradas": {"orden": "entra"}, "params": p}
            for k, (t, p) in enumerate(salidas)
        ],
    )
    codigo = generar(gestor, auxiliar={"magico": 0, "sentido": sentido, "lotes": 0.01})
    with Registro(tmp_path / "forja.sqlite") as reg:
        p = paridad_estrategia(
            motor, "XAUUSD", DESDE, HASTA, raiz=tmp_path, registro=reg, ea=(gestor.id, codigo)
        )
    r = p.resultado
    assert r.n_mt5 > 0, "el tester no operó"
    assert r.pasa, (
        f"{r.pct_coincidencia:.1f} % de coincidencia, neto {r.neto_motor:.2f} frente a "
        f"{r.neto_mt5:.2f}. {r.primera_divergencia}"
    )
