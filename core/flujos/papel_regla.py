"""Papel hacia delante de una regla spot de un solo activo (ADR-0068; primero, el efecto lunes de
Bitcoin, `docs/papel-lunes/registro.md`).

- **La regla es su grafo** (congelado en la carpeta). Las operaciones las da el motor de Forja con
  los costes de la ficha y un diferencial relativo fijo (Binance no da precio de compra).
- **Referencia (ADR-0005, regla de un solo lado):** el resto de días con la misma operación de un
  día (apertura a apertura) y el mismo coste, en el mismo tramo.
- **Veredicto:** t de Welch a una cola (operaciones > resto de días), solo cuando hay
  `miradas[i]` operaciones, con su `alfa`.
- **Datos:** velas D1 cerradas de Binance, guardadas en la carpeta; una vela revisada lo para
  (la misma comprobación que el papel de cartera).
"""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq
from scipy import stats

from core.canonico import sha256_canonico
from core.data.almacen import Almacen
from core.data.ficha import fichas_ejemplo
from core.data.formato import ts_a_iso
from core.engine.mercado import construir
from core.engine.motor import Config, ejecutar
from core.flujos.backtest import costes_de, params_de
from core.flujos.papel_cartera import Bajar, PapelYaExiste, _bajar_binance, _juntar
from core.flujos.quantlab import _escribir, _limpio
from core.graph.esquema import Grafo
from core.graph.hash import hash_familia, hash_logica
from core.graph.migrar import cargar
from core.trials.registro import Prueba, Registro

PREFIJO = "papel-regla-"
DIA_NS = 86_400 * 10**9
SPREAD_RELATIVO = 1e-4  # el de `forja papel`
CALENTAMIENTO_DIAS = 14


def _primer_lunes(despues: datetime) -> datetime:
    d = (despues + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
    while d.weekday() != 0:
        d += timedelta(days=1)
    return d


def nuevo_papel_regla(
    almacen: Almacen,
    registro: Registro,
    grafo: Grafo,
    simbolo: str,
    *,
    siete_dias: bool = True,
    miradas: tuple[int, ...] = (52, 104),
    alfas: tuple[float, ...] = (0.01, 0.04),
    ahora: datetime | None = None,
) -> Path:
    """Congela la regla, el activo y el primer lunes medido (el siguiente a hoy); al registro antes
    de medir nada."""
    hoy = ahora or datetime.now(UTC)
    inicio = _primer_lunes(hoy)
    ident = {
        "logica": hash_logica(grafo),
        "simbolo": simbolo,
        "siete_dias": siete_dias,
        "miradas": list(miradas),
        "alfas": list(alfas),
        "inicio": inicio.isoformat(),
    }
    rel = Path("resultados") / f"{PREFIJO}{sha256_canonico(ident)[:16]}"
    carpeta = almacen.raiz / rel
    if (carpeta / "papel.json").exists():
        raise PapelYaExiste(f"ya existe: {carpeta}")
    carpeta.mkdir(parents=True, exist_ok=True)
    (carpeta / "estrategia.json").write_text(
        grafo.model_dump_json(indent=2, exclude_none=True) + "\n", encoding="utf-8"
    )
    datos = _limpio({"modo": "papel_regla", **ident, "creado": hoy.isoformat(timespec="seconds"),
                     "operaciones": [], "veredictos": [], "estado": "en_curso"})  # fmt: skip
    _escribir(carpeta, "papel.json", datos)
    _anotar(registro, grafo, datos, rel)
    return carpeta


def _anotar(registro: Registro, g: Grafo, datos: dict[str, Any], rel: Path) -> None:
    ops = datos["operaciones"]
    ficha = fichas_ejemplo()[datos["simbolo"]]
    registro.registrar(Prueba(
        hash_logica=hash_logica(g), hash_familia=hash_familia(g), dataset_id=rel.name,
        simbolo=datos["simbolo"], timeframe="D1", tramo="fresco", desde=datos["inicio"],
        hasta=ops[-1]["sale"] if ops else datos["inicio"], tipo="quantlab", cuenta_seleccion=False,
        params=params_de(g) | {"papel.siete_dias": datos["siete_dias"]},
        costes_hash=costes_de(ficha, Config()).hash, semilla=0,
        metricas=_limpio({"operaciones": len(ops), "estado": datos["estado"],
                          "veredictos": datos["veredictos"]}),
        manifiesto_ruta=(rel / "papel.json").as_posix(),
    ))  # fmt: skip


def medir(
    tabla: pa.Table, g: Grafo, simbolo: str, siete_dias: bool, desde_ns: int
) -> dict[str, Any]:
    """Las operaciones netas de la regla que entran desde `desde_ns` y el resto de días (apertura a
    apertura, mismo coste) en el mismo tramo."""
    ficha = fichas_ejemplo()[simbolo]
    precio = float(np.median(tabla.column("close").to_numpy()))
    sp = max(1.0, round(precio * SPREAD_RELATIVO / ficha.punto))
    m = construir(tabla, "D1", "D1", ficha, divisa_cuenta=ficha.divisa_beneficio,
                  spread_puntos=sp, siete_dias=siete_dias)  # fmt: skip
    r = ejecutar(g, m, Config())
    op = r.operaciones
    filas = []
    if op.num_rows:
        col = {c: op.column(c).to_numpy() for c in op.column_names}
        for i in range(op.num_rows):
            if int(col["entrada_ts"][i]) < desde_ns:
                continue
            pe, ps = float(col["precio_entrada"][i]), float(col["precio_salida"][i])
            bruto = float(col["direccion"][i]) * (ps - pe) / pe
            coste = float(col["comision"][i] - col["swap"][i]) / (pe * float(col["lotes"][i])
                                                                   * ficha.contrato)  # fmt: skip
            filas.append({"entra": ts_a_iso(int(col["entrada_ts"][i])),
                          "sale": ts_a_iso(int(col["salida_ts"][i])), "bruto": bruto,
                          "neto": bruto - coste, "coste": coste})  # fmt: skip
    o, ts = m.barra.o, m.barra.ts
    r_dia = np.r_[o[1:] / o[:-1] - 1.0, np.nan]
    entradas = {f["entra"] for f in filas}
    coste_med = float(np.mean([f["coste"] for f in filas])) if filas else 0.0
    resto = [(int(ts[k]), float(r_dia[k]) - coste_med) for k in range(len(ts))
             if ts[k] >= desde_ns and np.isfinite(r_dia[k])
             and ts_a_iso(int(ts[k])) not in entradas]  # fmt: skip
    return {"operaciones": filas, "resto": resto}


def actualizar_papel_regla(
    carpeta: Path,
    almacen: Almacen,
    registro: Registro,
    *,
    bajar: Bajar = _bajar_binance,
    ahora: datetime | None = None,
) -> dict[str, Any]:
    """Pone el papel al día con las velas D1 cerradas hasta `ahora` y, si toca, el veredicto.
    Idempotente: con los mismos datos no cambia nada ni suma pruebas."""
    carpeta = Path(carpeta).resolve()
    rel = carpeta.relative_to(almacen.raiz.resolve())
    datos = json.loads((carpeta / "papel.json").read_text(encoding="utf-8"))
    s = datos["simbolo"]
    inicio = datetime.fromisoformat(datos["inicio"])
    hoy = ahora or datetime.now(UTC)
    desde_ms = int((inicio - timedelta(days=CALENTAMIENTO_DIAS)).timestamp() * 1000)
    (carpeta / "barras").mkdir(exist_ok=True)
    t = _juntar(carpeta, s, bajar(s, "D1", desde_ms, int(hoy.timestamp() * 1000)))
    pq.write_table(t, carpeta / "barras" / f"{s}.parquet")
    g = cargar((carpeta / "estrategia.json").read_text(encoding="utf-8"))
    previas = len(datos["operaciones"])
    res = medir(t, g, s, bool(datos["siete_dias"]), int(inicio.timestamp() * 1e9))
    ops, resto = res["operaciones"], res["resto"]
    netos = np.array([f["neto"] for f in ops])
    veredictos = []
    for mir, alfa in zip(datos["miradas"], datos["alfas"], strict=True):
        if len(netos) >= mir:
            sub = netos[:mir]
            fin = ops[mir - 1]["sale"]
            fin_ns = int(datetime.fromisoformat(fin.replace("Z", "+00:00")).timestamp() * 1e9)
            ref = np.array([x for ts_, x in resto if ts_ < fin_ns])  # el mismo tramo
            p = float(stats.ttest_ind(sub, ref, equal_var=False, alternative="greater").pvalue)
            veredictos.append({"operaciones": mir, "hasta": fin, "p": p, "alfa": alfa,
                               "media": float(sub.mean()), "media_resto": float(ref.mean()),
                               "verificada": p < alfa})  # fmt: skip
    datos["operaciones"] = _limpio(ops)
    datos["veredictos"] = veredictos
    if any(v["verificada"] for v in veredictos):
        datos["estado"] = "verificada"
    elif len(veredictos) == len(datos["miradas"]):
        datos["estado"] = "no_verificada"
    datos["acumulado"] = float(np.prod(1 + netos) - 1) if len(netos) else 0.0
    datos["media_resto"] = float(np.mean([x for _, x in resto])) if resto else None
    datos["datos_hasta"] = (
        ts_a_iso(int(t.column("ts").to_numpy()[-1]) + DIA_NS) if t.num_rows else None
    )
    datos["actualizado"] = hoy.isoformat(timespec="seconds")
    datos = _limpio(datos)
    _escribir(carpeta, "papel.json", datos)
    if len(ops) != previas:
        _anotar(registro, g, datos, rel)
    salida: dict[str, Any] = datos
    return salida
