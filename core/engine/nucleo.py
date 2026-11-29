"""Bucle de órdenes y posiciones en Numba sobre la serie base (§7).

Sin `fastmath` (ADR-0012). Todo es determinista: el slippage aleatorio llega ya generado con
la semilla. El mismo `revisar_barra` decide las salidas por stop y objetivo en el motor del
grafo y en la simulación en lote de entradas arbitrarias (ADR-0005).

Convenciones (§7):
- los largos entran al ask y salen al bid; los cortos, al revés;
- el slippage (por defecto, un cuarto del spread de la barra; ADR-0034) va en contra en las
  entradas y en las salidas a mercado o por stop; no en las límite ni en el objetivo, ni en el
  stop out, que ya liquida al peor precio (ADR-0033);
- si el stop y el objetivo caen en la misma barra base, cuenta el stop;
- en la barra en que se llena una orden límite solo cuenta el stop: el máximo (o el mínimo)
  pudo llegar antes del llenado, así que el objetivo, el parcial y el breakeven esperan;
- el stop out se mide con el peor precio de la barra (mínimo bid de los largos, máximo ask de
  los cortos) y liquida a ese precio;
- un stop o un objetivo saltado por un gap se ejecuta en la apertura, salvo en la barra de
  entrada, donde se usa el nivel;
- `como_tester` (solo para la paridad; ADR-0030) reproduce al Strategy Tester: el stop y el
  objetivo se llenan en su nivel aunque haya gap, y con el mercado cerrado no pasa nada;
- una salida en la apertura de la primera barra de un día del bróker no paga esa noche.
"""

import numpy as np
from numba import njit

# Motivos de salida.
TIEMPO, STOP, OBJETIVO, CONTRARIA, VIERNES, STOP_OUT, FIN_DATOS, PARCIAL, PROP, KILL = range(10)
MOTIVOS = (
    "tiempo",
    "stop",
    "objetivo",
    "senal_contraria",
    "viernes",
    "stop_out",
    "fin_datos",
    "parcial",
    "prop_firm",
    "kill_switch",
)
# Kill switch en escalones (guardian.kill_switch, plan de la fase 6, §3): el vector `ks` es
# [activo, umbral 1, acción 1, ..., umbral 4, acción 4], con el drawdown en % del máximo.
KS_NINGUNA, KS_MITAD, KS_SIN_NUEVAS, KS_CERRAR, KS_DETENER = range(5)
N_KS = 9
# Límites de prop firm (guardian.prop_firm, plan de la fase 6, §1): el vector `prop`.
P_ACTIVO, P_CAPITAL, P_DIARIA, P_DIARIA_BASE, P_TOTAL, P_TOTAL_TIPO, P_OBJETIVO = range(7)
P_DIAS_MIN = 7  # días operados (con alguna entrada) antes de dar el objetivo por cumplido
N_PROP = 8

# Eventos del registro.
RECHAZO_LOTE = 1
RECHAZO_MARGEN = 2
AJUSTE_STOP = 3
OCO_AMBIGUO = 4
EV_STOP_OUT = 5
CANCELADA = 6
SIN_NIVEL = 7
MAX_POS = 8
SIN_CASILLA = 9
GUARDIAN = 10
PAPEL_ENTRADA = 11  # Self-Healer en coma (ADR-0044): la entrada va en papel
PAPEL_CIERRE = 12  # y su cierre, con el bruto en papel
# Fase 22 (ADR-0070): un stop o un objetivo en un nivel del lado equivocado al llenar, y una
# entrada con el beneficio/riesgo por debajo del mínimo de guardian.rr_minimo.
NIVEL_LADO = 13
RR_MINIMO = 14
# Contadores (plan de la fase 14, §2): las últimas N_CONT filas de la tabla de eventos no son
# eventos. La fila `código` cuenta cada evento de ese código, quepa o no en la tabla; las dos
# últimas, los episodios de rechazo por lote y por margen (una señal que se reintenta barra tras
# barra es un solo episodio).
N_COD = 15
C_EPI_LOTE = N_COD
C_EPI_MARGEN = N_COD + 1
N_CONT = N_COD + 2
EVENTOS = {
    RECHAZO_LOTE: "rechazo_lote_minimo",
    RECHAZO_MARGEN: "rechazo_margen",
    AJUSTE_STOP: "stop_ajustado_al_nivel_minimo",
    OCO_AMBIGUO: "oco_ambiguo_descartado",
    EV_STOP_OUT: "stop_out",
    CANCELADA: "orden_cancelada",
    SIN_NIVEL: "orden_sin_nivel",
    MAX_POS: "maximo_de_posiciones",
    SIN_CASILLA: "sin_casilla_libre",
    GUARDIAN: "pausa_del_guardian",
    PAPEL_ENTRADA: "entrada_en_papel",
    PAPEL_CIERRE: "cierre_en_papel",
    NIVEL_LADO: "nivel_del_lado_equivocado",
    RR_MINIMO: "beneficio_riesgo_minimo",
}

# Columnas de la tabla de operaciones.
COLUMNAS_OPS = (
    "orden",
    "direccion",
    "lotes",
    "k_entrada",
    "k_salida",
    "precio_entrada",
    "precio_salida",
    "motivo",
    "bruto",
    "comision",
    "swap",
    "neto",
    "mae",
    "mfe",
    "noches",
    "r",
    "riesgo",
    "dist_stop",  # distancias iniciales (NaN sin stop, inf sin objetivo): las usa el azar
    "dist_objetivo",
)

# Índices de o_int y o_real (ver core/engine/compilar.py).
I_TIPO, I_DIR, I_MAX, I_CANCEL, I_EXP, I_OCO = 0, 1, 2, 3, 4, 5
I_S_MODO, I_T_MODO, I_TRAIL, I_BE, I_PARCIAL, I_TI_MODO, I_TI_N = 6, 7, 8, 9, 10, 11, 12
I_VIERNES, I_VI_MIN, I_CONTRARIA, I_R_MODO, I_COLOCACION = 13, 14, 15, 16, 17
# Guardian (plan de la fase 5, §2): pérdidas seguidas, sus barras de pausa y las del DD total.
I_G_PERD, I_G_PBARRAS, I_G_DDBARRAS = 18, 19, 20
I_K_VENTANA, I_K_MINIMO = 21, 22  # Kelly (ADR-0018): cierres que mira y mínimo para usarlo
# Self-Healer (ADR-0044): cierres que mira (0: sin él), mínimo, racha máxima y condiciones.
I_SH_VENTANA, I_SH_MINIMO, I_SH_RACHA, I_SH_NC = 23, 24, 25, 26
# Fase 23, parte B (ADR-0072): los minutos de los escalones 1 a 5 de salida.roi (0 = apagado)
# y si el trailing en % solo se mueve tras activarse.
I_ROI_M1 = 27  # ... I_ROI_M1 + 4
I_TR_SOLO = 32
N_INT = 33
R_BE_ACT, R_BE_MARGEN, R_PA_FRAC, R_PA_R, R_R_VAL = 0, 1, 2, 3, 4
R_G_DDD, R_G_DDT = 5, 6  # drawdown diario y total del balance, en %; 0: sin esa regla
R_REC_DD, R_REC_FACTOR = 7, 8  # modo recuperación: drawdown que lo activa y factor del riesgo
R_K_FRACCION, R_K_PISO = 9, 10  # Kelly: la fracción y el riesgo mínimo, en %
# Self-Healer: profit factor y acierto mínimos, y los factores del lote y del stop si se degrada.
R_SH_PF, R_SH_ACIERTO, R_SH_LOTE, R_SH_STOP = 11, 12, 13, 14
R_SH_COMA = 15  # profit factor por debajo del cual pasa a coma en papel; 0: sin coma
R_RR_MIN = 16  # guardian.rr_minimo (ADR-0070); 0: sin él
# Fase 23, parte B (ADR-0072): el beneficio de los escalones 0 a 5 de salida.roi, si es neto de la
# comisión, el trailing en % (distancia y activación) y el margen de la salida con beneficio.
R_ROI_P0 = 17  # ... R_ROI_P0 + 5
R_ROI_NETO = 23
R_TR_PCT, R_TR_ACT = 24, 25
R_CO_MARGEN = 26
N_REAL = 27
# Los cierres de cada orden que se guardan para el Kelly (la ventana máxima del nodo).
K_MAX = 500

INF = np.inf


@njit(cache=True)
def revisar_barra(
    d: float,
    sl: float,
    tp: float,
    k: int,
    en_entrada: bool,
    bo: np.ndarray,
    bh: np.ndarray,
    bl: np.ndarray,
    ao: np.ndarray,
    ah: np.ndarray,
    al: np.ndarray,
    slip: float,
    al_nivel: bool = False,
    alcista: bool = True,
) -> tuple[int, float]:
    """¿Sale la posición en la barra base k por stop u objetivo? Devuelve (motivo, precio),
    con motivo -1 si no sale. El stop es una orden a mercado y paga `slip`; el objetivo es una
    límite y no (ADR-0033). `al_nivel`: como el tester, sin precio de gap.
    Si la barra toca los dos, gana el stop (prudente). Como el tester (`al_nivel`), decide el
    recorrido de su modelo de 1 minuto OHLC: apertura, mínimo, máximo y cierre en una barra
    alcista (`alcista`, cierre por encima de la apertura); apertura, máximo, mínimo y cierre en
    las demás."""
    nivel = en_entrada or al_nivel
    if d > 0:
        lo_, hi_, op = bl[k], bh[k], bo[k]
        if al_nivel and not alcista and lo_ <= sl and hi_ >= tp:
            return OBJETIVO, tp  # el máximo llega antes que el mínimo
        if lo_ <= sl:
            return STOP, (op if (not nivel and op < sl) else sl) - slip
        if hi_ >= tp:
            return OBJETIVO, (op if (not nivel and op > tp) else tp)
    else:
        lo_, hi_, op = al[k], ah[k], ao[k]
        if al_nivel and alcista and hi_ >= sl and lo_ <= tp:
            return OBJETIVO, tp  # el mínimo llega antes que el máximo
        if hi_ >= sl:
            return STOP, (op if (not nivel and op > sl) else sl) + slip
        if lo_ <= tp:
            return OBJETIVO, (op if (not nivel and op < tp) else tp)
    return -1, 0.0


@njit(cache=True)
def noches_swap(
    k_ent: int,
    k_sal: int,
    en_apertura: bool,
    dia_num: np.ndarray,
    es_inicio: np.ndarray,
    dow_dia: np.ndarray,
    triple: int,
) -> tuple[int, float]:
    """Noches del bróker con la posición abierta (días con datos, como la nota 86) y su
    peso: el día del triple swap cuenta 3."""
    noches = dia_num[k_sal] - dia_num[k_ent]
    if en_apertura and es_inicio[k_sal] and noches > 0:
        noches -= 1
    peso = 0.0
    for dd in range(dia_num[k_ent], dia_num[k_ent] + noches):
        peso += 3.0 if dow_dia[dd] == triple else 1.0
    return noches, peso


@njit(cache=True)
def coste_operacion(
    d: float,
    p_ent: float,
    p_sal: float,
    lotes: float,
    peso_noches: float,
    contrato: float,
    punto: float,
    com_modo: int,
    comision: float,
    swap_modo: int,
    swap_l: float,
    swap_c: float,
    conv: float,
) -> tuple[float, float, float]:
    """(bruto, comisión, swap) en la divisa de beneficio. La comisión es un coste positivo;
    el swap lleva el signo de la ficha (negativo = coste). `conv` pasa la divisa de beneficio a la
    de la cuenta: la comisión por lote de la ficha está en la divisa de la cuenta (ADR-0064), así
    que se divide por `conv` y, al convertir el neto, queda exactamente `comision * lotes`."""
    bruto = d * (p_sal - p_ent) * contrato * lotes
    if com_modo == 1:
        com = comision * lotes / conv
    elif com_modo == 2:
        com = comision / 100.0 * p_ent * contrato * lotes
    else:
        com = 0.0
    sw_v = swap_l if d > 0 else swap_c
    if swap_modo == 0:
        swap = sw_v * punto * contrato * lotes * peso_noches
    elif swap_modo == 1:
        swap = sw_v * lotes * peso_noches
    else:
        swap = sw_v / 100.0 / 360.0 * p_ent * contrato * lotes * peso_noches
    return bruto, com, swap


@njit(cache=True)
def fraccion_comision(
    com_modo: int, comision: float, p_ent: float, contrato: float, conv: float
) -> float:
    """La comisión de ida y vuelta como fracción del nominal de entrada (ADR-0072)."""
    if com_modo == 1:
        nominal = p_ent * contrato * conv
        return comision / nominal if nominal > 0 else 0.0
    if com_modo == 2:
        return comision / 100.0
    return 0.0


@njit(cache=True)
def objetivo_roi(
    o: int,
    o_int: np.ndarray,
    o_real: np.ndarray,
    minutos: float,
    ent: float,
    d: float,
    fcom: float,
) -> float:
    """El precio del escalón vigente de salida.roi tras `minutos` desde la entrada (ADR-0072):
    el de mayor minutos <= `minutos`. Con neto, el que deja ese beneficio neto de la comisión de
    ida y vuelta `fcom`. Con -1, un precio que sale a cualquier precio."""
    pct = o_real[o, R_ROI_P0]
    for i in range(1, 6):
        mm = o_int[o, I_ROI_M1 + i - 1]
        if mm > 0 and minutos >= mm:
            pct = o_real[o, R_ROI_P0 + i]
    f = fcom / 2.0 if o_real[o, R_ROI_NETO] > 0 else 0.0
    if d > 0:
        return float(ent * (1.0 + pct) * (1.0 + f) / (1.0 - f))
    return float(ent * (1.0 - pct) * (1.0 - f) / (1.0 + f))


@njit(cache=True)
def nuevo_trailing_pct(
    o: int,
    o_int: np.ndarray,
    o_real: np.ndarray,
    d: float,
    ent: float,
    cierre: float,
    activo: bool,
    dfrac: float,
) -> tuple[float, bool]:
    """El stop del trailing en % con el cierre de una barra de la estrategia (ADR-0072): tras
    activarse, a pct del cierre; antes, sin solo_tras_activar, a la distancia del stop inicial.
    Devuelve (nivel, o NaN si no se mueve; activo)."""
    ganancia = d * (cierre - ent) / ent
    if not activo and ganancia > 0.0 and ganancia >= o_real[o, R_TR_ACT]:
        activo = True
    if activo:
        return cierre * (1.0 - d * o_real[o, R_TR_PCT]), True
    if o_int[o, I_TR_SOLO] == 0 and np.isfinite(dfrac):
        return cierre * (1.0 - d * dfrac), False
    return np.nan, False


@njit(cache=True)
def simular_lote(
    k_ent: np.ndarray,
    d: np.ndarray,
    sl: np.ndarray,
    tp: np.ndarray,
    k_tiempo: np.ndarray,
    bo: np.ndarray,
    bh: np.ndarray,
    bl: np.ndarray,
    bc: np.ndarray,
    ao: np.ndarray,
    ah: np.ndarray,
    al: np.ndarray,
    ac: np.ndarray,
    slip: np.ndarray,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Entradas arbitrarias e independientes con la maquinaria de salida del motor
    (ADR-0005). Devuelve (precio de salida, índice base, motivo)."""
    m = k_ent.shape[0]
    n = bo.shape[0]
    xp = np.empty(m)
    xi = np.empty(m, np.int64)
    mot = np.empty(m, np.int64)
    for t in range(m):
        hecho = False
        for k in range(k_ent[t], n):
            if k >= k_tiempo[t] and k > k_ent[t]:
                xp[t] = bo[k] - slip[k] if d[t] > 0 else ao[k] + slip[k]
                xi[t] = k
                mot[t] = TIEMPO
                hecho = True
                break
            motivo, precio = revisar_barra(
                d[t], sl[t], tp[t], k, k == k_ent[t], bo, bh, bl, ao, ah, al, slip[k]
            )
            if motivo >= 0:
                xp[t] = precio
                xi[t] = k
                mot[t] = motivo
                hecho = True
                break
        if not hecho:
            xp[t] = bc[n - 1] - slip[n - 1] if d[t] > 0 else ac[n - 1] + slip[n - 1]
            xi[t] = n - 1
            mot[t] = FIN_DATOS
    return xp, xi, mot


@njit(cache=True)
def simular_lote_salidas(
    k_ent: np.ndarray,
    d: np.ndarray,
    pe: np.ndarray,
    sl: np.ndarray,
    tp: np.ndarray,
    k_tiempo: np.ndarray,
    orden: np.ndarray,
    fcom: np.ndarray,
    bo: np.ndarray,
    bh: np.ndarray,
    bl: np.ndarray,
    bc: np.ndarray,
    ao: np.ndarray,
    ah: np.ndarray,
    al: np.ndarray,
    ac: np.ndarray,
    slip: np.ndarray,
    o_int: np.ndarray,
    o_real: np.ndarray,
    t_min: np.ndarray,
    accion: np.ndarray,
    sc: np.ndarray,
    sac: np.ndarray,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Como `simular_lote`, con el ROI escalonado y el trailing en % de cada orden (ADR-0072),
    en el mismo orden que el motor: salida por tiempo en la apertura, luego el trailing y el
    escalón del ROI al empezar cada barra de la estrategia, luego el stop y el objetivo dentro de
    la barra. La salida por señal y «mantener» dependen de las señales: no se simulan."""
    m = k_ent.shape[0]
    n = bo.shape[0]
    xp = np.empty(m)
    xi = np.empty(m, np.int64)
    mot = np.empty(m, np.int64)
    for t in range(m):
        o = orden[t]
        dd = d[t]
        ent = pe[t]
        sl_t = sl[t]
        tp_t = tp[t]
        roi = o_int[o, I_T_MODO] == 4
        trail = o_int[o, I_TRAIL] == 2
        if roi:
            tp_t = objetivo_roi(o, o_int, o_real, 0.0, ent, dd, fcom[t])
        dfrac = dd * (ent - sl_t) / ent if np.isfinite(sl_t) else np.nan
        activo = False
        hecho = False
        for k in range(k_ent[t], n):
            if k >= k_tiempo[t] and k > k_ent[t]:
                xp[t] = bo[k] - slip[k] if dd > 0 else ao[k] + slip[k]
                xi[t] = k
                mot[t] = TIEMPO
                hecho = True
                break
            if k > k_ent[t] and accion[k] >= 0:
                j = accion[k]
                cierre = sc[j] if dd > 0 else sac[j]
                if trail:
                    nivel, activo = nuevo_trailing_pct(
                        o, o_int, o_real, dd, ent, cierre, activo, dfrac
                    )
                    if np.isfinite(nivel):
                        sl_t = max(sl_t, nivel) if dd > 0 else min(sl_t, nivel)
                if roi:
                    tp_t = objetivo_roi(o, o_int, o_real, t_min[k] - t_min[k_ent[t]], ent, dd,
                                        fcom[t])  # fmt: skip
            motivo, precio = revisar_barra(
                dd, sl_t, tp_t, k, k == k_ent[t], bo, bh, bl, ao, ah, al, slip[k]
            )
            if motivo >= 0:
                xp[t] = precio
                xi[t] = k
                mot[t] = motivo
                hecho = True
                break
        if not hecho:
            xp[t] = bc[n - 1] - slip[n - 1] if dd > 0 else ac[n - 1] + slip[n - 1]
            xi[t] = n - 1
            mot[t] = FIN_DATOS
    return xp, xi, mot


@njit(cache=True)
def _evento(ev: np.ndarray, n_ev: int, k: int, codigo: int, orden: int, valor: float) -> int:
    cap = ev.shape[0] - N_CONT
    ev[cap + codigo, 3] += 1.0  # el contador no se corta aunque la tabla se llene
    if n_ev < cap:
        ev[n_ev, 0] = k
        ev[n_ev, 1] = codigo
        ev[n_ev, 2] = orden
        ev[n_ev, 3] = valor
        return n_ev + 1
    return n_ev


@njit(cache=True)
def _anotar(
    ops: np.ndarray,
    n_ops: int,
    orden: int,
    d: float,
    lotes: float,
    k_ent: int,
    k_sal: int,
    p_ent: float,
    p_sal: float,
    motivo: int,
    bruto: float,
    com: float,
    sw: float,
    neto: float,
    mae: float,
    mfe: float,
    noches: int,
    riesgo: float,
    dist_stop: float,
    dist_obj: float,
) -> int:
    r = ops[n_ops]
    r[0] = orden
    r[1] = d
    r[2] = lotes
    r[3] = k_ent
    r[4] = k_sal
    r[5] = p_ent
    r[6] = p_sal
    r[7] = motivo
    r[8] = bruto
    r[9] = com
    r[10] = sw
    r[11] = neto
    r[12] = mae
    r[13] = mfe
    r[14] = noches
    r[15] = neto / riesgo if riesgo > 0 else np.nan
    r[16] = riesgo
    r[17] = dist_stop
    r[18] = dist_obj
    return n_ops + 1


@njit(cache=True)
def anotar_cierre(
    o: int,
    neto: float,
    mascara: int,
    k_hist: np.ndarray,
    k_mascara: np.ndarray,
    o_int: np.ndarray,
    o_real: np.ndarray,
    g_coma: np.ndarray,
) -> None:
    """Un cierre completo de la orden, real o en papel, al anillo del Kelly y del Self-Healer; y
    la coma (ADR-0044): entra con el profit factor de la ventana por debajo de «pf_coma» y sale
    cuando vuelve a «pf_min» o más. Las sumas, del más reciente al más antiguo, como el EA."""
    k_mascara[o, int(k_hist[o, 0]) % K_MAX] = mascara
    k_hist[o, 1 + int(k_hist[o, 0]) % K_MAX] = neto
    k_hist[o, 0] += 1.0
    pf_coma = o_real[o, R_SH_COMA]
    ventana = o_int[o, I_SH_VENTANA]
    if ventana == 0 or pf_coma <= 0.0:
        return
    total = int(k_hist[o, 0])
    n = min(total, int(ventana), K_MAX)
    if n < o_int[o, I_SH_MINIMO]:
        return
    sg = 0.0
    sp = 0.0
    for i in range(total - 1, total - n - 1, -1):
        v = k_hist[o, 1 + i % K_MAX]
        if v > 0.0:
            sg += v
        elif v < 0.0:
            sp -= v
    if not g_coma[o]:
        if sp > 0.0 and sg < pf_coma * sp:
            g_coma[o] = True
    elif sp == 0.0 or sg >= o_real[o, R_SH_PF] * sp:
        g_coma[o] = False


@njit(cache=True)
def _guardian(
    o: int,
    neto: float,
    motivo: int,
    j: int,
    dia: int,
    balance: float,
    g_estado: np.ndarray,
    o_int: np.ndarray,
    o_real: np.ndarray,
    g_racha: np.ndarray,
    g_pausa_j: np.ndarray,
    g_pausa_dia: np.ndarray,
    k_hist: np.ndarray,
    mascara: int,
    k_mascara: np.ndarray,
    g_coma: np.ndarray,
    acumulado: float,
) -> None:
    """Tras cada cierre: la racha de pérdidas de su orden y el drawdown del balance, que pausa las
    entradas nuevas (plan de la fase 5, §2). Un cierre parcial no cuenta en la racha.
    g_estado = [pico del balance, balance al empezar el día].
    k_hist[o] = [cierres contados, netos de los últimos K_MAX en anillo]: el Kelly y el
    Self-Healer, que guarda en k_mascara las condiciones activas al entrar de cada cierre."""
    if motivo != PARCIAL:
        # El Kelly y el Self-Healer miran el neto de toda la posición, con sus parciales
        # (`acumulado`); la racha, como antes, el del último cierre.
        anotar_cierre(o, neto + acumulado, mascara, k_hist, k_mascara, o_int, o_real, g_coma)
        g_racha[o] = g_racha[o] + 1 if neto < 0 else 0
        n = o_int[o, I_G_PERD]
        if n > 0 and g_racha[o] >= n:
            g_pausa_j[o] = max(g_pausa_j[o], j + o_int[o, I_G_PBARRAS])
            g_racha[o] = 0
    if balance > g_estado[0]:
        g_estado[0] = balance
    for oo in range(o_int.shape[0]):
        ddd = o_real[oo, R_G_DDD]
        if ddd > 0.0 and g_estado[1] > 0.0 and g_estado[1] - balance >= g_estado[1] * ddd / 100.0:
            g_pausa_dia[oo] = dia
        ddt = o_real[oo, R_G_DDT]
        if ddt > 0.0 and g_estado[0] > 0.0 and g_estado[0] - balance >= g_estado[0] * ddt / 100.0:
            g_pausa_j[oo] = max(g_pausa_j[oo], j + o_int[oo, I_G_DDBARRAS])


@njit(cache=True)
def kelly_pct(
    o: int, k_hist: np.ndarray, o_int: np.ndarray, o_real: np.ndarray, tope: float
) -> float:
    """El riesgo en % del Kelly fraccional (ADR-0018) con los últimos cierres de la orden, del más
    antiguo al más reciente. Con menos de «minimo» cierres, el riesgo inicial. Kelly:
    f = W − (1 − W) / B, con W el acierto y B la ganancia media entre la pérdida media; el riesgo
    es «fraccion» · f, entre el piso y el tope. Sin pérdidas, el tope; sin ganancias, el piso."""
    total = int(k_hist[o, 0])
    n = min(total, int(o_int[o, I_K_VENTANA]), K_MAX)
    if n < o_int[o, I_K_MINIMO]:
        return min(float(o_real[o, R_R_VAL]), tope)
    ganan = 0
    pierden = 0
    sg = 0.0
    sp = 0.0
    for i in range(total - n, total):
        v = k_hist[o, 1 + i % K_MAX]
        if v > 0.0:
            ganan += 1
            sg += v
        elif v < 0.0:
            pierden += 1
            sp -= v
    piso = float(o_real[o, R_K_PISO])
    if pierden == 0:
        return tope
    if ganan == 0:
        return min(piso, tope)
    w = ganan / n
    b = (sg / ganan) / (sp / pierden)
    f = float(o_real[o, R_K_FRACCION]) * (w - (1.0 - w) / b) * 100.0
    return min(max(f, piso), tope)


@njit(cache=True)
def kill_switch(eq: float, ks: np.ndarray, estado: np.ndarray) -> bool:
    """Al abrir cada barra de la estrategia, con la equity de ese momento. estado = [máximo,
    detenida, escalón anterior, factor del riesgo, bloquea]. El escalón es el más alto cuyo
    umbral alcanza el drawdown; valen sus acciones y las de los de debajo. Cerrar todo actúa al
    entrar en su escalón; detener deja la estrategia parada hasta reactivarla a mano. Devuelve si
    hay que cerrar todo ahora."""
    estado[0] = max(estado[0], eq)
    if estado[1] > 0:
        estado[4] = 1.0
        return False
    dd = (estado[0] - eq) / estado[0] * 100.0 if estado[0] > 0 else 0.0
    nivel = 0
    for i in range(4):
        u = ks[1 + 2 * i]
        if u > 0 and dd >= u:
            nivel = i + 1
    factor = 1.0
    bloquea = False
    cierra = False
    for i in range(nivel):
        if ks[1 + 2 * i] <= 0:  # un escalón sin umbral no existe (revisión del cierre)
            continue
        a = int(ks[2 + 2 * i])
        if a == KS_MITAD:
            factor = 0.5
        elif a == KS_SIN_NUEVAS:
            bloquea = True
        elif a == KS_CERRAR:
            bloquea = True
            if i + 1 > estado[2]:
                cierra = True
        elif a == KS_DETENER:
            estado[1] = 1.0
            bloquea = True
            cierra = True
    estado[2] = nivel
    estado[3] = factor
    estado[4] = 1.0 if bloquea else 0.0
    return cierra


@njit(cache=True)
def limites_prop(
    eq: float, ini_dia: float, dia: int, inicio_dia: bool, prop: np.ndarray, estado: np.ndarray
) -> bool:
    """Al abrir cada barra de la estrategia, con la equity de ese momento: si salta un límite de
    la prop firm, se cierra todo. estado = [máximo, detenida, objetivo cumplido, día bloqueado,
    último día visto, días operados, último día operado]. El objetivo solo cuenta con los días
    operados mínimos.
    Pérdida diaria: frente al balance del inicio del día, en % del capital inicial o de ese
    balance. Total: fija, o con trailing (sobre la equity de cada apertura o sobre el balance de
    cada inicio de día) que se queda en el capital inicial."""
    cap = prop[P_CAPITAL]
    tipo = int(prop[P_TOTAL_TIPO])
    if tipo == 1:
        estado[0] = max(estado[0], eq)
    elif tipo == 2 and inicio_dia:
        estado[0] = max(estado[0], ini_dia)
    if estado[1] > 0 or estado[2] > 0:
        return False
    cierra = False
    total = prop[P_TOTAL] / 100.0
    if total > 0:
        suelo = cap * (1.0 - total) if tipo == 0 else min(estado[0] - cap * total, cap)
        if eq <= suelo:
            estado[1] = 1.0
            cierra = True
    diaria = prop[P_DIARIA] / 100.0
    if diaria > 0 and int(estado[3]) != dia:
        ref = cap if prop[P_DIARIA_BASE] == 0 else ini_dia
        if ini_dia - eq >= ref * diaria:
            estado[3] = dia
            cierra = True
    objetivo = prop[P_OBJETIVO] / 100.0
    if objetivo > 0 and eq >= cap * (1.0 + objetivo) and estado[5] >= prop[P_DIAS_MIN]:
        estado[2] = 1.0
        cierra = True
    return cierra


@njit(cache=True)
def sanador(
    o: int, k_hist: np.ndarray, k_mascara: np.ndarray, o_int: np.ndarray, o_real: np.ndarray
) -> tuple[bool, int]:
    """El Self-Healer (ADR-0044) con los últimos cierres de la orden, del más reciente al más
    antiguo: si la orden está degradada y la condición desactivada (-1: ninguna).
    Degradada, con al menos «minimo» cierres: profit factor por debajo del mínimo, acierto por
    debajo del mínimo o racha de pérdidas de «racha_max». Se desactiva la condición cuyos
    cierres suman la pérdida mayor, si pierde."""
    ventana = o_int[o, I_SH_VENTANA]
    total = int(k_hist[o, 0])
    n = min(total, int(ventana), K_MAX)
    if ventana == 0 or n < o_int[o, I_SH_MINIMO]:
        return False, -1
    ganan = 0
    racha = 0
    en_racha = True
    sg = 0.0
    sp = 0.0
    por_condicion = np.zeros(3)
    for i in range(total - 1, total - n - 1, -1):
        v = k_hist[o, 1 + i % K_MAX]
        if v > 0.0:
            ganan += 1
            sg += v
        elif v < 0.0:
            sp -= v
        if en_racha and v < 0.0:
            racha += 1
        else:
            en_racha = False
        m = k_mascara[o, i % K_MAX]
        for c in range(3):
            if (m >> c) & 1:
                por_condicion[c] += v
    degradada = sp > 0.0 and sg < o_real[o, R_SH_PF] * sp
    degradada = degradada or ganan * 100.0 < o_real[o, R_SH_ACIERTO] * n
    degradada = degradada or (o_int[o, I_SH_RACHA] > 0 and racha >= o_int[o, I_SH_RACHA])
    if not degradada:
        return False, -1
    peor = -1
    for c in range(o_int[o, I_SH_NC]):
        if por_condicion[c] < 0.0 and (peor < 0 or por_condicion[c] < por_condicion[peor]):
            peor = c
    return True, peor


@njit(cache=True)
def simular(
    bo: np.ndarray,
    bh: np.ndarray,
    bl: np.ndarray,
    bc: np.ndarray,
    ao: np.ndarray,
    ah: np.ndarray,
    al: np.ndarray,
    ac: np.ndarray,
    dia_num: np.ndarray,
    es_inicio: np.ndarray,
    sig_dia: np.ndarray,
    dow_dia: np.ndarray,
    dia_semana: np.ndarray,
    minuto_broker: np.ndarray,
    conv: np.ndarray,
    slip: np.ndarray,
    accion: np.ndarray,
    jbar: np.ndarray,
    i0: np.ndarray,
    sc: np.ndarray,
    sac: np.ndarray,
    o_int: np.ndarray,
    o_real: np.ndarray,
    senal: np.ndarray,
    nivel_l: np.ndarray,
    nivel_c: np.ndarray,
    s_val: np.ndarray,
    t_val: np.ndarray,
    tr_dist: np.ndarray,
    co_senal: np.ndarray,
    g_bloqueo: np.ndarray,
    r_tope: np.ndarray,
    sh_cond: np.ndarray,
    prop: np.ndarray,
    ks: np.ndarray,
    cuenta: np.ndarray,
    abierto: np.ndarray,
    t_min: np.ndarray,
    mantener: np.ndarray,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, int, int]:
    """Motor completo sobre la serie base. Devuelve (operaciones, eventos, equity por barra
    base, número de operaciones, número de eventos).

    cuenta = [capital, apalancamiento, stop_out_pct, contrato, punto, lote_min, lote_max,
              lote_paso, stops_min_pts, com_modo, comision, swap_modo, swap_l, swap_c, triple,
              al_nivel]
    abierto: por barra base, si se puede operar (todo cierto salvo en la paridad).
    """
    n = bo.shape[0]
    n_ord = o_int.shape[0]
    nj = sc.shape[0]
    capital = cuenta[0]
    apal = cuenta[1]
    stop_out = cuenta[2]
    contrato = cuenta[3]
    punto = cuenta[4]
    lote_min = cuenta[5]
    lote_max = cuenta[6]
    lote_paso = cuenta[7]
    stops_min = cuenta[8] * punto
    com_modo = int(cuenta[9])
    comision = cuenta[10]
    swap_modo = int(cuenta[11])
    swap_l = cuenta[12]
    swap_c = cuenta[13]
    triple = int(cuenta[14])
    al_nivel = cuenta[15] != 0.0

    cap_p = 256
    p_act = np.zeros(cap_p, np.bool_)
    p_ord = np.zeros(cap_p, np.int64)
    p_d = np.zeros(cap_p)
    p_lot = np.zeros(cap_p)
    p_ent = np.zeros(cap_p)
    p_kent = np.zeros(cap_p, np.int64)
    p_sl = np.zeros(cap_p)
    p_tp = np.zeros(cap_p)
    p_r = np.zeros(cap_p)
    p_riesgo = np.zeros(cap_p)
    p_be = np.zeros(cap_p, np.bool_)
    p_pa = np.zeros(cap_p, np.bool_)
    p_ktiempo = np.zeros(cap_p, np.int64)
    p_mae = np.zeros(cap_p)
    p_mfe = np.zeros(cap_p)
    p_margen = np.zeros(cap_p)
    p_lim = np.zeros(cap_p, np.bool_)  # entró con una orden límite
    p_cerrar = np.zeros(cap_p, np.bool_)  # señal contraria con el mercado cerrado: sale al abrir
    p_tract = np.zeros(cap_p, np.bool_)  # trailing en % activado (ADR-0072)
    p_dfrac = np.zeros(cap_p)  # distancia del stop inicial en fracción de la entrada (ADR-0072)
    p_fcom = np.zeros(cap_p)  # comisión de ida y vuelta en fracción de la entrada (ADR-0072)

    cap_q = 256
    q_act = np.zeros(cap_q, np.bool_)
    q_ord = np.zeros(cap_q, np.int64)
    q_d = np.zeros(cap_q)
    q_niv = np.zeros(cap_q)
    q_j = np.zeros(cap_q, np.int64)
    q_dia = np.zeros(cap_q, np.int64)
    q_par = np.full(cap_q, -1, np.int64)
    q_k = np.zeros(cap_q, np.int64)  # la barra base en que se colocó
    # Los bucles solo recorren hasta la última casilla usada (rendimiento, §7).
    p_hi = 0
    q_hi = 0

    cap_t = 16
    for o in range(n_ord):
        for j in range(nj):
            if senal[o, j]:
                cap_t += 2
    ops = np.zeros((cap_t, 19))
    n_ops = 0
    ev = np.zeros((2 * n + 16 + N_CONT, 4))
    n_ev = 0
    cont0 = 2 * n + 16  # la primera fila de los contadores
    # La barra de la señal del último rechazo de cada orden, por lote [0] y por margen [1].
    rech_j = np.full((2, n_ord), -2, np.int64)
    equity = np.zeros(n)
    balance = capital
    margen_usado = 0.0
    nuevas_o = np.empty(n_ord + cap_q, np.int64)
    nuevas_d = np.empty(n_ord + cap_q)
    nuevas_px = np.empty(n_ord + cap_q)
    nuevas_j = np.empty(n_ord + cap_q, np.int64)
    nuevas_lim = np.zeros(n_ord + cap_q, np.bool_)
    g_racha = np.zeros(n_ord, np.int64)
    g_pausa_j = np.full(n_ord, -1, np.int64)  # sin entradas nuevas mientras la barra < esto
    g_pausa_dia = np.full(n_ord, -1, np.int64)  # sin entradas nuevas en este día del bróker
    g_estado = np.array([capital, capital])
    k_hist = np.zeros((n_ord, K_MAX + 1))
    k_mascara = np.zeros((n_ord, K_MAX), np.int64)
    p_mascara = np.zeros(cap_p, np.int64)  # las condiciones del Self-Healer activas al entrar
    p_papel = np.zeros(cap_p, np.bool_)  # en papel: no mueve el balance ni ocupa margen
    p_acum = np.zeros(cap_p)  # el neto de los cierres parciales de la posición
    # [máximo, detenida, objetivo, día bloqueado, último día visto, días operados, último operado]
    prop_estado = np.array([prop[P_CAPITAL], 0.0, 0.0, -1.0, -1.0, 0.0, -1.0])
    ks_estado = np.array([capital, 0.0, 0.0, 1.0, 0.0])
    g_coma = np.zeros(n_ord, np.bool_)
    j_ult = 0

    for k in range(n):
        j_acc = accion[k]
        if jbar[k] >= 0:
            j_ult = jbar[k]
        if k == 0 or es_inicio[k]:
            g_estado[1] = balance  # el balance al empezar el día del bróker

        # 0. Cancelar las órdenes pendientes que caducan.
        for q in range(q_hi):
            if not q_act[q]:
                continue
            o = q_ord[q]
            canc = o_int[o, I_CANCEL]
            caduca = canc == 0 and dia_num[k] != q_dia[q]
            caduca = caduca or (canc == 2 and jbar[k] - (q_j[q] + 1) >= o_int[o, I_EXP])
            if caduca:
                q_act[q] = False
                n_ev = _evento(ev, n_ev, k, CANCELADA, o, q_niv[q])

        # 0b. Límites de prop firm y kill switch, con la equity al abrir cada barra base (lo que
        # ve el EA en el primer tick de cada minuto): si salta uno, se cierra todo ahora. En D1
        # o H4, mirarlo solo al abrir la barra de la estrategia no protegería nada.
        prop_cierra = False
        ks_cierra = False
        if (prop[P_ACTIVO] > 0 or ks[0] > 0) and abierto[k]:
            # La equity como la de MT5: lo flotante más el swap acumulado y menos la comisión de
            # entrada, que el bróker ya cobró (la mitad de la de ida y vuelta).
            eq_abre = balance
            sin_noche_p = not al_nivel or minuto_broker[k] == 0
            for p in range(p_hi):
                if p_act[p] and not p_papel[p]:
                    marca = bo[k] if p_d[p] > 0 else ao[k]
                    _, peso_p = noches_swap(
                        p_kent[p], k, sin_noche_p, dia_num, es_inicio, dow_dia, triple
                    )
                    bruto_p, com_p, sw_p = coste_operacion(
                        p_d[p], p_ent[p], marca, p_lot[p], peso_p, contrato, punto, com_modo,
                        comision, swap_modo, swap_l, swap_c, conv[k],
                    )  # fmt: skip
                    eq_abre += (bruto_p + sw_p - 0.5 * com_p) * conv[k]
            if prop[P_ACTIVO] > 0:
                # El primer vistazo de cada día (lo que el EA ve en su primer minuto del día).
                primera = int(prop_estado[4]) != dia_num[k]
                prop_estado[4] = dia_num[k]
                prop_cierra = limites_prop(
                    eq_abre, g_estado[1], dia_num[k], primera, prop, prop_estado
                )
            if ks[0] > 0:
                ks_cierra = kill_switch(eq_abre, ks, ks_estado)
            if prop_cierra or ks_cierra:
                for q in range(q_hi):
                    if q_act[q]:
                        q_act[q] = False
                        n_ev = _evento(ev, n_ev, k, CANCELADA, q_ord[q], q_niv[q])

        # 1. Salidas en la apertura: tiempo, viernes y señal contraria.
        for p in range(p_hi):
            if not p_act[p] or p_kent[p] >= k:
                continue
            o = p_ord[p]
            if o_int[o, I_CONTRARIA] == 1 and j_acc >= 0 and co_senal[o, j_acc]:
                p_cerrar[p] = True
            elif o_int[o, I_CONTRARIA] == 2 and j_acc >= 0 and co_senal[o, j_acc]:
                # Solo con beneficio neto al cierre de la barra de la señal (ADR-0072).
                cierre = sc[j_acc] if p_d[p] > 0 else sac[j_acc]
                ganancia = p_d[p] * (cierre - p_ent[p]) / p_ent[p] - p_fcom[p]
                if ganancia > o_real[o, R_CO_MARGEN]:
                    p_cerrar[p] = True
            if not abierto[k]:
                continue
            motivo = -1
            px = bo[k] - slip[k] if p_d[p] > 0 else ao[k] + slip[k]
            # En el tester, el stop saltado en la apertura sale antes de que el EA decida.
            if al_nivel:
                motivo, nivel_gap = revisar_barra(
                    p_d[p], p_sl[p], p_tp[p], k, False, bo, bo, bo, ao, ao, ao, slip[k], True
                )
                if motivo >= 0:
                    px = nivel_gap
            if motivo >= 0:
                pass
            elif prop_cierra and not p_papel[p]:
                motivo = PROP
            elif ks_cierra and not p_papel[p]:
                motivo = KILL
            elif k >= p_ktiempo[p]:
                motivo = TIEMPO
            elif (
                o_int[o, I_VIERNES] == 1
                and dia_semana[k] == 4
                and (minuto_broker[k] >= o_int[o, I_VI_MIN])
            ):
                motivo = VIERNES
            elif p_cerrar[p]:
                motivo = CONTRARIA
            if motivo < 0:
                continue
            # En el tester paga la noche quien sale después de medianoche, aunque sea la primera
            # barra del día porque antes el mercado estaba cerrado.
            sin_noche = not al_nivel or minuto_broker[k] == 0
            noches, peso = noches_swap(p_kent[p], k, sin_noche, dia_num, es_inicio, dow_dia, triple)
            bruto, com, sw = coste_operacion(
                p_d[p],
                p_ent[p],
                px,
                p_lot[p],
                peso,
                contrato,
                punto,
                com_modo,
                comision,
                swap_modo,
                swap_l,
                swap_c,
                conv[k],
            )
            if p_papel[p]:
                bruto_papel = bruto * conv[k]
                anotar_cierre(
                    o, bruto_papel, p_mascara[p], k_hist, k_mascara, o_int, o_real, g_coma
                )
                n_ev = _evento(ev, n_ev, k, PAPEL_CIERRE, o, bruto_papel)
                p_act[p] = False
                continue
            neto = (bruto - com + sw) * conv[k]
            balance += neto
            margen_usado -= p_margen[p]
            n_ops = _anotar(
                ops,
                n_ops,
                o,
                p_d[p],
                p_lot[p],
                p_kent[p],
                k,
                p_ent[p],
                px,
                motivo,
                bruto,
                com,
                sw,
                neto,
                p_mae[p],
                p_mfe[p],
                noches,
                p_riesgo[p],
                p_r[p],
                abs(p_tp[p] - p_ent[p]),
            )
            _guardian(
                o,
                neto,
                motivo,
                j_ult,
                dia_num[k],
                balance,
                g_estado,
                o_int,
                o_real,
                g_racha,
                g_pausa_j,
                g_pausa_dia,
                k_hist,
                p_mascara[p],
                k_mascara,
                g_coma,
                p_acum[p],
            )
            p_act[p] = False

        # 2. Trailing con el cierre de la barra de la estrategia que acaba de terminar.
        if j_acc >= 0 and abierto[k]:
            for p in range(p_hi):
                if p_act[p] and p_kent[p] < k and o_int[p_ord[p], I_TRAIL] == 1:
                    dist = tr_dist[p_ord[p], j_acc]
                    if np.isfinite(dist):
                        if p_d[p] > 0:
                            p_sl[p] = max(p_sl[p], sc[j_acc] - dist)
                        else:
                            p_sl[p] = min(p_sl[p], sac[j_acc] + dist)
                elif p_act[p] and p_kent[p] < k and o_int[p_ord[p], I_TRAIL] == 2:
                    cierre = sc[j_acc] if p_d[p] > 0 else sac[j_acc]
                    nivel, act = nuevo_trailing_pct(
                        p_ord[p], o_int, o_real, p_d[p], p_ent[p], cierre, p_tract[p], p_dfrac[p]
                    )
                    p_tract[p] = act
                    if np.isfinite(nivel):
                        p_sl[p] = max(p_sl[p], nivel) if p_d[p] > 0 else min(p_sl[p], nivel)
                if p_act[p] and p_kent[p] < k and o_int[p_ord[p], I_T_MODO] == 4:
                    # El escalón del ROI en la apertura de esta barra de la estrategia (ADR-0072).
                    if mantener[p_ord[p], j_acc]:
                        p_tp[p] = INF * p_d[p]
                    else:
                        p_tp[p] = objetivo_roi(
                            p_ord[p],
                            o_int,
                            o_real,
                            t_min[k] - t_min[p_kent[p]],
                            p_ent[p],
                            p_d[p],
                            p_fcom[p],
                        )

        # 3. Señales nuevas: entradas a mercado y órdenes pendientes. Una orden se decide al
        # cierre de su barra (colocación "senal") o en la apertura de la primera barra de cada
        # día con la última barra cerrada (colocación "inicio_dia", como un EA que actúa en el
        # primer tick del día). Ninguna de las dos usa datos posteriores a esa barra.
        n_nuevas = 0
        inicio_dia = k > 0 and es_inicio[k] and jbar[k - 1] >= 0 and jbar[k - 1] != jbar[k]
        for o in range(n_ord):
            if not abierto[k]:
                break
            if o_int[o, I_COLOCACION] == 1:
                if not inicio_dia:
                    continue
                jj = jbar[k - 1]
            elif j_acc >= 0:
                jj = j_acc
            else:
                continue
            if not senal[o, jj]:
                continue
            if jj < g_pausa_j[o] or dia_num[k] == g_pausa_dia[o] or g_bloqueo[o, jj]:
                n_ev = _evento(ev, n_ev, k, GUARDIAN, o, 0.0)
                continue
            if prop[P_ACTIVO] > 0 and (
                prop_estado[1] > 0 or prop_estado[2] > 0 or int(prop_estado[3]) == dia_num[k]
            ):
                n_ev = _evento(ev, n_ev, k, GUARDIAN, o, 10.0)  # 10: la prop firm
                continue
            if ks[0] > 0 and ks_estado[4] > 0:
                n_ev = _evento(ev, n_ev, k, GUARDIAN, o, 11.0)  # 11: el kill switch
                continue
            if o_int[o, I_SH_VENTANA] > 0:
                _, desactivada = sanador(o, k_hist, k_mascara, o_int, o_real)
                if desactivada >= 0 and (sh_cond[o, jj] >> desactivada) & 1:
                    n_ev = _evento(ev, n_ev, k, GUARDIAN, o, 1.0 + desactivada)
                    continue
            ocup = 0
            for p in range(p_hi):
                if p_act[p] and p_ord[p] == o:
                    ocup += 1
            for q in range(q_hi):
                if q_act[q] and q_ord[q] == o and (q_par[q] < 0 or q_par[q] > q):
                    ocup += 1
            if ocup >= o_int[o, I_MAX]:
                n_ev = _evento(ev, n_ev, k, MAX_POS, o, 0.0)
                continue
            direc = o_int[o, I_DIR]
            if o_int[o, I_TIPO] == 0:
                dd = 1.0 if direc == 1 else -1.0
                nuevas_o[n_nuevas] = o
                nuevas_d[n_nuevas] = dd
                nuevas_px[n_nuevas] = (ao[k] + slip[k]) if dd > 0 else (bo[k] - slip[k])
                nuevas_j[n_nuevas] = jj
                nuevas_lim[n_nuevas] = False
                n_nuevas += 1
                continue
            colocadas = np.full(2, -1, np.int64)
            nc = 0
            for lado in (1, -1):
                if (direc == 1 and lado == -1) or (direc == -1 and lado == 1):
                    continue
                niv = nivel_l[o, jj] if lado == 1 else nivel_c[o, jj]
                if not np.isfinite(niv):
                    n_ev = _evento(ev, n_ev, k, SIN_NIVEL, o, 0.0)
                    continue
                libre = False
                for q in range(min(q_hi + 1, cap_q)):
                    if not q_act[q]:
                        q_hi = max(q_hi, q + 1)
                        q_act[q] = True
                        q_ord[q] = o
                        q_d[q] = lado
                        q_niv[q] = niv
                        q_j[q] = jj
                        q_dia[q] = dia_num[k]
                        q_par[q] = -1
                        q_k[q] = k
                        colocadas[nc] = q
                        nc += 1
                        libre = True
                        break
                if not libre:
                    n_ev = _evento(ev, n_ev, k, SIN_CASILLA, o, niv)
            if nc == 2:
                q_par[colocadas[0]] = colocadas[1]
                q_par[colocadas[1]] = colocadas[0]

        # 4. Órdenes pendientes que se tocan en esta barra.
        for q in range(q_hi):
            if not q_act[q] or not abierto[k]:
                continue
            par = q_par[q]
            if 0 <= par < q:
                continue  # el OCO se trata desde su primera pata
            o = q_ord[q]
            tocada = np.zeros(2, np.bool_)
            pxs = np.zeros(2)
            for t in range(2 if par >= 0 else 1):
                qq = q if t == 0 else par
                nivel = q_niv[qq]
                if o_int[o, I_TIPO] == 1:  # stop
                    if q_d[qq] > 0 and ah[k] >= nivel:
                        tocada[t] = True
                        pxs[t] = max(nivel, ao[k]) + slip[k]
                    elif q_d[qq] < 0 and bl[k] <= nivel:
                        tocada[t] = True
                        pxs[t] = min(nivel, bo[k]) - slip[k]
                elif q_d[qq] > 0 and al[k] <= nivel:  # límite
                    tocada[t] = True
                    # En el tester, la límite que ya estaba puesta se llena en su nivel aunque el
                    # precio abra mejor. La que se pone ya superada se llena a mercado.
                    pxs[t] = nivel if al_nivel and q_k[qq] < k else min(nivel, ao[k])
                elif q_d[qq] < 0 and bh[k] >= nivel:
                    tocada[t] = True
                    pxs[t] = nivel if al_nivel and q_k[qq] < k else max(nivel, bo[k])
            elegida = -1
            if tocada[0] and tocada[1]:
                regla = o_int[o, I_OCO]
                if regla == 0:
                    q_act[q] = False
                    q_act[par] = False
                    n_ev = _evento(ev, n_ev, k, OCO_AMBIGUO, o, 0.0)
                    continue
                elegida = 0 if (q_d[q] > 0) == (regla == 1) else 1
            elif tocada[0]:
                elegida = 0
            elif tocada[1]:
                elegida = 1
            if elegida < 0:
                continue
            qq = q if elegida == 0 else par
            nuevas_o[n_nuevas] = o
            nuevas_d[n_nuevas] = q_d[qq]
            nuevas_px[n_nuevas] = pxs[elegida]
            nuevas_j[n_nuevas] = q_j[qq]
            nuevas_lim[n_nuevas] = o_int[o, I_TIPO] == 2
            n_nuevas += 1
            q_act[q] = False
            if par >= 0:
                q_act[par] = False

        # 5. Abrir las posiciones nuevas: stop, objetivo, tamaño y margen.
        eq_actual = balance
        for p in range(p_hi):
            if p_act[p] and not p_papel[p]:
                marca = bo[k] if p_d[p] > 0 else ao[k]
                eq_actual += p_d[p] * (marca - p_ent[p]) * contrato * p_lot[p] * conv[k]
        for t in range(n_nuevas):
            o = nuevas_o[t]
            dd = nuevas_d[t]
            entrada = nuevas_px[t]
            j_sen = nuevas_j[t]  # la barra en que se decidió la entrada
            s_modo = o_int[o, I_S_MODO]
            degradada = False
            if o_int[o, I_SH_VENTANA] > 0:
                degradada, _ = sanador(o, k_hist, k_mascara, o_int, o_real)
            dist = np.nan
            if s_modo == 1:
                dist = s_val[o, j_sen]
            elif s_modo == 2:
                dist = s_val[o, j_sen] / 100.0 * entrada
            elif s_modo == 3:
                # Stop en un nivel (ADR-0070): el precio de la barra de la señal, fijo.
                nivel_sl = s_val[o, j_sen]
                if not np.isfinite(nivel_sl):
                    n_ev = _evento(ev, n_ev, k, SIN_NIVEL, o, entrada)
                    continue
                dist = dd * (entrada - nivel_sl)
                if dist <= 0:
                    n_ev = _evento(ev, n_ev, k, NIVEL_LADO, o, entrada)
                    continue
            if degradada:
                dist *= o_real[o, R_SH_STOP]  # el Self-Healer ajusta el stop
            sl = -INF * dd
            if s_modo > 0:
                if not np.isfinite(dist) or dist <= 0:
                    # p. ej. un stop ATR en el calentamiento: sin stop no se entra.
                    n_ev = _evento(ev, n_ev, k, SIN_NIVEL, o, entrada)
                    continue
                if dist < stops_min:
                    dist = stops_min
                    n_ev = _evento(ev, n_ev, k, AJUSTE_STOP, o, entrada)
                sl = entrada - dd * dist
            tp = INF * dd
            t_modo = o_int[o, I_T_MODO]
            if t_modo != 0 and not np.isfinite(t_val[o, j_sen]):
                # Un objetivo pedido sin valor (ATR en el calentamiento) tampoco entra, como
                # el stop: entrar sin él sería otra estrategia.
                n_ev = _evento(ev, n_ev, k, SIN_NIVEL, o, entrada)
                continue
            if t_modo == 1:
                tp = entrada + dd * t_val[o, j_sen]
            elif t_modo == 2 and s_modo > 0:
                tp = entrada + dd * t_val[o, j_sen] * dist
            elif t_modo == 4:
                # ROI (ADR-0072): el escalón de 0 minutos, salvo que «mantener» siga cierta.
                if mantener[o, j_sen]:
                    tp = INF * dd
                else:
                    tp = objetivo_roi(
                        o, o_int, o_real, 0.0, entrada, dd,
                        fraccion_comision(com_modo, comision, entrada, contrato, conv[k]),
                    )  # fmt: skip
            elif t_modo == 3:
                # Objetivo en un nivel (ADR-0070): tiene que quedar por delante de la entrada.
                tp = t_val[o, j_sen]
                if dd * (tp - entrada) <= 0:
                    n_ev = _evento(ev, n_ev, k, NIVEL_LADO, o, entrada)
                    continue
            rr_min = o_real[o, R_RR_MIN]
            if rr_min > 0.0 and dd * (tp - entrada) < rr_min * dist:
                # Con el llenado real y el stop ya ajustado al nivel mínimo (ADR-0070).
                n_ev = _evento(ev, n_ev, k, RR_MINIMO, o, entrada)
                continue
            r_modo = o_int[o, I_R_MODO]
            r_val = o_real[o, R_R_VAL]
            if r_modo == 0:
                lotes = r_val
            else:
                riesgo = eq_actual * r_val / 100.0 if r_modo in (1, 3) else r_val
                if r_modo == 4:
                    # Kelly fraccional (ADR-0018), con el tope de la barra en que se decidió.
                    riesgo = (
                        eq_actual * kelly_pct(o, k_hist, o_int, o_real, r_tope[o, j_sen]) / 100.0
                    )
                if r_modo == 3:
                    # Modo recuperación (ADR-0018): con el balance a dd % de su máximo o más.
                    pico = g_estado[0]
                    if pico > 0.0 and pico - balance >= pico * o_real[o, R_REC_DD] / 100.0:
                        riesgo *= o_real[o, R_REC_FACTOR]
                lotes = riesgo / (dist * contrato * conv[k])
            if ks[0] > 0:
                lotes *= ks_estado[3]  # el kill switch puede bajar el riesgo a la mitad
            if degradada:
                # y recorta el lote, sin bajar del mínimo si sin recortar llegaba: si no, la orden
                # no volvería a operar (ni en papel) y su ventana no se movería.
                recortado = lotes * o_real[o, R_SH_LOTE]
                lotes = (
                    lote_min if lotes >= lote_min - 1e-12 and recortado < lote_min else recortado
                )
            lotes = np.floor(lotes / lote_paso + 1e-9) * lote_paso
            if lotes < lote_min - 1e-12:
                n_ev = _evento(ev, n_ev, k, RECHAZO_LOTE, o, lotes)
                if j_sen != rech_j[0, o] and j_sen != rech_j[0, o] + 1:
                    ev[cont0 + C_EPI_LOTE, 3] += 1.0
                rech_j[0, o] = j_sen
                continue
            lotes = min(lotes, lote_max)
            req = lotes * contrato * entrada * conv[k] / apal
            en_papel = g_coma[o]
            if en_papel:
                req = 0.0
            elif margen_usado + req > eq_actual:
                n_ev = _evento(ev, n_ev, k, RECHAZO_MARGEN, o, req)
                if j_sen != rech_j[1, o] and j_sen != rech_j[1, o] + 1:
                    ev[cont0 + C_EPI_MARGEN, 3] += 1.0
                rech_j[1, o] = j_sen
                continue
            p = -1
            for pp in range(min(p_hi + 1, cap_p)):
                if not p_act[pp]:
                    p = pp
                    break
            if p < 0:
                n_ev = _evento(ev, n_ev, k, SIN_CASILLA, o, entrada)
                continue
            p_hi = max(p_hi, p + 1)
            p_act[p] = True
            p_ord[p] = o
            p_d[p] = dd
            p_lot[p] = lotes
            p_ent[p] = entrada
            p_kent[p] = k
            p_mascara[p] = sh_cond[o, j_sen]
            p_acum[p] = 0.0
            if prop[P_ACTIVO] > 0 and not en_papel and int(prop_estado[6]) != dia_num[k]:
                prop_estado[5] += 1.0
                prop_estado[6] = dia_num[k]
            p_papel[p] = en_papel
            # Un episodio de rechazo que acaba abriéndose en un reintento (la misma señal o la
            # barra siguiente) no es una entrada perdida: se recupera. Solo cambia contadores.
            # La entrada en papel del Self-Healer también cierra el episodio: no se perdió.
            for x in range(2):
                if j_sen == rech_j[x, o] or j_sen == rech_j[x, o] + 1:
                    ev[cont0 + C_EPI_LOTE + x, 3] -= 1.0
                    rech_j[x, o] = -2
            if en_papel:
                n_ev = _evento(ev, n_ev, k, PAPEL_ENTRADA, o, entrada)
            p_sl[p] = sl
            p_tp[p] = tp
            p_tract[p] = False
            p_dfrac[p] = dist / entrada if s_modo > 0 else np.nan
            p_fcom[p] = fraccion_comision(com_modo, comision, entrada, contrato, conv[k])
            p_r[p] = dist if s_modo > 0 else np.nan
            p_riesgo[p] = dist * contrato * lotes * conv[k] if s_modo > 0 else 0.0
            p_be[p] = False
            p_pa[p] = False
            p_mae[p] = 0.0
            p_mfe[p] = 0.0
            p_margen[p] = req
            p_lim[p] = nuevas_lim[t]
            p_cerrar[p] = False
            margen_usado += req
            ti = o_int[o, I_TI_MODO]
            if ti == 1:
                jb = jbar[k] + o_int[o, I_TI_N]
                p_ktiempo[p] = i0[jb] if jb < nj else n
            elif ti == 2:
                p_ktiempo[p] = sig_dia[k]
            else:
                p_ktiempo[p] = n + 1

        # 6. Dentro de la barra: stop, objetivo, parcial y breakeven.
        for p in range(p_hi):
            if not p_act[p] or not abierto[k]:
                continue
            o = p_ord[p]
            dd = p_d[p]
            lo_ = bl[k] if dd > 0 else al[k]
            hi_ = bh[k] if dd > 0 else ah[k]
            if dd > 0:
                p_mae[p] = max(p_mae[p], p_ent[p] - lo_)
                p_mfe[p] = max(p_mfe[p], hi_ - p_ent[p])
            else:
                p_mae[p] = max(p_mae[p], hi_ - p_ent[p])
                p_mfe[p] = max(p_mfe[p], p_ent[p] - lo_)
            en_ent = p_kent[p] == k
            # Llenado de una límite: no se sabe si el extremo favorable fue antes o después.
            solo_stop = en_ent and p_lim[p]
            tp_k = INF * dd if solo_stop else p_tp[p]
            motivo, px = revisar_barra(
                dd, p_sl[p], tp_k, k, en_ent, bo, bh, bl, ao, ah, al, slip[k], al_nivel,
                bc[k] > bo[k],
            )  # fmt: skip
            lotes_cierre = p_lot[p]
            if (
                motivo < 0
                and not solo_stop
                and o_int[o, I_PARCIAL] == 1
                and not p_pa[p]
                and np.isfinite(p_r[p])
            ):
                nivel = p_ent[p] + dd * o_real[o, R_PA_R] * p_r[p]
                if (hi_ >= nivel) if dd > 0 else (lo_ <= nivel):
                    p_pa[p] = True
                    parte = np.floor(p_lot[p] * o_real[o, R_PA_FRAC] / lote_paso + 1e-9) * lote_paso
                    if parte >= lote_min - 1e-12 and p_lot[p] - parte >= lote_min - 1e-12:
                        op = bo[k] if dd > 0 else ao[k]
                        gap = (op > nivel) if dd > 0 else (op < nivel)
                        motivo = PARCIAL
                        px = (op if (gap and not en_ent and not al_nivel) else nivel) - dd * slip[k]
                        lotes_cierre = parte
            if motivo >= 0:
                noches, peso = noches_swap(p_kent[p], k, False, dia_num, es_inicio, dow_dia, triple)
                bruto, com, sw = coste_operacion(
                    dd,
                    p_ent[p],
                    px,
                    lotes_cierre,
                    peso,
                    contrato,
                    punto,
                    com_modo,
                    comision,
                    swap_modo,
                    swap_l,
                    swap_c,
                    conv[k],
                )
                if p_papel[p]:
                    bruto_papel = bruto * conv[k]
                    anotar_cierre(
                        o, bruto_papel, p_mascara[p], k_hist, k_mascara, o_int, o_real, g_coma
                    )
                    n_ev = _evento(ev, n_ev, k, PAPEL_CIERRE, o, bruto_papel)
                    p_act[p] = False
                    continue
                neto = (bruto - com + sw) * conv[k]
                balance += neto
                fr = lotes_cierre / p_lot[p]
                riesgo_parte = p_riesgo[p] * fr
                n_ops = _anotar(
                    ops,
                    n_ops,
                    o,
                    dd,
                    lotes_cierre,
                    p_kent[p],
                    k,
                    p_ent[p],
                    px,
                    motivo,
                    bruto,
                    com,
                    sw,
                    neto,
                    p_mae[p],
                    p_mfe[p],
                    noches,
                    riesgo_parte,
                    p_r[p],
                    abs(p_tp[p] - p_ent[p]),
                )
                _guardian(
                    o,
                    neto,
                    motivo,
                    j_ult,
                    dia_num[k],
                    balance,
                    g_estado,
                    o_int,
                    o_real,
                    g_racha,
                    g_pausa_j,
                    g_pausa_dia,
                    k_hist,
                    p_mascara[p],
                    k_mascara,
                    g_coma,
                    p_acum[p],
                )
                if motivo != PARCIAL:
                    margen_usado -= p_margen[p]
                    p_act[p] = False
                    continue
                p_acum[p] += neto
                margen_usado -= p_margen[p] * fr
                p_margen[p] *= 1.0 - fr
                p_riesgo[p] -= riesgo_parte
                p_lot[p] -= lotes_cierre
            if not solo_stop and o_int[o, I_BE] == 1 and not p_be[p] and np.isfinite(p_r[p]):
                activa = p_ent[p] + dd * o_real[o, R_BE_ACT] * p_r[p]
                if (hi_ >= activa) if dd > 0 else (lo_ <= activa):
                    p_be[p] = True
                    nuevo = p_ent[p] + dd * o_real[o, R_BE_MARGEN] * p_r[p]
                    p_sl[p] = max(p_sl[p], nuevo) if dd > 0 else min(p_sl[p], nuevo)

        # 7. Stop out con el peor precio de la barra y valor de la cuenta al cierre.
        eq = balance
        eq_peor = balance
        for p in range(p_hi):
            if p_act[p] and not p_papel[p]:
                marca = bc[k] if p_d[p] > 0 else ac[k]
                peor = bl[k] if p_d[p] > 0 else ah[k]
                eq += p_d[p] * (marca - p_ent[p]) * contrato * p_lot[p] * conv[k]
                eq_peor += p_d[p] * (peor - p_ent[p]) * contrato * p_lot[p] * conv[k]
        if margen_usado > 0 and eq_peor / margen_usado * 100.0 < stop_out:
            for p in range(p_hi):
                if not p_act[p] or p_papel[p]:
                    continue
                px = bl[k] if p_d[p] > 0 else ah[k]
                noches, peso = noches_swap(p_kent[p], k, False, dia_num, es_inicio, dow_dia, triple)
                bruto, com, sw = coste_operacion(
                    p_d[p],
                    p_ent[p],
                    px,
                    p_lot[p],
                    peso,
                    contrato,
                    punto,
                    com_modo,
                    comision,
                    swap_modo,
                    swap_l,
                    swap_c,
                    conv[k],
                )
                neto = (bruto - com + sw) * conv[k]
                balance += neto
                n_ops = _anotar(
                    ops,
                    n_ops,
                    p_ord[p],
                    p_d[p],
                    p_lot[p],
                    p_kent[p],
                    k,
                    p_ent[p],
                    px,
                    STOP_OUT,
                    bruto,
                    com,
                    sw,
                    neto,
                    p_mae[p],
                    p_mfe[p],
                    noches,
                    p_riesgo[p],
                    p_r[p],
                    abs(p_tp[p] - p_ent[p]),
                )
                _guardian(
                    p_ord[p],
                    neto,
                    STOP_OUT,
                    j_ult,
                    dia_num[k],
                    balance,
                    g_estado,
                    o_int,
                    o_real,
                    g_racha,
                    g_pausa_j,
                    g_pausa_dia,
                    k_hist,
                    p_mascara[p],
                    k_mascara,
                    g_coma,
                    p_acum[p],
                )
                p_act[p] = False
            margen_usado = 0.0
            n_ev = _evento(ev, n_ev, k, EV_STOP_OUT, -1, eq_peor)
            eq = balance
        equity[k] = eq

    # Fin de los datos: se cierra lo que quede al último cierre.
    if n > 0:
        k = n - 1
        for p in range(p_hi):
            if not p_act[p] or p_papel[p]:
                continue
            px = bc[k] - slip[k] if p_d[p] > 0 else ac[k] + slip[k]
            noches, peso = noches_swap(p_kent[p], k, False, dia_num, es_inicio, dow_dia, triple)
            bruto, com, sw = coste_operacion(
                p_d[p],
                p_ent[p],
                px,
                p_lot[p],
                peso,
                contrato,
                punto,
                com_modo,
                comision,
                swap_modo,
                swap_l,
                swap_c,
                conv[k],
            )
            neto = (bruto - com + sw) * conv[k]
            balance += neto
            n_ops = _anotar(
                ops,
                n_ops,
                p_ord[p],
                p_d[p],
                p_lot[p],
                p_kent[p],
                k,
                p_ent[p],
                px,
                FIN_DATOS,
                bruto,
                com,
                sw,
                neto,
                p_mae[p],
                p_mfe[p],
                noches,
                p_riesgo[p],
                p_r[p],
                abs(p_tp[p] - p_ent[p]),
            )
            _guardian(
                p_ord[p],
                neto,
                FIN_DATOS,
                j_ult,
                dia_num[k],
                balance,
                g_estado,
                o_int,
                o_real,
                g_racha,
                g_pausa_j,
                g_pausa_dia,
                k_hist,
                p_mascara[p],
                k_mascara,
                g_coma,
                p_acum[p],
            )
            p_act[p] = False
        equity[k] = balance
    return ops, ev, equity, n_ops, n_ev
