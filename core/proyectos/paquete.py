"""Resultados ligados a cada versión, el resumen de la pantalla de proyectos y el proyecto en un
ZIP (§13; plan de la Fase 4, §4 y paso 7).

- **Enlace con los resultados:** sale del `hash_completo` del manifiesto de cada resultado, que
  es el de la versión guardada. No se guarda en ningún otro sitio.
- **ZIP:** `proyecto.json` (estrategias y versiones, con su hash, comentario y fecha), el grafo
  de cada versión, el manifiesto de cada resultado ligado y, si se pide, los resultados enteros.
- **Importar** comprueba todo antes de escribir nada: el formato, que cada grafo dé el hash que
  dice y que ninguna ruta salga de su carpeta. Las versiones se guardan de una vez (todo o nada) y
  los resultados que ya existen no se tocan (son inmutables).
- **El registro de pruebas no viaja.** La N es la de este almacén (principio 9): el ZIP solo lleva,
  como dato, las pruebas que tenía cada estrategia en el almacén de origen.
"""

import io
import json
import re
import shutil
import zipfile
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from typing import Any

import core
from core.canonico import json_canonico
from core.graph.esquema import Grafo
from core.graph.hash import forma, hash_completo, hash_logica
from core.graph.migrar import GrafoInvalido, cargar
from core.proyectos import ErrorProyectos, Proyecto, Proyectos

FORMATO = 1
# La marca que deja la importación en cada carpeta de resultados que copia.
IMPORTADO = "importado.json"
# Lo que puede ocupar un ZIP una vez descomprimido: más es un error o un ZIP malicioso.
MAX_DESCOMPRIMIDO = 4 * 1024**3
_NOMBRE_SEGURO = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._ -]{0,199}$")


@dataclass(frozen=True)
class Enlace:
    """Un resultado del almacén y la estrategia de la que sale."""

    carpeta: str  # nombre de la carpeta en resultados/
    hash_logica: str  # el de la estrategia de origen (ver `hash_origen`)
    comando: str
    creado: str
    simbolo: str
    timeframe: str


def hash_origen(carpeta: Path, manifiesto: dict[str, Any]) -> str:
    """El `hash_logica` de la estrategia que se lanzó. En un backtest es el del manifiesto; una
    validación guarda en el manifiesto la combinación elegida por la optimización, y el de la
    estrategia lanzada va en `informe.json`. Es el que se compara con el de cada versión."""
    try:
        informe = json.loads((carpeta / "informe.json").read_text(encoding="utf-8"))
        return str(informe["estrategia"]["hash_logica"])
    except OSError, ValueError, KeyError, TypeError:
        return str(manifiesto["estrategia"]["hash_logica"])


def indice_resultados(resultados: Path) -> list[Enlace]:
    """Los resultados con manifiesto, leídos tal cual (sin validar: es un índice, no un uso)."""
    if not resultados.is_dir():
        return []
    enlaces = []
    for f in sorted(resultados.glob("*/manifest.json")):
        try:
            m = json.loads(f.read_text(encoding="utf-8"))
            enlaces.append(
                Enlace(
                    carpeta=f.parent.name,
                    hash_logica=hash_origen(f.parent, m),
                    comando=str(m.get("comando", "")),
                    creado=str(m.get("creado", "")),
                    simbolo=str(m["dataset"]["simbolo"]),
                    timeframe=str(m["dataset"]["timeframe"]),
                )
            )
        except OSError, ValueError, KeyError, TypeError:
            continue  # un manifiesto roto no tumba la lista
    return enlaces


def tipo_resultado(carpeta: str) -> str:
    """El tipo por el prefijo que pone el núcleo (`opt-`, `validacion-`…), como la web."""
    for prefijo, tipo in (
        ("opt-", "optimizacion"),
        ("validacion-", "validacion"),
        ("lote-", "lote"),
        ("estres-", "estres"),
        ("ea-", "exportacion"),
        ("paridad-", "paridad"),
    ):
        if carpeta.startswith(prefijo):
            return tipo
    return "backtest"


def veredicto(resultados: Path, carpeta: str) -> dict[str, Any] | None:
    """El veredicto de una validación y, si se examinó, el del examen final."""
    d = resultados / carpeta
    try:
        informe = json.loads((d / "informe.json").read_text(encoding="utf-8"))
    except OSError, ValueError:
        return None
    examen = None
    if (d / "examen.json").is_file():
        try:
            examen = json.loads((d / "examen.json").read_text(encoding="utf-8")).get("veredicto")
        except OSError, ValueError:
            examen = None
    return {"veredicto": informe.get("veredicto"), "simbolo": informe.get("simbolo"),
            "examen": examen}  # fmt: skip


def resumen(
    pr: Proyectos,
    enlaces: Iterable[Enlace],
    resultados: Path,
    pruebas: Callable[[Grafo], int | None],
) -> list[dict[str, Any]]:
    """La pantalla de proyectos: cada estrategia con su última versión, cuántas pruebas lleva la
    familia de esa versión (la N), su última validación y su última actividad (la última
    versión o el último resultado, lo que sea más reciente)."""
    por_hash: dict[str, list[Enlace]] = {}
    for enlace in enlaces:
        por_hash.setdefault(enlace.hash_logica, []).append(enlace)
    salida = []
    for p in pr.proyectos():
        estrategias = []
        for e in pr.estrategias(p.id):
            versiones = pr.versiones(e.id)
            logicas = {hash_logica(pr.grafo(e.id, v.numero)) for v in versiones}
            ligados = sorted(
                (x for h in logicas for x in por_hash.get(h, [])), key=lambda x: x.creado
            )
            ultima = versiones[-1] if versiones else None
            validaciones = [x for x in ligados if tipo_resultado(x.carpeta) == "validacion"]
            val = None
            if validaciones:
                x = validaciones[-1]
                val = {"carpeta": x.carpeta, "creado": x.creado}
                val |= veredicto(resultados, x.carpeta) or {}
            ultimo = None
            if ligados:
                x = ligados[-1]
                ultimo = {"carpeta": x.carpeta, "creado": x.creado,
                          "tipo": tipo_resultado(x.carpeta)}  # fmt: skip
            fechas = [e.creada] + [v.creada for v in versiones] + [x.creado for x in ligados]
            estrategias.append(
                {
                    "id": e.id,
                    "nombre": e.nombre,
                    "creada": e.creada,
                    "versiones": len(versiones),
                    "ultima_version": None if ultima is None else ultima.__dict__,
                    "pruebas": None if ultima is None else pruebas(pr.grafo(e.id, ultima.numero)),
                    "resultados": len(ligados),
                    "ultimo_resultado": ultimo,
                    "validacion": val,
                    "ultima_actividad": max(_normalizar(f) for f in fechas),
                }
            )
        salida.append({**p.__dict__, "estrategias": estrategias})
    return salida


def _normalizar(fecha: str) -> str:
    """Las fechas de las versiones llevan `+00:00` y las de los manifiestos `Z`: se comparan
    como texto en la misma forma."""
    return fecha.replace("+00:00", "Z")


# --- exportar --------------------------------------------------------------------------


def _carpeta_estrategia(nombre: str, eid: int) -> str:
    limpio = re.sub(r"[^A-Za-z0-9._-]+", "_", nombre).strip("._") or "estrategia"
    return f"{eid:04d}_{limpio[:60]}"


def exportar(
    pr: Proyectos,
    proyecto_id: int,
    resultados: Path,
    *,
    con_resultados: bool = False,
    pruebas: Callable[[Grafo], int | None] | None = None,
) -> bytes:
    """El proyecto en un ZIP. Con `con_resultados`, además las carpetas enteras de sus
    resultados (pueden ocupar mucho)."""
    p = pr.proyecto(proyecto_id)
    if p is None:
        raise ErrorProyectos(f"no existe el proyecto {proyecto_id}")
    hashes: set[str] = set()
    estrategias = []
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for e in pr.estrategias(p.id):
            carpeta = _carpeta_estrategia(e.nombre, e.id)
            versiones = []
            for v in pr.versiones(e.id):
                g = pr.grafo(e.id, v.numero)
                fichero = f"estrategias/{carpeta}/v{v.numero}.json"
                z.writestr(fichero, json_canonico(forma(g, "completo")))
                versiones.append({"numero": v.numero, "hash": v.hash, "comentario": v.comentario,
                                  "creada": v.creada, "fichero": fichero})  # fmt: skip
                hashes.add(hash_logica(g))
            ultima = pr.ultima(e.id)
            n = None
            if pruebas is not None and ultima is not None:
                n = pruebas(pr.grafo(e.id, ultima.numero))
            estrategias.append({"nombre": e.nombre, "creada": e.creada, "versiones": versiones,
                                "pruebas_en_origen": n})  # fmt: skip
        ligados = [x for x in indice_resultados(resultados) if x.hash_logica in hashes]
        for x in ligados:
            z.write(resultados / x.carpeta / "manifest.json", f"manifiestos/{x.carpeta}.json")
            if con_resultados:
                for f in sorted((resultados / x.carpeta).rglob("*")):
                    if f.is_file():
                        rel = f.relative_to(resultados).as_posix()
                        z.write(f, f"resultados/{rel}")
        z.writestr(
            "proyecto.json",
            json.dumps(
                {
                    "formato": FORMATO,
                    "forja_version": core.__version__,
                    "nombre": p.nombre,
                    "creado": p.creado,
                    "estrategias": estrategias,
                    "resultados": [x.carpeta for x in ligados],
                    "con_resultados": con_resultados,
                    "aviso": "Las pruebas registradas no viajan: la N es la del almacén donde se "
                    "importe. Forja no promete rentabilidad.",
                },
                indent=2,
                ensure_ascii=False,
            ),
        )
    return buf.getvalue()


# --- importar --------------------------------------------------------------------------


@dataclass
class Importacion:
    proyecto: Proyecto
    estrategias: int
    versiones: int
    resultados_copiados: list[str] = field(default_factory=list)
    resultados_existentes: list[str] = field(default_factory=list)
    pruebas_en_origen: dict[str, int | None] = field(default_factory=dict)


def _ruta_segura(nombre: str) -> PurePosixPath:
    p = PurePosixPath(nombre)
    if p.is_absolute() or not p.parts or any(not _NOMBRE_SEGURO.match(x) for x in p.parts):
        raise ErrorProyectos(f"el ZIP trae una ruta no admitida: {nombre!r}")
    return p


def importar(
    pr: Proyectos, datos: bytes, resultados: Path, *, nombre: str | None = None
) -> Importacion:
    """Crea un proyecto nuevo desde un ZIP de `exportar`. `nombre` cambia el del proyecto (si el
    original ya existe aquí). Falla sin escribir nada si el ZIP no es válido."""
    try:
        z = zipfile.ZipFile(io.BytesIO(datos))
    except zipfile.BadZipFile as e:
        raise ErrorProyectos("no es un ZIP válido") from e
    with z:
        infos = {i.filename: i for i in z.infolist() if not i.is_dir()}
        for n in infos:
            _ruta_segura(n)
        if sum(i.file_size for i in infos.values()) > MAX_DESCOMPRIMIDO:
            raise ErrorProyectos("el ZIP ocupa demasiado descomprimido")
        if "proyecto.json" not in infos:
            raise ErrorProyectos("al ZIP le falta proyecto.json: no es un proyecto de Forja")
        try:
            meta = json.loads(z.read("proyecto.json"))
        except ValueError as e:
            raise ErrorProyectos("proyecto.json no es JSON") from e
        if not isinstance(meta, dict) or meta.get("formato") != FORMATO:
            raise ErrorProyectos(f"formato de proyecto no admitido: {meta.get('formato')!r}")

        estrategias: list[tuple[str, list[tuple[Grafo, str, str]]]] = []
        pruebas_origen: dict[str, int | None] = {}
        try:
            for est in meta["estrategias"]:
                versiones = []
                for v in sorted(est["versiones"], key=lambda v: int(v["numero"])):
                    if v["fichero"] not in infos:
                        raise ErrorProyectos(f"al ZIP le falta {v['fichero']}")
                    try:
                        g = cargar(z.read(v["fichero"]).decode("utf-8"))
                    except (GrafoInvalido, UnicodeDecodeError) as x:
                        raise ErrorProyectos(f"{v['fichero']} no es un grafo válido: {x}") from x
                    if hash_completo(g) != v["hash"]:
                        raise ErrorProyectos(f"{v['fichero']} no cuadra con su hash: está dañado")
                    versiones.append((g, str(v["comentario"]), str(v["creada"])))
                estrategias.append((str(est["nombre"]), versiones))
                pruebas_origen[str(est["nombre"])] = est.get("pruebas_en_origen")
        except (KeyError, TypeError, ValueError) as x:
            if isinstance(x, ErrorProyectos):
                raise
            raise ErrorProyectos(f"proyecto.json no tiene la forma esperada: {x}") from x

        por_carpeta: dict[str, list[str]] = {}
        for n in infos:
            partes = PurePosixPath(n).parts
            if partes[0] == "resultados" and len(partes) >= 3:
                por_carpeta.setdefault(partes[1], []).append(n)

        proyecto = pr.importar(nombre or str(meta["nombre"]), estrategias)

        copiados, existentes = [], []
        resultados.mkdir(parents=True, exist_ok=True)
        for carpeta, ficheros in sorted(por_carpeta.items()):
            destino = resultados / carpeta
            if destino.exists():
                existentes.append(carpeta)
                continue
            tmp = resultados / f".tmp-importar-{carpeta}"
            shutil.rmtree(tmp, ignore_errors=True)
            try:
                for n in ficheros:
                    rel = PurePosixPath(n).relative_to(f"resultados/{carpeta}")
                    f = tmp.joinpath(*rel.parts)
                    f.parent.mkdir(parents=True, exist_ok=True)
                    f.write_bytes(z.read(n))
                # Viene de otro almacén: su corte del holdout y su registro pueden ser otros.
                (tmp / IMPORTADO).write_text(
                    json.dumps({"proyecto": str(meta["nombre"]), "formato": FORMATO},
                               ensure_ascii=False),
                    encoding="utf-8",
                )  # fmt: skip
                tmp.rename(destino)
            except BaseException:
                shutil.rmtree(tmp, ignore_errors=True)
                raise
            copiados.append(carpeta)
    return Importacion(
        proyecto=proyecto,
        estrategias=len(estrategias),
        versiones=sum(len(v) for _, v in estrategias),
        resultados_copiados=copiados,
        resultados_existentes=existentes,
        pruebas_en_origen=pruebas_origen,
    )
