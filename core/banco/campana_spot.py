"""La campaña spot de la fase 17: la parte pura (plan §2 a §6, ADR-0063). Sin almacén, sin motor y
sin ficheros de datos: la matriz fijada de antemano, la medida ligera que se guarda de cada
combinación, el descubrimiento (filtros, Benjamini-Hochberg y propuesta de cartera), la elección de
Adrián con su sello y la comprobación de que está en un commit, y las puertas P1-a y P1-b. El flujo
con el almacén, el registro y los trabajadores está en `core/flujos/spot_campana.py`.

**La matriz** (`construir_matriz`) es la lista fija de las 416 combinaciones (8 activos × 13
entradas × 2 lados × 2 salidas) con el hash de cada grafo, los tramos de cada activo, la marca «ya
mirada» de las 52 combinaciones de las 8 parejas activo-familia de `docs/objetivo-1m/numeros.md`
(versión 2) y **todos los parámetros que fija el registro previo** (semillas, capital de la cuenta,
redondeo de lote, volatilidad objetivo, perfil de la empresa, calibración...). Se escribe una vez,
con su hash; el resto de pasos leen de ella y nada más: no hay otra fuente de parámetros.

**Sellos.** Cada JSON que enlaza un paso con el siguiente (matriz, descubrimiento, elección) lleva
su `hash`: el sha256 canónico de todo lo demás, ya sin NaN ni infinitos (`sellar`). Cambiar una
línea a mano rompe el sello y el paso siguiente se niega a seguir.
"""

import copy
import json
import os
import subprocess
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any

import numpy as np

from core.banco import cartera_spot as cs
from core.banco.cartera_spot import Candidata, FiltrosDescubrimiento, Lado
from core.banco.generador_spot import (
    ACTIVOS,
    ENTRADAS,
    RIESGO_PCT,
    GrafoSpot,
    generar,
    montar,
)
from core.banco.medida_spot import REMUESTREOS, SORTEOS, VERSION_MEDIDA
from core.canonico import sha256_canonico
from core.quantlab.mercado import benjamini_hochberg

NOTA = "Resultados sobre datos pasados."
VERSION = 1


class ErrorSpot(ValueError):
    """Un paso de la campaña spot no puede seguir (sello roto, orden de pasos, git...)."""


# --- Lo ya mirado (docs/objetivo-1m/numeros.md, versión 2) --------------------------------------

# Las familias de `numeros.json` con el nombre que les da el generador.
FAMILIA_NUMEROS = {
    "cruce_medias": "cruce_ema",
    "ruptura_canal": "canal",
    "momento_roc": "momento",
    "reversion_bollinger": "bollinger",
    "rsi": "rsi",
    "barra_grande": "barra_grande",
    "rango_asiatico": "rango_asiatico",
}
# Las 8 parejas (activo, familia) con pruebas que ya miraron el tramo de confirmación desde 2018:
# 52 de las 416 combinaciones. Su resultado en la confirmación es descriptivo (plan §4b).
PAREJAS_YA_MIRADAS: frozenset[tuple[str, str]] = frozenset(
    {
        ("EURUSD", "cruce_ema"),
        ("EURUSD", "barra_grande"),
        ("GBPUSD", "barra_grande"),
        ("USDCHF", "barra_grande"),
        ("NZDUSD", "rsi"),
        ("NZDUSD", "barra_grande"),
        ("XAUUSD", "cruce_ema"),
        ("XAUUSD", "rango_asiatico"),
    }
)

# --- Tramos ---------------------------------------------------------------------------------------

# Inicio fiable de cada activo (plan §1: divisas 2004, oro 2006; `numeros.md`, número 2: con el
# criterio mecánico de densidad AUDUSD empieza en 2008). Es una decisión del registro previo.
INICIOS_DEFECTO = {
    "EURUSD": "2004-01-01",
    "GBPUSD": "2004-01-01",
    "USDJPY": "2004-01-01",
    "USDCHF": "2004-01-01",
    "USDCAD": "2004-01-01",
    "AUDUSD": "2008-01-01",
    "NZDUSD": "2004-01-01",
    "XAUUSD": "2006-01-01",
}
CONFIRMACION_DESDE = "2018-01-01"  # el descubrimiento llega hasta el 2017-12-31 incluido

# --- Los parámetros del registro previo -----------------------------------------------------------

PARAMETROS_DEFECTO: dict[str, Any] = {
    "riesgo_pct": RIESGO_PCT,  # riesgo base por combinación; la cartera lo escala con su factor
    "semilla": 20261118,  # de la que sale cada semilla por combinación (hash estable)
    "sorteos": SORTEOS,  # entradas estratificadas de la referencia de ADR-0005
    "remuestreos": REMUESTREOS,  # contraste de cada combinación contra sus referencias
    "remuestreos_cartera": 10_000,
    # El método de medida. Versión 2 (2026-11-23): la referencia de ADR-0005 paga la comisión y el
    # swap medios de su regla (`medida_spot`, «La referencia paga los costes de su regla»). Una
    # matriz sin esta clave es de la versión 1 (referencia sin comisión ni swap). Cambiar la
    # versión cambia la huella: no se mezclan medidas de un método y de otro.
    "medida": {"version": VERSION_MEDIDA, "referencia_con_costes": True},
    "bloque": 10,
    "vol_objetivo": 0.015,  # volatilidad diaria de la cartera (P0b)
    "cuenta": {
        "capital": 5000.0,  # cuentas de 5.000 al empezar (P0b)
        "redondeo_lote": "ficha",  # «ficha»: paso y mínimo de la ficha; «exacto»: sin redondeo
        "margen_max": 1.0,
        "simulaciones": 5000,
        "semilla": 20261118,
    },
    "perfil": {"empresa": "fxify", "programa": "Two Phase Classic", "capital": 5000.0},
    "puertas": {"p1a_p": 0.01, "p1b_prob_min": 0.20, "auditoria_sharpe": 2.5},
    "escalera": {  # P1-b: una celda de `escalera_empresas.py` con el Sharpe de la confirmación
        "dias": 190,
        "cuentas": 10,
        "vol": 0.015,
        "caminos": 2000,
        "semilla": 20261116,
        "carpeta_empresas": "docs/fondeo/empresas",
        "supuestos": "docs/objetivo-1m/supuestos.json",
    },
    "tiempos": {"n": 20, "semilla": 17},
    "calibracion": {
        "corte": "2011-01-01",  # descubrimiento hasta 2010, «confirmación» de 2011 a 2017
        "semillas": 200,
        "semilla_base": 1_000,
        "semilla_base_repeticion": 50_000,  # las 200 nuevas del plan §6, escritas antes
        "n_combos": 30,
        "semilla_muestra": 31,
        "n_plantadas": 10,
        "efectos": [0.6, 1.0, 1.5],
        "remuestreos": 999,
        "sorteos": SORTEOS,
        "remuestreos_combo": 99,
    },
}


def con_parametros(cambios: dict[str, Any] | None) -> dict[str, Any]:
    """Los parámetros por defecto con los cambios encima (los diccionarios se mezclan)."""
    out = copy.deepcopy(PARAMETROS_DEFECTO)

    def mezclar(base: dict[str, Any], nuevo: dict[str, Any]) -> None:
        for k, v in nuevo.items():
            if k not in base:
                raise ErrorSpot(f"parámetro desconocido: {k}")
            if isinstance(base[k], dict) and isinstance(v, dict):
                mezclar(base[k], v)
            else:
                base[k] = v

    mezclar(out, cambios or {})
    return out


# --- Sellos ---------------------------------------------------------------------------------------


def _limpio(x: Any) -> Any:
    """Sin NaN, infinitos ni tipos de numpy: lo que el JSON guarda y vuelve a dar igual."""
    if isinstance(x, dict):
        return {str(k): _limpio(v) for k, v in x.items()}
    if isinstance(x, list | tuple):
        return [_limpio(v) for v in x]
    if isinstance(x, np.bool_):
        return bool(x)
    if isinstance(x, np.integer):
        return int(x)
    if isinstance(x, float | np.floating):
        return float(x) if np.isfinite(x) else None
    return x


def sellar(datos: dict[str, Any]) -> dict[str, Any]:
    """Los datos limpios con su `hash` (sha256 canónico de todo lo demás)."""
    limpio = _limpio({k: v for k, v in datos.items() if k != "hash"})
    return {**limpio, "hash": sha256_canonico(limpio)}


def comprobar_sello(datos: dict[str, Any], que: str) -> None:
    h = datos.get("hash")
    if h is None or h != sha256_canonico({k: v for k, v in datos.items() if k != "hash"}):
        raise ErrorSpot(f"{que}: el sello no cuadra (alguien tocó el fichero a mano)")


# --- La matriz ------------------------------------------------------------------------------------


def entrada_de(nombre: str) -> Any:
    for e in ENTRADAS:
        if e.nombre == nombre:
            return e
    raise ErrorSpot(f"entrada desconocida: {nombre}")


def _fecha(iso: str) -> date:
    return date.fromisoformat(iso[:10])


def construir_matriz(
    *,
    activos: dict[str, dict[str, Any]],
    parametros: dict[str, Any],
    confirmacion_desde: str = CONFIRMACION_DESDE,
    entradas: Sequence[str] | None = None,
) -> dict[str, Any]:
    """La matriz sellada. `activos[a]`: `inicio` (fecha), `dataset_id`, `tf_base`, `corte` (el del
    holdout, ISO) y `primer_ts`. `entradas`: nombres de entrada a medir (solo para pruebas; la
    campaña real las lleva todas)."""
    malos = [a for a in activos if a not in ACTIVOS]
    if malos:
        raise ErrorSpot(f"activos que no son del plan: {', '.join(malos)}")
    cal = parametros["calibracion"]
    tramos: dict[str, dict[str, Any]] = {}
    for a in [x for x in ACTIVOS if x in activos]:
        info = activos[a]
        inicio, corte = info["inicio"], info["corte"]
        if not _fecha(inicio) < _fecha(cal["corte"]) < _fecha(confirmacion_desde):
            raise ErrorSpot(f"{a}: hace falta inicio < corte de calibración < confirmación")
        if not _fecha(confirmacion_desde) < _fecha(corte):
            raise ErrorSpot(f"{a}: la confirmación ({confirmacion_desde}) empieza tras el corte")
        tramos[a] = {
            "inicio": inicio,
            "descubrimiento": {"desde": inicio, "hasta": confirmacion_desde},
            "confirmacion": {"desde": confirmacion_desde, "hasta": corte},  # hasta: el holdout
            "calibracion": {
                "descubrimiento": {"desde": inicio, "hasta": cal["corte"]},
                "confirmacion": {"desde": cal["corte"], "hasta": confirmacion_desde},
            },
            "dataset_id": info["dataset_id"],
            "tf_base": info["tf_base"],
            "primer_ts": info.get("primer_ts"),
        }
    combos: list[dict[str, Any]] = []
    for a in tramos:
        for g in generar(a, parametros["riesgo_pct"]):
            if entradas is not None and g.entrada.nombre not in entradas:
                continue
            combos.append(
                {
                    "id": g.clave,
                    "activo": a,
                    "entrada": g.entrada.nombre,
                    "familia": g.entrada.familia,
                    "lado": g.lado,
                    "salida": g.salida,
                    "hash_grafo": g.hash,
                    "ya_mirada": (a, g.entrada.familia) in PAREJAS_YA_MIRADAS,
                }
            )
    ids = [c["id"] for c in combos]
    if len(set(ids)) != len(ids):
        raise ErrorSpot("hay combinaciones repetidas")
    por_activo: dict[str, int] = {}
    for c in combos:
        por_activo[c["activo"]] = por_activo.get(c["activo"], 0) + 1
    return sellar(
        {
            "version": VERSION,
            "fase": 17,
            "parametros": parametros,
            "tramos": tramos,
            "parejas_ya_miradas": sorted([a, f] for a, f in PAREJAS_YA_MIRADAS),
            "combinaciones": combos,
            "totales": {
                "combinaciones": len(combos),
                "ya_miradas": sum(c["ya_mirada"] for c in combos),
                "por_activo": por_activo,
            },
            "reglas": {
                "mitades": "primera y segunda mitad de los días con barras del tramo "
                "(`Candidata.de_serie`)",
                "filtros": {
                    "operaciones": f"más de {cs.MIN_OPERACIONES}",
                    "sharpe_mitades": f"mayor que {cs.MIN_SHARPE_MITAD} en las dos",
                    "bh": f"q < {cs.Q_BH_MAX} sobre p_referencia de todas las combinaciones",
                    "coste": f"menos del {cs.COSTE_MAX:.0%} de la ganancia bruta media",
                    "spread_x15": "en positivo con el diferencial ×1,5",
                },
                "p_referencia": "el mayor de los p de las dos referencias de ADR-0005",
            },
        }
    )


def verificar_matriz(mz: dict[str, Any]) -> None:
    """El sello cuadra y los grafos que salen hoy del generador son los de la matriz."""
    comprobar_sello(mz, "la matriz")
    riesgo = mz["parametros"]["riesgo_pct"]
    for c in mz["combinaciones"]:
        g = montar(entrada_de(c["entrada"]), c["lado"], c["salida"], c["activo"], riesgo)
        if g.hash != c["hash_grafo"] or g.clave != c["id"]:
            raise ErrorSpot(
                f"{c['id']}: el grafo que da hoy el generador no es el de la matriz: el generador "
                "cambió después de fijarla"
            )


def grafo_de(mz: dict[str, Any], c: dict[str, Any]) -> GrafoSpot:
    return montar(
        entrada_de(c["entrada"]),
        c["lado"],
        c["salida"],
        c["activo"],
        mz["parametros"]["riesgo_pct"],
    )


def coste_max(mz: dict[str, Any]) -> float:
    """El umbral de coste frente a la ganancia bruta de la matriz (`parametros.coste_max`); una
    matriz de la fase 17, que no lo lleva, usa el 15 %."""
    return float(mz.get("parametros", {}).get("coste_max", cs.COSTE_MAX))


def semilla_de(base: int, *partes: object) -> int:
    """Una semilla estable por (base, partes): no depende del orden ni de los procesos."""
    h = sha256_canonico({"base": int(base), "partes": [str(p) for p in partes]})
    return int(h[:12], 16)


# --- La medida ligera de una combinación ----------------------------------------------------------


@dataclass(frozen=True, eq=False)
class RefLigera:
    rend: np.ndarray
    entradas: int
    p: float


@dataclass(frozen=True, eq=False)
class Ligera:
    """Lo que se guarda de una `MedidaSpot` (sin operaciones ni barras): sus series diarias, sus
    métricas y las de sus referencias. Con esto se hacen los filtros, la cartera y el contraste."""

    id: str
    simbolo: str
    lado: Lado
    familia: str
    tramo: str
    desde: int
    hasta: int
    dias: np.ndarray
    rend: np.ndarray
    posicion: np.ndarray
    n_operaciones: int
    sharpe: float
    coste_pct_bruta: float
    positivo_spread_x15: bool | None
    referencias: dict[str, RefLigera] = field(default_factory=dict)
    avisos: list[str] = field(default_factory=list)
    descriptivo: dict[str, np.ndarray] = field(default_factory=dict)  # fase 18: comprar y mantener
    n_stops: int = 0  # fase 18: cierres por el stop del tamaño
    # Fase 18: para el coste y el diferencial ×1,5 de una cartera entera (dinero del motor)
    bruta_media: float = 0.0
    coste_medio: float = 0.0
    neto_x15: float | None = None

    @property
    def p_referencia(self) -> float:
        return max((r.p for r in self.referencias.values()), default=1.0)

    def candidata(
        self, *, hasta_dia: int | None = None, q_bh: float | None = None, ya_mirada: bool = False
    ) -> Candidata:
        hasta_dia = int(self.dias[-1]) if hasta_dia is None else hasta_dia
        filtros = (
            None
            if q_bh is None
            else FiltrosDescubrimiento(
                self.n_operaciones, q_bh, self.coste_pct_bruta, bool(self.positivo_spread_x15)
            )
        )
        return Candidata.de_serie(
            self.id, self.simbolo, self.lado, self.familia, self.dias, self.rend, self.posicion,
            hasta_dia, filtros, ya_mirada,
        )  # fmt: skip

    def referencia(self, tipo: str) -> np.ndarray:
        """La serie de la referencia `tipo`; ceros si no la hay (sin operaciones)."""
        r = self.referencias.get(tipo)
        return r.rend if r is not None else np.zeros(len(self.dias))


def ligera_de(m: Any) -> Ligera:
    """La medida ligera de una `MedidaSpot`."""
    g = m.grafo
    return Ligera(
        id=m.id, simbolo=g.simbolo, lado=g.lado, familia=g.entrada.familia, tramo=m.tramo,
        desde=int(m.desde), hasta=int(m.hasta), dias=np.asarray(m.dias, np.int64),
        rend=np.asarray(m.rend, float), posicion=np.asarray(m.posicion, bool),
        n_operaciones=int(m.n_operaciones), sharpe=float(m.sharpe),
        coste_pct_bruta=float(m.coste_pct_bruta), positivo_spread_x15=m.positivo_spread_x15,
        referencias={
            t: RefLigera(np.asarray(r.rend, float), int(r.entradas), float(r.p))
            for t, r in m.referencias.items()
        },
        avisos=list(m.avisos),
        descriptivo={k: np.asarray(v, float) for k, v in getattr(m, "descriptivo", {}).items()},
        n_stops=int(getattr(m, "n_stops", 0)),
        bruta_media=float(getattr(m, "bruta_media", 0.0)),
        coste_medio=float(getattr(m, "coste_medio", 0.0)),
        neto_x15=getattr(m, "neto_x15", None),
    )  # fmt: skip


def guardar_ligera(ruta: Path, lig: Ligera) -> None:
    """Un `.npz` con las series y las métricas; se escribe de golpe (un corte no deja nada a
    medias)."""
    meta = {
        "id": lig.id, "simbolo": lig.simbolo, "lado": lig.lado, "familia": lig.familia,
        "tramo": lig.tramo, "desde": lig.desde, "hasta": lig.hasta,
        "n_operaciones": lig.n_operaciones, "sharpe": lig.sharpe,
        "coste_pct_bruta": lig.coste_pct_bruta, "positivo_spread_x15": lig.positivo_spread_x15,
        "referencias": {t: {"entradas": r.entradas, "p": r.p} for t, r in lig.referencias.items()},
        "avisos": lig.avisos,
    }  # fmt: skip
    if lig.n_stops:
        meta["n_stops"] = lig.n_stops
    if lig.bruta_media or lig.coste_medio or lig.neto_x15 is not None:  # fase 18
        meta |= {"bruta_media": lig.bruta_media, "coste_medio": lig.coste_medio,
                 "neto_x15": lig.neto_x15}  # fmt: skip
    ruta.parent.mkdir(parents=True, exist_ok=True)
    tmp = ruta.with_name(ruta.stem + ".tmp.npz")
    arrays = {f"ref_{t}": r.rend for t, r in lig.referencias.items()}
    arrays |= {f"desc_{t}": v for t, v in lig.descriptivo.items()}
    np.savez_compressed(
        tmp,
        dias=lig.dias,
        rend=lig.rend,
        posicion=lig.posicion,
        meta=np.array(json.dumps(meta)),
        **arrays,  # type: ignore[arg-type]
    )
    os.replace(tmp, ruta)


def leer_ligera(ruta: Path) -> Ligera:
    with np.load(ruta, allow_pickle=False) as z:
        meta = json.loads(str(z["meta"]))
        refs = {
            t: RefLigera(np.asarray(z[f"ref_{t}"], float), int(v["entradas"]), float(v["p"]))
            for t, v in meta["referencias"].items()
        }
        return Ligera(
            id=meta["id"], simbolo=meta["simbolo"], lado=meta["lado"], familia=meta["familia"],
            tramo=meta["tramo"], desde=int(meta["desde"]), hasta=int(meta["hasta"]),
            dias=np.asarray(z["dias"], np.int64), rend=np.asarray(z["rend"], float),
            posicion=np.asarray(z["posicion"], bool), n_operaciones=int(meta["n_operaciones"]),
            sharpe=float(meta["sharpe"]), coste_pct_bruta=float(meta["coste_pct_bruta"]),
            positivo_spread_x15=meta["positivo_spread_x15"], referencias=refs,
            avisos=list(meta["avisos"]),
            descriptivo={k[5:]: np.asarray(z[k], float) for k in z.files if k.startswith("desc_")},
            n_stops=int(meta.get("n_stops", 0)),
            bruta_media=float(meta.get("bruta_media", 0.0)),
            coste_medio=float(meta.get("coste_medio", 0.0)),
            neto_x15=meta.get("neto_x15"),
        )  # fmt: skip


# --- El descubrimiento ----------------------------------------------------------------------------


def motivos_filtros(c: Candidata, coste_max: float = cs.COSTE_MAX) -> list[str]:
    """Los filtros del plan §3 que no pasa (los códigos de `validar_eleccion`, sin «ya_mirada»).
    `coste_max`: el umbral de coste de la matriz (`parametros.coste_max`; la fase 17, el 15 %)."""
    return [
        a.codigo for a in cs.validar_eleccion([c], coste_max=coste_max) if a.codigo != "ya_mirada"
    ]


def _p_de(lig: Ligera, tipo: str) -> float | None:
    r = lig.referencias.get(tipo)
    return None if r is None else r.p


def resumen_descubrimiento(
    mz: dict[str, Any], ligeras: dict[str, Ligera]
) -> tuple[dict[str, Any], dict[str, Candidata]]:
    """El descubrimiento sellado a partir de las 416 medidas y las candidatas (con sus filtros) por
    id. Benjamini-Hochberg sobre el `p_referencia` de **todas** las combinaciones de la matriz;
    candidata = pasa los cinco filtros del §3; la propuesta mecánica del §4 sobre las candidatas
    (con las «ya mirada» dentro, marcadas, y aparte sin ellas)."""
    combos = mz["combinaciones"]
    faltan = [c["id"] for c in combos if c["id"] not in ligeras]
    if faltan:
        raise ErrorSpot(
            f"faltan {len(faltan)} medidas del descubrimiento (la primera: {faltan[0]})"
        )
    p = np.array([ligeras[c["id"]].p_referencia for c in combos], float)
    q = benjamini_hochberg(p)
    vol = float(mz["parametros"]["vol_objetivo"])
    filas: list[dict[str, Any]] = []
    cands: dict[str, Candidata] = {}
    for c, qq in zip(combos, q, strict=True):
        lig = ligeras[c["id"]]
        cand = lig.candidata(q_bh=float(qq), ya_mirada=c["ya_mirada"])
        cands[c["id"]] = cand
        mot = motivos_filtros(cand, coste_max(mz))
        filas.append(
            {
                **c,
                "n_operaciones": lig.n_operaciones,
                "sharpe": lig.sharpe,
                "sharpe_a": cand.sharpe_a,
                "sharpe_b": cand.sharpe_b,
                "minimo_sharpe": cand.minimo_sharpe,
                "vol_diaria": cand.vol,
                "p_azar": _p_de(lig, "azar"),
                "p_diaria": next((r.p for t, r in lig.referencias.items() if t != "azar"), None),
                "p_referencia": lig.p_referencia,
                "q_bh": float(qq),
                "coste_pct_bruta": lig.coste_pct_bruta,
                "positivo_spread_x15": lig.positivo_spread_x15,
                "motivos": mot,
                "candidata": not mot,
            }
        )
    candidatas = [cands[f["id"]] for f in filas if f["candidata"]]
    propuesta = cs.seleccionar(candidatas)
    propuesta_limpia = cs.seleccionar([c for c in candidatas if not c.ya_mirada])

    def _prop(sel: list[Candidata]) -> dict[str, Any]:
        if not sel or any(c.vol <= 0 for c in sel):
            return {"ids": [c.id for c in sel], "factores": [], "ya_miradas": []}
        f = cs.riesgo_igualado(sel, vol)
        return {
            "ids": [c.id for c in sel],
            "factores": [float(x) for x in f],
            "ya_miradas": [c.id for c in sel if c.ya_mirada],
        }

    for f in filas:
        f["en_propuesta"] = f["id"] in {c.id for c in propuesta}
    return (
        sellar(
            {
                "version": VERSION,
                "huella_matriz": mz["hash"],
                "vol_objetivo": vol,
                "embudo": embudo(filas),
                "filas": filas,
                "candidatas": [c.id for c in candidatas],
                "propuesta": _prop(propuesta),
                "propuesta_sin_ya_miradas": _prop(propuesta_limpia),
            }
        ),
        cands,
    )


def embudo(filas: list[dict[str, Any]]) -> dict[str, int]:
    """Cuántas combinaciones sobreviven a cada filtro del §3, en orden y acumulando."""
    pasos = [
        ("combinaciones", set()),
        ("operaciones", {"operaciones"}),
        ("sharpe_mitades", {"operaciones", "sharpe_mitades"}),
        ("q_bh", {"operaciones", "sharpe_mitades", "q_bh"}),
        ("coste", {"operaciones", "sharpe_mitades", "q_bh", "coste"}),
        ("spread_x15", {"operaciones", "sharpe_mitades", "q_bh", "coste", "spread_x15"}),
    ]
    return {n: sum(not (set(f["motivos"]) & m) for f in filas) for n, m in pasos}


def _si_no(x: bool | None) -> str:
    return "—" if x is None else ("sí" if x else "no")


def _p3(x: float | None) -> str:
    return "—" if x is None else f"{x:.3f}".replace(".", ",")


def _n2(x: float | None) -> str:
    return "—" if x is None else f"{x:.2f}".replace(".", ",")


def informe_descubrimiento_md(d: dict[str, Any], mz: dict[str, Any]) -> str:
    """El informe del descubrimiento para que Adrián elija: todas las combinaciones con sus
    métricas del tramo de descubrimiento (nada de la confirmación), las candidatas, la marca «ya
    mirada» y la propuesta."""
    e = d["embudo"]
    out = [
        "# Descubrimiento de la campaña spot (fase 17)",
        "",
        f"Matriz `{mz['hash'][:16]}`, descubrimiento `{d['hash'][:16]}`. Solo el tramo de "
        "descubrimiento de cada activo (hasta el 2017-12-31): ninguna cifra de este informe "
        "sale de la confirmación.",
        "",
        "## El embudo (filtros del plan §3, acumulados)",
        "",
        "| Filtro | Combinaciones que quedan |",
        "|---|---|",
        f"| Las de la matriz | {e['combinaciones']} |",
        f"| Más de {cs.MIN_OPERACIONES} operaciones | {e['operaciones']} |",
        f"| Sharpe > {cs.MIN_SHARPE_MITAD} en las dos mitades | {e['sharpe_mitades']} |",
        f"| q de BH < {cs.Q_BH_MAX} (sobre las {e['combinaciones']}) | {e['q_bh']} |",
        f"| Coste < {cs.COSTE_MAX:.0%} de la ganancia bruta | {e['coste']} |",
        f"| En positivo con el diferencial ×1,5 (candidatas) | {e['spread_x15']} |",
        "",
        "Con Sharpe real 0 se esperan unas 2 o 3 candidatas de 416 por azar.",
        "",
    ]
    por_id = {f["id"]: f for f in d["filas"]}

    def propuesta(titulo: str, p: dict[str, Any]) -> list[str]:
        sec = [f"## {titulo}", ""]
        if not p["ids"]:
            return [*sec, "Ninguna: no hay candidatas que pasen la regla del §4.", ""]
        sec += ["| Componente | Sharpe mín. mitades | Factor de riesgo | Ya mirada |",
                "|---|---|---|---|"]  # fmt: skip
        for i, cid in enumerate(p["ids"]):
            f = p["factores"][i] if p["factores"] else None
            sec.append(
                f"| {cid} | {_n2(por_id[cid]['minimo_sharpe'])} | {_n2(f)} | "
                f"{'sí' if cid in p['ya_miradas'] else 'no'} |"
            )
        return [*sec, ""]

    out += propuesta("Propuesta mecánica (§4, con las «ya mirada» marcadas)", d["propuesta"])
    out += propuesta("Propuesta mecánica sin las «ya mirada»", d["propuesta_sin_ya_miradas"])
    out += [
        "## Todas las combinaciones (por mínimo de los Sharpe de las mitades, de mayor a menor)",
        "",
        "Adrián puede elegir cualquiera, sea candidata o no: `forja spot-campana elegir` avisa de "
        "lo que no cumpla. «Ya mirada»: la pareja activo-familia tiene pruebas desde 2018; su "
        "confirmación es descriptiva.",
        "",
        "| Id | Cand. | Ya mirada | Oper. | Sharpe | Mitad A | Mitad B | p azar | p diaria | "
        "q BH | Coste % bruta | +×1,5 | No pasa |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for f in sorted(d["filas"], key=lambda x: (-x["minimo_sharpe"], x["id"])):
        coste = f["coste_pct_bruta"]
        out.append(
            f"| {f['id']} | {'sí' if f['candidata'] else 'no'} | "
            f"{'sí' if f['ya_mirada'] else 'no'} | {f['n_operaciones']} | {_n2(f['sharpe'])} | "
            f"{_n2(f['sharpe_a'])} | {_n2(f['sharpe_b'])} | {_p3(f['p_azar'])} | "
            f"{_p3(f['p_diaria'])} | {_p3(f['q_bh'])} | "
            f"{'—' if coste is None else f'{100 * coste:.0f} %'} | "
            f"{_si_no(f['positivo_spread_x15'])} | "
            f"{', '.join(f['motivos'])} |"
        )  # fmt: skip
    out += ["", NOTA, ""]
    return "\n".join(out)


# --- La elección de Adrián ------------------------------------------------------------------------


def construir_eleccion(
    mz: dict[str, Any],
    desc: dict[str, Any],
    elegidas: list[Candidata],
    origen: str,
) -> dict[str, Any]:
    """La elección sellada: los componentes (en ese orden), su factor de riesgo igualado con lo del
    descubrimiento, y los avisos de `validar_eleccion` (la elección sigue siendo de Adrián)."""
    if not elegidas:
        raise ErrorSpot("la elección no puede estar vacía")
    ids = [c.id for c in elegidas]
    if len(set(ids)) != len(ids):
        raise ErrorSpot("hay componentes repetidos en la elección")
    if any(c.vol <= 0 for c in elegidas):
        malos = [c.id for c in elegidas if c.vol <= 0]
        raise ErrorSpot(f"sin volatilidad en el descubrimiento, no se puede igualar: {malos}")
    vol = float(mz["parametros"]["vol_objetivo"])
    factores = cs.riesgo_igualado(elegidas, vol)
    avisos = cs.validar_eleccion(elegidas)
    por_id = {c["id"]: c for c in mz["combinaciones"]}
    return sellar(
        {
            "version": VERSION,
            "huella_matriz": mz["hash"],
            "huella_descubrimiento": desc["hash"],
            "origen": origen,
            "vol_objetivo": vol,
            "componentes": [
                {
                    "id": c.id,
                    "hash_grafo": por_id[c.id]["hash_grafo"],
                    "ya_mirada": c.ya_mirada,
                    "factor_riesgo": float(f),
                }
                for c, f in zip(elegidas, factores, strict=True)
            ],
            "avisos": [
                {"codigo": a.codigo, "componentes": list(a.componentes), "texto": a.texto}
                for a in avisos
            ],
        }
    )


def comprobar_eleccion(eleccion: dict[str, Any], mz: dict[str, Any], desc: dict[str, Any]) -> None:
    """La elección es la de esta matriz y este descubrimiento, y está bien sellada."""
    comprobar_sello(eleccion, "la elección")
    if eleccion["huella_matriz"] != mz["hash"]:
        raise ErrorSpot("la elección es de otra matriz")
    if eleccion["huella_descubrimiento"] != desc["hash"]:
        raise ErrorSpot("la elección es de otro descubrimiento")
    ids = {c["id"] for c in mz["combinaciones"]}
    for c in eleccion["componentes"]:
        if c["id"] not in ids:
            raise ErrorSpot(f"{c['id']}: no está en la matriz")


def _git(repo: Path, *args: str) -> str:
    r = subprocess.run(
        ["git", "-C", str(repo), *args], capture_output=True, text=True, encoding="utf-8"
    )
    if r.returncode != 0:
        raise ErrorSpot(f"git {' '.join(args)}: {r.stderr.strip() or r.stdout.strip()}")
    return r.stdout.strip()


def comprobar_commiteado(ruta: Path, repo: Path) -> str:
    """El commit del fichero: tiene que estar en git (seguido) y sin cambios sin commitear. Da el
    hash del último commit que lo toca. `ErrorSpot` si no: la elección tiene que quedar en un
    commit **antes** de abrir la confirmación (plan §4b)."""
    repo = Path(repo)
    try:
        rel = Path(ruta).resolve().relative_to(repo.resolve()).as_posix()
    except ValueError as e:
        raise ErrorSpot(f"{ruta} no está dentro del repositorio {repo}") from e
    try:
        _git(repo, "ls-files", "--error-unmatch", "--", rel)
    except ErrorSpot as e:
        raise ErrorSpot(
            f"{rel} no está en git: haz el commit de la elección antes de confirmar"
        ) from e
    if _git(repo, "status", "--porcelain", "--", rel):
        raise ErrorSpot(f"{rel} tiene cambios sin commitear: haz el commit antes de confirmar")
    commit = _git(repo, "log", "-1", "--format=%H", "--", rel)
    if not commit:
        raise ErrorSpot(f"{rel} no tiene ningún commit")
    return commit


# --- Las puertas ----------------------------------------------------------------------------------


def puertas(
    *,
    p_contraste: float,
    apta: bool,
    sharpe: float,
    prob_millon: float | None,
    parametros: dict[str, Any],
    todas_ya_miradas: bool,
) -> dict[str, Any]:
    """P1-a («la cuenta que cobra»): contraste con p < 0,01 y `fondeo` apta. P1-b («el millón»):
    además, la probabilidad de la escalera con el Sharpe de la confirmación, sin recorte, llega al
    mínimo de P0b. Un Sharpe por encima de 2,5 deja las dos pendientes de una auditoría de
    artefactos. Si todo lo elegido es «ya mirada», no hay nada que juzgar."""
    pu = parametros["puertas"]
    auditoria = sharpe > pu["auditoria_sharpe"]
    contraste_ok = p_contraste < pu["p1a_p"]
    base = contraste_ok and apta and not todas_ya_miradas
    p1a = base and not auditoria
    p1b = bool(p1a and prob_millon is not None and prob_millon >= pu["p1b_prob_min"] - 1e-12)
    if todas_ya_miradas:
        estado = "descriptiva: todos los componentes son «ya mirada»"
    elif auditoria:
        estado = (
            f"auditoría de artefactos pendiente (Sharpe {sharpe:.2f} > {pu['auditoria_sharpe']})"
        )
    else:
        estado = "P1-b" if p1b else ("P1-a" if p1a else "ninguna")
    return {
        "p1a": bool(p1a),
        "p1b": p1b,
        "contraste_ok": bool(contraste_ok),
        "apta": bool(apta),
        "auditoria_pendiente": bool(auditoria),
        "estado": estado,
        "umbrales": dict(pu),
    }
