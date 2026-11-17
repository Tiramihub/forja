"""La campaña binaria sobre los grafos del banco (plan de la fase 15, §5, ADR-0061).

Funciones puras sobre mercados ya cortados antes del holdout; el flujo con el almacén, el registro y
los ficheros está en `core/flujos/banco_campana.py`.

- **Regla:** una fila de `docs/banco/grafos/_indice.json`: un grafo con una sola orden de un lado,
  su hash, sus temporalidades y su fecha de publicación. Se mide **solo en su lado** y siempre con
  el contrato 4 (tasa base por hora, sin huecos, sin barras anómalas).
- **Señales:** de un grafo (`SenalesDeGrafos`) o ya calculadas (`SenalesDadas`: matrices booleanas,
  para la calibración). La campaña solo sabe pedir `senal(regla, mercado)`.
- **Matriz:** para cada regla × activo × temporalidad × vencimiento, los contratos que tendría en el
  descubrimiento, contados **solo con las señales** (`validez` no mira ningún resultado). Las que no
  llegan al mínimo salen, con su motivo.
- **Descubrimiento y confirmación:** la partición, la estabilidad en tercios y las dos correcciones
  de Benjamini-Hochberg son las de la campaña anterior.
- **Fecha de publicación:** si la regla se publicó después de que empiece el tramo de confirmación
  del activo, su autor pudo afinarla con esos datos: la confirmación se marca contaminada y no
  cuenta. Es candidata en ese activo solo si el tramo posterior a su fecha (siempre anterior al
  holdout) tiene `MIN_POSTERIOR` contratos o más con acierto por encima de lo exigido.
"""

import json
import os
import re
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Protocol

import numpy as np

from core.binarias import (
    CONTRATO_4,
    Estratos,
    MedidaV4,
    Resultados,
    contratos,
    estable,
    estratos,
    medir_v4,
    resultados_de,
    tramo_de_contratos,
    validez,
)
from core.campana import medir as cm
from core.campana.medir import Tramos
from core.data.almacen import Almacen
from core.data.ficha import fichas_ejemplo
from core.data.formato import ts_a_iso
from core.data.remuestreo import TF_NS
from core.engine.mercado import Mercado, construir
from core.flujos.backtest import ErrorBacktest
from core.flujos.binarias import senal_y_direccion
from core.flujos.quantlab import _limpio
from core.graph.esquema import Grafo
from core.graph.hash import hash_logica
from core.quantlab.mercado import benjamini_hochberg
from core.validate.particion import recortar

MINIMO = 1500  # contratos en el descubrimiento para que una combinación se mida
MIN_POSTERIOR = 300  # contratos del tramo posterior a la publicación para ser candidata
ALFA = 0.05
CONTRATO = CONTRATO_4
LADOS = {"largo": 1, "corto": -1}
_SHA = re.compile(r"^[0-9a-f]{64}$")


class ErrorBanco(ValueError):
    pass


# --- Las reglas ---------------------------------------------------------------------------------


@dataclass(frozen=True)
class Regla:
    id: str
    ficha_id: str
    lado: str
    grafo: str | None  # ruta del grafo, relativa a la raíz; None si las señales vienen dadas
    hash: str
    temporalidades: tuple[str, ...]
    publicacion: str  # ISO, UTC
    publicacion_ns: int

    @property
    def direccion(self) -> int:
        return LADOS[self.lado]


def _a_ns(iso: Any, quien: str) -> tuple[str, int]:
    if not isinstance(iso, str):
        raise ErrorBanco(f"{quien}: falta la fecha de publicación")
    try:
        momento = datetime.fromisoformat(iso)
    except ValueError as e:
        raise ErrorBanco(f"{quien}: la fecha de publicación {iso!r} no es una fecha ISO") from e
    if momento.tzinfo is None:
        momento = momento.replace(tzinfo=UTC)
    momento = momento.astimezone(UTC)
    return ts_a_iso(int(momento.timestamp()) * 10**9), int(momento.timestamp()) * 10**9


def cargar_indice(ruta: Path, raiz: Path, *, verificar_hash: bool = True) -> list[Regla]:
    """Las reglas de `_indice.json`, validadas y por orden de id. Con `verificar_hash`, el hash de
    cada una tiene que ser el de la lógica de su grafo."""
    from core.graph.migrar import cargar_fichero

    try:
        datos = json.loads(Path(ruta).read_text(encoding="utf-8"))
        filas = datos["reglas"]
    except (OSError, ValueError, KeyError, TypeError) as e:
        raise ErrorBanco(f"no se puede leer el índice {ruta}: {e}") from e
    out: dict[str, Regla] = {}
    for f in filas:
        try:
            rid, lado, tfs = f["id"], f["lado"], f["temporalidades"]
            h, grafo_ruta = f["hash"], f["grafo"]
        except (KeyError, TypeError) as e:
            raise ErrorBanco(f"una regla del índice no tiene {e}") from e
        if not isinstance(rid, str) or not rid:
            raise ErrorBanco("una regla del índice no tiene id")
        if rid in out:
            raise ErrorBanco(f"{rid}: regla repetida en el índice")
        if lado not in LADOS:
            raise ErrorBanco(f"{rid}: el lado es largo o corto, no {lado!r}")
        if not isinstance(tfs, list) or not tfs or any(t not in TF_NS for t in tfs):
            raise ErrorBanco(f"{rid}: temporalidades no válidas ({tfs!r})")
        if not isinstance(h, str) or not _SHA.match(h):
            raise ErrorBanco(f"{rid}: el hash no es un sha256")
        iso, ns = _a_ns(f.get("fecha_publicacion"), rid)
        fichero = Path(raiz) / grafo_ruta
        if not fichero.is_file():
            raise ErrorBanco(f"{rid}: no existe el grafo {grafo_ruta}")
        if verificar_hash:
            try:
                calculado = hash_logica(cargar_fichero(fichero))
            except (OSError, ValueError) as e:
                raise ErrorBanco(f"{rid}: el grafo no se puede leer ({e})") from e
            if calculado != h:
                raise ErrorBanco(f"{rid}: el hash del índice no es el de la lógica del grafo")
        out[rid] = Regla(rid, str(f.get("ficha_id", rid)), lado, grafo_ruta, h, tuple(tfs), iso, ns)
    return [out[k] for k in sorted(out)]


class Senales(Protocol):
    def senal(self, regla: Regla, m: Mercado) -> np.ndarray: ...


class SenalesDeGrafos:
    """La señal de la orden del grafo de cada regla (como `forja binaria` la saca de una regla
    propia), comprobando que la orden es del lado del índice."""

    def __init__(self, reglas: list[Regla], raiz: Path) -> None:
        self._raiz = Path(raiz)
        self._rutas = {r.id: r.grafo for r in reglas}
        self._grafos: dict[str, Grafo] = {}

    def senal(self, regla: Regla, m: Mercado) -> np.ndarray:
        from core.graph.migrar import cargar_fichero

        if regla.id not in self._grafos:
            ruta = self._rutas.get(regla.id)
            if ruta is None:
                raise ErrorBanco(f"{regla.id}: no tiene grafo")
            self._grafos[regla.id] = cargar_fichero(self._raiz / ruta)
        try:
            senal, d = senal_y_direccion(self._grafos[regla.id], m)
        except ErrorBacktest as e:
            raise ErrorBanco(f"{regla.id}: {e}") from e
        if d != regla.direccion:
            raise ErrorBanco(f"{regla.id}: la orden del grafo no es del lado del índice")
        return senal


class SenalesDadas:
    """Señales ya calculadas: una matriz booleana por (regla, símbolo, temporalidad), de la longitud
    de las barras del mercado de la campaña (cortado en el holdout). Lo usa la calibración."""

    def __init__(self, datos: dict[tuple[str, str, str], np.ndarray]) -> None:
        self._datos = datos

    def senal(self, regla: Regla, m: Mercado) -> np.ndarray:
        clave = (regla.id, m.simbolo, m.tf)
        if clave not in self._datos:
            raise ErrorBanco(f"falta la señal de {clave}")
        s = np.asarray(self._datos[clave], bool)
        if s.shape != (m.barra.n,):
            raise ErrorBanco(
                f"la señal de {clave} no tiene la longitud del mercado "
                f"({s.shape[0] if s.ndim else 0} frente a {m.barra.n})"
            )
        return s


# --- El mercado de un activo --------------------------------------------------------------------


def construir_mercados(
    almacen: Almacen, simbolo: str, tfs: list[str], dataset_id: str, corte: str
) -> dict[str, Mercado]:
    """Los mercados de un activo, una vez por temporalidad, solo con lo anterior al corte del
    holdout. No toca el registro: el corte llega ya fijado."""
    ficha = fichas_ejemplo().get(simbolo)
    if ficha is None:
        raise ErrorBanco(f"no hay ficha de símbolo para {simbolo}")
    from core.flujos.backtest import a_ns, serie_conversion

    ds = almacen.manifiesto(dataset_id)
    tf_base = almacen.tf_base(ds, simbolo)
    tabla = almacen.leer(dataset_id, simbolo, tf_base)
    ts = tabla.column("ts").to_numpy()
    tabla = recortar(tabla, int(ts[0]), a_ns(corte), TF_NS[tf_base])
    if tabla.num_rows == 0:
        raise ErrorBanco(f"{simbolo}: no hay barras antes del corte del holdout")
    conversion = serie_conversion(almacen, ficha)
    return {
        tf: construir(tabla, tf_base, tf, ficha, conversion=conversion, dataset_id=dataset_id)
        for tf in tfs
    }


@dataclass
class Activo:
    """Un activo listo para medir: sus mercados, sus tramos y lo que se calcula una vez."""

    simbolo: str
    mercados: dict[str, Mercado]
    fuente: Senales
    reparto: float = cm.REPARTO
    _tramos: dict[str, Tramos] = field(default_factory=dict)
    _senales: dict[tuple[str, str], np.ndarray] = field(default_factory=dict)
    _resultados: dict[tuple[str, int], Resultados] = field(default_factory=dict)
    _horas: dict[str, Estratos] = field(default_factory=dict)

    def tramos(self, tf: str) -> Tramos:
        if tf not in self._tramos:
            self._tramos[tf] = cm.tramos(self.mercados[tf], self.reparto)
        return self._tramos[tf]

    def senal(self, regla: Regla, tf: str) -> np.ndarray:
        if (regla.id, tf) not in self._senales:
            self._senales[(regla.id, tf)] = self.fuente.senal(regla, self.mercados[tf])
        return self._senales[(regla.id, tf)]

    def resultados(self, tf: str, v: int) -> Resultados:
        if (tf, v) not in self._resultados:
            self._resultados[(tf, v)] = resultados_de(self.mercados[tf], v, CONTRATO)
        return self._resultados[(tf, v)]

    def hora(self, tf: str) -> Estratos:
        if tf not in self._horas:
            self._horas[tf] = estratos(self.mercados[tf])
        return self._horas[tf]

    def tramo_descubrimiento(self, tf: str, v: int) -> np.ndarray:
        t = self.tramos(tf)
        return tramo_de_contratos(self.mercados[tf], t.descubrimiento, t.frontera_ns, True, v)

    def tramo_confirmacion(self, tf: str, v: int) -> np.ndarray:
        t = self.tramos(tf)
        return tramo_de_contratos(self.mercados[tf], t.confirmacion, t.frontera_ns, False, v)

    def fechas(self, tf: str) -> dict[str, str | None]:
        m, t = self.mercados[tf], self.tramos(tf)
        idx = np.flatnonzero(t.descubrimiento)
        return {
            "desde": ts_a_iso(int(m.barra.ts[idx[0]])) if len(idx) else None,
            "frontera": ts_a_iso(t.frontera_ns),
            "hasta": ts_a_iso(int(m.barra.ts[-1])),
        }


# --- La matriz ----------------------------------------------------------------------------------


def contar_matriz(
    activo: Activo, reglas: list[Regla], vencimientos: tuple[int, ...], minimo: int = MINIMO
) -> list[dict[str, Any]]:
    """Las filas de la matriz de un activo. Cuenta contratos válidos con las señales y la validez
    del contrato (`validez`): no se calcula ningún resultado."""
    out: list[dict[str, Any]] = []
    for r in reglas:
        for tf in r.temporalidades:
            m = activo.mercados[tf]
            sen = activo.senal(r, tf)
            for v in vencimientos:
                valido, _, _ = validez(m, v, sin_anomalas=True, sin_huecos=True)
                n = int(contratos(sen, valido & activo.tramo_descubrimiento(tf, v), v).sum())
                mide = n >= minimo
                out.append(
                    {
                        "regla": r.id,
                        "simbolo": activo.simbolo,
                        "tf": tf,
                        "vencimiento": v,
                        "contratos": n,
                        "mide": mide,
                        "motivo": None
                        if mide
                        else f"menos de {minimo} contratos en el descubrimiento",
                    }
                )
    return sorted(out, key=lambda f: (f["regla"], f["simbolo"], f["tf"], f["vencimiento"]))


# --- El descubrimiento --------------------------------------------------------------------------


def descubrir_activo(
    activo: Activo, reglas: dict[str, Regla], filas: list[dict[str, Any]], pago: float
) -> dict[str, Any]:
    """Mide las filas de la matriz que se miden (las de este activo) en el tramo de descubrimiento,
    cada una en el lado de su regla, y su estabilidad en tercios. Sin corregir todavía."""
    out = []
    for f in filas:
        r, tf, v = reglas[f["regla"]], f["tf"], f["vencimiento"]
        res, hora = activo.resultados(tf, v), activo.hora(tf)
        tramo = activo.tramo_descubrimiento(tf, v)
        sen = activo.senal(r, tf)
        med = medir_v4(res, sen, r.direccion, pago, tramo, hora)
        fijo = estable(res, sen, r.direccion, pago, tramo, hora)
        out.append(
            {
                "regla": r.id,
                "simbolo": activo.simbolo,
                "tf": tf,
                "vencimiento": v,
                "direccion": r.direccion,
                "medida": med.a_dict(),
                "estable": bool(fijo),
            }
        )
    return {"simbolo": activo.simbolo, "tfs": {tf: activo.fechas(tf) for tf in activo.mercados},
            "filas": out}  # fmt: skip


def corregir(filas: list[dict[str, Any]], alfa: float = ALFA) -> None:
    """Benjamini-Hochberg sobre **toda** la matriz medida. Hipótesis: q < alfa, estable en los tres
    tercios y con el acierto por encima de lo exigido."""
    if not filas:
        return
    q = benjamini_hochberg(np.array([f["medida"]["p"] for f in filas], dtype=float))
    for f, qq in zip(filas, q, strict=True):
        f["medida"]["q"] = float(qq)
        f["hipotesis"] = bool(
            qq < alfa and f["estable"] and f["medida"]["acierto"] > f["medida"]["exigido"]
        )


# --- La confirmación ----------------------------------------------------------------------------


def confirmar_activo(
    activo: Activo, reglas: dict[str, Regla], hipotesis: list[dict[str, Any]], pago: float
) -> dict[str, Any]:
    """La medida única de cada hipótesis del activo en el tramo de confirmación. Si la regla se
    publicó después del inicio de ese tramo, la confirmación es contaminada y se mide además el
    tramo posterior a su fecha (hasta el corte del holdout)."""
    out = []
    for h in hipotesis:
        r, tf, v = reglas[h["regla"]], h["tf"], h["vencimiento"]
        m, t = activo.mercados[tf], activo.tramos(tf)
        res, hora, sen = activo.resultados(tf, v), activo.hora(tf), activo.senal(r, tf)
        conf = medir_v4(res, sen, r.direccion, pago, activo.tramo_confirmacion(tf, v), hora)
        contaminada = r.publicacion_ns > t.frontera_ns
        posterior = None
        if contaminada:
            tramo = m.barra.ts >= r.publicacion_ns
            posterior = medir_v4(res, sen, r.direccion, pago, tramo, hora).a_dict()
        out.append(
            {
                "regla": r.id,
                "simbolo": activo.simbolo,
                "tf": tf,
                "vencimiento": v,
                "confirmacion": conf.a_dict(),
                "contaminada": bool(contaminada),
                "frontera": ts_a_iso(t.frontera_ns),
                "posterior": posterior,
            }
        )
    return {"simbolo": activo.simbolo, "filas": out}


def es_candidata(
    contaminada: bool,
    posterior: dict[str, Any] | None,
    confirmada: bool = False,
    confirmacion: dict[str, Any] | None = None,
    umbral: float | None = None,
) -> bool:
    """Sin contaminar, la candidata es la confirmada. Contaminada, las tres a la vez: (a) el tramo
    posterior a la publicación tiene `MIN_POSTERIOR` contratos o más; (b) su binomial a una cola
    frente a lo exigido da p < `umbral` (Bonferroni: alfa entre las contaminadas con tramo posterior
    medible); (c) la confirmación contaminada no la contradice: su acierto supera lo exigido."""
    if not contaminada:
        return confirmada
    if not posterior or umbral is None or not confirmacion:
        return False
    if posterior.get("acierto") is None or posterior.get("p") is None:
        return False
    if confirmacion.get("acierto") is None or confirmacion.get("exigido") is None:
        return False
    return bool(
        posterior["n"] >= MIN_POSTERIOR
        and posterior["p"] < umbral
        and confirmacion["acierto"] > confirmacion["exigido"]
    )


def _medible(posterior: dict[str, Any] | None) -> bool:
    return bool(posterior and posterior["n"] >= MIN_POSTERIOR and posterior.get("p") is not None)


def resolver(
    hipotesis: list[dict[str, Any]],
    confirmaciones: list[dict[str, Any]],
    reglas: dict[str, Regla],
    alfa: float = ALFA,
) -> list[dict[str, Any]]:
    """Une cada hipótesis con su confirmación y da el estado de cada una:

    - Las **no contaminadas** se corrigen entre ellas (Benjamini-Hochberg): `confirmada` si
      q < alfa (candidata), `no_confirmada` si no. Las contaminadas no entran en esa corrección:
      no cuentan y no aflojan el umbral de las limpias.
    - Las **contaminadas** son candidatas solo con el tramo posterior a su fecha (`es_candidata`):
      `contaminada` si lo son, `solo_seguimiento` si no. El umbral es alfa entre `m`, las
      contaminadas con tramo posterior medible de toda la campaña."""
    por_clave = {(c["regla"], c["simbolo"], c["tf"], c["vencimiento"]): c for c in confirmaciones}
    uni = [(h, por_clave[(h["regla"], h["simbolo"], h["tf"], h["vencimiento"])]) for h in hipotesis]
    limpias = [c for _, c in uni if not c["contaminada"]]
    if limpias:
        q = benjamini_hochberg(np.array([c["confirmacion"]["p"] for c in limpias], dtype=float))
        for c, qq in zip(limpias, q, strict=True):
            c["confirmacion"]["q"] = float(qq)
    m = sum(1 for _, c in uni if c["contaminada"] and _medible(c["posterior"]))
    umbral = alfa / m if m else None
    out = []
    for h, c in uni:
        r = reglas[h["regla"]]
        candidatura = None
        if c["contaminada"]:
            c["confirmacion"]["q"] = None  # no cuenta: ni se corrige ni confirma
            cand = es_candidata(True, c["posterior"], False, c["confirmacion"], umbral)
            post = c["posterior"] or {}
            candidatura = {
                "posterior_p": post.get("p"),
                "m": m,
                "umbral": umbral,
                "tramo_medible": _medible(c["posterior"]),
                "la_confirmacion_no_contradice": bool(
                    c["confirmacion"].get("acierto") is not None
                    and c["confirmacion"]["acierto"] > c["confirmacion"]["exigido"]
                ),
            }
            estado = "contaminada" if cand else "solo_seguimiento"
        else:
            confirmada = bool(c["confirmacion"]["q"] < alfa)
            cand = es_candidata(False, None, confirmada)
            estado = "confirmada" if confirmada else "no_confirmada"
        out.append(
            {
                "regla": r.id,
                "ficha_id": r.ficha_id,
                "lado": r.lado,
                "simbolo": h["simbolo"],
                "tf": h["tf"],
                "vencimiento": h["vencimiento"],
                "direccion": r.direccion,
                "contrato": CONTRATO,
                "publicacion": r.publicacion,
                "frontera": c["frontera"],
                "descubrimiento": h["medida"],
                "confirmacion": c["confirmacion"],
                "contaminada": c["contaminada"],
                "posterior": c["posterior"],
                "candidatura": candidatura,
                "estado": estado,
                "candidata": bool(cand),
            }
        )
    return out


def embudo(matriz: dict[str, Any], hipotesis: list[dict[str, Any]]) -> dict[str, int]:
    return {
        "matriz": len(matriz["filas"]),
        "pruebas": int(matriz["pruebas"]),
        "hipotesis": len(hipotesis),
        "confirmadas": sum(h["estado"] == "confirmada" for h in hipotesis),
        "contaminadas": sum(bool(h["contaminada"]) for h in hipotesis),
        "candidatas": sum(bool(h["candidata"]) for h in hipotesis),
        "solo_seguimiento": sum(h["estado"] == "solo_seguimiento" for h in hipotesis),
    }


# --- Ficheros por activo ------------------------------------------------------------------------


def escribir_json(ruta: Path, datos: Any) -> None:
    """Escribe de golpe (a un temporal y renombra): un corte no deja un fichero a medias."""
    ruta.parent.mkdir(parents=True, exist_ok=True)
    tmp = ruta.with_name(ruta.name + ".tmp")
    tmp.write_text(
        json.dumps(_limpio(datos), indent=2, ensure_ascii=False, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    os.replace(tmp, ruta)


def leer_json(ruta: Path) -> Any:
    return json.loads(Path(ruta).read_text(encoding="utf-8")) if Path(ruta).exists() else None


# --- Lo que se ejecuta en cada proceso ---------------------------------------------------------


@dataclass
class Tarea:
    """Todo lo que necesita un proceso para trabajar un activo; solo cosas que se pueden enviar a
    otro proceso."""

    tipo: str  # matriz, descubrimiento o confirmacion
    raiz_almacen: str
    simbolo: str
    dataset_id: str
    corte: str
    reglas: list[Regla]
    fuente: Any
    reparto: float
    pago: float
    vencimientos: tuple[int, ...]
    minimo: int
    filas: list[dict[str, Any]]  # de la matriz (descubrimiento) o las hipótesis (confirmación)
    salida: str


def trabajar(t: Tarea) -> str:
    """Hace el trabajo de un activo y lo deja en su fichero. Devuelve el activo."""
    tfs = sorted({tf for r in t.reglas for tf in r.temporalidades})
    mercados = construir_mercados(
        Almacen(Path(t.raiz_almacen)), t.simbolo, tfs, t.dataset_id, t.corte
    )
    activo = Activo(t.simbolo, mercados, t.fuente, t.reparto)
    por_id = {r.id: r for r in t.reglas}
    if t.tipo == "matriz":
        datos: Any = {
            "simbolo": t.simbolo,
            "filas": contar_matriz(activo, t.reglas, t.vencimientos, t.minimo),
        }
    elif t.tipo == "descubrimiento":
        datos = descubrir_activo(activo, por_id, t.filas, t.pago)
    elif t.tipo == "confirmacion":
        datos = confirmar_activo(activo, por_id, t.filas, t.pago)
    else:
        raise ErrorBanco(f"tarea desconocida: {t.tipo}")
    escribir_json(Path(t.salida), datos)
    return t.simbolo


__all__ = [
    "ALFA", "CONTRATO", "MINIMO", "MIN_POSTERIOR", "Activo", "ErrorBanco", "MedidaV4", "Regla",
    "Senales", "SenalesDadas", "SenalesDeGrafos", "Tarea", "cargar_indice", "confirmar_activo",
    "construir_mercados", "contar_matriz", "corregir", "descubrir_activo", "embudo",
    "es_candidata", "escribir_json", "leer_json", "resolver", "trabajar",
]  # fmt: skip
