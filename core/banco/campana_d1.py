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

# El inicio fiable de cada activo (plan §1: divisas 2004, AUDUSD 2008, oro 2006). Los índices no
# llevan uno por defecto: sus datos empiezan en 2011–2014 y lo fija `numeros` por densidad; sin él,
# la matriz usa el día del primer dato (`matriz_d1` del flujo, y lo avisa).
INICIOS_DEFECTO: dict[str, str] = {
    **cb.INICIOS_DEFECTO,
    "XAUUSD": "2004-01-01",  # decisión de Adrián: el inicio fiable del oro es 2004 (no 2006)
    "EURGBP": "2004-01-01",
    "EURJPY": "2004-01-01",
}

PARAMETROS_FASE18: dict[str, Any] = {
    **copy.deepcopy(cb.PARAMETROS_DEFECTO),
    "semilla": 20261123,
    "bloque": 20,  # días hábiles (plan §4: bloques de 20 en D1)
    "coste_max": cs.COSTE_MAX,  # plan §4: el 15 %, sin aflojarlo
    "temporalidad": gd.TEMPORALIDAD,
    "min_dias_descubrimiento": 365,  # menos y el activo sale «sin descubrimiento»
    "medida": {
        "version": 3,  # `medida_spot.VERSION_MEDIDA_D1`
        "referencia_con_costes": True,
        # H1–H5: True = signo al azar al 50 %; "permutacion" = los signos de la regla repartidos al
        # azar entre sus posiciones; "rotacion" = los gemelos conservan signo y duración y se
        # desplazan juntos (plan §3b; la que aprobó Adrián el 2026-11-23). H6–H7: ADR-0005 en D1.
        "referencia_signo": "rotacion",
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


# --- Lo que dice numeros.json (docs/spot18/numeros.json) ------------------------------------------


@dataclass(frozen=True)
class Numeros:
    """Lo que la matriz lee de `numeros.json`: las parejas (activo, hipótesis) «ya mirada», el
    inicio fiable de cada activo (`coste_inicio.<a>.datos.primera_fecha_completa`, el primer año
    de densidad completa) y la fecha de su primer dato (`coste_inicio.<a>.dataset.desde`)."""

    parejas: frozenset[tuple[str, str]] = frozenset()
    estado: str = "pendiente"  # «leido» o «pendiente» (el fichero no existe)
    hash: str | None = None  # sha256 canónico del contenido leído
    inicios_fiables: dict[str, str] = field(default_factory=dict)
    primeros_datos: dict[str, str] = field(default_factory=dict)


def leer_numeros(ruta: Path | None) -> Numeros:
    """Lee `numeros.json`: una pareja es «ya mirada» si `parejas[].ya_mirada` es verdadero (tiene
    pruebas de selección o de calibración sobre 2018 o después, en cualquier temporalidad), y se
    marca por (activo, hipótesis) con `hipotesis_en_universo`. Sin el fichero, nada marcado y el
    estado «pendiente» (la entrada queda preparada)."""
    if ruta is None or not Path(ruta).exists():
        return Numeros()
    import json

    n = json.loads(Path(ruta).read_text(encoding="utf-8"))
    parejas = {
        (x["activo"], h)
        for x in n.get("parejas", [])
        if x.get("ya_mirada")
        for h in x.get("hipotesis_en_universo", [])
    }
    ini, primero = {}, {}
    for a, v in n.get("coste_inicio", {}).items():
        fiable = v.get("datos", {}).get("primera_fecha_completa")
        if fiable:
            ini[a] = str(fiable)[:10]
        desde = v.get("dataset", {}).get("desde")
        if desde:
            primero[a] = str(desde)[:10]
    return Numeros(frozenset(parejas), "leido", sha256_canonico(n), ini, primero)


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
    numeros: Numeros | None = None,
    confirmacion_desde: str = CONFIRMACION_DESDE,
    hipotesis: Sequence[str] | None = None,
    exigir_numeros: bool = False,
) -> dict[str, Any]:
    """La matriz de las siete carteras, sellada. `activos[a]`: `dataset_id`, `tf_base`, `corte` (el
    del holdout, ISO), `primer_ts` (el primer dato) y, si se quieren fijar a mano, `inicio` (donde
    empieza el descubrimiento) e `inicio_fiable`. `hipotesis`: las que se miden (solo para pruebas;
    la campaña real lleva las siete).

    **Los tramos de cada activo** (decisión de Adrián, plan §1):

    - *Inicio fiable* (`inicio_fiable`): de `numeros.json`, o el de `INICIOS_DEFECTO`, o el primer
      dato. Las divisas y el oro descubren desde ahí.
    - *Los índices* descubren con **los datos que haya antes de 2018**, aunque no lleguen a la
      densidad del inicio fiable: si empiezan antes, el tramo va marcado `poco_fiable`. Con menos de
      `min_dias_descubrimiento` días (o ninguno) el activo sale `sin_descubrimiento`: sin métricas
      ni calibración, y la hipótesis se puede elegir igual (su factor de riesgo es la media de los
      demás miembros: el informe lo dice).
    - *La confirmación* de cada activo empieza en `confirmacion_desde` o en su inicio fiable, lo que
      sea más tarde, y acaba en el corte del holdout.
    """
    malos = [a for a in activos if a not in gd.ACTIVOS]
    if malos:
        raise ErrorSpot(f"activos que no son del plan: {', '.join(malos)}")
    num = numeros or Numeros()
    if exigir_numeros and num.estado != "leido":
        raise ErrorSpot(
            f"no está {RUTA_NUMEROS}: sin lo ya mirado desde 2018 no se fija la matriz real"
        )
    cal = parametros["calibracion"]
    minimo = int(parametros["min_dias_descubrimiento"])
    tramos: dict[str, dict[str, Any]] = {}
    for a in [x for x in gd.ACTIVOS if x in activos]:
        info = activos[a]
        corte = info["corte"]
        primer_dia = info["primer_ts"][:10]
        fiable = (
            info.get("inicio_fiable")
            or num.inicios_fiables.get(a)
            or INICIOS_DEFECTO.get(a)
            or primer_dia
        )
        es_indice = a in gd.ACTIVOS_INDICES
        desde = info.get("inicio") or (primer_dia if es_indice else fiable)
        conf_desde = max(confirmacion_desde, fiable)
        if not _fecha(conf_desde) < _fecha(corte):
            raise ErrorSpot(f"{a}: la confirmación ({conf_desde}) empieza tras el corte")
        dias = (_fecha(confirmacion_desde) - _fecha(desde)).days
        sin_desc = dias < minimo
        partida = False
        corte_cal = None
        if not sin_desc:
            partida = not _fecha(desde) < _fecha(cal["corte"]) < _fecha(confirmacion_desde)
            corte_cal = _mitad(desde, confirmacion_desde) if partida else cal["corte"]
        tramos[a] = {
            "inicio": desde,
            "inicio_fiable": fiable,
            "primer_dato": primer_dia,
            "poco_fiable": (not sin_desc) and _fecha(desde) < _fecha(fiable),
            "sin_descubrimiento": sin_desc,
            "descubrimiento": None if sin_desc else {"desde": desde, "hasta": confirmacion_desde},
            "confirmacion": {"desde": conf_desde, "hasta": corte},  # hasta: el holdout
            "calibracion": None
            if sin_desc
            else {
                "descubrimiento": {"desde": desde, "hasta": corte_cal},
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
            combos.append(
                {
                    "id": g.clave, "hipotesis": h.id, "activo": a, "entrada": g.entrada.nombre,
                    "familia": h.entrada.familia, "lado": g.lado, "salida": g.salida,
                    "hash_grafo": g.hash, "ya_mirada": (a, h.id) in num.parejas,
                    "sin_descubrimiento": tramos[a]["sin_descubrimiento"],
                    "poco_fiable": tramos[a]["poco_fiable"],
                }
            )  # fmt: skip
            miembros.append(g.clave)
        if not miembros:
            continue
        if len(miembros) > cs.MAX_COMPONENTES:
            raise ErrorSpot(f"{h.id}: {len(miembros)} miembros (el máximo es {cs.MAX_COMPONENTES})")
        propios = [c for c in combos if c["hipotesis"] == h.id]
        carteras.append(
            {
                "hipotesis": h.id, "nombre": h.nombre, "fuente": h.fuente, "universo": h.universo,
                "familia": h.entrada.familia, "lados": list(h.lados), "miembros": miembros,
                "ya_miradas": [c["id"] for c in propios if c["ya_mirada"]],
                "sin_descubrimiento": [c["id"] for c in propios if c["sin_descubrimiento"]],
                "poco_fiables": [c["id"] for c in propios if c["poco_fiable"]],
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
                "estado": num.estado,
                "hash": num.hash,
                "inicios_fiables": dict(sorted(num.inicios_fiables.items())),
            },
            "parejas_ya_miradas": sorted([a, h] for a, h in num.parejas),
            "combinaciones": combos,
            "carteras": carteras,
            "totales": {
                "combinaciones": len(combos),
                "pruebas": len(carteras),  # las pruebas de la campaña: una por cartera
                "ya_miradas": sum(c["ya_mirada"] for c in combos),
                "sin_descubrimiento": sum(c["sin_descubrimiento"] for c in combos),
                "poco_fiables": sum(c["poco_fiable"] for c in combos),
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
                "sin_descubrimiento": "sin métricas; factor de riesgo = la media de los demás "
                "miembros de su cartera",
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


def con_descubrimiento(mz: dict[str, Any]) -> list[dict[str, Any]]:
    """Las combinaciones que se miden en el descubrimiento y la calibración (las que tienen
    tramo de descubrimiento)."""
    return [c for c in mz["combinaciones"] if not c.get("sin_descubrimiento")]


def factores_cartera(
    candidatas: dict[str, Candidata | None], ids: list[str], vol_objetivo: float
) -> tuple[np.ndarray, list[str]]:
    """El factor de riesgo de cada miembro (en el orden de `ids`): el riesgo igualado con lo del
    descubrimiento para los que lo tienen (`cs.riesgo_igualado`) y, para los que no (sin
    descubrimiento, o sin variación), la **media** de los demás. Sin ninguno con descubrimiento no
    se puede igualar el riesgo. Da también el origen de cada factor."""
    con = [i for i in ids if (c := candidatas.get(i)) is not None and c.vol > 0]
    if not con:
        raise ErrorSpot("ningún miembro tiene descubrimiento: no se puede igualar el riesgo")
    f = cs.riesgo_igualado([candidatas[i] for i in con], vol_objetivo)  # type: ignore[misc]
    por_id = dict(zip(con, (float(x) for x in f), strict=True))
    relleno = float(np.mean(f))
    out = np.array([por_id.get(i, relleno) for i in ids])
    origen = ["descubrimiento" if i in por_id else "media de la cartera" for i in ids]
    return out, origen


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
    por_id = {c["id"]: c for c in mz["combinaciones"]}
    sin_desc = [i for i in ids if por_id[i].get("sin_descubrimiento")]
    medibles = [i for i in ids if i not in sin_desc]
    faltan = [i for i in medibles if i not in ligeras]
    if faltan:
        raise ErrorSpot(
            f"faltan {len(faltan)} medidas del descubrimiento (la primera: {faltan[0]})"
        )
    con_vol = [i for i in medibles if float(np.std(ligeras[i].rend)) > 0]
    sin_vol = [i for i in medibles if i not in con_vol]
    fila: dict[str, Any] = {
        "hipotesis": cart["hipotesis"], "nombre": cart["nombre"], "universo": cart["universo"],
        "fuente": cart["fuente"], "n_miembros": len(ids), "sin_variacion": sin_vol,
        "sin_descubrimiento": sin_desc, "poco_fiables": list(cart.get("poco_fiables", [])),
        "ya_miradas": sorted(ya & set(ids)),
    }  # fmt: skip
    if not con_vol:
        return {**fila, "miembros": [], "motivos": ["sin_descubrimiento"], "candidata": False,
                "p": 1.0, "p_por_referencia": {}, "p_sin_ya_miradas": None, "q_bh": 1.0,
                "n_operaciones": 0, "sharpe": 0.0, "sharpe_a": 0.0, "sharpe_b": 0.0,
                "minimo_sharpe": 0.0, "coste_pct_bruta": float("inf"),
                "positivo_spread_x15": False, "n_stops": 0, "factores_sin_ya_miradas": None,
                "comprar_y_mantener": None}  # fmt: skip
    cand = {i: ligeras[i].candidata(ya_mirada=i in ya) if i in con_vol else None for i in ids}
    f_todos, origen = factores_cartera(cand, ids, vol)
    f_de = dict(zip(ids, (float(x) for x in f_todos), strict=True))
    lig = [ligeras[i] for i in con_vol]
    cands = [cand[i] for i in con_vol]
    f = np.array([f_de[i] for i in con_vol])
    semilla = cb.semilla_de(p["semilla"], "descubrimiento", cart["hipotesis"])
    kw = {"bloque": int(p["bloque"]), "remuestreos": int(p["remuestreos_cartera"])}
    p_cart, por_tipo = _p_de_cartera(lig, f, semilla=semilla, **kw)
    dias, rend = cs.combinar([(c.dias, c.rend) for c in cands], f)  # type: ignore[union-attr]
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
    # Sin las «ya mirada» (la puerta P1-a se juzga con la cartera sin ellas): se reigualan los
    # que quedan, y los que no tienen descubrimiento llevan la media de esos.
    limpias = [i for i in ids if i not in ya]
    limpias_vol = [i for i in con_vol if i not in ya]
    p_sin: float | None = None
    f_sin: dict[str, float] | None = None
    if not (ya & set(ids)):
        p_sin = p_cart
    elif limpias_vol:
        fl, _ = factores_cartera({i: cand[i] for i in limpias}, limpias, vol)
        f_sin = dict(zip(limpias, (float(x) for x in fl), strict=True))
        p_sin = _p_de_cartera(
            [ligeras[i] for i in limpias_vol], np.array([f_sin[i] for i in limpias_vol]),
            semilla=semilla, **kw,
        )[0]  # fmt: skip
    bh = None
    if all("comprar_y_mantener" in x.descriptivo for x in lig):
        _, r_bh = cs.combinar([(x.dias, x.descriptivo["comprar_y_mantener"]) for x in lig], f)
        bh = {"sharpe": cs.sharpe_anual(r_bh), "media_diaria": float(np.mean(r_bh))}
    fila |= {
        "miembros": [
            {"id": i, "activo": por_id[i]["activo"], "ya_mirada": i in ya,
             "sin_descubrimiento": i in sin_desc, "poco_fiable": bool(por_id[i].get("poco_fiable")),
             "factor_riesgo": f_de[i], "origen_factor": o,
             "n_operaciones": ligeras[i].n_operaciones if i in ligeras else 0,
             "sharpe": ligeras[i].sharpe if i in ligeras else None,
             "n_stops": ligeras[i].n_stops if i in ligeras else 0}
            for i, o in zip(ids, origen, strict=True)
        ],
        "n_operaciones": int(n.sum()), "sharpe": cs.sharpe_anual(rend),
        "sharpe_a": total.sharpe_a, "sharpe_b": total.sharpe_b,
        "minimo_sharpe": total.minimo_sharpe, "vol_diaria": float(np.std(rend, ddof=1)),
        "p": p_cart, "p_por_referencia": por_tipo, "p_sin_ya_miradas": p_sin,
        "factores_sin_ya_miradas": f_sin,
        "coste_pct_bruta": coste_pct, "positivo_spread_x15": bool(positivo),
        "n_stops": int(sum(x.n_stops for x in lig)), "comprar_y_mantener": bh,
    }  # fmt: skip
    return fila


def motivos_cartera(fila: dict[str, Any], mz: dict[str, Any]) -> list[str]:
    """Los filtros del plan §4 que no pasa una cartera."""
    if fila.get("motivos") == ["sin_descubrimiento"]:
        return ["sin_descubrimiento"]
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
    pf = [f for f in d["filas"] if f.get("poco_fiables")]
    sd = [f for f in d["filas"] if f.get("sin_descubrimiento")]
    if pf or sd:
        out += ["", "## Descubrimiento de los índices (decisión de Adrián)", ""]
        out += [
            f"- {f['hipotesis']}: datos anteriores al inicio fiable (poco fiables): "
            f"{', '.join(f['poco_fiables'])}"
            for f in pf
        ]
        out += [
            f"- {f['hipotesis']}: sin descubrimiento (sin métricas; su riesgo es la media de los "
            f"demás): {', '.join(f['sin_descubrimiento'])}"
            for f in sd
        ]
    out += ["", NOTA, ""]
    return "\n".join(out)


# --- La elección de Adrián: una hipótesis o ninguna -----------------------------------------------


def construir_eleccion_d1(
    mz: dict[str, Any], desc: dict[str, Any], hipotesis: str | None, origen: str = "manual"
) -> dict[str, Any]:
    """La elección sellada: **una** hipótesis (su cartera, con los factores de riesgo del
    descubrimiento; los miembros sin descubrimiento llevan la media de los demás) o ninguna
    (`hipotesis: None`: la confirmación no se abre). Los avisos dicen lo que la elegida no cumple
    (la elección sigue siendo de Adrián). Sin ningún miembro con descubrimiento no se puede
    igualar el riesgo."""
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
        raise ErrorSpot(
            f"{hipotesis}: ningún miembro tiene descubrimiento: no se puede igualar el riesgo"
        )
    cart = cartera_de(mz, hipotesis)
    if len(fila["miembros"]) > cs.MAX_COMPONENTES:
        raise ErrorSpot(f"{hipotesis}: más de {cs.MAX_COMPONENTES} miembros")
    por_id = {c["id"]: c for c in mz["combinaciones"]}
    avisos: list[dict[str, Any]] = []

    def aviso(codigo: str, comps: list[str], texto: str) -> None:
        avisos.append({"codigo": codigo, "componentes": comps, "texto": texto})

    if fila["motivos"]:
        aviso("no_candidata", [], f"{hipotesis} no es candidata del descubrimiento: "
              f"{', '.join(fila['motivos'])}")  # fmt: skip
    for i in fila["ya_miradas"]:
        aviso("ya_mirada", [i], f"{i}: pareja activo-hipótesis ya mirada desde 2018: P1-a se "
              "juzga sin ella")  # fmt: skip
    if fila["sin_descubrimiento"]:
        sd = fila["sin_descubrimiento"]
        aviso("sin_descubrimiento", sd, f"sin descubrimiento (sin métricas; su riesgo es la "
              f"media de los demás): {sd}")  # fmt: skip
    if fila["poco_fiables"]:
        aviso("poco_fiable", fila["poco_fiables"], "descubrimiento con datos anteriores al inicio "
              f"fiable (poco fiables): {fila['poco_fiables']}")  # fmt: skip
    if fila["sin_variacion"]:
        aviso("sin_variacion", fila["sin_variacion"], "sin variación en el descubrimiento: "
              f"{fila['sin_variacion']}")  # fmt: skip
    return sellar(
        {
            **comunes,
            "hipotesis": hipotesis,
            "nombre": cart["nombre"],
            "componentes": [
                {"id": m["id"], "hash_grafo": por_id[m["id"]]["hash_grafo"],
                 "ya_mirada": bool(m["ya_mirada"]), "factor_riesgo": float(m["factor_riesgo"]),
                 "origen_factor": m["origen_factor"]}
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


def p_con_efecto(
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


def contraste_de_confirmacion(
    conf: dict[str, Ligera],
    ids: list[str],
    factores: np.ndarray,
    ya: set[str],
    f_sin_ya: dict[str, float] | None,
    tipo: str,
    *,
    bloque: int,
    remuestreos: int,
    semilla: int,
) -> dict[str, Any]:
    """El contraste de la cartera confirmada contra su referencia `tipo`, a los factores de riesgo
    del descubrimiento (`factores`, en el orden de `ids`, con la media para los que no tienen), y,
    si hay «ya mirada», el mismo sin ellas con sus factores reigualados (`f_sin_ya`); la puerta
    P1-a usa ese. Da el p, el Sharpe de la confirmación y la diferencia diaria media."""
    lig = [conf[i] for i in ids]
    c = contraste_de_cartera(lig, factores, tipo, bloque=bloque, remuestreos=remuestreos,
                             semilla=semilla)  # fmt: skip
    _, rc = cs.combinar([(x.dias, x.rend) for x in lig], factores)
    out: dict[str, Any] = {"p": c.p, "media_diaria": c.media, "dias": c.n,
                           "sharpe": cs.sharpe_anual(rc)}  # fmt: skip
    limpias = [i for i in ids if i not in ya]
    if not (ya & set(ids)):
        out |= {"p_sin_ya_miradas": c.p, "p_p1a": c.p, "sharpe_puerta": out["sharpe"]}
    elif limpias and f_sin_ya is not None:
        fl = np.array([f_sin_ya[i] for i in limpias])
        cl = contraste_de_cartera([conf[i] for i in limpias], fl, tipo, bloque=bloque,
                                  remuestreos=remuestreos, semilla=semilla)  # fmt: skip
        _, rl = cs.combinar([(conf[i].dias, conf[i].rend) for i in limpias], fl)
        out |= {"p_sin_ya_miradas": cl.p, "p_p1a": cl.p, "sharpe_puerta": cs.sharpe_anual(rl)}
    else:  # todo lo elegido es «ya mirada»: no hay nada que juzgar
        out |= {"p_sin_ya_miradas": None, "p_p1a": 1.0, "sharpe_puerta": None}
    return out
