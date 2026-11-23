# ruff: noqa: E501
"""Los números del paso 2 del plan de la fase 18 (docs/plan-fase-18.md).

Solo lectura: no mide ninguna estrategia ni escribe en el registro. El registro se abre en modo
solo lectura y solo se consultan simbolo, tipo, timeframe, desde, hasta, cuenta_seleccion y
params_json (nunca metricas_json ni ningún resultado). Del almacén solo se leen barras anteriores
al corte del holdout de cada activo. Nada se escribe en D:\\Cerebro.

Reutiliza del guion de la fase 17 (docs/objetivo-1m/referencia/numeros.py, versión 2) sus
funciones de fechas, de registro, de criterio de densidad y de unidades, sin cambiar su salida.
Lo nuevo:

1. Lo ya mirado desde 2018, por activo y por familia de las 7 hipótesis del plan (`familia_f18`),
   para los 18 activos. Ojo: `hasta` del registro es exclusivo (las barras terminan en `hasta`
   o antes, como `recortar`), así que una prueba que acaba el 2018-01-01 NO mira 2018. El guion
   de la fase 17 comparaba con `>=` y habría contado como «mirado» todo el descubrimiento de la
   fase 17 (que acaba justo el 2018-01-01); aquí se compara con `>`.
2. El coste de ida y vuelta frente al ATR(14) en D1 de los 18, con `coste_operacion` del motor
   (ADR-0064), solo con barras anteriores al corte.
3. El inicio fiable por densidad (el mismo criterio de la versión 2).
4. Qué admite FXIFY, según lo que consta en el repo (`fxify.json`, respuestas de soporte, capturas).

Uso (desde la raíz del repo):
    uv run python docs/spot18/numeros.py
Opciones: --hasta-id N, --sin-cache, --fecha AAAA-MM-DD.
Determinista: sin azar. Resultados parciales (barras D1 por activo) en %TEMP%/forja_numeros18.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import re
import sqlite3
import sys
import tempfile
from datetime import UTC, date, datetime
from pathlib import Path

import numpy as np
import pyarrow as pa

RAIZ_REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ_REPO))

from cli.config import raiz_almacen  # noqa: E402
from core.data.almacen import Almacen  # noqa: E402
from core.data.ficha import fichas_ejemplo  # noqa: E402
from core.data.formato import leer_parquet  # noqa: E402
from core.data.remuestreo import TF_NS, remuestrear  # noqa: E402
from core.data.tiempo import Calendario  # noqa: E402
from core.engine.nucleo import coste_operacion  # noqa: E402
from core.flujos.backtest import elegir_dataset  # noqa: E402
from core.indicators.volatilidad import atr  # noqa: E402
from core.validate.particion import recortar  # noqa: E402


def _cargar_f17():
    ruta = RAIZ_REPO / "docs" / "objetivo-1m" / "referencia" / "numeros.py"
    spec = importlib.util.spec_from_file_location("numeros_f17", ruta)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


F17 = _cargar_f17()
ns = F17.ns
iso = F17.iso
restar_anios = F17.restar_anios
abrir_registro_ro = F17.abrir_registro_ro
cortes_registro = F17.cortes_registro
criterio_datos = F17.criterio_datos
unidad_precio = F17.unidad_precio

VERSION_GUION = 1
DIVISAS_ORO = ["EURUSD", "GBPUSD", "USDJPY", "USDCHF", "USDCAD", "AUDUSD", "NZDUSD", "EURGBP",
               "EURJPY", "XAUUSD"]
INDICES = ["ES", "NQ", "USA30.IDX", "GDAXI", "EUS.IDX", "CHE.IDX", "FRA.IDX", "GBR.IDX"]
ACTIVOS = DIVISAS_ORO + INDICES
FAMILIAS = ["momento", "cruce_ema", "ruptura", "cambio_mes", "rsi_corto"]
# Hipótesis del plan (§2) y la familia a la que pertenece cada una, con su universo.
HIPOTESIS = {
    "H1": ("momento", "Momento de 252 días", DIVISAS_ORO),
    "H2": ("momento", "Momento de 63 días", DIVISAS_ORO),
    "H3": ("cruce_ema", "Cruce EMA 50/200", DIVISAS_ORO),
    "H4": ("ruptura", "Ruptura 55/20", DIVISAS_ORO),
    "H5": ("ruptura", "Ruptura 20/10", DIVISAS_ORO),
    "H6": ("cambio_mes", "Cambio de mes en índices", INDICES),
    "H7": ("rsi_corto", "RSI(2) con SMA(200) en índices", INDICES),
}
DESDE_TRAMO = "2018-01-01"
TF_D1 = "D1"
ATR_PERIODO = 14
VENTANA_RECIENTE_ANIOS = 3
DIAS_COLA = 6  # días de M1 que se toman del año vecino para no partir un día de bróker
DIR = RAIZ_REPO / "docs" / "spot18"

# Lo que consta de FXIFY (solo lectura de docs/fondeo/empresas/fxify.json, respuestas/ y
# capturas/; no se entra en ninguna web). Ver el texto de `md` para las fuentes.
FXIFY_CONSTA = {a: "no consta" for a in ACTIVOS}


# --------------------------------------------------------------------------------------
# Familias de las 7 hipótesis


_IA = ("agente", "enjambre", "lstm", "perceptron", "puerta", "baja_limite", "venta_ia")


def _prefijos(params: dict) -> set[str]:
    return {k.split(".")[0] for k in params}


def familia_f18(tipo: str, params: dict) -> tuple[str | None, str]:
    """(familia, motivo): una de las cinco familias de las 7 hipótesis, o None con el motivo.

    Solo mira el tipo y los parámetros (nombres de nodo y valores), nunca métricas. Es por tipo de
    regla, no por ventana: «momento» cubre H1 y H2; «ruptura», H4 y H5. Los parámetros exactos
    de cada hipótesis se cuentan aparte (`exactos_f18`). Reglas, en este orden:
    - nodos de IA: mezcla, sin familia;
    - campañas quantlab con patrón: «senales:RSI...» es RSI; «calendario:primeros/últimos 5 días
      del mes» es cambio de mes; el resto (hora, sesión, racha, vela, mes concreto...), otra regla;
    - reglas importadas (`binaria.regla`): «rsi» es RSI; el resto, otra regla;
    - rangos de sesión (`rango.*`): otra regla;
    - nodos de grafo: `roc*` momento; `ema*`/`ema_rapida`+`ema_lenta`/`rapida`+`lenta` cruce de
      medias; `canal*`/`donchian` ruptura; `rsi*` RSI; si encajan varias familias, mezcla;
      `bollinger*`, `atr`+`rango`... y lo demás, otra regla.
    """
    pref = _prefijos(params)
    if pref & set(_IA):
        return None, "ia"
    patron = params.get("campana.patron") or params.get("binaria.patron")
    if isinstance(patron, str):
        base = patron.split("@")[0].lower()
        if base.startswith("senales:rsi"):
            return "rsi_corto", ""
        # En el registro las tildes de estos patrones están estropeadas (U+FFFD): «.» las admite.
        if re.fullmatch(r"calendario:(primeros|.ltimos) 5 d.as del mes", base):
            return "cambio_mes", ""
        return None, "otra_regla"
    regla = params.get("binaria.regla")
    if isinstance(regla, str):
        return ("rsi_corto", "") if "rsi" in regla.lower() else (None, "otra_regla")
    if tipo == "quantlab":
        return None, "sin_identificar"
    if "rango.desde_hora" in params or "rango.hasta_hora" in params:
        return None, "otra_regla"
    fams: set[str] = set()
    for p in pref:
        if re.fullmatch(r"roc\d*", p):
            fams.add("momento")
        elif re.fullmatch(r"ema\d+|ema_rapida|ema_lenta", p):
            fams.add("cruce_ema")
        elif re.fullmatch(r"canal\d*|donchian\d*", p):
            fams.add("ruptura")
        elif re.fullmatch(r"rsi\d*", p):
            fams.add("rsi_corto")
    if {"rapida", "lenta"} <= pref:
        fams.add("cruce_ema")
    if len(fams) == 1:
        return next(iter(fams)), ""
    if len(fams) > 1:
        return None, "mezcla"
    if pref & {"bollinger", "bollinger1", "banda", "bandas"} or any(
        p.startswith("bollinger") for p in pref
    ):
        return None, "otra_regla"
    return None, "sin_identificar"


def exactos_f18(tipo: str, tf: str, params: dict) -> list[str]:
    """Hipótesis cuyos parámetros numéricos coinciden con los de la prueba (mismo número de barras;
    solo H1/H2 miran la temporalidad, porque 252 y 63 son días)."""
    if tipo not in ("backtest", "azar", "optimizacion"):
        return []
    out: list[str] = []
    if params.get("ema1.periodo") == 50 and params.get("ema2.periodo") == 200:
        out.append("H3")
    barras = params.get("canal1.barras")
    if barras == 55:
        out.append("H4")
    if barras == 20:
        out.append("H5")
    if tf == TF_D1:
        per = params.get("roc1.periodo", params.get("roc.periodo"))
        if per == 252:
            out.append("H1")
        if per == 63:
            out.append("H2")
    rsi = params.get("rsi1.periodo", params.get("rsi.periodo"))
    if rsi == 2 and params.get("sma1.periodo") == 200:
        out.append("H7")
    return out


def numero_lo_mirado(con: sqlite3.Connection, cortes: dict[str, str], max_id: int) -> dict:
    """Pruebas que miraron el tramo [2018-01-01, corte del holdout) de cada activo, por familia.

    Una prueba cuenta si desde < corte y hasta > 2018-01-01 (`hasta` exclusivo). Las que acaban
    exactamente el 2018-01-01 se cuentan aparte. Las sin fechas, también aparte.
    """
    desde_ns = ns(DESDE_TRAMO + "T00:00:00Z")
    res: dict = {}
    for s in ACTIVOS:
        corte = cortes.get(s)
        if corte is None:
            res[s] = {"corte": None, "motivo": "sin corte de holdout registrado"}
            continue
        corte_ns = ns(corte)
        por_fam: dict[str, dict] = {}
        exactos: dict[str, dict] = {}
        motivos: dict[str, int] = {}
        sin_fechas = termina_en_2018 = total = prueba_total = 0
        for tipo, tf, sel, d, h, pj in con.execute(
            "SELECT tipo, timeframe, cuenta_seleccion, desde, hasta, params_json FROM prueba "
            "WHERE simbolo = ? AND id <= ?", (s, max_id),
        ):
            prueba_total += 1
            if d is None or h is None:
                sin_fechas += 1
                continue
            try:
                dn, hn = ns(d), ns(h)
            except ValueError:
                sin_fechas += 1
                continue
            if dn >= corte_ns:
                continue
            if hn == desde_ns:
                termina_en_2018 += 1
                continue
            if hn < desde_ns:
                continue
            total += 1
            params = json.loads(pj)
            fam, motivo = familia_f18(tipo, params)
            clave = fam or "sin_familia"
            if fam is None:
                motivos[motivo] = motivos.get(motivo, 0) + 1
            e = por_fam.setdefault(clave, {"seleccion": 0, "calibracion": 0, "por_tf": {}})
            e["seleccion" if sel == 1 else "calibracion"] += 1
            e["por_tf"][tf] = e["por_tf"].get(tf, 0) + 1
            for h_ in exactos_f18(tipo, tf, params):
                x = exactos.setdefault(h_, {"seleccion": 0, "calibracion": 0})
                x["seleccion" if sel == 1 else "calibracion"] += 1
        res[s] = {
            "corte": corte,
            "pruebas_en_registro": prueba_total,
            "total_desde_2018": total,
            "sin_fechas": sin_fechas,
            "terminan_el_2018_01_01": termina_en_2018,
            "por_familia": {k: por_fam[k] for k in sorted(por_fam)},
            "parametros_exactos": {k: exactos[k] for k in sorted(exactos)},
            "sin_familia_por_motivo": dict(sorted(motivos.items())),
        }
    return res


def parejas_miradas(n1: dict) -> list[dict]:
    """Parejas (activo, familia) con pruebas de selección desde 2018 («ya miradas» por §4 del
    plan). Se anota también las que solo tienen calibración, y si la pareja está en el universo de
    alguna hipótesis."""
    out = []
    for s in ACTIVOS:
        r = n1.get(s)
        if r is None or r.get("corte") is None:
            continue
        for f in FAMILIAS:
            e = r["por_familia"].get(f)
            if e is None:
                continue
            hips = [h for h, (fam, _, uni) in HIPOTESIS.items() if fam == f and s in uni]
            out.append({
                "activo": s, "familia": f, "seleccion": e["seleccion"],
                "calibracion": e["calibracion"], "por_tf": e["por_tf"],
                "hipotesis_en_universo": hips,
                "ya_mirada": e["seleccion"] > 0,
            })
    return out


# --------------------------------------------------------------------------------------
# Barras D1 solo anteriores al corte


def barras_d1(almacen: Almacen, ds_id: str, simbolo: str, ficha, corte_ns: int) -> dict:
    """Barras D1 (día del bróker, remuestreadas de M1 con el calendario de la ficha) que terminan
    antes del corte, y la densidad anual (barras M15 distintas por año natural completo anterior
    al del corte, como la versión 2). Cada año se remuestrea con unos días de M1 de los años
    vecinos para no partir el día que cruza el año nuevo. El diferencial de cada barra es el de la
    primera M1 de su día (lo que paga una entrada a la apertura de D1): `ask_open - open`, o el
    `spread` en puntos si esa M1 no tiene ask."""
    cal = Calendario(ficha.zona_sesion, ficha.cierre_diario)
    carpeta = almacen.ruta(ds_id) / simbolo / "M1"
    anio_corte = datetime.fromtimestamp(corte_ns / 1e9, tz=UTC).year
    ficheros = {int(p.stem): p for p in carpeta.glob("*.parquet") if int(p.stem) <= anio_corte}
    anios = sorted(ficheros)
    cola_ns = DIAS_COLA * 86_400 * 10**9
    densidad: dict[int, int] = {}
    cache: dict[int, pa.Table] = {}

    def tabla(a: int):
        if a not in ficheros:
            return None
        if a not in cache:
            t = leer_parquet(ficheros[a])
            if a < anio_corte:
                densidad[a] = int(np.unique(t.column("ts").to_numpy() // TF_NS["M15"]).size)
            cache[a] = t
        return cache[a]

    acum: dict[str, list[np.ndarray]] = {k: [] for k in ("ts", "o", "h", "lo", "c", "esp")}
    sin_ask = 0
    for a in anios:
        partes = []
        ant, cur, sig = tabla(a - 1), tabla(a), tabla(a + 1)
        if ant is not None and ant.num_rows:
            t_ant = ant.column("ts").to_numpy()
            partes.append(ant.filter(pa.array(t_ant >= t_ant[-1] - cola_ns)))
        partes.append(cur)
        if sig is not None and sig.num_rows:
            t_sig = sig.column("ts").to_numpy()
            partes.append(sig.filter(pa.array(t_sig <= t_sig[0] + cola_ns)))
        for k in [k for k in cache if k < a - 1]:
            del cache[k]
        t = recortar(pa.concat_tables(partes), 0, corte_ns, TF_NS["M1"])
        if t.num_rows == 0:
            continue
        ag = remuestrear(t, "M1", TF_D1, cal)
        tb = ag.tabla
        ts_b = tb.column("ts").to_numpy()
        ini = ns(f"{a}-01-01T00:00:00Z")
        fin = ns(f"{a + 1}-01-01T00:00:00Z")
        keep = (ts_b >= ini) & (ts_b < fin) & (ts_b + TF_NS[TF_D1] <= corte_ns)
        if not keep.any():
            continue
        i0 = ag.i0[keep]
        b_open = ag.base.column("open").to_numpy(zero_copy_only=False)
        b_ask = np.asarray(ag.base.column("ask_open").to_numpy(zero_copy_only=False), np.float64)
        b_sp = np.asarray(ag.base.column("spread").to_numpy(zero_copy_only=False), np.float64)
        o_m1 = np.asarray(b_open, np.float64)[i0]
        ask = b_ask[i0]
        esp = np.where(np.isfinite(ask), ask - o_m1, b_sp[i0] * ficha.punto)
        sin_ask += int((~np.isfinite(ask)).sum())
        acum["ts"].append(ts_b[keep])
        acum["o"].append(np.asarray(tb.column("open").to_numpy(zero_copy_only=False), np.float64)[keep])
        acum["h"].append(np.asarray(tb.column("high").to_numpy(zero_copy_only=False), np.float64)[keep])
        acum["lo"].append(np.asarray(tb.column("low").to_numpy(zero_copy_only=False), np.float64)[keep])
        acum["c"].append(np.asarray(tb.column("close").to_numpy(zero_copy_only=False), np.float64)[keep])
        acum["esp"].append(esp)
    barras = {k: (np.concatenate(v) if v else np.zeros(0)) for k, v in acum.items()}
    barras["ts"] = barras["ts"].astype(np.int64)
    return {"barras": barras, "densidad": densidad, "sin_ask": sin_ask, "anio_corte": anio_corte}


def comision_d1(ficha, precio: np.ndarray, conv: np.ndarray) -> np.ndarray:
    """Comisión de ida y vuelta por unidad de contrato, en unidades de precio (divisa de
    beneficio), con `coste_operacion` del motor para un lote. En el modo por lote (USD, ADR-0064)
    la divide entre `conv` (divisa de beneficio a USD); en el modo porcentual (oro e índices) la
    comisión ya sale en la divisa de beneficio y `conv` no interviene."""
    modo = {"ninguna": 0, "por_lote_ida_vuelta": 1, "pct_nominal_ida_vuelta": 2}[ficha.comision_modo]
    out = np.empty(len(precio))
    for i, p in enumerate(precio):
        _, com, _ = coste_operacion(
            1.0, float(p), float(p), 1.0, 0.0, ficha.contrato, ficha.punto, modo, ficha.comision,
            0, 0.0, 0.0, float(conv[i]),
        )
        out[i] = com / ficha.contrato
    return out


def serie_conversion(ficha, simbolo: str, b: dict, d1: dict[str, dict]) -> tuple[np.ndarray, str]:
    """Valor de una unidad de la divisa de beneficio en USD a la apertura de cada barra D1 de
    `b`, y de dónde sale. Con USD de beneficio, 1; con USD de base (USDJPY...), 1/apertura propia;
    con otras (EURGBP, EURJPY), la apertura D1 de GBPUSD o 1/USDJPY de la misma fecha."""
    n = len(b["ts"])
    if ficha.divisa_beneficio == "USD":
        return np.ones(n), "ninguna (gana en USD)"
    if ficha.comision_modo != "por_lote_ida_vuelta":
        return np.ones(n), "no interviene (comisión porcentual)"
    if ficha.divisa_base == "USD":
        return 1.0 / b["o"], "1 / apertura propia"
    par = {"GBP": ("GBPUSD", False), "JPY": ("USDJPY", True)}.get(ficha.divisa_beneficio)
    if par is None or par[0] not in d1:
        return np.ones(n), f"sin conversión (no se usa: {ficha.comision_modo})"
    ref = d1[par[0]]
    i = np.searchsorted(ref["ts"], b["ts"], side="right") - 1
    v = ref["o"][np.maximum(i, 0)]
    return (1.0 / v if par[1] else v), f"apertura D1 de {par[0]}"


def estadisticas(b: dict, ficha, conv: np.ndarray, desde_ns: int | None) -> dict:
    nombre_u, tam_u = unidad_precio(ficha)
    if len(b["ts"]) < ATR_PERIODO + 1:
        return {"n_barras": len(b["ts"])}
    a = atr(b["h"], b["lo"], b["c"], ATR_PERIODO)
    sel = np.isfinite(a) & np.isfinite(b["esp"])
    if desde_ns is not None:
        sel &= b["ts"] >= desde_ns
    if not sel.any():
        return {"n_barras": 0}
    com = comision_d1(ficha, b["o"][sel], conv[sel])
    esp = b["esp"][sel]
    m_coste = float(np.median(esp + com))
    m_atr = float(np.median(a[sel]))
    return {
        "n_barras": int(sel.sum()),
        "mediana_diferencial_precio": float(np.median(esp)),
        "mediana_comision_precio": float(np.median(com)),
        "mediana_coste_precio": m_coste,
        "mediana_coste_unidades": m_coste / tam_u,
        "unidad": nombre_u,
        "mediana_atr14_precio": m_atr,
        "mediana_atr14_unidades": m_atr / tam_u,
        "coste_entre_atr": m_coste / m_atr,
    }


def datos_activo(almacen: Almacen, s: str, corte: str, cache_dir: Path, usar_cache: bool) -> dict:
    """Barras D1 y densidad de un activo (en caché: se guardan las barras, no los costes)."""
    ficha = fichas_ejemplo()[s]
    ds = elegir_dataset(almacen, s, None)
    clave = {"guion": VERSION_GUION, "dataset": ds.dataset_id, "corte": corte}
    f_json = cache_dir / f"{s}.json"
    f_npz = cache_dir / f"{s}.npz"
    if usar_cache and f_json.exists() and f_npz.exists():
        g = json.loads(f_json.read_text(encoding="utf-8"))
        if g.get("clave") == clave:
            z = np.load(f_npz)
            return {"ds": g["ds"], "densidad": {int(k): v for k, v in g["densidad"].items()},
                    "sin_ask": g["sin_ask"], "anio_corte": g["anio_corte"],
                    "barras": {k: z[k] for k in z.files}}
    r = barras_d1(almacen, ds.dataset_id, s, ficha, ns(corte))
    dsd = {"dataset_id": ds.dataset_id, "creado": ds.creado, "desde": ds.desde, "hasta": ds.hasta,
           "tf_base": almacen.tf_base(ds, s)}
    cache_dir.mkdir(parents=True, exist_ok=True)
    np.savez(f_npz, **r["barras"])
    f_json.write_text(json.dumps({"clave": clave, "ds": dsd, "densidad": r["densidad"],
                                  "sin_ask": r["sin_ask"], "anio_corte": r["anio_corte"]}),
                      encoding="utf-8")
    return {"ds": dsd, **r}


def numeros_coste_inicio(almacen: Almacen, cortes: dict[str, str], cache_dir: Path,
                         usar_cache: bool) -> dict:
    fichas = fichas_ejemplo()
    crudos: dict[str, dict] = {}
    res: dict = {}
    for s in ACTIVOS:
        if s not in fichas:
            res[s] = {"motivo": "sin ficha en `fichas_ejemplo`: no se calcula"}
            continue
        if cortes.get(s) is None:
            res[s] = {"motivo": "sin corte de holdout registrado: no se calcula; `asegurar_corte` "
                                "lo fijará al medir (no se fija aquí)"}
            continue
        print(f"{s}: barras D1...", flush=True)
        crudos[s] = datos_activo(almacen, s, cortes[s], cache_dir, usar_cache)
    d1 = {s: c["barras"] for s, c in crudos.items()}
    for s, c in crudos.items():
        ficha = fichas[s]
        corte_ns = ns(cortes[s])
        b = c["barras"]
        conv, de_donde = serie_conversion(ficha, s, b, d1)
        crit = criterio_datos(c["densidad"], c["anio_corte"])
        if crit["primera_fecha_completa"] is not None:
            ini = ns(crit["primera_fecha_completa"] + "T00:00:00Z")
            crit["anios_hasta_corte"] = round((corte_ns - ini) / (365.25 * 86400e9), 2)
            crit["anios_descubrimiento_hasta_2018"] = round(
                (ns(DESDE_TRAMO + "T00:00:00Z") - ini) / (365.25 * 86400e9), 2)
            crit["anios_confirmacion_2018_al_corte"] = round(
                (corte_ns - ns(DESDE_TRAMO + "T00:00:00Z")) / (365.25 * 86400e9), 2)
        vent = restar_anios(corte_ns, VENTANA_RECIENTE_ANIOS)
        res[s] = {
            "dataset": c["ds"],
            "corte": cortes[s],
            "datos": crit,
            "primera_barra_d1": iso(int(b["ts"][0])) if len(b["ts"]) else None,
            "barras_d1": len(b["ts"]),
            "barras_sin_ask_en_la_primera_m1": c["sin_ask"],
            "ficha": {"clase": ficha.clase, "divisa_beneficio": ficha.divisa_beneficio,
                      "comision_modo": ficha.comision_modo, "comision": ficha.comision,
                      "vigente_desde": ficha.vigente_desde.isoformat(), "punto": ficha.punto},
            "conversion": de_donde,
            "ventana_reciente_desde": iso(vent),
            "todo_el_tramo_previo": estadisticas(b, ficha, conv, None),
            "ultimos_3_anios": estadisticas(b, ficha, conv, vent),
        }
    return res


# --------------------------------------------------------------------------------------
# Salida

INTERPRETACION: dict = {
    "n1": (
        "de las 5.332 pruebas que miran 2018 o después en los 18 activos, 4.891 (el 92 %) quedan sin "
        "familia, casi todas campañas quantlab de hora, sesión, racha, vela o mes concreto y la "
        "calibración de otras reglas; lo mirado por familia es una cota inferior. Las pruebas de la "
        "fase 17 (unas 38.100 entre EURUSD, GBPUSD, USDJPY, USDCHF, USDCAD, AUDUSD, NZDUSD y "
        "XAUUSD) acaban el 2018-01-01 y no cuentan: no miraron el tramo. Hay 15 parejas "
        "activo-familia ya miradas, todas dentro del universo de una hipótesis: H3 (cruce de "
        "medias) en EURUSD (13 de selección, todas en H1, con otras medias que 50/200) y en "
        "XAUUSD (1); H6 en ES, NQ, GDAXI, EUS.IDX, CHE.IDX y FRA.IDX (26 de selección cada uno, "
        "campañas quantlab de «primeros/últimos 5 días del mes»); H7 en ES, NQ, USA30.IDX, GDAXI, "
        "EUS.IDX, CHE.IDX y FRA.IDX (de 7 a 31 de selección, «RSI > 70» o «RSI < 30» sueltos, no "
        "RSI(2) con SMA(200)). Ninguna prueba tiene los mismos parámetros que una hipótesis, y "
        "H1, H2, H4 y H5 no tienen nada desde 2018 en ningún activo. NZDUSD tiene 7 pruebas de "
        "RSI solo de calibración. Queda por decidir si la regla de §4 se aplica tal cual: esas "
        "pruebas de índices son contrastes de condición (quantlab), no la regla publicada."
    ),
    "n2": (
        "en D1 el coste entre el ATR es de 0,019 a 0,071 con todo el tramo previo (divisas de "
        "0,023 en EURUSD a 0,071 en NZDUSD; oro 0,037; índices de 0,018 en USA30.IDX a 0,054 en "
        "GBR.IDX), aproximadamente la mitad o menos que en H1 en la fase 17 (0,067 a 0,154 en "
        "los ocho activos de entonces). En los últimos 3 años previos al corte sube en divisas "
        "(0,051 en EURUSD a 0,132 en EURGBP; USDCHF 0,102 y NZDUSD 0,120) porque el ATR "
        "diario bajó más que el diferencial, y baja en ES, NQ y USA30.IDX (0,014 a 0,017). Los 18 "
        "tienen ficha y corte registrado; los ocho índices ya tienen corte (de 2023-10-28 a "
        "2024-05-12), así que no hace falta fijarlo con `asegurar_corte`. El diferencial es el de "
        "la apertura del día del bróker (rollover), el que cobraría el motor. El filtro del plan "
        "(coste por debajo del 15 % de la ganancia bruta) es otra medida y se evalúa con las "
        "operaciones."
    ),
    "n3": (
        "con el criterio mecánico de densidad (95 %), ocho divisas y el oro empiezan en 2004 "
        "(EURUSD, GBPUSD, USDJPY, USDCHF, USDCAD, NZDUSD, EURGBP, EURJPY y XAUUSD: 14 años de "
        "descubrimiento hasta 2018) y AUDUSD en 2008 (10 años). El oro sale en 2004, no 2006. En "
        "los índices el descubrimiento es mucho menor que los «unos 4 años» del plan: FRA.IDX 4 "
        "años (2014), EUS.IDX 3 (2015), CHE.IDX 2 (2016), ES, NQ y GBR.IDX 0 (empiezan en 2018) "
        "y USA30.IDX y GDAXI empiezan en 2019, después de la fecha de partición. La confirmación "
        "de 2018 al corte dura entre 4,15 y 4,2 años en USDCHF, USDCAD, AUDUSD, NZDUSD, EURGBP "
        "y EURJPY (cortes de 2022), 5,6 a 5,8 en EURUSD, GBPUSD, USDJPY y 5,8 a 6,4 en el oro y "
        "los índices."
    ),
    "fxifi": (
        "No consta en el repo qué instrumentos admite FXIFY. Se han leído `docs/fondeo/empresas/"
        "fxify.json`, `docs/fondeo/empresas/respuestas/2026-11-17.md` y las capturas de "
        "`docs/fondeo/empresas/capturas/` (el programa Two Phase, MT5, EA con revisión previa; el "
        "soporte pide indicar «pares» en la revisión del EA, pero no da una lista). Las demás "
        "referencias a FXIFY de `docs/fondeo/` (`lectura-f1a.md`, `empresas.md`) tratan de países, "
        "cobros y tamaños. La lista de «41 instrumentos (28 pares, oro, plata, 9 índices y "
        "energías, 2 cripto)» de `capturas/video-2026-11-17.md` es de **FundingPips**, no de "
        "FXIFY. Tampoco hay costes de FXIFY por instrumento. Ninguno de los 18 consta como "
        "admitido ni como no admitido: «no consta». No se ha entrado en ninguna web. Para "
        "cumplir el plan (comprobar el perfil de FXIFY antes del registro previo) hace falta que "
        "Adrián abra su lista de instrumentos o se la pida al soporte."
    ),
    "f18": [
        "H6 y H7 nacen casi todas «ya miradas»: según la regla de §4 (pruebas de selección desde "
        "2018), 6 de los 8 índices lo están en H6 y 7 de 8 en H7; solo USA30.IDX y GBR.IDX "
        "quedarían limpios en H6 y solo GBR.IDX en H7. Con esa regla, P1-a de H6 y H7 se "
        "juzgaría con una cartera de uno o dos índices. Antes del registro previo hay que decidir "
        "si esas pruebas quantlab cuentan (no son la regla publicada).",
        "H1 a H5 están casi limpias: H1, H2, H4 y H5 no tienen pruebas desde 2018 en ningún "
        "activo; H3 solo está mirada en EURUSD y XAUUSD (quedan 8 de 10).",
        "El descubrimiento de los índices es más corto que lo escrito en el plan: 0 años en ES, "
        "NQ y GBR.IDX, 2 a 4 en CHE.IDX, EUS.IDX y FRA.IDX, y USA30.IDX y GDAXI empiezan en 2019. "
        "Con el criterio de densidad actual, la partición en 2018 no deja descubrimiento en la "
        "mayoría; hay que decidir otro corte o aflojar la densidad, y avisar en el informe.",
        "El coste en D1 es del orden de la mitad que en H1 (de 0,02 a 0,07 del ATR con todo el "
        "tramo), pero en los últimos 3 años sube en divisas (EURGBP 0,132, NZDUSD 0,120, USDCHF "
        "0,102): el umbral del 15 % de la ganancia bruta puede ser exigente en esas.",
        "Duración de la confirmación: unos 4,2 años en seis divisas (cortes de 2022) y entre 5,6 y "
        "6,4 en el resto; la tabla de potencia debe usar la duración de cada activo. AUDUSD "
        "empieza en 2008 y el oro en 2004 con el criterio mecánico (el registro previo debe "
        "fijar el inicio).",
        "Nada de lo leído en el repo dice qué instrumentos admite FXIFY: los 18 quedan «no "
        "consta» hasta que Adrián aporte la lista o la respuesta del soporte.",
    ],
}


def fmt(x, nd=2):
    return "-" if x is None else f"{x:.{nd}f}"


def md(datos: dict, fecha: str) -> str:
    L: list[str] = []
    a = L.append
    meta = datos["meta"]
    n1, nc = datos["lo_mirado"], datos["coste_inicio"]
    a("# Los números del paso 2 de la fase 18 (sin medir ninguna estrategia)\n")
    a(f"Fecha de ejecución: {fecha}. Generado por `docs/spot18/numeros.py` (versión "
      f"{meta['version_guion']}); datos en `numeros.json`.\n")
    a(f"Registro de pruebas leído en solo lectura, **hasta el id {meta['registro_max_id']}** "
      f"({meta['registro_filas_leidas']} filas): el registro crece, así que el recuento es de ese "
      "id hacia atrás. Solo se consultan activo, temporalidad, `desde`, `hasta`, `tipo`, "
      "`cuenta_seleccion` y `params_json`; nunca `metricas_json` ni resultados. Del almacén solo "
      "se leen barras anteriores al corte del holdout de cada activo. No se ha escrito nada en el "
      "registro ni en `D:\\Cerebro`.\n")

    a("## Criterios\n")
    a("- **Lo ya mirado:** una prueba cuenta si su intervalo se solapa con el tramo de "
      "confirmación [2018-01-01, corte del holdout), en cualquier temporalidad y de cualquier "
      "tipo (backtest, referencia al azar, quantlab, optimización...). `hasta` del registro es "
      "**exclusivo** (las barras terminan en `hasta` o antes): una prueba que acaba el "
      "2018-01-01 no mira 2018, así que el criterio es `hasta` > 2018-01-01. (El guion de la "
      "fase 17 comparaba con `>=`; con los datos de hoy habría contado como «mirada» todo el "
      "descubrimiento de la fase 17, que acaba justo el 2018-01-01. Aquí se informa de cuántas "
      "pruebas se descartan por eso.) Sel = `cuenta_seleccion=1`; cal = calibración (`0`).")
    a("- **Familias:** cada prueba se asigna a una de las cinco familias de las 7 hipótesis solo "
      "con su tipo y sus parámetros (`familia_f18` en `numeros.py`), por tipo de regla y no por "
      "ventana: *momento* (H1 y H2), *cruce_ema* (H3), *ruptura* (H4 y H5), *cambio_mes* (H6) y "
      "*rsi_corto* (H7). Lo que no encaja exactamente va a «sin familia», con el motivo (IA, "
      "mezcla de familias, otra regla identificada, sin identificar). No se adivina. Aparte se "
      "cuentan las pruebas con **los mismos parámetros numéricos** de la hipótesis (EMA 50/200; "
      "canal de 55 o de 20 barras como entrada; RSI(2) con SMA(200); ROC de 252 o 63 solo en D1).")
    a("- **Coste frente al ATR en D1:** por barra D1 (día del bróker, 17:00 de Nueva York), coste "
      "de ida y vuelta = diferencial de la primera M1 del día (`ask_open - open`, o el `spread` "
      "en puntos si no hay ask) + comisión de la ficha con `coste_operacion` del motor para un "
      "lote (ya con ADR-0064: la comisión por lote está en USD y se convierte a la divisa de "
      "beneficio; en EURGBP con la apertura D1 de GBPUSD y en EURJPY con 1 / la de USDJPY). Se "
      "divide la **mediana** del coste entre la **mediana** del ATR(14) en D1 (media simple del "
      "rango verdadero, como MT5). Sin swap. Solo barras D1 que terminan antes del corte. "
      "Advertencia: la apertura del día del bróker cae en el rollover, cuando el diferencial es "
      "más ancho que a mitad de sesión; el coste de una entrada a la apertura de D1 es ese, y es "
      "el que cobra el motor.")
    a("- **Inicio fiable:** el criterio de la versión 2: densidad anual = barras M15 distintas "
      "del año natural; referencia = mediana de los años completos; la primera fecha es el 1 de "
      "enero del primer año desde el que todos los años hasta el anterior al del corte llegan al "
      "95 % de la referencia.\n")

    a("## 1. Lo ya mirado desde 2018, por activo y familia\n")
    a("Formato: `sel / cal`. «Total» = pruebas del activo que miran 2018 o después.\n")
    cab = [*FAMILIAS, "sin_familia"]
    a("| Activo | Corte | " + " | ".join(cab) + " | Total | Sin fechas | Acaban el 2018-01-01 |")
    a("|---|---|" + "---|" * (len(cab) + 3))
    tot_sin = tot = 0
    motivos_tot: dict[str, int] = {}
    for s in ACTIVOS:
        r = n1[s]
        if r.get("corte") is None:
            a(f"| {s} | sin corte | " + " | ".join("" for _ in cab) + " | | | |")
            continue
        celdas = []
        for f in cab:
            e = r["por_familia"].get(f)
            celdas.append("0" if e is None else f"{e['seleccion']} / {e['calibracion']}")
        sf = r["por_familia"].get("sin_familia")
        if sf:
            tot_sin += sf["seleccion"] + sf["calibracion"]
        for k, v in r["sin_familia_por_motivo"].items():
            motivos_tot[k] = motivos_tot.get(k, 0) + v
        tot += r["total_desde_2018"]
        a(f"| {s} | {r['corte'][:10]} | " + " | ".join(celdas) + f" | {r['total_desde_2018']} | "
          f"{r['sin_fechas']} | {r['terminan_el_2018_01_01']} |")
    a("")
    a(f"**Sin familia: {tot_sin} de {tot} pruebas** que miran 2018 o después, sumando los 18 "
      "activos. Por motivo: " + ", ".join(f"{k} {v}" for k, v in sorted(motivos_tot.items())) + ".\n")

    a("### Parejas (activo, familia) ya miradas\n")
    a("«Ya mirada» = con pruebas de **selección** desde 2018 (§4 del plan). Las que solo tienen "
      "calibración se listan aparte. «En el universo de» dice qué hipótesis usaría esa pareja "
      "(H1-H5 en divisas y oro; H6-H7 en índices); lo demás es descriptivo.\n")
    pares = datos["parejas"]
    a("| Activo | Familia | Sel / cal | Por temporalidad | En el universo de |")
    a("|---|---|---|---|---|")
    ya = [p for p in pares if p["ya_mirada"]]
    for p in ya:
        tfs = ", ".join(f"{t}: {n}" for t, n in sorted(p["por_tf"].items()))
        a(f"| {p['activo']} | {p['familia']} | {p['seleccion']} / {p['calibracion']} | {tfs} | "
          f"{', '.join(p['hipotesis_en_universo']) or '(ninguna)'} |")
    if not ya:
        a("| (ninguna) | | | | |")
    a("")
    solo_cal = [p for p in pares if not p["ya_mirada"]]
    a(f"Parejas con pruebas **solo de calibración**: {len(solo_cal)}"
      + (": " + ", ".join(f"{p['activo']}/{p['familia']} ({p['calibracion']})" for p in solo_cal)
         if solo_cal else "") + ".\n")
    en_univ = sum(1 for p in ya if p["hipotesis_en_universo"])
    total_univ = len(DIVISAS_ORO) * 3 + len(INDICES) * 2
    a(f"Hay **{len(ya)}** parejas ya miradas de las {len(ACTIVOS) * len(FAMILIAS)} posibles "
      f"({len(ACTIVOS)} activos por {len(FAMILIAS)} familias); **{en_univ}** de ellas están en el "
      f"universo de alguna hipótesis (de {total_univ} parejas activo-familia dentro del universo: "
      "10 activos por 3 familias y 8 por 2).\n")

    a("### Pareja activo-hipótesis ya mirada (dentro del universo)\n")
    a("| Hipótesis | Familia | Activos ya mirados (sel) | Con los mismos parámetros (sel / cal) |")
    a("|---|---|---|---|")
    for h, (fam, nombre, uni) in HIPOTESIS.items():
        mir = [s for s in uni if (n1[s].get("por_familia", {}).get(fam) or {}).get("seleccion", 0) > 0]
        ex = [f"{s} {n1[s]['parametros_exactos'][h]['seleccion']} / "
              f"{n1[s]['parametros_exactos'][h]['calibracion']}"
              for s in uni if n1[s].get("parametros_exactos", {}).get(h)]
        a(f"| {h} {nombre} | {fam} | {', '.join(mir) or '(ninguno)'} | {', '.join(ex) or '(ninguno)'} |")
    a("")
    a(f"**Qué significa:** {INTERPRETACION.get('n1', '(pendiente)')}\n")

    a("## 2. El coste frente al ATR en D1\n")
    a("Los 18 activos, mediana del coste de ida y vuelta entre mediana del ATR(14) en D1, solo con "
      "barras anteriores al corte. Unidades: pips en divisas, unidades de precio en oro e índices "
      "(1 dólar o 1 punto).\n")
    for ventana, titulo in (("todo_el_tramo_previo", "Todo el tramo previo al corte"),
                            ("ultimos_3_anios", "Últimos 3 años previos al corte")):
        a(f"### {titulo}\n")
        a("| Activo | Barras D1 | Diferencial mediano | Comisión mediana | Coste i/v | ATR14 mediano | **Coste / ATR** |")
        a("|---|---|---|---|---|---|---|")
        for s in ACTIVOS:
            r = nc[s]
            if "todo_el_tramo_previo" not in r:
                a(f"| {s} | {r['motivo']} | | | | | |")
                continue
            e = r[ventana]
            if "mediana_coste_precio" not in e:
                a(f"| {s} | {e['n_barras']} | | | | | |")
                continue
            u = "pips" if e["unidad"] == "pips" else "u."
            a(f"| {s} | {e['n_barras']} | {e['mediana_diferencial_precio']:.6g} | "
              f"{e['mediana_comision_precio']:.6g} | {e['mediana_coste_unidades']:.3f} {u} | "
              f"{e['mediana_atr14_unidades']:.3f} {u} | **{e['coste_entre_atr']:.4f}** |")
        a("")
    a("Conversión de la comisión por lote a la divisa de beneficio: " + "; ".join(
        f"{s}: {nc[s]['conversion']}" for s in ACTIVOS if "conversion" in nc[s]) + ".\n")
    a(f"**Qué significa:** {INTERPRETACION.get('n2', '(pendiente)')}\n")

    a("## 3. El inicio fiable de cada activo\n")
    a("| Activo | Dataset (id, base) | Datos del dataset | Inicio fiable | Corte del holdout | "
      "Años de descubrimiento (a 2018) | Años de confirmación (2018 al corte) |")
    a("|---|---|---|---|---|---|---|")
    for s in ACTIVOS:
        r = nc[s]
        if "dataset" not in r:
            a(f"| {s} | {r['motivo']} | | | | | |")
            continue
        d, k = r["dataset"], r["datos"]
        a(f"| {s} | {d['dataset_id']} ({d['tf_base']}) | {d['desde'][:10]} a {d['hasta'][:10]} | "
          f"{k['primera_fecha_completa'] or '-'} | {r['corte'][:10]} | "
          f"{fmt(k.get('anios_descubrimiento_hasta_2018'))} | "
          f"{fmt(k.get('anios_confirmacion_2018_al_corte'))} |")
    a("")
    a("Densidad anual de barras M15 frente a la mediana de los años completos:\n")
    for s in ACTIVOS:
        r = nc[s]
        if "datos" in r:
            dd = r["datos"].get("densidad_por_anio", {})
            a(f"- {s}: " + ", ".join(f"{y} {v:.2f}" for y, v in dd.items()))
    a("")
    a(f"**Qué significa:** {INTERPRETACION.get('n3', '(pendiente)')}\n")

    a("## 4. Qué admite FXIFY\n")
    a(INTERPRETACION.get("fxifi", "(pendiente)"))
    a("")
    a("| Activo | Consta en el repo |")
    a("|---|---|")
    for s in ACTIVOS:
        a(f"| {s} | {FXIFY_CONSTA[s]} |")
    a("")

    a("## Lo que esto cambia para la fase 18\n")
    for linea in INTERPRETACION.get("f18", []):
        a(f"- {linea}")
    a("")
    a("Resultados sobre datos pasados.")
    return "\n".join(L) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--hasta-id", type=int, default=None)
    ap.add_argument("--sin-cache", action="store_true")
    ap.add_argument("--fecha", default=None)
    args = ap.parse_args()

    raiz = raiz_almacen()
    if not (raiz / "forja.sqlite").exists():
        print(f"no hay registro en {raiz}", file=sys.stderr)
        return 1
    con = abrir_registro_ro(raiz / "forja.sqlite")
    max_id = args.hasta_id if args.hasta_id is not None else int(
        con.execute("SELECT max(id) FROM prueba").fetchone()[0])
    cortes = cortes_registro(con)
    n1 = numero_lo_mirado(con, cortes, max_id)
    leidas = int(con.execute("SELECT count(*) FROM prueba WHERE id <= ?", (max_id,)).fetchone()[0])
    con.close()
    almacen = Almacen(raiz)
    cache = Path(tempfile.gettempdir()) / "forja_numeros18"
    nc = numeros_coste_inicio(almacen, cortes, cache, not args.sin_cache)
    datos = {
        "meta": {
            "version_guion": VERSION_GUION, "registro_max_id": max_id,
            "registro_filas_leidas": leidas, "activos": ACTIVOS, "familias": FAMILIAS,
            "hipotesis": {h: {"familia": f, "nombre": n, "universo": u}
                          for h, (f, n, u) in HIPOTESIS.items()},
            "tramo_desde": DESDE_TRAMO, "atr_periodo": ATR_PERIODO,
            "ventana_reciente_anios": VENTANA_RECIENTE_ANIOS,
            "cortes_registrados": {s: cortes.get(s) for s in ACTIVOS},
        },
        "lo_mirado": n1,
        "parejas": parejas_miradas(n1),
        "coste_inicio": nc,
        "fxify": FXIFY_CONSTA,
    }
    fecha = args.fecha or date.today().isoformat()
    (DIR / "numeros.json").write_text(
        json.dumps(datos, indent=1, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")
    (DIR / "numeros.md").write_text(md(datos, fecha), encoding="utf-8")
    print("escrito numeros.json y numeros.md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
