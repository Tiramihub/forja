"""Generador MQL (§11, plan de la fase 3 §1, §2 y §10). Se escriben antes que el generador:
mientras `core.mql.generador` no exista, fallan. Van con `xfail(strict=True)`, así que la
CI sigue en verde y, en cuanto pasen, obligan a quitar la marca.

- **Determinismo.** El mismo grafo da el mismo código, byte a byte: dos veces, en otro
  proceso y con los nodos del JSON en otro orden.
- **Exportabilidad.** Un nodo no exportable para la exportación, con su lista.
- **Cabecera.** Lleva los hashes y el grafo, para la vuelta completa (`.mq5` → grafo →
  `.mq5`).
- **Instantáneas.** El código de las 20 estrategias de referencia queda en
  `tests/paridad/mq5/`. Con `FORJA_ACTUALIZAR_INSTANTANEAS=1` se reescriben: el cambio se ve
  en el diff y se revisa.
"""

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from core.graph.hash import hash_completo, hash_logica
from core.graph.migrar import cargar, cargar_fichero
from tests.calibration import estrategias as e

pytestmark = pytest.mark.xfail(reason="generador MQL de la fase 3 aún sin implementar", strict=True)

RAIZ = Path(__file__).resolve().parents[2]
ESTRATEGIAS = sorted((RAIZ / "tests" / "paridad" / "estrategias").glob("*.json"))
INSTANTANEAS = RAIZ / "tests" / "paridad" / "mq5"
ACTUALIZAR = os.environ.get("FORJA_ACTUALIZAR_INSTANTANEAS") == "1"


def generar(grafo: Any, lenguaje: str = "mql5") -> str:
    from core.mql.generador import generar as gen

    texto: str = gen(grafo, lenguaje=lenguaje)
    return texto


@pytest.mark.parametrize("lenguaje", ["mql5", "mql4"])
def test_determinista(lenguaje: str) -> None:
    g = cargar_fichero(ESTRATEGIAS[0])
    a = generar(g, lenguaje)
    assert a == generar(g, lenguaje)
    # En otro proceso, los mismos bytes.
    codigo = (
        "import sys; from pathlib import Path; from core.graph.migrar import cargar_fichero; "
        "from core.mql.generador import generar; "
        f"sys.stdout.buffer.write(generar(cargar_fichero(Path(r'{ESTRATEGIAS[0]}')), "
        f"lenguaje='{lenguaje}').encode('utf-8'))"
    )
    otro = subprocess.run(
        [sys.executable, "-c", codigo], capture_output=True, check=True, cwd=RAIZ
    ).stdout
    assert otro == a.encode("utf-8")


def test_el_orden_del_json_no_cambia_el_codigo() -> None:
    datos = json.loads(ESTRATEGIAS[6].read_text(encoding="utf-8"))
    al_reves = datos | {"nodos": list(reversed(datos["nodos"]))}
    assert generar(cargar(datos)) == generar(cargar(al_reves))


def test_un_nodo_no_exportable_para_la_exportacion() -> None:
    from core.mql.generador import ErrorExportacion

    with pytest.raises(ErrorExportacion, match=r"filtro\.azar"):
        generar(e.azar(0, "largo"))


def test_cabecera_y_vuelta_completa() -> None:
    from core.mql.generador import grafo_de_mq

    g = cargar_fichero(ESTRATEGIAS[10])
    texto = generar(g)
    assert hash_logica(g) in texto and hash_completo(g) in texto
    assert "Generado por Forja" in texto
    vuelta = grafo_de_mq(texto)
    assert hash_completo(vuelta) == hash_completo(g)
    assert generar(vuelta) == texto


def test_un_input_por_parametro() -> None:
    g = cargar_fichero(ESTRATEGIAS[1])
    texto = generar(g)
    for n in g.nodos:
        for p in n.params:
            assert "input " in texto and f"{n.id}_{p}" in texto, f"{n.id}.{p}"


@pytest.mark.parametrize("estrategia", ESTRATEGIAS, ids=lambda p: p.stem)
@pytest.mark.parametrize("lenguaje", ["mql5", "mql4"])
def test_instantaneas(estrategia: Path, lenguaje: str) -> None:
    texto = generar(cargar_fichero(estrategia), lenguaje)
    ruta = INSTANTANEAS / f"{estrategia.stem}.{'mq5' if lenguaje == 'mql5' else 'mq4'}"
    if ACTUALIZAR:
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_text(texto, encoding="utf-8", newline="\n")
    assert ruta.read_text(encoding="utf-8") == texto
