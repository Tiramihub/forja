"""Flujos del Quant Lab (plan de la fase 5, §4): de un grafo y un puerto de señal al estudio, con
los datos anteriores al corte del holdout y cada medición anotada en el registro.

**La N (respuesta 7 del plan, ADR-0019).** Cada estudio y cada combinación de la ingeniería inversa
es una prueba de selección de tipo `quantlab`, en una familia propia del indicador: el hash de
(«quantlab», familia del grafo, puerto). El valor p del estudio se corrige por las pruebas de esa
familia, esta incluida.
"""

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal

import numpy as np

from core.canonico import sha256_canonico
from core.data.almacen import Almacen
from core.data.ficha import FichaSimbolo, fichas_ejemplo
from core.data.formato import ts_a_iso
from core.data.remuestreo import TF_NS
from core.engine.mercado import Mercado, construir
from core.engine.motor import Config, ejecutar
from core.flujos.backtest import (
    ErrorBacktest,
    a_ns,
    asegurar_corte,
    costes_de,
    elegir_dataset,
    params_de,
    serie_conversion,
)
from core.graph.esquema import Grafo
from core.graph.hash import hash_familia, hash_logica
from core.graph.migrar import cargar_fichero
from core.indicators.volatilidad import atr
from core.progreso import Progreso, avisar
from core.quantlab import HORIZONTES, Salidas, estudiar
from core.quantlab.herramientas import (
    Diversidad,
    ModoFusion,
    buscar_parametros,
    diversidad,
    fusionar,
    normalizar,
    recrear_como_ea,
    senal_de,
)
from core.regime.clasificador import clasificar
from core.regime.clasificador import clasificar as clasificar_regimen
from core.trials.registro import Prueba, Registro
from core.validate.particion import recortar

Direccion = Literal["largo", "corto"]


@dataclass
class ResultadoQuantLab:
    carpeta: Path
    datos: dict[str, Any]
    prueba_ids: list[int]
    avisos: list[str] = field(default_factory=list)


def familia_quantlab(grafo: Grafo, puertos: list[str]) -> str:
    return sha256_canonico({"quantlab": hash_familia(grafo), "puertos": sorted(puertos)})


def _mercado(
    grafo: Grafo,
    simbolo: str,
    tf: str | None,
    almacen: Almacen,
    registro: Registro,
    dataset_id: str | None,
) -> tuple[Mercado, FichaSimbolo, str, str, list[str]]:
    """El mercado hasta el corte del holdout (el Quant Lab nunca lo mira)."""
    return mercado_hasta_corte(simbolo, tf or grafo.timeframe, almacen, registro, dataset_id)


def mercado_hasta_corte(
    simbolo: str, tf: str, almacen: Almacen, registro: Registro, dataset_id: str | None = None
) -> tuple[Mercado, FichaSimbolo, str, str, list[str]]:
    """El mercado de un símbolo hasta el corte de su holdout, con su ficha y su dataset."""
    ms, ficha, ds_id, corte, avisos = mercados_hasta_corte(
        simbolo, [tf], almacen, registro, dataset_id
    )
    return ms[0], ficha, ds_id, corte, avisos


def mercados_hasta_corte(
    simbolo: str,
    tfs: list[str],
    almacen: Almacen,
    registro: Registro,
    dataset_id: str | None = None,
) -> tuple[list[Mercado], FichaSimbolo, str, str, list[str]]:
    """Como `mercado_hasta_corte`, en varias temporalidades leyendo los datos una sola vez."""
    ficha = fichas_ejemplo().get(simbolo)
    if ficha is None:
        raise ErrorBacktest(f"no hay ficha de símbolo para {simbolo}")
    ds = elegir_dataset(almacen, simbolo, dataset_id)
    tf_base = almacen.tf_base(ds, simbolo)
    tabla = almacen.leer(ds.dataset_id, simbolo, tf_base)
    ts = tabla.column("ts").to_numpy()
    corte = asegurar_corte(registro, simbolo, tf_base, ts)
    tabla = recortar(tabla, int(ts[0]), a_ns(corte), TF_NS[tf_base])
    if tabla.num_rows == 0:
        raise ErrorBacktest("no hay barras antes del corte del holdout")
    conversion = serie_conversion(almacen, ficha)
    ms = [
        construir(tabla, tf_base, tf, ficha, conversion=conversion, dataset_id=ds.dataset_id)
        for tf in tfs
    ]
    avisos = [f"Datos hasta el corte del holdout de {simbolo} ({corte}): lo de después no se mira."]
    return ms, ficha, ds.dataset_id, corte, avisos


def coste_ida_vuelta(m: Mercado, ficha: FichaSimbolo, senal: np.ndarray) -> float:
    """Spread mediano al entrar más la comisión de ida y vuelta, como fracción del precio."""
    b = m.base
    k = np.minimum(m.i1, b.n - 1)[np.asarray(senal, bool)]
    if len(k) == 0:
        k = np.minimum(m.i1, b.n - 1)
    precio = b.o[k]
    spread = float(np.median((b.ao[k] - b.o[k]) / precio))
    if ficha.comision_modo == "pct_nominal_ida_vuelta":
        comision = ficha.comision / 100.0
    elif ficha.comision_modo == "por_lote_ida_vuelta":
        # La comisión por lote está en la divisa de la cuenta (ADR-0064): el nominal también.
        comision = ficha.comision / (
            ficha.contrato * float(np.median(precio)) * float(np.median(m.conversion[k]))
        )
    else:
        comision = 0.0
    return spread + comision


def _prueba(
    grafo: Grafo,
    familia: str,
    simbolo: str,
    m: Mercado,
    dataset_id: str,
    ficha: FichaSimbolo,
    params: dict[str, Any],
    semilla: int,
    metricas: dict[str, Any],
    manifiesto: Path,
    desde_ns: int | None = None,
) -> Prueba:
    return Prueba(
        hash_logica=hash_logica(grafo),
        hash_familia=familia,
        dataset_id=dataset_id,
        simbolo=simbolo,
        timeframe=m.tf,
        tramo="is",
        desde=ts_a_iso(int(m.barra.ts[0]) if desde_ns is None else desde_ns),
        hasta=ts_a_iso(int(m.barra.ts[-1])),
        tipo="quantlab",
        params=params,
        costes_hash=costes_de(ficha, Config()).hash,
        semilla=semilla,
        metricas=metricas,
        manifiesto_ruta=manifiesto.as_posix(),
    )


def _carpeta(almacen: Almacen, prefijo: str, clave: dict[str, Any]) -> tuple[Path, Path]:
    rel = Path("resultados") / f"{prefijo}-{sha256_canonico(clave)[:16]}"
    carpeta = almacen.raiz / rel
    carpeta.mkdir(parents=True, exist_ok=True)
    return carpeta, rel


def _escribir(carpeta: Path, nombre: str, datos: dict[str, Any]) -> None:
    (carpeta / nombre).write_text(
        json.dumps(datos, indent=2, ensure_ascii=False, allow_nan=False, default=_json) + "\n",
        encoding="utf-8",
    )


def _json(v: Any) -> Any:
    if isinstance(v, np.integer):
        return int(v)
    if isinstance(v, np.floating):
        return float(v)
    raise TypeError(type(v))


def _limpio(x: Any) -> Any:
    """NaN e infinitos a None: el JSON los rechaza."""
    if isinstance(x, dict):
        return {k: _limpio(v) for k, v in x.items()}
    if isinstance(x, list | tuple):
        return [_limpio(v) for v in x]
    if isinstance(x, float | np.floating) and not np.isfinite(x):
        return None
    return x


def estudio(
    estrategia: Path,
    puertos: list[str],
    simbolo: str,
    *,
    almacen: Almacen,
    registro: Registro,
    tf: str | None = None,
    direccion: Direccion = "largo",
    modo: ModoFusion = "todas",
    minimo: int = 2,
    horizontes: tuple[int, ...] = HORIZONTES,
    permutaciones: int = 1000,
    semilla: int = 0,
    dataset_id: str | None = None,
    progreso: Progreso | None = None,
) -> ResultadoQuantLab:
    """El estudio de un puerto, o de varios juntos con el Fusionador (`modo`, `minimo`)."""
    grafo = cargar_fichero(estrategia)
    puertos = [normalizar(grafo, p) for p in puertos]
    avisar(progreso, "datos", 1, 3)
    m, ficha, dataset_id, corte, avisos = _mercado(
        grafo, simbolo, tf, almacen, registro, dataset_id
    )
    senales = [senal_de(grafo, p, m) for p in puertos]
    senal = senales[0] if len(senales) == 1 else fusionar(senales, modo, minimo)
    div: Diversidad | None = diversidad(senales) if len(senales) > 1 else None
    familia = familia_quantlab(grafo, puertos)
    if not horizontes or min(horizontes) < 1:
        raise ErrorBacktest("los horizontes son barras: enteros de 1 en adelante")
    # Solo lo que cambia la medición es otra variante: las permutaciones afinan el valor p, y el
    # modo y el mínimo solo cuentan cuando se fusionan varias señales.
    params = params_de(grafo) | {
        "quantlab.puertos": ",".join(puertos),
        "quantlab.direccion": direccion,
        "quantlab.horizontes": ",".join(str(h) for h in horizontes),
    }
    if len(puertos) > 1:
        params |= {"quantlab.modo": modo, "quantlab.minimo": minimo if modo == "votos" else 0}
    clave = {
        "hash_logica": hash_logica(grafo),
        "params": params,
        "dataset": dataset_id,
        "simbolo": simbolo,
        "tf": m.tf,
        "corte": corte,
        "semilla": semilla,
    }
    carpeta, rel = _carpeta(almacen, "quantlab", clave)
    # La prueba se anota antes de medir, para que su propio valor p cuente con ella.
    pid = registro.registrar(
        _prueba(
            grafo, familia, simbolo, m, dataset_id, ficha, params, semilla, {}, rel / "estudio.json"
        )
    )
    n_variantes = registro.contar(familia)
    avisar(progreso, "estudio", 2, 3)
    b = m.barra
    e = estudiar(
        m,
        senal,
        direccion=1 if direccion == "largo" else -1,
        horizontes=horizontes,
        atr=atr(b.h, b.lo, b.c, 14),
        regimen=clasificar(b.h, b.lo, b.c).estado,
        coste=coste_ida_vuelta(m, ficha, senal),
        n_variantes=n_variantes,
        n_perm=permutaciones,
        semilla=semilla,
    )
    if div is not None and div.n_efectivo < len(puertos) - 0.5:
        avisos.append(
            f"Las {len(puertos)} señales equivalen a {div.n_efectivo:.1f} independientes."
        )
    datos = _limpio(
        {
            "estrategia": grafo.id,
            "nombre": grafo.nombre,
            "estrategia_ruta": str(estrategia),
            "grafo": grafo.model_dump(mode="json", exclude_none=True),
            "puertos": puertos,
            "simbolo": simbolo,
            "timeframe": m.tf,
            "dataset_id": dataset_id,
            "corte": corte,
            "direccion": direccion,
            "modo": modo if len(puertos) > 1 else None,
            "diversidad": None if div is None else div.__dict__,
            "estudio": e.a_dict(),
            "prueba_id": pid,
            "familia": familia,
            "avisos": avisos,
            "aviso": "Lo que pasó tras la señal, frente a su tasa base y con su N.",
        }
    )
    _escribir(carpeta, "estudio.json", datos)
    avisar(progreso, "listo", 3, 3)
    return ResultadoQuantLab(carpeta, datos, [pid], avisos)


def inversa(
    estrategia: Path,
    puerto: str,
    simbolo: str,
    marcas: list[str],
    *,
    almacen: Almacen,
    registro: Registro,
    tf: str | None = None,
    tolerancia: int = 2,
    presupuesto: int = 200,
    semilla: int = 0,
    dataset_id: str | None = None,
    progreso: Progreso | None = None,
) -> ResultadoQuantLab:
    """Ingeniería inversa: los parámetros que dan señales más cerca de las marcas (horas ISO de
    apertura de las barras). Cada combinación probada se anota: es una búsqueda."""
    grafo = cargar_fichero(estrategia)
    puerto = normalizar(grafo, puerto)
    avisar(progreso, "datos", 1, 3)
    m, ficha, dataset_id, corte, avisos = _mercado(
        grafo, simbolo, tf, almacen, registro, dataset_id
    )
    ts = m.barra.ts
    idx = np.searchsorted(ts, [a_ns(x) for x in marcas], side="right") - 1
    fuera = [
        x for x, i in zip(marcas, idx, strict=True) if i < 0 or a_ns(x) >= int(ts[-1]) + m.paso_ns
    ]
    if fuera:
        raise ErrorBacktest(f"marcas fuera de los datos anteriores al corte ({corte}): {fuera[:3]}")
    avisar(progreso, "busqueda", 2, 3)
    mejores, probadas, espacio = buscar_parametros(
        grafo, puerto, m, idx, tolerancia=tolerancia, presupuesto=presupuesto, semilla=semilla
    )
    familia = familia_quantlab(grafo, [puerto])
    clave = {
        "hash_logica": hash_logica(grafo),
        "puerto": puerto,
        "marcas": sorted(marcas),
        "dataset": dataset_id,
        "tf": m.tf,
        "tolerancia": tolerancia,
        "presupuesto": presupuesto,
        "semilla": semilla,
    }
    carpeta, rel = _carpeta(almacen, "inversa", clave)
    pruebas = [
        _prueba(
            espacio.aplicar(grafo, c),
            familia,
            simbolo,
            m,
            dataset_id,
            ficha,
            params_de(espacio.aplicar(grafo, c)) | {"quantlab.inversa": puerto},
            semilla,
            {},
            rel / "inversa.json",
        )
        for c in probadas
    ]
    ids = registro.registrar_varias(pruebas)
    datos = _limpio(
        {
            "estrategia": grafo.id,
            "nombre": grafo.nombre,
            "estrategia_ruta": str(estrategia),
            "puerto": puerto,
            "simbolo": simbolo,
            "timeframe": m.tf,
            "corte": corte,
            "marcas": marcas,
            "tolerancia": tolerancia,
            "probadas": len(probadas),
            "mejores": [c.__dict__ for c in mejores],
            "familia": familia,
            "pruebas_en_familia": registro.contar(familia),
            "avisos": avisos,
            "aviso": "Buscar los parámetros que dibujan unas señales es selección: cuenta en la N.",
        }
    )
    _escribir(carpeta, "inversa.json", datos)
    avisar(progreso, "listo", 3, 3)
    return ResultadoQuantLab(carpeta, datos, ids, avisos)


def recrear(
    grafo: Grafo, puerto: str, direccion: Direccion, salidas: dict[str, Any] | None
) -> Grafo:
    """«Recrear como EA» con las salidas que propuso un estudio, si las hay."""
    s = None if not salidas else Salidas(**salidas)
    return recrear_como_ea(grafo, puerto, direccion, s)


def analisis_mercado(
    simbolo: str,
    tf: str,
    *,
    almacen: Almacen,
    registro: Registro,
    dataset_id: str | None = None,
    progreso: Progreso | None = None,
) -> ResultadoQuantLab:
    """La radiografía de un activo (`core/quantlab/mercado.py`). Cada patrón mirado es una prueba
    de selección en la familia del mercado: buscar ineficiencias también cuenta en la N."""
    from core.quantlab.mercado import analizar

    avisar(progreso, "datos", 1, 3)
    m, ficha, dataset_id, corte, avisos = mercado_hasta_corte(
        simbolo, tf, almacen, registro, dataset_id
    )
    avisar(progreso, "analisis", 2, 3)
    b = m.barra
    a = analizar(m, clasificar(b.h, b.lo, b.c).estado)
    familia = sha256_canonico({"mercado": simbolo, "timeframe": m.tf})
    carpeta, rel = _carpeta(
        almacen, "mercado", {"simbolo": simbolo, "tf": m.tf, "dataset": dataset_id, "corte": corte}
    )
    pruebas = [
        Prueba(
            hash_logica=sha256_canonico({"patron": x["seccion"], "nombre": x["patron"]}),
            hash_familia=familia,
            dataset_id=dataset_id,
            simbolo=simbolo,
            timeframe=m.tf,
            tramo="is",
            desde=ts_a_iso(int(b.ts[0])),
            hasta=ts_a_iso(int(b.ts[-1])),
            tipo="quantlab",
            params={"mercado.patron": f"{x['seccion']}:{x['patron']}"},
            costes_hash=costes_de(ficha, Config()).hash,
            semilla=0,
            manifiesto_ruta=(rel / "mercado.json").as_posix(),
        )
        for x in a["patrones"]
    ]
    ids = registro.registrar_varias(pruebas)
    datos = _limpio(
        {
            "simbolo": simbolo,
            "timeframe": m.tf,
            "dataset_id": dataset_id,
            "corte": corte,
            "desde": ts_a_iso(int(b.ts[0])),
            "hasta": ts_a_iso(int(b.ts[-1])),
            **a,
            "familia": familia,
            "pruebas_en_familia": registro.contar(familia),
            "avisos": avisos,
        }
    )
    _escribir(carpeta, "mercado.json", datos)
    avisar(progreso, "listo", 3, 3)
    return ResultadoQuantLab(carpeta, datos, ids, avisos)


def escaneo(
    simbolo: str,
    tf: str,
    *,
    almacen: Almacen,
    registro: Registro,
    barras: int = 2000,
    dataset_id: str | None = None,
    progreso: Progreso | None = None,
) -> ResultadoQuantLab:
    """El escáner (`core/quantlab/escaner.py`): las 8 familias sobre las últimas `barras` barras
    anteriores al corte, con costes. Cada familia escaneada cuenta en el registro."""
    from core.metrics.metricas import calcular
    from core.quantlab.escaner import FAMILIAS, NOMBRE, clasificar, grafo_familia, metricas_14
    from core.regime.clasificador import ESTADOS

    avisar(progreso, "datos", 1, len(FAMILIAS) + 2)
    m, ficha, dataset_id, corte, avisos = mercado_hasta_corte(
        simbolo, tf, almacen, registro, dataset_id
    )
    b = m.barra
    desde = max(0, b.n - barras)
    cfg = Config(operar_desde_ns=int(b.ts[desde]))
    carpeta, rel = _carpeta(
        almacen,
        "escaner",
        {"simbolo": simbolo, "tf": m.tf, "dataset": dataset_id, "corte": corte, "barras": barras},
    )
    filas: list[dict[str, Any]] = []
    pruebas: list[Prueba] = []
    for k, familia in enumerate(FAMILIAS):
        avisar(progreso, familia, k + 2, len(FAMILIAS) + 2)
        g = grafo_familia(familia, m.tf)
        r = ejecutar(g, m, cfg)
        met = calcular(
            r.operaciones,
            r.equity,
            r.equity_ts,
            capital=cfg.capital,
            clase=ficha.clase,
            calendario=m.calendario,
            ts_base=m.base.ts,
        )
        filas.append({"familia": familia, "nombre": NOMBRE[familia], "metricas": metricas_14(met)})
        pruebas.append(
            _prueba(
                g,
                hash_familia(g),
                simbolo,
                m,
                dataset_id,
                ficha,
                params_de(g) | {"escaner.barras": barras},
                cfg.semilla,
                metricas_14(met),
                rel / "escaner.json",
                desde_ns=int(b.ts[desde]),  # la ventana escaneada, no todo el histórico
            )
        )
    ids = registro.registrar_varias(pruebas)
    estado = clasificar_regimen(b.h, b.lo, b.c).estado
    ventana = estado[desde:]
    validos = ventana[ventana >= 0]
    dominante = int(np.bincount(validos).argmax()) if len(validos) else -1
    ultimo = int(estado[-1])
    if dominante >= 0 and ultimo >= 0 and ultimo != dominante:
        avisos.append(
            f"Cambio de régimen: la ventana fue sobre todo «{ESTADOS[dominante]}» y la última "
            f"barra está en «{ESTADOS[ultimo]}». Lo que fue bien puede dejar de ir."
        )
    datos = _limpio(
        {
            "simbolo": simbolo,
            "timeframe": m.tf,
            "corte": corte,
            "barras": barras,
            "desde": ts_a_iso(int(b.ts[desde])),
            "hasta": ts_a_iso(int(b.ts[-1])),
            "familias": clasificar(filas),
            "regimen": {
                "dominante": ESTADOS[dominante] if dominante >= 0 else None,
                "ultimo": ESTADOS[ultimo] if ultimo >= 0 else None,
            },
            "avisos": avisos,
        }
    )
    _escribir(carpeta, "escaner.json", datos)
    avisar(progreso, "listo", len(FAMILIAS) + 2, len(FAMILIAS) + 2)
    return ResultadoQuantLab(carpeta, datos, ids, avisos)
