"""Flujo de `forja paridad` (§11, plan de la fase 3 §5), reutilizable por la API.

1. Exporta las barras M1 del bróker a un almacén aparte, `<almacén>/paridad`. Así un dataset
   del bróker nunca pasa a ser «el más reciente» de un activo para `backtest` o `validar`.
2. Corre el motor sobre ellas, con la ficha del bróker y sin slippage, como el tester.
3. Pasa el EA por el Strategy Tester y lee sus operaciones.
4. Compara y lo anota como prueba `paridad`, que no suma a la N (ADR-0015).

**El holdout.** El tester corre sobre datos reales. Si el periodo cae dentro del holdout del
activo, el resultado se ve igual que un examen, y lo que se mira ya no es una prueba limpia:
el comando avisa. La suite de referencia no decide nada, y por eso no hay problema con ella.
"""

import json
from dataclasses import asdict, dataclass, field
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

import numpy as np

from core.canonico import sha256_canonico
from core.data.almacen import Almacen, DatasetExistente
from core.data.calidad import informe_calidad
from core.data.ficha import FichaSimbolo, fichas_ejemplo
from core.data.formato import hash_contenido, ts_a_iso
from core.data.importar import mt5 as importar_mt5
from core.data.remuestreo import TF_NS
from core.data.tiempo import Calendario
from core.engine.compilar import evaluar_series
from core.engine.mercado import construir
from core.engine.motor import Config, ejecutar
from core.flujos.backtest import ErrorBacktest, a_ns, costes_de, params_de
from core.graph.esquema import Grafo
from core.graph.hash import hash_familia, hash_logica
from core.mql.generador import generar
from core.mql.paridad import (
    ResultadoParidad,
    comparar,
    divergencias_de_nodos,
    ficha_de_broker,
    fuente_de_servidor,
    leer_diagnostico,
    leer_volcado,
    operaciones_motor,
)
from core.mql.tester import ConfigTester, exportar_barras
from core.mql.tester import ejecutar as ejecutar_tester
from core.trials.registro import Prueba, Registro
from core.validate.particion import recortar

CALENTAMIENTO_DIAS = 200  # barras de antes del periodo para los indicadores del motor
NETO_CRUCE_TOLERANCIA = 1.0  # el informe y el volcado deben dar lo mismo, en dinero


@dataclass
class Paridad:
    carpeta: Path
    resultado: ResultadoParidad
    avisos: list[str] = field(default_factory=list)


def _inicio_utc(d: date) -> int:
    return int(datetime(d.year, d.month, d.day, tzinfo=UTC).timestamp()) * 10**9


def datos_del_broker(
    raiz: Path, simbolo: str, barras: int, zona: str
) -> tuple[Any, FichaSimbolo, str]:
    """Las barras M1 del bróker en el almacén de la paridad y su ficha."""
    base = fichas_ejemplo().get(simbolo)
    if base is None:
        raise ErrorBacktest(f"no hay ficha de símbolo para {simbolo}")
    csv = exportar_barras(simbolo, "M1", barras)
    meta = importar_mt5.cabecera(csv)
    ficha = ficha_de_broker(meta, base, zona)
    r = importar_mt5.importar(csv, zona_servidor=zona)
    almacen = Almacen(raiz / "paridad")
    calidad = informe_calidad(
        r.tabla,
        paso_ns=TF_NS["M1"],
        calendario=Calendario(ficha.zona_sesion, ficha.cierre_diario),
        punto=ficha.punto,
    )
    try:
        m = almacen.escribir(
            {(simbolo, "M1"): r.tabla},
            fuente=fuente_de_servidor(meta.get("servidor", "desconocido")),
            origen=r.origen,
            calidad={f"{simbolo}/M1": calidad},
            nota=f"Exportado de MT5 para la paridad ({zona})",
        )
        dataset_id = m.dataset_id
    except DatasetExistente:
        dataset_id = hash_contenido({(simbolo, "M1"): r.tabla})[:16]
    return r.tabla, ficha, dataset_id


@dataclass
class GoldenNodos:
    """Los nodos de un grafo en los dos lados, barra a barra, sobre los mismos datos."""

    ts: np.ndarray  # el tiempo de cada barra del tester, en UTC
    mt5: dict[str, np.ndarray]
    divergencias: dict[str, str]  # nodo.puerto -> su primera divergencia
    tabla: Any  # las barras M1 del bróker
    ficha: FichaSimbolo


def valores_del_motor(grafo: Grafo, mercado: Any) -> dict[str, np.ndarray]:
    ev = evaluar_series(grafo, mercado, congelado_siempre=True)  # como el EA
    return {f"{n}.{p}": np.asarray(v, np.float64) for (n, p), v in ev.valores.items()}


def golden_nodos(
    grafo: Grafo,
    simbolo: str,
    desde: date,
    hasta: date,
    *,
    raiz: Path,
    barras: int = 2_000_000,
    zona: str = "eet",
    margen_dias: int = 30,
) -> GoldenNodos:
    """Pasa el grafo por el tester en modo diagnóstico y lo compara con `core/engine/series.py`
    (plan de la fase 3, §4). Los primeros `margen_dias` no se comparan: en los dos lados las
    series calientan con historias de distinto largo."""
    tabla, ficha, _ = datos_del_broker(raiz, simbolo, barras, zona)
    salida = ejecutar_tester(
        generar(grafo),
        grafo.id,
        ConfigTester(simbolo, grafo.timeframe, desde, hasta, diagnostico=True),
        raiz / "golden" / grafo.id,
    )
    if salida.diagnostico is None:
        raise ErrorBacktest("el EA no escribió el diagnóstico")
    ts, mt5 = leer_diagnostico(salida.diagnostico, zona)
    ini_ns = _inicio_utc(desde)
    fin_ns = _inicio_utc(hasta + timedelta(days=1))
    base = recortar(tabla, ini_ns - CALENTAMIENTO_DIAS * 86_400 * 10**9, fin_ns, TF_NS["M1"])
    m = construir(base, "M1", grafo.timeframe, ficha)
    divergencias = divergencias_de_nodos(
        ts, mt5, m.barra.ts, valores_del_motor(grafo, m), ini_ns + margen_dias * 86_400 * 10**9
    )
    return GoldenNodos(ts, mt5, divergencias, tabla, ficha)


def solapa_holdout(registro: Registro, simbolo: str, hasta: date) -> str | None:
    """El corte del holdout del activo si el periodo de paridad entra en él; si no, None. Mirar
    el beneficio de ese tramo es usar el holdout (ADR-0037): el CLI avisa, y la interfaz no lo
    lanza (lo propone siempre antes del corte)."""
    corte = registro.corte(simbolo)
    if corte is None or a_ns(corte) >= _inicio_utc(hasta + timedelta(days=1)):
        return None
    return corte


def paridad_estrategia(
    grafo: Grafo,
    simbolo: str,
    desde: date,
    hasta: date,
    *,
    raiz: Path,
    registro: Registro,
    tf: str | None = None,
    barras: int = 2_000_000,
    zona: str = "eet",
    deposito: float = 10_000.0,
    apalancamiento: int = 100,
    modelo: str = "1m_ohlc",
    ea: tuple[str, str] | None = None,
) -> Paridad:
    """`ea` (id y código) sustituye al EA generado del grafo: un gestor se compara con el motor
    sobre la estrategia equivalente, que abre donde lo hace su prueba y sale con las mismas reglas.
    """
    tf = tf or grafo.timeframe
    if tf != grafo.timeframe:
        raise ErrorBacktest("el EA generado opera en el timeframe del grafo")
    tabla, ficha, dataset_id = datos_del_broker(raiz, simbolo, barras, zona)
    id_ea, texto = ea or (grafo.id, generar(grafo))
    clave = sha256_canonico(
        {
            "hash_logica": hash_logica(grafo),
            "dataset": dataset_id,
            "simbolo": simbolo,
            "desde": desde.isoformat(),
            "hasta": hasta.isoformat(),
            "modelo": modelo,
        }
    )
    carpeta_rel = Path("resultados") / f"paridad-{clave[:16]}"
    carpeta = raiz / carpeta_rel
    carpeta.mkdir(parents=True, exist_ok=True)

    ini_ns = _inicio_utc(desde)
    fin_ns = _inicio_utc(hasta + timedelta(days=1))
    avisos = []
    corte = solapa_holdout(registro, simbolo, hasta)
    if corte is not None:
        avisos.append(
            f"Este periodo cae dentro del holdout de {simbolo} (desde {corte}). El resultado se "
            "ve igual que un examen: si la estrategia aún se puede cambiar, mirar aquí su "
            "beneficio gasta el holdout."
        )
    ts = tabla.column("ts").to_numpy()
    if not len(ts) or int(ts[0]) > ini_ns:
        avisos.append("El bróker no da barras M1 desde el inicio del periodo: se empieza después.")
    calentamiento = ini_ns - CALENTAMIENTO_DIAS * 86_400 * 10**9
    base = recortar(tabla, calentamiento, fin_ns, TF_NS["M1"])
    if base.num_rows == 0:
        raise ErrorBacktest("el bróker no da barras M1 en ese periodo")

    # Sin slippage: el tester tampoco lo pone. Mismo capital y apalancamiento que el tester.
    motor = Config(
        capital=deposito,
        apalancamiento=apalancamiento,
        slippage_valor=0.0,
        operar_desde_ns=ini_ns,
        como_tester=True,
    )
    r_motor = ejecutar(grafo, construir(base, "M1", tf, ficha), motor)
    salida = ejecutar_tester(
        texto,
        id_ea,
        ConfigTester(simbolo, tf, desde, hasta, deposito, apalancamiento, modelo),  # type: ignore[arg-type]
        carpeta,
    )
    mt5_ops = leer_volcado(salida.volcado, zona)
    r = comparar(operaciones_motor(r_motor.operaciones), mt5_ops, TF_NS[tf])
    if salida.neto_informe is None:
        avisos.append("No se pudo leer el beneficio del informe del tester: no se ha cruzado.")
    elif all(o.cerrada for o in mt5_ops) and abs(
        sum(o.neto for o in mt5_ops) - salida.neto_informe
    ) > max(NETO_CRUCE_TOLERANCIA, 0.01 * abs(salida.neto_informe)):
        # Con una posición abierta no se puede cruzar: el tester la cierra después del volcado.
        avisos.append(
            f"El volcado y el informe del tester no cuadran: informe {salida.neto_informe:.2f}."
        )
    registro.registrar(
        Prueba(
            hash_logica=hash_logica(grafo),
            hash_familia=hash_familia(grafo),
            dataset_id=dataset_id,
            simbolo=simbolo,
            timeframe=tf,
            tramo="completo",
            desde=ts_a_iso(ini_ns),
            hasta=ts_a_iso(fin_ns),
            tipo="paridad",
            params=params_de(grafo),
            costes_hash=costes_de(ficha, motor).hash,
            semilla=motor.semilla,
            metricas={
                "coincidencia_pct": r.pct_coincidencia,
                "dif_neto_pct": r.dif_neto_pct,
                "dif_movido_pct": r.dif_movido_pct,
                "pasa": r.pasa,
            },
            manifiesto_ruta=(carpeta_rel / "paridad.json").as_posix(),
        )
    )
    (carpeta / "paridad.json").write_text(
        json.dumps(
            {
                "estrategia": grafo.id,
                "simbolo": simbolo,
                "dataset_id": dataset_id,
                "desde": desde.isoformat(),
                "hasta": hasta.isoformat(),
                "modelo": modelo,
                "ficha": ficha.model_dump(mode="json"),
                "resultado": asdict(r),
                "avisos": avisos,
            },
            indent=2,
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )
    return Paridad(carpeta, r, avisos)
