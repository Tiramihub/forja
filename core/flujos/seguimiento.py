"""El seguimiento hacia delante de una regla binaria (plan de la fase 11, §3, ADR-0057).

- **`nuevo_seguimiento`** congela una regla medida con `forja binaria` (su carpeta `binaria-…`) en
  el final de los datos del almacén, fija su prueba de Wald y lo anota en el registro antes de medir
  nada. Una regla se congela una sola vez por activo, temporalidad, vencimiento y pago: volver a
  congelarla más tarde sería empezar de cero cuando va mal.
- **`actualizar_seguimiento`** trae los días nuevos de Dukascopy (o de `fuente`, en las pruebas),
  los guarda en la carpeta del seguimiento (no en el almacén: un trozo suelto pasaría por el dataset
  más reciente del activo) y mide los contratos que **entran** después de la congelación, sin los
  de barras de spread anómalo. Cada actualización con datos nuevos queda en el registro (tramo
  «fresco»); con los mismos datos no cambia nada.
"""

import json
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

from core.binarias import (
    CONTRATO_3,
    RETRASO,
    contratos,
    equilibrio,
    resultados,
    resultados_degradados,
)
from core.binarias.seguimiento import ALFA, TOPE, Wald, estado, hipotesis_alternativa
from core.canonico import sha256_canonico
from core.data.almacen import Almacen
from core.data.ficha import fichas_ejemplo
from core.data.formato import ts_a_iso
from core.data.remuestreo import TF_NS
from core.engine.mercado import construir
from core.engine.motor import Config
from core.flujos.backtest import a_ns, costes_de, elegir_dataset, params_de
from core.flujos.binarias import senal_y_direccion
from core.flujos.quantlab import _escribir, _limpio
from core.graph.hash import hash_familia, hash_logica
from core.graph.migrar import cargar_fichero
from core.trials.registro import Prueba, Registro

PREFIJO = "seguimiento-"
CALENTAMIENTO_DIAS = 120  # historia antes de la congelación para los indicadores
Fuente = Callable[[str, date, date], pa.Table]  # símbolo, desde, hasta (exclusivo) -> M1


class SeguimientoYaExiste(ValueError):
    pass


@dataclass
class ResultadoSeguimiento:
    carpeta: Path
    datos: dict[str, Any]


def _identidad(hash_regla: str, simbolo: str, tf: str, v: int, pago: float) -> dict[str, Any]:
    return {"estrategia": hash_regla, "simbolo": simbolo, "tf": tf, "v": v, "pago": pago}


def seguimientos(almacen: Almacen) -> list[Path]:
    raiz = almacen.raiz / "resultados"
    return sorted(p for p in raiz.glob(f"{PREFIJO}*") if (p / "seguimiento.json").exists())


def _leer(carpeta: Path) -> dict[str, Any]:
    datos: dict[str, Any] = json.loads((carpeta / "seguimiento.json").read_text(encoding="utf-8"))
    return datos


def nuevo_seguimiento(
    carpeta_binaria: Path,
    *,
    almacen: Almacen,
    registro: Registro,
    alfa: float = ALFA,
    tope: int = TOPE,
) -> ResultadoSeguimiento:
    """Congela la regla. `alfa` (nivel de error) y `tope` (contratos máximos) se fijan aquí, por
    regla, y quedan en su prueba de Wald; por defecto, 0,05 y 800 como siempre."""
    origen = Path(carpeta_binaria).resolve()
    b = json.loads((origen / "binaria.json").read_text(encoding="utf-8"))
    if b.get("contrato", "3") != "3":
        raise ValueError(
            "el seguimiento mide con el contrato 3: una regla medida con el contrato "
            f"{b['contrato']} no se congela todavía. Se habilita cuando haya candidatas del banco "
            "y se decida entonces lo exigido de la prueba de Wald"
        )
    if not 0.0 < alfa < 1.0 or tope < 1:
        raise ValueError("el nivel de error va entre 0 y 1 y el tope es de al menos 1 contrato")
    g = cargar_fichero(origen / "estrategia.json")
    s, tf, v, pago, d = b["simbolo"], b["tf"], b["vencimiento"], b["pago"], b["direccion"]
    ident = _identidad(hash_logica(g), s, tf, v, pago)
    for otra in seguimientos(almacen):
        if _leer(otra)["identidad"] == ident:
            raise SeguimientoYaExiste(
                f"esta regla ya se sigue en {otra.name}: no se congela otra vez"
            )
    ds = elegir_dataset(almacen, s, None)
    tf_base = almacen.tf_base(ds, s)
    ts = almacen.leer(ds.dataset_id, s, tf_base).column("ts").to_numpy()
    congelado = int(ts[-1]) + TF_NS[tf_base]  # el final de la última barra del almacén
    base = b["medidas"]["todo"]["base"]
    p0 = max(equilibrio(pago), base if base is not None else 0.0)
    w = Wald(p0, hipotesis_alternativa(p0), alfa=alfa, tope=tope)
    rel = Path("resultados") / f"{PREFIJO}{sha256_canonico(ident)[:16]}"
    carpeta = almacen.raiz / rel
    carpeta.mkdir(parents=True, exist_ok=True)
    (carpeta / "estrategia.json").write_text(
        g.model_dump_json(indent=2, exclude_none=True) + "\n", encoding="utf-8"
    )
    datos = _limpio(
        {
            "modo": "seguimiento",
            "identidad": ident,
            "simbolo": s,
            "tf": tf,
            "vencimiento": v,
            "pago": pago,
            "direccion": d,
            "origen": origen.name,
            "dataset_historia": ds.dataset_id,
            "tf_base": tf_base,
            "congelado": ts_a_iso(congelado),
            "creado": datetime.now(UTC).isoformat(timespec="seconds"),
            "wald": w.a_dict(),
            "estado": estado(w, np.array([], bool)).a_dict(),
            "contratos": [],
            "anomalos": 0,
            "datos_hasta": ts_a_iso(congelado),
        }
    )
    _escribir(carpeta, "seguimiento.json", datos)
    _anotar(registro, g, datos, rel, ficha_de(s))
    return ResultadoSeguimiento(carpeta, datos)


def ficha_de(simbolo: str) -> Any:
    return fichas_ejemplo()[simbolo]


def _anotar(registro: Registro, g: Any, datos: dict[str, Any], rel: Path, ficha: Any) -> None:
    e = datos["estado"]
    registro.registrar(
        Prueba(
            hash_logica=hash_logica(g),
            hash_familia=hash_familia(g),
            dataset_id=rel.name,  # los datos nuevos viven en la carpeta del seguimiento
            simbolo=datos["simbolo"],
            timeframe=datos["tf"],
            tramo="fresco",
            desde=datos["congelado"],
            hasta=datos["datos_hasta"],
            tipo="quantlab",
            cuenta_seleccion=False,  # la prueba se fijó al congelar: mirarla no es elegir
            params=params_de(g)
            | {"binaria.vencimiento": datos["vencimiento"], "binaria.pago": datos["pago"]},
            costes_hash=costes_de(ficha, Config()).hash,
            semilla=0,
            metricas=_limpio(
                {
                    "n": e["n"],
                    "aciertos": e["aciertos"],
                    "llr": e["llr"],
                    "veredicto": e["veredicto"],
                }
            ),
            manifiesto_ruta=(rel / "seguimiento.json").as_posix(),
        )
    )


def fuente_dukascopy(raiz_almacen: Path) -> Fuente:
    """Las velas M1 de Dukascopy (bid y ask) de un rango de días, con la caché de las descargas."""
    from core.data.descargar import catalogo
    from core.data.descargar import dukascopy as desc

    def bajar(simbolo: str, desde: date, hasta: date) -> pa.Table:
        m = catalogo.buscar(catalogo.cargar(), simbolo, "dukascopy")
        d = desc.Descargador(
            m.codigo,
            raiz_almacen / "descargas",
            escala_esperada=m.escala,
            opciones=desc.Opciones(saltar_sabados=True),
        )
        tabla: pa.Table = d.descargar(desde, hasta).tabla
        return tabla

    return bajar


def actualizar_seguimiento(
    carpeta: Path,
    *,
    almacen: Almacen,
    registro: Registro,
    fuente: Fuente | None = None,
    hasta: date | None = None,
) -> ResultadoSeguimiento:
    carpeta = Path(carpeta).resolve()
    rel = carpeta.relative_to(almacen.raiz.resolve())
    datos = _leer(carpeta)
    g = cargar_fichero(carpeta / "estrategia.json")
    s, tf, v = datos["simbolo"], datos["tf"], datos["vencimiento"]
    congelado = a_ns(datos["congelado"])
    ruta_nuevos = carpeta / "nuevos.parquet"
    hist = almacen.leer(datos["dataset_historia"], s, datos["tf_base"])
    previos = pq.read_table(ruta_nuevos) if ruta_nuevos.exists() else hist.slice(0, 0)
    fin = hasta or datetime.now(UTC).date()
    ultimo = int(previos.column("ts").to_numpy()[-1]) if previos.num_rows else congelado - 1
    desde = datetime.fromtimestamp(ultimo / 1e9, UTC).date()  # el último día, otra vez (completo)
    if desde < fin:
        bajado = (fuente or fuente_dukascopy(almacen.raiz))(s, desde, fin)
        nuevos = _juntar(previos, _alinear(bajado, hist.schema), congelado)
        pq.write_table(nuevos, ruta_nuevos)
    else:
        nuevos = previos
    ts_h = hist.column("ts").to_numpy()
    inicio = congelado - CALENTAMIENTO_DIAS * 86_400 * 10**9
    tabla = pa.concat_tables([hist.filter(pa.array(ts_h >= inicio)), nuevos])
    ficha = ficha_de(s)
    m = construir(tabla, datos["tf_base"], tf, ficha, divisa_cuenta=ficha.divisa_beneficio)
    senal, d = senal_y_direccion(g, m)
    if d != datos["direccion"]:
        raise ValueError("la dirección de la regla no es la que se congeló")
    ts = m.barra.ts
    despues = np.r_[ts[1:] >= congelado, False]  # el contrato entra en la apertura de t + 1
    r = resultados(m, v, sin_anomalas=True)
    r_todo = resultados(m, v)
    sel = np.flatnonzero(contratos(senal, despues & r.valido, v))
    gana = (r.gana_largo if d > 0 else r.gana_corto)[sel]
    todos = contratos(senal, despues & r_todo.valido, v)
    anomalos = int((todos & r_todo.anomalo).sum()) if r_todo.anomalo is not None else 0
    w = Wald(**{k: datos["wald"][k] for k in ("p0", "p1", "alfa", "beta", "tope")})
    e = estado(w, gana)
    datos["contratos"] = [
        {"senal": ts_a_iso(int(ts[t])), "entra": ts_a_iso(int(ts[t + 1])),
         "vence": ts_a_iso(int(ts[r.fin[t]])), "gana": bool(x)}
        for t, x in zip(sel, gana, strict=True)
    ]  # fmt: skip
    # Fase 19 (ADR-0066): los mismos contratos con ejecución degradada (1 min tarde y medio
    # diferencial en contra), descriptivo; el Wald sigue con el precio exacto. Pide M1 de base.
    if datos["tf_base"] == "M1":
        rd = resultados_degradados(m, v, CONTRATO_3)
        gd = (rd.gana_largo if d > 0 else rd.gana_corto)[sel]
        ok = rd.valido[sel]
        for c, x, o in zip(datos["contratos"], gd, ok, strict=True):
            c["gana_degradada"] = bool(x) if o else None
        n_d = int(ok.sum())
        datos["degradada"] = {"retraso_min": RETRASO, "medio_diferencial": True, "n": n_d,
                              "aciertos": int(gd[ok].sum()),
                              "acierto": float(gd[ok].mean()) if n_d else None}  # fmt: skip
    datos["anomalos"] = anomalos
    datos["estado"] = e.a_dict()
    datos["datos_hasta"] = ts_a_iso(int(ts[-1]) + TF_NS[tf]) if len(ts) else datos["congelado"]
    datos["actualizado"] = datetime.now(UTC).isoformat(timespec="seconds")
    datos = _limpio(datos)
    _escribir(carpeta, "seguimiento.json", datos)
    _anotar(registro, g, datos, rel, ficha)
    return ResultadoSeguimiento(carpeta, datos)


def _alinear(t: pa.Table, esquema: pa.Schema) -> pa.Table:
    """Las columnas del almacén, en su orden y tipo; las que no trae lo bajado, vacías."""
    cols = [
        t.column(f.name).cast(f.type) if f.name in t.column_names else pa.nulls(t.num_rows, f.type)
        for f in esquema
    ]
    return pa.Table.from_arrays(cols, schema=esquema)


def _juntar(previos: pa.Table, bajado: pa.Table, congelado: int) -> pa.Table:
    """Las barras posteriores a la congelación, sin repetidas (lo bajado manda)."""
    ts_b = bajado.column("ts").to_numpy()
    bajado = bajado.filter(pa.array(ts_b >= congelado))
    if previos.num_rows:
        ts_p = previos.column("ts").to_numpy()
        nuevas = set(bajado.column("ts").to_numpy().tolist())
        previos = previos.filter(pa.array([int(x) not in nuevas for x in ts_p]))
    t = pa.concat_tables([previos, bajado])
    orden = np.argsort(t.column("ts").to_numpy(), kind="stable")
    return t.take(pa.array(orden))
