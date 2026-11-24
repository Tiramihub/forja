"""Flujos binarios (plan de la fase 10, ADR-0056): la campaña binaria y una regla propia.

**La campaña** (`resultados/binarias-<huella>/`), en pasos reanudables como la de la fase 9:

1. Descubrimiento por activo (`descubrimiento/<activo>.json`): cada patrón, vencimiento y
   dirección como contrato, en el primer tramo de los datos anteriores al corte.
2. Corrección sobre toda la campaña y registro de lo mirado.
3. Parejas (`parejas/<activo>.json`): dos hipótesis del mismo mercado, vencimiento y dirección;
   corrección sobre todas las parejas y registro.
4. Confirmación (`confirmacion.json`): cada hipótesis (sola o pareja) se anota en el registro y se
   mide una vez en el tramo siguiente.

**Una regla propia** (`resultados/binaria-<huella>/`): la señal de la orden de un grafo, medida como
contrato antes del corte (descubrimiento, confirmación y todo), y su examen del holdout aparte.

Nada de esto ejecuta contratos: Forja solo los mide.
"""

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np

import core
from core.binarias import (
    CONTRATO_3,
    CONTRATO_4,
    PAGO,
    RETRASO,
    VENCIMIENTOS,
    MedidaBinaria,
    MedidaV4,
    contratos,
    equilibrio,
    medir,
    medir_de,
    resultados,
    resultados_de,
    resultados_degradados,
    sensibilidad_al_pago,
)
from core.binarias import campana as cb
from core.binarias.cotizacion import DIAS as DIAS_SPREAD
from core.binarias.cotizacion import SOSPECHOSA
from core.binarias.cotizacion import UMBRAL as UMBRAL_SPREAD
from core.campana import medir as cm
from core.campana.patrones import VERSION, grafo, juntar, patrones
from core.canonico import sha256_canonico
from core.data.almacen import Almacen
from core.data.ficha import fichas_ejemplo
from core.data.formato import ts_a_iso
from core.data.remuestreo import TF_NS
from core.engine.compilar import evaluar_series
from core.engine.mercado import ErrorMercado, Mercado, construir
from core.engine.motor import Config
from core.flujos.backtest import (
    ErrorBacktest,
    a_ns,
    costes_de,
    elegir_dataset,
    params_de,
    serie_conversion,
)
from core.flujos.quantlab import _escribir, _limpio, mercado_hasta_corte, mercados_hasta_corte
from core.graph.catalogo import CATALOGO
from core.graph.esquema import Grafo
from core.graph.hash import hash_familia, hash_logica
from core.progreso import Progreso, avisar
from core.quantlab.herramientas import normalizar
from core.trials.registro import Prueba, Registro

TFS = ("M5", "M15")
# 2: sin contratos solapados (revisión de la fase 10). 3: sin los que entran o vencen en una barra
# de spread anómalo (fase 11, ADR-0057). Entra en la huella.
CONTRATO = "3"
# Lo que suelen ofrecer los brókers de binarias: los pares de forex y el oro (respuesta 4).
DIVISAS = ("AUD", "CAD", "CHF", "EUR", "GBP", "JPY", "NZD", "USD")
ERRORES_DE_DATOS = (ErrorBacktest, ErrorMercado, OSError)


@dataclass
class ResultadoBinarias:
    carpeta: Path
    datos: dict[str, Any]
    avisos: list[str] = field(default_factory=list)


def activos_binarias(almacen: Almacen) -> list[str]:
    """Los pares de forex y el oro del almacén que tienen ficha."""
    fichas = fichas_ejemplo()
    todos = {s for d in almacen.listar() for s in d.simbolos if s in fichas}
    forex = {s for s in todos if len(s) == 6 and s[:3] in DIVISAS and s[3:] in DIVISAS}
    return sorted(forex | ({"XAUUSD"} & todos))


def _leer(ruta: Path) -> Any:
    return json.loads(ruta.read_text(encoding="utf-8")) if ruta.exists() else None


def _fila(d: dict[str, Any]) -> cb.FilaBinaria:
    return cb.FilaBinaria(
        d["seccion"],
        d["patron"],
        d["vencimiento"],
        d["direccion"],
        (MedidaV4 if "contrato" in d["medida"] else MedidaBinaria)(**d["medida"]),
        d["estable"],
        list(d["claves"]),
        d.get("hipotesis", False),
    )


def _mercados(
    s: str, tfs: list[str], almacen: Almacen, registro: Registro, ds: str, reparto: float
) -> tuple[dict[str, tuple[Mercado, cm.Tramos, dict[str, np.ndarray]]], str, str]:
    ms, _, ds_id, corte, _ = mercados_hasta_corte(s, tfs, almacen, registro, ds)
    out = {}
    for m in ms:
        out[m.tf] = (m, cm.tramos(m, reparto), cm.senales(m, patrones(m.tf)))
    return out, ds_id, corte


def _hash(s: str, tf: str, f: cb.FilaBinaria) -> str:
    return sha256_canonico(
        {"binaria": f.claves, "simbolo": s, "tf": tf, "v": f.vencimiento, "d": f.direccion}
    )


def _prueba(
    s: str,
    tf: str,
    f: cb.FilaBinaria,
    familia: str,
    ds: str,
    tramo: str,
    desde: str | None,
    hasta: str | None,
    corta: str,
    rel: Path,
    selecciona: bool = True,
) -> Prueba:
    return Prueba(
        hash_logica=_hash(s, tf, f),
        hash_familia=familia,
        dataset_id=ds,
        simbolo=s,
        timeframe=tf,
        tramo=tramo,
        desde=desde,
        hasta=hasta,
        tipo="quantlab",
        cuenta_seleccion=selecciona,
        params={
            "binaria.patron": " + ".join(f.claves),
            "binaria.vencimiento": f.vencimiento,
            "direccion": f.direccion,
            "campana": corta,
        },
        costes_hash=costes_de(fichas_ejemplo()[s], Config()).hash,
        semilla=0,
        metricas=_limpio({"n": f.medida.n, "acierto": f.medida.acierto, "p": f.medida.p}),
        manifiesto_ruta=(rel / "binarias.json").as_posix(),
    )


def campana_binaria(
    *,
    almacen: Almacen,
    registro: Registro,
    activos: list[str] | None = None,
    tfs: list[str] | None = None,
    vencimientos: tuple[int, ...] = VENCIMIENTOS,
    pago: float = PAGO,
    reparto: float = cm.REPARTO,
    progreso: Progreso | None = None,
    contrato: str = CONTRATO,
) -> ResultadoBinarias:
    """La campaña de los patrones de la fase 9 como contratos. `contrato="4"` mide con el contrato
    de la fase 15 (la versión entra en la huella y en las pruebas); los dos lados de cada patrón se
    siguen midiendo, como en la campaña anterior, para poder compararlas."""
    if contrato not in (CONTRATO_3, CONTRATO_4):
        raise ErrorBacktest(f"contrato binario desconocido: {contrato!r}")
    activos = sorted(activos or activos_binarias(almacen))
    tfs = list(tfs or TFS)
    datasets = {s: elegir_dataset(almacen, s, None).dataset_id for s in activos}
    h = sha256_canonico(
        {
            "modo": "binaria",
            "contrato": contrato,
            "activos": activos,
            "tfs": tfs,
            "vencimientos": list(vencimientos),
            "pago": pago,
            "reparto": reparto,
            "datasets": datasets,
            "patrones": VERSION,
            "motor": core.MOTOR_VERSION,
        }
    )
    corta = h[:16]
    rel = Path("resultados") / f"binarias-{corta}"
    carpeta = almacen.raiz / rel
    for sub in ("descubrimiento", "parejas"):
        (carpeta / sub).mkdir(parents=True, exist_ok=True)
    familia = sha256_canonico({"campana": h})
    avisos: list[str] = []
    total = 2 * len(activos) + 2

    # 1. Descubrimiento.
    desc: dict[str, dict[str, Any]] = {}
    for k, s in enumerate(activos):
        avisar(progreso, f"descubrimiento {s}", k + 1, total)
        ruta = carpeta / "descubrimiento" / f"{s}.json"
        hecho = _leer(ruta)
        if hecho is None:
            try:
                mm, ds_id, corte = _mercados(s, tfs, almacen, registro, datasets[s], reparto)
            except ERRORES_DE_DATOS as e:
                avisos.append(f"{s}: no se pudo descubrir ({e}).")
                continue
            hecho = {"simbolo": s, "dataset_id": ds_id, "corte": corte, "tfs": {}}
            for tf, (m, t, sen) in mm.items():
                filas = cb.descubrir(m, patrones(tf), t, sen, vencimientos, pago, contrato=contrato)
                idx = np.flatnonzero(t.descubrimiento)
                hecho["tfs"][tf] = {
                    "desde": ts_a_iso(int(m.barra.ts[idx[0]])) if len(idx) else None,
                    "frontera": ts_a_iso(t.frontera_ns),
                    "hasta": ts_a_iso(int(m.barra.ts[-1])),
                    "barras": int(m.barra.n),
                    "filas": [f.a_dict() for f in filas],
                }
            _escribir(ruta.parent, ruta.name, _limpio(hecho))
            hecho = _leer(ruta)
        desc[s] = hecho

    # 2. Corrección y registro.
    solas = [
        (s, tf, _fila(f)) for s, d in desc.items() for tf, x in d["tfs"].items() for f in x["filas"]
    ]
    cb.corregir([f for *_, f in solas])
    registro.registrar_varias(
        [
            _prueba(
                s,
                tf,
                f,
                familia,
                desc[s]["dataset_id"],
                "is",
                desc[s]["tfs"][tf]["desde"],
                desc[s]["tfs"][tf]["frontera"],
                corta,
                rel,
            )
            for s, tf, f in solas
        ]
    )

    # 3. Parejas, por activo, con las hipótesis solas.
    pares: list[tuple[str, str, cb.FilaBinaria]] = []
    for k, s in enumerate(activos):
        avisar(progreso, f"parejas {s}", len(activos) + k + 1, total)
        suyas = [(tf, f) for ss, tf, f in solas if ss == s and f.hipotesis]
        ruta = carpeta / "parejas" / f"{s}.json"
        hecho = _leer(ruta)
        if hecho is None:
            hecho = {"tfs": {}}
            grupos: dict[tuple[str, int, int], int] = {}
            for tf, f in suyas:
                grupos[(tf, f.vencimiento, f.direccion)] = (
                    grupos.get((tf, f.vencimiento, f.direccion), 0) + 1
                )
            tfs_con = sorted({tf for (tf, _, _), n in grupos.items() if n >= 2})
            if tfs_con:
                mm, _, _ = _mercados(s, tfs_con, almacen, registro, desc[s]["dataset_id"], reparto)
                for tf, (m, t, sen) in mm.items():
                    hip = [f for ttf, f in suyas if ttf == tf]
                    hecho["tfs"][tf] = [
                        p.a_dict() for p in cb.parejas(m, hip, t, sen, pago, contrato)
                    ]
            _escribir(ruta.parent, ruta.name, _limpio(hecho))
            hecho = _leer(ruta)
        pares += [(s, tf, _fila(p)) for tf, lista in hecho["tfs"].items() for p in lista]
    cb.corregir([p for *_, p in pares])
    registro.registrar_varias(
        [
            _prueba(
                s,
                tf,
                p,
                familia,
                desc[s]["dataset_id"],
                "is",
                desc[s]["tfs"][tf]["desde"],
                desc[s]["tfs"][tf]["frontera"],
                corta,
                rel,
            )
            for s, tf, p in pares
        ]
    )

    # 4. Confirmación (una vez: la medida guardada no se repite).
    avisar(progreso, "confirmacion", total - 1, total)
    ruta_conf = carpeta / "confirmacion.json"
    conf = _leer(ruta_conf)
    hipotesis = [(s, tf, f) for s, tf, f in solas + pares if f.hipotesis]
    if conf is None:
        conf = _confirmar(
            hipotesis, desc, almacen, registro, familia, corta, rel, pago, reparto, contrato
        )
        _escribir(carpeta, "confirmacion.json", _limpio(conf))
        conf = _leer(ruta_conf)
    # La regla de cada confirmada, para abrirla en el lienzo o medirla con `forja binaria`.
    (carpeta / "estrategias").mkdir(exist_ok=True)
    for x in conf["hipotesis"]:
        if x["confirmada"]:
            pats = {p.clave: p for p in patrones(x["tf"])}
            lado = "largo" if x["direccion"] > 0 else "corto"
            g = grafo(juntar([pats[c] for c in x["claves"]]), lado, x["tf"], simbolo=x["simbolo"])
            x["estrategia"] = f"estrategias/{x['id']}.json"
            (carpeta / x["estrategia"]).write_text(
                g.model_dump_json(indent=2, exclude_none=True) + "\n", encoding="utf-8"
            )
    datos = _informe(
        h, contrato, activos, tfs, vencimientos, pago, reparto, desc, solas, pares, conf, avisos
    )
    _escribir(carpeta, "binarias.json", _limpio(datos))
    from core.reportes.binarias import generar_binarias

    (carpeta / "informe.html").write_text(generar_binarias(datos), encoding="utf-8")
    avisar(progreso, "listo", total, total)
    return ResultadoBinarias(carpeta, datos, avisos)


def _confirmar(
    hipotesis: list[tuple[str, str, cb.FilaBinaria]],
    desc: dict[str, dict[str, Any]],
    almacen: Almacen,
    registro: Registro,
    familia: str,
    corta: str,
    rel: Path,
    pago: float,
    reparto: float,
    contrato: str = CONTRATO,
) -> dict[str, Any]:
    filas: list[dict[str, Any]] = []
    medidas: list[MedidaBinaria] = []
    for s in sorted({s for s, _, _ in hipotesis}):
        suyas = [(tf, f) for ss, tf, f in hipotesis if ss == s]
        mm, ds_id, corte = _mercados(
            s, sorted({tf for tf, _ in suyas}), almacen, registro, desc[s]["dataset_id"], reparto
        )
        for tf, f in suyas:
            m, t, sen = mm[tf]
            registro.registrar(
                _prueba(
                    s,
                    tf,
                    f,
                    familia,
                    ds_id,
                    "oos",
                    desc[s]["tfs"][tf]["frontera"],
                    desc[s]["tfs"][tf]["hasta"],
                    corta,
                    rel,
                    selecciona=False,
                )
            )
            x = cb.confirmar(m, f, t, sen, pago, contrato)
            medidas.append(x)
            filas.append(
                {
                    "id": _hash(s, tf, f)[:12],
                    "simbolo": s,
                    "tf": tf,
                    "corte": corte,
                    "seccion": f.seccion,
                    "patron": f.patron,
                    "claves": f.claves,
                    "vencimiento": f.vencimiento,
                    "direccion": f.direccion,
                    "descubrimiento": f.medida.a_dict(),
                }
            )
    ok = cb.corregir_confirmaciones(medidas)
    for fila, x, o in zip(filas, medidas, ok, strict=True):
        fila["confirmacion"] = x.a_dict()
        fila["confirmada"] = o
    return {"hipotesis": filas}


def _informe(
    h: str,
    contrato: str,
    activos: list[str],
    tfs: list[str],
    vencimientos: tuple[int, ...],
    pago: float,
    reparto: float,
    desc: dict[str, dict[str, Any]],
    solas: list[tuple[str, str, cb.FilaBinaria]],
    pares: list[tuple[str, str, cb.FilaBinaria]],
    conf: dict[str, Any],
    avisos: list[str],
) -> dict[str, Any]:
    hs = conf["hipotesis"]
    embudo = {
        "mirados": len(solas),
        "hipotesis": sum(f.hipotesis for *_, f in solas),
        "parejas": len(pares),
        "hipotesis_parejas": sum(f.hipotesis for *_, f in pares),
        "confirmadas": sum(x["confirmada"] for x in hs),
        "rentables": sum(x["confirmada"] and x["confirmacion"]["rendimiento"] > 0 for x in hs),
    }
    return {
        "modo": "binaria",
        **({"contrato": contrato} if contrato != CONTRATO_3 else {}),
        "huella": h,
        "activos": activos,
        "tfs": tfs,
        "vencimientos": list(vencimientos),
        "pago": pago,
        "equilibrio": equilibrio(pago),
        "reparto": reparto,
        "patrones_version": VERSION,
        "mercados": [
            {
                "simbolo": s,
                "corte": d["corte"],
                **{
                    tf: {k: x[k] for k in ("desde", "frontera", "hasta", "barras")}
                    for tf, x in d["tfs"].items()
                },
            }
            for s, d in desc.items()
        ],
        "embudo": embudo,
        "hipotesis": sorted(
            hs, key=lambda x: (not x["confirmada"], -(x["confirmacion"]["acierto"] or 0))
        ),
        "avisos": avisos,
    }


# --- una regla propia -----------------------------------------------------------------------


def senal_y_direccion(g: Grafo, m: Mercado) -> tuple[np.ndarray, int]:
    """La señal de la (única) orden del grafo y su dirección. Un contrato es de un lado: una regla
    con órdenes de los dos lados se mide por separado."""
    ordenes = [n for n in g.nodos if CATALOGO.obtener(n.tipo).categoria == "orden"]
    if len(ordenes) != 1:
        raise ErrorBacktest("para medirla como binaria, la regla necesita una sola orden")
    o = ordenes[0]
    lado = o.params.get("direccion")
    valor = getattr(lado, "valor", "largo")
    if valor not in ("largo", "corto"):
        raise ErrorBacktest("la orden tiene que ser de un lado (largo o corto)")
    ref = o.entradas.get("senal")
    if ref is None:
        raise ErrorBacktest("la orden no tiene señal")
    ev = evaluar_series(g, m)
    v = np.asarray(ev.resolver(normalizar(g, ref)), dtype=float)
    return np.isfinite(v) & (v != 0.0), 1 if valor == "largo" else -1


def _degradadas(
    m: Mercado,
    senal: np.ndarray,
    direccion: int,
    vencimiento: int,
    pago: float,
    tramos: dict[str, np.ndarray],
    contrato: str,
    avisos: list[str],
) -> dict[str, Any] | None:
    """La medida con ejecución degradada (fase 19, ADR-0066) en cada tramo: un minuto de retraso y
    medio diferencial en contra. Sin M1 de base no se puede medir y se avisa."""
    if m.tf_base != "M1":
        avisos.append(f"sin ejecución degradada: los datos de base son {m.tf_base}, no M1")
        return None
    rd = resultados_degradados(m, vencimiento, contrato)
    medidas = {k: medir_de(m, rd, senal, direccion, pago, v, contrato).a_dict()
               for k, v in tramos.items()}  # fmt: skip
    return {"retraso_min": RETRASO, "medio_diferencial": True, "medidas": medidas}


def binaria_regla(
    estrategia: Path,
    simbolo: str,
    tf: str | None,
    *,
    almacen: Almacen,
    registro: Registro,
    vencimiento: int = 1,
    pago: float = PAGO,
    reparto: float = cm.REPARTO,
    contrato: str = CONTRATO_3,
) -> ResultadoBinarias:
    """La regla como contrato, con los datos hasta el corte del holdout. Con `contrato="4"` (fase
    15, ADR-0061): tasa base por hora, sin huecos y sin barras de spread anómalo; la versión entra
    en la carpeta y en la identidad de la prueba, así que no se mezcla con la del contrato 3."""
    from core.graph.migrar import cargar_fichero

    if contrato not in (CONTRATO_3, CONTRATO_4):
        raise ErrorBacktest(f"contrato binario desconocido: {contrato!r}")
    v4 = contrato == CONTRATO_4

    g = cargar_fichero(estrategia)
    tf = tf or g.timeframe
    m, ficha, ds_id, corte, avisos = mercado_hasta_corte(simbolo, tf, almacen, registro)
    senal, d = senal_y_direccion(g, m)
    r = resultados(m, vencimiento)
    t = cm.tramos(m, reparto)
    from core.binarias import tramo_de_contratos

    tramos = {
        "descubrimiento": tramo_de_contratos(m, t.descubrimiento, t.frontera_ns, True, vencimiento),
        "confirmacion": tramo_de_contratos(m, t.confirmacion, t.frontera_ns, False, vencimiento),
        "todo": r.valido.copy(),
    }
    if v4:  # el contrato 4 ya quita las barras anómalas y los huecos: esa es su medida
        r_v4 = resultados_de(m, vencimiento, contrato)
        medidas = {
            k: medir_de(m, r_v4, senal, d, pago, v, contrato).a_dict() for k, v in tramos.items()
        }
        limpias = medidas
    else:
        medidas = {k: medir(r, senal, d, pago, v).a_dict() for k, v in tramos.items()}
        # La misma medida sin los contratos que entran o vencen en una barra de spread anómalo
        # (fase 11): si cambia mucho, la regla depende de la cotización y no del mercado.
        r_limpio = resultados(m, vencimiento, sin_anomalas=True)
        limpias = {k: medir(r_limpio, senal, d, pago, v).a_dict() for k, v in tramos.items()}
    degradada = _degradadas(m, senal, d, vencimiento, pago, tramos, contrato, avisos)
    sel = contratos(senal, r.valido, vencimiento)
    anomalos = float(r.anomalo[sel].mean()) if r.anomalo is not None and sel.any() else 0.0
    cotizacion = {
        "anomalos": anomalos,
        "sospechosa": anomalos > SOSPECHOSA,
        "umbral": UMBRAL_SPREAD,
        "dias": DIAS_SPREAD,
        "medidas": limpias,
    }
    todo_m = medidas["todo"]
    sens = sensibilidad_al_pago(todo_m["aciertos"], todo_m["n"], todo_m["base"])
    clave = {
        "estrategia": hash_logica(g),
        "simbolo": simbolo,
        "tf": m.tf,
        "v": vencimiento,
        "pago": pago,
        "dataset": ds_id,
        "corte": corte,
    } | ({"contrato": contrato} if v4 else {})  # el 3 conserva su carpeta de siempre
    rel = Path("resultados") / f"binaria-{sha256_canonico(clave)[:16]}"
    carpeta = almacen.raiz / rel
    carpeta.mkdir(parents=True, exist_ok=True)
    todo = medidas["todo"]
    registro.registrar(
        Prueba(
            hash_logica=hash_logica(g),
            hash_familia=hash_familia(g),
            dataset_id=ds_id,
            simbolo=simbolo,
            timeframe=m.tf,
            tramo="is",
            desde=ts_a_iso(int(m.barra.ts[0])),
            hasta=ts_a_iso(int(m.barra.ts[-1])),
            tipo="quantlab",
            params=params_de(g)
            | {"binaria.vencimiento": vencimiento, "binaria.pago": pago}
            | ({"binaria.contrato": contrato} if v4 else {}),
            costes_hash=costes_de(ficha, Config()).hash,
            semilla=0,
            metricas=_limpio({"n": todo["n"], "acierto": todo["acierto"], "p": todo["p"]}),
            manifiesto_ruta=(rel / "binaria.json").as_posix(),
        )
    )
    (carpeta / "estrategia.json").write_text(
        g.model_dump_json(indent=2, exclude_none=True) + "\n", encoding="utf-8"
    )
    datos = _limpio(
        {
            "modo": "binaria",
            "simbolo": simbolo,
            "tf": m.tf,
            "vencimiento": vencimiento,
            "pago": pago,
            "equilibrio": equilibrio(pago),
            "direccion": d,
            **({"contrato": contrato} if v4 else {}),
            "corte": corte,
            "frontera": ts_a_iso(t.frontera_ns),
            "medidas": medidas,
            **({"degradada": degradada} if degradada is not None else {}),
            "cotizacion": cotizacion,
            "sensibilidad_pago": sens,
            "pruebas_familia": registro.contar(hash_familia(g)),
            "avisos": avisos,
        }
    )
    previo = carpeta / "binaria.json"
    if previo.exists() and (examen := json.loads(previo.read_text(encoding="utf-8")).get("examen")):
        datos["examen"] = examen  # medirla otra vez no borra su examen del holdout
    _escribir(carpeta, "binaria.json", datos)
    return ResultadoBinarias(carpeta, datos, avisos)


class ExamenBinarioNoPermitido(ValueError):
    pass


def medida_examen(
    m: Mercado,
    senal: np.ndarray,
    direccion: int,
    vencimiento: int,
    pago: float,
    corte_ns: int,
    contrato: str = CONTRATO_3,
) -> MedidaBinaria:
    """La medida del tramo del examen (las barras desde el corte). Con el contrato 3, como hasta
    ahora; con el 4, sin los contratos de barras de spread anómalo (como la campaña y el
    seguimiento) ni los que cruzan un hueco, y con la tasa base por hora."""
    r = resultados_de(m, vencimiento, contrato)
    tramo = (m.barra.ts >= corte_ns) & r.valido
    return medir_de(m, r, senal, direccion, pago, tramo, contrato)


def medida_examen_degradada(
    m: Mercado,
    senal: np.ndarray,
    direccion: int,
    vencimiento: int,
    pago: float,
    corte_ns: int,
    contrato: str = CONTRATO_3,
) -> MedidaBinaria:
    """La medida del examen con ejecución degradada (fase 19, ADR-0066): los mismos contratos del
    tramo desde el corte, con un minuto de retraso y medio diferencial en contra. Descriptiva: el
    veredicto del examen no cambia."""
    rd = resultados_degradados(m, vencimiento, contrato)
    tramo = (m.barra.ts >= corte_ns) & rd.valido
    return medir_de(m, rd, senal, direccion, pago, tramo, contrato)


def examen_binario(
    carpeta: Path, *, almacen: Almacen, registro: Registro, n_candidatas: int = 1
) -> ResultadoBinarias:
    """El holdout de la regla, una sola vez por activo (ADR-0003): solo si antes del corte ya
    supera lo exigido (p < 0,05 en todo el tramo). Superado si en el holdout también, con el umbral
    dividido entre `n_candidatas`, las candidatas examinadas (por defecto 1: 0,05)."""
    from core.graph.migrar import cargar_fichero

    if n_candidatas < 1:
        raise ExamenBinarioNoPermitido("el número de candidatas examinadas es de al menos 1")
    # Todo lo que puede fallar va antes de abrir el holdout: una apertura sin veredicto se gasta.
    carpeta = Path(carpeta).resolve()
    manifiesto = (carpeta.relative_to(almacen.raiz.resolve()) / "binaria.json").as_posix()
    datos = json.loads((carpeta / "binaria.json").read_text(encoding="utf-8"))
    todo = datos["medidas"]["todo"]
    if not (todo["p"] is not None and todo["p"] < 0.05):
        raise ExamenBinarioNoPermitido(
            "antes del corte no supera lo exigido: no se gasta el holdout"
        )
    g = cargar_fichero(carpeta / "estrategia.json")
    s, tf, v, pago = datos["simbolo"], datos["tf"], datos["vencimiento"], datos["pago"]
    contrato = datos.get("contrato", CONTRATO_3)
    ficha = fichas_ejemplo()[s]
    ds = elegir_dataset(almacen, s, None)
    tf_base = almacen.tf_base(ds, s)
    tabla = almacen.leer(ds.dataset_id, s, tf_base)
    corte = a_ns(datos["corte"])
    m = construir(
        tabla,
        tf_base,
        tf,
        ficha,
        conversion=serie_conversion(almacen, ficha),
        dataset_id=ds.dataset_id,
    )
    ts = m.barra.ts
    if int(ts[-1]) + TF_NS[tf] <= corte:
        raise ExamenBinarioNoPermitido("los datos no llegan al holdout")
    senal, d = senal_y_direccion(g, m)
    # Un examen de esta misma regla que se cortó antes del veredicto se completa sobre su apertura
    # (es la misma medida, determinista): no cuenta como otra.
    apertura = registro.apertura_sin_veredicto(s, hash_logica(g)) or registro.abrir_holdout(
        s, tf, hash_logica(g), familia=hash_familia(g)
    )
    x = medida_examen(m, senal, d, v, pago, corte, contrato)
    xd = medida_examen_degradada(m, senal, d, v, pago, corte, contrato) if tf_base == "M1" else None
    umbral = 0.05 / n_candidatas
    supera = x.p < umbral
    veredicto = "superado" if supera else "rechazado"
    registro.registrar(
        Prueba(
            hash_logica=hash_logica(g),
            hash_familia=hash_familia(g),
            dataset_id=ds.dataset_id,
            simbolo=s,
            timeframe=tf,
            tramo="holdout",
            desde=ts_a_iso(corte),
            hasta=ts_a_iso(int(ts[-1])),
            tipo="quantlab",
            cuenta_seleccion=False,
            params=params_de(g)
            | {"binaria.vencimiento": v, "binaria.pago": pago}
            | ({"binaria.contrato": contrato} if contrato != CONTRATO_3 else {}),
            costes_hash=costes_de(ficha, Config()).hash,
            semilla=0,
            metricas=_limpio(
                {"n": x.n, "acierto": x.acierto, "p": x.p}
                | (
                    {"degradada_n": xd.n, "degradada_acierto": xd.acierto, "degradada_p": xd.p}
                    if xd is not None
                    else {}
                )
            ),
            manifiesto_ruta=manifiesto,
        )
    )
    registro.cerrar_holdout(apertura.id, veredicto)
    datos["examen"] = _limpio(
        {
            "veredicto": veredicto,
            "medida": x.a_dict(),
            "aperturas": apertura.previas + 1,
            "n_candidatas": n_candidatas,
            "umbral": umbral,
            **(
                {
                    "degradada": {
                        "retraso_min": RETRASO,
                        "medio_diferencial": True,
                        "medida": xd.a_dict(),
                    }
                }
                if xd is not None
                else {}
            ),
        }
    )
    _escribir(carpeta, "binaria.json", datos)
    return ResultadoBinarias(carpeta, datos, [])
