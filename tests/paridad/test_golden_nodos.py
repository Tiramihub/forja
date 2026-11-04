"""Golden de los nodos en MT5 (marca `mt5`; plan de la fase 3, §4). Pasa cada grafo de
`tests/paridad/familias/` por el tester en modo diagnóstico y lo compara con el motor.

Con `FORJA_ACTUALIZAR_GOLDEN=1` guarda lo medido en `tests/golden/datos/`, para que la CI lo
compare sin terminal (`tests/golden/test_golden_nodos.py`).
"""

import gzip
import os
from datetime import date
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from core.data.remuestreo import remuestrear
from core.data.tiempo import Calendario
from core.flujos.paridad import golden_nodos
from core.graph.migrar import cargar_fichero
from core.mql.terminal import hay_terminal
from core.mql.tester import terminal_abierto

pytestmark = [
    pytest.mark.mt5,
    pytest.mark.skipif(not hay_terminal(), reason="no hay MT5 en este PC"),
]

RAIZ = Path(__file__).resolve().parents[2]
FAMILIAS = sorted((Path(__file__).parent / "familias").glob("*.json"))
DATOS = RAIZ / "tests" / "golden" / "datos"
DESDE, HASTA = date(2025, 1, 1), date(2025, 6, 30)
ACTUALIZAR = os.environ.get("FORJA_ACTUALIZAR_GOLDEN") == "1"
BASE_GOLDEN = "M15"  # la CI no necesita el M1: los días y los timeframes superiores salen igual


def _guardar(nombre: str, g: object, resultado: object, simbolo: str) -> None:
    DATOS.mkdir(parents=True, exist_ok=True)
    columnas = sorted(resultado.mt5)  # type: ignore[attr-defined]
    with gzip.GzipFile(DATOS / f"nodos_{nombre}.csv.gz", "wb", mtime=0) as f:
        f.write(("ts," + ",".join(columnas) + "\n").encode("ascii"))
        for k, t in enumerate(resultado.ts):  # type: ignore[attr-defined]
            valores = [repr(float(resultado.mt5[c][k])) for c in columnas]  # type: ignore[attr-defined]
            f.write((str(int(t)) + "," + ",".join(valores) + "\n").encode("ascii"))
    barras = DATOS / f"barras_{simbolo}_{BASE_GOLDEN}.parquet"
    ficha = resultado.ficha  # type: ignore[attr-defined]
    calendario = Calendario(ficha.zona_sesion, ficha.cierre_diario)
    tabla: pa.Table = remuestrear(
        resultado.tabla,  # type: ignore[attr-defined]
        "M1",
        BASE_GOLDEN,
        calendario,
    ).tabla
    ts = tabla.column("ts").to_numpy()
    desde = int(resultado.ts[0]) - 200 * 86_400 * 10**9  # type: ignore[attr-defined]
    pq.write_table(tabla.filter(pa.array(ts >= desde)), barras, compression="zstd")
    (DATOS / f"ficha_{simbolo}.json").write_text(ficha.model_dump_json(indent=2), encoding="utf-8")


@pytest.mark.parametrize("fichero", FAMILIAS, ids=lambda f: f.stem)
def test_familia(fichero: Path, tmp_path: Path) -> None:
    if terminal_abierto():
        pytest.skip("MT5 está abierto: el tester lo arranca por línea de comandos")
    g = cargar_fichero(fichero)
    simbolo = g.simbolo_por_defecto or "XAUUSD"
    r = golden_nodos(g, simbolo, DESDE, HASTA, raiz=tmp_path)
    assert len(r.ts) > 100, "el tester casi no dio barras"
    if ACTUALIZAR and not r.divergencias:
        _guardar(fichero.stem, g, r, simbolo)
    assert not r.divergencias, "\n".join(f"{k}: {v}" for k, v in r.divergencias.items())
