"""Genera `core/data/descargar/catalogo_mercados.json` (ADR-0023) desde la red.

Dukascopy: la lista de instrumentos de `jetta.dukascopy.com/v1/instruments` (con `priceScale`,
`pipValue`, grupo y popularidad) y, de cada uno elegido, su detalle (primer día de velas M1).
Binance: los pares USDT al contado con más volumen en 24 h (`api.binance.com/api/v3`).

Prioridades:
1. los 7 mercados que ya hay en el almacén (vienen de los CSV del vault);
2. 37 más líquidos, hasta ~44 (la cifra del plan Elite de StratOS; la lista exacta de StratOS
   no está documentada en el repositorio, así que es una estimación: los pares de forex más
   operados, plata, petróleo, índices grandes y bitcoin y ether);
3. el resto.

Uso: `uv run python -m scripts.generar_catalogo [--salida RUTA]`
"""

import argparse
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from core.data.descargar import Limitador, pedir
from core.data.descargar.dukascopy import API, CABECERAS, primer_dia_m1

SALIDA = Path("core/data/descargar/catalogo_mercados.json")

# Nombre en Forja -> código de Dukascopy (los siete que ya hay en el almacén).
PRIORIDAD_1 = {
    "EURUSD": "EUR-USD",
    "GBPUSD": "GBP-USD",
    "USDJPY": "USD-JPY",
    "XAUUSD": "XAU-USD",
    "GDAXI": "DEU.IDX-EUR",
    "ES": "USA500.IDX-USD",
    "NQ": "USATECH.IDX-USD",
}
PRIORIDAD_2_DUKASCOPY = [
    *(
        f"{a}-{b}"
        for a, b in (
            ("USD", "CHF"), ("USD", "CAD"), ("AUD", "USD"), ("NZD", "USD"), ("EUR", "GBP"),
            ("EUR", "JPY"), ("EUR", "CHF"), ("EUR", "AUD"), ("EUR", "CAD"), ("EUR", "NZD"),
            ("GBP", "JPY"), ("GBP", "CHF"), ("GBP", "AUD"), ("GBP", "CAD"), ("GBP", "NZD"),
            ("AUD", "JPY"), ("AUD", "CAD"), ("AUD", "CHF"), ("AUD", "NZD"), ("NZD", "JPY"),
            ("CAD", "JPY"), ("CHF", "JPY"), ("NZD", "CAD"), ("NZD", "CHF"), ("CAD", "CHF"),
        )
    ),
    "XAG-USD",
    "LIGHT.CMD-USD",
    "BRENT.CMD-USD",
    "USA30.IDX-USD",
    "GBR.IDX-GBP",
    "JPN.IDX-JPY",
    "FRA.IDX-EUR",
    "EUS.IDX-EUR",
    "USSC2000.IDX-USD",
    "CHE.IDX-CHF",
]  # fmt: skip
PRIORIDAD_2_BINANCE = ["BTCUSDT", "ETHUSDT"]

DIVISAS_FOREX = {"EUR", "USD", "GBP", "JPY", "AUD", "NZD", "CAD", "CHF", "SEK", "NOK", "DKK",
                 "PLN", "TRY", "MXN", "ZAR", "SGD", "HKD", "CNH", "HUF", "CZK", "RON", "ILS",
                 "THB"}  # fmt: skip
G8 = {"EUR", "USD", "GBP", "JPY", "AUD", "NZD", "CAD", "CHF"}
PAISES_EUROPA = {"DE-EUR": 12, "FR-EUR": 10, "IT-EUR": 6, "ES-EUR": 6, "NL-EUR": 6, "CH-CHF": 6}
ACCIONES_EEUU = 250
ETF_EEUU = 25
CRIPTO = 100
EXCLUIDAS_BINANCE = {"USDC", "FDUSD", "TUSD", "USDP", "BUSD", "DAI", "EUR", "EURI", "AEUR",
                     "USD1", "USDE", "XUSD", "PAXG", "WBTC", "WBETH", "BFUSD", "RLUSD"}  # fmt: skip


def _clase(i: dict[str, Any]) -> str | None:
    g = i.get("platformGroupId")
    codigo: str = i["code"]
    if g in ("FX_MAJOR", "FX_CROSS"):
        a, _, b = codigo.partition("-")
        if a not in DIVISAS_FOREX or b not in DIVISAS_FOREX:
            return None
        # Los ocho grandes entre sí, y cada divisa menor solo contra USD y EUR.
        return (
            "forex" if (a in G8 and b in G8) or a in ("USD", "EUR") or b in ("USD", "EUR") else None
        )
    if g == "FX_METAL":
        a, _, b = codigo.partition("-")
        return "metal" if a in ("XAU", "XAG") and b in ("USD", "EUR", "GBP", "AUD", "CHF") else None
    if g == "COM_SPOT":
        return "metal" if codigo.startswith(("XPT", "XPD")) else "materia_prima"
    if g == "IDX_CASH" and codigo != "VOL.IDX-USD":
        return "indice"
    return None


def nombre_forja(codigo: str) -> str:
    """EUR-USD -> EURUSD; DEU.IDX-EUR -> DEU.IDX; AAPL.US-USD -> AAPL.US."""
    cabeza, _, resto = codigo.partition("-")
    return cabeza if "." in cabeza else cabeza + resto


def _escala_coherente(i: dict[str, Any]) -> bool:
    """`pipValue` es siempre 10 unidades del último decimal; si no, el instrumento es raro."""
    return (
        i.get("priceScale") is not None and abs(i["pipValue"] * 10 ** i["priceScale"] - 10) < 1e-6
    )


def elegir_dukascopy(instrumentos: list[dict[str, Any]]) -> list[dict[str, Any]]:
    elegidos: list[dict[str, Any]] = []
    por_codigo = {i["code"]: i for i in instrumentos}
    for i in instrumentos:
        clase = _clase(i)
        if clase and _escala_coherente(i):
            elegidos.append({**i, "_clase": clase})
    acciones = [
        i for i in instrumentos if i.get("platformGroupId") == "STK_CASH" and _escala_coherente(i)
    ]
    acciones.sort(key=lambda i: -(i.get("rating") or 0))
    usa = [i for i in acciones if i["code"].endswith(".US-USD")][:ACCIONES_EEUU]
    elegidos += [{**i, "_clase": "accion"} for i in usa]
    for sufijo, n in PAISES_EUROPA.items():
        pais = [i for i in acciones if i["code"].endswith(f".{sufijo}")][:n]
        elegidos += [{**i, "_clase": "accion"} for i in pais]
    etf = [
        i
        for i in instrumentos
        if i.get("platformGroupId") == "ETF" and i["code"].endswith(".US-USD")
    ]
    etf = [i for i in etf if _escala_coherente(i)]
    etf.sort(key=lambda i: -(i.get("rating") or 0))
    elegidos += [{**i, "_clase": "etf"} for i in etf[:ETF_EEUU]]
    for c in [*PRIORIDAD_1.values(), *PRIORIDAD_2_DUKASCOPY]:
        if c not in por_codigo:
            raise SystemExit(f"Dukascopy ya no lista {c}")
        if not any(e["code"] == c for e in elegidos):
            elegidos.append({**por_codigo[c], "_clase": _clase(por_codigo[c]) or "forex"})
    return elegidos


def principales_binance(
    tickers: list[dict[str, Any]], info: dict[str, Any]
) -> list[dict[str, Any]]:
    activos = {
        s["symbol"]: s
        for s in info["symbols"]
        if s["status"] == "TRADING"
        and s["quoteAsset"] == "USDT"
        and s["isSpotTradingAllowed"]
        and re.fullmatch(r"[A-Z0-9]+", s["symbol"])
        and s["baseAsset"] not in EXCLUIDAS_BINANCE
        and not s["baseAsset"].endswith(("UP", "DOWN", "BULL", "BEAR"))
    }
    validos = [t for t in tickers if t["symbol"] in activos]
    validos.sort(key=lambda t: -float(t["quoteVolume"]))
    return validos[:CRIPTO]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--salida", type=Path, default=SALIDA)
    args = ap.parse_args(argv)
    lim = Limitador(0.15)

    def get(url: str, cabeceras: dict[str, str] | None = None) -> Any:
        datos = pedir(url, cabeceras=cabeceras, limitador=lim)
        if datos is None:
            raise SystemExit(f"404: {url}")
        return json.loads(datos)

    lista = get(f"{API}/instruments", CABECERAS)["instruments"]
    elegidos = elegir_dukascopy(lista)
    print(f"Dukascopy: {len(elegidos)} instrumentos elegidos de {len(lista)}", file=sys.stderr)

    def detalle(i: dict[str, Any]) -> dict[str, Any]:
        return get(f"{API}/instruments/{i['code']}", CABECERAS)  # type: ignore[no-any-return]

    with ThreadPoolExecutor(max_workers=4) as pool:
        detalles = list(pool.map(detalle, elegidos))

    inverso1 = {v: k for k, v in PRIORIDAD_1.items()}
    mercados: list[dict[str, Any]] = []
    for i, d in zip(elegidos, detalles, strict=True):
        codigo = i["code"]
        if codigo in inverso1:
            simbolo, prioridad = inverso1[codigo], 1
        else:
            simbolo = nombre_forja(codigo)
            prioridad = 2 if codigo in PRIORIDAD_2_DUKASCOPY else 3
        mercados.append(
            {
                "simbolo": simbolo,
                "fuente": "dukascopy",
                "codigo": codigo,
                "clase": i["_clase"],
                "prioridad": prioridad,
                "descripcion": i["description"].strip(),
                "escala": i["priceScale"],
                "pip": i["pipValue"],
                "zona_horaria": d.get("defaultTimezone"),
                "desde": primer_dia_m1(d).isoformat(),
            }
        )

    binance = "https://api.binance.com/api/v3"
    tickers = principales_binance(get(f"{binance}/ticker/24hr"), get(f"{binance}/exchangeInfo"))
    for t in tickers:
        s = t["symbol"]
        mercados.append(
            {
                "simbolo": s,
                "fuente": "binance",
                "codigo": s,
                "clase": "cripto",
                "prioridad": 2 if s in PRIORIDAD_2_BINANCE else 3,
                "descripcion": f"{s} al contado en Binance",
                "desde": "2017-08",
            }
        )
    ya: set[str] = set()
    for m in mercados:
        if m["simbolo"] in ya:
            raise SystemExit(f"símbolo repetido: {m['simbolo']}")
        ya.add(m["simbolo"])
    mercados.sort(key=lambda m: (m["prioridad"], m["fuente"], m["clase"], m["simbolo"]))
    catalogo = {
        "version": 1,
        "generado": datetime.now(UTC).date().isoformat(),
        "nota": (
            "Generado por scripts/generar_catalogo.py desde jetta.dukascopy.com y "
            "api.binance.com. `escala` = decimales del precio (divisor 10^escala)."
        ),
        "mercados": mercados,
    }
    args.salida.write_text(
        json.dumps(catalogo, indent=1, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    por_prio = {p: sum(1 for m in mercados if m["prioridad"] == p) for p in (1, 2, 3)}
    print(f"{len(mercados)} mercados escritos en {args.salida}: prioridades {por_prio}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
