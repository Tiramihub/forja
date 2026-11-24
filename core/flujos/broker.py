"""La comparación con el bróker de binarias (plan de la fase 11, §4, ADR-0057).

Forja **lee** el historial de operaciones que Adrián exporta de su bróker (un CSV) con un **mapa de
columnas** (JSON), porque cada bróker exporta a su manera. Nunca se conecta al bróker ni le pide
nada. Lo compara con el M1 de Dukascopy (bid y ask) en el mismo minuto:

- **Cotización:** la desviación del precio de entrada y de cierre del bróker frente al precio medio
  de Dukascopy al abrir ese minuto, en puntos básicos, y si cae dentro del rango del minuto.
- **Resultado:** si el contrato habría ganado igual con el precio medio de Dukascopy. Es una
  aproximación de un minuto: el bróker liquida al segundo.
- **Pago real** por activo y vencimiento (beneficio / importe de las ganadas).
- **Acierto propio** frente al punto de equilibrio del pago real, con la prueba binomial. Los
  empates (devolución) no cuentan.

Los activos «OTC» son cotizaciones del propio bróker (fines de semana, sobre todo): no tienen
referencia y se cuentan aparte. El historial no entra en el almacén como dataset (pasaría por el
dataset más reciente del activo): se guarda en `data_store/broker/`.
"""

import contextlib
import csv
import io
import json
import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import numpy as np
import pyarrow as pa
from scipy import stats

from core.binarias import MIN_CONTRATOS, equilibrio
from core.canonico import sha256_canonico
from core.data.almacen import Almacen
from core.data.descargar import ErrorDescarga
from core.flujos.quantlab import _escribir, _limpio

OBLIGATORIAS = ("apertura", "activo", "direccion", "importe")
LARGO = ("call", "up", "higher", "buy", "arriba", "sube", "compra", "alza")
CORTO = ("put", "down", "lower", "sell", "abajo", "baja", "venta")
Fuente = Callable[[str, date, date], pa.Table]


class MapaInvalido(ValueError):
    pass


@dataclass
class Mapa:
    """Cómo leer el CSV de un bróker. `columnas` lleva el nombre de cada campo en el CSV:
    obligatorios `apertura`, `activo`, `direccion` e `importe`; además `cierre` o `duracion`
    (con `unidad_duracion`: s o min), y `beneficio` (neto, o lo cobrado con `beneficio_bruto`) o
    `pago` (en % o en tanto por uno). Opcionales: `precio_entrada`, `precio_cierre` y
    `resultado`."""

    columnas: dict[str, str]
    formato_fecha: str = "%Y-%m-%d %H:%M:%S"
    zona: str = "UTC"
    separador: str = ","
    decimal: str = "."
    unidad_duracion: str = "s"
    beneficio_bruto: bool = False  # el beneficio incluye lo apostado (lo cobrado, no lo ganado)
    largo: tuple[str, ...] = LARGO
    corto: tuple[str, ...] = CORTO
    gana: tuple[str, ...] = ("win", "won", "ganada", "gana", "profit", "itm")
    pierde: tuple[str, ...] = ("loss", "lost", "perdida", "pierde", "otm")
    empate: tuple[str, ...] = ("draw", "tie", "refund", "empate", "devuelta")

    @classmethod
    def leer(cls, ruta: Path) -> Mapa:
        d = json.loads(Path(ruta).read_text(encoding="utf-8"))
        for k in ("largo", "corto", "gana", "pierde", "empate"):
            if k in d:
                d[k] = tuple(x.lower() for x in d[k])
        m = cls(**d)
        m.validar()
        return m

    def validar(self) -> None:
        c = self.columnas
        faltan = [k for k in OBLIGATORIAS if k not in c]
        if "cierre" not in c and "duracion" not in c:
            faltan.append("cierre o duracion")
        if "beneficio" not in c and "pago" not in c:
            faltan.append("beneficio o pago")
        if faltan:
            raise MapaInvalido(f"al mapa de columnas le faltan: {', '.join(faltan)}")
        if self.unidad_duracion not in ("s", "min"):
            raise MapaInvalido("unidad_duracion tiene que ser s o min")


@dataclass
class Operacion:
    apertura: datetime
    cierre: datetime
    activo: str  # normalizado: AUDNZD
    otc: bool
    direccion: int
    importe: float
    pago: float | None  # en tanto por uno
    resultado: str  # gana, pierde o empate
    precio_entrada: float | None
    precio_cierre: float | None

    @property
    def vencimiento_min(self) -> int:
        return round((self.cierre - self.apertura).total_seconds() / 60)


def _numero(texto: str, decimal: str) -> float | None:
    t = (texto or "").strip().replace(" ", "").replace(" ", "")
    if not t:
        return None
    t = t.replace("%", "").replace("$", "").replace("€", "")
    t = t.replace(".", "").replace(",", ".") if decimal == "," else t.replace(",", "")
    try:
        return float(t)
    except ValueError:
        return None


def normalizar_activo(texto: str) -> tuple[str, bool]:
    t = texto.upper()
    otc = "OTC" in t
    t = re.sub(r"\(?\bOTC\b\)?", "", t)
    return re.sub(r"[^A-Z]", "", t), otc


def leer_operaciones(texto: str, mapa: Mapa) -> tuple[list[Operacion], list[str]]:
    """Las operaciones del CSV y los avisos de las filas que no se pudieron leer."""
    c = mapa.columnas
    filas = list(csv.DictReader(io.StringIO(texto), delimiter=mapa.separador))
    if filas:
        faltan = [v for v in c.values() if v not in filas[0]]
        if faltan:
            raise MapaInvalido(f"el CSV no tiene las columnas: {', '.join(faltan)}")
    zona = ZoneInfo(mapa.zona)
    out: list[Operacion] = []
    avisos: list[str] = []
    for i, f in enumerate(filas, start=2):
        try:
            ap = datetime.strptime(f[c["apertura"]].strip(), mapa.formato_fecha).replace(
                tzinfo=zona
            )
            if "cierre" in c:
                ci = datetime.strptime(f[c["cierre"]].strip(), mapa.formato_fecha).replace(
                    tzinfo=zona
                )
            else:
                dur = _numero(f[c["duracion"]], mapa.decimal) or 0.0
                ci = ap + timedelta(seconds=dur * (60 if mapa.unidad_duracion == "min" else 1))
            d = f[c["direccion"]].strip().lower()
            direccion = 1 if d in mapa.largo else -1 if d in mapa.corto else 0
            if direccion == 0:
                raise ValueError(f"dirección desconocida «{d}»")
            importe = _numero(f[c["importe"]], mapa.decimal)
            if not importe or importe <= 0:
                raise ValueError("sin importe")
            beneficio = _numero(f[c["beneficio"]], mapa.decimal) if "beneficio" in c else None
            if beneficio is not None and mapa.beneficio_bruto:
                beneficio -= importe  # lo cobrado menos lo apostado: 0 si se devolvió
            if "resultado" in c:
                r = f[c["resultado"]].strip().lower()
                resultado = ("gana" if r in mapa.gana else "pierde" if r in mapa.pierde
                             else "empate" if r in mapa.empate else "")  # fmt: skip
                if not resultado:
                    raise ValueError(f"resultado desconocido «{r}»")
            elif beneficio is not None:
                resultado = "gana" if beneficio > 0 else "empate" if beneficio == 0 else "pierde"
            else:
                raise ValueError("sin resultado ni beneficio")
            pago = None
            if "pago" in c and (x := _numero(f[c["pago"]], mapa.decimal)) is not None:
                pago = x / 100 if x > 1.5 else x
            elif resultado == "gana" and beneficio is not None:
                pago = beneficio / importe
            activo, otc = normalizar_activo(f[c["activo"]])
            pe = _numero(f[c["precio_entrada"]], mapa.decimal) if "precio_entrada" in c else None
            pc = _numero(f[c["precio_cierre"]], mapa.decimal) if "precio_cierre" in c else None
            out.append(Operacion(ap.astimezone(UTC), ci.astimezone(UTC), activo, otc, direccion,
                                 importe, pago, resultado, pe, pc))  # fmt: skip
        except (KeyError, ValueError) as e:
            avisos.append(f"fila {i}: {e}")
    return out, avisos


def _minuto(dt: datetime) -> int:
    return int(dt.replace(second=0, microsecond=0).timestamp()) * 10**9


def _m1_de(almacen: Almacen, simbolo: str) -> pa.Table | None:
    ds = [m for m in almacen.listar() if simbolo in m.simbolos and "M1" in m.timeframes]
    if not ds:
        return None
    m = max(ds, key=lambda x: (x.creado, x.dataset_id))
    tabla: pa.Table = almacen.leer(m.dataset_id, simbolo, "M1")
    return tabla


def referencias(
    almacen: Almacen, ops: list[Operacion], fuente: Fuente | None
) -> dict[int, dict[str, float]]:
    """Por operación (su índice): el precio medio de Dukascopy al abrir el minuto de entrada y el
    de cierre, y el rango medio de cada minuto. Lo que no está en el almacén se pide a `fuente`."""
    out: dict[int, dict[str, float]] = {}
    por_activo: dict[str, list[int]] = {}
    for i, o in enumerate(ops):
        if not o.otc:
            por_activo.setdefault(o.activo, []).append(i)
    for activo, idx in por_activo.items():
        tablas = [t for t in [_m1_de(almacen, activo)] if t is not None]
        cubierto = int(tablas[0].column("ts").to_numpy()[-1]) if tablas else -1
        dias = sorted(
            d
            for d in {x for i in idx for x in (ops[i].apertura.date(), ops[i].cierre.date())}
            if _minuto(datetime(d.year, d.month, d.day, tzinfo=UTC)) > cubierto
        )
        if dias and fuente is not None:
            # Sin datos o sin red: esas operaciones se quedan sin referencia (se cuentan).
            with contextlib.suppress(KeyError, ValueError, OSError, ErrorDescarga):
                tablas.append(fuente(activo, dias[0], dias[-1] + timedelta(days=1)))
        if not tablas:
            continue
        ts = np.concatenate([t.column("ts").to_numpy() for t in tablas])
        col = {k: np.concatenate([np.asarray(t.column(k).to_numpy(zero_copy_only=False), float)
                                  for t in tablas])
               for k in ("open", "low", "high", "ask_open", "ask_low", "ask_high")}  # fmt: skip
        orden = np.argsort(ts, kind="stable")
        ts = ts[orden]
        col = {k: v[orden] for k, v in col.items()}
        medio = (col["open"] + col["ask_open"]) / 2
        bajo = (col["low"] + col["ask_low"]) / 2
        alto = (col["high"] + col["ask_high"]) / 2
        for i in idx:
            o = ops[i]
            ref: dict[str, float] = {}
            for nombre, dt in (("entrada", o.apertura), ("cierre", o.cierre)):
                k = int(np.searchsorted(ts, _minuto(dt)))
                if k < len(ts) and ts[k] == _minuto(dt) and np.isfinite(medio[k]):
                    ref[nombre], ref[f"{nombre}_bajo"], ref[f"{nombre}_alto"] = (
                        float(medio[k]), float(bajo[k]), float(alto[k]))  # fmt: skip
            if "entrada" in ref and "cierre" in ref:
                out[i] = ref
    return out


def _binomial(aciertos: int, n: int, exigido: float) -> float:
    if n < MIN_CONTRATOS:
        return 1.0
    return float(stats.binomtest(aciertos, n, exigido, alternative="greater").pvalue)


def comparar(ops: list[Operacion], refs: dict[int, dict[str, float]]) -> dict[str, Any]:
    desv: list[float] = []
    dentro = 0
    con_precio = 0
    coinciden = 0
    comparables = 0
    discrepan: list[dict[str, Any]] = []
    for i, o in enumerate(ops):
        r = refs.get(i)
        if r is None:
            continue
        for nombre, precio in (("entrada", o.precio_entrada), ("cierre", o.precio_cierre)):
            if precio is None:
                continue
            con_precio += 1
            desv.append(1e4 * (precio - r[nombre]) / r[nombre])
            holgura = 1e-5 * r[nombre]  # 0,1 pb: el redondeo del bróker a sus decimales
            dentro += int(r[f"{nombre}_bajo"] - holgura <= precio <= r[f"{nombre}_alto"] + holgura)
        if o.resultado == "empate":
            continue
        movimiento = (r["cierre"] - r["entrada"]) * o.direccion
        gana_ref = movimiento > 0
        comparables += 1
        if gana_ref == (o.resultado == "gana"):
            coinciden += 1
        else:
            discrepan.append(
                {
                    "apertura": o.apertura.isoformat(),
                    "activo": o.activo,
                    "broker": o.resultado,
                    "dukascopy": "gana" if gana_ref else "pierde",
                }
            )
    pagos: dict[str, list[float]] = {}
    for o in ops:
        if o.pago is not None:
            pagos.setdefault(f"{o.activo}{' OTC' if o.otc else ''} · {o.vencimiento_min} min",
                             []).append(o.pago)  # fmt: skip
    decididas = [o for o in ops if o.resultado != "empate"]
    ganadas = sum(o.resultado == "gana" for o in decididas)
    todos_pagos = [o.pago for o in ops if o.pago is not None]
    pago_mediano = float(np.median(todos_pagos)) if todos_pagos else None
    exigido = equilibrio(pago_mediano) if pago_mediano is not None else None
    d = np.asarray(desv, float)
    return {
        "operaciones": len(ops),
        "otc": sum(o.otc for o in ops),
        "con_referencia": len(refs),
        "cotizacion": {
            "precios": con_precio,
            "desviacion_mediana_pb": float(np.median(d)) if len(d) else None,
            "desviacion_abs_mediana_pb": float(np.median(np.abs(d))) if len(d) else None,
            "desviacion_p95_pb": float(np.percentile(np.abs(d), 95)) if len(d) else None,
            "dentro_del_minuto": dentro / con_precio if con_precio else None,
        },
        "resultado": {
            "comparables": comparables,
            "coinciden": coinciden / comparables if comparables else None,
            "discrepan": discrepan[:50],
        },
        "pago": {
            "mediano": pago_mediano,
            "por_activo": {
                k: {"n": len(v), "mediano": float(np.median(v))} for k, v in sorted(pagos.items())
            },
        },
        "acierto": {
            "n": len(decididas),
            "aciertos": ganadas,
            "acierto": ganadas / len(decididas) if decididas else None,
            "empates": len(ops) - len(decididas),
            "exigido": exigido,
            "p": _binomial(ganadas, len(decididas), exigido) if exigido is not None else 1.0,
        },
    }


def importar_historial(
    csv_ruta: Path,
    mapa_ruta: Path,
    *,
    almacen: Almacen,
    fuente: Fuente | None = None,
    regla: Path | None = None,
) -> tuple[Path, dict[str, Any]]:
    """Guarda el CSV y su mapa en `data_store/broker/<huella>/` y deja la comparación en
    `resultados/broker-<huella>/broker.json`. Con `regla` (la carpeta de la medida de una binaria),
    también cómo se ejecuta esa regla en el bróker (`ejecucion_regla`)."""
    crudo = Path(csv_ruta).read_bytes()
    texto = crudo.decode("utf-8-sig")
    mapa = Mapa.leer(mapa_ruta)
    huella = sha256_canonico({"csv": texto, "mapa": json.loads(Path(mapa_ruta).read_text("utf-8"))})
    guardado = almacen.raiz / "broker" / huella[:16]
    guardado.mkdir(parents=True, exist_ok=True)
    (guardado / "historial.csv").write_bytes(crudo)
    (guardado / "mapa.json").write_text(Path(mapa_ruta).read_text("utf-8"), encoding="utf-8")
    ops, avisos = leer_operaciones(texto, mapa)
    if not ops:
        raise MapaInvalido("no se pudo leer ninguna operación: " + "; ".join(avisos[:5]))
    refs = referencias(almacen, ops, fuente)
    datos = _limpio(
        {
            "modo": "broker",
            "huella": huella[:16],
            "fichero": Path(csv_ruta).name,
            "desde": min(o.apertura for o in ops).isoformat(),
            "hasta": max(o.apertura for o in ops).isoformat(),
            **comparar(ops, refs),
            **({"regla": ejecucion_regla(almacen, ops, regla, fuente)} if regla else {}),
            "avisos": avisos[:50],
        }
    )
    carpeta = almacen.raiz / "resultados" / f"broker-{huella[:16]}"
    carpeta.mkdir(parents=True, exist_ok=True)
    _escribir(carpeta, "broker.json", datos)
    return carpeta, datos


TOLERANCIA_S = 180  # una operación es de la regla si entra hasta 3 minutos después de su señal


def _m1_periodo(
    almacen: Almacen, simbolo: str, desde: date, hasta: date, fuente: Fuente | None
) -> pa.Table | None:
    """El M1 de `simbolo` de `desde` a `hasta` (incluidos): el del almacén y, lo que falte al final,
    de `fuente`. Ordenado y sin minutos repetidos."""
    tablas = [t for t in [_m1_de(almacen, simbolo)] if t is not None]
    cubierto = int(tablas[0].column("ts").to_numpy()[-1]) if tablas else -1
    fin_ns = _minuto(datetime(hasta.year, hasta.month, hasta.day, tzinfo=UTC) + timedelta(days=1))
    if cubierto < fin_ns and fuente is not None:
        ini = max(desde, datetime.fromtimestamp(max(cubierto, 0) / 1e9, UTC).date())
        with contextlib.suppress(KeyError, ValueError, OSError, ErrorDescarga):
            tablas.append(fuente(simbolo, ini, hasta + timedelta(days=1)))
    if not tablas:
        return None
    t = pa.concat_tables([x.select(tablas[0].column_names) for x in tablas])
    ts = t.column("ts").to_numpy()
    ini_ns = _minuto(datetime(desde.year, desde.month, desde.day, tzinfo=UTC) - timedelta(days=3))
    orden = np.argsort(ts, kind="stable")
    ts_o = ts[orden]
    unicos = np.r_[True, ts_o[1:] != ts_o[:-1]]
    sel = orden[unicos & (ts_o >= ini_ns) & (ts_o < fin_ns)]
    return t.take(pa.array(sel)) if len(sel) else None


def _cuantiles(x: list[float]) -> dict[str, float | None]:
    if not x:
        return {"mediana": None, "p90": None, "max": None}
    a = np.asarray(x, float)
    return {"mediana": float(np.median(a)), "p90": float(np.percentile(a, 90)),
            "max": float(a.max())}  # fmt: skip


def ejecucion_regla(
    almacen: Almacen, ops: list[Operacion], medida: Path, fuente: Fuente | None
) -> dict[str, Any]:
    """Cómo se ejecuta en el bróker una regla binaria ya medida (fase 19, ADR-0066).

    `medida` es la carpeta de su medida (`binaria.json` y `estrategia.json`). Con el M1 de
    Dukascopy del periodo del historial se calculan sus señales (la entrada es la apertura de la
    barra siguiente a la señal), y se casan con las operaciones del mismo activo y dirección que
    entran hasta `TOLERANCIA_S` segundos después. De las casadas se mide:
    - el retraso en segundos, y si la duración es la de la regla;
    - el precio de ejercicio frente al medio de Dukascopy al abrir ese minuto, en pips y **en contra
      de la apuesta** (positivo = peor), junto a medio diferencial de ese minuto;
    - el acierto en el bróker.
    Es una aproximación de un minuto: el bróker cotiza al segundo."""
    from core.binarias import encendidos
    from core.data.ficha import fichas_ejemplo
    from core.engine.mercado import construir
    from core.flujos.binarias import senal_y_direccion
    from core.graph.migrar import cargar_fichero

    medida = Path(medida)
    datos = json.loads((medida / "binaria.json").read_text(encoding="utf-8"))
    s, tf, v, d = datos["simbolo"], datos["tf"], int(datos["vencimiento"]), int(datos["direccion"])
    from core.data.remuestreo import TF_NS

    paso_min = TF_NS[tf] // (60 * 10**9)
    base: dict[str, Any] = {
        "medida": medida.name,
        "simbolo": s,
        "direccion": d,
        "vencimiento_min": v * paso_min,
        "tolerancia_s": TOLERANCIA_S,
    }
    mias = [o for o in ops if o.activo == s and not o.otc and o.direccion == d]
    vacio = {
        "senales": 0,
        "casadas": 0,
        "sin_casar": len(mias),
        "sin_operar": 0,
        "retraso_s": _cuantiles([]),
        "duracion_igual": None,
        "precio_ejercicio": {"n": 0},
        "acierto": {"n": 0, "aciertos": 0, "acierto": None},
    }
    if not mias:
        return base | vacio
    desde = min(o.apertura for o in mias).date()
    hasta = max(o.cierre for o in mias).date()
    tabla = _m1_periodo(almacen, s, desde, hasta, fuente)
    if tabla is None:
        return base | vacio | {"aviso": "sin datos M1 de Dukascopy para el periodo"}
    ficha = fichas_ejemplo()[s]
    m = construir(tabla, "M1", tf, ficha)
    g = cargar_fichero(medida / "estrategia.json")
    senal, _ = senal_y_direccion(g, m)
    t_on = np.flatnonzero(encendidos(senal))
    t_on = t_on[t_on + 1 < m.barra.n]
    entradas = m.barra.ts[t_on + 1].astype(np.int64)
    ini = _minuto(datetime(desde.year, desde.month, desde.day, tzinfo=UTC))
    fin = _minuto(datetime(hasta.year, hasta.month, hasta.day, tzinfo=UTC) + timedelta(days=1))
    entradas = entradas[(entradas >= ini) & (entradas < fin)]
    b = m.base
    ts_b = np.asarray(b.ts, np.int64)
    medio, medio_dif = b.mo(), (b.ao - b.o) / 2
    pip = ficha.punto * 10
    usadas: set[int] = set()
    retrasos: list[float] = []
    en_contra: list[float] = []
    mdif: list[float] = []
    duracion_ok = 0
    casadas: list[Operacion] = []
    for o in sorted(mias, key=lambda x: x.apertura):
        ns_o = int(o.apertura.timestamp() * 1e9)
        k = int(np.searchsorted(entradas, ns_o, side="right")) - 1
        if k < 0 or k in usadas or ns_o - int(entradas[k]) > TOLERANCIA_S * 10**9:
            continue
        usadas.add(k)
        casadas.append(o)
        retrasos.append((ns_o - int(entradas[k])) / 1e9)
        duracion_ok += int(o.vencimiento_min == v * paso_min)
        j = int(np.searchsorted(ts_b, _minuto(o.apertura)))
        if o.precio_entrada is not None and j < len(ts_b) and ts_b[j] == _minuto(o.apertura):
            en_contra.append(d * (o.precio_entrada - float(medio[j])) / pip)
            mdif.append(float(medio_dif[j]) / pip)
    decididas = [o for o in casadas if o.resultado != "empate"]
    ganadas = sum(o.resultado == "gana" for o in decididas)
    return base | {
        "senales": len(entradas),
        "casadas": len(casadas),
        "sin_casar": len(mias) - len(casadas),
        "sin_operar": len(entradas) - len(casadas),
        "retraso_s": _cuantiles(retrasos),
        "duracion_igual": duracion_ok / len(casadas) if casadas else None,
        "precio_ejercicio": {
            "n": len(en_contra),
            "en_contra_pips_mediana": float(np.median(en_contra)) if en_contra else None,
            "en_contra_pips_p90": float(np.percentile(en_contra, 90)) if en_contra else None,
            "medio_diferencial_pips_mediana": float(np.median(mdif)) if mdif else None,
        },
        "acierto": {
            "n": len(decididas),
            "aciertos": ganadas,
            "acierto": ganadas / len(decididas) if decididas else None,
        },
    }
