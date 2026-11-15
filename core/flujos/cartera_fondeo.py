"""La cartera para el challenge (plan de la fase 12, §3, ADR-0058).

Una ventaja pequeña rara vez pasa sola un challenge: el drawdown la tumba antes del objetivo. Varias
que no se mueven a la vez lo suavizan. Aquí:

1. Cada miembro es una **validación** (su carpeta `validacion-…`): la combinación elegida, su
   veredicto, su activo y su temporalidad. Corre con el motor en su **tramo de prueba** (antes del
   holdout), con el capital del perfil.
2. Se juntan por días del bróker (`juntar_dias`, que suma lo peor de cada día como si coincidiera:
   lo prudente) y se mide la **correlación** de lo que mueve cada una al cierre del día.
3. Las combinaciones de 2 a 4 con todas las correlaciones por debajo de `CORR_MAX` se simulan como
   una sola cuenta, con el ajuste del riesgo (el mismo factor para todas), y pasan el **criterio de
   fondeo** (`core/flujos/fondeo.py`). Cada cartera evaluada queda en el registro de pruebas.

El riesgo de la cartera se ajusta escalando sus días (sin el redondeo del lote): es una
aproximación, y el informe lo dice. La demo en MT5 es la que lo confirma.
"""

import json
from dataclasses import asdict, dataclass, field
from itertools import combinations
from pathlib import Path
from typing import Any

import numpy as np

from core.canonico import sha256_canonico
from core.data.almacen import Almacen
from core.engine.motor import Config
from core.flujos.backtest import a_ns, costes_de
from core.flujos.fondeo import VEREDICTOS_VALIDOS, criterio
from core.flujos.propfirm import FACTORES, _dias, entradas_abiertas, operabilidad
from core.flujos.quantlab import _escribir, _limpio, mercado_hasta_corte
from core.graph.hash import hash_logica
from core.graph.migrar import cargar_fichero
from core.propfirm import Dias, PerfilProp, ajustar, ids_de_dias, juntar_dias, mejor
from core.trials.registro import Prueba, Registro
from core.validate.particion import Particion

CORR_MAX = 0.3
TAMANOS = (2, 3, 4)
MAX_MIEMBROS = 12  # con más, las combinaciones se disparan: entran las de más días operados


@dataclass
class Miembro:
    carpeta: str  # la validación, relativa al almacén
    simbolo: str
    tf: str
    veredicto: str
    reducida: bool
    hash_logica: str
    ids: np.ndarray = field(repr=False)
    dias: Dias = field(repr=False)
    operabilidad: dict[str, Any] = field(default_factory=dict)  # con el capital del perfil


@dataclass
class ResultadoCartera:
    carpeta: Path
    datos: dict[str, Any]
    avisos: list[str] = field(default_factory=list)


def miembro(
    validacion: Path, perfil: PerfilProp, *, almacen: Almacen, registro: Registro
) -> Miembro:
    """Los días de una estrategia validada en su tramo de prueba, con el capital del perfil."""
    carpeta = Path(validacion).resolve()
    inf = json.loads((carpeta / "informe.json").read_text(encoding="utf-8"))
    g = cargar_fichero(carpeta / "estrategia.json")
    s, tf = inf["simbolo"], inf["tf"]
    m, _, _, corte, _ = mercado_hasta_corte(s, tf, almacen, registro, inf.get("dataset_id"))
    desde = Particion.calcular(int(m.base.ts[0]), a_ns(corte)).corte_is
    cfg = Config(capital=perfil.capital, apalancamiento=perfil.apalancamiento,
                 operar_desde_ns=desde)  # fmt: skip
    d, r = _dias(g, m, cfg, desde)
    sel = m.barra.ts >= desde
    return Miembro(
        carpeta=carpeta.relative_to(almacen.raiz.resolve()).as_posix(),
        simbolo=s,
        tf=tf,
        veredicto=inf["veredicto"],
        reducida=bool(inf.get("config", {}).get("reducida", False)),
        hash_logica=hash_logica(g),
        ids=ids_de_dias(m.barra.dia[sel]),
        dias=d,
        operabilidad=operabilidad(r.descartes, entradas_abiertas(r.operaciones)),
    )


def correlacion(a: Miembro, b: Miembro) -> float:
    """La correlación de lo que mueve cada una al cierre de los días que tienen las dos."""
    comunes = np.intersect1d(a.ids, b.ids)
    if len(comunes) < 20:
        return float("nan")
    x = a.dias.cierre[np.searchsorted(a.ids, comunes)]
    y = b.dias.cierre[np.searchsorted(b.ids, comunes)]
    if x.std() == 0 or y.std() == 0:
        return float("nan")
    return float(np.corrcoef(x, y)[0, 1])


def cartera_fondeo(
    validaciones: list[Path],
    perfil: PerfilProp,
    *,
    almacen: Almacen,
    registro: Registro,
    simulaciones: int = 5000,
    semilla: int = 0,
    factores: list[float] | None = None,
) -> ResultadoCartera:
    factores = sorted(set(factores or FACTORES) | {1.0})
    avisos: list[str] = []
    miembros: list[Miembro] = []
    for v in validaciones:
        try:
            miembros.append(miembro(v, perfil, almacen=almacen, registro=registro))
        except (OSError, KeyError, ValueError) as e:
            avisos.append(f"{Path(v).name}: no entra ({e}).")
    for x in miembros:
        o = x.operabilidad
        if o and not o["operable"]:
            avisos.append(
                f"{Path(x.carpeta).name} ({x.simbolo} {x.tf}) no es operable con "
                f"{perfil.capital:g} de capital y los lotes de la ficha: se pierde el "
                f"{100 * o['fraccion_perdida']:.1f} % de sus entradas por lote mínimo o margen. "
                "Ninguna cartera con ella sale apta."
            )
    validos = [x for x in miembros if x.veredicto in VEREDICTOS_VALIDOS]
    if len(validos) < len(miembros):
        avisos.append(f"{len(miembros) - len(validos)} validaciones no son robustas ni moderadas: "
                      "no entran en las carteras.")  # fmt: skip
    if len(validos) > MAX_MIEMBROS:
        validos = sorted(validos, key=lambda x: -int(x.dias.operado.sum()))[:MAX_MIEMBROS]
        avisos.append(f"Solo entran las {MAX_MIEMBROS} con más días operados.")
    corr = {(a.carpeta, b.carpeta): correlacion(a, b) for a, b in combinations(validos, 2)}

    def baja(grupo: tuple[Miembro, ...]) -> bool:
        return all(
            np.isfinite(c := corr[(a.carpeta, b.carpeta)]) and abs(c) < CORR_MAX
            for a, b in combinations(grupo, 2)
        )

    clave = {"miembros": sorted(x.carpeta for x in miembros), "perfil": perfil.model_dump(),
             "semilla": semilla, "simulaciones": simulaciones, "factores": factores}  # fmt: skip
    rel = Path("resultados") / f"cartera-{sha256_canonico(clave)[:16]}"
    perfil_hash = sha256_canonico(perfil.model_dump())
    carteras: list[dict[str, Any]] = []
    pruebas: list[Prueba] = []
    for k in TAMANOS:
        for grupo in combinations(validos, k):
            if not baja(grupo):
                continue
            try:
                _ids, d = juntar_dias([(x.ids, x.dias) for x in grupo])
            except ValueError:
                continue
            if d.n < 20:
                continue
            sims = ajustar(d, perfil, factores, simulaciones=simulaciones, semilla=semilla)
            elegido = mejor(sims)
            conf = asdict(elegido)
            oper = {"operable": all(x.operabilidad.get("operable", True) for x in grupo)}
            crit = criterio("robusto", any(x.reducida for x in grupo), conf, 0, None, perfil, oper)
            nombre = sha256_canonico(sorted(x.hash_logica for x in grupo))
            carteras.append({
                "miembros": [x.carpeta for x in grupo],
                "activos": [f"{x.simbolo} {x.tf}" for x in grupo],
                "dias": d.n,
                "confirmado": conf,
                "operabilidad": [x.operabilidad for x in grupo],
                "criterio": crit,
            })  # fmt: skip
            pruebas.append(
                Prueba(
                    hash_logica=nombre,
                    hash_familia=sha256_canonico({"cartera_fondeo": perfil_hash}),
                    dataset_id="cartera",
                    simbolo=",".join(sorted(x.simbolo for x in grupo)),
                    timeframe=",".join(sorted({x.tf for x in grupo})),
                    tramo="oos",
                    tipo="propfirm",
                    params={
                        "cartera.miembros": len(grupo),
                        "propfirm.factor_riesgo": elegido.factor_riesgo,
                        "propfirm.perfil": perfil_hash,
                    },
                    costes_hash=costes_de_cartera(grupo),
                    semilla=semilla,
                    metricas=_limpio({"p_pasar": elegido.p_pasar, "apta": crit["apta"]}),
                    manifiesto_ruta=(rel / "cartera.json").as_posix(),
                )
            )
    carteras.sort(key=lambda c: (not c["criterio"]["apta"], -c["confirmado"]["p_pasar"]))
    if pruebas:
        registro.registrar_varias(pruebas)
    avisos.append("El riesgo de cada cartera se ajusta escalando sus días, sin el redondeo del "
                  "lote: la demo en MT5 es la que lo confirma.")  # fmt: skip
    carpeta = almacen.raiz / rel
    carpeta.mkdir(parents=True, exist_ok=True)
    datos = _limpio(
        {
            "modo": "cartera_fondeo",
            "perfil": perfil.model_dump(),
            "miembros": [
                {
                    "carpeta": x.carpeta,
                    "simbolo": x.simbolo,
                    "tf": x.tf,
                    "veredicto": x.veredicto,
                    "dias": x.dias.n,
                    "dias_operados": int(x.dias.operado.sum()),
                    "operabilidad": x.operabilidad,
                }
                for x in miembros
            ],
            "correlaciones": [
                {"a": a, "b": b, "correlacion": c} for (a, b), c in sorted(corr.items())
            ],
            "corr_max": CORR_MAX,
            "carteras": carteras,
            "aptas": sum(c["criterio"]["apta"] for c in carteras),
            "avisos": avisos,
        }
    )
    _escribir(carpeta, "cartera.json", datos)
    return ResultadoCartera(carpeta, datos, avisos)


def costes_de_cartera(grupo: tuple[Miembro, ...]) -> str:
    """Una huella de los costes de los miembros (cada uno con su ficha)."""
    from core.data.ficha import fichas_ejemplo

    fichas = fichas_ejemplo()
    return sha256_canonico(sorted(costes_de(fichas[x.simbolo], Config()).hash for x in grupo))
