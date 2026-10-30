"""Comparación de Forja con el oráculo de la nota 86 (ADR-0011). La usan la prueba y la
exploración manual (`uv run python -m tests.oraculo.comparar`)."""

import gzip
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pyarrow as pa

from core.data.almacen import Almacen
from core.data.ficha import fichas_ejemplo
from core.engine.mercado import construir
from core.engine.motor import Config, ejecutar
from core.flujos.descarga import PREFIJO_NOTA
from core.graph.migrar import cargar_fichero

RAIZ = Path(__file__).resolve().parents[2]
FIXTURES = RAIZ / "tests" / "fixtures"
REGLAS = {
    "T12_XAUUSD": ("XAUUSD", "M15"),
    "T34_XAUUSD": ("XAUUSD", "H1"),
    "T13_EURUSD": ("EURUSD", "M15"),
}
# Sin slippage (el oráculo no tiene) y con capital de sobra para que el margen no limite.
CONFIG = Config(capital=1e12, slippage_valor=0.0)


@dataclass
class Comparacion:
    regla: str
    oraculo: int
    forja: int
    coinciden: int
    solo_oraculo: list[int]
    solo_forja: list[int]
    distintas: list[tuple[int, str]]


def leer_oraculo(regla: str) -> dict[str, np.ndarray]:
    with gzip.open(FIXTURES / "oraculo" / f"{regla}.csv.gz", "rt", encoding="ascii") as f:
        cab = f.readline().strip().split(",")
        datos = np.loadtxt(f, delimiter=",", ndmin=2)
    return {c: datos[:, k] for k, c in enumerate(cab)}


def ejecutar_forja(regla: str, almacen: Almacen) -> pa.Table:
    simbolo, tf = REGLAS[regla]
    # Los datos del vault, los mismos que usó el motor de referencia: nunca un dataset
    # descargado después (en M1, con otra procedencia), aunque sea más reciente.
    ds = max(
        (
            m
            for m in almacen.listar()
            if simbolo in m.simbolos
            and m.fuente == "dukascopy"
            and not (m.nota or "").startswith(PREFIJO_NOTA)
        ),
        key=lambda m: m.creado,
    )
    tabla = almacen.leer(ds.dataset_id, simbolo, "M15")
    # El oráculo hace un cruce interior de bid y ask: sin las barras que no tienen ask.
    tabla = tabla.filter(tabla.column("ask_open").is_valid())
    m = construir(tabla, "M15", tf, fichas_ejemplo()[simbolo], dataset_id=ds.dataset_id)
    grafo = cargar_fichero(FIXTURES / "grafos" / "oraculo" / f"{regla}.json")
    ops = ejecutar(grafo, m, CONFIG).operaciones
    unidades = ops.column("lotes").to_numpy() * fichas_ejemplo()[simbolo].contrato
    pct = ops.column("neto").to_numpy() / (unidades * ops.column("precio_entrada").to_numpy()) * 100
    return ops.append_column("pct", pa.array(pct))


def comparar(regla: str, almacen: Almacen, rtol: float = 1e-9) -> Comparacion:
    o = leer_oraculo(regla)
    f = ejecutar_forja(regla, almacen)
    fe = f.column("entrada_ts").to_numpy()
    oe = o["ent_ts"].astype(np.int64)
    en_forja = {int(t): k for k, t in enumerate(fe)}
    en_oraculo = {int(t): k for k, t in enumerate(oe)}
    coinciden = 0
    distintas: list[tuple[int, str]] = []
    motivos = {0: "tiempo", 1: "stop", 2: "objetivo"}
    for t, i in en_oraculo.items():
        k = en_forja.get(t)
        if k is None:
            continue
        columnas = ("direccion", "precio_entrada", "salida_ts", "precio_salida", "motivo", "pct")
        fila = {c: f.column(c)[k].as_py() for c in (*columnas, "noches")}
        problemas = []
        if fila["direccion"] != int(o["dir"][i]):
            problemas.append("dirección")
        if not np.isclose(fila["precio_entrada"], o["px"][i], rtol=rtol, atol=0):
            problemas.append(f"entrada {fila['precio_entrada']!r} vs {o['px'][i]!r}")
        if fila["salida_ts"] != int(o["sal_ts"][i]):
            problemas.append("ts de salida")
        if not np.isclose(fila["precio_salida"], o["xp"][i], rtol=rtol, atol=0):
            problemas.append(f"salida {fila['precio_salida']!r} vs {o['xp'][i]!r}")
        if fila["motivo"] != motivos[int(o["motivo"][i])]:
            problemas.append(f"motivo {fila['motivo']} vs {motivos[int(o['motivo'][i])]}")
        if not np.isclose(fila["pct"], o["pct"][i], rtol=rtol, atol=1e-12):
            problemas.append(f"% {fila['pct']!r} vs {o['pct'][i]!r}")
        if problemas:
            distintas.append((t, "; ".join(problemas)))
        else:
            coinciden += 1
    return Comparacion(
        regla=regla,
        oraculo=len(oe),
        forja=len(fe),
        coinciden=coinciden,
        solo_oraculo=sorted(set(en_oraculo) - set(en_forja)),
        solo_forja=sorted(set(en_forja) - set(en_oraculo)),
        distintas=distintas,
    )


if __name__ == "__main__":
    from core.data.formato import ts_a_iso

    almacen = Almacen(RAIZ / "data_store")
    for regla in REGLAS:
        c = comparar(regla, almacen)
        print(
            f"{regla}: oráculo {c.oraculo}, Forja {c.forja}, coinciden {c.coinciden}, "
            f"solo oráculo {len(c.solo_oraculo)}, solo Forja {len(c.solo_forja)}, "
            f"distintas {len(c.distintas)}"
        )
        for t in c.solo_oraculo[:5]:
            print("   solo oráculo", ts_a_iso(t))
        for t in c.solo_forja[:5]:
            print("   solo Forja  ", ts_a_iso(t))
        for t, p in c.distintas[:5]:
            print("   distinta    ", ts_a_iso(t), p)
