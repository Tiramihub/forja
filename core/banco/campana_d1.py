"""La segunda campaña spot, en D1 (fase 18, plan §2 a §7, ADR-0065): la parte pura. Sin almacén, sin
motor y sin ficheros de datos: la matriz de las **siete carteras** (una por hipótesis) fijada de
antemano, lo «ya mirado» que se lee de `docs/spot18/numeros.json`, el descubrimiento (siete
contrastes de cartera, Benjamini-Hochberg sobre las siete y los filtros del plan §4), la elección de
Adrián (**una** hipótesis o ninguna) con su sello, y las puertas P1-a (con el swap de la ficha **y**
con swap cero) y P1-b. El flujo con el almacén está en `core/flujos/spot_campana.py`, que lee de la
matriz todo lo que la fase 17 llevaba fijo (activos, temporalidad, fecha de confirmación, bloque,
umbral de coste, número de pruebas).

**La matriz** (`construir_matriz_d1`, `fase: 18`) lleva por hipótesis (H1–H7, `generador_d1`) y
activo de su universo un grafo (66 en total: H1–H5 sobre los 10 de divisas y oro, H6–H7 sobre los 8
índices) y la lista de **carteras**: una por hipótesis, con sus miembros (como mucho 10, ADR-0063).
Todos los parámetros del registro previo van dentro y la sellan: `temporalidad` «D1», `bloque` 20,
`coste_max` 0,15, `medida` (versión 3: signo al azar y estratos de D1), el límite al dólar de la
cuenta (3) y que P1-a se mide con y sin swap. Los activos con poco histórico (los índices) no caben
en el corte de calibración del 2011: su tramo de descubrimiento se parte por la mitad (plan §6:
dos tramos de dos años, y el informe avisa de que es ruido).

**«Ya mirada»** (plan §4): una pareja activo-familia con pruebas de selección sobre 2018 o después
(en cualquier temporalidad) según `docs/spot18/numeros.json` (el mismo formato que
`docs/objetivo-1m/numeros.json`: `numero4.<activo>.por_familia.<familia>`). Si el fichero no está,
la matriz lo dice (`numeros.estado: "pendiente"`), no marca nada, y no se sella una matriz «real»
sin él: `construir_matriz_d1(..., exigir_numeros=True)` se niega. Los miembros marcados se miden y
se pueden elegir; P1-a se juzga con la cartera sin ellos.

**El descubrimiento** (`resumen_descubrimiento_d1`) mide cada cartera (riesgo igualado con las
series del descubrimiento, a la volatilidad objetivo) contra su referencia (el signo al azar en
H1–H5; ADR-0005 en H6–H7, con el mayor de los dos p) con el contraste por bloques. Candidata si:
Sharpe > 0,3 en las dos mitades, q de BH < 0,10 sobre las siete, coste por debajo del 15 % de la
ganancia bruta y en positivo con el diferencial ×1,5. Todo opcional: Adrián elige una o ninguna.
"""

import copy
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import numpy as np

from core.banco import campana_spot as cb
from core.banco import cartera_spot as cs
from core.banco import generador_d1 as gd
from core.banco.campana_spot import ErrorSpot, Ligera, comprobar_sello, sellar
from core.banco.cartera_spot import Candidata
from core.banco.contraste_cartera import (
    ComponenteSintetico,
    ResultadoContraste,
    contraste_cartera,
)
from core.banco.generador_spot import GrafoSpot
from core.banco.medida_spot import SORTEOS
from core.canonico import sha256_canonico
from core.quantlab.mercado import benjamini_hochberg

FASE = 18
VERSION = 1
NOTA = cb.NOTA
RUTA_NUMEROS = "docs/spot18/numeros.json"
CONFIRMACION_DESDE = cb.CONFIRMACION_DESDE

# Las familias de `numeros.json` con el nombre que les da el generador (las de la fase 17 y la de
# calendario, que no tiene pruebas previas pero se deja nombrada).
FAMILIA_NUMEROS = {**cb.FAMILIA_NUMEROS, "calendario_mes": "calendario_mes"}

# El inicio fiable de cada activo (plan §1: divisas 2004, AUDUSD 2008, oro 2006). Los índices no
# llevan uno por defecto: sus datos empiezan en 2011–2014 y lo fija `numeros` por densidad; sin él,
# la matriz usa el día del primer dato (`matriz_d1` del flujo, y lo avisa).
INICIOS_DEFECTO: dict[str, str] = {
    **cb.INICIOS_DEFECTO,
    "EURGBP": "2004-01-01",
    "EURJPY": "2004-01-01",
}

PARAMETROS_FASE18: dict[str, Any] = {
    **copy.deepcopy(cb.PARAMETROS_DEFECTO),
    "semilla": 20261123,
    "bloque": 20,  # días hábiles (plan §4: bloques de 20 en D1)
    "coste_max": cs.COSTE_MAX,  # plan §4: el 15 %, sin aflojarlo
    "temporalidad": gd.TEMPORALIDAD,
    "medida": {
        "version": 3,  # `medida_spot.VERSION_MEDIDA_D1`
        "referencia_con_costes": True,
        "referencia_signo": True,  # H1–H5: signo al azar; H6–H7: ADR-0005 en D1
        "d1": True,
    },
}
PARAMETROS_FASE18["cuenta"] = {**PARAMETROS_FASE18["cuenta"], "max_divisa_neta": 3}
PARAMETROS_FASE18["puertas"] = {
    "p1a_p": 0.01,
    "p1b_prob_min": 0.20,
    "auditoria_sharpe": 2.0,  # plan §5
    "con_y_sin_swap": True,  # P1-a pasa con el swap de la ficha y con swap cero
}
PARAMETROS_FASE18["tiempos"] = {"n": 20, "semilla": 18}
PARAMETROS_FASE18["calibracion"] = {
    "corte": "2011-01-01",  # descubrimiento hasta 2010, «confirmación» de 2011 a 2017
    "semillas": 200,
    "semilla_base": 18_000,
    "semilla_base_repeticion": 58_000,  # las 200 nuevas, escritas antes
    "efectos": [0.5, 0.8, 1.2],  # Sharpe plantado en la cartera (plan §6)
    "remuestreos": 999,
    "sorteos": SORTEOS,
    "remuestreos_combo": 99,
}


def con_parametros_d1(cambios: dict[str, Any] | None) -> dict[str, Any]:
    """Los parámetros de la fase 18 con los cambios encima (los diccionarios se mezclan)."""
    out = copy.deepcopy(PARAMETROS_FASE18)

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


def fase_de(mz: dict[str, Any]) -> int:
    """La fase de una matriz: 18 la de las siete carteras en D1; 17 (sin la clave) la de las 416."""
    return int(mz.get("fase", 17))


def temporalidad(mz: dict[str, Any]) -> str:
    """La temporalidad de la estrategia de una matriz (la fase 17, sin la clave: H1)."""
    return str(mz.get("parametros", {}).get("temporalidad", "H1"))


# --- Lo ya mirado (docs/spot18/numeros.json) ------------------------------------------------------


@dataclass(frozen=True)
class YaMiradas:
    parejas: frozenset[tuple[str, str]] = frozenset()
    estado: str = "pendiente"  # «leido» o «pendiente» (el fichero no existe)
    hash: str | None = None  # sha256 del fichero leído
    sin_mapa: tuple[str, ...] = ()  # familias de `numeros` que el generador no conoce


def ya_miradas_de_numeros(ruta: Path | None) -> YaMiradas:
    """Las parejas (activo, familia) con pruebas de selección o de calibración sobre 2018 o después,
    leídas de `numeros.json` (`numero4.<activo>.por_familia.<familia>`: `seleccion`/`calibracion`).
    Sin el fichero: nada marcado y el estado «pendiente» (la entrada queda preparada). Una familia
    que el generador no conoce no marca nada y se lista en `sin_mapa`."""
    if ruta is None or not Path(ruta).exists():
        return YaMiradas()
    import json

    texto = Path(ruta).read_text(encoding="utf-8")
    n = json.loads(texto)
    parejas: set[tuple[str, str]] = set()
    sin_mapa: set[str] = set()
    for activo, v in n.get("numero4", {}).items():
        for fam, x in v.get("por_familia", {}).items():
            if fam == "sin_familia" or not (x.get("seleccion") or x.get("calibracion")):
                continue
            if fam in FAMILIA_NUMEROS:
                parejas.add((activo, FAMILIA_NUMEROS[fam]))
            else:
                sin_mapa.add(fam)
    return YaMiradas(frozenset(parejas), "leido", sha256_canonico(json.loads(texto)),
                     tuple(sorted(sin_mapa)))  # fmt: skip


# --- La matriz ------------------------------------------------------------------------------------


def _fecha(iso: str) -> date:
    return date.fromisoformat(iso[:10])


def _mitad(a: str, b: str) -> str:
    """La fecha a mitad de camino entre `a` y `b` (el día del primero de los dos tramos)."""
    da, db = _fecha(a), _fecha(b)
    return (da + timedelta(days=(db - da).days // 2)).isoformat()


def construir_matriz_d1(
    *,
    activos: dict[str, dict[str, Any]],
    parametros: dict[str, Any],
    ya_miradas: YaMiradas | None = None,
    confirmacion_desde: str = CONFIRMACION_DESDE,
    hipotesis: Sequence[str] | None = None,
    exigir_numeros: bool = False,
) -> dict[str, Any]:
    """La matriz de las siete carteras, sellada. `activos[a]`: `inicio` (fecha), `dataset_id`,
    `tf_base`, `corte` (el del holdout, ISO) y `primer_ts`. `hipotesis`: las que se miden (solo para
    pruebas; la campaña real lleva las siete). Una hipótesis solo lleva los activos de su universo
    que estén en `activos`."""
    malos = [a for a in activos if a not in gd.ACTIVOS]
    if malos:
        raise ErrorSpot(f"activos que no son del plan: {', '.join(malos)}")
    ya = ya_miradas or YaMiradas()
    if exigir_numeros and ya.estado != "leido":
        raise ErrorSpot(
            f"no está {RUTA_NUMEROS}: sin lo ya mirado desde 2018 no se fija la matriz real"
        )
    cal = parametros["calibracion"]
    tramos: dict[str, dict[str, Any]] = {}
    for a in [x for x in gd.ACTIVOS if x in activos]:
        info = activos[a]
        inicio, corte = info["inicio"], info["corte"]
        if not _fecha(inicio) < _fecha(confirmacion_desde) < _fecha(corte):
            raise ErrorSpot(f"{a}: hace falta inicio < confirmación ({confirmacion_desde}) < corte")
        partida = not _fecha(inicio) < _fecha(cal["corte"]) < _fecha(confirmacion_desde)
        corte_cal = _mitad(inicio, confirmacion_desde) if partida else cal["corte"]
        tramos[a] = {
            "inicio": inicio,
            "descubrimiento": {"desde": inicio, "hasta": confirmacion_desde},
            "confirmacion": {"desde": confirmacion_desde, "hasta": corte},  # hasta: el holdout
            "calibracion": {
                "descubrimiento": {"desde": inicio, "hasta": corte_cal},
                "confirmacion": {"desde": corte_cal, "hasta": confirmacion_desde},
                "partida_a_la_mitad": partida,  # un activo corto: la calibración es ruido
            },
            "dataset_id": info["dataset_id"],
            "tf_base": info["tf_base"],
            "primer_ts": info.get("primer_ts"),
        }
    pedidas = list(hipotesis) if hipotesis is not None else list(gd.IDS)
    combos: list[dict[str, Any]] = []
    carteras: list[dict[str, Any]] = []
    for hid in pedidas:
        h = gd.hipotesis(hid)
        miembros: list[str] = []
        for a in h.activos:
            if a not in tramos:
                continue
            g = gd.montar(h, a, parametros["riesgo_pct"])
            marca = (a, h.entrada.familia) in ya.parejas
            combos.append(
                {
                    "id": g.clave, "hipotesis": h.id, "activo": a, "entrada": g.entrada.nombre,
                    "familia": h.entrada.familia, "lado": g.lado, "salida": g.salida,
                    "hash_grafo": g.hash, "ya_mirada": marca,
                }
            )  # fmt: skip
            miembros.append(g.clave)
        if not miembros:
            continue
        marcados = [c["id"] for c in combos if c["hipotesis"] == h.id and c["ya_mirada"]]
        if len(miembros) > cs.MAX_COMPONENTES:
            raise ErrorSpot(f"{h.id}: {len(miembros)} miembros (el máximo es {cs.MAX_COMPONENTES})")
        carteras.append(
            {
                "hipotesis": h.id, "nombre": h.nombre, "fuente": h.fuente, "universo": h.universo,
                "familia": h.entrada.familia, "lados": list(h.lados), "miembros": miembros,
                "ya_miradas": marcados,
            }
        )  # fmt: skip
    ids = [c["id"] for c in combos]
    if len(set(ids)) != len(ids):
        raise ErrorSpot("hay combinaciones repetidas")
    if not carteras:
        raise ErrorSpot("ninguna hipótesis tiene activos en la matriz")
    por_activo: dict[str, int] = {}
    for c in combos:
        por_activo[c["activo"]] = por_activo.get(c["activo"], 0) + 1
    return sellar(
        {
            "version": VERSION,
            "fase": FASE,
            "parametros": parametros,
            "tramos": tramos,
            "numeros": {
                "ruta": RUTA_NUMEROS,
                "estado": ya.estado,
                "hash": ya.hash,
                "familias_sin_mapa": list(ya.sin_mapa),
            },
            "parejas_ya_miradas": sorted([a, f] for a, f in ya.parejas),
            "combinaciones": combos,
            "carteras": carteras,
            "totales": {
                "combinaciones": len(combos),
                "pruebas": len(carteras),  # las pruebas de la campaña: una por cartera
                "ya_miradas": sum(c["ya_mirada"] for c in combos),
                "por_activo": por_activo,
            },
            "reglas": {
                "mitades": "primera y segunda mitad de los días con barras del tramo de la cartera",
                "candidata": {
                    "sharpe_mitades": f"mayor que {cs.MIN_SHARPE_MITAD} en las dos",
                    "bh": f"q < {cs.Q_BH_MAX} sobre el p de las {len(carteras)} carteras",
                    "coste": f"menos del {parametros['coste_max']:.0%} de la ganancia bruta media",
                    "spread_x15": "en positivo con el diferencial ×1,5",
                },
                "p_referencia": "H1–H5: la referencia de signo al azar; H6–H7: el mayor de los p "
                "de las dos referencias de ADR-0005 (en D1, por trimestre y día de la semana)",
                "eleccion": "una hipótesis o ninguna (ADR-0063: su cartera, hasta 10 miembros)",
            },
        }
    )


def verificar_matriz_d1(mz: dict[str, Any]) -> None:
    """El sello cuadra y los grafos que salen hoy del generador son los de la matriz."""
    comprobar_sello(mz, "la matriz")
    for c in mz["combinaciones"]:
        g = grafo_de_d1(mz, c)
        if g.hash != c["hash_grafo"] or g.clave != c["id"]:
            raise ErrorSpot(
                f"{c['id']}: el grafo que da hoy el generador no es el de la matriz: el generador "
                "cambió después de fijarla"
            )


def grafo_de_d1(mz: dict[str, Any], c: dict[str, Any]) -> GrafoSpot:
    return gd.montar(c["hipotesis"], c["activo"], mz["parametros"]["riesgo_pct"])


def cartera_de(mz: dict[str, Any], hipotesis: str) -> dict[str, Any]:
    for c in mz["carteras"]:
        if c["hipotesis"] == hipotesis:
            return dict(c)
    raise ErrorSpot(f"{hipotesis}: no es una cartera de la matriz")


# --- El contraste de una cartera ------------------------------------------------------------------


def tipos_de_referencia(ligeras: Sequence[Ligera]) -> list[str]:
    """Las referencias que tienen todos los miembros (`signo`; o `azar` y la diaria)."""
    comunes = set.intersection(*(set(lig.referencias) for lig in ligeras)) if ligeras else set()
    return sorted(comunes)


def contraste_de_cartera(
    ligeras: Sequence[Ligera], factores: np.ndarray, tipo: str, *, bloque: int, remuestreos: int,
    semilla: int,
) -> ResultadoContraste:  # fmt: skip
    """La cartera (a esos factores de riesgo) contra su cartera de referencia del tipo `tipo`."""
    dc, rc = cs.combinar([(lig.dias, lig.rend) for lig in ligeras], factores)
    dr, rr = cs.combinar([(lig.dias, lig.referencia(tipo)) for lig in ligeras], factores)
    return contraste_cartera(
        dc, rc, dr, rr, bloque=bloque, remuestreos=remuestreos, semilla=semilla
    )


def _p_de_cartera(
    ligeras: Sequence[Ligera], factores: np.ndarray, *, bloque: int, remuestreos: int, semilla: int
) -> tuple[float, dict[str, float]]:
    """El p que cuenta: el mayor de los de cada referencia (tiene que ganar a todas), y cada uno."""
    por_tipo = {
        t: contraste_de_cartera(
            ligeras, factores, t, bloque=bloque, remuestreos=remuestreos, semilla=semilla
        ).p
        for t in tipos_de_referencia(ligeras)
    }
    return max(por_tipo.values(), default=1.0), por_tipo


# --- El descubrimiento ----------------------------------------------------------------------------


def _fila_cartera(
    mz: dict[str, Any], cart: dict[str, Any], ligeras: dict[str, Ligera], ya: set[str]
) -> dict[str, Any]:
    p = mz["parametros"]
    vol = float(p["vol_objetivo"])
    ids = list(cart["miembros"])
    faltan = [i for i in ids if i not in ligeras]
    if faltan:
        raise ErrorSpot(
            f"faltan {len(faltan)} medidas del descubrimiento (la primera: {faltan[0]})"
        )
    con_vol = [i for i in ids if float(np.std(ligeras[i].rend)) > 0]
    sin_vol = [i for i in ids if i not in con_vol]
    fila: dict[str, Any] = {
        "hipotesis": cart["hipotesis"], "nombre": cart["nombre"], "universo": cart["universo"],
        "fuente": cart["fuente"], "n_miembros": len(ids), "sin_variacion": sin_vol,
    }  # fmt: skip
    if not con_vol:
        return {**fila, "miembros": [], "motivos": ["sin_miembros"], "candidata": False,
                "p": 1.0, "p_por_referencia": {}, "p_sin_ya_miradas": None, "q_bh": 1.0,
                "n_operaciones": 0, "sharpe": 0.0, "sharpe_a": 0.0, "sharpe_b": 0.0,
                "minimo_sharpe": 0.0, "coste_pct_bruta": float("inf"),
                "positivo_spread_x15": False, "ya_miradas": [], "n_stops": 0,
                "comprar_y_mantener": None}  # fmt: skip
    lig = [ligeras[i] for i in con_vol]
    cands = [ligeras[i].candidata(ya_mirada=i in ya) for i in con_vol]
    f = cs.riesgo_igualado(cands, vol)
    semilla = cb.semilla_de(p["semilla"], "descubrimiento", cart["hipotesis"])
    kw = {"bloque": int(p["bloque"]), "remuestreos": int(p["remuestreos_cartera"])}
    p_cart, por_tipo = _p_de_cartera(lig, f, semilla=semilla, **kw)
    dias, rend = cs.combinar([(c.dias, c.rend) for c in cands], f)
    total = Candidata.de_serie(cart["hipotesis"], "", "ambos", cart["familia"], dias, rend,
                               np.ones(len(dias), bool), int(dias[-1]))  # fmt: skip
    # Coste y diferencial de la cartera entera: las sumas, ponderadas por el factor de riesgo.
    n = np.array([x.n_operaciones for x in lig], float)
    bruta = float(np.sum(f * n * np.array([x.bruta_media for x in lig])))
    coste = float(np.sum(f * n * np.array([x.coste_medio for x in lig])))
    coste_pct = coste / bruta if bruta > 0 else float("inf")
    netos = [x.neto_x15 for x in lig]
    positivo = (
        all(v is not None for v in netos)
        and float(np.sum(f * np.array([v if v is not None else 0.0 for v in netos]))) > 0
    )
    # Sin las «ya mirada» (la puerta P1-a se juzga con la cartera sin ellas).
    limpias = [i for i in con_vol if i not in ya]
    p_sin: float | None = None
    f_sin: list[float] | None = None
    if ya & set(con_vol) and limpias:
        cl = [ligeras[i].candidata() for i in limpias]
        fl = cs.riesgo_igualado(cl, vol)
        p_sin = _p_de_cartera([ligeras[i] for i in limpias], fl, semilla=semilla, **kw)[0]
        f_sin = [float(x) for x in fl]
    elif not (ya & set(con_vol)):
        p_sin = p_cart
    bh = None
    if all("comprar_y_mantener" in x.descriptivo for x in lig):
        _, r_bh = cs.combinar([(x.dias, x.descriptivo["comprar_y_mantener"]) for x in lig], f)
        bh = {"sharpe": cs.sharpe_anual(r_bh), "media_diaria": float(np.mean(r_bh))}
    fila |= {
        "miembros": [
            {"id": i, "activo": ligeras[i].simbolo, "ya_mirada": i in ya, "factor_riesgo": float(x),
             "n_operaciones": ligeras[i].n_operaciones, "sharpe": ligeras[i].sharpe,
             "n_stops": ligeras[i].n_stops}
            for i, x in zip(con_vol, f, strict=True)
        ],
        "n_operaciones": int(n.sum()), "sharpe": cs.sharpe_anual(rend),
        "sharpe_a": total.sharpe_a, "sharpe_b": total.sharpe_b,
        "minimo_sharpe": total.minimo_sharpe, "vol_diaria": float(np.std(rend, ddof=1)),
        "p": p_cart, "p_por_referencia": por_tipo, "p_sin_ya_miradas": p_sin,
        "factores_sin_ya_miradas": f_sin, "ya_miradas": sorted(ya & set(con_vol)),
        "coste_pct_bruta": coste_pct, "positivo_spread_x15": bool(positivo),
        "n_stops": int(sum(x.n_stops for x in lig)), "comprar_y_mantener": bh,
    }  # fmt: skip
    return fila


def motivos_cartera(fila: dict[str, Any], mz: dict[str, Any]) -> list[str]:
    """Los filtros del plan §4 que no pasa una cartera."""
    if fila.get("motivos") == ["sin_miembros"]:
        return ["sin_miembros"]
    mot: list[str] = []
    if fila["sharpe_a"] <= cs.MIN_SHARPE_MITAD or fila["sharpe_b"] <= cs.MIN_SHARPE_MITAD:
        mot.append("sharpe_mitades")
    if fila["q_bh"] >= cs.Q_BH_MAX:
        mot.append("q_bh")
    if fila["coste_pct_bruta"] >= float(mz["parametros"]["coste_max"]):
        mot.append("coste")
    if not fila["positivo_spread_x15"]:
        mot.append("spread_x15")
    return mot


def embudo_d1(filas: list[dict[str, Any]]) -> dict[str, int]:
    """Cuántas carteras sobreviven a cada filtro, en orden y acumulando."""
    pasos = [
        ("carteras", set()),
        ("sharpe_mitades", {"sharpe_mitades"}),
        ("q_bh", {"sharpe_mitades", "q_bh"}),
        ("coste", {"sharpe_mitades", "q_bh", "coste"}),
        ("spread_x15", {"sharpe_mitades", "q_bh", "coste", "spread_x15"}),
    ]
    return {n: sum(not (set(f["motivos"]) & m) for f in filas) for n, m in pasos}


def resumen_descubrimiento_d1(mz: dict[str, Any], ligeras: dict[str, Ligera]) -> dict[str, Any]:
    """El descubrimiento sellado: una fila por cartera con sus métricas del tramo de descubrimiento
    (nada de la confirmación), Benjamini-Hochberg sobre el p de las carteras de la matriz y los
    filtros del plan §4. Sin propuesta mecánica: Adrián elige una hipótesis o ninguna."""
    ya = {c["id"] for c in mz["combinaciones"] if c["ya_mirada"]}
    filas = [_fila_cartera(mz, cart, ligeras, ya) for cart in mz["carteras"]]
    q = benjamini_hochberg(np.array([f["p"] for f in filas], float))
    for f, qq in zip(filas, q, strict=True):
        f["q_bh"] = float(qq)
        f["motivos"] = motivos_cartera(f, mz)
        f["candidata"] = not f["motivos"]
    return sellar(
        {
            "version": VERSION,
            "fase": FASE,
            "huella_matriz": mz["hash"],
            "vol_objetivo": float(mz["parametros"]["vol_objetivo"]),
            "embudo": embudo_d1(filas),
            "filas": filas,
            "candidatas": [f["hipotesis"] for f in filas if f["candidata"]],
        }
    )


def _si_no(x: bool | None) -> str:
    return "—" if x is None else ("sí" if x else "no")


def _p3(x: float | None) -> str:
    return "—" if x is None else f"{x:.3f}".replace(".", ",")


def _n2(x: float | None) -> str:
    return "—" if x is None else f"{x:.2f}".replace(".", ",")


def informe_descubrimiento_d1_md(d: dict[str, Any], mz: dict[str, Any]) -> str:
    """El informe para que Adrián elija: las siete carteras con sus métricas del descubrimiento."""
    e = d["embudo"]
    coste_max = float(mz["parametros"]["coste_max"])
    out = [
        "# Descubrimiento de la campaña spot en D1 (fase 18)",
        "",
        f"Matriz `{mz['hash'][:16]}`, descubrimiento `{d['hash'][:16]}`. Solo el tramo de "
        "descubrimiento de cada activo (hasta el 2017-12-31): ninguna cifra sale de la "
        "confirmación.",
        "",
        "## El embudo (filtros del plan §4, acumulados)",
        "",
        "| Filtro | Carteras que quedan |",
        "|---|---|",
        f"| Las de la matriz | {e['carteras']} |",
        f"| Sharpe > {cs.MIN_SHARPE_MITAD} en las dos mitades | {e['sharpe_mitades']} |",
        f"| q de BH < {cs.Q_BH_MAX} (sobre las {e['carteras']}) | {e['q_bh']} |",
        f"| Coste < {coste_max:.0%} de la ganancia bruta | {e['coste']} |",
        f"| En positivo con el diferencial ×1,5 (candidatas) | {e['spread_x15']} |",
        "",
        "Con Sharpe real 0 se espera, a lo sumo, una candidata de siete por azar. Los índices "
        "(H6, H7) tienen unos cuatro años de descubrimiento: su potencia es muy baja.",
        "",
        "## Las siete carteras",
        "",
        "Adrián elige **una** (`forja spot-campana elegir H3`) o ninguna (`elegir ninguna`).",
        "",
        "| Hipótesis | Cand. | Miembros | Oper. | Sharpe | Mitad A | Mitad B | p | p sin ya mirada "
        "| q BH | Coste % bruta | +×1,5 | Comprar y mantener (Sharpe) | Stops | No pasa |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for f in sorted(d["filas"], key=lambda x: (-x["minimo_sharpe"], x["hipotesis"])):
        coste = f["coste_pct_bruta"]
        bh = f.get("comprar_y_mantener")
        out.append(
            f"| {f['hipotesis']} {f['nombre']} | {'sí' if f['candidata'] else 'no'} | "
            f"{len(f['miembros'])}/{f['n_miembros']} | {f['n_operaciones']} | {_n2(f['sharpe'])} | "
            f"{_n2(f['sharpe_a'])} | {_n2(f['sharpe_b'])} | {_p3(f['p'])} | "
            f"{_p3(f['p_sin_ya_miradas'])} | {_p3(f['q_bh'])} | "
            f"{'—' if coste is None else f'{100 * coste:.0f} %'} | "
            f"{_si_no(f['positivo_spread_x15'])} | {_n2(None if bh is None else bh['sharpe'])} | "
            f"{f.get('n_stops', 0)} | {', '.join(f['motivos'])} |"
        )  # fmt: skip
    ya = [f for f in d["filas"] if f.get("ya_miradas")]
    if ya:
        out += ["", "## Miembros «ya mirada» (la puerta P1-a se juzga sin ellos)", ""]
        out += [f"- {f['hipotesis']}: {', '.join(f['ya_miradas'])}" for f in ya]
    out += ["", NOTA, ""]
    return "\n".join(out)


# --- La elección de Adrián: una hipótesis o ninguna -----------------------------------------------


def construir_eleccion_d1(
    mz: dict[str, Any], desc: dict[str, Any], hipotesis: str | None, origen: str = "manual"
) -> dict[str, Any]:
    """La elección sellada: **una** hipótesis (su cartera, con los factores de riesgo del
    descubrimiento) o ninguna (`hipotesis: None`: la confirmación no se abre). Los avisos dicen lo
    que la elegida no cumple (la elección sigue siendo de Adrián)."""
    comunes: dict[str, Any] = {
        "version": VERSION, "fase": FASE, "huella_matriz": mz["hash"],
        "huella_descubrimiento": desc["hash"], "origen": origen,
        "vol_objetivo": float(mz["parametros"]["vol_objetivo"]),
    }  # fmt: skip
    if hipotesis is None:
        return sellar({**comunes, "hipotesis": None, "componentes": [], "avisos": []})
    fila = next((f for f in desc["filas"] if f["hipotesis"] == hipotesis), None)
    if fila is None:
        raise ErrorSpot(f"{hipotesis}: no es una cartera de la matriz")
    if not fila["miembros"]:
        raise ErrorSpot(f"{hipotesis}: no tiene miembros con variación en el descubrimiento")
    cart = cartera_de(mz, hipotesis)
    if len(fila["miembros"]) > cs.MAX_COMPONENTES:
        raise ErrorSpot(f"{hipotesis}: más de {cs.MAX_COMPONENTES} miembros")
    por_id = {c["id"]: c for c in mz["combinaciones"]}
    avisos: list[dict[str, Any]] = []
    if fila["motivos"]:
        avisos.append(
            {"codigo": "no_candidata", "componentes": [], "texto":
             f"{hipotesis} no es candidata del descubrimiento: {', '.join(fila['motivos'])}"}
        )  # fmt: skip
    for i in fila["ya_miradas"]:
        avisos.append(
            {"codigo": "ya_mirada", "componentes": [i], "texto":
             f"{i}: pareja activo-familia ya mirada desde 2018: P1-a se juzga sin ella"}
        )  # fmt: skip
    if fila["sin_variacion"]:
        avisos.append(
            {"codigo": "sin_variacion", "componentes": fila["sin_variacion"], "texto":
             f"sin variación en el descubrimiento (fuera de la cartera): {fila['sin_variacion']}"}
        )  # fmt: skip
    return sellar(
        {
            **comunes,
            "hipotesis": hipotesis,
            "nombre": cart["nombre"],
            "componentes": [
                {"id": m["id"], "hash_grafo": por_id[m["id"]]["hash_grafo"],
                 "ya_mirada": bool(m["ya_mirada"]), "factor_riesgo": float(m["factor_riesgo"])}
                for m in fila["miembros"]
            ],
            "factores_sin_ya_miradas": fila["factores_sin_ya_miradas"],
            "avisos": avisos,
        }
    )  # fmt: skip


def comprobar_eleccion_d1(
    eleccion: dict[str, Any], mz: dict[str, Any], desc: dict[str, Any]
) -> None:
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
    if eleccion["hipotesis"] is not None:
        cartera_de(mz, eleccion["hipotesis"])


# --- Las puertas, con y sin swap ------------------------------------------------------------------


def puertas_d1(
    *,
    p_con_swap: float,
    p_sin_swap: float,
    apta_con_swap: bool,
    apta_sin_swap: bool,
    sharpe: float,
    prob_millon: float | None,
    parametros: dict[str, Any],
    todas_ya_miradas: bool,
) -> dict[str, Any]:
    """P1-a (ADR-0065): el contraste con p < 0,01 **con el swap de la ficha y con swap cero**, y
    `forja fondeo` la da por apta con las dos. P1-b solo si P1-a pasa (`cb.puertas`)."""
    pu = cb.puertas(
        p_contraste=max(p_con_swap, p_sin_swap), apta=apta_con_swap and apta_sin_swap,
        sharpe=sharpe, prob_millon=prob_millon, parametros=parametros,
        todas_ya_miradas=todas_ya_miradas,
    )  # fmt: skip
    umbral = parametros["puertas"]["p1a_p"]
    pu["con_swap"] = {"p": p_con_swap, "contraste_ok": p_con_swap < umbral, "apta": apta_con_swap}
    pu["sin_swap"] = {"p": p_sin_swap, "contraste_ok": p_sin_swap < umbral, "apta": apta_sin_swap}
    return pu


# --- La calibración por cartera -------------------------------------------------------------------


@dataclass
class CalibracionHipotesis:
    hipotesis: str
    p: list[float]
    ks_p: float
    rechazo_001: float
    rechazo_005: float
    sin_cartera: int = 0
    con_ventaja: list[dict[str, float]] = field(default_factory=list)

    @property
    def pasa(self) -> bool:
        """El criterio de la fase 17: como mucho el 1 % a p < 0,01 y el 5 % a p < 0,05, y
        KS p > 0,01 (`ALFA_KS`)."""
        return bool(
            self.rechazo_001 <= 0.01 + 1e-9 and self.rechazo_005 <= 0.05 + 1e-9 and self.ks_p > 0.01
        )


def _p_con_efecto(
    universo: list[ComponenteSintetico], ids: list[str], efecto: float, *, vol_objetivo: float,
    remuestreos: int, semilla: int, bloque: int,
) -> float:  # fmt: skip
    """El p de la cartera con un efecto de Sharpe anual `efecto` plantado en su serie de la
    confirmación (con la volatilidad que la cartera tuvo en el descubrimiento: nada de la
    confirmación entra en lo que se planta). La referencia no se toca."""
    from core.banco.contraste_cartera import plantar_efecto

    por_id = {c.candidata.id: c for c in universo}
    comps = [por_id[i] for i in ids]
    f = cs.riesgo_igualado([c.candidata for c in comps], vol_objetivo)
    _, r_desc = cs.combinar([(c.candidata.dias, c.candidata.rend) for c in comps], f)
    dc, rc = cs.combinar([(c.dias_conf, c.rend_conf) for c in comps], f)
    dr, rr = cs.combinar([(c.dias_conf, c.ref_conf) for c in comps], f)
    rc = plantar_efecto(rc, efecto, vol=float(np.std(r_desc, ddof=1)))
    return contraste_cartera(dc, rc, dr, rr, bloque=bloque, remuestreos=remuestreos,
                             semilla=semilla).p  # fmt: skip
