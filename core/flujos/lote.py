"""Flujo de `forja validar-lote` (plan de la Fase 2 §5), reutilizable por la API.

- **Qué hace.** Corre la suite por cada pareja estrategia × activo, en paralelo por
  procesos. Cada pareja deja su propia carpeta de validación y sus pruebas en el registro.
- **Determinismo.** Las parejas de una familia comparten su N, así que van en serie y en el
  orden del lote. Solo las familias distintas van en paralelo: el resultado es el mismo con
  1 o con N procesos.
- **Multiactivo.** El de cada pareja usa los demás activos del lote.
- **Cortes.** Los del holdout se fijan antes de repartir el trabajo, uno por activo. Así dos
  procesos no compiten por fijar el mismo.
- **Salida** (`resultados/lote-<clave>/`):
  - `lote.json`, con los veredictos;
  - `reporte.html`, con el mapa de supervivencia estrategia × activo.
"""

import json
import os
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from core.canonico import sha256_canonico
from core.data.almacen import Almacen
from core.flujos.backtest import asegurar_corte, elegir_dataset
from core.flujos.validar import validar_en_almacen
from core.graph.hash import hash_familia
from core.graph.migrar import cargar_fichero
from core.reportes.validacion import generar_lote
from core.trials.registro import Registro
from core.validate.config import ConfigValidacion

_HILOS = ("POLARS_MAX_THREADS", "OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")


@dataclass(frozen=True)
class Pareja:
    estrategia: str
    simbolo: str
    veredicto: str | None  # None si falló
    motivos: list[str]
    carpeta: str | None  # relativa al almacén
    error: str | None = None


@dataclass
class Lote:
    carpeta: Path
    parejas: list[Pareja]


def _una(trabajo: dict[str, Any]) -> Pareja:
    almacen = Almacen(Path(trabajo["almacen"]))
    ruta = Path(trabajo["estrategia"])
    try:
        with Registro(Path(trabajo["registro"])) as reg:
            v = validar_en_almacen(
                ruta,
                trabajo["simbolo"],
                trabajo["tf"],
                almacen=almacen,
                registro=reg,
                config=ConfigValidacion.model_validate(trabajo["config"]),
                semilla=trabajo["semilla"],
                activos=trabajo["activos"],
                base=Path(trabajo["base"]),
            )
        carpeta = v.carpeta.relative_to(almacen.raiz).as_posix()
        return Pareja(ruta.name, trabajo["simbolo"], v.veredicto, v.informe.motivos, carpeta)
    except Exception as e:  # una pareja que falla no tumba el lote: queda anotada
        return Pareja(ruta.name, trabajo["simbolo"], None, [], None, f"{type(e).__name__}: {e}")


def _tanda(trabajos: list[dict[str, Any]]) -> list[Pareja]:
    return [_una(t) for t in trabajos]


def _iniciar() -> None:
    for v in _HILOS:
        os.environ[v] = "1"


def validar_lote(
    estrategias: list[Path],
    simbolos: list[str],
    tf: str | None,
    *,
    almacen: Almacen,
    registro_ruta: Path | None = None,
    config: ConfigValidacion | None = None,
    semilla: int = 0,
    procesos: int = 1,
    base: Path | None = None,
) -> Lote:
    cfg = config or ConfigValidacion()
    registro_ruta = registro_ruta or almacen.raiz / "forja.sqlite"
    with Registro(registro_ruta) as reg:
        for s in simbolos:
            ds = elegir_dataset(almacen, s, None)
            tf_base = almacen.tf_base(ds, s)
            ts = almacen.leer(ds.dataset_id, s, tf_base).column("ts").to_numpy()
            asegurar_corte(reg, s, tf_base, ts)
    trabajos = [
        {
            "almacen": str(almacen.raiz),
            "registro": str(registro_ruta),
            "estrategia": str(e.resolve()),
            "simbolo": s,
            "tf": tf,
            "config": cfg.model_dump(mode="json"),
            "semilla": semilla,
            "activos": [x for x in simbolos if x != s],
            "base": str((base or Path.cwd()).resolve()),
        }
        for e in estrategias
        for s in simbolos
    ]
    # Las parejas de una misma familia comparten su N en el registro: cada una ve las que
    # se validaron antes. Para que el resultado no dependa del orden de los procesos, cada
    # familia va en serie y en el orden del lote, y las familias distintas, en paralelo.
    familias: dict[str, list[int]] = {}
    for i, t in enumerate(trabajos):
        familia = hash_familia(cargar_fichero(Path(str(t["estrategia"]))))
        familias.setdefault(familia, []).append(i)
    tandas = [[trabajos[i] for i in idx] for idx in familias.values()]
    if procesos <= 1 or len(tandas) == 1:
        resultados = [_tanda(t) for t in tandas]
    else:
        with ProcessPoolExecutor(max_workers=procesos, initializer=_iniciar) as grupo:
            resultados = list(grupo.map(_tanda, tandas))
    por_indice = {
        i: p
        for idx, res in zip(familias.values(), resultados, strict=True)
        for i, p in zip(idx, res, strict=True)
    }
    parejas = [por_indice[i] for i in range(len(trabajos))]

    clave = sha256_canonico(
        [{k: t[k] for k in ("estrategia", "simbolo", "tf", "config", "semilla")} for t in trabajos]
    )
    carpeta = almacen.raiz / "resultados" / f"lote-{clave[:16]}"
    carpeta.mkdir(parents=True, exist_ok=True)
    datos = {
        "tf": tf,
        "simbolos": simbolos,
        "estrategias": [e.name for e in estrategias],
        "parejas": [asdict(p) for p in parejas],
    }
    (carpeta / "lote.json").write_text(
        json.dumps(datos, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    (carpeta / "reporte.html").write_text(generar_lote(datos), encoding="utf-8")
    return Lote(carpeta, parejas)
