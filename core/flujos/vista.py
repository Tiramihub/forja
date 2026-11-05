"""El mercado que ve el lienzo: los datos del almacén hasta el corte del holdout (ADR-0037).

La vista previa y el Flow Heatmap trabajan sobre este mercado. Nunca ven una barra posterior al
corte, y no registran pruebas (ADR-0036). Lo único que pueden escribir en el registro es el corte
del activo, si aún no lo tenía, igual que el primer backtest.
"""

from core.data.almacen import Almacen
from core.data.ficha import fichas_ejemplo
from core.data.remuestreo import TF_NS
from core.engine.mercado import Mercado, construir
from core.flujos.backtest import (
    ErrorBacktest,
    a_ns,
    asegurar_corte,
    elegir_dataset,
    serie_conversion,
)
from core.trials.registro import Registro
from core.validate.particion import recortar


def mercado_para_lienzo(
    almacen: Almacen,
    registro: Registro,
    simbolo: str,
    tf: str,
    dataset_id: str | None = None,
) -> tuple[Mercado, int]:
    """(mercado hasta el corte, corte en ns)."""
    ficha = fichas_ejemplo().get(simbolo)
    if ficha is None:
        raise ErrorBacktest(f"no hay ficha de símbolo para {simbolo}")
    ds = elegir_dataset(almacen, simbolo, dataset_id)
    tf_base = almacen.tf_base(ds, simbolo)
    tabla = almacen.leer(ds.dataset_id, simbolo, tf_base)
    ts = tabla.column("ts").to_numpy()
    corte = a_ns(asegurar_corte(registro, simbolo, tf_base, ts))
    tabla = recortar(tabla, int(ts[0]), corte, TF_NS[tf_base])
    if tabla.num_rows == 0:
        raise ErrorBacktest(f"{simbolo} no tiene barras antes del corte del holdout")
    m = construir(
        tabla, tf_base, tf, ficha, conversion=serie_conversion(almacen, ficha),
        dataset_id=ds.dataset_id,
    )  # fmt: skip
    return m, corte
