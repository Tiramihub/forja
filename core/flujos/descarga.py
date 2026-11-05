"""Descarga de un mercado del catálogo y su paso por el camino común (ADR-0023).

`descargar_mercado` baja las velas M1 del mercado (Dukascopy o Binance), las pasa por
`guardar_importado` —calidad, dataset inmutable, ficha y corte del holdout, igual que lo
importado— y anota el resultado en `data_store/descargas/registro.jsonl`. Las alertas de
calidad no corrigen nada: avisan para que alguien decida.
"""

import json
import shutil
import time
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

from core.data.almacen import Almacen
from core.data.descargar import binance as desc_binance
from core.data.descargar import dukascopy as desc_dukascopy
from core.data.descargar.catalogo import Mercado
from core.data.importar import Importado
from core.flujos.datos import guardar_importado
from core.trials.registro import Registro

TF = "M1"
PREFIJO_NOTA = "Descargado"
# Un cambio de divisor o de unidad a mitad de la historia aparece como un cociente enorme
# entre el mayor y el menor precio de cierre.
MAX_COCIENTE_PRECIO = 1000.0
MAX_SALTOS_PCT = 2.0
MAX_SIN_ASK_PCT = 1.0
MAX_ASK_MALO_PCT = 0.1


@dataclass
class Opciones:
    backend: str = "jetta"
    hilos: int = 4
    intervalo_s: float = 0.1
    ticks_si_faltan: bool = True
    minimo_disco_gb: float = 20.0
    borrar_cache: bool = False


@dataclass
class ResultadoDescarga:
    simbolo: str
    fuente: str
    dataset_id: str
    ya_existia: bool
    filas: int
    desde: str
    hasta: str
    corte: str
    segundos: float
    alertas: list[str] = field(default_factory=list)
    resumen: dict[str, Any] = field(default_factory=dict)


def alertas_calidad(calidad: dict[str, Any], fuente: str, tabla: Any) -> list[str]:
    """Fallos de calidad que obligan a parar y preguntar (docs/descarga-catalogo.md)."""
    alertas: list[str] = []
    filas = max(1, int(calidad.get("filas", 0)))
    if calidad.get("ohlc_incoherente", {}).get("numero", 0):
        alertas.append(f"OHLC incoherente en {calidad['ohlc_incoherente']['numero']} barras")
    if calidad.get("precios_cero", {}).get("numero", 0):
        alertas.append(f"precios cero en {calidad['precios_cero']['numero']} barras")
    saltos = calidad.get("saltos_anomalos", {}).get("numero", 0)
    if saltos * 100 / filas > MAX_SALTOS_PCT:
        alertas.append(f"saltos anómalos en el {saltos * 100 / filas:.1f} % de las barras")
    if fuente == "dukascopy":
        sin_ask = calidad.get("barras_sin_ask", 0)
        if sin_ask * 100 / filas > MAX_SIN_ASK_PCT:
            alertas.append(f"{sin_ask * 100 / filas:.1f} % de las barras sin ask")
    # Unas pocas pasan en los índices de Dukascopy (40 de 4 millones en ES): se cuentan y siguen.
    ask_malo = calidad.get("ask_incoherente", {}).get("numero", 0)
    if ask_malo * 100 / filas > MAX_ASK_MALO_PCT:
        alertas.append(f"ask incoherente en el {ask_malo * 100 / filas:.1f} % de las barras")
    cierre = tabla.column("close").to_numpy()
    if cierre.min() <= 0:
        alertas.append("cierres menores o iguales a cero")
    elif cierre.max() / cierre.min() > MAX_COCIENTE_PRECIO:
        alertas.append(
            f"el precio varía {cierre.max() / cierre.min():.0f} veces entre mínimo y máximo: "
            "¿divisor o unidad mal puestos?"
        )
    return alertas


def _exigir_rango_completo(
    mercado: Mercado, raiz_almacen: Path, desde: date | None, hasta: date | None
) -> None:
    """El corte del holdout se fija con el primer dataset del activo y ya no se mueve
    (ADR-0003). Bajar un trozo suelto de un mercado nuevo fijaría un holdout absurdo."""
    parcial = (desde is not None and desde > mercado.primer_dia()) or (
        hasta is not None and (datetime.now(UTC).date() - hasta).days > 31
    )
    if not parcial:
        return
    with Registro(raiz_almacen / "forja.sqlite") as registro:
        tiene_corte = registro.corte(mercado.simbolo) is not None
    if not tiene_corte:
        raise ValueError(
            f"{mercado.simbolo} no tiene aún corte del holdout y el rango pedido es parcial: "
            "el primer dataset de un activo fija su holdout para siempre. Baja primero el "
            "histórico completo, o usa --rango-parcial si de verdad quieres este rango"
        )


def descargado(almacen: Almacen, simbolo: str) -> bool:
    """¿Hay ya un dataset descargado de este símbolo en M1?"""
    return any(
        m.simbolos == [simbolo] and m.timeframes == [TF] and (m.nota or "").startswith(PREFIJO_NOTA)
        for m in almacen.listar()
    )


def _meses_a_fecha(texto: str) -> date:
    p = [int(x) for x in texto.split("-")]
    return date(p[0], p[1], p[2] if len(p) > 2 else 1)


def descargar_mercado(
    mercado: Mercado,
    raiz_almacen: Path,
    *,
    desde: date | None = None,
    hasta: date | None = None,
    opciones: Opciones | None = None,
    progreso: Callable[[int, int], None] | None = None,
    rango_parcial: bool = False,
    abrir: Callable[..., Any] | None = None,
) -> ResultadoDescarga:
    opc = opciones or Opciones()
    t0 = time.monotonic()
    cache = raiz_almacen / "descargas"
    inicio = desde or mercado.primer_dia()
    fin = hasta or datetime.now(UTC).date()
    if not rango_parcial:
        _exigir_rango_completo(mercado, raiz_almacen, desde, hasta)
    peticion: dict[str, Any] = {} if abrir is None else {"abrir": abrir}
    minimo = int(opc.minimo_disco_gb * 1e9)
    r: Importado
    if mercado.fuente == "dukascopy":
        d = desc_dukascopy.Descargador(
            mercado.codigo,
            cache,
            escala_esperada=mercado.escala,
            opciones=desc_dukascopy.Opciones(
                backend=opc.backend,
                hilos=opc.hilos,
                intervalo_s=opc.intervalo_s,
                ticks_si_faltan=opc.ticks_si_faltan,
                minimo_disco_bytes=minimo,
                saltar_sabados=mercado.clase != "cripto",
            ),
            **peticion,
        )
        r = d.descargar(inicio, fin, progreso=progreso)
        nota = f"{PREFIJO_NOTA} de Dukascopy ({opc.backend}) {mercado.codigo} M1, {inicio} a {fin}"
    else:
        b = desc_binance.Descargador(
            mercado.codigo,
            cache,
            opciones=desc_binance.Opciones(
                hilos=min(opc.hilos, 3), intervalo_s=max(opc.intervalo_s, 0.2),
                minimo_disco_bytes=minimo,
            ),
            **peticion,
        )  # fmt: skip
        r = b.descargar(inicio, fin, progreso=progreso)
        nota = f"{PREFIJO_NOTA} de Binance {mercado.codigo} 1m, {inicio} a {fin}"
    g = guardar_importado(
        r, mercado.simbolo, TF, fuente=mercado.fuente, nota=nota, raiz_almacen=raiz_almacen
    )
    alertas = alertas_calidad(g.calidad, mercado.fuente, r.tabla)
    if opc.borrar_cache:
        base = cache / mercado.fuente
        shutil.rmtree(
            base / opc.backend / mercado.codigo if mercado.fuente == "dukascopy"
            else base / mercado.codigo,
            ignore_errors=True,
        )  # fmt: skip
    resumen = {
        k: g.calidad.get(k)
        for k in (
            "cobertura_pct",
            "barras_relleno_eliminadas",
            "barras_sin_ask",
            "dias_pedidos",
            "dias_con_datos",
            "dias_sin_datos",
            "dias_por_ticks",
            "meses_pedidos",
            "meses_con_datos",
            "meses_sin_datos",
            "escala_decimales",
        )
        if g.calidad.get(k) is not None
    }
    resumen["huecos"] = g.calidad["huecos"]["numero"]
    resumen["huecos_largos"] = g.calidad["huecos_largos"]["numero"]
    resumen["saltos_anomalos"] = g.calidad["saltos_anomalos"]["numero"]
    resultado = ResultadoDescarga(
        mercado.simbolo,
        mercado.fuente,
        g.dataset_id,
        g.ya_existia,
        g.filas,
        g.desde,
        g.hasta,
        g.corte,
        round(time.monotonic() - t0, 1),
        alertas,
        resumen,
    )
    registrar(raiz_almacen, resultado)
    return resultado


def registrar(raiz_almacen: Path, resultado: ResultadoDescarga) -> None:
    """Añade una línea a `data_store/descargas/registro.jsonl`: es lo que se anota por mercado."""
    ruta = raiz_almacen / "descargas" / "registro.jsonl"
    ruta.parent.mkdir(parents=True, exist_ok=True)
    linea = {"cuando": datetime.now(UTC).isoformat(timespec="seconds"), **asdict(resultado)}
    with ruta.open("a", encoding="utf-8") as f:
        f.write(json.dumps(linea, ensure_ascii=False) + "\n")
