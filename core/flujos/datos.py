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


# --- lo que lee la pantalla de datos (plan de la Fase 4, paso 7) --------------------------
#
# Solo lee. El holdout se cuenta pero no se enseña (ADR-0037): de las barras posteriores al corte
# sale cuántas hay, nunca sus precios.


def barras_por_corte(
    almacen: Almacen, dataset_id: str, simbolo: str, tf: str, corte: str | None
) -> tuple[int, int]:
    """(barras antes del corte, barras del holdout), con la regla del motor (`recortar`): una
    barra es anterior si termina en el corte o antes. Los años lejanos se cuentan con los
    metadatos del Parquet; solo se leen el año del corte y el anterior, y solo su tiempo."""
    import pyarrow.parquet as pq

    from core.flujos.backtest import a_ns

    carpeta = almacen.ruta(dataset_id) / simbolo / tf
    ficheros = sorted(carpeta.glob("*.parquet"), key=lambda p: int(p.stem))
    if corte is None:
        return sum(pq.ParquetFile(f).metadata.num_rows for f in ficheros), 0
    corte_ns = a_ns(corte)
    anio = int(corte[:4])
    antes = despues = 0
    for f in ficheros:
        n = pq.ParquetFile(f).metadata.num_rows
        if int(f.stem) < anio - 1:
            antes += n
        elif int(f.stem) > anio:
            despues += n
        else:
            ts = pq.read_table(f, columns=["ts"]).column("ts").to_numpy()
            d = int((ts + TF_NS[tf] > corte_ns).sum())
            antes, despues = antes + n - d, despues + d
    return antes, despues


def catalogo_almacen(almacen: Almacen, registro: Registro) -> list[dict[str, Any]]:
    """Cada símbolo del almacén con sus datasets, su ficha, su clase y el corte del holdout."""
    fichas = fichas_ejemplo()
    por_simbolo: dict[str, list[Any]] = {}
    for m in almacen.listar():
        for s in m.simbolos:
            por_simbolo.setdefault(s, []).append(m)
    salida = []
    for s in sorted(por_simbolo):
        f = fichas.get(s)
        ds = sorted(por_simbolo[s], key=lambda m: m.creado)
        salida.append(
            {
                "simbolo": s,
                "clase": None if f is None else f.clase,
                "ficha": f is not None,
                "corte": registro.corte(s),
                "aperturas_holdout": registro.aperturas(s),
                "datasets": [
                    {
                        "dataset_id": m.dataset_id,
                        "fuente": m.fuente,
                        "timeframes": list(m.timeframes),
                        "desde": m.desde,
                        "hasta": m.hasta,
                        "filas": m.filas,
                        "creado": m.creado,
                        "nota": m.nota,
                        "padre": m.padre,
                    }
                    for m in ds
                ],
            }
        )
    return salida


def detalle_simbolo(almacen: Almacen, registro: Registro, simbolo: str) -> dict[str, Any]:
    """La ficha y los costes del símbolo, y por cada partición de sus datasets el reporte de
    calidad y las barras antes y después del corte. KeyError si no hay datos del símbolo."""
    from core.data.ficha import hash_ficha

    simbolo = simbolo.upper()
    ms = [m for m in almacen.listar() if simbolo in m.simbolos]
    if not ms:
        raise KeyError(f"no hay datos de {simbolo} en el almacén")
    f = fichas_ejemplo().get(simbolo)
    corte = registro.corte(simbolo)
    particiones = []
    for m in sorted(ms, key=lambda m: m.creado):
        calidad = almacen.calidad(m.dataset_id)
        for tf in m.timeframes:
            if not (almacen.ruta(m.dataset_id) / simbolo / tf).is_dir():
                continue
            antes, holdout = barras_por_corte(almacen, m.dataset_id, simbolo, tf, corte)
            particiones.append(
                {
                    "dataset_id": m.dataset_id,
                    "fuente": m.fuente,
                    "timeframe": tf,
                    "nota": m.nota,
                    "barras_antes_del_corte": antes,
                    "barras_holdout": holdout,
                    "calidad": calidad.get(f"{simbolo}/{tf}"),
                }
            )
    return {
        "simbolo": simbolo,
        "ficha": None if f is None else {**f.model_dump(mode="json"), "hash": hash_ficha(f)},
        "corte": corte,
        "aperturas_holdout": registro.aperturas(simbolo),
        "particiones": particiones,
    }


def mercados_descarga(almacen: Almacen) -> list[dict[str, Any]]:
    """El catálogo de mercados que se pueden descargar, con si ya están en el almacén."""
    from core.data.descargar.catalogo import cargar
    from core.flujos.descarga import PREFIJO_NOTA
    from core.flujos.descarga import TF as TF_DESCARGA

    bajados = {
        m.simbolos[0]
        for m in almacen.listar()
        if len(m.simbolos) == 1
        and m.timeframes == [TF_DESCARGA]
        and (m.nota or "").startswith(PREFIJO_NOTA)
    }
    return [
        {
            "simbolo": m.simbolo,
            "fuente": m.fuente,
            "clase": m.clase,
            "prioridad": m.prioridad,
            "descripcion": m.descripcion,
            "desde": m.desde,
            "descargado": m.simbolo in bajados,
        }
        for m in cargar().mercados
    ]


def ultimas_descargas(raiz_almacen: Path, n: int = 50) -> list[dict[str, Any]]:
    """Las últimas líneas de `descargas/registro.jsonl`, la más reciente primero."""
    import json

    ruta = raiz_almacen / "descargas" / "registro.jsonl"
    if not ruta.is_file():
        return []
    salida = []
    for linea in ruta.read_text(encoding="utf-8").splitlines()[-n:]:
        try:
            salida.append(json.loads(linea))
        except ValueError:
            continue
    return salida[::-1]
