"""Flujos de la calibración de la campaña binaria del banco (plan de la fase 15, §6, ADR-0061).

- **`calibrar_azar`**: la campaña entera (descubrimiento, hipótesis, confirmación) sobre señales al
  azar con la misma frecuencia por hora que las de cada regla, con varias semillas. Criterio: como
  mucho una pasada de cada veinte tiene alguna hipótesis confirmada o candidata. Sus pruebas van al
  registro marcadas `calibracion` y no cuentan en la N de ninguna familia.
- **`calibrar_plantada`**: cuántas veces la cadena entera detecta una ventaja plantada, en una copia
  en memoria de los precios, para cada acierto y número de contratos.

Los dos son reanudables (un fichero por semilla o por celda) y escriben su parte de
`docs/banco/calibracion.json`. Nada toca el holdout.
"""

import hashlib
import json
from pathlib import Path
from typing import Any

import numpy as np

from core.banco import calibracion as cal
from core.banco import campana as bc
from core.binarias import PAGO
from core.campana import medir as cm
from core.data.almacen import Almacen
from core.flujos import banco_campana as fb
from core.progreso import Progreso, avisar
from core.trials.registro import Registro

ACIERTOS = (0.55, 0.58, 0.60, 0.65)
SEMILLAS = 20
MAXIMO_PASADAS = 1  # de 20


def _carpeta(almacen: Almacen, mz: dict[str, Any]) -> Path:
    return almacen.raiz / "resultados" / f"banco-calibracion-{mz['huella'][:16]}"


def _guardar(salida: Path, clave: str, datos: dict[str, Any]) -> None:
    previo = bc.leer_json(Path(salida)) or {}
    previo[clave] = datos
    bc.escribir_json(Path(salida), previo)


def calibrar_azar(
    *,
    almacen: Almacen,
    registro: Registro,
    indice: Path,
    matriz_ruta: Path,
    salida: Path,
    raiz: Path | None = None,
    activos: list[str] | None = None,
    semillas: int = SEMILLAS,
    muestra: int | None = None,
    workers: int = 1,
    maximo: int = MAXIMO_PASADAS,
    progreso: Progreso | None = None,
) -> dict[str, Any]:
    mz = bc.leer_json(Path(matriz_ruta))
    if mz is None:
        raise bc.ErrorBanco(f"no existe la matriz {matriz_ruta}")
    raiz_ = Path(raiz) if raiz is not None else fb.RAIZ_REPO
    reglas = bc.cargar_indice(Path(indice), raiz_)
    carpeta = _carpeta(almacen, mz)
    carpeta.mkdir(parents=True, exist_ok=True)
    base = cal.SenalesEnCache(bc.SenalesDeGrafos(reglas, raiz_), carpeta / "senales")
    activos_ok = sorted(activos or mz["activos"])
    # La muestra se fija antes de correr y no se cambia: si ya hay una, tiene que ser la misma.
    m_nueva = cal.muestra_de_la_matriz(mz, muestra)
    ruta_m = carpeta / "muestra.json"
    m_previa = bc.leer_json(ruta_m)
    if m_previa is not None and m_nueva is not None and m_previa != m_nueva:
        raise bc.ErrorBanco("la muestra de la calibración ya está fijada y es otra")
    fijada = m_previa if m_previa is not None else m_nueva
    if m_previa is None and m_nueva is not None:
        bc.escribir_json(ruta_m, m_nueva)
    claves = set(fijada["claves"]) if fijada else None

    por_semilla: list[dict[str, Any]] = []
    for k in range(semillas):
        avisar(progreso, f"azar s{k}", k + 1, semillas)
        ruta = carpeta / f"semilla-{k}.json"
        hecho = bc.leer_json(ruta)
        if hecho is None:
            etiqueta = f"azar-s{k}"
            filas = []
            for f in mz["filas"]:
                dentro = f["mide"] and (claves is None or cal.clave_fila(f) in claves)
                filas.append(
                    {**f, "mide": bool(dentro),
                     "motivo": None if dentro else (f["motivo"] or "fuera de la muestra")}
                )  # fmt: skip
            fuente = cal.FuenteAzar(base, k, mz["reparto"])
            p = fb._preparar(almacen, registro, Path(indice), raiz_, fuente, activos_ok,
                             tuple(mz["vencimientos"]), mz["minimo"], mz["reparto"], mz["pago"],
                             etiqueta)  # fmt: skip
            mzk = {**mz, "filas": filas, "pruebas": sum(f["mide"] for f in filas),
                   "huella": p.huella, "calibracion": etiqueta}  # fmt: skip
            bc.escribir_json(carpeta / f"matriz-s{k}.json", mzk)
            r = fb.campana(almacen=almacen, registro=registro, indice=Path(indice),
                           matriz_ruta=carpeta / f"matriz-s{k}.json", raiz=raiz_, fuente=fuente,
                           activos=activos_ok, workers=workers, reparto=mz["reparto"],
                           pago=mz["pago"], calibracion=etiqueta)  # fmt: skip
            e = r.datos["embudo"]
            hecho = {"semilla": k, "hipotesis": e["hipotesis"], "confirmadas": e["confirmadas"],
                     "candidatas": e["candidatas"]}  # fmt: skip
            bc.escribir_json(ruta, hecho)
            hecho = bc.leer_json(ruta)
        por_semilla.append(hecho)
    con_alguna = sum(1 for x in por_semilla if x["confirmadas"] > 0 or x["candidatas"] > 0)
    az = {
        "semillas": semillas,
        "maximo": maximo,
        "pasadas_con_alguna": con_alguna,
        "cumple": con_alguna <= maximo,
        "muestra": fijada,
        "huella_matriz": mz["huella"],
        "por_semilla": por_semilla,
    }
    _guardar(Path(salida), "azar", az)
    return dict(json.loads(json.dumps(az)))


def calibrar_plantada(
    *,
    almacen: Almacen,
    registro: Registro,
    matriz_ruta: Path,
    salida: Path,
    activo: str | None = None,
    tf: str = "M5",
    hora: int = 10,
    aciertos: tuple[float, ...] = ACIERTOS,
    contratos: tuple[int, ...] | None = None,
    repeticiones: int = 10,
    semilla: int = 0,
    pago: float = PAGO,
    progreso: Progreso | None = None,
) -> dict[str, Any]:
    """Plantar `acierto` en las entradas de una regla «a las `hora`:00 del servidor» y medir cuántas
    de `repeticiones` veces la cadena entera la detecta, con `contratos` en el descubrimiento (por
    defecto, los de las filas de la matriz: el menor, la mediana y el percentil 90)."""
    mz = bc.leer_json(Path(matriz_ruta))
    if mz is None:
        raise bc.ErrorBanco(f"no existe la matriz {matriz_ruta}")
    activo = (activo or mz["activos"][0]).upper()
    n_lista = tuple(contratos) if contratos else tuple(cal.contratos_de_matriz(mz))
    if not n_lista:
        raise bc.ErrorBanco("la matriz no tiene filas que se midan")
    carpeta = _carpeta(almacen, mz) / "plantada"
    carpeta.mkdir(parents=True, exist_ok=True)
    m = bc.construir_mercados(almacen, activo, [tf], mz["datasets"][activo], mz["cortes"][activo])[
        tf
    ]
    t = cm.tramos(m, mz["reparto"])
    familia = int(mz["pruebas"])
    filas = []
    total = len(aciertos) * len(n_lista)
    paso = 0
    for p in aciertos:
        for n in n_lista:
            paso += 1
            avisar(progreso, f"plantada {p:.0%} n={n}", paso, total)
            ruta = carpeta / f"{activo}-{tf}-{hora}-{p}-{n}-{repeticiones}-{semilla}.json"
            fila = bc.leer_json(ruta)
            if fila is None:
                res = []
                for rep in range(repeticiones):
                    sem = int(
                        hashlib.sha256(f"{semilla}|{p}|{n}|{rep}".encode()).hexdigest()[:12], 16
                    )
                    rng = np.random.default_rng(sem)
                    a = cal.elegir_entradas(m, hora, n, rng, t.descubrimiento)
                    b = cal.elegir_entradas(
                        m, hora, round(n * cal.CONTRATOS_CONFIRMACION), rng, t.confirmacion
                    )
                    entradas = a | b
                    res.append(cal.detectar(cal.plantar_ventaja(m, entradas, p), entradas,
                                            familia, pago))  # fmt: skip
                fila = {
                    "acierto_objetivo": p,
                    "contratos": n,
                    "contratos_reales": float(np.mean([x["n"] for x in res])),
                    "acierto_medio": float(np.mean([x["acierto"] for x in res])),
                    "detectadas": sum(x["detectada"] for x in res),
                    "hipotesis": sum(x["hipotesis"] for x in res),
                    "repeticiones": repeticiones,
                }
                bc.escribir_json(ruta, fila)
                fila = bc.leer_json(ruta)
            filas.append(fila)
    pl = {
        "activo": activo,
        "tf": tf,
        "hora": hora,
        "repeticiones": repeticiones,
        "familia": familia,
        "contratos": list(n_lista),
        "semilla": semilla,
        "filas": filas,
    }
    _guardar(Path(salida), "plantada", pl)
    return dict(json.loads(json.dumps(pl)))
