"""Camino común de todo lo que entra al almacén: calidad, dataset inmutable, catálogo y
corte del holdout (ADR-0003). Lo usan `forja datos importar` y `forja datos descargar`, para
que lo descargado pase por el mismo camino que lo importado (ADR-0023)."""

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from core.data.almacen import Almacen, DatasetExistente
from core.data.calidad import informe_calidad
from core.data.ficha import FichaSimbolo, fichas_ejemplo
from core.data.formato import hash_contenido
from core.data.importar import Importado
from core.data.remuestreo import TF_NS
from core.data.tiempo import Calendario
from core.flujos.backtest import asegurar_corte
from core.trials.registro import Registro


@dataclass
class Guardado:
    dataset_id: str
    ya_existia: bool
    filas: int
    desde: str
    hasta: str
    corte: str
    calidad: dict[str, Any]


def ficha_de(simbolo: str, fichas: dict[str, FichaSimbolo] | None = None) -> FichaSimbolo | None:
    return (fichas if fichas is not None else fichas_ejemplo()).get(simbolo)


def guardar_importado(
    r: Importado,
    simbolo: str,
    tf: str,
    *,
    fuente: str,
    nota: str,
    raiz_almacen: Path,
    ficha: FichaSimbolo | None = None,
) -> Guardado:
    """Calidad, `Almacen.escribir`, catálogo y corte del holdout. Si el contenido ya está en
    el almacén no escribe nada y lo dice en `ya_existia`."""
    ficha = ficha or ficha_de(simbolo)
    cal = Calendario(ficha.zona_sesion, ficha.cierre_diario) if ficha else Calendario()
    calidad = informe_calidad(
        r.tabla, paso_ns=TF_NS[tf], calendario=cal, punto=ficha.punto if ficha else None
    )
    calidad.update(r.informe)
    almacen = Almacen(raiz_almacen)
    ts = r.tabla.column("ts").to_numpy()
    try:
        m = almacen.escribir(
            {(simbolo, tf): r.tabla},
            fuente=fuente,
            origen=r.origen,
            calidad={f"{simbolo}/{tf}": calidad},
            nota=nota,
        )
        dataset_id, ya, desde, hasta, filas = m.dataset_id, False, m.desde, m.hasta, m.filas
        almacen.actualizar_catalogo()
    except DatasetExistente:
        dataset_id, ya = hash_contenido({(simbolo, tf): r.tabla})[:16], True
        m2 = almacen.manifiesto(dataset_id)
        desde, hasta, filas = m2.desde, m2.hasta, m2.filas
    # El corte del holdout se fija al registrar el primer dataset del activo (ADR-0003).
    with Registro(almacen.raiz / "forja.sqlite") as registro:
        corte = asegurar_corte(registro, simbolo, tf, ts)
    return Guardado(dataset_id, ya, filas, desde, hasta, corte, calidad)
