"""Recolección del banco de reglas (plan de la fase 15, sección 1).

Clona los repositorios de `docs/banco/repositorios.json` en `D:/forja_salidas/banco/<id>/`,
fuera del repositorio, y escribe el inventario `docs/banco/fuentes.json`.

El código descargado es dato no fiable: aquí solo se clona, se borran binarios, se leen
ficheros como bytes y se calculan hashes. Nada se importa, compila ni ejecuta.

Uso (siempre desde D:\\forja): ``uv run python -m scripts.banco_clonar``. Es reanudable: un
clon completo se reutiliza; uno a medias (``<id>.parcial``) se descarta y se repite.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

RAIZ = Path(__file__).resolve().parents[1]
LISTA = RAIZ / "docs" / "banco" / "repositorios.json"
INVENTARIO = RAIZ / "docs" / "banco" / "fuentes.json"
DESTINO = Path("D:/forja_salidas/banco")

PAUSA_S = 2.0
TIMEOUT_CLON_S = 1800
TIMEOUT_GIT_S = 600

EXT_BINARIAS = frozenset(
    {
        ".ex4",
        ".ex5",
        ".dll",
        ".exe",
        ".so",
        ".dylib",
        ".bat",
        ".cmd",
        ".ps1",
        ".scr",
        ".msi",
        ".jar",
    }
)
EXT_FUENTE = frozenset({".mq4", ".mq5", ".mqh", ".py", ".ipynb"})

_PREFIJOS_LICENCIA = ("LICENSE", "LICENCE", "COPYING")

_RE_COMENTARIOS = re.compile(r"/\*.*?\*/|//[^\n]*", re.DOTALL)
_RE_ENTRADA = re.compile(r"\b(?:OnTick|OnTimer)\b")
_RE_START_MQ4 = re.compile(r"\bint\s+start\s*\(")
_RE_ONCALC = re.compile(r"\bOnCalculate\b")
_RE_ORDENES = re.compile(
    r"\b(?:OrderSend|OrderSendAsync|PositionOpen)\s*\("
    r"|\.\s*(?:Buy|Sell)\w*\s*\("
    r"|\.\s*OrderOpen\s*\("
    r"|\b(?:Open|Execute|Place)(?:Buy|Sell)\w*\s*\("
)
_RE_CABECERA = re.compile(
    r"copyright|\(c\)|©|licen[sc]e|licencia|spdx|\bgpl\b|\blgpl\b|\bagpl\b|\bmit\b|apache|\bbsd\b",
    re.IGNORECASE,
)


# ---------------------------------------------------------------- funciones puras


def es_binario(nombre: str) -> bool:
    """True si el nombre de fichero tiene una extensión de binario o script que se borra."""
    return Path(nombre).suffix.lower() in EXT_BINARIAS


def es_fuente(nombre: str) -> bool:
    return Path(nombre).suffix.lower() in EXT_FUENTE


def decodificar(datos: bytes) -> str:
    """Decodifica bytes de un fichero fuente (MQL suele venir en UTF-16 con BOM)."""
    if datos.startswith((b"\xff\xfe", b"\xfe\xff")):
        return datos.decode("utf-16", errors="replace")
    if datos.startswith(b"\xef\xbb\xbf"):
        return datos[3:].decode("utf-8", errors="replace")
    muestra = datos[:200]
    if len(muestra) >= 4 and muestra[1::2].count(0) > len(muestra) // 4:
        return datos.decode("utf-16-le", errors="replace")
    return datos.decode("utf-8", errors="replace")


def reconocer_licencia(texto: str) -> str | None:
    """Reconoce la licencia por su texto: MIT, GPL-2.0/3.0, LGPL, AGPL-3.0, Apache-2.0, BSD."""
    t = " ".join(texto.lower().split())
    titulos = {
        "agpl": "gnu affero general public license",
        "lgpl": "gnu lesser general public license",
        "gpl": "gnu general public license",
    }
    halladas = [(t.find(v), k) for k, v in titulos.items() if t.find(v) >= 0]
    if halladas:
        pos, clave = min(halladas)
        version = re.search(r"version (\d(?:\.\d)?)", t[pos : pos + 200])
        v = version.group(1) if version else None
        if clave == "agpl":
            return "AGPL-3.0" if v in (None, "3", "3.0") else None
        if clave == "lgpl":
            if v in ("3", "3.0"):
                return "LGPL-3.0"
            if v == "2.1":
                return "LGPL-2.1"
            return "LGPL"
        if v in ("3", "3.0"):
            return "GPL-3.0"
        if v in ("2", "2.0"):
            return "GPL-2.0"
        return None
    if "apache license" in t and "version 2.0" in t:
        return "Apache-2.0"
    if "permission is hereby granted, free of charge" in t:
        return "MIT"
    if "redistribution and use in source and binary forms" in t:
        return "BSD-3-Clause" if "neither the name" in t else "BSD-2-Clause"
    return None


def clasificar_tipo(ruta: str, texto: str) -> str:
    """Tipo mecánico del fichero: ea, indicador, include, python, cuaderno u otro."""
    ext = Path(ruta).suffix.lower()
    if ext == ".mqh":
        return "include"
    if ext == ".py":
        return "python"
    if ext == ".ipynb":
        return "cuaderno"
    if ext in (".mq4", ".mq5"):
        limpio = _RE_COMENTARIOS.sub(" ", texto)
        entrada = _RE_ENTRADA.search(limpio) or (ext == ".mq4" and _RE_START_MQ4.search(limpio))
        if entrada and _RE_ORDENES.search(limpio):
            return "ea"
        if _RE_ONCALC.search(limpio):
            return "indicador"
    return "otro"


def licencia_cabecera(texto: str) -> str | None:
    """Primera línea de las 40 primeras que menciona copyright o una licencia (≤200 car.)."""
    for linea in texto.splitlines()[:40]:
        if _RE_CABECERA.search(linea):
            return linea.strip()[:200]
    return None


def es_fichero_licencia(nombre: str) -> bool:
    base = nombre.upper()
    return any(base.startswith(p) for p in _PREFIJOS_LICENCIA)


def parsear_historial(salida: str) -> dict[str, tuple[str, str]]:
    """De `git log --reverse --name-status -M100% --format=%x01%cI` saca {ruta: (primero, último)}.

    Sigue los renombrados exactos: la ruta nueva hereda la fecha de alta de la antigua.
    """
    primero: dict[str, str] = {}
    ultimo: dict[str, str] = {}
    fecha = ""
    for linea in salida.splitlines():
        if linea.startswith("\x01"):
            fecha = linea[1:].strip()
            continue
        if not linea.strip() or not fecha:
            continue
        partes = linea.split("\t")
        estado = partes[0][:1]
        if estado == "R" and len(partes) >= 3:
            viejo, nuevo = partes[1], partes[2]
            primero[nuevo] = primero.get(viejo, fecha)
            ultimo[nuevo] = fecha
        elif estado == "C" and len(partes) >= 3:
            primero.setdefault(partes[2], fecha)
            ultimo[partes[2]] = fecha
        elif len(partes) >= 2:
            ruta = partes[1]
            if estado == "A":
                primero.setdefault(ruta, fecha)
            ultimo[ruta] = fecha
    return {r: (primero.get(r, u), u) for r, u in ultimo.items()}


# ---------------------------------------------------------------- git y disco


def _entorno() -> dict[str, str]:
    env = dict(os.environ)
    env["GIT_LFS_SKIP_SMUDGE"] = "1"
    env["GIT_TERMINAL_PROMPT"] = "0"
    return env


def _largo(p: Path) -> str:
    """Ruta con prefijo de ruta larga en Windows."""
    s = str(p.resolve())
    if os.name == "nt" and not s.startswith("\\\\?\\"):
        return "\\\\?\\" + s
    return s


def _git(destino: Path, *args: str) -> str:
    r = subprocess.run(
        [
            "git",
            "-C",
            str(destino),
            "-c",
            "core.quotepath=false",
            "-c",
            "core.fsmonitor=false",
            *args,
        ],
        capture_output=True,
        env=_entorno(),
        timeout=TIMEOUT_GIT_S,
        check=True,
    )
    return r.stdout.decode("utf-8", errors="replace")


def _borrar_arbol(ruta: Path) -> None:
    raiz = DESTINO.resolve()
    objetivo = ruta.resolve()
    if raiz not in objetivo.parents:
        raise RuntimeError(f"No se borra fuera de {raiz}: {objetivo}")

    def _forzar(func: Any, p: str, _exc: Any) -> None:
        os.chmod(p, stat.S_IWRITE)
        func(p)

    shutil.rmtree(_largo(objetivo), onerror=_forzar)


def clonar(url: str, destino: Path) -> str | None:
    """Clona en `<destino>.parcial` y renombra al terminar. Devuelve None o el motivo del fallo."""
    parcial = destino.with_name(destino.name + ".parcial")
    if parcial.exists():
        _borrar_arbol(parcial)
    orden = [
        "git", "clone", "--filter=blob:none", "--no-recurse-submodules",
        "-c", "core.symlinks=false", "-c", "core.longpaths=true", "-c", "core.fsmonitor=false",
        url, str(parcial),
    ]  # fmt: skip
    try:
        r = subprocess.run(orden, capture_output=True, env=_entorno(), timeout=TIMEOUT_CLON_S)
    except subprocess.TimeoutExpired:
        if parcial.exists():
            _borrar_arbol(parcial)
        return "tiempo agotado al clonar"
    if r.returncode != 0:
        if parcial.exists():
            _borrar_arbol(parcial)
        err = r.stderr.decode("utf-8", errors="replace").strip().splitlines()
        ultima = err[-1] if err else "sin mensaje"
        bajo = " ".join(err).lower()
        if "not found" in bajo or "could not read username" in bajo or "404" in bajo:
            return f"no existe o no es público (404): {ultima[:160]}"
        return f"fallo al clonar: {ultima[:160]}"
    os.rename(parcial, destino)
    return None


def borrar_binarios(destino: Path) -> int:
    """Borra los binarios del árbol de trabajo; cuenta los versionados (determinista)."""
    salida = _git(destino, "ls-files", "-z")
    n = 0
    for nombre in salida.split("\0"):
        if nombre and es_binario(nombre):
            n += 1
            p = destino / nombre
            try:
                os.chmod(_largo(p), stat.S_IWRITE)
                os.remove(_largo(p))
            except FileNotFoundError:
                pass
    return n


def buscar_licencia(destino: Path) -> tuple[str, str] | None:
    """(licencia, fichero) de la raíz, o None si no hay ninguna reconocible."""
    for hijo in sorted(destino.iterdir(), key=lambda p: p.name):
        if hijo.is_file() and not hijo.is_symlink() and es_fichero_licencia(hijo.name):
            texto = decodificar(hijo.read_bytes()[:200_000])
            lic = reconocer_licencia(texto)
            if lic:
                return lic, hijo.name
    return None


def inventariar(destino: Path) -> list[dict[str, Any]]:
    historial = parsear_historial(
        _git(destino, "log", "--reverse", "--name-status", "-M100%", "--format=%x01%cI")
    )
    ficheros: list[dict[str, Any]] = []
    for ruta in sorted(n for n in _git(destino, "ls-files", "-z").split("\0") if n):
        if not es_fuente(ruta):
            continue
        p = destino / ruta
        if p.is_symlink() or not p.is_file():
            continue
        datos = p.read_bytes()
        texto = decodificar(datos)
        primero, ultimo = historial.get(ruta, (None, None))
        ficheros.append(
            {
                "ruta": ruta,
                "sha256": hashlib.sha256(datos).hexdigest(),
                "bytes": len(datos),
                "tipo": clasificar_tipo(ruta, texto),
                "primer_commit": primero,
                "ultimo_commit": ultimo,
                "licencia_cabecera": licencia_cabecera(texto),
            }
        )
    return ficheros


# ---------------------------------------------------------------- programa


def main() -> int:
    if Path.cwd().resolve() != RAIZ:
        print(f"Ejecuta desde {RAIZ}", file=sys.stderr)
        return 2
    lista = json.loads(LISTA.read_text(encoding="utf-8"))
    DESTINO.mkdir(parents=True, exist_ok=True)
    repos: list[dict[str, Any]] = []
    excluidos: list[dict[str, str]] = []
    primera = True
    for item in lista:
        rid, url, esperada = item["id"], item["url"], item.get("licencia_esperada")
        destino = DESTINO / rid
        if not (destino / ".git").exists():
            if not primera:
                time.sleep(PAUSA_S)
            primera = False
            print(f"[{rid}] clonando {url}", flush=True)
            motivo = clonar(url, destino)
            if motivo:
                print(f"[{rid}] EXCLUIDO: {motivo}")
                excluidos.append({"id": rid, "url": url, "motivo": motivo})
                continue
        else:
            print(f"[{rid}] clon existente, se reutiliza", flush=True)
        borrados = borrar_binarios(destino)
        lic = buscar_licencia(destino)
        if lic is None:
            motivo = "sin licencia reconocible en la raíz (MIT, GPL, LGPL, AGPL, Apache, BSD)"
            _borrar_arbol(destino)
            print(f"[{rid}] EXCLUIDO: {motivo}")
            excluidos.append({"id": rid, "url": url, "motivo": motivo})
            continue
        ficheros = inventariar(destino)
        commit = _git(destino, "rev-parse", "HEAD").strip()
        repos.append(
            {
                "id": rid,
                "url": url,
                "commit": commit,
                "licencia": lic[0],
                "licencia_fichero": lic[1],
                "borrados": borrados,
                "ficheros": ficheros,
            }
        )
        por_tipo: dict[str, int] = {}
        for f in ficheros:
            por_tipo[f["tipo"]] = por_tipo.get(f["tipo"], 0) + 1
        marca = "" if lic[0] == esperada else f"  (esperada {esperada})"
        tipos = dict(sorted(por_tipo.items()))
        print(f"[{rid}] {lic[0]} en {lic[1]}{marca}; ficheros {tipos}; borrados {borrados}")
    repos.sort(key=lambda r: r["id"])
    excluidos.sort(key=lambda r: r["id"])
    salida = json.dumps(
        {"repositorios": repos, "excluidos": excluidos}, ensure_ascii=False, indent=2
    )
    INVENTARIO.write_text(salida + "\n", encoding="utf-8", newline="\n")
    print(f"Inventario: {INVENTARIO} ({len(repos)} repositorios, {len(excluidos)} excluidos)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
