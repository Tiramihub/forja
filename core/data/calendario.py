"""El calendario de noticias (plan de la fase 8, §1; ADR-0053).

Una tabla de eventos económicos programados: hora (UTC, ns), moneda, importancia (0 ninguna,
1 baja, 2 media, 3 alta), id y nombre. Dos fuentes:

- **MT5:** el CSV de `exportar_calendario.mq5`, con la hora del servidor (`time_servidor`, en
  segundos); se pasa a UTC con la zona del servidor, como las barras.
- **CSV propio:** `fecha_utc,moneda,importancia,nombre`, con la fecha en ISO y la importancia como
  número (0 a 3) o palabra (`ninguna`, `baja`, `media`, `alta`).

Solo la hora programada: el dato publicado no se guarda ni se usa (no hay lookahead). Se guarda en
`calendario/calendario.parquet` del almacén, con su manifiesto (fuente, periodo y número de
eventos), sin tocar los datasets de precios.
"""

import io
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
import pyarrow as pa
import pyarrow.csv as pacsv
import pyarrow.parquet as pq

from core.canonico import sha256_canonico
from core.data.formato import ts_a_iso
from core.data.importar.mt5 import a_utc

IMPORTANCIAS = {"ninguna": 0, "baja": 1, "media": 2, "alta": 3}
ESQUEMA = pa.schema([
    ("ts", pa.int64()), ("moneda", pa.string()), ("importancia", pa.int8()),
    ("evento_id", pa.int64()), ("nombre", pa.string()),
])  # fmt: skip


class ErrorCalendario(ValueError):
    pass


def _sin_comentarios(texto: str) -> tuple[dict[str, str], str]:
    cab: dict[str, str] = {}
    cuerpo = []
    for lin in texto.splitlines():
        if lin.startswith("#"):
            if "=" in lin:
                k, v = lin[1:].strip().split("=", 1)
                cab[k.strip()] = v.strip()
            continue
        if lin.strip():
            cuerpo.append(lin)
    return cab, "\n".join(cuerpo) + "\n"


def _importancia(v: Any) -> int:
    s = str(v).strip().lower()
    if s in IMPORTANCIAS:
        return IMPORTANCIAS[s]
    try:
        n = int(float(s))
    except ValueError as e:
        raise ErrorCalendario(f"importancia desconocida: {v!r}") from e
    if not 0 <= n <= 3:
        raise ErrorCalendario(f"importancia fuera de 0 a 3: {v!r}")
    return n


def _ordenar(t: Any) -> Any:
    """Por hora; sin repetir el mismo evento en la misma hora."""
    t = t.sort_by([("ts", "ascending"), ("moneda", "ascending"), ("evento_id", "ascending")])
    if t.num_rows < 2:
        return t
    ts = t.column("ts").to_numpy()
    mon = np.asarray(t.column("moneda").to_pylist(), dtype=object)
    ev = t.column("evento_id").to_numpy()
    nom = np.asarray(t.column("nombre").to_pylist(), dtype=object)
    igual = np.r_[False, (ts[1:] == ts[:-1]) & (mon[1:] == mon[:-1]) & (ev[1:] == ev[:-1])
                  & (nom[1:] == nom[:-1])]  # fmt: skip
    return t.filter(pa.array(~igual))


def _a_utc_tolerante(servidor_s: np.ndarray, zona: str) -> np.ndarray:
    """Como `a_utc`, pero una hora que no existe en la zona (el hueco del cambio de hora de
    verano) se lee una hora después, como haría el reloj. En las barras eso sería un error de
    zona; en el calendario hay eventos programados justo ahí."""
    import polars as pl

    s = np.asarray(servidor_s, np.int64)
    if zona.startswith("fijo:"):
        return a_utc(s, zona)

    def convertir(x: np.ndarray) -> Any:
        local = pl.Series(x * 10**9).cast(pl.Datetime("ns"))
        if zona == "ny+7":
            local, tz = local.dt.offset_by("-7h"), "America/New_York"
        elif zona == "eet":
            tz = "Europe/Athens"
        else:
            raise ValueError(f"zona del servidor desconocida: {zona!r} (ny+7, eet o fijo:<horas>)")
        return local.dt.replace_time_zone(tz, ambiguous="earliest", non_existent="null")

    a = convertir(s)
    hueco = a.is_null().to_numpy()
    utc = a.dt.convert_time_zone("UTC").cast(pl.Int64).to_numpy(allow_copy=True).copy()
    if hueco.any():
        b = convertir(s[hueco] + 3600).dt.convert_time_zone("UTC").cast(pl.Int64).to_numpy()
        utc[hueco] = b
    out: np.ndarray = utc.astype(np.int64)
    return out


def importar_mt5(texto: str, zona_servidor: str = "eet") -> Any:
    """El CSV de `exportar_calendario.mq5`."""
    _, cuerpo = _sin_comentarios(texto)
    if "time_servidor" not in cuerpo.splitlines()[0]:
        raise ErrorCalendario("no es un calendario exportado de MT5 (falta time_servidor)")
    t = pacsv.read_csv(io.BytesIO(cuerpo.encode("utf-8")), convert_options=pacsv.ConvertOptions(
        column_types={"time_servidor": pa.int64(), "moneda": pa.string(), "importancia": pa.int64(),
                      "evento_id": pa.int64(), "nombre": pa.string()}))  # fmt: skip
    ts = _a_utc_tolerante(t.column("time_servidor").to_numpy(), zona_servidor)
    out = pa.table({
        "ts": pa.array(ts, pa.int64()), "moneda": t.column("moneda").cast(pa.string()),
        "importancia": pa.array([_importancia(x) for x in t.column("importancia").to_pylist()],
                                pa.int8()),
        "evento_id": t.column("evento_id"), "nombre": t.column("nombre").cast(pa.string()),
    }, schema=ESQUEMA)  # fmt: skip
    return _ordenar(out)


def importar_propio(texto: str) -> Any:
    """Un CSV propio: `fecha_utc,moneda,importancia,nombre`."""
    _, cuerpo = _sin_comentarios(texto)
    filas = list(cuerpo.splitlines())
    cabecera = filas[0].replace(" ", "").split(",")[:3] if filas else []
    if cabecera != ["fecha_utc", "moneda", "importancia"]:
        raise ErrorCalendario("la cabecera tiene que ser fecha_utc,moneda,importancia,nombre")
    ts, mon, imp, nom = [], [], [], []
    for k, lin in enumerate(filas[1:], start=2):
        partes = [x.strip() for x in lin.split(",", 3)]
        if len(partes) < 3:
            raise ErrorCalendario(f"línea {k}: faltan columnas")
        try:
            momento = datetime.fromisoformat(partes[0].replace("Z", "+00:00"))
        except ValueError as e:
            raise ErrorCalendario(f"línea {k}: fecha no válida {partes[0]!r}") from e
        if momento.tzinfo is None:
            momento = momento.replace(tzinfo=UTC)
        ts.append(int(momento.timestamp()) * 10**9)
        mon.append(partes[1].upper())
        imp.append(_importancia(partes[2]))
        nom.append(partes[3] if len(partes) > 3 else "")
    # Un id estable por evento (el hash de Python cambia entre procesos: no sirve).
    ids = [int(sha256_canonico({"n": n, "m": m})[:12], 16) for n, m in zip(nom, mon, strict=True)]
    out = pa.table({"ts": pa.array(ts, pa.int64()), "moneda": pa.array(mon, pa.string()),
                    "importancia": pa.array(imp, pa.int8()), "evento_id": pa.array(ids, pa.int64()),
                    "nombre": pa.array(nom, pa.string())}, schema=ESQUEMA)  # fmt: skip
    return _ordenar(out)


def _carpeta(raiz: Path) -> Path:
    c = raiz / "calendario"
    c.mkdir(parents=True, exist_ok=True)
    return c


def guardar(raiz: Path, tabla: Any, fuente: str) -> dict[str, Any]:
    """Guarda el calendario (sustituye al anterior) y su manifiesto."""
    if tabla.num_rows == 0:
        raise ErrorCalendario("el calendario no tiene eventos")
    c = _carpeta(raiz)
    pq.write_table(tabla, c / "calendario.parquet")
    ts = tabla.column("ts").to_numpy()
    imp = tabla.column("importancia").to_numpy()
    man = {
        "fuente": fuente,
        "eventos": int(tabla.num_rows),
        "alta": int((imp == 3).sum()),
        "desde": ts_a_iso(int(ts.min())),
        "hasta": ts_a_iso(int(ts.max())),
        "monedas": sorted(set(tabla.column("moneda").to_pylist())),
        "importado": datetime.now(UTC).isoformat(timespec="seconds"),
    }
    (c / "manifiesto.json").write_text(json.dumps(man, ensure_ascii=False, indent=2) + "\n",
                                       encoding="utf-8")  # fmt: skip
    return man


def leer(raiz: Path) -> Any | None:
    ruta = raiz / "calendario" / "calendario.parquet"
    return pq.read_table(ruta) if ruta.exists() else None


def manifiesto(raiz: Path) -> dict[str, Any] | None:
    ruta = raiz / "calendario" / "manifiesto.json"
    if not ruta.exists():
        return None
    d: dict[str, Any] = json.loads(ruta.read_text(encoding="utf-8"))
    return d


def monedas_de(ficha: Any) -> tuple[str, ...]:
    """Las monedas cuyas noticias afectan a un símbolo: su divisa base y la de beneficio, como las
    da MT5 al EA (`SYMBOL_CURRENCY_BASE` y `SYMBOL_CURRENCY_PROFIT`). XAUUSD: XAU no tiene
    noticias, así que cuenta USD; EURUSD: EUR y USD."""
    return tuple(sorted({m for m in (ficha.divisa_base, ficha.divisa_beneficio) if m}))


def de_utc(ts_ns: np.ndarray, zona: str) -> np.ndarray:
    """ns UTC -> segundos de hora del servidor (lo contrario de `a_utc`)."""
    import polars as pl

    utc = pl.Series(np.asarray(ts_ns, np.int64)).cast(pl.Datetime("ns", "UTC"))
    if zona.startswith("fijo:"):
        horas = float(zona.split(":", 1)[1])
        s: np.ndarray = (np.asarray(ts_ns, np.int64) + int(horas * 3600 * 10**9)) // 10**9
        return s
    if zona == "ny+7":
        local = utc.dt.convert_time_zone("America/New_York").dt.replace_time_zone(None)
        local = local.dt.offset_by("7h")
    elif zona == "eet":
        local = utc.dt.convert_time_zone("Europe/Athens").dt.replace_time_zone(None)
    else:
        raise ValueError(f"zona del servidor desconocida: {zona!r} (ny+7, eet o fijo:<horas>)")
    out: np.ndarray = local.cast(pl.Int64).to_numpy() // 10**9
    return out


def escribir_para_ea(tabla: Any, ruta: Path, zona_servidor: str = "eet") -> Path:
    """El CSV que lee el EA en el tester (`calendario.csv` de `Forja` en la carpeta común): el mismo
    formato que exporta el script, en hora del servidor. Así el motor y el EA ven los mismos
    eventos aunque el calendario venga de un CSV propio."""
    ts = de_utc(tabla.column("ts").to_numpy(), zona_servidor)
    lineas = ["# forja calendario para el EA v1", f"# zona_servidor={zona_servidor}",
              "time_servidor,moneda,importancia,evento_id,nombre"]  # fmt: skip
    for t, m, i, e, n in zip(ts, tabla.column("moneda").to_pylist(),
                             tabla.column("importancia").to_pylist(),
                             tabla.column("evento_id").to_pylist(),
                             tabla.column("nombre").to_pylist(), strict=True):  # fmt: skip
        lineas.append(f"{int(t)},{m},{int(i)},{int(e)},{str(n).replace(',', ';')}")
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text("\n".join(lineas) + "\n", encoding="ascii", errors="replace")
    return ruta


def sha(raiz: Path) -> str | None:
    """La huella del calendario guardado: va en los parámetros de las pruebas que lo usan."""
    ruta = raiz / "calendario" / "calendario.parquet"
    if not ruta.exists():
        return None
    import hashlib

    return hashlib.sha256(ruta.read_bytes()).hexdigest()


_CACHE: dict[str, tuple[float, Any]] = {}


def activo() -> tuple[Any | None, Path]:
    """El calendario del almacén de este proceso (`FORJA_DATA_STORE`, como el CLI), en caché
    mientras el fichero no cambie."""
    import os

    raiz = Path(os.environ.get("FORJA_DATA_STORE") or Path.cwd() / "data_store")
    ruta = raiz / "calendario" / "calendario.parquet"
    if not ruta.exists():
        return None, raiz
    marca = ruta.stat().st_mtime
    guardado = _CACHE.get(str(ruta))
    if guardado is None or guardado[0] != marca:
        guardado = (marca, pq.read_table(ruta))
        _CACHE[str(ruta)] = guardado
    return guardado[1], raiz


_HUELLA: dict[str, tuple[float, str]] = {}


def huella_activa() -> str | None:
    """Los 16 primeros caracteres del sha del calendario del proceso, en caché por fecha."""
    _, raiz = activo()
    ruta = raiz / "calendario" / "calendario.parquet"
    if not ruta.exists():
        return None
    marca = ruta.stat().st_mtime
    guardada = _HUELLA.get(str(ruta))
    if guardada is None or guardada[0] != marca:
        guardada = (marca, (sha(raiz) or "")[:16])
        _HUELLA[str(ruta)] = guardada
    return guardada[1]
