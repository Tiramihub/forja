"""El watchdog (plan de la fase 6, §3): compara las operaciones que el motor esperaba con las que el
EA hizo de verdad en la cuenta demo.

El EA, con `ForjaVigilancia`, reescribe su volcado
(`Common\\Files\\Forja\\vigilancia_<id>_<símbolo>_<cuenta>.csv`, solo con las operaciones de su
símbolo) al abrir cada barra. El watchdog exporta las barras M1 del bróker hasta ahora, corre el
motor desde la fecha en que se puso el EA y compara posición a posición, como la paridad. Solo
lee: nunca toca la cuenta. La fase 7 lo amplía con el monitor de deriva y las alertas.
"""

import json
from dataclasses import asdict, dataclass, field
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import numpy as np

from core.data.ficha import FichaSimbolo
from core.data.remuestreo import TF_NS
from core.engine.mercado import construir
from core.engine.motor import Config, ejecutar
from core.graph.esquema import Grafo
from core.mql.paridad import ResultadoParidad, comparar, leer_volcado, operaciones_motor
from core.validate.particion import recortar

CALENTAMIENTO_DIAS = 200  # como la paridad: las medias largas de D1 necesitan su historia


@dataclass
class Vigilancia:
    resultado: ResultadoParidad
    alerta: bool
    avisos: list[str] = field(default_factory=list)
    carpeta: Path | None = None


def vigilar_con_datos(
    grafo: Grafo,
    tabla: Any,
    ficha: FichaSimbolo,
    desde_ns: int,
    volcado: str,
    zona: str,
    *,
    capital: float = 10_000.0,
    apalancamiento: int = 100,
) -> Vigilancia:
    """El motor sobre las barras M1 desde `desde_ns` (con su calentamiento) frente al volcado del
    EA. Alerta si la coincidencia o el neto se salen de los umbrales de la paridad."""
    tf = grafo.timeframe
    ts = tabla.column("ts").to_numpy()
    base = recortar(tabla, desde_ns - CALENTAMIENTO_DIAS * 86_400 * 10**9,
                    int(ts[-1]) + TF_NS["M1"], TF_NS["M1"])  # fmt: skip
    m = construir(base, "M1", tf, ficha)
    cfg = Config(capital=capital, apalancamiento=apalancamiento, slippage_valor=0.0,
                 operar_desde_ns=desde_ns, como_tester=True)  # fmt: skip
    r_motor = ejecutar(grafo, m, cfg)
    reales = [o for o in leer_volcado(volcado, zona) if o.entrada_ns >= desde_ns]
    # Lo que el motor abre en la última barra puede no haber llegado aún al EA (su tick).
    ultima = int(m.base.ts[-1]) - TF_NS[tf]
    esperadas = [o for o in operaciones_motor(r_motor.operaciones) if o.entrada_ns < ultima]
    r = comparar(esperadas, reales, TF_NS[tf])
    avisos = []
    alerta = bool(reales) and not r.pasa
    if not reales and esperadas:
        alerta = True
        avisos.append(
            f"El motor esperaba {len(esperadas)} operaciones y el EA no ha hecho ninguna: ¿está "
            "puesto, con el trading automático activado?"
        )
    elif not reales:
        avisos.append("El EA aún no ha operado desde esa fecha: no hay nada que comparar.")
    if any(not o.cerrada for o in reales):
        avisos.append("Hay posiciones abiertas: su resultado aún no cuenta.")
    return Vigilancia(r, alerta=alerta, avisos=avisos)


def vigilar(
    grafo: Grafo,
    simbolo: str,
    desde: date,
    *,
    raiz: Path,
    volcado: Path | None = None,
    zona: str = "eet",
    capital: float = 10_000.0,
    barras: int = 400_000,
) -> Vigilancia:
    """Con las barras del bróker (las exporta MT5) y el volcado del EA en la carpeta común."""
    from core.flujos.paridad import datos_del_broker
    from core.mql.terminal import carpeta_terminal

    if volcado is None:
        comun = carpeta_terminal().parent / "Common" / "Files" / "Forja"
        hallados = sorted(comun.glob(f"vigilancia_{grafo.id}_{simbolo}_*.csv"))
        if len(hallados) > 1:
            raise ValueError(
                f"hay volcados de {len(hallados)} cuentas para {grafo.id} en {simbolo}: elige uno "
                "con --volcado"
            )
        volcado = hallados[0] if hallados else comun / f"vigilancia_{grafo.id}_{simbolo}.csv"
    ruta = volcado
    if not ruta.exists():
        raise ValueError(
            f"no hay volcado en {ruta}: pon el EA con ForjaVigilancia=true en la cuenta demo"
        )
    tabla, ficha, _ = datos_del_broker(raiz, simbolo, barras, zona)
    desde_ns = int(datetime(desde.year, desde.month, desde.day, tzinfo=UTC).timestamp()) * 10**9
    v = vigilar_con_datos(grafo, tabla, ficha, desde_ns, ruta.read_text(encoding="ascii"), zona,
                          capital=capital)  # fmt: skip
    carpeta = raiz / "resultados" / f"vigilancia-{grafo.id}"
    carpeta.mkdir(parents=True, exist_ok=True)
    datos = {
        "estrategia": grafo.id,
        "simbolo": simbolo,
        "desde": desde.isoformat(),
        "hasta": datetime.fromtimestamp(
            int(np.asarray(tabla.column("ts"))[-1]) / 1e9, UTC
        ).isoformat(),
        "alerta": v.alerta,
        "resultado": asdict(v.resultado),
        "avisos": v.avisos,
    }
    (carpeta / "vigilancia.json").write_text(
        json.dumps(datos, indent=2, ensure_ascii=False, default=str) + "\n", encoding="utf-8"
    )
    v.carpeta = carpeta
    return v
