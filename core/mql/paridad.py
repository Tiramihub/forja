"""La comparación con el Strategy Tester (§11, plan de la fase 3 §5).

- **Criterios por defecto.** Al menos el 95 % de las posiciones coinciden en dirección y en
  entrada (±1 barra de la estrategia), y el beneficio neto difiere menos del 5 % o, como mucho,
  el 1 % del dinero movido (ADR-0031).
- **Posiciones, no filas.** Las salidas parciales son la misma posición, en los dos lados.
- **Al acabar.** Una posición que sigue abierta en el volcado del EA la cierra después el
  tester: cuenta para coincidir, pero su neto no se compara en ningún lado.
- **Si no se cumple,** se señala la primera divergencia. Con el modo diagnóstico (paso 4 del
  plan) se llegará hasta el nodo y su valor en cada lado.
"""

from dataclasses import dataclass, field
from typing import Any

import numpy as np

from core.data.ficha import FichaSimbolo
from core.data.formato import ts_a_iso
from core.data.importar.mt5 import a_utc

COINCIDENCIA_MIN_PCT = 95.0
NETO_MAX_PCT = 5.0
MOVIDO_MAX_PCT = 1.0  # sobre la suma de |neto| de cada posición (ADR-0031)
TOLERANCIA_NODO = 1e-6  # como el golden de los indicadores de la fase 1
SWAP_MODOS = {
    "SYMBOL_SWAP_MODE_POINTS": "puntos",
    "SYMBOL_SWAP_MODE_CURRENCY_SYMBOL": "dinero_por_lote",
    "SYMBOL_SWAP_MODE_CURRENCY_MARGIN": "dinero_por_lote",
    "SYMBOL_SWAP_MODE_CURRENCY_DEPOSIT": "dinero_por_lote",
    "SYMBOL_SWAP_MODE_INTEREST_CURRENT": "pct_anual",
    "SYMBOL_SWAP_MODE_INTEREST_OPEN": "pct_anual",
}
DIAS_MQL = {1: "lunes", 2: "martes", 3: "miercoles", 4: "jueves", 5: "viernes"}
# Zona y cierre del día del servidor, para que el día del motor sea el suyo.
RELOJ_SERVIDOR = {"eet": ("Europe/Athens", "00:00"), "ny+7": ("America/New_York", "17:00")}
DIAS_MQL_TODOS = ("domingo", "lunes", "martes", "miercoles", "jueves", "viernes", "sabado")
TODA_LA_SEMANA = ["domingo", "lunes", "martes", "miercoles", "jueves", "viernes", "sabado"]


@dataclass(frozen=True)
class OperacionMT5:
    posicion: int
    entrada_ns: int  # UTC
    direccion: int  # +1 largo, −1 corto
    lotes: float
    precio_entrada: float
    precio_salida: float | None  # la última salida
    salida_ns: int | None
    neto: float  # beneficio, comisión y swap de la posición
    cerrada: bool


@dataclass(frozen=True)
class PosicionMotor:
    entrada_ns: int
    direccion: int
    neto: float


@dataclass
class ResultadoParidad:
    n_motor: int
    n_mt5: int
    coincidentes: int
    pct_coincidencia: float
    neto_motor: float
    neto_mt5: float
    dif_neto_pct: float | None  # None si el neto del tester es 0
    pasa: bool
    # La suma de |neto| de cada posición en MT5. Con un neto cercano a 0, el % de arriba se dispara
    # por muy poco dinero: la diferencia también se mide sobre esto (ADR-0031).
    dinero_movido: float = 0.0
    dif_movido_pct: float | None = None  # None si no se movió nada
    primera_divergencia: str | None = None
    solo_motor: list[int] = field(default_factory=list)  # entrada, ns
    solo_mt5: list[int] = field(default_factory=list)
    # Cada criterio y los umbrales con que se midió: la pantalla los lee, no los repite.
    coincidencia_ok: bool = False
    neto_ok: bool = False
    umbrales: dict[str, float] = field(default_factory=dict)


def leer_volcado(texto: str, zona_servidor: str) -> list[OperacionMT5]:
    """El CSV que escribe el EA con `ForjaVolcado`, en posiciones y con las horas en UTC."""
    filas = [x.split(",") for x in texto.splitlines() if x and not x.startswith("#")]
    if not filas or filas[0][0] != "ticket":
        raise ValueError("el volcado del EA no tiene la cabecera esperada")
    col = {nombre: i for i, nombre in enumerate(filas[0])}
    por_posicion: dict[int, list[list[str]]] = {}
    for f in filas[1:]:
        por_posicion.setdefault(int(f[col["posicion"]]), []).append(f)

    def numero(f: list[str], c: str) -> float:
        return float(f[col[c]])

    def utc(s: str) -> int:
        return int(a_utc(np.array([int(s)], np.int64), zona_servidor)[0])

    ops = []
    for pos, deals in por_posicion.items():
        entradas = [d for d in deals if d[col["entrada"]] == "in"]
        salidas = [d for d in deals if d[col["entrada"]] == "out"]
        if not entradas:
            continue
        e = entradas[0]
        lotes = sum(numero(d, "lotes") for d in entradas)
        cerrada = abs(sum(numero(d, "lotes") for d in salidas) - lotes) < 1e-9
        neto = sum(numero(d, c) for d in deals for c in ("beneficio", "comision", "swap"))
        ops.append(
            OperacionMT5(
                posicion=pos,
                entrada_ns=utc(e[col["tiempo_servidor"]]),
                direccion=1 if e[col["tipo"]] == "buy" else -1,
                lotes=lotes,
                precio_entrada=numero(e, "precio"),
                precio_salida=numero(salidas[-1], "precio") if salidas else None,
                salida_ns=utc(salidas[-1][col["tiempo_servidor"]]) if salidas else None,
                neto=neto if salidas else 0.0,
                cerrada=cerrada,
            )
        )
    return sorted(ops, key=lambda o: (o.entrada_ns, o.posicion))


def operaciones_motor(ops: Any) -> list[PosicionMotor]:
    """La tabla de operaciones del motor, por posición: las parciales son la misma."""
    if ops.num_rows == 0:
        return []
    # Una parcial no cierra la posición: su neto va con el cierre que venga después. Dos posiciones
    # de una orden pueden entrar en la misma barra base: cada cierre es una.
    parciales: dict[tuple[str, int, int], float] = {}
    posiciones = []
    for orden, t, d, n, motivo in zip(
        ops.column("orden").to_pylist(),
        ops.column("entrada_ts").to_pylist(),
        ops.column("direccion").to_pylist(),
        ops.column("neto").to_pylist(),
        ops.column("motivo").to_pylist(),
        strict=True,
    ):
        clave = (orden, t, d)
        if motivo == "parcial":
            parciales[clave] = parciales.get(clave, 0.0) + n
        else:
            posiciones.append(PosicionMotor(t, d, n + parciales.pop(clave, 0.0)))
    posiciones.extend(PosicionMotor(t, d, n) for (_, t, d), n in parciales.items())
    return sorted(posiciones, key=lambda p: p.entrada_ns)


def _lado(d: int) -> str:
    return "largo" if d > 0 else "corto"


def comparar(
    motor: list[PosicionMotor],
    mt5: list[OperacionMT5],
    barra_ns: int,
    coincidencia_min_pct: float = COINCIDENCIA_MIN_PCT,
    neto_max_pct: float = NETO_MAX_PCT,
    movido_max_pct: float = MOVIDO_MAX_PCT,
) -> ResultadoParidad:
    """Empareja en orden de tiempo. Cada posición se usa una vez, con la más cercana de su
    dirección a ±1 barra de la estrategia."""
    libres = list(range(len(mt5)))
    parejas: list[tuple[int, int]] = []
    solo_motor: list[int] = []
    for i, p in enumerate(motor):
        candidatas = [
            j
            for j in libres
            if mt5[j].direccion == p.direccion and abs(mt5[j].entrada_ns - p.entrada_ns) <= barra_ns
        ]
        if candidatas:
            j = min(candidatas, key=lambda k: (abs(mt5[k].entrada_ns - p.entrada_ns), k))
            parejas.append((i, j))
            libres.remove(j)
        else:
            solo_motor.append(i)

    # El neto se compara sobre lo cerrado en MT5: lo abierto lo cierra después el tester.
    abiertas = {i for i, j in parejas if not mt5[j].cerrada}
    neto_motor = sum((p.neto for i, p in enumerate(motor) if i not in abiertas), 0.0)
    neto_mt5 = sum((o.neto for o in mt5), 0.0)
    total = max(len(motor), len(mt5))
    pct = 100.0 * len(parejas) / total if total else 100.0
    if neto_mt5:
        dif: float | None = abs(neto_motor - neto_mt5) / abs(neto_mt5) * 100
    else:
        dif = 0.0 if neto_motor == 0.0 else None  # no hay referencia con la que medir
    movido = sum((abs(o.neto) for o in mt5), 0.0)
    dif_movido = abs(neto_motor - neto_mt5) / movido * 100 if movido else None
    neto_ok = (dif is not None and dif < neto_max_pct) or (
        dif_movido is not None and dif_movido <= movido_max_pct
    )
    pasa = pct >= coincidencia_min_pct and neto_ok

    divergencia = None
    if not pasa:
        eventos = [(motor[i].entrada_ns, 0, motor[i].direccion) for i in solo_motor]
        eventos += [(mt5[j].entrada_ns, 1, mt5[j].direccion) for j in libres]
        if eventos:
            t, lado, d = min(eventos)
            donde = "solo en MT5" if lado else "solo en el motor"
            divergencia = f"{ts_a_iso(t)}: posición {_lado(d)} {donde}"
        else:
            divergencia = (
                f"las posiciones coinciden, pero el neto no: motor {neto_motor:.2f}, "
                f"MT5 {neto_mt5:.2f}"
            )
    return ResultadoParidad(
        n_motor=len(motor),
        n_mt5=len(mt5),
        coincidentes=len(parejas),
        pct_coincidencia=pct,
        neto_motor=neto_motor,
        neto_mt5=neto_mt5,
        dif_neto_pct=dif,
        pasa=pasa,
        dinero_movido=movido,
        dif_movido_pct=dif_movido,
        primera_divergencia=divergencia,
        solo_motor=[motor[i].entrada_ns for i in solo_motor],
        solo_mt5=[mt5[j].entrada_ns for j in libres],
        coincidencia_ok=pct >= coincidencia_min_pct,
        neto_ok=neto_ok,
        umbrales={
            "coincidencia": coincidencia_min_pct,
            "neto": neto_max_pct,
            "movido": movido_max_pct,
        },
    )


def fuente_de_servidor(servidor: str) -> str:
    """El nombre con el que se anotan los datos y la ficha de un servidor de MT5."""
    return f"mt5:{servidor.lower()}"


def leer_diagnostico(texto: str, zona_servidor: str) -> tuple[np.ndarray, dict[str, np.ndarray]]:
    """El volcado de `ForjaDiagnostico`: el tiempo de cada barra en UTC y, por `nodo.puerto`, su
    valor en esa barra (NaN si estaba sin calcular)."""
    lineas = [x for x in texto.splitlines() if x]
    if not lineas or not lineas[0].startswith("tiempo_servidor"):
        raise ValueError("el diagnóstico del EA no tiene la cabecera esperada")
    columnas = lineas[0].split(",")[1:]
    datos = np.array([[float(v) for v in x.split(",")] for x in lineas[1:]], np.float64).reshape(
        -1, len(columnas) + 1
    )
    ts = a_utc(datos[:, 0].astype(np.int64), zona_servidor)
    return ts, {c: datos[:, k + 1] for k, c in enumerate(columnas)}


def divergencias_de_nodos(
    ts_mt5: np.ndarray,
    mt5: dict[str, np.ndarray],
    ts_motor: np.ndarray,
    motor: dict[str, np.ndarray],
    desde_ns: int = 0,
    tolerancia: float = TOLERANCIA_NODO,
) -> dict[str, str]:
    """Compara nodo a nodo, en las barras comunes desde `desde_ns`: las señales, exactas; los
    números, con error relativo. Da, por `nodo.puerto`, su primera divergencia."""
    comunes, i_mt5, i_motor = np.intersect1d(ts_mt5, ts_motor, return_indices=True)
    if not len(comunes):
        raise ValueError("el diagnóstico y el motor no tienen ninguna barra en común")
    usar = comunes >= desde_ns
    salida: dict[str, str] = {}
    for nombre, valores in mt5.items():
        if nombre not in motor:
            salida[nombre] = "no está en el motor"
            continue
        a = valores[i_mt5][usar]
        b = np.asarray(motor[nombre], np.float64)[i_motor][usar]
        con_valor = np.isfinite(a) & np.isfinite(b)
        escala = np.maximum(np.abs(a), np.abs(b))
        with np.errstate(invalid="ignore", divide="ignore"):
            rel = np.where(escala > 1e-12, np.abs(a - b) / escala, np.abs(a - b))
        mal = np.where(con_valor, rel > tolerancia, np.isfinite(a) != np.isfinite(b))
        if mal.any():
            k = int(np.flatnonzero(mal)[0])
            salida[nombre] = (
                f"{int(mal.sum())} barras; la primera, {ts_a_iso(int(comunes[usar][k]))}: "
                f"MT5 {a[k]}, motor {b[k]}"
            )
    return salida


def _sesiones(texto: str) -> list[dict[str, Any]]:
    """Las sesiones de operar de `SymbolInfoSessionTrade`, `dia:desde-hasta;...` en segundos, con
    el 0 de MQL (domingo). Sin ese dato (una exportación antigua), toda la semana."""
    if not texto:
        return [{"dias": TODA_LA_SEMANA, "desde": "00:00", "hasta": "24:00"}]

    def hora(segundos: int) -> str:
        return f"{segundos // 3600:02d}:{segundos % 3600 // 60:02d}"

    sesiones = []
    for tramo in texto.split(";"):
        dia, rango = tramo.split(":")
        desde, hasta = (int(x) for x in rango.split("-"))
        if desde < hasta:
            sesiones.append(
                {"dias": [DIAS_MQL_TODOS[int(dia)]], "desde": hora(desde), "hasta": hora(hasta)}
            )
    return sesiones or [{"dias": TODA_LA_SEMANA, "desde": "00:00", "hasta": "24:00"}]


def ficha_de_broker(meta: dict[str, str], base: FichaSimbolo, zona: str = "eet") -> FichaSimbolo:
    """La ficha con los datos que da `SymbolInfo` en la cabecera de la exportación. La
    paridad usa los costes del bróker, no los provisionales del vault. `SymbolInfo` no da la
    comisión: el demo de MetaQuotes no cobra ninguna."""
    if "contrato" not in meta:
        raise ValueError("la exportación no trae el contrato: repítela con el script actual")
    swap = SWAP_MODOS.get(meta.get("swap_modo", ""))
    if swap is None:
        raise ValueError(f"modo de swap sin equivalente: {meta.get('swap_modo')!r}")
    servidor = meta.get("servidor", "desconocido")
    reloj_zona, cierre = RELOJ_SERVIDOR[zona]
    datos = base.model_dump()
    datos |= {
        "fuente_ficha": fuente_de_servidor(servidor),
        "punto": float(meta["punto"]),
        "digitos": int(meta["digitos"]),
        "contrato": float(meta["contrato"]),
        "lote_min": float(meta["lote_min"]),
        "lote_max": float(meta["lote_max"]),
        "lote_paso": float(meta["lote_paso"]),
        "stops_nivel_min_puntos": int(meta["stops_nivel"]),
        "swap_modo": swap,
        "swap_largo": float(meta["swap_largo"]),
        "swap_corto": float(meta["swap_corto"]),
        "triple_swap_dia": DIAS_MQL.get(int(meta["swap_triple"]), base.triple_swap_dia),
        "comision_modo": "ninguna",
        "comision": 0.0,
        "zona_sesion": reloj_zona,
        "cierre_diario": cierre,
        "sesiones": _sesiones(meta.get("sesiones", "")),
        "nota": f"Datos de SymbolInfo del servidor {servidor}; sin comisión. Solo para la paridad.",
    }
    return FichaSimbolo.model_validate(datos)
