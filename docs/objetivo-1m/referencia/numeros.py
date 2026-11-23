# ruff: noqa
"""Los números de la fase 16 (versión 1) y su rehecho para la fase 17 (versión 2).

Versión 2 (paso 3 de docs/plan-fase-17.md, comisión ya corregida por ADR-0064): se añaden los 4
pares que faltaban (USDCHF, USDCAD, AUDUSD, NZDUSD), el «antes» del coste frente al ATR (la
comisión sin convertir, como la cobraba el motor antes de ADR-0064) y el número 4: lo ya mirado
desde 2018 por activo y por familia de las 7 de §2 del plan, asignando cada prueba del registro a
una familia solo con su tipo y sus parámetros (`params_json`; nunca métricas ni resultados). Lo
que no se puede asignar va a «sin familia» y se cuenta. Las parejas (activo, familia) con pruebas
se LISTAN; no se decide aquí ninguna exclusión.

Los tres números de la versión 1 (sección 8 del plan de la fase 16, docs/plan-fase-16.md):

1. Lo ya mirado: pruebas del registro que evaluaron días posteriores a cada fecha de corte
   candidata, por solape de fechas, por activo y temporalidad.
2. Cuántos datos hay: dataset por defecto, primera fecha de datos «completos», corte del
   holdout y años entre una y otro.
3. Lo que cuesta operar: mediana del coste de ida y vuelta (diferencial bid/ask de la barra más
   comisión de la ficha) dividida entre la mediana del ATR de 14, en M15 y H1.

No mide ninguna estrategia ni escribe en el registro. El registro se abre en solo lectura y solo
se consultan las columnas id, simbolo, timeframe, desde, hasta, tipo y cuenta_seleccion (nunca
metricas_json ni ningún resultado). Del almacén solo se leen barras anteriores al corte del
holdout de cada activo (`Registro.corte`); si un activo no tiene corte, no se calcula.

Uso (desde la raíz del repo; con M1 de 20 años tarda unos minutos, así que va en segundo plano):
    uv run python docs/objetivo-1m/referencia/numeros.py
Opciones:
    --hasta-id N   fija el recuento del registro a las pruebas con id <= N (reproducir una
                   ejecución anterior; por defecto, el id máximo que haya al empezar)
    --sin-cache    ignora los resultados parciales guardados en %TEMP%/forja_numeros

Reanudable: los números 2 y 3 de cada activo se guardan en %TEMP%/forja_numeros/<activo>.json,
con la clave del dataset y del corte; al repetir, solo se recalcula lo que falte o haya cambiado.
Determinista: no hay azar; mismas entradas, mismo resultado.
"""
import argparse
import json
import os
import sqlite3
import sys
import tempfile
from datetime import UTC, date, datetime
from pathlib import Path

import numpy as np

RAIZ_REPO = Path(__file__).resolve().parents[3]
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

VERSION_GUION = 2
ACTIVOS_F17 = ["EURUSD", "GBPUSD", "USDJPY", "USDCHF", "USDCAD", "AUDUSD", "NZDUSD", "XAUUSD"]
ACTIVOS_V1 = ["EURUSD", "USDJPY", "GBPUSD", "XAUUSD", "ES", "NQ", "USA30.IDX"]
# Los de la versión 1 se conservan (los índices no son de la fase 17 pero su cifra sigue valiendo).
ACTIVOS = ACTIVOS_F17 + [a for a in ACTIVOS_V1 if a not in ACTIVOS_F17]
FAMILIAS = ["cruce_medias", "ruptura_canal", "momento_roc", "reversion_bollinger", "rsi",
            "barra_grande", "rango_asiatico"]
TRAMO_CONFIRMACION_DESDE = "2018-01-01"
TFS = ["M15", "H1"]
CANDIDATAS = ["2015-01-01", "2018-01-01", "2020-01-01", "corte-2a"]
POTENCIA_ANIOS = 7.6  # confirmación que suponía la tabla de potencia de docs/plan-objetivo-1m.md §4.1
UMBRAL_DENSIDAD = 0.95
VENTANA_RECIENTE_ANIOS = 3
DIR_JSON = RAIZ_REPO / "docs" / "objetivo-1m"

# Frases «qué significa para la fase 17» (se escriben a mano tras leer la ejecución; ver numeros.md).
# Se escribieron mirando la ejecución del 2026-11-17 (registro hasta el id 170251); si el registro o
# los datos cambian, hay que revisarlas.
INTERPRETACION: dict = {
    "n1": (
        "en divisas (EURUSD, USDJPY, GBPUSD) lo ya mirado termina casi todo en agosto de 2015 (las "
        "campañas quantlab, unas 2.650 pruebas de selección por activo); de 2018 al corte solo "
        "quedan 18, 6 y 0 pruebas de selección (todas en H1), así que ahí hay unos 5,5 años "
        "(2018 a finales de 2023) casi sin mirar, pero 2015-2018 está gastado. En oro hay 44 "
        "pruebas de selección desde 2018 y 14 desde 2020. En índices (ES, NQ) la fecha de 2018 no "
        "sirve (unas 775 de selección, H1 y H4 hasta 2019-02): desde 2020 quedan 61 y 56 y desde "
        "2022, 13 y 8; en USA30.IDX, 54 desde 2020 y 6 desde 2022. Para la fase 17, el tramo "
        "limpio empieza en 2018 para divisas, en 2020 para oro e índices (con unas 14 a 61 pruebas "
        "de selección que descontar por activo), y en 2022 si se quiere casi sin descontar. El "
        "solape es una cota superior: una prueba de tramo completo cuenta aunque no usara todo ese "
        "tramo."
    ),
    "n2": (
        "no faltan datos en divisas ni en oro (casi 20 años completos desde 2004 hasta el corte, "
        "muy por encima de los 7,6 supuestos): el límite ahí es lo ya mirado, no los datos. En "
        "índices sí faltan: los años 2012-2017 tienen entre el 20 % y el 80 % de la densidad "
        "normal, así que los datos completos empiezan en 2018 (ES, NQ: 6,0 años) y 2019 "
        "(USA30.IDX: 5,2 años), entre 1,6 y 2,4 años menos que la tabla de potencia. Con esa "
        "confirmación más corta, el Sharpe real visible sube en torno a un 12 % (ES, NQ) y un 20 % "
        "(USA30.IDX) sobre lo que dice la tabla (proporcional a la raíz de 7,6 entre los años "
        "disponibles), y el tramo de 2018 en adelante coincide con la zona de lo ya mirado."
    ),
    "n3": (
        "operar en H1 cuesta aproximadamente la mitad que en M15 respecto al movimiento en todos "
        "los activos (coste entre ATR de 0,03 a 0,15 en H1 frente a 0,07 a 0,31 en M15). "
        "Los más baratos son EURUSD y GBPUSD (USDJPY ya con la comisión de 6 USD que corrige "
        "ADR-0064: 0,084 en H1 y 0,172 en M15, no los 0,043 y 0,089 de la versión 1); los más caros son "
        "el oro en M15 (0,31 en todo el tramo, 0,23 en los últimos 3 años) y el NQ en M15 (0,26 y "
        "0,19). Los índices y el oro se abarataron frente a su movimiento en los últimos 3 años "
        "porque el ATR creció más que el coste, mientras que EURUSD en M15 se encareció (0,123 a "
        "0,141) porque el ATR bajó. Para la fase 17: M15 solo en divisas con stops de varios "
        "ATR, y H1 como temporalidad por defecto en oro e índices; las comisiones de ES, NQ y "
        "USA30.IDX (0,005 % heredado del oro) y la de las divisas son provisionales hasta que "
        "esté verificada la de la empresa (F1). (Texto de la versión 1, 7 activos; los cuatro "
        "pares añadidos en la versión 2 y el antes/después de la comisión están en el número 3 bis.)"
    ),
    "n4": (
        "de las 56 parejas (activo, familia) hay 8 con pruebas que ya miraron el tramo de "
        "confirmación: EURUSD con cruce de medias (16 pruebas, todas en H1, 14 de selección) y con "
        "barra grande (1), GBPUSD con barra grande (1, D1), USDCHF con barra grande (6, H4), NZDUSD "
        "con RSI (7: H1 y M5) y con barra grande (3, H1), XAUUSD con cruce de medias (1) y con rango "
        "asiático (46, todas en M15). Las otras 48 no tienen ninguna prueba asignable, aunque cada "
        "activo tiene entre 24 y 102 pruebas en el tramo: 411 de las 492 (el 84 %) quedaron sin "
        "familia, sobre todo campañas quantlab de hora del día, sesión, racha de barras y vela, y "
        "pruebas con nodos de IA, que no son ninguna de las 7 familias. Esa clasificación es por "
        "tipo y parámetros, no por el grafo: una prueba sin familia podría ser en la práctica una de "
        "las 7 (cota inferior de lo ya mirado por familia). Dos matices de lo ya mirado: el rango "
        "asiático del oro de esas 46 pruebas es una ruptura de apertura en M15 con rango de 00-02 h "
        "a 07-08 h, parecida pero no igual a la regla de H1 del plan (rango 02-09 h, barras de 09 a 12 h), "
        "y lo de cruce de medias de EURUSD son dos parejas de medias ((5, 13) y (9, 21)) con sus "
        "gestiones de riesgo. A decidir por Adrián, no por este informe: (a) si una pareja con pruebas "
        "se excluye de la campaña, se reparte con otro tramo o se mide igualmente y se descuenta el "
        "mirado en el control de error; (b) si cuentan igual las pruebas de calibración (cal) que las "
        "de selección (sel): hay parejas con solo cal (barra grande en GBPUSD, USDCHF, NZDUSD y EURUSD; "
        "RSI en NZDUSD); (c) si «sin familia» exige antes mirar los grafos enlazados. Cada pareja "
        "excluida quita 2 lados por 2 salidas por sus variantes de las 416 combinaciones."
    ),
    "f17": [
        "La comisión corregida solo mueve tres de los ocho activos en H1: USDJPY sube de 0,043 a 0,084 "
        "(+94 %) y USDCAD de 0,117 a 0,124 (+6 %), y USDCHF baja de 0,126 a 0,121 (-4 %); EURUSD, GBPUSD, "
        "AUDUSD, NZDUSD y XAUUSD no cambian (ya ganan en USD). Los ocho quedan entre 0,067 (EURUSD) y "
        "0,154 (NZDUSD) de coste entre ATR en H1; el filtro de coste del plan (menos del 15 % de la "
        "ganancia bruta media) es otra medida y se evalúa con las operaciones.",
        "USDJPY pasa de parecer el más barato de los ocho a ser el tercero, justo detrás de EURUSD y "
        "GBPUSD y antes de AUDUSD, USDCHF, USDCAD, XAUUSD y NZDUSD. Cualquier cifra de USDJPY de las "
        "fases 16 a 17 anterior a ADR-0064 está subestimada en coste.",
        "Los datos completos al 95 % de densidad empiezan en 2004 en siete activos y en 2008 en AUDUSD "
        "(14,2 años hasta el corte). El plan fija «divisas 2004» y «oro 2006» por activo; con el criterio "
        "mecánico, AUDUSD no llega a 2004 y XAUUSD sale en 2004, no 2006. El registro previo debe fijar "
        "el inicio fiable de AUDUSD (a decidir, no cambiado aquí).",
        "De las 56 parejas, 8 ya tienen pruebas en el tramo de confirmación (lista arriba), concentradas "
        "en EURUSD (cruce de medias) y en el oro (rango asiático, 46 pruebas en M15). Las 48 restantes "
        "están sin pruebas asignables a su familia. No se ha excluido ninguna: falta la decisión de "
        "Adrián sobre qué hacer con las 8 y con las pruebas de calibración.",
        "La clasificación es por parámetros, y 411 de 492 pruebas quedaron sin familia: lo mirado por "
        "familia es una cota inferior. Si Adrián quiere cerrar esa duda, hay que enlazar cada prueba "
        "con su grafo (hash de lógica) antes del registro previo.",
    ],
}


def ns(texto: str) -> int:
    """ISO (con Z, con fracción o solo fecha) a ns UTC."""
    t = texto.rstrip("Z")
    return int(np.datetime64(t, "ns").astype(np.int64))


def iso(ns_: int) -> str:
    return datetime.fromtimestamp(ns_ / 1e9, tz=UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def restar_anios(ns_: int, n: int) -> int:
    d = datetime.fromtimestamp(ns_ / 1e9, tz=UTC)
    try:
        d2 = d.replace(year=d.year - n)
    except ValueError:  # 29 de febrero
        d2 = d.replace(year=d.year - n, day=28)
    return int(d2.timestamp()) * 10**9 + (ns_ % 10**9)


# --------------------------------------------------------------------------------------
# Número 1: lo ya mirado


def abrir_registro_ro(ruta: Path) -> sqlite3.Connection:
    return sqlite3.connect(f"file:{ruta.as_posix()}?mode=ro", uri=True, timeout=60)


def cortes_registro(con: sqlite3.Connection) -> dict[str, str]:
    """Lo mismo que `Registro.corte(simbolo)`: la tabla corte_holdout, solo lectura."""
    return {s: c for s, c in con.execute("SELECT simbolo, corte FROM corte_holdout")}


def numero1(con: sqlite3.Connection, cortes: dict[str, str], max_id: int) -> dict:
    res: dict = {}
    for s in ACTIVOS:
        corte = cortes.get(s)
        if corte is None:
            res[s] = {"corte": None, "motivo": "sin corte de holdout registrado: no se calcula"}
            continue
        corte_ns = ns(corte)
        filas = con.execute(
            "SELECT timeframe, tipo, cuenta_seleccion, desde, hasta FROM prueba "
            "WHERE simbolo = ? AND id <= ?",
            (s, max_id),
        ).fetchall()
        n = len(filas)
        tf = np.array([f[0] for f in filas], dtype=object)
        tipo = np.array([f[1] for f in filas], dtype=object)
        sel = np.array([f[2] for f in filas], dtype=np.int8) if n else np.zeros(0, np.int8)
        desde = np.full(n, np.iinfo(np.int64).min, np.int64)
        hasta = np.full(n, np.iinfo(np.int64).min, np.int64)
        tiene = np.zeros(n, bool)
        ilegible = 0
        for i, f in enumerate(filas):
            if f[3] is None or f[4] is None:
                continue
            try:
                desde[i], hasta[i] = ns(f[3]), ns(f[4])
                tiene[i] = True
            except ValueError:
                ilegible += 1
        sin_fechas = ~tiene
        tfs_presentes = sorted(set(tf.tolist()))
        tipos_presentes = sorted(set(tipo.tolist()))

        def partir(mascara: np.ndarray) -> dict:
            return {
                "seleccion": int((mascara & (sel == 1)).sum()),
                "calibracion": int((mascara & (sel == 0)).sum()),
            }

        por_cand = {}
        for c in CANDIDATAS:
            cand_ns = ns(c + "T00:00:00Z") if c != "corte-2a" else restar_anios(corte_ns, 2)
            cand_iso = iso(cand_ns)
            if cand_ns >= corte_ns:
                por_cand[c] = {"fecha": cand_iso, "motivo": "no es anterior al corte"}
                continue
            # [desde, hasta] solapa con [cand, corte) <=> desde < corte y hasta >= cand
            m = tiene & (desde < corte_ns) & (hasta >= cand_ns)
            por_cand[c] = {
                "fecha": cand_iso,
                "total": partir(m),
                "por_tf": {t: partir(m & (tf == t)) for t in tfs_presentes},
                "por_tipo": {t: partir(m & (tipo == t)) for t in tipos_presentes},
            }
        res[s] = {
            "corte": corte,
            "pruebas_en_registro": n,
            "sin_fechas": {
                **partir(sin_fechas),
                "por_tf": {t: partir(sin_fechas & (tf == t)) for t in tfs_presentes},
            },
            "fechas_ilegibles": ilegible,
            "total_por_tf": {t: partir(tf == t) for t in tfs_presentes},
            "candidatas": por_cand,
        }
    return res



# --------------------------------------------------------------------------------------
# Número 4: lo ya mirado desde 2018, por activo y familia (versión 2)

_IA = ("agente", "enjambre", "lstm", "perceptron", "puerta", "baja_limite", "venta_ia")


def familia_de(tipo: str, params: dict) -> str | None:
    """Familia de las 7 del plan de la fase 17 (§2) a la que pertenece una prueba, o None.

    Solo mira el tipo y los parámetros de la prueba (nombres de nodo y valores de configuración),
    nunca métricas. Reglas, en este orden; todo lo que no encaje exactamente es None («sin
    familia») en vez de adivinar:
    - las que llevan nodos de IA (agente, enjambre, lstm, perceptron...) son mezclas: None;
    - campañas quantlab con patrón: «senales:RSI...» es RSI; «rangos:barra ancha» y «momentum:tras
      una barra grande...» son barra grande; el resto (hora, sesión, racha, vela...) es None;
    - reglas importadas (`binaria.regla`): por el nombre de la regla, «rsi» es RSI;
    - rango de sesión (`rango.*`) que empieza a las 0-2 h y acaba a las 7-9 h del reloj del
      bróker es rango asiático; otros rangos (apertura de EE. UU., 7-11 h...) son None;
    - nodos de EMA o media rápida/lenta (`ema_rapida`/`ema_lenta`, `rapida`/`lenta`): cruce de
      medias (aunque lleve filtros o gestión de riesgo encima);
    - nodos `roc` solos: momento; `bollinger`/`banda`: reversión; `canal`/`donchian`: ruptura;
      `rsi` solo: RSI.
    """
    claves = {k.split(".")[0] for k in params}
    if claves & set(_IA):
        return None
    patron = params.get("campana.patron") or params.get("binaria.patron")
    if isinstance(patron, str):
        base = patron.split("@")[0].lower()
        if base.startswith("senales:rsi"):
            return "rsi"
        if base.startswith("rangos:barra ancha") or base.startswith("momentum:tras una barra grande"):
            return "barra_grande"
        return None
    regla = params.get("binaria.regla")
    if isinstance(regla, str):
        return "rsi" if "rsi" in regla.lower() else None
    if tipo == "quantlab":
        return None
    d0, h0 = params.get("rango.desde_hora"), params.get("rango.hasta_hora")
    if d0 is not None and h0 is not None:
        return "rango_asiatico" if 0 <= d0 <= 2 and 7 <= h0 <= 9 else None
    if claves & {"ema_rapida", "ema_lenta"} or {"rapida", "lenta"} <= claves:
        return "cruce_medias"
    if claves & {"bollinger", "banda", "bandas"}:
        return "reversion_bollinger"
    if claves & {"canal", "donchian"}:
        return "ruptura_canal"
    if "roc" in claves:
        return "momento_roc"
    if "rsi" in claves:
        return "rsi"
    return None


def numero4(con: sqlite3.Connection, cortes: dict[str, str], max_id: int) -> dict:
    """Pruebas que miraron el tramo de confirmación [2018-01-01, corte del holdout) de cada activo
    de la fase 17, por familia. Una prueba cuenta si desde < corte y hasta >= 2018-01-01 (cota
    superior, como en el número 1). Las que no tienen fechas se cuentan aparte: no se pueden
    colocar en el tramo."""
    desde_ns = ns(TRAMO_CONFIRMACION_DESDE + "T00:00:00Z")
    res: dict = {}
    for s in ACTIVOS_F17:
        corte = cortes.get(s)
        if corte is None:
            res[s] = {"corte": None, "motivo": "sin corte de holdout registrado: no se calcula"}
            continue
        corte_ns = ns(corte)
        por_fam: dict[str, dict] = {}
        sin_fechas = 0
        total = 0
        for tipo, tf, sel, d, h, pj in con.execute(
            "SELECT tipo, timeframe, cuenta_seleccion, desde, hasta, params_json FROM prueba "
            "WHERE simbolo = ? AND id <= ?", (s, max_id),
        ):
            if d is None or h is None:
                sin_fechas += 1
                continue
            try:
                dn, hn = ns(d), ns(h)
            except ValueError:
                sin_fechas += 1
                continue
            if not (dn < corte_ns and hn >= desde_ns):
                continue
            total += 1
            fam = familia_de(tipo, json.loads(pj)) or "sin_familia"
            e = por_fam.setdefault(fam, {"seleccion": 0, "calibracion": 0, "por_tf": {}})
            e["seleccion" if sel == 1 else "calibracion"] += 1
            e["por_tf"][tf] = e["por_tf"].get(tf, 0) + 1
        res[s] = {"corte": corte, "total_en_tramo": total, "sin_fechas": sin_fechas,
                  "por_familia": {k: por_fam[k] for k in sorted(por_fam)}}
    return res

# --------------------------------------------------------------------------------------
# Números 2 y 3: datos y costes (solo barras anteriores al corte)


def comision_unitaria(ficha, precio: np.ndarray) -> np.ndarray:
    """Comisión de ida y vuelta por unidad de contrato, en unidades de precio (divisa de
    beneficio), con la función de costes del motor (`coste_operacion`, un lote). La comisión por
    lote de la ficha está en USD (ADR-0064): en un par que no gana en USD se pasa a la divisa de
    beneficio con la conversión del motor (USDJPY: 1 / precio)."""
    modo = {"ninguna": 0, "por_lote_ida_vuelta": 1, "pct_nominal_ida_vuelta": 2}[ficha.comision_modo]
    if ficha.divisa_beneficio == "USD":
        conv = np.ones(len(precio))
    elif ficha.divisa_base == "USD":
        conv = 1.0 / precio
    else:
        raise ValueError(f"{ficha.simbolo}: sin conversión a USD en este guion")
    base = ficha.contrato * 1.0
    if modo != 2 and ficha.divisa_beneficio == "USD":
        _, com, _ = coste_operacion(
            1.0, 1.0, 1.0, 1.0, 0.0, ficha.contrato, ficha.punto, modo, ficha.comision, 0, 0.0,
            0.0, 1.0,
        )
        return np.full(len(precio), com / base)
    out = np.empty(len(precio))
    for i, p in enumerate(precio):
        _, com, _ = coste_operacion(
            1.0, float(p), float(p), 1.0, 0.0, ficha.contrato, ficha.punto, modo, ficha.comision,
            0, 0.0, 0.0, float(conv[i]),
        )
        out[i] = com / base
    return out


def unidad_precio(ficha) -> tuple[str, float]:
    """(nombre de la unidad, tamaño en unidades de precio): pip de 10 puntos en divisas; en
    metales e índices, la unidad de precio (1 dólar o 1 punto de índice)."""
    if ficha.clase == "forex":
        return "pips", 10 * ficha.punto
    return "unidades de precio", 1.0


def leer_barras(almacen: Almacen, ds_id: str, simbolo: str, ficha, corte_ns: int):
    """Barras M15 y H1 (remuestreadas de M1 con el calendario de la ficha) anteriores al corte,
    y el recuento de barras M15 por año natural completo anterior al año del corte."""
    cal = Calendario(ficha.zona_sesion, ficha.cierre_diario)
    carpeta = almacen.ruta(ds_id) / simbolo / "M1"
    anio_corte = datetime.fromtimestamp(corte_ns / 1e9, tz=UTC).year
    acum = {tf: {k: [] for k in ("ts", "o", "h", "lo", "c", "esp")} for tf in TFS}
    densidad: dict[int, int] = {}
    sin_spread = {tf: 0 for tf in TFS}
    for f in sorted(carpeta.glob("*.parquet"), key=lambda p: int(p.stem)):
        anio = int(f.stem)
        if anio > anio_corte:
            break
        t = leer_parquet(f)
        if anio < anio_corte:
            ts_ = t.column("ts").to_numpy()
            densidad[anio] = int(np.unique(ts_ // TF_NS["M15"]).size)
        t = recortar(t, 0, corte_ns, TF_NS["M1"])
        if t.num_rows == 0:
            continue
        for tf in TFS:
            ag = remuestrear(t, "M1", tf, cal)
            tb = ag.tabla
            ts_b = tb.column("ts").to_numpy()
            keep = ts_b + TF_NS[tf] <= corte_ns  # la barra termina antes del corte
            col = {k: tb.column(k).to_numpy(zero_copy_only=False) for k in tb.column_names}
            o = np.asarray(col["open"], np.float64)
            ao = np.asarray(col["ask_open"], np.float64)
            sp_col = np.asarray(col["spread"], np.float64) * ficha.punto
            esp = np.where(np.isfinite(ao), ao - o, sp_col)  # NaN si no hay ni ask ni spread
            sin_spread[tf] += int((~np.isfinite(esp[keep])).sum())
            a = acum[tf]
            a["ts"].append(ts_b[keep])
            a["o"].append(o[keep])
            for k_out, k_in in (("h", "high"), ("lo", "low"), ("c", "close")):
                a[k_out].append(np.asarray(col[k_in], np.float64)[keep])
            a["esp"].append(esp[keep])
    barras = {
        tf: {k: (np.concatenate(v) if v else np.zeros(0)) for k, v in acum[tf].items()}
        for tf in TFS
    }
    return barras, densidad, sin_spread


def criterio_datos(densidad: dict[int, int], anio_corte: int) -> dict:
    """Primer año desde el que todos los años naturales completos hasta el del corte tienen una
    densidad de barras M15 >= 95 % de la mediana de los años completos (los años estrictamente
    entre el primero con datos y el del corte). No mira precios."""
    anios = sorted(densidad)
    if not anios:
        return {"primera_fecha_completa": None, "motivo": "sin datos antes del corte"}
    completos = [a for a in anios if anios[0] < a < anio_corte]
    ref = float(np.median([densidad[a] for a in completos])) if completos else float(max(densidad.values()))
    dens = {a: densidad[a] / ref for a in anios}
    primera = None
    for a in reversed(anios):  # se camina hacia atrás mientras se cumpla el umbral
        if dens[a] >= UMBRAL_DENSIDAD:
            primera = a
        else:
            break
    return {
        "mediana_barras_m15_anio_completo": ref,
        "densidad_por_anio": {str(a): round(dens[a], 4) for a in anios},
        "primera_fecha_completa": None if primera is None else f"{primera}-01-01",
    }


def estadisticas_coste(barras: dict, ficha, ventana_desde_ns: int | None) -> dict:
    nombre_u, tam_u = unidad_precio(ficha)
    out = {}
    for tf in TFS:
        b = barras[tf]
        if len(b["ts"]) < 15:
            out[tf] = {"n_barras": int(len(b["ts"]))}
            continue
        a14 = atr(b["h"], b["lo"], b["c"], 14)
        sel = np.isfinite(a14) & np.isfinite(b["esp"])
        if ventana_desde_ns is not None:
            sel &= b["ts"] >= ventana_desde_ns
        if not sel.any():
            out[tf] = {"n_barras": 0}
            continue
        com = comision_unitaria(ficha, b["o"][sel])
        esp = b["esp"][sel]
        coste = esp + com
        m_coste = float(np.median(coste))
        m_atr = float(np.median(a14[sel]))
        r = {
            "n_barras": int(sel.sum()),
            "mediana_diferencial_precio": float(np.median(esp)),
            "mediana_comision_precio": float(np.median(com)),
            "mediana_coste_precio": m_coste,
            "mediana_coste_unidades": m_coste / tam_u,
            "unidad": nombre_u,
            "mediana_atr14_precio": m_atr,
            "mediana_atr14_unidades": m_atr / tam_u,
            "coste_entre_atr": m_coste / m_atr,
            "comision_empresa_f1": None,
        }
        # «Antes» de ADR-0064: la comisión por lote se cobraba tal cual en la divisa de beneficio
        # (6 JPY, 6 CHF...), sin pasarla desde la divisa de la cuenta. Solo difiere en los pares
        # cuya divisa de beneficio no es USD y con comisión por lote.
        if ficha.comision_modo == "por_lote_ida_vuelta" and ficha.divisa_beneficio != "USD":
            c_antes = float(np.median(esp + ficha.comision / ficha.contrato))
        else:
            c_antes = m_coste
        r["antes_adr0064"] = {
            "mediana_coste_precio": c_antes,
            "coste_entre_atr": c_antes / m_atr,
            "cambia": bool(abs(c_antes - m_coste) > 1e-12 * max(1.0, abs(m_coste))),
        }
        out[tf] = r
    return out


def numeros_2_3(almacen: Almacen, simbolo: str, corte: str, cache_dir: Path, usar_cache: bool) -> dict:
    ficha = fichas_ejemplo()[simbolo]
    ds = elegir_dataset(almacen, simbolo, None)
    clave = {"guion": VERSION_GUION, "dataset": ds.dataset_id, "corte": corte}
    f_cache = cache_dir / f"{simbolo}.json"
    if usar_cache and f_cache.exists():
        guardado = json.loads(f_cache.read_text(encoding="utf-8"))
        if guardado.get("clave") == clave:
            return guardado["datos"]
    corte_ns = ns(corte)
    barras, densidad, sin_spread = leer_barras(almacen, ds.dataset_id, simbolo, ficha, corte_ns)
    anio_corte = datetime.fromtimestamp(corte_ns / 1e9, tz=UTC).year
    crit = criterio_datos(densidad, anio_corte)
    if crit["primera_fecha_completa"] is not None:
        anios = (corte_ns - ns(crit["primera_fecha_completa"] + "T00:00:00Z")) / (365.25 * 86400e9)
        crit["anios_hasta_corte"] = round(anios, 2)
        crit["frente_a_potencia_7_6"] = round(anios - POTENCIA_ANIOS, 2)
    ventana_ns = restar_anios(corte_ns, VENTANA_RECIENTE_ANIOS)
    datos = {
        "dataset": {
            "dataset_id": ds.dataset_id,
            "creado": ds.creado,
            "desde": ds.desde,
            "hasta": ds.hasta,
            "timeframes": list(ds.timeframes),
            "tf_base": almacen.tf_base(ds, simbolo),
        },
        "datos": crit,
        "primera_barra_antes_corte": iso(int(barras["M15"]["ts"][0])) if len(barras["M15"]["ts"]) else None,
        "costes": {
            "ficha": {
                "vigente_desde": ficha.vigente_desde.isoformat(),
                "comision_modo": ficha.comision_modo,
                "comision": ficha.comision,
                "clase": ficha.clase,
                "punto": ficha.punto,
                "divisa_beneficio": ficha.divisa_beneficio,
            },
            "ventana_reciente_desde": iso(ventana_ns),
            "barras_sin_diferencial": sin_spread,
            "todo_el_tramo_previo": estadisticas_coste(barras, ficha, None),
            "ultimos_3_anios": estadisticas_coste(barras, ficha, ventana_ns),
        },
    }
    cache_dir.mkdir(parents=True, exist_ok=True)
    f_cache.write_text(json.dumps({"clave": clave, "datos": datos}, indent=1), encoding="utf-8")
    return datos


# --------------------------------------------------------------------------------------
# Salida


def fmt(x, nd=2):
    return "-" if x is None else f"{x:.{nd}f}"


def md(datos: dict, fecha: str) -> str:
    L: list[str] = []
    a = L.append
    meta = datos["meta"]
    a("# Los números de las fases 16 y 17 (sin medir ninguna estrategia)\n")
    a(f"Fecha de ejecución: {fecha}. Generado por `docs/objetivo-1m/referencia/numeros.py` "
      f"(versión {meta['version_guion']}); datos en `numeros.json`.\n")
    a(f"Registro de pruebas leído en solo lectura, **hasta el id {meta['registro_max_id']}** "
      f"({meta['registro_filas_leidas']} filas): el registro crece, así que el recuento es de ese "
      "id hacia atrás. Solo se consultan activo, temporalidad, `desde`, `hasta`, `tipo` y "
      "`cuenta_seleccion`; nunca `metricas_json` ni resultados. Del almacén solo se leen barras "
      "anteriores al corte del holdout de cada activo.\n")
    a("## Criterios\n")
    a("- **Número 1:** una prueba cuenta para una fecha candidata si su intervalo "
      "[`desde`, `hasta`] se solapa con [candidata, corte del holdout), sea cual sea su tramo "
      "(incluidos los de tramo completo). Cuenta para el activo en cualquier temporalidad; se da "
      "el desglose por temporalidad y por `tipo`. Sel = `cuenta_seleccion=1`; cal = calibración "
      "(`0`). Las pruebas sin `desde` o `hasta` se cuentan aparte («sin fechas»). Candidatas: "
      "2015-01-01, 2018-01-01, 2020-01-01 y corte menos dos años.")
    a("- **Número 2:** dataset = el que usaría `forja backtest` por defecto (el más reciente que "
      "contiene el símbolo, `elegir_dataset`). Criterio de «datos completos» (mecánico, sin mirar "
      "precios): densidad anual = barras M15 distintas del año natural; referencia = mediana de "
      "los años naturales completos (estrictamente entre el primero con datos y el del corte); "
      f"la primera fecha completa es el 1 de enero del primer año desde el que **todos** los años "
      f"hasta el anterior al del corte llegan al {UMBRAL_DENSIDAD:.0%} de la referencia. Años = "
      f"(corte − esa fecha) / 365,25. Confirmación supuesta en la tabla de potencia: {POTENCIA_ANIOS}.")
    a("- **Número 3:** por barra, coste de ida y vuelta = diferencial (`ask_open − open`, o el "
      "`spread` en puntos si no hay ask) + comisión de la ficha calculada con `coste_operacion` "
      "del motor (un lote, en unidades de precio). Se divide la **mediana** del coste entre la "
      "**mediana** del ATR de 14 (media simple del rango verdadero, como MT5) de la misma "
      "temporalidad. Barras M15 y H1 remuestreadas de M1 con el calendario de la ficha, solo las "
      "que terminan antes del corte. No incluye swap. Pips solo en divisas (pip = 10 puntos de la "
      "ficha); en oro e índices, unidades de precio (1 dólar / 1 punto de índice).\n")

    a("## Número 1. Lo ya mirado (pruebas que evaluaron días posteriores a la fecha candidata)\n")
    a("Formato: `sel / cal`. «Total» suma todas las temporalidades del activo.\n")
    for s in ACTIVOS:
        r = datos["numero1"][s]
        a(f"### {s}\n")
        if r["corte"] is None:
            a(f"No calculado: {r['motivo']}.\n")
            continue
        a(f"Corte del holdout: {r['corte']}. Pruebas del activo en el registro: "
          f"{r['pruebas_en_registro']}; sin fechas: {r['sin_fechas']['seleccion']} sel / "
          f"{r['sin_fechas']['calibracion']} cal; fechas ilegibles: {r['fechas_ilegibles']}.\n")
        tfs = sorted(r["total_por_tf"])
        a("| Candidata | Total | " + " | ".join(tfs) + " |")
        a("|---|---|" + "---|" * len(tfs))
        for c in CANDIDATAS:
            d = r["candidatas"][c]
            if "total" not in d:
                a(f"| {d['fecha'][:10]} | {d['motivo']} |" + " |" * len(tfs))
                continue
            def p(x):
                return f"{x['seleccion']} / {x['calibracion']}"
            a(f"| {d['fecha'][:10]} | {p(d['total'])} | " + " | ".join(p(d['por_tf'][t]) for t in tfs) + " |")
        a("")
        a("Desglose por `tipo` (sel / cal) para cada candidata:\n")
        tipos = sorted({t for c in CANDIDATAS if "por_tipo" in r["candidatas"][c] for t in r["candidatas"][c]["por_tipo"]})
        a("| Candidata | " + " | ".join(tipos) + " |")
        a("|---|" + "---|" * len(tipos))
        for c in CANDIDATAS:
            d = r["candidatas"][c]
            if "por_tipo" not in d:
                continue
            a(f"| {d['fecha'][:10]} | " + " | ".join(f"{d['por_tipo'][t]['seleccion']} / {d['por_tipo'][t]['calibracion']}" for t in tipos) + " |")
        a("")
    a(f"**Qué significa:** {INTERPRETACION.get('n1', '(pendiente)')}\n")

    a("## Número 2. Cuántos datos hay\n")
    a("| Activo | Dataset por defecto (id, base) | Datos del dataset | Primera fecha completa | Corte del holdout | Años hasta el corte | Frente a 7,6 |")
    a("|---|---|---|---|---|---|---|")
    for s in ACTIVOS:
        r = datos["numero2_3"].get(s)
        if r is None:
            a(f"| {s} | sin corte: no calculado | | | | | |")
            continue
        d, k = r["dataset"], r["datos"]
        a(f"| {s} | {d['dataset_id']} ({d['tf_base']}) | {d['desde'][:10]} a {d['hasta'][:10]} | "
          f"{k['primera_fecha_completa'] or '-'} | {datos['numero1'][s]['corte'][:10]} | "
          f"{fmt(k.get('anios_hasta_corte'))} | {fmt(k.get('frente_a_potencia_7_6'))} |")
    a("")
    a("Densidad anual de barras M15 frente a la mediana de los años completos (los años por "
      f"debajo de {UMBRAL_DENSIDAD:.0%} marcan el inicio de los datos completos):\n")
    for s in ACTIVOS:
        r = datos["numero2_3"].get(s)
        if r is None:
            continue
        dd = r["datos"].get("densidad_por_anio", {})
        a(f"- {s}: " + ", ".join(f"{y} {v:.2f}" for y, v in dd.items()))
    a("")
    a(f"**Qué significa:** {INTERPRETACION.get('n2', '(pendiente)')}\n")

    a("## Número 3. Lo que cuesta operar\n")
    a("Coste = mediana del (diferencial + comisión de la ficha) de ida y vuelta; ATR = mediana del "
      "ATR de 14. Columna «Comisión de la empresa (F1)» vacía hasta que esté verificada.\n")
    for ventana, titulo in (("todo_el_tramo_previo", "Todo el tramo previo al corte"),
                            ("ultimos_3_anios", "Últimos 3 años previos al corte")):
        a(f"### {titulo}\n")
        a("| Activo | TF | Barras | Diferencial mediano | Comisión mediana | Coste i/v (precio) | Coste i/v (unidad) | ATR14 mediano (precio) | ATR14 (unidad) | Coste / ATR | Comisión de la empresa (F1) |")
        a("|---|---|---|---|---|---|---|---|---|---|---|")
        for s in ACTIVOS:
            r = datos["numero2_3"].get(s)
            if r is None:
                continue
            for tf in TFS:
                e = r["costes"][ventana][tf]
                if "mediana_coste_precio" not in e:
                    a(f"| {s} | {tf} | {e['n_barras']} | | | | | | | | |")
                    continue
                u = "pips" if e["unidad"] == "pips" else "u."
                a(f"| {s} | {tf} | {e['n_barras']} | {e['mediana_diferencial_precio']:.6g} | "
                  f"{e['mediana_comision_precio']:.6g} | {e['mediana_coste_precio']:.6g} | "
                  f"{e['mediana_coste_unidades']:.3f} {u} | {e['mediana_atr14_precio']:.6g} | "
                  f"{e['mediana_atr14_unidades']:.3f} {u} | **{e['coste_entre_atr']:.3f}** | |")
        a("")
    a(f"**Qué significa:** {INTERPRETACION.get('n3', '(pendiente)')}\n")

    a("## Número 3 bis (versión 2). Coste frente al ATR en H1, antes y después de la comisión corregida\n")
    a("Los 8 activos de la fase 17, solo barras anteriores al corte del holdout. «Antes» = la comisión "
      "por lote cobrada tal cual en la divisa de beneficio (como hacía el motor antes de ADR-0064); "
      "«después» = en la divisa de la cuenta, con `coste_operacion` ya corregido. El diferencial y "
      "el ATR son los mismos. Se marca con `*` el activo donde la cifra cambia.\n")
    for ventana, titulo in (("todo_el_tramo_previo", "Todo el tramo previo al corte"),
                            ("ultimos_3_anios", "Últimos 3 años previos al corte")):
        a(f"### {titulo} (H1)\n")
        a("| Activo | Divisa de beneficio | Coste/ATR antes | Coste/ATR después | Cambio | Cambio relativo |")
        a("|---|---|---|---|---|---|")
        for s in ACTIVOS_F17:
            r = datos["numero2_3"].get(s)
            if r is None:
                continue
            e = r["costes"][ventana]["H1"]
            if "antes_adr0064" not in e:
                continue
            ant, des = e["antes_adr0064"]["coste_entre_atr"], e["coste_entre_atr"]
            marca = " *" if e["antes_adr0064"]["cambia"] else ""
            rel = f"{(des / ant - 1) * 100:+.0f} %" if e["antes_adr0064"]["cambia"] else "0 %"
            a(f"| {s}{marca} | {r['costes']['ficha'].get('divisa_beneficio', '')} | {ant:.4f} | "
              f"**{des:.4f}** | {des - ant:+.4f} | {rel} |")
        a("")

    a("## Número 4 (versión 2). Lo ya mirado desde 2018, por activo y familia\n")
    a(f"Pruebas del registro (hasta el id {meta['registro_max_id']}) cuyo intervalo se solapa con el "
      f"tramo de confirmación [{TRAMO_CONFIRMACION_DESDE}, corte del holdout) de cada activo, sea "
      "cual sea su temporalidad o su tipo. Cada prueba se asigna a una de las 7 familias del plan "
      "(§2) **solo con su tipo y sus parámetros** (`params_json`, nunca métricas ni resultados; la "
      "regla está en `familia_de` de `numeros.py`). Lo que no encaja exactamente va a «sin "
      "familia»: no se adivina. Formato: `sel / cal` (selección / calibración). Es una cota "
      "superior: una prueba de tramo completo cuenta aunque no usara todo ese tramo. Las pruebas "
      "sin fechas no se pueden colocar en el tramo y se cuentan aparte.\n")
    n4 = datos["numero4"]
    cab = FAMILIAS + ["sin_familia"]
    a("| Activo | Corte | " + " | ".join(cab) + " | Total en tramo | Sin fechas |")
    a("|---|---|" + "---|" * (len(cab) + 2))
    tot_sin = 0
    tot_tramo = 0
    for s in ACTIVOS_F17:
        r = n4[s]
        if r["corte"] is None:
            a(f"| {s} | sin corte | " + " | ".join("" for _ in cab) + " | | |")
            continue
        celdas = []
        for f in cab:
            e = r["por_familia"].get(f)
            celdas.append("0" if e is None else f"{e['seleccion']} / {e['calibracion']}")
        sf = r["por_familia"].get("sin_familia")
        if sf:
            tot_sin += sf["seleccion"] + sf["calibracion"]
        tot_tramo += r["total_en_tramo"]
        a(f"| {s} | {r['corte'][:10]} | " + " | ".join(celdas) + f" | {r['total_en_tramo']} | {r['sin_fechas']} |")
    a("")
    a(f"**Sin familia: {tot_sin} de {tot_tramo} pruebas** en el tramo, sumando los 8 activos.\n")
    a("### Parejas (activo, familia) ya miradas\n")
    a("Listadas, sin decidir nada: el informe no excluye ninguna. Qué haría falta decidir está al "
      "final de esta sección.\n")
    a("| Activo | Familia | Pruebas (sel / cal) | Por temporalidad |")
    a("|---|---|---|---|")
    miradas = 0
    for s in ACTIVOS_F17:
        r = n4[s]
        if r["corte"] is None:
            continue
        for f in FAMILIAS:
            e = r["por_familia"].get(f)
            if e is None:
                continue
            miradas += 1
            tfs = ", ".join(f"{t}: {n}" for t, n in sorted(e["por_tf"].items()))
            a(f"| {s} | {f} | {e['seleccion']} / {e['calibracion']} | {tfs} |")
    if miradas == 0:
        a("| (ninguna) | | | |")
    a("")
    a(f"Hay **{miradas}** parejas ya miradas de las {len(ACTIVOS_F17) * len(FAMILIAS)} posibles "
      f"({len(ACTIVOS_F17)} activos por {len(FAMILIAS)} familias).\n")
    a(f"**Qué significa y qué hay que decidir:** {INTERPRETACION.get('n4', '(pendiente)')}\n")

    a("## Lo que esto cambia para la fase 17\n")
    for linea in INTERPRETACION.get("f17", []):
        a(f"- {linea}")
    a("")
    a("Resultados sobre datos pasados.")
    return "\n".join(L) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--hasta-id", type=int, default=None)
    ap.add_argument("--sin-cache", action="store_true")
    ap.add_argument("--fecha", default=None, help="fecha a escribir en el md (por defecto, hoy)")
    args = ap.parse_args()

    raiz = raiz_almacen()
    if not (raiz / "forja.sqlite").exists():
        print(f"no hay registro en {raiz}", file=sys.stderr)
        return 1
    con = abrir_registro_ro(raiz / "forja.sqlite")
    max_id = args.hasta_id if args.hasta_id is not None else int(con.execute("SELECT max(id) FROM prueba").fetchone()[0])
    cortes = cortes_registro(con)
    n1 = numero1(con, cortes, max_id)
    n4 = numero4(con, cortes, max_id)
    leidas = int(con.execute("SELECT count(*) FROM prueba WHERE id <= ?", (max_id,)).fetchone()[0])
    con.close()

    almacen = Almacen(raiz)
    cache = Path(tempfile.gettempdir()) / "forja_numeros"
    n23: dict = {}
    for s in ACTIVOS:
        if cortes.get(s) is None:
            print(f"{s}: sin corte de holdout registrado; no se calcula", flush=True)
            continue
        print(f"{s}: datos y costes...", flush=True)
        n23[s] = numeros_2_3(almacen, s, cortes[s], cache, not args.sin_cache)

    datos = {
        "meta": {
            "version_guion": VERSION_GUION,
            "registro_max_id": max_id,
            "registro_filas_leidas": leidas,
            "activos": ACTIVOS,
            "activos_fase_17": ACTIVOS_F17,
            "familias": FAMILIAS,
            "tramo_confirmacion_desde": TRAMO_CONFIRMACION_DESDE,
            "candidatas": CANDIDATAS,
            "umbral_densidad": UMBRAL_DENSIDAD,
            "potencia_anios_supuestos": POTENCIA_ANIOS,
            "ventana_reciente_anios": VENTANA_RECIENTE_ANIOS,
        },
        "numero1": n1,
        "numero2_3": n23,
        "numero4": n4,
    }
    fecha = args.fecha or date.today().isoformat()
    (DIR_JSON / "numeros.json").write_text(json.dumps(datos, indent=1, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")
    (DIR_JSON / "numeros.md").write_text(md(datos, fecha), encoding="utf-8")
    print("escrito numeros.json y numeros.md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
