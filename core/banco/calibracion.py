"""Calibración de la campaña binaria del banco (plan de la fase 15, §6, ADR-0061).

Dos preguntas:

1. **Sin ventaja no se confirma nada.** Señales al azar con la misma frecuencia por hora que cada
   regla (`senal_al_azar`, `FuenteAzar`): la campaña entera sobre ellas, con varias semillas, no
   debería confirmar nada (como mucho una pasada de cada veinte).
2. **Con ventaja, cuánto se confirma.** Se planta en una copia en memoria de los precios un sesgo
   que da un acierto dado (`plantar_ventaja`) en las entradas de una regla a una hora fija y se mide
   cuántas veces la cadena entera lo detecta (`detectar`). Nunca se escribe en el almacén.

La ventaja se planta solo en las entradas de la regla: un sesgo en todas las barras de esa hora es
una deriva de la hora, y lo exigido (tasa base por hora) la descuenta por diseño.
"""

import hashlib
from dataclasses import replace
from pathlib import Path
from typing import Any

import numpy as np

from core.banco import campana as bc
from core.binarias import encendidos, hora_de_entrada
from core.campana import medir as cm
from core.campana.medir import Tramos
from core.engine.mercado import Mercado

CONTRATOS_CONFIRMACION = 2 / 3  # la confirmación (40 %) frente al descubrimiento (60 %)
FECHA_ANTIGUA = "1970-01-01T00:00:00+00:00"  # una regla plantada no está publicada después de nada


def clave_fila(f: dict[str, Any]) -> str:
    return f"{f['regla']}|{f['simbolo']}|{f['tf']}|{f['vencimiento']}"


def _h(texto: str) -> int:
    return int(hashlib.sha256(texto.encode("utf-8")).hexdigest()[:16], 16)


def muestra_de_la_matriz(mz: dict[str, Any], n: int | None) -> dict[str, Any] | None:
    """Una muestra de las filas que se miden, fijada por el hash de su clave (no depende de
    ningún resultado) para decidirla antes de correr. Sin `n`, la matriz entera."""
    if n is None:
        return None
    filas = sorted(clave_fila(f) for f in mz["filas"] if f["mide"])
    elegidas = sorted(sorted(filas, key=lambda c: _h("muestra|" + c))[:n])
    return {
        "n": len(elegidas),
        "de": len(filas),
        "claves": elegidas,
        "descripcion": f"{len(elegidas)} de {len(filas)} filas, elegidas por el hash de su clave "
        "antes de correr",
    }


def contratos_de_matriz(mz: dict[str, Any]) -> list[int]:
    """Número de contratos reales de las filas que se miden: el menor, la mediana y el percentil
    90 (distintos entre sí)."""
    c = np.array(sorted(f["contratos"] for f in mz["filas"] if f["mide"]), float)
    if not len(c):
        return []
    return sorted({int(c.min()), int(np.median(c)), int(np.quantile(c, 0.9))})


# --- Señales al azar ----------------------------------------------------------------------------


def _sin_pegarse(libres: np.ndarray, n: int, rng: np.random.Generator) -> np.ndarray:
    """`n` posiciones de `libres` al azar y sin dos seguidas (cada una, un encendido); si no caben,
    las que quepan."""
    elegidas = rng.choice(libres, size=n, replace=False)
    for _ in range(20):
        orden = np.sort(elegidas)
        malas = orden[1:][np.diff(orden) == 1]  # la segunda de cada par seguido
        if not len(malas):
            break
        quedan = np.setdiff1d(elegidas, malas)
        resto = np.setdiff1d(libres, np.concatenate([elegidas, elegidas - 1, elegidas + 1]))
        if len(resto) < len(malas):
            return quedan
        elegidas = np.concatenate([quedan, rng.choice(resto, size=len(malas), replace=False)])
    return elegidas


def senal_al_azar(
    real: np.ndarray, hora: np.ndarray, t: Tramos, rng: np.random.Generator
) -> np.ndarray:
    """Una señal con el mismo número de encendidos por hora que la real en cada tramo
    (descubrimiento y confirmación), en posiciones al azar dentro de cada hora y sin dos seguidas
    (cada una es un encendido, como los de la señal real)."""
    real = np.asarray(real, bool)
    out = np.zeros(len(real), bool)
    enc = encendidos(real)
    for tramo in (t.descubrimiento, t.confirmacion):
        for h in range(24):
            n = int((enc & tramo & (hora == h)).sum())
            if not n:
                continue
            libres = np.flatnonzero(tramo & (hora == h))
            if len(libres) < n:
                n = len(libres)
            out[_sin_pegarse(libres, n, rng)] = True
    return out


class FuenteAzar:
    """Señales al azar con la frecuencia por hora de las de `base`, con semilla registrada: la de
    cada (regla, activo, temporalidad) sale de la semilla y de esos tres datos."""

    def __init__(self, base: bc.Senales, semilla: int, reparto: float = cm.REPARTO) -> None:
        self.base, self.semilla, self.reparto = base, semilla, reparto

    def senal(self, regla: bc.Regla, m: Mercado) -> np.ndarray:
        real = self.base.senal(regla, m)
        rng = np.random.default_rng(_h(f"{self.semilla}|{regla.id}|{m.simbolo}|{m.tf}"))
        return senal_al_azar(real, hora_de_entrada(m), cm.tramos(m, self.reparto), rng)


class SenalesEnCache:
    """Las señales reales, guardadas en disco la primera vez: 20 semillas piden las mismas señales
    reales y evaluar el grafo cada vez sería rehacer lo mismo."""

    def __init__(self, base: bc.Senales, carpeta: Path) -> None:
        self.base, self.carpeta = base, Path(carpeta)

    def senal(self, regla: bc.Regla, m: Mercado) -> np.ndarray:
        ruta = (
            self.carpeta
            / m.simbolo
            / m.tf
            / f"{hashlib.sha256(regla.id.encode()).hexdigest()[:24]}.npz"
        )
        if ruta.exists():
            with np.load(ruta) as z:
                if int(z["n"]) == m.barra.n:
                    out: np.ndarray = np.unpackbits(z["bits"], count=m.barra.n).astype(bool)
                    return out
        s = np.asarray(self.base.senal(regla, m), bool)
        ruta.parent.mkdir(parents=True, exist_ok=True)
        tmp = ruta.with_name(ruta.stem + ".tmp.npz")
        np.savez_compressed(tmp, bits=np.packbits(s), n=m.barra.n)
        tmp.replace(ruta)
        return s


# --- Ventaja plantada ---------------------------------------------------------------------------


def elegir_entradas(
    m: Mercado, hora: int, n: int, rng: np.random.Generator, tramo: np.ndarray | None = None
) -> np.ndarray:
    """`n` barras de señal al azar cuya barra de entrada abre a esa hora del servidor, sin dos
    seguidas (cada una es un encendido). Si no caben `n`, las que quepan."""
    libre = (hora_de_entrada(m) == hora) & (np.arange(m.barra.n) < m.barra.n - 1)
    if tramo is not None:
        libre &= tramo
    out = np.zeros(m.barra.n, bool)
    puestas = 0
    for i in rng.permutation(np.flatnonzero(libre)):
        if puestas >= n:
            break
        if not (out[max(i - 1, 0)] or out[min(i + 1, m.barra.n - 1)]):
            out[i] = True
            puestas += 1
    return out


def sesgo_para(m: Mercado, entradas: np.ndarray, acierto: float) -> float:
    """El menor desplazamiento del log-precio en la barra de entrada con el que una apuesta al alza
    acierta al menos `acierto` de las veces en esas barras (con la distribución real de sus
    retornos; los retornos son discretos y un empate pierde, así que se busca por bisección)."""
    e = np.flatnonzero(entradas) + 1
    r = np.log(m.barra.mc()[e] / m.barra.mo()[e])
    lo, hi = -float(np.abs(r).max()) - 1e-9, float(np.abs(r).max()) + 1e-9
    for _ in range(60):
        medio = (lo + hi) / 2
        if float((r + medio > 0).mean()) >= acierto:
            hi = medio
        else:
            lo = medio
    return hi


def plantar_ventaja(m: Mercado, entradas: np.ndarray, acierto: float) -> Mercado:
    """Una copia del mercado con un sesgo al alza en la barra de entrada (*t + 1*) de cada señal de
    `entradas`, tal que un contrato de una barra acierta `acierto`. El desplazamiento se queda en
    los precios que siguen. El mercado original no se toca."""
    d = sesgo_para(m, entradas, acierto)
    b = m.barra
    salto = np.zeros(b.n)
    salto[np.flatnonzero(entradas) + 1] = d
    tras = np.exp(np.cumsum(salto))
    antes = tras / np.exp(salto)
    nuevo = {k: getattr(b, k) * (antes if k in ("o", "ao") else tras)
             for k in ("o", "h", "lo", "c", "ao", "ah", "al", "ac")}  # fmt: skip
    nuevo["h"] = np.maximum(nuevo["h"], np.maximum(nuevo["o"], nuevo["c"]))
    nuevo["lo"] = np.minimum(nuevo["lo"], np.minimum(nuevo["o"], nuevo["c"]))
    nuevo["ah"] = np.maximum(nuevo["ah"], np.maximum(nuevo["ao"], nuevo["ac"]))
    nuevo["al"] = np.minimum(nuevo["al"], np.minimum(nuevo["ao"], nuevo["ac"]))
    return replace(m, barra=replace(b, **nuevo), memo={})


def detectar(m: Mercado, senal: np.ndarray, familia: int, pago: float) -> dict[str, Any]:
    """La cadena entera sobre una regla plantada, a un vencimiento de una barra: descubrimiento con
    la corrección de una matriz de `familia` pruebas (con todas las demás sin nada, Benjamini-
    Hochberg da q = p · familia) y, si es hipótesis, confirmación (corregida entre una)."""
    regla = bc.Regla("plantada", "plantada", "largo", None, "0" * 64, (m.tf,), FECHA_ANTIGUA, 0)
    activo = bc.Activo(
        m.simbolo, {m.tf: m}, bc.SenalesDadas({("plantada", m.simbolo, m.tf): senal})
    )
    fila = {"regla": "plantada", "tf": m.tf, "vencimiento": 1}
    d = bc.descubrir_activo(activo, {"plantada": regla}, [fila], pago)["filas"][0]
    med = d["medida"]
    q = min(1.0, med["p"] * familia)
    hipotesis = bool(q < bc.ALFA and d["estable"] and med["acierto"] > med["exigido"])
    p_conf = None
    if hipotesis:
        c = bc.confirmar_activo(activo, {"plantada": regla}, [fila], pago)["filas"][0]
        p_conf = c["confirmacion"]["p"]
    return {
        "n": med["n"],
        "acierto": med["acierto"],
        "p_descubrimiento": med["p"],
        "hipotesis": hipotesis,
        "p_confirmacion": p_conf,
        "detectada": bool(hipotesis and p_conf is not None and p_conf < bc.ALFA),
    }
