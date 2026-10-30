"""Fichas de símbolo de los mercados del catálogo (ADR-0023, docs/datos.md).

De los metadatos de Dukascopy salen el **punto y los dígitos** (`priceScale`, el mismo
divisor con el que se leen los precios), las divisas y la zona horaria. Los **costes**
(contrato, comisión, swap, lotes, sesión) no se inventan: salen de `costes_por_clase.json`,
una tabla por clase de activo que Adrián aprueba. Mientras su `estado` sea `propuesta`,
`generar_fichas` se niega a escribir nada: unas fichas con costes sin aprobar harían pasar
por buenos backtests sin costes reales.
"""

import json
from datetime import date
from importlib import resources
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict

from core.data.descargar.catalogo import Catalogo, Mercado
from core.data.ficha import FichaSimbolo

ESCALA_BINANCE = 8  # los klines de Binance traen hasta 8 decimales


class CostesClase(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    contrato: float
    lote_min: float
    lote_max: float
    lote_paso: float
    swap_modo: Literal["puntos", "dinero_por_lote", "pct_anual"]
    swap_largo: float
    swap_corto: float
    triple_swap_dia: Literal["lunes", "martes", "miercoles", "jueves", "viernes"]
    comision_modo: Literal["por_lote_ida_vuelta", "pct_nominal_ida_vuelta", "ninguna"]
    comision: float
    zona_sesion: str
    sesiones: list[dict[str, Any]]
    cierre_diario: str
    base: str  # de dónde sale este número: vault, tarifa pública o «sin base»


class TablaCostes(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    estado: Literal["propuesta", "aprobada"]
    aprobada_por: str | None = None
    clases: dict[str, CostesClase]
    # Cambios por símbolo sobre la clase (p. ej. el contrato de la plata).
    excepciones: dict[str, dict[str, Any]] = {}


class TablaSinAprobar(RuntimeError):
    """La tabla de costes sigue en `propuesta`."""


def cargar_costes(ruta: Path | None = None) -> TablaCostes:
    if ruta is None:
        texto = (
            resources.files("core.data.descargar")
            .joinpath("costes_por_clase.json")
            .read_text(encoding="utf-8")
        )
    else:
        texto = Path(ruta).read_text(encoding="utf-8")
    return TablaCostes.model_validate(json.loads(texto))


def _divisas(m: Mercado) -> tuple[str | None, str]:
    cabeza, _, resto = m.codigo.partition("-")
    if m.fuente == "binance":
        return None, "USD"  # USDT ≈ USD; la ficha pide divisas de tres letras
    if m.clase in ("forex", "metal") and len(cabeza) == 3:
        return cabeza, resto
    return None, resto if len(resto) == 3 else "USD"


def construir_ficha(m: Mercado, tabla: TablaCostes, *, vigente_desde: date) -> FichaSimbolo:
    """Ficha de un mercado: punto y dígitos de los metadatos, costes de su clase."""
    c = tabla.clases[m.clase].model_dump()
    c.update(tabla.excepciones.get(m.simbolo, {}))
    origen_costes = c.pop("base")
    base, beneficio = _divisas(m)
    escala = m.escala if m.escala is not None else ESCALA_BINANCE
    return FichaSimbolo.model_validate(
        {
            "simbolo": m.simbolo,
            "fuente_ficha": "manual",
            "clase": m.clase,
            "punto": 10.0**-escala,
            "digitos": escala,
            "stops_nivel_min_puntos": 0,
            "divisa_base": base,
            "divisa_beneficio": beneficio,
            "apalancamiento": None,
            "vigente_desde": vigente_desde.isoformat(),
            "nota": (
                f"{m.descripcion}. Punto y dígitos de los metadatos de la fuente "
                f"({m.fuente}, {m.codigo}); costes de la clase «{m.clase}» "
                f"({origen_costes}), aprobados por {tabla.aprobada_por}. El spread se toma "
                "de las velas bid/ask (Dukascopy); Binance no lo da. Nivel mínimo de stops "
                "y apalancamiento pendientes de broker."
            ),
            **c,
        }
    )


def generar_fichas(
    catalogo: Catalogo,
    tabla: TablaCostes,
    destino: Path,
    *,
    vigente_desde: date = date(2000, 1, 1),
    existentes: set[str] | None = None,
) -> list[Path]:
    """Escribe una ficha JSON por mercado en `destino`, salvo los que ya tienen una."""
    if tabla.estado != "aprobada":
        raise TablaSinAprobar(
            "la tabla de costes por clase sigue en «propuesta»: Adrián tiene que aprobarla "
            "(estado = aprobada) antes de generar fichas"
        )
    destino.mkdir(parents=True, exist_ok=True)
    saltar = existentes or set()
    escritas = []
    for m in catalogo.mercados:
        if m.simbolo in saltar:
            continue
        ficha = construir_ficha(m, tabla, vigente_desde=vigente_desde)
        ruta = destino / f"{m.simbolo}.json"
        ruta.write_text(
            json.dumps(ficha.model_dump(mode="json"), indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        escritas.append(ruta)
    return escritas
