"""Del grafo validado al plan del núcleo: se evalúan los nodos de series en orden
topológico y se traducen las órdenes, salidas y riesgo a los arrays de `nucleo.simular`.

No hay lógica duplicada a mano (principio 7): cada nodo se evalúa con su evaluador
registrado en `core/engine/series.py`.

`cache` (opcional) guarda las salidas de cada nodo por su firma: tipo, parámetros y firmas
de sus entradas. Sirve para un mismo mercado: el optimizador evalúa miles de combinaciones
que comparten indicadores (§8, "indicadores en caché por combinación de parámetros").
"""

from dataclasses import dataclass, field
from typing import Any

import numpy as np

from core.canonico import json_canonico
from core.engine import nucleo as nu
from core.engine.mercado import Mercado
from core.engine.series import EVALUADORES, ohlc
from core.graph.catalogo import CATALOGO, Catalogo
from core.graph.esquema import Grafo, Nodo
from core.graph.validar import partir_referencia
from core.indicators.volatilidad import atr, rango_verdadero


class ErrorCompilacion(ValueError):
    pass


Cache = dict[Any, Any]
# Solo se guardan los nodos caros de calcular; la lógica (señales booleanas, una por
# combinación) se recalcula, para que la caché no crezca con el número de combinaciones.
CATEGORIAS_EN_CACHE = frozenset({"indicador", "nivel", "datos"})


@dataclass
class Plan:
    ordenes: list[str]  # id de cada nodo de orden, en el orden de o_int
    o_int: np.ndarray
    o_real: np.ndarray
    senal: np.ndarray
    nivel_l: np.ndarray
    nivel_c: np.ndarray
    s_val: np.ndarray
    t_val: np.ndarray
    tr_dist: np.ndarray
    co_senal: np.ndarray
    # Guardian por régimen o spread: la señal de la barra j no abre (plan de la fase 5, §2).
    g_bloqueo: np.ndarray
    r_tope: np.ndarray  # Kelly: el tope del riesgo en % en cada barra (por régimen, o fijo)
    sh_cond: np.ndarray  # Self-Healer: las condiciones activas en cada barra, en bits
    prop: np.ndarray  # los límites de prop firm de toda la estrategia (N_PROP valores)
    ks: np.ndarray  # el kill switch de toda la estrategia (N_KS valores)
    # salida.roi (ADR-0072): con la señal cierta en la barra j, no sale por ROI en la siguiente.
    mantener: np.ndarray | None = None
    valores: dict[tuple[str, str], np.ndarray] = field(default_factory=dict)


def topes_kelly(m: Mercado, tipo: str, q: dict[str, Any]) -> np.ndarray:
    """El tope del Kelly en cada barra de la estrategia: fijo, o el del régimen de esa barra
    (ADR-0018). En el calentamiento del clasificador, el tope más bajo."""
    if tipo == "riesgo.kelly":
        return np.full(m.barra.n, float(q["tope_pct"]))
    from core.engine.motor import regimen_de_barras
    from core.regime.clasificador import ESTADOS

    topes = np.array([float(q[f"tope_{e}"]) for e in ESTADOS])
    estado = regimen_de_barras(m)
    out: np.ndarray = np.where(estado >= 0, topes[np.maximum(estado, 0)], topes.min())
    return out


def _params(nodo: Nodo, congelado_siempre: bool = False) -> dict[str, Any]:
    """`congelado_siempre`: el modelo congelado también en las barras con que se entrenó, como el
    EA (la paridad y el golden). Si no, esas barras van en walk-forward (ADR-0043)."""
    d: dict[str, Any] = {k: p.valor for k, p in nodo.params.items()}
    if nodo.modelo is not None:  # ADR-0043: el modelo congelado de un nodo de IA
        d["modelo"] = nodo.modelo
        if congelado_siempre:
            d["congelado_siempre"] = True
    return d


def orden_topologico(grafo: Grafo) -> list[Nodo]:
    ids = {n.id: n for n in grafo.nodos}
    pendientes: dict[str, set[str]] = {n.id: set() for n in grafo.nodos}
    for n in grafo.nodos:
        for ref in n.entradas.values():
            partes = partir_referencia(ref)
            if partes and partes[0] in ids:
                pendientes[n.id].add(partes[0])
    orden: list[Nodo] = []
    hechos: set[str] = set()
    while len(orden) < len(ids):
        listos = sorted(i for i, dep in pendientes.items() if i not in hechos and dep <= hechos)
        if not listos:
            raise ErrorCompilacion("el grafo tiene un ciclo (¿no se validó?)")
        for i in listos:
            orden.append(ids[i])
            hechos.add(i)
    return orden


class Evaluacion:
    """Valores de las salidas de los nodos de series y de las fuentes que se usan."""

    def __init__(self, m: Mercado, catalogo: Catalogo) -> None:
        self.m = m
        self.catalogo = catalogo
        self.valores: dict[tuple[str, str], np.ndarray] = {}

    def resolver(self, ref: str) -> np.ndarray:
        partes = partir_referencia(ref)
        if partes is None or partes[1] is None:
            raise ErrorCompilacion(f"referencia sin normalizar: {ref!r} (usa cargar())")
        nombre, puerto = partes[0], partes[1]
        if (nombre, puerto) not in self.valores:
            fuente = self.catalogo.fuente(nombre)
            if fuente is None:
                raise ErrorCompilacion(f"referencia sin evaluar: {ref}")
            for p, v in EVALUADORES[fuente.tipo](self.m, {}, {}).items():
                self.valores[(nombre, p)] = np.asarray(v)
        return self.valores[(nombre, puerto)]


def evaluar_series(
    grafo: Grafo,
    m: Mercado,
    catalogo: Catalogo = CATALOGO,
    cache: Cache | None = None,
    congelado_siempre: bool = False,
) -> Evaluacion:
    ev = Evaluacion(m, catalogo)
    firmas: dict[str, Any] = {}

    def firma_ref(ref: str) -> Any:
        partes = partir_referencia(ref)
        assert partes is not None
        nombre, puerto = partes
        return (firmas[nombre], puerto) if nombre in firmas else ("fuente", nombre, puerto)

    for nodo in orden_topologico(grafo):
        tipo = catalogo.obtener(nodo.tipo)
        if tipo.categoria in ("orden", "salida", "riesgo", "gestion", "guardian"):
            continue
        evaluar = EVALUADORES.get(nodo.tipo)
        if evaluar is None:
            raise ErrorCompilacion(f"{nodo.tipo} no tiene evaluador en el motor")
        firma = (
            nodo.tipo,
            json_canonico(_params(nodo, congelado_siempre)),
            tuple(sorted((k, firma_ref(r)) for k, r in nodo.entradas.items())),
        )
        firmas[nodo.id] = firma
        guardar = cache is not None and tipo.categoria in CATEGORIAS_EN_CACHE
        salidas = cache.get(firma) if guardar and cache is not None else None
        if salidas is None:
            entradas = {k: ev.resolver(ref) for k, ref in nodo.entradas.items()}
            salidas = {
                p: np.asarray(v)
                for p, v in evaluar(m, entradas, _params(nodo, congelado_siempre)).items()
            }
            if guardar and cache is not None:
                cache[firma] = salidas
        for puerto, v in salidas.items():
            ev.valores[(nodo.id, puerto)] = v
    return ev


def _atr(m: Mercado, periodo: int, cache: Cache | None = None) -> np.ndarray:
    clave = ("atr", periodo)
    if cache is not None and clave in cache:
        guardado: np.ndarray = cache[clave]
        return guardado
    _, h, lo, c = ohlc(m, "bid")
    valor = atr(h, lo, c, periodo)
    if cache is not None:
        cache[clave] = valor
    return valor


def spread_de_entrada(m: Mercado) -> np.ndarray:
    """El spread, en puntos enteros, en la primera barra base tras el cierre de cada barra de la
    estrategia: lo que ve el EA al decidir en la apertura siguiente. NaN en la última."""
    clave = "spread_de_entrada"
    if clave not in m.memo:
        b = m.base
        k = np.minimum(m.i1, b.n - 1)
        sp = np.rint((b.ao[k] - b.o[k]) / m.ficha.punto)
        m.memo[clave] = np.where(m.i1 < b.n, sp, np.nan)
    guardado: np.ndarray = m.memo[clave]
    return guardado


def spread_anomalo(sp: np.ndarray, multiplo: float, barras: int, max_puntos: float) -> np.ndarray:
    """Para la señal de cada barra j: si el spread al entrar, sp[j], pasa de `max_puntos` o de
    `multiplo` veces la media de sp en las `barras` anteriores. Las cuentas, en enteros y sin
    dividir, como el EA."""
    fuera = np.zeros(len(sp), np.bool_)
    ok = np.isfinite(sp)
    if max_puntos > 0.0:
        fuera |= ok & (sp > max_puntos)
    if multiplo > 0.0 and len(sp) > barras:
        acum = np.concatenate([[0.0], np.cumsum(np.nan_to_num(sp))])
        j = np.arange(barras, len(sp))
        suma = acum[j] - acum[j - barras]
        fuera[j] |= ok[j] & (sp[j] * barras > multiplo * suma)
    return fuera


def anomalias(m: Mercado, q: dict[str, Any]) -> np.ndarray:
    """Guardián de anomalías (ADR-0018) para la señal de cada barra jj, que entraría al abrir
    jj + 1: volatilidad (z del rango verdadero de jj frente a las `barras` anteriores, desviación
    poblacional), spread al abrir, gap de la apertura de jj + 1 frente al cierre de jj en ATR de
    MT5 (14) y barra jj congelada (máximo igual al mínimo)."""
    b = m.barra
    n = b.n
    nb = int(q["barras"])
    tr = rango_verdadero(b.h, b.lo, b.c)
    fuera = np.zeros(n, np.bool_)
    z = float(q["z_volatilidad"])
    if z > 0 and n > nb:
        for jj in range(nb, n):
            v = tr[jj - nb : jj]
            sd = v.std()
            if sd > 0 and (tr[jj] - v.mean()) / sd > z:
                fuera[jj] = True
    fuera |= spread_anomalo(spread_de_entrada(m), float(q["spread_multiplo"]), nb, 0.0)
    g = float(q["gap_atr"])
    if g > 0 and n > 1:
        a = _atr(m, 14)
        salto = np.abs(b.o[1:] - b.c[:-1])
        fuera[:-1] |= np.isfinite(a[:-1]) & (salto > g * a[:-1])
    if q["congelados"] == "bloquear":
        fuera |= b.h == b.lo
    return fuera


def _nivel_de(nodo: Nodo, direccion: int, resolver: Any) -> np.ndarray:
    """El nivel de un stop u objetivo en un precio (ADR-0070) para la dirección de su orden a
    mercado: nivel_largo para los largos, nivel_corto para los cortos (G17)."""
    entrada = {1: "nivel_largo", -1: "nivel_corto"}.get(int(direccion))
    if entrada is None or entrada not in nodo.entradas:
        raise ErrorCompilacion(f"{nodo.id}: falta el nivel de la dirección de su orden")
    return np.asarray(resolver(nodo.entradas[entrada]), dtype=np.float64)


def compilar(
    grafo: Grafo,
    m: Mercado,
    catalogo: Catalogo = CATALOGO,
    cache: Cache | None = None,
    congelado_siempre: bool = False,
) -> Plan:
    ordenes = [n for n in grafo.nodos if catalogo.obtener(n.tipo).categoria == "orden"]
    if not ordenes:
        raise ErrorCompilacion("el grafo no tiene ninguna orden: un gestor solo se exporta")
    ev = evaluar_series(grafo, m, catalogo, cache, congelado_siempre)
    resolver = ev.resolver
    nj = m.barra.n
    no = len(ordenes)
    o_int = np.zeros((no, nu.N_INT), np.int64)
    o_real = np.zeros((no, nu.N_REAL))
    senal = np.zeros((no, nj), np.bool_)
    nivel_l = np.full((no, nj), np.nan)
    nivel_c = np.full((no, nj), np.nan)
    s_val = np.full((no, nj), np.nan)
    t_val = np.full((no, nj), np.nan)
    tr_dist = np.full((no, nj), np.nan)
    co_senal = np.zeros((no, nj), np.bool_)
    mantener = np.zeros((no, nj), np.bool_)
    g_bloqueo = np.zeros((no, nj), np.bool_)
    r_tope = np.zeros((no, nj))
    sh_cond = np.zeros((no, nj), np.int64)
    prop = np.zeros(nu.N_PROP)
    ks = np.zeros(nu.N_KS)

    enganchados: dict[str, list[Nodo]] = {o.id: [] for o in ordenes}
    for n in grafo.nodos:
        ref = n.entradas.get("orden")
        if ref is not None and catalogo.obtener(n.tipo).categoria in (
            "salida",
            "riesgo",
            "guardian",
        ):
            partes = partir_referencia(ref)
            if partes and partes[0] in enganchados:
                enganchados[partes[0]].append(n)

    for i, orden in enumerate(ordenes):
        p = _params(orden)
        tipo = orden.tipo.split(".")[1]
        o_int[i, nu.I_TIPO] = {"mercado": 0, "stop": 1, "limite": 2}[tipo]
        o_int[i, nu.I_DIR] = {"largo": 1, "corto": -1, "ambos": 0}[p.get("direccion", "largo")]
        o_int[i, nu.I_MAX] = int(p.get("max_posiciones", 1))
        o_int[i, nu.I_CANCEL] = {"fin_dia": 0, "nunca": 1, "barras": 2}[
            p.get("cancelar", "fin_dia")
        ]
        o_int[i, nu.I_EXP] = int(p.get("expiracion_barras", 1))
        o_int[i, nu.I_OCO] = {"descartar": 0, "largo": 1, "corto": 2}[
            p.get("oco_ambiguo", "descartar")
        ]
        o_int[i, nu.I_COLOCACION] = {"senal": 0, "inicio_dia": 1}[p.get("colocacion", "senal")]
        senal[i] = resolver(orden.entradas["senal"]).astype(bool)
        if tipo != "mercado":
            for lado, destino in (("nivel_largo", nivel_l), ("nivel_corto", nivel_c)):
                if lado in orden.entradas:
                    destino[i] = resolver(orden.entradas[lado])
            falta = {1: ["nivel_largo"], -1: ["nivel_corto"], 0: ["nivel_largo", "nivel_corto"]}
            for lado in falta[int(o_int[i, nu.I_DIR])]:
                if lado not in orden.entradas:
                    raise ErrorCompilacion(f"{orden.id}: la dirección pide la entrada {lado}")

        stop_inicial = None
        riesgo = None
        for nodo in enganchados[orden.id]:
            q = _params(nodo)
            nombre = nodo.tipo
            if nombre in ("salida.stop_fijo", "salida.stop_atr", "salida.stop_pct",
                          "salida.stop_nivel"):  # fmt: skip
                if stop_inicial is not None:
                    raise ErrorCompilacion(f"{orden.id}: solo admite un stop inicial")
                stop_inicial = nodo
                if nombre == "salida.stop_fijo":
                    o_int[i, nu.I_S_MODO] = 1
                    mult = m.ficha.punto if q["unidad"] == "puntos" else 1.0
                    s_val[i] = float(q["distancia"]) * mult
                elif nombre == "salida.stop_atr":
                    o_int[i, nu.I_S_MODO] = 1
                    s_val[i] = float(q["multiplo"]) * _atr(m, int(q["periodo_atr"]), cache)
                elif nombre == "salida.stop_nivel":
                    o_int[i, nu.I_S_MODO] = 3  # el nivel de cada barra (ADR-0070)
                    s_val[i] = _nivel_de(nodo, o_int[i, nu.I_DIR], resolver)
                else:
                    o_int[i, nu.I_S_MODO] = 2
                    s_val[i] = float(q["pct"])
            elif nombre == "salida.roi":
                if o_int[i, nu.I_T_MODO] != 0:
                    raise ErrorCompilacion(f"{orden.id}: solo admite un objetivo")
                o_int[i, nu.I_T_MODO] = 4  # objetivo que cambia con el tiempo (ADR-0072)
                t_val[i] = 0.0  # tiene valor en todas las barras: el escalón lo da el núcleo
                o_real[i, nu.R_ROI_P0] = float(q["pct_0"])
                for e in range(1, 6):
                    o_int[i, nu.I_ROI_M1 + e - 1] = int(q[f"minutos_{e}"])
                    o_real[i, nu.R_ROI_P0 + e] = float(q[f"pct_{e}"])
                o_real[i, nu.R_ROI_NETO] = 1.0 if q["neto"] == "si" else 0.0
                if "mantener" in nodo.entradas:
                    mantener[i] = np.nan_to_num(resolver(nodo.entradas["mantener"]), nan=0.0) != 0
            elif nombre in ("salida.objetivo_fijo", "salida.objetivo_atr", "salida.objetivo_r",
                            "salida.objetivo_nivel"):  # fmt: skip
                if o_int[i, nu.I_T_MODO] != 0:
                    raise ErrorCompilacion(f"{orden.id}: solo admite un objetivo")
                if nombre == "salida.objetivo_fijo":
                    o_int[i, nu.I_T_MODO] = 1
                    mult = m.ficha.punto if q["unidad"] == "puntos" else 1.0
                    t_val[i] = float(q["distancia"]) * mult
                elif nombre == "salida.objetivo_atr":
                    o_int[i, nu.I_T_MODO] = 1
                    t_val[i] = float(q["multiplo"]) * _atr(m, int(q["periodo_atr"]), cache)
                elif nombre == "salida.objetivo_nivel":
                    o_int[i, nu.I_T_MODO] = 3  # el nivel de cada barra (ADR-0070)
                    t_val[i] = _nivel_de(nodo, o_int[i, nu.I_DIR], resolver)
                else:
                    o_int[i, nu.I_T_MODO] = 2
                    t_val[i] = float(q["multiplo"])
            elif nombre == "salida.trailing_pct":
                if o_int[i, nu.I_TRAIL] != 0:
                    raise ErrorCompilacion(f"{orden.id}: solo admite un trailing")
                o_int[i, nu.I_TRAIL] = 2  # en %, con el cierre (ADR-0072)
                o_real[i, nu.R_TR_PCT] = float(q["pct"])
                o_real[i, nu.R_TR_ACT] = float(q["activar_pct"])
                o_int[i, nu.I_TR_SOLO] = 1 if q["solo_tras_activar"] == "si" else 0
            elif nombre == "salida.senal_con_beneficio":
                if o_int[i, nu.I_CONTRARIA] != 0:
                    raise ErrorCompilacion(f"{orden.id}: solo admite una salida por señal")
                o_int[i, nu.I_CONTRARIA] = 2  # solo con beneficio neto (ADR-0072)
                o_real[i, nu.R_CO_MARGEN] = float(q["margen_pct"])
                co_senal[i] = resolver(nodo.entradas["senal"]).astype(bool)
            elif nombre == "salida.trailing_atr":
                o_int[i, nu.I_TRAIL] = 1
                tr_dist[i] = float(q["multiplo"]) * _atr(m, int(q["periodo_atr"]), cache)
            elif nombre == "salida.breakeven":
                o_int[i, nu.I_BE] = 1
                o_real[i, nu.R_BE_ACT] = float(q["activar_r"])
                o_real[i, nu.R_BE_MARGEN] = float(q["margen_r"])
            elif nombre == "salida.parcial":
                o_int[i, nu.I_PARCIAL] = 1
                o_real[i, nu.R_PA_FRAC] = float(q["fraccion"])
                o_real[i, nu.R_PA_R] = float(q["objetivo_r"])
            elif nombre == "salida.tiempo":
                o_int[i, nu.I_TI_MODO] = 1 if q["modo"] == "barras" else 2
                o_int[i, nu.I_TI_N] = int(q["barras"])
            elif nombre == "salida.cierre_viernes":
                o_int[i, nu.I_VIERNES] = 1
                o_int[i, nu.I_VI_MIN] = int(q["hora_broker"]) * 60
            elif nombre == "salida.senal_contraria":
                if o_int[i, nu.I_CONTRARIA] != 0:
                    raise ErrorCompilacion(f"{orden.id}: solo admite una salida por señal")
                o_int[i, nu.I_CONTRARIA] = 1
                co_senal[i] = resolver(nodo.entradas["senal"]).astype(bool)
            elif nombre == "guardian.pausa_perdidas":
                o_int[i, nu.I_G_PERD] = int(q["perdidas"])
                o_int[i, nu.I_G_PBARRAS] = int(q["barras"])
            elif nombre == "guardian.pausa_drawdown":
                o_real[i, nu.R_G_DDD] = float(q["dd_diario_pct"])
                o_real[i, nu.R_G_DDT] = float(q["dd_total_pct"])
                o_int[i, nu.I_G_DDBARRAS] = int(q["barras"])
            elif nombre == "guardian.pausa_regimen":
                g_bloqueo[i] |= ~EVALUADORES["filtro.regimen"](m, {}, q)["senal"].astype(bool)
            elif nombre == "guardian.pausa_spread":
                g_bloqueo[i] |= spread_anomalo(
                    spread_de_entrada(m), float(q["multiplo"]), int(q["barras"]),
                    float(q["max_puntos"]),
                )  # fmt: skip
            elif nombre == "guardian.pausa_noticias":
                from core.engine.noticias import SinCalendario, ventana

                try:
                    en_ventana = ventana(m, q)
                except SinCalendario as sin:
                    raise ErrorCompilacion(str(sin)) from sin
                g_bloqueo[i] |= en_ventana
                if q["cerrar"] == "si":  # sale en la apertura de la primera barra de la ventana
                    o_int[i, nu.I_CONTRARIA] = 1
                    co_senal[i] |= en_ventana
            elif nombre == "guardian.rr_minimo":
                o_real[i, nu.R_RR_MIN] = float(q["minimo"])
            elif nombre == "guardian.anomalias":
                g_bloqueo[i] |= anomalias(m, q)
            elif nombre == "riesgo.lote_fijo":
                riesgo = nodo
                o_int[i, nu.I_R_MODO] = 0
                o_real[i, nu.R_R_VAL] = float(q["lotes"])
            elif nombre == "riesgo.porcentaje":
                riesgo = nodo
                o_int[i, nu.I_R_MODO] = 1
                o_real[i, nu.R_R_VAL] = float(q["riesgo_pct"])
            elif nombre == "riesgo.modo_recuperacion":
                riesgo = nodo
                o_int[i, nu.I_R_MODO] = 3
                o_real[i, nu.R_R_VAL] = float(q["riesgo_pct"])
                o_real[i, nu.R_REC_DD] = float(q["dd_pct"])
                o_real[i, nu.R_REC_FACTOR] = float(q["factor"])
            elif nombre == "guardian.prop_firm":
                # Toda la estrategia: la regla G13 deja uno por grafo.
                prop[nu.P_ACTIVO] = 1.0
                prop[nu.P_CAPITAL] = float(q["capital"])
                prop[nu.P_DIARIA] = float(q["perdida_diaria_pct"])
                prop[nu.P_DIARIA_BASE] = 0.0 if q["diaria_sobre"] == "inicial" else 1.0
                prop[nu.P_TOTAL] = float(q["perdida_total_pct"])
                prop[nu.P_TOTAL_TIPO] = {"fija": 0.0, "trailing_intradia": 1.0,
                                         "trailing_cierre": 2.0}[q["total_tipo"]]  # fmt: skip
                prop[nu.P_OBJETIVO] = float(q["objetivo_pct"])
                prop[nu.P_DIAS_MIN] = float(q["dias_min"])
            elif nombre == "guardian.kill_switch":
                acciones = {"ninguna": 0, "riesgo_mitad": 1, "sin_nuevas": 2, "cerrar_todo": 3,
                            "detener": 4}  # fmt: skip
                ks[0] = 1.0
                for e in range(4):
                    ks[1 + 2 * e] = float(q[f"umbral_{e + 1}"])
                    ks[2 + 2 * e] = acciones[q[f"accion_{e + 1}"]]
            elif nombre == "guardian.self_healer":
                o_int[i, nu.I_SH_VENTANA] = int(q["ventana"])
                o_int[i, nu.I_SH_MINIMO] = int(q["minimo"])
                o_int[i, nu.I_SH_RACHA] = int(q["racha_max"])
                o_real[i, nu.R_SH_PF] = float(q["pf_min"])
                o_real[i, nu.R_SH_ACIERTO] = float(q["acierto_min_pct"])
                o_real[i, nu.R_SH_LOTE] = float(q["factor_lote"])
                o_real[i, nu.R_SH_STOP] = float(q["factor_stop"])
                o_real[i, nu.R_SH_COMA] = float(q["pf_coma"])
                conds = [c for c in ("c1", "c2", "c3") if c in nodo.entradas]
                o_int[i, nu.I_SH_NC] = len(conds)
                for bit, c in enumerate(conds):
                    activa = np.nan_to_num(resolver(nodo.entradas[c]), nan=0.0) != 0.0
                    sh_cond[i] |= activa.astype(np.int64) << bit
            elif nombre in ("riesgo.kelly", "riesgo.kelly_regimen"):
                riesgo = nodo
                o_int[i, nu.I_R_MODO] = 4
                o_int[i, nu.I_K_VENTANA] = int(q["ventana"])
                o_int[i, nu.I_K_MINIMO] = int(q["minimo"])
                o_real[i, nu.R_R_VAL] = float(q["inicial_pct"])
                o_real[i, nu.R_K_FRACCION] = float(q["fraccion"])
                o_real[i, nu.R_K_PISO] = float(q["piso_pct"])
                r_tope[i] = topes_kelly(m, nombre, q)
            elif nombre == "riesgo.dinero":
                riesgo = nodo
                o_int[i, nu.I_R_MODO] = 2
                o_real[i, nu.R_R_VAL] = float(q["importe"])
            else:
                raise ErrorCompilacion(f"{nombre} no tiene traducción en el motor")
        if riesgo is None:
            raise ErrorCompilacion(f"{orden.id}: no tiene nodo de riesgo")
        # Un trailing sin stop inicial pone el stop inicial a su misma distancia.
        if stop_inicial is None and o_int[i, nu.I_TRAIL] == 1:
            o_int[i, nu.I_S_MODO] = 1
            s_val[i] = tr_dist[i]
        if o_int[i, nu.I_R_MODO] != 0 and o_int[i, nu.I_S_MODO] == 0:
            raise ErrorCompilacion(f"{orden.id}: el riesgo por % o por dinero necesita un stop")

    return Plan(
        ordenes=[o.id for o in ordenes],
        o_int=o_int,
        o_real=o_real,
        senal=senal,
        nivel_l=nivel_l,
        nivel_c=nivel_c,
        s_val=s_val,
        t_val=t_val,
        tr_dist=tr_dist,
        co_senal=co_senal,
        g_bloqueo=g_bloqueo,
        r_tope=r_tope,
        sh_cond=sh_cond,
        prop=prop,
        ks=ks,
        mantener=mantener,
        valores=ev.valores,
    )
