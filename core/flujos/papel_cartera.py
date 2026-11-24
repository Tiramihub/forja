"""Papel hacia delante de una cartera spot (ADR-0068, `docs/plan-papel-cripto.md`).

- **La regla es un grafo** (`grafo_k1`): el momento de 20 barras D1 con revisión los viernes, que
  entra en la apertura del lunes. Las posiciones las da el motor de Forja; este módulo solo pone el
  tamaño, los costes, la referencia y el veredicto.
- **Tamaño:** cada lunes, pesos inversos a la volatilidad de 60 barras, la cartera escalada a
  `vol_objetivo` con la covarianza de esas barras (rendimientos simples de apertura a apertura,
  `ddof = 1`, √252) y un tope de nominal bruto. Todo con barras anteriores a la apertura del lunes.
- **Costes:** el diferencial (ida y vuelta) sobre lo negociado en cada cambio de peso y el swap
  anual sobre el nominal abierto, por día de calendario.
- **Veredicto (decisión de Adrián tras la calibración, 2026-11-24):** el **alfa** de la regresión
  de los rendimientos semanales netos de K1 sobre los de **comprar y mantener con el mismo riesgo**
  (los mismos pesos en valor absoluto, todos largos, con los mismos costes), con errores de
  Newey-West (4 retardos), a una cola; solo en las semanas de `miradas`, con su `alfa`. La
  rotación (todo el calendario desplazado, común a las monedas) se informa como descriptiva.
- **Datos:** velas D1 cerradas de Binance, guardadas en la carpeta; una barra pasada que cambia para
  la actualización (`BarraRevisada`).
"""

from __future__ import annotations

import itertools
import json
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

from core.canonico import sha256_canonico
from core.data.almacen import Almacen
from core.data.ficha import fichas_ejemplo
from core.data.formato import ts_a_iso
from core.engine.mercado import Mercado, construir
from core.engine.motor import Config, ejecutar
from core.flujos.backtest import costes_de, params_de
from core.flujos.quantlab import _escribir, _limpio
from core.graph.esquema import Grafo
from core.graph.hash import hash_familia, hash_logica
from core.graph.migrar import cargar
from core.trials.registro import Prueba, Registro

PREFIJO = "papel-cartera-"
DIA_NS = 86_400 * 10**9
ANIO_BARRAS = 252
UNIVERSO = ("BTCUSDT", "ETHUSDT", "SOLUSDT", "XRPUSDT", "BNBUSDT", "ADAUSDT", "DOGEUSDT",
            "LTCUSDT", "LINKUSDT", "AVAXUSDT")  # fmt: skip
DIFERENCIAL = {"BTCUSDT": 0.001, "ETHUSDT": 0.001}  # ida y vuelta; el resto, DIFERENCIAL_RESTO
DIFERENCIAL_RESTO = 0.003
SWAP_ANUAL = 0.20
SWAPS_DESCRIPTIVOS = (0.10, 0.30)
# Días antes del primer lunes: la señal (20 barras) y la covarianza (60), con margen.
CALENTAMIENTO_DIAS = 140
DESPLAZAMIENTO_MIN = 20  # la rotación no usa desplazamientos menores (casi la identidad)
SPREAD_PUNTOS_BINANCE = 1.0  # Binance no da ask: el motor necesita uno; no entra en las cuentas

Bajar = Callable[[str, str, int, int], pa.Table]


class BarraRevisada(ValueError):
    pass


class PapelYaExiste(ValueError):
    pass


@dataclass(frozen=True)
class ConfigPapel:
    simbolos: tuple[str, ...] = UNIVERSO
    periodo_roc: int = 20
    dia_revision: int = 4  # viernes: la señal al cierre del viernes entra en la apertura del lunes
    ventana_vol: int = 60
    vol_objetivo: float = 0.05
    tope_bruto: float = 1.0
    diferencial: dict[str, float] = field(default_factory=lambda: dict(DIFERENCIAL))
    diferencial_resto: float = DIFERENCIAL_RESTO
    swap_anual: float = SWAP_ANUAL
    miradas: tuple[int, ...] = (52, 104)
    alfas: tuple[float, ...] = (0.01, 0.04)

    def dif(self, s: str) -> float:
        return self.diferencial.get(s, self.diferencial_resto)

    def a_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["simbolos"] = list(self.simbolos)
        d["miradas"], d["alfas"] = list(self.miradas), list(self.alfas)
        return d

    @classmethod
    def de_dict(cls, d: dict[str, Any]) -> ConfigPapel:
        d = dict(d)
        d["simbolos"], d["miradas"], d["alfas"] = (tuple(d["simbolos"]), tuple(d["miradas"]),
                                                   tuple(d["alfas"]))  # fmt: skip
        return cls(**d)


# --- La regla ---------------------------------------------------------------------------------


def grafo_k1(simbolo: str, cfg: ConfigPapel | None = None) -> Grafo:
    """K1: largo si el ROC de `periodo_roc` barras es > 0 al cierre del viernes, corto si es < 0;
    entra en la apertura del lunes y sale el lunes en que el viernes anterior ya no tiene el signo.
    El stop de 50 ATR solo existe porque el motor lo pide para dimensionar (no se usa su tamaño)."""
    c = cfg or ConfigPapel()

    def n(id_: str, tipo: str, entradas: dict[str, str] | None = None, **p: Any) -> dict[str, Any]:
        return {"id": id_, "tipo": tipo, "entradas": entradas or {},
                "params": {k: {"valor": v} for k, v in p.items()}}  # fmt: skip

    nodos = [
        n("roc", "indicador.roc", {"serie": "precio.close"}, periodo=c.periodo_roc),
        n("cero", "matematica.constante", valor=0.0),
        n("revision", "filtro.calendario", campo="dia_semana", desde=c.dia_revision,
          hasta=c.dia_revision, barra="esta"),
        n("sube", "logica.comparar", {"a": "roc.valor", "b": "cero.valor"}, operador=">"),
        n("baja", "logica.comparar", {"a": "roc.valor", "b": "cero.valor"}, operador="<"),
        n("no_sube", "logica.no", {"a": "sube.senal"}),
        n("no_baja", "logica.no", {"a": "baja.senal"}),
        n("entra_largo", "logica.y", {"a": "revision.senal", "b": "sube.senal"}),
        n("sale_largo", "logica.y", {"a": "revision.senal", "b": "no_sube.senal"}),
        n("entra_corto", "logica.y", {"a": "revision.senal", "b": "baja.senal"}),
        n("sale_corto", "logica.y", {"a": "revision.senal", "b": "no_baja.senal"}),
    ]  # fmt: skip
    for lado, entra, sale in (("largo", "entra_largo", "sale_largo"),
                              ("corto", "entra_corto", "sale_corto")):  # fmt: skip
        o = {"orden": f"orden_{lado}.orden"}
        nodos += [
            n(f"orden_{lado}", "orden.mercado", {"senal": f"{entra}.senal"}, direccion=lado),
            n(f"stop_{lado}", "salida.stop_atr", o, multiplo=50.0, periodo_atr=20),
            n(f"contraria_{lado}", "salida.senal_contraria", {**o, "senal": f"{sale}.senal"}),
            n(f"riesgo_{lado}", "riesgo.porcentaje", o, riesgo_pct=0.5),
        ]
    datos = {"schema_version": "1.1", "id": f"papel-k1-{simbolo.lower()}",
             "nombre": f"Papel K1: momento de {c.periodo_roc} barras, viernes, {simbolo}",
             "timeframe": "D1", "simbolo_por_defecto": simbolo, "nodos": nodos}  # fmt: skip
    return cargar(json.dumps(datos))


def mercado_d1(tabla: pa.Table, simbolo: str) -> Mercado:
    f = fichas_ejemplo()[simbolo]
    return construir(tabla, "D1", "D1", f, divisa_cuenta=f.divisa_beneficio,
                     spread_puntos=SPREAD_PUNTOS_BINANCE / f.punto * f.punto)  # fmt: skip


def signos(g: Grafo, m: Mercado) -> np.ndarray:
    """Por barra *t*: la dirección de la posición que el motor tiene de la apertura de *t* a la de
    *t* + 1 (+1, −1 o 0)."""
    r = ejecutar(g, m, Config(sin_costes=True))
    out = np.zeros(m.barra.n, np.int8)
    t = r.operaciones
    if t.num_rows == 0:
        return out
    ke = t.column("k_entrada").to_numpy().astype(np.int64)
    ks = t.column("k_salida").to_numpy().astype(np.int64)
    d = t.column("direccion").to_numpy().astype(np.int8)
    for a, b, x in zip(ke, ks, d, strict=True):
        out[a:b] = x
    return out


# --- La cartera ---------------------------------------------------------------------------------


@dataclass(frozen=True, eq=False)
class Panel:
    """Las monedas alineadas en las mismas barras (días UTC de lunes a viernes)."""

    ts: np.ndarray  # apertura de cada barra
    simbolos: tuple[str, ...]
    rend: np.ndarray  # (barras, monedas): apertura de t → apertura de t + 1; NaN si falta
    signo: np.ndarray  # (barras, monedas)
    lunes: np.ndarray  # bool por barra


def panel(tablas: dict[str, pa.Table], cfg: ConfigPapel) -> Panel:
    mercados = {s: mercado_d1(t, s) for s, t in tablas.items()}
    ts = np.unique(np.concatenate([m.barra.ts for m in mercados.values()]))
    simb = tuple(s for s in cfg.simbolos if s in mercados)
    rend = np.full((len(ts), len(simb)), np.nan)
    sig = np.zeros((len(ts), len(simb)), np.int8)
    for j, s in enumerate(simb):
        m = mercados[s]
        k = np.searchsorted(ts, m.barra.ts)
        o = m.barra.o
        r = np.full(m.barra.n, np.nan)
        r[:-1] = o[1:] / o[:-1] - 1.0
        rend[k, j] = r
        sig[k, j] = signos(grafo_k1(s, cfg), m)
    dia_sem = ((ts // DIA_NS) + 3) % 7
    return Panel(ts, simb, rend, sig, dia_sem == 0)


def pesos(p: Panel, cfg: ConfigPapel) -> np.ndarray:
    """(barras, monedas): el peso firmado sobre el capital, fijado cada lunes con las barras que
    terminan en su apertura y mantenido hasta el lunes siguiente."""
    n, k = p.rend.shape
    w = np.zeros((n, k))
    actual = np.zeros(k)
    for t in range(n):
        if p.lunes[t]:
            ini = t - cfg.ventana_vol
            hist = p.rend[max(ini, 0) : t]  # rendimientos de barras que acaban, como tarde, en t
            nuevo = np.zeros(k)
            ok = (np.isfinite(hist).sum(axis=0) == cfg.ventana_vol) & (p.signo[t] != 0)
            ok &= np.isfinite(p.rend[t])  # la moneda cotiza esta barra (si no, peso 0)
            if ini >= 0 and ok.any():
                h = hist[:, ok]
                vol = h.std(axis=0, ddof=1)
                base = p.signo[t, ok] / np.where(vol > 0, vol, np.inf)
                cov = np.cov(h, rowvar=False, ddof=1) * ANIO_BARRAS
                v = float(np.sqrt(max(base @ np.atleast_2d(cov) @ base, 0.0)))
                if v > 0:
                    nuevo[ok] = base * cfg.vol_objetivo / v
                bruto = np.abs(nuevo).sum()
                if bruto > cfg.tope_bruto:
                    nuevo *= cfg.tope_bruto / bruto
            actual = nuevo
        w[t] = actual
    return w


def neto(p: Panel, w: np.ndarray, cfg: ConfigPapel, swap_anual: float | None = None) -> np.ndarray:
    """Rendimiento neto de la cartera por barra: Σ peso × rendimiento − diferencial/2 × lo negociado
    al abrir la barra − swap × nominal × días de calendario hasta la apertura siguiente."""
    swap = cfg.swap_anual if swap_anual is None else swap_anual
    r = np.nan_to_num(p.rend)
    previo = np.vstack([np.zeros((1, w.shape[1])), w[:-1]])
    dif = np.array([cfg.dif(s) for s in p.simbolos])
    negociado = np.abs(w - previo) @ (dif / 2.0)
    dias = np.r_[np.diff(p.ts) / DIA_NS, 1.0]
    swap_c = np.abs(w).sum(axis=1) * swap / 365.0 * dias
    out: np.ndarray = (w * r).sum(axis=1) - negociado - swap_c
    return out


def semanas(p: Panel, desde: int) -> list[tuple[int, int]]:
    """Las semanas completas desde `desde` (índice de un lunes): [lunes, lunes siguiente)."""
    lunes = [int(t) for t in np.flatnonzero(p.lunes) if t >= desde]
    return list(itertools.pairwise(lunes))


def por_semana(r: np.ndarray, sem: list[tuple[int, int]]) -> np.ndarray:
    return np.array([np.prod(1.0 + r[a:b]) - 1.0 for a, b in sem])


def rotacion(p: Panel, w: np.ndarray, cfg: ConfigPapel, desde: int,
             sem: list[tuple[int, int]]) -> tuple[float, int]:  # fmt: skip
    """p-valor de una cola de «la media semanal neta supera a la de la rotación»: el calendario de
    pesos del tramo, desplazado en barras (común a todas las monedas) con los mismos costes.
    Devuelve (p, desplazamientos)."""
    fin = sem[-1][1]
    tramo = slice(desde, fin)
    w_t = w[tramo]
    sub = Panel(p.ts[tramo], p.simbolos, p.rend[tramo], p.signo[tramo], p.lunes[tramo])
    sem_l = [(a - desde, b - desde) for a, b in sem]
    real = por_semana(neto(sub, w_t, cfg), sem_l).mean()
    n = fin - desde
    medias = [por_semana(neto(sub, np.roll(w_t, k, axis=0), cfg), sem_l).mean()
              for k in range(DESPLAZAMIENTO_MIN, n - DESPLAZAMIENTO_MIN + 1)]  # fmt: skip
    if not medias:
        return 1.0, 0
    m = np.asarray(medias)
    return float((1 + (m >= real).sum()) / (1 + len(m))), len(m)


RETARDOS_NW = 4


def alfa_nw(
    y: np.ndarray, x: np.ndarray, retardos: int = RETARDOS_NW
) -> tuple[float, float, float]:
    """(alfa, t, p a una cola) de y = alfa + beta · x + e, con la varianza de Newey-West."""
    from scipy import stats

    n = len(y)
    xm = np.column_stack([np.ones(n), x])
    b = np.linalg.lstsq(xm, y, rcond=None)[0]
    e = y - xm @ b
    inv = np.linalg.inv(xm.T @ xm)
    s = (xm * e[:, None]).T @ (xm * e[:, None])
    for k in range(1, retardos + 1):
        g = (xm[k:] * e[k:, None]).T @ (xm[:-k] * e[:-k, None])
        s += (1 - k / (retardos + 1)) * (g + g.T)
    v = inv @ s @ inv
    t_ = float(b[0] / np.sqrt(v[0, 0])) if v[0, 0] > 0 else 0.0
    return float(b[0]), t_, float(1 - stats.t.cdf(t_, n - 2))


def reto_fxify(r_dia: np.ndarray, objetivo: float = 0.09, diario: float = 0.03,
               arrastre: float = 0.06) -> str:  # fmt: skip
    """El camino real en el reto de FXIFY Crypto con barras D1 (optimista: no ve el intradía)."""
    eq = pico = 1.0
    for x in r_dia:
        if x < -diario:
            return "rompe_diaria"
        eq *= 1.0 + x
        pico = max(pico, eq)
        suelo = min(pico - arrastre, 1.0) if pico < 1.0 + arrastre else 1.0
        if eq < suelo:
            return "rompe_total"
        if eq >= 1.0 + objetivo:
            return "pasa"
    return "en_curso"


# --- Congelar y actualizar ----------------------------------------------------------------------


def _primer_lunes(despues: datetime) -> datetime:
    d = (despues + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
    while d.weekday() != 0:
        d += timedelta(days=1)
    return d


def nuevo_papel(almacen: Almacen, registro: Registro, cfg: ConfigPapel | None = None, *,
                ahora: datetime | None = None) -> Path:  # fmt: skip
    """Congela el papel: la configuración, los grafos y el primer lunes medido (el siguiente a hoy).
    Se anota en el registro antes de medir nada."""
    c = cfg or ConfigPapel()
    hoy = ahora or datetime.now(UTC)
    inicio = _primer_lunes(hoy)
    grafos = {s: grafo_k1(s, c) for s in c.simbolos}
    ident = {"config": c.a_dict(), "logica": hash_logica(grafos[c.simbolos[0]]),
             "inicio": inicio.isoformat()}  # fmt: skip
    rel = Path("resultados") / f"{PREFIJO}{sha256_canonico(ident)[:16]}"
    carpeta = almacen.raiz / rel
    if (carpeta / "papel.json").exists():
        raise PapelYaExiste(f"ya existe: {carpeta}")
    (carpeta / "grafos").mkdir(parents=True, exist_ok=True)
    for s, g in grafos.items():
        (carpeta / "grafos" / f"{s}.json").write_text(
            g.model_dump_json(indent=2, exclude_none=True) + "\n", encoding="utf-8"
        )
    datos = _limpio({"modo": "papel_cartera", "config": c.a_dict(), "inicio": inicio.isoformat(),
                     "creado": hoy.isoformat(timespec="seconds"),
                     "logica": hash_logica(grafos[c.simbolos[0]]), "semanas": [],
                     "veredictos": [], "estado": "en_curso"})  # fmt: skip
    _escribir(carpeta, "papel.json", datos)
    _anotar(registro, grafos[c.simbolos[0]], datos, rel)
    return carpeta


def _anotar(registro: Registro, g: Grafo, datos: dict[str, Any], rel: Path) -> None:
    ult = datos["semanas"][-1] if datos["semanas"] else {}
    registro.registrar(Prueba(
        hash_logica=hash_logica(g), hash_familia=hash_familia(g), dataset_id=rel.name,
        simbolo="CARTERA", timeframe="D1", tramo="fresco", desde=datos["inicio"],
        hasta=ult.get("hasta", datos["inicio"]), tipo="quantlab", cuenta_seleccion=False,
        params=params_de(g) | {"papel.simbolos": ",".join(datos["config"]["simbolos"]),
                               "papel.vol_objetivo": datos["config"]["vol_objetivo"],
                               "papel.swap_anual": datos["config"]["swap_anual"]},
        costes_hash=costes_de(fichas_ejemplo()["BTCUSDT"], Config()).hash, semilla=0,
        metricas=_limpio({"semanas": len(datos["semanas"]), "estado": datos["estado"],
                          "veredictos": datos["veredictos"]}),
        manifiesto_ruta=(rel / "papel.json").as_posix(),
    ))  # fmt: skip


def _bajar_binance(simbolo: str, tf: str, desde_ms: int, ahora_ms: int) -> pa.Table:
    from core.vivo.binance import klines

    tabla: pa.Table = klines(simbolo, tf, desde_ms, ahora_ms)
    return tabla


def _juntar(carpeta: Path, s: str, nuevas: pa.Table) -> pa.Table:
    """Las barras guardadas más las nuevas. Una barra ya guardada que llega distinta para todo."""
    ruta = carpeta / "barras" / f"{s}.parquet"
    if not ruta.exists():
        return nuevas
    viejas = pq.read_table(ruta)
    pos = {int(x): i for i, x in enumerate(viejas.column("ts").to_numpy())}
    for i, x in enumerate(nuevas.column("ts").to_numpy()):
        j = pos.get(int(x))
        if j is not None:
            for col in ("open", "high", "low", "close"):
                a = viejas.column(col)[j].as_py()
                b = nuevas.column(col)[i].as_py()
                if a != b:
                    raise BarraRevisada(f"{s} {ts_a_iso(int(x))}: {col} {a} → {b}")
    ts_v = set(pos)
    extra = nuevas.filter(pa.array([int(x) not in ts_v for x in nuevas.column("ts").to_numpy()]))
    t = pa.concat_tables([viejas, extra.select(viejas.column_names)])
    return t.take(pa.array(np.argsort(t.column("ts").to_numpy(), kind="stable")))


def actualizar_papel(
    carpeta: Path,
    almacen: Almacen,
    registro: Registro,
    *,
    bajar: Bajar = _bajar_binance,
    ahora: datetime | None = None,
) -> dict[str, Any]:
    """Baja las velas D1 cerradas hasta `ahora`, recalcula todas las semanas completas desde el
    primer lunes (ponerse al día) y, si toca, el veredicto de esa semana. Con los mismos datos no
    cambia nada (idempotente) y no suma pruebas al registro."""
    carpeta = Path(carpeta).resolve()
    rel = carpeta.relative_to(almacen.raiz.resolve())
    datos = json.loads((carpeta / "papel.json").read_text(encoding="utf-8"))
    cfg = ConfigPapel.de_dict(datos["config"])
    inicio = datetime.fromisoformat(datos["inicio"])
    hoy = ahora or datetime.now(UTC)
    desde_ms = int((inicio - timedelta(days=CALENTAMIENTO_DIAS)).timestamp() * 1000)
    (carpeta / "barras").mkdir(exist_ok=True)
    tablas = {}
    for s in cfg.simbolos:
        nuevas = bajar(s, "D1", desde_ms, int(hoy.timestamp() * 1000))
        t = _juntar(carpeta, s, nuevas)
        pq.write_table(t, carpeta / "barras" / f"{s}.parquet")
        tablas[s] = t
    p = panel(tablas, cfg)
    w = pesos(p, cfg)
    i0 = int(np.searchsorted(p.ts, int(inicio.timestamp() * 1e9)))
    sem = semanas(p, i0)
    previas = len(datos["semanas"])
    filas = []
    r = neto(p, w, cfg)
    r_mar = neto(p, np.vstack([np.zeros((1, w.shape[1])), w[:-1]]), cfg)  # un día tarde
    w_largo = np.where(w > 0, w, 0.0)
    for a, b in sem:
        filas.append(_limpio({
            "desde": ts_a_iso(int(p.ts[a])), "hasta": ts_a_iso(int(p.ts[b])),
            "neto": float(np.prod(1 + r[a:b]) - 1), "martes": float(np.prod(1 + r_mar[a:b]) - 1),
            "solo_largo": float(np.prod(1 + neto(p, w_largo, cfg)[a:b]) - 1),
            **{f"swap_{int(x * 100)}": float(np.prod(1 + neto(p, w, cfg, x)[a:b]) - 1)
               for x in SWAPS_DESCRIPTIVOS},
            "bruto": float(np.abs(w[a]).sum()),
            "pesos": {s: float(w[a, j]) for j, s in enumerate(p.simbolos)},
        }))  # fmt: skip
    datos["semanas"] = filas
    veredictos = []
    k1 = por_semana(r, sem)
    cym = por_semana(neto(p, np.abs(w), cfg), sem)  # comprar y mantener con el mismo riesgo
    for mir, alfa in zip(cfg.miradas, cfg.alfas, strict=True):
        if len(sem) >= mir:
            a_, t_, pv = alfa_nw(k1[:mir], cym[:mir])
            p_rot, n_rot = rotacion(p, w, cfg, i0, sem[:mir])
            veredictos.append({"semana": mir, "p": pv, "alfa": alfa, "alfa_semanal": a_, "t": t_,
                               "verificada": pv < alfa,
                               "rotacion": {"p": p_rot, "desplazamientos": n_rot}})  # fmt: skip
    datos["veredictos"] = veredictos
    if any(v["verificada"] for v in veredictos):
        datos["estado"] = "verificada"
    elif len(veredictos) == len(cfg.miradas):
        datos["estado"] = "no_verificada"
    datos["reto_fxify"] = reto_fxify(r[i0 : sem[-1][1]] if sem else np.array([]))
    datos["datos_hasta"] = ts_a_iso(int(p.ts[-1]) + DIA_NS) if len(p.ts) else datos["inicio"]
    datos["actualizado"] = hoy.isoformat(timespec="seconds")
    datos = _limpio(datos)
    _escribir(carpeta, "papel.json", datos)
    if len(filas) != previas:
        g = cargar((carpeta / "grafos" / f"{cfg.simbolos[0]}.json").read_text(encoding="utf-8"))
        _anotar(registro, g, datos, rel)
    salida: dict[str, Any] = datos
    return salida
