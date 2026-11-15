"""Calibración de la fase 13 (plan, §4): cada una de las estrategias registradas, con su misma
estructura, sobre un paseo aleatorio (sin ninguna ventaja) sale «no apta». Si la medida de fondeo
se inventara ventajas, aquí saldría alguna apta."""

from pathlib import Path

import pytest

from core.data.almacen import Almacen
from core.flujos.fondeo import fondeo
from core.propfirm import Fase, PerfilProp
from core.trials.registro import Registro
from core.validate.config import ConfigValidacion
from core.validate.sinteticas import serie_sintetica

RAIZ = Path(__file__).resolve().parents[2]
ESTRATEGIAS = RAIZ / "docs" / "fondeo" / "estrategias"
PERFIL = PerfilProp(nombre="genérico", capital=100_000.0,
                    fases=[Fase(objetivo_pct=8.0, dias_min=4), Fase(objetivo_pct=5.0, dias_min=4)],
                    perdida_diaria_pct=5.0, perdida_total_pct=10.0, tarifa=500.0)  # fmt: skip
CFG = ConfigValidacion.rapida().model_copy(update={"reducida": False})
TF_BASE = {"M5": "M5", "M15": "M15", "D1": "M15"}


@pytest.mark.parametrize(
    "nombre",
    ["orb-indices-eeuu", "orb-indices-europa", "rsi2-indices", "rango-asiatico-oro",
     "deriva-nocturna", "cambio-de-mes"],
)  # fmt: skip
def test_sin_ventaja_no_es_apta(nombre: str, tmp_path: Path) -> None:
    from core.graph.migrar import cargar_fichero

    ruta = ESTRATEGIAS / f"{nombre}.json"
    tf = cargar_fichero(ruta).timeframe
    base = TF_BASE[tf]
    dias = 700 if base == "M5" else 4 * 260
    t = serie_sintetica(dias=dias, semilla=13, tf=base, vol_diaria=0.01)
    a = Almacen(tmp_path / "almacen")
    a.escribir({("XAUUSD", base): t}, fuente="dukascopy")
    with Registro(a.raiz / "forja.sqlite") as reg:
        r = fondeo(ruta, "XAUUSD", PERFIL, almacen=a, registro=reg, config=CFG, simulaciones=300)
        assert reg.aperturas("XAUUSD") == 0
    assert r.datos["validacion"]["lotes"] == "exactos"
    assert not r.datos["criterio"]["apta"], r.datos["criterio"]
