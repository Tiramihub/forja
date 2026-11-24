"""El contrato binario (plan de la fase 10, ADR-0056): Forja lo mide, nunca lo ejecuta.

- **Contrato:** dirección, vencimiento en barras (*N*) y pago (la fracción que gana si acierta).
  Señal al cierre de *t*; entra en la apertura de *t + 1* y se liquida al cierre de *t + N*, los
  dos sobre el **precio medio** (bid + ask) / 2. Gana si el precio de vencimiento queda del lado del
  contrato; un empate exacto es una pérdida.
- **Punto de equilibrio:** 1 / (1 + pago). Con el 80 %, acertar el 55,6 % de las veces.
- **Rendimiento esperado** por unidad apostada: acierto × pago − (1 − acierto).
- **Cuenta cada encendido** de la señal, no cada barra en que sigue encendida, y **sin solapes**:
  no abre otro contrato hasta que vence el anterior (como quien opera uno a la vez). Dos contratos
  que se pisan no son independientes, y la prueba binomial los trataría como si lo fueran.
- **Prueba:** binomial a una cola frente al mayor de el punto de equilibrio y la **tasa base** (el
  acierto de entrar en todas las barras del tramo del mismo lado y vencimiento): ganar por la
  deriva del activo no es una ventaja (la idea del ADR-0005).

**Contrato 4** (fase 15, ADR-0061; el 3 sigue igual y es el del seguimiento de AUDNZD):

- la tasa base se calcula con las barras de las mismas horas del servidor (la de la barra de
  entrada) en que entra la regla, ponderadas por la parte de sus contratos que entra a cada hora;
- un contrato solo vale si entre la barra de la señal y la de vencimiento no falta ninguna barra;
- se mide un solo lado por señal (la campaña del banco no mide la inversa);
- el examen del holdout quita los contratos de barras de spread anómalo, como la campaña.
"""

from dataclasses import asdict, dataclass
from typing import Any

import numpy as np
from numba import njit
from scipy import stats

from core.data.remuestreo import TF_NS
from core.engine.mercado import Mercado

PAGO = 0.8
VENCIMIENTOS = (1, 3, 5)
MIN_CONTRATOS = 30
CONTRATO_3 = "3"
CONTRATO_4 = "4"


def equilibrio(pago: float) -> float:
    return 1.0 / (1.0 + pago)


def rendimiento(acierto: float, pago: float) -> float:
    return acierto * pago - (1.0 - acierto)


def encendidos(senal: np.ndarray) -> np.ndarray:
    """La primera barra de cada racha de la señal."""
    s = np.asarray(senal, bool)
    out: np.ndarray = s & ~np.r_[False, s[:-1]]
    return out


@njit(cache=True)
def _sin_solapes(idx: np.ndarray, vencimiento: int) -> np.ndarray:  # pragma: no cover (numba)
    out = np.zeros(len(idx), np.bool_)
    libre = -1
    for i in range(len(idx)):
        if idx[i] >= libre:
            out[i] = True
            libre = idx[i] + vencimiento
    return out


def contratos(senal: np.ndarray, valido: np.ndarray, vencimiento: int) -> np.ndarray:
    """Las barras *t* en que se abre un contrato: encendidos de la señal, válidos, y cada uno
    después de que venza el anterior (el de *t* vence al cierre de *t + N*; el siguiente puede
    salir del cierre de *t + N*)."""
    cand = np.flatnonzero(encendidos(senal) & valido)
    out = np.zeros(len(senal), bool)
    out[cand[_sin_solapes(cand.astype(np.int64), int(vencimiento))]] = True
    return out


@dataclass
class Resultados:
    """Por barra *t*: si un contrato de vencimiento *N* abierto tras su cierre gana en largo o en
    corto, y si se puede liquidar (*t + N* existe)."""

    gana_largo: np.ndarray
    gana_corto: np.ndarray
    valido: np.ndarray
    fin: np.ndarray  # índice de la barra de vencimiento (t + N), recortado al final
    vencimiento: int = 1
    anomalo: np.ndarray | None = None  # entra o vence en una barra de spread anómalo (fase 11)
    huecos: np.ndarray | None = None  # contrato 4: cruza un hueco (le falta alguna barra)
    sin_anomalas: bool = False  # `valido` ya no incluye los contratos de barras anómalas


def hay_hueco(ts: np.ndarray, paso_ns: int, vencimiento: int) -> np.ndarray:
    """Por barra *t*: si al contrato le falta alguna barra entre la de la señal (*t*) y la de
    vencimiento (*t + N*), es decir, si sus marcas de tiempo no van seguidas a la distancia de la
    temporalidad. Cuenta también el salto de la señal a la entrada: una señal del viernes que entra
    el domingo es una señal de 48 horas, no la regla. Donde no existe *t + N* da falso (ya no es
    válido por eso)."""
    ts = np.asarray(ts, np.int64)
    n = len(ts)
    out = np.zeros(n, bool)
    if vencimiento >= 1 and n > vencimiento:
        t = np.arange(n - vencimiento)
        out[t] = ts[t + vencimiento] - ts[t] != vencimiento * int(paso_ns)
    return out


def validez(
    m: Mercado, vencimiento: int, *, sin_anomalas: bool = False, sin_huecos: bool = False
) -> tuple[np.ndarray, np.ndarray, np.ndarray | None]:
    """Por barra *t*, si un contrato se puede abrir tras su cierre (existe *t + N* y hay precio de
    entrada), si es anómalo y, con `sin_huecos`, si cruza un hueco. **No mira ningún resultado**:
    sirve para contar los contratos de una señal antes de medir nada."""
    from core.binarias.cotizacion import contrato_anomalo

    b = m.barra
    n = b.n
    t = np.arange(n)
    entrada = np.r_[b.mo()[1:], np.nan]  # la apertura de t + 1
    valido = (t + vencimiento < n) & np.isfinite(entrada)
    anomalo = contrato_anomalo(m, vencimiento) & valido
    huecos = None
    if sin_huecos:
        huecos = hay_hueco(b.ts, TF_NS[m.tf], vencimiento) & valido
        valido = valido & ~huecos
    if sin_anomalas:
        valido = valido & ~anomalo
    return valido, anomalo, huecos


def resultados(
    m: Mercado, vencimiento: int, *, sin_anomalas: bool = False, sin_huecos: bool = False
) -> Resultados:
    """Con `sin_anomalas`, los contratos que entran o vencen en una barra de spread anómalo no son
    válidos (la campaña binaria desde el contrato 3, ADR-0057). Con `sin_huecos` (contrato 4), los
    que cruzan un hueco tampoco: `huecos` marca los que se descartan por eso."""
    b = m.barra
    n = b.n
    mo, mc = b.mo(), b.mc()
    fin = np.minimum(np.arange(n) + vencimiento, n - 1)
    entrada = np.r_[mo[1:], np.nan]
    salida = mc[fin]
    valido, anomalo, huecos = validez(
        m, vencimiento, sin_anomalas=sin_anomalas, sin_huecos=sin_huecos
    )
    return Resultados(valido & (salida > entrada), valido & (salida < entrada), valido, fin,
                      vencimiento, anomalo, huecos, sin_anomalas)  # fmt: skip


@dataclass
class MedidaBinaria:
    n: int  # contratos (encendidos)
    aciertos: int
    acierto: float
    base: float  # la tasa base del mismo lado y vencimiento en el tramo
    exigido: float  # el mayor de el punto de equilibrio y la base
    p: float  # binomial a una cola frente a lo exigido
    rendimiento: float  # esperado por unidad apostada, con el pago
    q: float = 1.0

    def a_dict(self) -> dict[str, Any]:
        return asdict(self)


def medir(
    r: Resultados,
    senal: np.ndarray,
    direccion: int,
    pago: float,
    tramo: np.ndarray,
) -> MedidaBinaria:
    """El contrato en un tramo: `tramo` marca las barras *t* cuyo contrato entero (de *t + 1* a
    *t + N*) cae dentro de él."""
    gana = r.gana_largo if direccion > 0 else r.gana_corto
    todos = tramo & r.valido
    base = float(gana[todos].mean()) if todos.any() else float("nan")
    sel = contratos(senal, todos, r.vencimiento)
    n = int(sel.sum())
    exigido = max(equilibrio(pago), base if np.isfinite(base) else 0.0)
    if n < MIN_CONTRATOS:
        acierto = float(gana[sel].mean()) if n else float("nan")
        return MedidaBinaria(n, int(gana[sel].sum()), acierto, base, exigido, 1.0,
                             rendimiento(acierto, pago) if n else float("nan"))  # fmt: skip
    k = int(gana[sel].sum())
    p = float(stats.binomtest(k, n, exigido, alternative="greater").pvalue)
    acierto = k / n
    return MedidaBinaria(n, k, acierto, base, exigido, p, rendimiento(acierto, pago))


@dataclass
class MedidaV4(MedidaBinaria):
    """La medida del contrato 4. La `base` es la ponderada por celdas (hora × signo de la barra de
    la señal); `base_hora` es la antigua, solo por hora, para ver cuánto de lo exigido es reversión
    de una barra; `huecos` cuenta los contratos (encendidos del tramo) descartados por un hueco."""

    huecos: int = 0
    contrato: str = CONTRATO_4
    base_hora: float = float("nan")


@dataclass
class Estratos:
    """Con qué se estratifica la tasa base del contrato 4: la hora del servidor de la barra de
    entrada (*t + 1*) y el signo de la barra de la señal (*t*, de su apertura a su cierre, en el
    precio medio: -1 baja, 0 plana, +1 sube)."""

    hora: np.ndarray
    signo: np.ndarray

    @classmethod
    def solo_hora(cls, hora: np.ndarray) -> Estratos:
        """Sin estratificar por el signo (todas planas): la base antigua. Para pruebas."""
        return cls(np.asarray(hora, np.int64), np.zeros(len(hora), np.int8))

    def celdas(self, direccion: int) -> np.ndarray:
        """Por barra: hora × 3 + (0 la barra cerró en contra de la apuesta, 1 plana, 2 a favor)."""
        out: np.ndarray = self.hora * 3 + (direccion * self.signo.astype(np.int64) + 1)
        return out


def hora_de_entrada(m: Mercado) -> np.ndarray:
    """Por barra *t*: la hora del servidor (0 a 23) de la barra de entrada *t + 1*; -1 en la
    última."""
    h = m.barra.hora_broker // 60
    out: np.ndarray = np.r_[h[1:], -1].astype(np.int64)
    return out


def estratos(m: Mercado) -> Estratos:
    b = m.barra
    return Estratos(hora_de_entrada(m), np.sign(b.mc() - b.mo()).astype(np.int8))


def _base_por_celdas(
    gana: np.ndarray, todos: np.ndarray, sel: np.ndarray, celda: np.ndarray, n_celdas: int
) -> float:
    """El acierto de entrar en todas las barras del tramo, celda a celda, ponderado por la parte de
    los contratos de la regla (`sel`) que entra en cada celda. Las celdas sin barras para la base se
    dejan fuera y el reparto se renormaliza."""
    en_base = celda[todos]
    n_base = np.bincount(en_base, minlength=n_celdas)
    ganados = np.bincount(en_base, weights=gana[todos], minlength=n_celdas)
    peso = np.bincount(celda[sel], minlength=n_celdas).astype(float)
    ok = (peso > 0) & (n_base > 0)
    if not ok.any():
        return float("nan")
    return float((peso[ok] * ganados[ok] / n_base[ok]).sum() / peso[ok].sum())


def exigir_contrato_4(r: Resultados) -> None:
    """Los resultados del contrato 4 tienen que venir sin huecos y sin barras anómalas: si no, la
    medida saldría etiquetada «4» con la validez del 3."""
    if r.huecos is None or not r.sin_anomalas:
        raise ValueError(
            "los resultados no son los del contrato 4 (sin huecos y sin barras anómalas): "
            "usa resultados_de(m, v, '4')"
        )


def medir_v4(
    r: Resultados,
    senal: np.ndarray,
    direccion: int,
    pago: float,
    tramo: np.ndarray,
    est: Estratos,
) -> MedidaV4:
    """El contrato 4 en un tramo, en una sola dirección. `r` tiene que venir de
    `resultados_de(m, v, "4")` (se comprueba) y `est` de `estratos(m)`. Lo exigido es el mayor entre
    el punto de equilibrio y la tasa base de las celdas (hora de entrada × signo de la barra de la
    señal frente a la apuesta) en que entra la regla: apostar contra la barra anterior no es una
    ventaja si ya acierta por eso (el control del ADR-0005, una barra)."""
    exigir_contrato_4(r)
    gana = r.gana_largo if direccion > 0 else r.gana_corto
    todos = tramo & r.valido
    sel = contratos(senal, todos, r.vencimiento)
    n = int(sel.sum())
    huecos = int((encendidos(senal) & tramo & r.huecos).sum()) if r.huecos is not None else 0
    if n:
        base = _base_por_celdas(gana, todos, sel, est.celdas(direccion), 72)
        base_hora = _base_por_celdas(gana, todos, sel, est.hora, 24)
    else:
        base = base_hora = float(gana[todos].mean()) if todos.any() else float("nan")
    exigido = max(equilibrio(pago), base if np.isfinite(base) else 0.0)
    k = int(gana[sel].sum())
    acierto = k / n if n else float("nan")
    if n < MIN_CONTRATOS:
        return MedidaV4(n, k, acierto, base, exigido, 1.0,
                        rendimiento(acierto, pago) if n else float("nan"), 1.0, huecos,
                        CONTRATO_4, base_hora)  # fmt: skip
    p = float(stats.binomtest(k, n, exigido, alternative="greater").pvalue)
    return MedidaV4(n, k, acierto, base, exigido, p, rendimiento(acierto, pago), 1.0, huecos,
                    CONTRATO_4, base_hora)  # fmt: skip


def resultados_de(m: Mercado, vencimiento: int, contrato: str) -> Resultados:
    """Los resultados con las reglas del contrato: el 3 como hoy en el examen y en `forja binaria`
    (la exclusión de barras anómalas va aparte); el 4 sin barras anómalas y sin huecos."""
    if contrato == CONTRATO_3:
        return resultados(m, vencimiento)
    if contrato == CONTRATO_4:
        return resultados(m, vencimiento, sin_anomalas=True, sin_huecos=True)
    raise ValueError(f"contrato binario desconocido: {contrato!r}")


def medir_de(m: Mercado, r: Resultados, senal: np.ndarray, direccion: int, pago: float,
             tramo: np.ndarray, contrato: str) -> MedidaBinaria:  # fmt: skip
    """`medir` (contrato 3) o `medir_v4` (contrato 4) según el contrato."""
    if contrato == CONTRATO_3:
        return medir(r, senal, direccion, pago, tramo)
    if contrato == CONTRATO_4:
        return medir_v4(r, senal, direccion, pago, tramo, estratos(m))
    raise ValueError(f"contrato binario desconocido: {contrato!r}")


RETRASO = 1  # minutos de retraso de la ejecución degradada (fase 19, ADR-0066)


def resultados_degradados(
    m: Mercado,
    vencimiento: int,
    contrato: str,
    *,
    retraso: int = RETRASO,
    medio_diferencial: bool = True,
) -> Resultados:
    """La ejecución degradada (fase 19, ADR-0066).

    El contrato de *t* entra `retraso` minutos después de la apertura de *t + 1* (en la apertura de
    esa M1 de la serie base) pagando medio diferencial en contra: el largo compra a medio +
    diferencial/2 y el corto a medio − diferencial/2. Vence `vencimiento` barras después de **esa**
    entrada y se liquida al cierre medio de la M1 que acaba al vencer. Vale donde el contrato vale
    con las reglas de `contrato` y existen las dos M1 (la de entrada y la de vencimiento) a su hora
    exacta. No mira ninguna barra posterior al vencimiento. Pide una serie base M1."""
    if m.tf_base != "M1":
        raise ValueError(f"la ejecución degradada pide datos M1 de base, no {m.tf_base}")
    r = resultados_de(m, vencimiento, contrato)
    b = m.base
    n = m.barra.n
    ts_b = np.asarray(b.ts, np.int64)
    minuto = TF_NS["M1"]
    mo, mc = b.mo(), b.mc()
    medio = (b.ao - b.o) / 2 if medio_diferencial else np.zeros(len(ts_b))
    gana_l = np.zeros(n, bool)
    gana_c = np.zeros(n, bool)
    valido = np.zeros(n, bool)
    t = np.flatnonzero(r.valido)
    if len(t):
        i_ent = np.asarray(m.i1, np.int64)[t]  # primera M1 tras el cierre de t: la de t + 1
        ok = i_ent < len(ts_b)
        quiero_e = ts_b[np.minimum(i_ent, len(ts_b) - 1)] + retraso * minuto
        e = np.searchsorted(ts_b, quiero_e)
        ok &= (e < len(ts_b)) & (ts_b[np.minimum(e, len(ts_b) - 1)] == quiero_e)
        e = np.minimum(e, len(ts_b) - 1)
        quiero_j = ts_b[e] + vencimiento * TF_NS[m.tf] - minuto  # la M1 que cierra al vencer
        j = np.searchsorted(ts_b, quiero_j)
        ok &= (j < len(ts_b)) & (ts_b[np.minimum(j, len(ts_b) - 1)] == quiero_j)
        j = np.minimum(j, len(ts_b) - 1)
        entrada, salida, md = mo[e], mc[j], medio[e]
        ok &= np.isfinite(entrada) & np.isfinite(salida) & np.isfinite(md)
        tv = t[ok]
        valido[tv] = True
        gana_l[tv] = salida[ok] > entrada[ok] + md[ok]
        gana_c[tv] = salida[ok] < entrada[ok] - md[ok]
    return Resultados(gana_l, gana_c, valido, r.fin, vencimiento, r.anomalo,
                      None if r.huecos is None else r.huecos, r.sin_anomalas)  # fmt: skip


def pago_de_equilibrio(acierto: float) -> float:
    """El pago con el que un acierto dado queda justo en el equilibrio: (1 − acierto) / acierto."""
    return (1.0 - acierto) / acierto if acierto > 0 else float("inf")


PAGOS = tuple(round(0.70 + 0.02 * i, 2) for i in range(12))  # del 70 % al 92 %


def sensibilidad_al_pago(aciertos: int, n: int, base: float, alfa: float = 0.05) -> dict[str, Any]:
    """Con los contratos ya medidos (no es una prueba nueva): el pago de equilibrio, el menor pago
    (en pasos de un punto, del 50 % al 100 %) con el que la prueba frente a lo exigido sigue dando
    p < `alfa`, y la tabla de `PAGOS`."""

    def p_de(pago: float) -> float:
        exigido = max(equilibrio(pago), base if np.isfinite(base) else 0.0)
        if n < MIN_CONTRATOS or exigido >= 1.0:
            return 1.0
        return float(stats.binomtest(aciertos, n, exigido, alternative="greater").pvalue)

    acierto = aciertos / n if n else float("nan")
    minimo = next((q / 100 for q in range(50, 101) if p_de(q / 100) < alfa), None)
    tabla = [
        {"pago": q, "equilibrio": equilibrio(q), "p": p_de(q),
         "rendimiento": rendimiento(acierto, q) if n else float("nan")}
        for q in PAGOS
    ]  # fmt: skip
    return {
        "equilibrio": pago_de_equilibrio(acierto) if n else float("nan"),
        "minimo": minimo,
        "tabla": tabla,
    }


def tramo_de_contratos(m: Mercado, tramo_t: np.ndarray, frontera_ns: int | None, antes: bool,
                       vencimiento: int) -> np.ndarray:  # fmt: skip
    """Las barras *t* de `tramo_t` cuyo vencimiento también cae de su lado de la frontera."""
    ts = m.barra.ts
    fin = np.minimum(np.arange(len(ts)) + vencimiento, len(ts) - 1)
    if frontera_ns is None:
        return tramo_t.copy()
    lado = ts[fin] < frontera_ns if antes else ts[fin] >= frontera_ns
    out: np.ndarray = tramo_t & lado & (np.arange(len(ts)) + vencimiento < len(ts))
    return out


def estable(r: Resultados, senal: np.ndarray, direccion: int, pago: float,
            tramo: np.ndarray, hora: Estratos | None = None) -> bool:  # fmt: skip
    """El acierto supera lo exigido en cada tercio del tramo (como la radiografía). Con `hora`, la
    medida es la del contrato 4 (y `r` tiene que ser la del contrato 4)."""
    if hora is not None:
        exigir_contrato_4(r)
    idx = np.flatnonzero(tramo)
    if len(idx) < 3:
        return False
    for parte in np.array_split(idx, 3):
        sub = np.zeros_like(tramo)
        sub[parte] = True
        mm = (medir(r, senal, direccion, pago, sub) if hora is None
              else medir_v4(r, senal, direccion, pago, sub, hora))  # fmt: skip
        if not (mm.n and mm.acierto > mm.exigido):
            return False
    return True
