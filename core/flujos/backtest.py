"""Flujo completo de un backtest (`forja backtest`), reutilizable por la API de la fase 4.

Protege el holdout desde el primer backtest (ADR-0003): si el activo no tiene corte, se fija
con el dataset (último 20 % en tiempo de calendario), y el backtest se detiene en el corte.
El tramo final solo se abre en el examen final (fase 2).
"""

import json
import shlex
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

import core
from core.data.almacen import Almacen, ManifiestoDataset
from core.data.ficha import FichaSimbolo, fichas_ejemplo, hash_ficha
from core.data.formato import ts_a_iso
from core.data.remuestreo import TF_NS
from core.engine.mercado import SerieConversion, construir
from core.engine.motor import Config, Resultado, aviso_descartes, ejecutar
from core.graph.esquema import Grafo
from core.graph.hash import hash_completo, hash_familia, hash_logica
from core.graph.migrar import cargar_fichero
from core.metrics.metricas import calcular, resumen
from core.progreso import Progreso, avisar
from core.reportes.html import generar
from core.trials.manifiesto import Costes, Manifiesto, plataforma_actual
from core.trials.registro import Prueba, Registro, calcular_corte
from core.validate.particion import recortar


class ErrorBacktest(ValueError):
    pass


@dataclass
class Backtest:
    prueba_id: int
    carpeta: Path
    reporte: Path
    resultado: Resultado
    metricas: dict[str, Any]
    dataset: ManifiestoDataset
    corte_holdout: str
    avisos: list[str] = field(default_factory=list)


def a_ns(texto: str) -> int:
    momento = datetime.fromisoformat(texto)
    if momento.tzinfo is None:
        momento = momento.replace(tzinfo=UTC)
    return int(momento.timestamp() * 10**9)


def asegurar_corte(registro: Registro, simbolo: str, tf: str, ts: np.ndarray) -> str:
    """Corte del holdout del activo; si aún no tiene, se fija con el rango de este dataset
    (el último 20 % en tiempo de calendario, ADR-0003)."""
    corte = registro.corte(simbolo)
    if corte is None:
        primero = datetime.fromtimestamp(int(ts[0]) / 1e9, tz=UTC)
        ultimo = datetime.fromtimestamp(int(ts[-1]) / 1e9, tz=UTC)
        corte = registro.fijar_corte(simbolo, tf, calcular_corte(primero, ultimo))
    return corte


def elegir_dataset(almacen: Almacen, simbolo: str, dataset_id: str | None) -> ManifiestoDataset:
    """El dataset indicado o, si no, el más reciente que contenga el símbolo (pregunta 6)."""
    if dataset_id is not None:
        if not almacen.existe(dataset_id):
            raise ErrorBacktest(f"no existe el dataset {dataset_id}")
        m = almacen.manifiesto(dataset_id)
        if simbolo not in m.simbolos:
            raise ErrorBacktest(f"el dataset {dataset_id} no tiene {simbolo}")
        return m
    candidatos = [m for m in almacen.listar() if simbolo in m.simbolos]
    if not candidatos:
        raise ErrorBacktest(f"no hay datos de {simbolo}: usa forja datos importar")
    return max(candidatos, key=lambda m: (m.creado, m.dataset_id))


def ref_conversion(conversion: SerieConversion | None) -> dict[str, Any] | None:
    """Lo que va al manifiesto: el par y el dataset que convirtieron."""
    if conversion is None:
        return None
    return {
        "par": conversion.par,
        "dataset_id": conversion.dataset_id,
        "invertida": conversion.invertida,
    }


def serie_conversion(
    almacen: Almacen,
    ficha: FichaSimbolo,
    divisa_cuenta: str = "USD",
    *,
    dataset_id: str | None = None,
) -> SerieConversion | None:
    """La serie con la que pasar el beneficio de la ficha a la divisa de la cuenta, o None si
    el motor no la necesita (la ficha ya gana en ella, o el propio símbolo convierte).

    Es la apertura del par del almacén (`EURUSD` para EUR) o la inversa del par al revés
    (`USDEUR`), en su propio timeframe base. El motor toma el último valor conocido en cada
    barra (ADR-0028). Por defecto, el dataset más reciente del par; con `dataset_id`, ese, para
    rehacer un resultado con la misma conversión que tuvo."""
    beneficio = ficha.divisa_beneficio
    if beneficio == divisa_cuenta or ficha.divisa_base == divisa_cuenta:
        return None
    disponibles = [almacen.manifiesto(dataset_id)] if dataset_id else almacen.listar()
    for par, invertir in ((beneficio + divisa_cuenta, False), (divisa_cuenta + beneficio, True)):
        if not any(par in m.simbolos for m in disponibles):
            continue
        ds = elegir_dataset(almacen, par, dataset_id)
        t = almacen.leer(ds.dataset_id, par, almacen.tf_base(ds, par))
        valor = t.column("open").to_numpy(zero_copy_only=False).astype(np.float64)
        return SerieConversion(
            t.column("ts").to_numpy().astype(np.int64),
            1.0 / valor if invertir else valor,
            par,
            ds.dataset_id,
            invertir,
        )
    raise ErrorBacktest(
        f"{ficha.simbolo} gana en {beneficio} y la cuenta es en {divisa_cuenta}: hace falta "
        f"{beneficio}{divisa_cuenta} en el almacén para convertir"
    )


def params_de(grafo: Grafo) -> dict[str, Any]:
    d: dict[str, Any] = {f"{n.id}.{k}": p.valor for n in grafo.nodos for k, p in n.params.items()}
    if any(n.tipo == "guardian.pausa_noticias" for n in grafo.nodos):
        # El calendario es una entrada más (fase 8): su huella entra en la identidad de la prueba.
        from core.data.calendario import huella_activa

        d["calendario.sha"] = huella_activa()
    return d


def params_cuenta(c: Config) -> dict[str, Any]:
    """Lo que cambia el resultado sin ser ni parámetro del grafo ni coste: entra en la identidad
    de la prueba cuando no es el de por defecto (así no cambia la de las pruebas de siempre)."""
    base = Config()
    return {
        f"motor.{k}": getattr(c, k)
        for k in ("capital", "apalancamiento", "stop_out_pct", "lotes")
        if getattr(c, k) != getattr(base, k)
    }


def costes_de(f: FichaSimbolo, c: Config) -> Costes:
    if c.sin_costes:
        return Costes.crear(spread="sin costes", comision="0", swap="0", slippage="0")
    spread = "real (bid/ask de los datos)"
    comision = f"{f.comision_modo} {f.comision}"
    if f.comision_modo == "por_lote_ida_vuelta" and f.divisa_beneficio != "USD":
        # ADR-0064: en divisa de la cuenta (antes, en la de beneficio): otra identidad de costes
        # solo donde el resultado cambia (los pares que ganan en USD conservan su huella).
        comision += " USD"
    if c.spread_mult != 1.0:
        spread += f" ×{c.spread_mult:g}"
    if c.comision_mult != 1.0:
        comision += f" ×{c.comision_mult:g}"
    return Costes.crear(
        spread=spread,
        comision=comision,
        swap=f"{f.swap_modo} largo {f.swap_largo} corto {f.swap_corto} triple {f.triple_swap_dia}",
        slippage=f"{c.slippage} {c.slippage_valor}" + (" al azar" if c.slippage_azar else ""),
    )


def backtest(
    estrategia: Path,
    simbolo: str,
    tf: str | None,
    *,
    almacen: Almacen,
    registro: Registro,
    desde: str | None = None,
    hasta: str | None = None,
    dataset_id: str | None = None,
    config: Config | None = None,
    base: Path | None = None,
    comando: list[str] | None = None,
    progreso: Progreso | None = None,
) -> Backtest:
    config = config or Config()
    avisar(progreso, "datos", 1, 4)
    base = base or Path.cwd()
    grafo = cargar_fichero(estrategia)
    tf = tf or grafo.timeframe
    ficha = fichas_ejemplo().get(simbolo)
    if ficha is None:
        raise ErrorBacktest(f"no hay ficha de símbolo para {simbolo}")
    ds = elegir_dataset(almacen, simbolo, dataset_id)
    tf_base = almacen.tf_base(ds, simbolo)
    tabla = almacen.leer(ds.dataset_id, simbolo, tf_base)
    ts = tabla.column("ts").to_numpy()
    avisos: list[str] = []

    # --- holdout (ADR-0003): un corte por activo, común a todos los timeframes
    corte = asegurar_corte(registro, simbolo, tf_base, ts)
    avisos.append(f"Holdout de {simbolo} desde {corte}: el backtest no lo usa (ADR-0003).")
    corte_ns = a_ns(corte)
    desde_ns = a_ns(desde) if desde else int(ts[0])
    hasta_ns = a_ns(hasta) if hasta else int(ts[-1]) + TF_NS[tf_base]
    if desde_ns >= corte_ns:
        raise ErrorBacktest(
            f"el periodo pedido empieza dentro del holdout ({corte}): el holdout solo se abre "
            "en el examen final"
        )
    hasta_ns = min(hasta_ns, corte_ns)
    # Una barra base solo entra si termina antes del corte (si no, vería minutos del holdout).
    tabla = recortar(tabla, desde_ns, hasta_ns, TF_NS[tf_base])
    if tabla.num_rows == 0:
        raise ErrorBacktest("no hay barras en el periodo pedido")

    conversion = serie_conversion(almacen, ficha)
    m = construir(tabla, tf_base, tf, ficha, conversion=conversion, dataset_id=ds.dataset_id)
    if tf_base == "M15" and tf in ("M15",):
        avisos.append("Modelo intrabarra a resolución M15 con «stop primero» (ADR-0008).")
    avisar(progreso, "motor", 2, 4)
    resultado = ejecutar(grafo, m, config)
    from core.engine.noticias import aviso_cobertura

    if aviso := aviso_cobertura(grafo, int(m.barra.ts[0])):
        avisos.append(aviso)
    avisar(progreso, "metricas", 3, 4)
    metricas = calcular(
        resultado.operaciones,
        resultado.equity,
        resultado.equity_ts,
        capital=config.capital,
        clase=ficha.clase,
        calendario=m.calendario,
        ts_base=m.base.ts,
    )
    metricas["descartes"] = resultado.descartes
    if aviso := aviso_descartes(resultado.descartes):
        avisos.append(aviso)
    costes = costes_de(ficha, config)
    periodo_desde, periodo_hasta = ts_a_iso(int(m.barra.ts[0])), ts_a_iso(int(m.barra.ts[-1]))
    params = params_de(grafo) | params_cuenta(config)
    prueba = Prueba(
        hash_logica=hash_logica(grafo),
        hash_familia=hash_familia(grafo),
        dataset_id=ds.dataset_id,
        simbolo=simbolo,
        timeframe=tf,
        tramo="completo",
        desde=periodo_desde,
        hasta=periodo_hasta,
        tipo="backtest",
        params=params,
        costes_hash=costes.hash,
        semilla=config.semilla,
        metricas=resumen(metricas),
        retornos_ruta="pendiente",
        manifiesto_ruta="pendiente",
    )
    carpeta_rel = Path("resultados") / prueba.clave()[:16]
    prueba = prueba.model_copy(
        update={
            "retornos_ruta": (carpeta_rel / "retornos.parquet").as_posix(),
            "manifiesto_ruta": (carpeta_rel / "manifest.json").as_posix(),
        }
    )
    prueba_id = registro.registrar(prueba)
    pruebas = registro.contar(prueba.hash_familia, cuenta_seleccion=None)

    carpeta = almacen.raiz / carpeta_rel
    carpeta.mkdir(parents=True, exist_ok=True)
    pq.write_table(resultado.operaciones, carpeta / "operaciones.parquet", compression="zstd")
    pq.write_table(
        pa.table({"ts": pa.array(resultado.equity_ts, pa.int64()), "equity": resultado.equity}),
        carpeta / "retornos.parquet",
        compression="zstd",
    )
    (carpeta / "metricas.json").write_text(
        json.dumps(metricas, indent=2, ensure_ascii=False, allow_nan=False, default=_json) + "\n",
        encoding="utf-8",
    )
    try:
        ruta_estrategia = estrategia.resolve().relative_to(base.resolve()).as_posix()
    except ValueError:
        ruta_estrategia = str(estrategia.resolve())
    manifiesto = Manifiesto(
        plataforma=plataforma_actual(),
        estrategia={
            "hash_logica": prueba.hash_logica,
            "hash_completo": hash_completo(grafo),
            "ruta": ruta_estrategia,
        },
        dataset={
            "dataset_id": ds.dataset_id,
            "simbolo": simbolo,
            "timeframe": tf_base,  # la partición leída; el de la estrategia va en el comando
            "desde": periodo_desde,
            "hasta": periodo_hasta,
        },
        conversion=ref_conversion(conversion),
        ficha={
            "simbolo": simbolo,
            "vigente_desde": ficha.vigente_desde.isoformat(),
            "hash": hash_ficha(ficha),
        },
        costes=costes,
        params=params,
        semilla=config.semilla,
        comando=shlex.join(comando) if comando else f"forja backtest {ruta_estrategia}",
        prueba_id=prueba_id,
    )
    manifiesto.guardar(carpeta / "manifest.json")
    avisar(progreso, "reporte", 4, 4)
    contexto = {
        "simbolo": simbolo,
        "tf": tf,
        "tf_base": tf_base,
        "desde": periodo_desde,
        "hasta": periodo_hasta,
        "dataset_id": ds.dataset_id,
        "avisos": avisos,
        "forja_version": core.__version__,
        "motor_version": core.MOTOR_VERSION,
        "config": {
            "capital": config.capital,
            "apalancamiento": f"1:{config.apalancamiento:g}",
            "stop out": f"{config.stop_out_pct:g} %",
            "slippage": f"{config.slippage} {config.slippage_valor}",
            "semilla": config.semilla,
            "costes": costes.model_dump(exclude={"hash"}),
            "corte del holdout": corte,
        },
    }
    html = generar(
        titulo=f"{grafo.nombre} · {simbolo} {tf}",
        resultado=resultado,
        metricas=metricas,
        manifiesto=json.loads(manifiesto.model_dump_json()),
        pruebas_registradas=pruebas,
        contexto=contexto,
    )
    reporte = carpeta / "reporte.html"
    reporte.write_text(html, encoding="utf-8")
    return Backtest(prueba_id, carpeta, reporte, resultado, metricas, ds, corte, avisos)


def _json(v: Any) -> Any:
    if isinstance(v, np.generic):
        return v.item()
    raise TypeError(type(v))
