"""La campaña binaria (plan de la fase 10, §3 y §4): los patrones de la campaña como contratos.

Funciones puras sobre un `Mercado` cortado antes del holdout; el flujo con el almacén y el registro
está en `core/flujos/binarias.py`.

- **Descubrimiento:** cada patrón, vencimiento y dirección, medido en el primer tramo (los contratos
  enteros dentro de él), con la estabilidad en tercios.
- **Corrección:** Benjamini-Hochberg sobre todo lo medido; una hipótesis es significativa, estable y
  con el acierto por encima de lo exigido.
- **Parejas:** dos hipótesis del mismo mercado, vencimiento y dirección, juntas (Y). Se forman solo
  con hipótesis del descubrimiento, así que su confirmación sigue siendo limpia.
- **Confirmación:** una medida por hipótesis (sola o pareja) en el tramo siguiente.
- **Cotización (contrato 3, fase 11):** no cuentan los contratos que entran o vencen en una barra de
  spread anómalo (`core/binarias/cotizacion.py`).
"""

from dataclasses import asdict, dataclass, field
from itertools import combinations
from typing import Any

import numpy as np

from core.binarias import (
    CONTRATO_3,
    CONTRATO_4,
    MedidaBinaria,
    estable,
    hora_de_entrada,
    medir,
    medir_v4,
    resultados,
    tramo_de_contratos,
)
from core.campana.medir import Tramos
from core.campana.patrones import PatronCampana
from core.engine.mercado import Mercado
from core.quantlab.mercado import benjamini_hochberg

ALFA = 0.05
SEP = " + "  # entre los patrones de una pareja


@dataclass
class FilaBinaria:
    seccion: str
    patron: str  # en una pareja, los dos con SEP
    vencimiento: int
    direccion: int
    medida: MedidaBinaria
    estable: bool
    claves: list[str] = field(default_factory=list)  # las claves de los patrones que la forman
    hipotesis: bool = False

    def a_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["medida"] = self.medida.a_dict()
        return d


def _desc(m: Mercado, t: Tramos, vencimiento: int) -> np.ndarray:
    return tramo_de_contratos(m, t.descubrimiento, t.frontera_ns, True, vencimiento)


def _conf(m: Mercado, t: Tramos, vencimiento: int) -> np.ndarray:
    return tramo_de_contratos(m, t.confirmacion, t.frontera_ns, False, vencimiento)


def descubrir(
    m: Mercado,
    pats: list[PatronCampana],
    t: Tramos,
    sen: dict[str, np.ndarray],
    vencimientos: tuple[int, ...],
    pago: float,
    direcciones: tuple[int, ...] = (1, -1),
    contrato: str = CONTRATO_3,
) -> list[FilaBinaria]:
    """Con el contrato 3 (por defecto) se miden los dos lados de cada señal. Con el 4, la tasa base
    es por hora y no hay huecos; y `direcciones` deja medir solo el lado de la señal del banco
    (su inversa no es una regla publicada)."""
    out: list[FilaBinaria] = []
    v4 = contrato == CONTRATO_4
    hora = hora_de_entrada(m) if v4 else None
    for v in vencimientos:
        r = resultados(m, v, sin_anomalas=True, sin_huecos=v4)
        tramo = _desc(m, t, v)
        for p in pats:
            for d in direcciones:
                med = (medir_v4(r, sen[p.clave], d, pago, tramo, hora) if hora is not None
                       else medir(r, sen[p.clave], d, pago, tramo))  # fmt: skip
                if med.n == 0:
                    continue
                fijo = estable(r, sen[p.clave], d, pago, tramo, hora)
                out.append(FilaBinaria(p.seccion, p.nombre, v, d, med, fijo, [p.clave]))
    return out


def corregir(filas: list[FilaBinaria], alfa: float = ALFA) -> None:
    if not filas:
        return
    q = benjamini_hochberg(np.array([f.medida.p for f in filas], dtype=float))
    for f, qq in zip(filas, q, strict=True):
        f.medida.q = float(qq)
        f.hipotesis = bool(qq < alfa and f.estable and f.medida.acierto > f.medida.exigido)


def parejas(
    m: Mercado,
    hipotesis: list[FilaBinaria],
    t: Tramos,
    sen: dict[str, np.ndarray],
    pago: float,
    contrato: str = CONTRATO_3,
) -> list[FilaBinaria]:
    """Las parejas de hipótesis (solas) del mismo vencimiento y dirección, medidas en el
    descubrimiento."""
    out: list[FilaBinaria] = []
    v4 = contrato == CONTRATO_4
    hora = hora_de_entrada(m) if v4 else None
    grupos: dict[tuple[int, int], list[FilaBinaria]] = {}
    for h in hipotesis:
        if len(h.claves) == 1:
            grupos.setdefault((h.vencimiento, h.direccion), []).append(h)
    for (v, d), lista in sorted(grupos.items()):
        r = resultados(m, v, sin_anomalas=True, sin_huecos=v4)
        tramo = _desc(m, t, v)
        for a, b in combinations(sorted(lista, key=lambda x: x.claves[0]), 2):
            s = sen[a.claves[0]] & sen[b.claves[0]]
            med = (medir_v4(r, s, d, pago, tramo, hora) if hora is not None
                   else medir(r, s, d, pago, tramo))  # fmt: skip
            if med.n == 0:
                continue
            out.append(FilaBinaria(f"{a.seccion}{SEP}{b.seccion}", f"{a.patron}{SEP}{b.patron}", v,
                                   d, med, estable(r, s, d, pago, tramo, hora),
                                   [a.claves[0], b.claves[0]]))  # fmt: skip
    return out


def senal_de(fila: FilaBinaria, sen: dict[str, np.ndarray]) -> np.ndarray:
    s = sen[fila.claves[0]].copy()
    for c in fila.claves[1:]:
        s &= sen[c]
    return s


def confirmar(
    m: Mercado,
    fila: FilaBinaria,
    t: Tramos,
    sen: dict[str, np.ndarray],
    pago: float,
    contrato: str = CONTRATO_3,
) -> MedidaBinaria:
    """La medida única de una hipótesis en el tramo de confirmación, con el contrato dado."""
    tramo = _conf(m, t, fila.vencimiento)
    if contrato == CONTRATO_4:
        r = resultados(m, fila.vencimiento, sin_anomalas=True, sin_huecos=True)
        return medir_v4(r, senal_de(fila, sen), fila.direccion, pago, tramo, hora_de_entrada(m))
    r = resultados(m, fila.vencimiento, sin_anomalas=True)
    return medir(r, senal_de(fila, sen), fila.direccion, pago, tramo)


def corregir_confirmaciones(medidas: list[MedidaBinaria], alfa: float = ALFA) -> list[bool]:
    """Benjamini-Hochberg sobre las confirmaciones; confirmada: q < alfa (la prueba ya es frente a
    lo exigido, a una cola)."""
    if not medidas:
        return []
    q = benjamini_hochberg(np.array([x.p for x in medidas], dtype=float))
    for x, qq in zip(medidas, q, strict=True):
        x.q = float(qq)
    return [bool(x.q < alfa) for x in medidas]
