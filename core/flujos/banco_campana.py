"""El flujo de la campaña binaria del banco (plan de la fase 15, §5 y §7.5 a §7.9, ADR-0061).

Pasos, cada uno reanudable y por activo (en paralelo con `workers` > 1):

1. **`matriz`**: cuenta, solo con las señales, los contratos de cada regla × activo × temporalidad ×
   vencimiento en el descubrimiento y deja escrita la matriz (`docs/banco/matriz.json`) y su número
   de pruebas. No mide nada ni registra nada. Se lanza aparte y **antes** de la campaña.
2. **`campana`**: con la matriz ya fijada (su huella tiene que ser la de estos datos y reglas):
   descubrimiento sobre toda la matriz, corrección y registro previo de las hipótesis; confirmación
   una sola vez, con su corrección; fecha de publicación y candidatas. Nada toca el holdout.
3. **`tiempos`**: cuánto tarda una regla en un activo con N reglas.
4. **`escribir_informe`**: `docs/banco/campana-binaria.md`, generado por programa.

La campaña vive en `resultados/banco-<huella>/` del almacén.
"""

import json
import time
from collections.abc import Callable
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np

import core
from core.banco import campana as bc
from core.binarias import CONTRATO_4, PAGO, VENCIMIENTOS
from core.campana import medir as cm
from core.canonico import sha256_canonico
from core.data.almacen import Almacen
from core.data.ficha import fichas_ejemplo
from core.engine.motor import Config
from core.flujos.backtest import asegurar_corte, costes_de, elegir_dataset
from core.flujos.binarias import activos_binarias
from core.progreso import Progreso, avisar
from core.trials.registro import Prueba, Registro

RAIZ_REPO = Path(__file__).resolve().parents[2]
RUTA_INDICE = RAIZ_REPO / "docs" / "banco" / "grafos" / "_indice.json"
RUTA_MATRIZ = RAIZ_REPO / "docs" / "banco" / "matriz.json"
RUTA_RECUENTO = RAIZ_REPO / "docs" / "banco" / "recuento.json"
RUTA_INFORME = RAIZ_REPO / "docs" / "banco" / "campana-binaria.md"
RUTA_TIEMPOS = RAIZ_REPO / "docs" / "banco" / "tiempos.json"
RUTA_CALIBRACION = RAIZ_REPO / "docs" / "banco" / "calibracion.json"
NOTA = "Resultados sobre datos pasados."


@dataclass
class ResultadoBanco:
    carpeta: Path
    datos: dict[str, Any]
    avisos: list[str] = field(default_factory=list)


# --- Preparación común --------------------------------------------------------------------------


@dataclass
class Preparado:
    reglas: list[bc.Regla]
    fuente: bc.Senales
    activos: list[str]
    datasets: dict[str, str]
    cortes: dict[str, str]
    huella: str
    carpeta: Path
    rel: Path
    avisos: list[str]


def _preparar(
    almacen: Almacen,
    registro: Registro,
    indice: Path,
    raiz: Path | None,
    fuente: bc.Senales | None,
    activos: list[str] | None,
    vencimientos: tuple[int, ...],
    minimo: int,
    reparto: float,
    pago: float,
    calibracion: str | None,
) -> Preparado:
    raiz = Path(raiz) if raiz is not None else RAIZ_REPO
    reglas = bc.cargar_indice(Path(indice), raiz, verificar_hash=fuente is None)
    if fuente is None:
        fuente = bc.SenalesDeGrafos(reglas, raiz)
    avisos: list[str] = []
    candidatos = sorted(activos or activos_binarias(almacen))
    datasets: dict[str, str] = {}
    cortes: dict[str, str] = {}
    for s in candidatos:
        if s not in fichas_ejemplo():
            avisos.append(f"{s}: no hay ficha de símbolo; se salta.")
            continue
        try:
            ds = elegir_dataset(almacen, s, None)
        except Exception as e:  # sin datos de ese activo
            avisos.append(f"{s}: {e}")
            continue
        tf_base = almacen.tf_base(ds, s)
        ts = almacen.leer(ds.dataset_id, s, tf_base).column("ts").to_numpy()
        cortes[s] = asegurar_corte(registro, s, tf_base, ts)
        datasets[s] = ds.dataset_id
    activos_ok = sorted(datasets)
    h = sha256_canonico(
        {
            "modo": "banco-binaria",
            "contrato": CONTRATO_4,
            "reglas": [
                [r.id, r.hash, list(r.temporalidades), r.publicacion, r.lado] for r in reglas
            ],
            "activos": activos_ok,
            "vencimientos": list(vencimientos),
            "minimo": minimo,
            "reparto": reparto,
            "pago": pago,
            "datasets": datasets,
            "cortes": cortes,
            "motor": core.MOTOR_VERSION,
            "calibracion": calibracion,
        }
    )
    rel = Path("resultados") / f"banco-{h[:16]}"
    return Preparado(
        reglas, fuente, activos_ok, datasets, cortes, h, almacen.raiz / rel, rel, avisos
    )


def _tareas(
    tipo: str,
    p: Preparado,
    almacen: Almacen,
    filas_por_activo: dict[str, list[dict[str, Any]]],
    vencimientos: tuple[int, ...],
    minimo: int,
    reparto: float,
    pago: float,
    carpeta_tipo: str,
) -> tuple[list[bc.Tarea], list[Path]]:
    """Las tareas de los activos cuyo fichero aún no existe, y los ficheros de todos."""
    pend: list[bc.Tarea] = []
    ficheros: list[Path] = []
    for s in p.activos:
        ruta = p.carpeta / carpeta_tipo / f"{s}.json"
        ficheros.append(ruta)
        if ruta.exists():
            continue
        pend.append(
            bc.Tarea(
                tipo,
                str(almacen.raiz),
                s,
                p.datasets[s],
                p.cortes[s],
                p.reglas,
                p.fuente,
                reparto,
                pago,
                vencimientos,
                minimo,
                filas_por_activo.get(s, []),
                str(ruta),
            )
        )
    return pend, ficheros


def _ejecutar(tareas: list[bc.Tarea], workers: int) -> None:
    """Las tareas, de una en una o en procesos aparte (uno por activo). Los ficheros se escriben de
    golpe: una tarea cortada no deja nada a medias."""
    if not tareas:
        return
    if workers <= 1 or len(tareas) == 1:
        for t in tareas:
            bc.trabajar(t)
        return
    with ProcessPoolExecutor(max_workers=min(workers, len(tareas))) as pool:
        for _ in pool.map(bc.trabajar, tareas):
            pass


# --- 1. La matriz -------------------------------------------------------------------------------


def matriz(
    *,
    almacen: Almacen,
    registro: Registro,
    indice: Path,
    salida: Path,
    raiz: Path | None = None,
    fuente: bc.Senales | None = None,
    activos: list[str] | None = None,
    workers: int = 1,
    vencimientos: tuple[int, ...] = VENCIMIENTOS,
    minimo: int = bc.MINIMO,
    reparto: float = cm.REPARTO,
    pago: float = PAGO,
    calibracion: str | None = None,
    progreso: Progreso | None = None,
) -> dict[str, Any]:
    """Escribe la matriz en `salida` y la devuelve. No mide ningún resultado ni anota ninguna
    prueba: solo cuenta contratos con las señales."""
    p = _preparar(
        almacen,
        registro,
        indice,
        raiz,
        fuente,
        activos,
        vencimientos,
        minimo,
        reparto,
        pago,
        calibracion,
    )
    avisar(progreso, "matriz", 1, 2)
    pend, ficheros = _tareas(
        "matriz", p, almacen, {}, vencimientos, minimo, reparto, pago, "matriz"
    )
    _ejecutar(pend, workers)
    filas: list[dict[str, Any]] = []
    for f in ficheros:
        filas += json.loads(f.read_text(encoding="utf-8"))["filas"]
    filas.sort(key=lambda x: (x["regla"], x["simbolo"], x["tf"], x["vencimiento"]))
    datos = {
        "version": 1,
        "contrato": CONTRATO_4,
        "huella": p.huella,
        "minimo": minimo,
        "reparto": reparto,
        "pago": pago,
        "vencimientos": list(vencimientos),
        "activos": p.activos,
        "datasets": p.datasets,
        "cortes": p.cortes,
        "reglas": [
            {
                "id": r.id,
                "hash": r.hash,
                "temporalidades": list(r.temporalidades),
                "publicacion": r.publicacion,
                "lado": r.lado,
            }
            for r in p.reglas
        ],
        "filas": filas,
        "pruebas": sum(f["mide"] for f in filas),
        "calibracion": calibracion,
    }
    bc.escribir_json(Path(salida), datos)
    avisar(progreso, "matriz", 2, 2)
    return dict(json.loads(Path(salida).read_text(encoding="utf-8")))


# --- 2. La campaña ------------------------------------------------------------------------------


def _prueba(
    p: Preparado,
    regla: bc.Regla,
    simbolo: str,
    tf: str,
    v: int,
    tramo: str,
    desde: str | None,
    hasta: str | None,
    metricas: dict[str, Any] | None,
    selecciona: bool,
    calibracion: str | None,
) -> Prueba:
    params: dict[str, Any] = {
        "binaria.regla": regla.id,
        "binaria.vencimiento": v,
        "binaria.contrato": CONTRATO_4,
        "direccion": regla.direccion,
        "campana": p.huella[:16],
    }
    if calibracion:
        params["calibracion"] = calibracion
    return Prueba(
        hash_logica=regla.hash,
        hash_familia=sha256_canonico({"banco": p.huella}),
        dataset_id=p.datasets[simbolo],
        simbolo=simbolo,
        timeframe=tf,
        tramo=tramo,
        desde=desde,
        hasta=hasta,
        tipo="quantlab",
        cuenta_seleccion=selecciona and not calibracion,
        params=params,
        costes_hash=costes_de(fichas_ejemplo()[simbolo], Config()).hash,
        semilla=0,
        metricas=metricas,
        manifiesto_ruta=(p.rel / "campana.json").as_posix(),
    )


def campana(
    *,
    almacen: Almacen,
    registro: Registro,
    indice: Path,
    matriz_ruta: Path,
    raiz: Path | None = None,
    fuente: bc.Senales | None = None,
    activos: list[str] | None = None,
    workers: int = 1,
    reparto: float = cm.REPARTO,
    pago: float = PAGO,
    minimo: int = bc.MINIMO,
    calibracion: str | None = None,
    progreso: Progreso | None = None,
) -> ResultadoBanco:
    mz = bc.leer_json(Path(matriz_ruta))
    if mz is None:
        raise ErrorMatriz(f"no existe la matriz {matriz_ruta}: se lanza aparte, antes de medir")
    vencimientos = tuple(mz["vencimientos"])
    p = _preparar(
        almacen,
        registro,
        indice,
        raiz,
        fuente,
        activos,
        vencimientos,
        mz["minimo"],
        reparto,
        pago,
        calibracion,
    )
    if mz["huella"] != p.huella:
        raise ErrorMatriz(
            "la huella de la matriz no es la de estas reglas, activos y datos: "
            f"{mz['huella'][:16]} frente a {p.huella[:16]}"
        )
    por_id = {r.id: r for r in p.reglas}
    carpeta = p.carpeta
    carpeta.mkdir(parents=True, exist_ok=True)
    total = 4
    avisos = list(p.avisos)

    # 1. Descubrimiento, por activo, sobre las combinaciones que la matriz dejó medir.
    avisar(progreso, "descubrimiento", 1, total)
    filas_m: dict[str, list[dict[str, Any]]] = {}
    for f in mz["filas"]:
        if f["mide"]:
            filas_m.setdefault(f["simbolo"], []).append(f)
    con_filas = {s: v for s, v in filas_m.items() if s in p.datasets}
    pend, _ = _tareas(
        "descubrimiento",
        _con(p, [s for s in p.activos if s in con_filas]),
        almacen,
        con_filas,
        vencimientos,
        mz["minimo"],
        reparto,
        pago,
        "descubrimiento",
    )
    _ejecutar(pend, workers)
    desc: dict[str, dict[str, Any]] = {}
    for s in p.activos:
        d = bc.leer_json(carpeta / "descubrimiento" / f"{s}.json")
        if d is not None:
            desc[s] = d
    solas = [f for s in sorted(desc) for f in desc[s]["filas"]]
    bc.corregir(solas)
    hipotesis = [f for f in solas if f["hipotesis"]]

    # 2. Las hipótesis, fijadas y anotadas **antes** de mirar la confirmación.
    ruta_hip = carpeta / "hipotesis.json"
    fijadas = bc.leer_json(ruta_hip)
    resumen = [[h["regla"], h["simbolo"], h["tf"], h["vencimiento"]] for h in hipotesis]
    if fijadas is not None and fijadas["hipotesis"] != resumen:
        raise ErrorMatriz("las hipótesis ya fijadas no son las que salen del descubrimiento")
    registro.registrar_varias(
        [
            _prueba(
                p,
                por_id[f["regla"]],
                f["simbolo"],
                f["tf"],
                f["vencimiento"],
                "is",
                desc[f["simbolo"]]["tfs"][f["tf"]]["desde"],
                desc[f["simbolo"]]["tfs"][f["tf"]]["frontera"],
                {"n": f["medida"]["n"], "acierto": f["medida"]["acierto"], "p": f["medida"]["p"]},
                True,
                calibracion,
            )
            for f in solas
        ]
    )
    if fijadas is None:
        bc.escribir_json(ruta_hip, {"huella": p.huella, "hipotesis": resumen})
    previas = []
    for h in hipotesis:
        r = por_id[h["regla"]]
        fe = desc[h["simbolo"]]["tfs"][h["tf"]]
        previas.append(
            _prueba(
                p,
                r,
                h["simbolo"],
                h["tf"],
                h["vencimiento"],
                "oos",
                fe["frontera"],
                fe["hasta"],
                None,
                False,
                calibracion,
            )
        )
        if r.publicacion_ns > _ns(fe["frontera"]):  # el tramo posterior a su fecha, también antes
            previas.append(
                _prueba(
                    p,
                    r,
                    h["simbolo"],
                    h["tf"],
                    h["vencimiento"],
                    "oos",
                    r.publicacion,
                    fe["hasta"],
                    None,
                    False,
                    calibracion,
                )
            )
    registro.registrar_varias(previas)

    # 3. Confirmación, una vez por hipótesis.
    avisar(progreso, "confirmacion", 2, total)
    hip_por_activo: dict[str, list[dict[str, Any]]] = {}
    for h in hipotesis:
        hip_por_activo.setdefault(h["simbolo"], []).append(h)
    pend, _ = _tareas(
        "confirmacion",
        _con(p, sorted(hip_por_activo)),
        almacen,
        hip_por_activo,
        vencimientos,
        mz["minimo"],
        reparto,
        pago,
        "confirmacion",
    )
    _ejecutar(pend, workers)
    confs: list[dict[str, Any]] = []
    for s in sorted(hip_por_activo):
        confs += bc.leer_json(carpeta / "confirmacion" / f"{s}.json")["filas"]

    # 4. Corrección entre las hipótesis, fecha de publicación y candidatas.
    avisar(progreso, "resultado", 3, total)
    filas = bc.resolver(hipotesis, confs, por_id)
    datos = {
        "modo": "banco-binaria",
        "contrato": CONTRATO_4,
        "huella": p.huella,
        "calibracion": calibracion,
        "pago": pago,
        "reparto": reparto,
        "minimo": mz["minimo"],
        "vencimientos": list(vencimientos),
        "activos": p.activos,
        "cortes": p.cortes,
        "embudo": bc.embudo(mz, filas),
        "hipotesis": sorted(
            filas, key=lambda h: (h["regla"], h["simbolo"], h["tf"], h["vencimiento"])
        ),
        "candidatas": sorted(
            (h for h in filas if h["candidata"]),
            key=lambda h: (h["regla"], h["simbolo"], h["tf"], h["vencimiento"]),
        ),
        "avisos": avisos,
    }
    bc.escribir_json(carpeta / "campana.json", datos)
    avisar(progreso, "listo", total, total)
    return ResultadoBanco(
        carpeta, json.loads((carpeta / "campana.json").read_text("utf-8")), avisos
    )


class ErrorMatriz(bc.ErrorBanco):
    pass


def _con(p: Preparado, activos: list[str]) -> Preparado:
    from dataclasses import replace

    return replace(p, activos=activos)


def _ns(iso: str) -> int:
    from core.flujos.backtest import a_ns

    return int(a_ns(iso))


# --- 3. Tiempos ---------------------------------------------------------------------------------


def tiempos(
    *,
    almacen: Almacen,
    registro: Registro,
    indice: Path,
    activo: str,
    n_reglas: int,
    salida: Path,
    raiz: Path | None = None,
    fuente: bc.Senales | None = None,
    vencimientos: tuple[int, ...] = VENCIMIENTOS,
    reparto: float = cm.REPARTO,
    pago: float = PAGO,
) -> dict[str, Any]:
    """Cuánto tarda una regla en un activo con `n_reglas` reglas del índice (las primeras por id):
    el mercado, las señales, la matriz y el descubrimiento de lo que la matriz deja medir. No anota
    ninguna prueba."""
    raiz = Path(raiz) if raiz is not None else RAIZ_REPO
    todas = bc.cargar_indice(Path(indice), raiz, verificar_hash=fuente is None)
    reglas = todas[:n_reglas]
    if not reglas:
        raise bc.ErrorBanco("no hay reglas con las que medir tiempos")
    fuente = fuente or bc.SenalesDeGrafos(reglas, raiz)
    ds = elegir_dataset(almacen, activo, None)
    ts = almacen.leer(ds.dataset_id, activo, almacen.tf_base(ds, activo)).column("ts")
    corte = asegurar_corte(registro, activo, almacen.tf_base(ds, activo), ts.to_numpy())
    tfs = sorted({tf for r in reglas for tf in r.temporalidades})
    seg: dict[str, float] = {}
    t0 = time.perf_counter()
    mercados = bc.construir_mercados(almacen, activo, tfs, ds.dataset_id, corte)
    seg["mercado"] = time.perf_counter() - t0
    a = bc.Activo(activo, mercados, fuente, reparto)
    t1 = time.perf_counter()
    for r in reglas:
        for tf in r.temporalidades:
            a.senal(r, tf)
    seg["senales"] = time.perf_counter() - t1
    t2 = time.perf_counter()
    filas = bc.contar_matriz(a, reglas, vencimientos)
    seg["matriz"] = time.perf_counter() - t2
    t3 = time.perf_counter()
    medidas = bc.descubrir_activo(
        a, {r.id: r for r in reglas}, [f for f in filas if f["mide"]], pago
    )
    seg["descubrimiento"] = time.perf_counter() - t3
    seg["total"] = time.perf_counter() - t0
    seg["por_regla"] = seg["total"] / len(reglas)
    datos = {
        "activo": activo,
        "reglas": len(reglas),
        "tfs": tfs,
        "vencimientos": list(vencimientos),
        "filas_matriz": len(filas),
        "filas_medidas": len(medidas["filas"]),
        "barras": {tf: int(m.barra.n) for tf, m in mercados.items()},
        "segundos": {k: round(v, 3) for k, v in seg.items()},
    }
    bc.escribir_json(Path(salida), datos)
    return dict(json.loads(Path(salida).read_text(encoding="utf-8")))


# --- 4. El informe ------------------------------------------------------------------------------


def _pct(x: float | None) -> str:
    return "—" if x is None else f"{100 * x:.1f} %".replace(".", ",")


def _num(v: Any) -> str:
    if isinstance(v, bool) or v is None:
        return "—"
    if isinstance(v, int | float):
        return str(int(v))
    if isinstance(v, list | dict):
        return str(len(v))
    return "—"


def _cifras_recuento(rec: dict[str, Any] | None) -> dict[str, str]:
    """Fuentes (ficheros leídos), fichas válidas, fichas montables y reglas montables de
    `recuento.json` (`ficheros`, `fichas`, `montables`); también las claves planas antiguas. Lo que
    no esté, un guion."""
    vacio = {"ficheros": "—", "fichas": "—", "montables": "—", "reglas": "—"}
    if not rec:
        return vacio
    f, fi, mo = rec.get("ficheros"), rec.get("fichas"), rec.get("montables")
    out = dict(vacio)
    if isinstance(f, dict):
        out["ficheros"] = _num(f.get("leidos", f.get("candidatos")))
    elif "fuentes" in rec:
        out["ficheros"] = _num(rec["fuentes"])
    if isinstance(fi, dict) and "total" in fi:
        out["fichas"] = _num(int(fi["total"]) - len(fi.get("invalidas") or []))
    elif fi is not None and not isinstance(fi, dict):
        out["fichas"] = _num(fi)
    if isinstance(mo, dict):
        out["montables"] = _num(mo.get("fichas"))
        out["reglas"] = _num(mo.get("reglas"))
    elif "montables_binaria" in rec:
        out["reglas"] = _num(rec["montables_binaria"])
    return out


def _g(x: float | None) -> str:
    return "—" if x is None else f"{x:.3g}".replace(".", ",")


def _tabla_calibracion(cal: dict[str, Any] | None) -> list[str]:
    """La calibración: señales al azar (cuántas pasadas dan algo) y ventaja plantada (cuántas veces
    la cadena entera la detecta, por acierto plantado y número de contratos)."""
    if not cal:
        return []
    out = ["## Calibración", ""]
    az = cal.get("azar")
    if az:
        muestra = (
            f"; muestra de la matriz: {az['muestra']['descripcion']}" if az.get("muestra") else ""
        )
        cumple = "se cumple" if az["cumple"] else "NO se cumple"
        out += [
            "**Señales al azar**, con la misma frecuencia por hora que cada regla "
            f"({az['semillas']} semillas{muestra}): {az['pasadas_con_alguna']} de "
            f"{az['semillas']} pasadas tienen alguna hipótesis confirmada o candidata (criterio: "
            f"como mucho {az['maximo']}; {cumple}).",
            "",
            "| Semilla | Hipótesis | Confirmadas | Candidatas |",
            "|---|---|---|---|",
        ]
        out += [
            f"| {x['semilla']} | {x['hipotesis']} | {x['confirmadas']} | {x['candidatas']} |"
            for x in az["por_semilla"]
        ]
        out.append("")
    pl = cal.get("plantada")
    if pl:
        out += [
            f"**Ventaja plantada** en {pl['activo']} {pl['tf']} (copia en memoria) en la entrada "
            f"de las barras de las {pl['hora']}:00 del servidor, vencimiento 1, "
            f"{pl['repeticiones']} repeticiones por celda; la prueba se corrige como si la matriz "
            f"de {pl['familia']} pruebas estuviera entera. Detección de la cadena entera "
            "(descubrimiento y confirmación):",
            "",
            "| Acierto plantado | Acierto medido | Contratos (descubrimiento) | Detectada |",
            "|---|---|---|---|",
        ]
        out += [
            f"| {_pct(x['acierto_objetivo'])} | {_pct(x['acierto_medio'])} | {x['contratos']} | "
            f"{x['detectadas']} de {x['repeticiones']} |"
            for x in pl["filas"]
        ]
        out.append("")
    return out


def informe_md(
    datos: dict[str, Any],
    recuento: dict[str, Any] | None = None,
    calibracion: dict[str, Any] | None = None,
) -> str:
    """El informe de la campaña como texto. Las fuentes, las fichas y las montables salen de
    `docs/banco/recuento.json`; si no existe, esa parte queda vacía."""
    e = datos["embudo"]
    rc = _cifras_recuento(recuento)
    out = [
        "# Campaña binaria del banco de reglas",
        "",
        f"Contrato {datos['contrato']} (tasa base por hora, sin huecos, sin barras anómalas, "
        "un solo "
        f"lado por regla; la tasa base se estratifica por hora y por el signo de la barra de la "
        f"señal), pago del {_pct(datos['pago'])}, vencimientos "
        f"{', '.join(str(v) for v in datos['vencimientos'])}. Huella `{datos['huella'][:16]}`. "
        f"Activos: {len(datos['activos'])}.",
        "",
        "## El embudo",
        "",
        "| Etapa | Número |",
        "|---|---|",
        f"| Ficheros de fuentes leídos | {rc['ficheros']} |",
        f"| Fichas válidas | {rc['fichas']} |",
        f"| Fichas montables | {rc['montables']} |",
        f"| Reglas montables (un grafo por lado) | {rc['reglas']} |",
        f"| Combinaciones de la matriz | {e['matriz']} |",
        f"| Pruebas medidas (matriz con {datos['minimo']} contratos o más) | {e['pruebas']} |",
        f"| Hipótesis (q < 0,05 y estables en tercios) | {e['hipotesis']} |",
        f"| Confirmadas | {e['confirmadas']} |",
        f"| Contaminadas por la fecha de publicación | {e['contaminadas']} |",
        f"| Candidatas | {e['candidatas']} |",
        f"| Solo seguimiento | {e['solo_seguimiento']} |",
        "",
        "## Candidatas",
        "",
    ]
    cands = datos["candidatas"]
    if not cands:
        out += ["Ninguna regla es candidata.", ""]
    else:
        out += [
            "| Regla | Activo | TF | Lado | Venc. | Publicación | Estado | Confirmación "
            "(exigido; solo por hora) | Tramo posterior (p; umbral) |",
            "|---|---|---|---|---|---|---|---|---|",
        ]
        for h in cands:
            c, q = h["confirmacion"], h["posterior"]
            conf = (
                f"{c['n']} contratos, {_pct(c['acierto'])} frente a {_pct(c['exigido'])} "
                f"({_pct(c.get('base_hora'))})"
            )
            if h["contaminada"]:
                conf += " (contaminada: no cuenta)"
            post = "—"
            if q is not None:
                cd = h.get("candidatura") or {}
                post = (
                    f"{q['n']} contratos, {_pct(q['acierto'])} frente a {_pct(q['exigido'])} "
                    f"(p {_g(q.get('p'))}; umbral {_g(cd.get('umbral'))}, m = {cd.get('m', '—')})"
                )
            out.append(
                f"| {h['regla']} | {h['simbolo']} | {h['tf']} | {h['lado']} | {h['vencimiento']} | "
                f"{h['publicacion'][:10]} | {h['estado']} | {conf} | {post} |"
            )
        out.append("")
    solo = [h for h in datos["hipotesis"] if h["estado"] == "solo_seguimiento"]
    if solo:
        out += ["## Solo seguimiento", ""]
        out += [
            f"- {h['regla']} en {h['simbolo']} {h['tf']} a {h['vencimiento']} barras "
            f"(publicada el {h['publicacion'][:10]}; tramo posterior: "
            f"{h['posterior']['n'] if h['posterior'] else 0} contratos)"
            for h in solo
        ]
        out.append("")
    out += [
        "Una confirmación en un tramo que la regla pudo ver al publicarse no cuenta "
        "(contaminada) y "
        "no entra en la corrección de las demás. Entonces la candidata necesita las tres a la vez: "
        f"{bc.MIN_POSTERIOR} contratos o más del tramo posterior a su fecha, una binomial a una "
        "cola de ese tramo con p menor que 0,05 entre m (las contaminadas con tramo posterior "
        "medible de toda la campaña) y que su confirmación contaminada no la contradiga (acierto "
        "por encima de lo exigido). Las candidatas no son resultados: pasan al examen del "
        "holdout (con permiso, con el umbral dividido entre las examinadas) y al seguimiento.",
        "",
        "Las reglas se evalúan al cierre de la barra y entran en la apertura de la siguiente; una "
        "regla que la fuente decide dentro de la barra es una regla derivada, no la original.",
        "",
    ]
    out += _tabla_calibracion(calibracion)
    out += [NOTA, ""]
    return "\n".join(out)


def escribir_informe(
    carpeta: Path,
    salida: Path = RUTA_INFORME,
    recuento: Path | None = RUTA_RECUENTO,
    calibracion: Path | None = RUTA_CALIBRACION,
) -> Path:
    datos = json.loads((Path(carpeta) / "campana.json").read_text(encoding="utf-8"))
    rec = None
    if recuento is not None and Path(recuento).exists():
        rec = json.loads(Path(recuento).read_text(encoding="utf-8"))
    cal = None
    if calibracion is not None and Path(calibracion).exists():
        cal = json.loads(Path(calibracion).read_text(encoding="utf-8"))
    Path(salida).parent.mkdir(parents=True, exist_ok=True)
    Path(salida).write_text(informe_md(datos, rec, cal), encoding="utf-8")
    return Path(salida)


_ = (np, Callable)  # los tipos que importan los módulos que lo usan
