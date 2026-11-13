"""La campaña (plan de la fase 9, ADR-0054): del hallazgo a la estrategia, sobre muchos activos.

Pasos, cada uno con su fichero en `resultados/campana-<huella>/` (si se corta, sigue por donde iba):

1. **Descubrimiento** por activo y temporalidad (`descubrimiento/<activo>_<tf>.json`): los patrones
   de `core/campana/patrones.py` medidos en el primer tramo de los datos anteriores al corte.
2. **Corrección global:** Benjamini-Hochberg sobre todos a la vez; las hipótesis son las
   significativas y estables. Cada patrón mirado es una prueba de selección en la familia de la
   campaña.
3. **Confirmación** (`confirmacion.json`): cada hipótesis se anota en el registro y se mide una sola
   vez en el tramo siguiente; Benjamini-Hochberg sobre las hipótesis y el filtro de costes.
4. **Estrategias** (`estrategias/`): la plantilla de cada hipótesis confirmada que cubre costes,
   con su familia enlazada a la de la campaña (ADR-0051): su Deflated Sharpe cuenta toda la
   búsqueda.
5. **Validación** (`validaciones/`), con la suite completa. Las «robusto» o «moderado» quedan como
   candidatas al examen. La campaña nunca abre el holdout.

**Fase 12 (ADR-0058):** cada patrón se mide a varios horizontes (1, 3 y 6 barras por defecto) y en
H1, H4 y D1. Un patrón a un horizonte es una prueba más (su clave lleva `@N`), y su estrategia sale
por tiempo al final del horizonte.
"""

import json
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np

import core
from core.campana import medir
from core.campana.patrones import VERSION, grafo, patrones
from core.canonico import sha256_canonico
from core.data.almacen import Almacen
from core.data.ficha import fichas_ejemplo
from core.data.formato import ts_a_iso
from core.engine.mercado import ErrorMercado
from core.engine.motor import Config
from core.flujos.backtest import ErrorBacktest, costes_de, elegir_dataset
from core.flujos.quantlab import _escribir, _limpio, mercados_hasta_corte
from core.graph.hash import hash_familia
from core.progreso import Progreso, avisar
from core.trials.registro import Prueba, Registro

TFS = ("H1", "H4", "D1")
MEDIDA = "3"  # 3: horizontes de varias barras y D1 (fase 12); entra en la huella
CANDIDATAS = ("robusto", "moderado")


@dataclass
class ResultadoCampana:
    carpeta: Path
    datos: dict[str, Any]
    avisos: list[str] = field(default_factory=list)


def activos_del_almacen(almacen: Almacen) -> list[str]:
    """Los símbolos del almacén que tienen ficha (sin ficha no hay costes ni validación)."""
    fichas = fichas_ejemplo()
    return sorted({s for d in almacen.listar() for s in d.simbolos if s in fichas})


def huella(
    almacen: Almacen,
    activos: list[str],
    tfs: list[str],
    *,
    reparto: float,
    margen: float,
    stop_atr: float,
    horizontes: tuple[int, ...] = (1,),
) -> tuple[str, dict[str, str]]:
    datasets = {s: elegir_dataset(almacen, s, None).dataset_id for s in activos}
    clave: dict[str, object] = {
        "activos": sorted(activos),
        "tfs": list(tfs),
        "datasets": datasets,
        "reparto": reparto,
        "margen": margen,
        "stop_atr": stop_atr,
        "patrones": VERSION,
        "motor": core.MOTOR_VERSION,
    }
    if tuple(horizontes) != (1,):  # las campañas de un horizonte conservan su huella
        clave |= {"horizontes": list(horizontes), "medida": MEDIDA}
    return sha256_canonico(clave), datasets


def _leer(ruta: Path) -> dict[str, Any] | None:
    if not ruta.exists():
        return None
    datos: dict[str, Any] = json.loads(ruta.read_text(encoding="utf-8"))
    return datos


def _hash_patron(simbolo: str, tf: str, clave: str) -> str:
    return sha256_canonico({"campana.patron": clave, "simbolo": simbolo, "tf": tf})


def clave_de(seccion: str, patron: str, horizonte: int = 1) -> str:
    """La clave de un patrón a un horizonte: la de la fase 9 para una barra, con `@N` si no."""
    base = f"{seccion}:{patron}"
    return base if horizonte == 1 else f"{base}@{horizonte}"


def _descubrir_activo(
    simbolo: str,
    tfs: list[str],
    almacen: Almacen,
    registro: Registro,
    dataset_id: str,
    reparto: float,
    horizontes: tuple[int, ...] = (1,),
) -> list[dict[str, Any]]:
    ms, _, ds_id, corte, _ = mercados_hasta_corte(simbolo, tfs, almacen, registro, dataset_id)
    out = []
    for m in ms:
        pats = patrones(m.tf)
        t = medir.tramos(m, reparto)
        sen = medir.senales(m, pats)
        filas = []
        for h in horizontes:
            filas += medir.descubrir(m, pats, medir.tramos(m, reparto, h), sen, h)
        idx = np.flatnonzero(t.descubrimiento)
        out.append(
            {
                "simbolo": simbolo,
                "tf": m.tf,
                "dataset_id": ds_id,
                "corte": corte,
                "desde": ts_a_iso(int(m.barra.ts[idx[0]])) if len(idx) else None,
                "frontera": ts_a_iso(t.frontera_ns),
                "hasta": ts_a_iso(int(m.barra.ts[-1])),
                "barras": int(m.barra.n),
                "filas": [f.a_dict() for f in filas],
            }
        )
    return out


def _pruebas_descubrimiento(
    d: dict[str, Any], familia: str, huella_corta: str, costes: str, carpeta_rel: Path
) -> list[Prueba]:
    return [
        Prueba(
            hash_logica=_hash_patron(d["simbolo"], d["tf"], _clave_fila(f)),
            hash_familia=familia,
            dataset_id=d["dataset_id"],
            simbolo=d["simbolo"],
            timeframe=d["tf"],
            tramo="is",
            desde=d["desde"],
            hasta=d["frontera"],
            tipo="quantlab",
            params={"campana.patron": _clave_fila(f), "campana": huella_corta},
            costes_hash=costes,
            semilla=0,
            metricas=_limpio({"p": f["p"], "ventaja": f["ventaja"], "n": f["n"]}),
            manifiesto_ruta=(carpeta_rel / "campana.json").as_posix(),
        )
        for f in d["filas"]
    ]


def _clave_fila(f: dict[str, Any]) -> str:
    return clave_de(f["seccion"], f["patron"], int(f.get("horizonte", 1)))


def campana(
    *,
    almacen: Almacen,
    registro: Registro,
    activos: list[str] | None = None,
    tfs: list[str] | None = None,
    reparto: float = medir.REPARTO,
    margen: float = medir.MARGEN_COSTE,
    stop_atr: float = 2.0,
    validar: bool = True,
    procesos: int = 1,
    config_validacion: Any = None,
    progreso: Progreso | None = None,
    validador: Callable[..., Any] | None = None,
    horizontes: tuple[int, ...] = medir.HORIZONTES,
) -> ResultadoCampana:
    """La campaña entera. `validador` sustituye a `validar_en_almacen` (las pruebas)."""
    activos = sorted(activos or activos_del_almacen(almacen))
    tfs = list(tfs or TFS)
    horizontes = tuple(sorted(set(horizontes)))
    h, datasets = huella(almacen, activos, tfs, reparto=reparto, margen=margen, stop_atr=stop_atr,
                         horizontes=horizontes)  # fmt: skip
    corta = h[:16]
    rel = Path("resultados") / f"campana-{corta}"
    carpeta = almacen.raiz / rel
    (carpeta / "descubrimiento").mkdir(parents=True, exist_ok=True)
    familia = sha256_canonico({"campana": h})
    avisos: list[str] = []
    total = len(activos) + 3

    # 1. Descubrimiento, activo por activo (reanudable).
    descubiertos: list[dict[str, Any]] = []
    for k, s in enumerate(activos):
        avisar(progreso, f"descubrimiento {s}", k + 1, total)
        rutas = [carpeta / "descubrimiento" / f"{s}_{tf}.json" for tf in tfs]
        hechos = [_leer(r) for r in rutas]
        if any(x is None for x in hechos):
            try:
                nuevos = _descubrir_activo(s, tfs, almacen, registro, datasets[s], reparto,
                                           horizontes)  # fmt: skip
            except (ErrorBacktest, ErrorMercado, OSError) as e:  # datos, no fallos del código
                avisos.append(f"{s}: no se pudo descubrir ({e}).")
                continue
            for r, d in zip(rutas, nuevos, strict=True):
                _escribir(r.parent, r.name, _limpio(d))
            hechos = [_leer(r) for r in rutas]
        descubiertos += [x for x in hechos if x is not None]

    # 2. Corrección global y registro de lo mirado.
    avisar(progreso, "correccion", len(activos) + 1, total)
    filas: list[tuple[dict[str, Any], medir.Descubierto]] = []
    for d in descubiertos:
        for f in d["filas"]:
            filas.append((d, medir.Descubierto(**{k: f[k] for k in (
                "seccion", "patron", "n", "media", "base", "ventaja", "acierto", "p", "estable"
            )}, horizonte=int(f.get("horizonte", 1)))))  # fmt: skip
    medir.corregir([f for _, f in filas])
    fichas = fichas_ejemplo()
    pruebas: list[Prueba] = []
    for d in descubiertos:
        costes = costes_de(fichas[d["simbolo"]], Config()).hash
        pruebas += _pruebas_descubrimiento(d, familia, corta, costes, rel)
    registro.registrar_varias(pruebas)

    # 3. Confirmación (una vez por hipótesis; la medida guardada no se repite).
    avisar(progreso, "confirmacion", len(activos) + 2, total)
    ruta_conf = carpeta / "confirmacion.json"
    previa = _leer(ruta_conf)
    hipotesis = [(d, f) for d, f in filas if f.hipotesis]
    if previa is None:
        conf = _confirmar(hipotesis, almacen, registro, familia, corta, reparto, margen, rel)
        _escribir(carpeta, "confirmacion.json", _limpio({"hipotesis": conf}))
    else:
        conf = previa["hipotesis"]

    # 4 y 5. Estrategias y validación.
    avisar(progreso, "validacion", len(activos) + 3, total)
    (carpeta / "estrategias").mkdir(exist_ok=True)
    (carpeta / "validaciones").mkdir(exist_ok=True)
    pats = {(tf, p.clave): p for tf in tfs for p in patrones(tf)}
    for c in conf:
        if not (c["confirmada"] and c["cubre_coste"]):
            continue
        p = pats[(c["tf"], f"{c['seccion']}:{c['patron']}")]
        lado = "largo" if c["direccion"] > 0 else "corto"
        g = grafo(p, lado, c["tf"], stop_atr=stop_atr, simbolo=c["simbolo"],
                  horizonte=int(c.get("horizonte", 1)))  # fmt: skip
        c["estrategia"] = f"estrategias/{c['id']}.json"
        (carpeta / c["estrategia"]).write_text(
            g.model_dump_json(indent=2, exclude_none=True) + "\n", encoding="utf-8"
        )
        registro.enlazar_familia(hash_familia(g), familia, "campaña (fase 9)")
        ruta_v = carpeta / "validaciones" / f"{c['id']}.json"
        hecha = _leer(ruta_v)
        if hecha is None and validar:
            hecha = _validar(g, c, almacen, registro, procesos, config_validacion, validador)
            if hecha.get("veredicto"):  # un fallo no se guarda: la próxima vez se reintenta
                _escribir(ruta_v.parent, ruta_v.name, _limpio(hecha))
        if hecha is not None:
            c["validacion"] = hecha

    datos = _informe(h, activos, tfs, reparto, margen, stop_atr, descubiertos, filas, conf, avisos)
    datos["horizontes"] = list(horizontes)
    _escribir(carpeta, "campana.json", _limpio(datos))
    from core.reportes.campana import generar_campana

    (carpeta / "informe.html").write_text(generar_campana(datos), encoding="utf-8")
    return ResultadoCampana(carpeta, datos, avisos)


def _confirmar(
    hipotesis: list[tuple[dict[str, Any], medir.Descubierto]],
    almacen: Almacen,
    registro: Registro,
    familia: str,
    corta: str,
    reparto: float,
    margen: float,
    rel: Path,
) -> list[dict[str, Any]]:
    """Cada hipótesis se anota en el registro antes de mirar la confirmación."""
    fichas = fichas_ejemplo()
    por_activo: dict[str, list[tuple[dict[str, Any], medir.Descubierto]]] = {}
    for d, f in hipotesis:
        por_activo.setdefault(d["simbolo"], []).append((d, f))
    filas: list[dict[str, Any]] = []
    medidas: list[medir.Confirmado] = []
    for s, lista in sorted(por_activo.items()):
        tfs = sorted({d["tf"] for d, _ in lista})
        ms, ficha, ds_id, corte, _ = mercados_hasta_corte(
            s, tfs, almacen, registro, lista[0][0]["dataset_id"]
        )
        por_tf = {m.tf: m for m in ms}
        costes = costes_de(fichas[s], Config()).hash
        for d, f in lista:
            m = por_tf[d["tf"]]
            clave = f"{f.seccion}:{f.patron}"
            clave_h = clave_de(f.seccion, f.patron, f.horizonte)
            direccion = 1 if f.ventaja > 0 else -1
            t = medir.tramos(m, reparto, f.horizonte)
            pat = next(p for p in patrones(m.tf) if p.clave == clave)
            registro.registrar(
                Prueba(
                    hash_logica=_hash_patron(s, m.tf, clave_h),
                    hash_familia=familia,
                    dataset_id=ds_id,
                    simbolo=s,
                    timeframe=m.tf,
                    tramo="oos",
                    desde=d["frontera"],
                    hasta=ts_a_iso(int(m.barra.ts[-1])),
                    tipo="quantlab",
                    cuenta_seleccion=False,  # confirma una selección ya contada
                    params={"campana.patron": clave_h, "campana": corta, "direccion": direccion},
                    costes_hash=costes,
                    semilla=0,
                    manifiesto_ruta=(rel / "campana.json").as_posix(),
                )
            )
            sen = medir.senales(m, [pat])[clave]
            c = medir.confirmar(m, ficha, t, sen, direccion, margen, f.horizonte)
            medidas.append(c)
            filas.append(
                {
                    "id": sha256_canonico({"s": s, "tf": m.tf, "p": clave_h, "d": direccion})[:12],
                    "simbolo": s,
                    "tf": m.tf,
                    "seccion": f.seccion,
                    "patron": f.patron,
                    "horizonte": f.horizonte,
                    "direccion": direccion,
                    "descubrimiento": f.a_dict(),
                    "corte": corte,
                }
            )
    medir.corregir_confirmaciones(medidas)
    for fila, c in zip(filas, medidas, strict=True):
        fila["confirmacion"] = c.a_dict()
        fila["confirmada"] = c.confirmada
        fila["cubre_coste"] = c.cubre_coste
    return filas


def _validar(
    g: Any,
    c: dict[str, Any],
    almacen: Almacen,
    registro: Registro,
    procesos: int,
    config: Any,
    validador: Callable[..., Any] | None,
) -> dict[str, Any]:
    from core.flujos.validar import validar_en_almacen

    f = validador or validar_en_almacen
    try:
        v = f(g, c["simbolo"], c["tf"], almacen=almacen, registro=registro, config=config,
              procesos=procesos)  # fmt: skip
    except Exception as e:  # una validación que falla no para la campaña: se anota
        return {"veredicto": None, "error": str(e)}
    return {
        "veredicto": v.veredicto,
        "motivos": list(v.informe.motivos),
        "carpeta": Path(v.carpeta).name,
        "candidata": v.veredicto in CANDIDATAS,
    }


def _informe(
    h: str,
    activos: list[str],
    tfs: list[str],
    reparto: float,
    margen: float,
    stop_atr: float,
    descubiertos: list[dict[str, Any]],
    filas: list[tuple[dict[str, Any], medir.Descubierto]],
    conf: list[dict[str, Any]],
    avisos: list[str],
) -> dict[str, Any]:
    validadas = [c for c in conf if "validacion" in c]
    embudo = {
        "mirados": len(filas),
        "significativos": sum(f.q < medir.ALFA for _, f in filas),
        "hipotesis": sum(f.hipotesis for _, f in filas),
        "confirmadas": sum(c["confirmada"] for c in conf),
        "cubren_coste": sum(c["confirmada"] and c["cubre_coste"] for c in conf),
        "validadas": len(validadas),
        "candidatas": sum(bool(c["validacion"].get("candidata")) for c in validadas),
    }
    # Coherencia entre activos: el mismo patrón, temporalidad y signo en varios activos.
    grupos: dict[tuple[str, str, str, int, int], list[str]] = {}
    for d, f in filas:
        if f.hipotesis:
            k = (d["tf"], f.seccion, f.patron, 1 if f.ventaja > 0 else -1, f.horizonte)
            grupos.setdefault(k, []).append(d["simbolo"])
    coherentes = [
        {
            "tf": k[0],
            "seccion": k[1],
            "patron": k[2],
            "direccion": k[3],
            "horizonte": k[4],
            "activos": sorted(v),
        }
        for k, v in sorted(grupos.items(), key=lambda kv: (-len(kv[1]), kv[0]))
        if len(v) > 1
    ]
    return {
        "huella": h,
        "activos": activos,
        "tfs": tfs,
        "reparto": reparto,
        "margen_coste": margen,
        "stop_atr": stop_atr,
        "patrones_version": VERSION,
        "mercados": [
            {k: d[k] for k in ("simbolo", "tf", "desde", "frontera", "hasta", "barras", "corte")}
            for d in descubiertos
        ],
        "embudo": embudo,
        "hipotesis": conf,
        "coherentes": coherentes,
        "avisos": avisos,
    }
