"""Genera `docs/fondeo/diagnostico.md` (fase 14, ADR-0060) a partir de
`docs/fondeo/remedida-fase14.json`, que deja `scripts/remedir_fase14.py`.

Clasificación por causa. Cada pareja se clasifica por sus `motivos` (las claves que da la
validación: `core/validate/embudo.py`, `suite.py` y `veredicto.py`), en este orden de prioridad:

1. **coste**: `costes` (el profit factor con costes queda por debajo del mínimo).
2. **muestra**: `muestra`, `sin_operaciones` (pocas operaciones para juzgar; ADR-0006).
3. **sin ventaja fuera de muestra**: `rendimiento_oos`, `base`, `deriva_del_activo`, `azar`,
   `deflated_sharpe`, `pbo`, `antisobreajuste_abajo`, `walkforward`, `concentracion` y los
   `holdout_*`: el resultado no se sostiene fuera de los datos de ajuste o no le gana al activo.
4. **riesgo**: `riesgo`, `montecarlo_dd`, `montecarlo_ruina` (el drawdown o la ruina la tumban).
5. **fragilidad**: `sensibilidad`, `multiactivo` (se rompe al mover parámetros o en otros activos).

El orden pone primero lo que se puede arreglar o descartar con datos: si una pareja tiene a la vez
poca muestra y mal Sharpe de prueba, lo primero que pasa es que no se puede juzgar, no que se
haya juzgado y perdido. Una pareja con más de una causa cuenta en la de mayor prioridad. Sin
motivos de fallo (moderadas y robustas, solo con advertencias) queda como «sin causa de rechazo».
El recuento por clave (sección 3) cuenta todas las claves, sin prioridad.

Uso: uv run python -m scripts.diagnostico_fase14
"""

import json
import re
from collections import Counter
from pathlib import Path
from typing import Any

RAIZ = Path(__file__).resolve().parents[1]
FONDEO = RAIZ / "docs" / "fondeo"
ENTRADA = FONDEO / "remedida-fase14.json"
ORO = FONDEO / "diagnostico-oro.md"
SALIDA = FONDEO / "diagnostico.md"

NOTA_FINAL = "Resultados sobre datos pasados."

CAUSAS: list[tuple[str, str, frozenset[str]]] = [
    ("coste", "coste", frozenset({"costes"})),
    ("muestra", "falta de muestra", frozenset({"muestra", "sin_operaciones"})),
    (
        "ventaja",
        "sin ventaja fuera de muestra",
        frozenset(
            {
                "rendimiento_oos",
                "base",
                "deriva_del_activo",
                "azar",
                "deflated_sharpe",
                "pbo",
                "antisobreajuste_abajo",
                "walkforward",
                "concentracion",
            }
        ),
    ),
    ("riesgo", "riesgo", frozenset({"riesgo", "montecarlo_dd", "montecarlo_ruina"})),
    ("fragilidad", "fragilidad", frozenset({"sensibilidad", "multiactivo"})),
]
SIN_CAUSA = ("sin_causa", "sin causa de rechazo")
NOMBRE_VEREDICTO = {
    "robusto": "robusto",
    "moderado": "moderado",
    "fragil": "frágil",
    "rechazado": "rechazado",
}
NOMBRES_EN_TEXTO = {"Robusta", "Moderada", "Frágil", "Rechazada"}
ESTADOS_DE_FALLO = frozenset({"falla"})


def _num(x: Any, dec: int = 2) -> str:
    if x is None:
        return "—"
    return f"{float(x):.{dec}f}".replace(".", ",")


def _celda(texto: str) -> str:
    return texto.replace("|", "/").replace("\n", " ").strip()


def _separar(clave: str) -> tuple[str, str]:
    estrategia, _, activo = clave.partition("|")
    return estrategia, activo


def causa_de(motivos: list[str]) -> tuple[str, str]:
    """La causa principal de una pareja según la prioridad de la docstring del módulo."""
    for clave, nombre, claves in CAUSAS:
        if any(m in claves or (clave == "ventaja" and m.startswith("holdout_")) for m in motivos):
            return clave, nombre
    return SIN_CAUSA


def primera_capa(fila: dict[str, Any]) -> str:
    """La primera capa con estado `falla`; si ninguna, «veredicto» cuando el veredicto es
    rechazado (el mínimo de operaciones lo aplica `decidir`, no una capa) o «—»."""
    for c in fila.get("capas") or []:
        if c.get("estado") in ESTADOS_DE_FALLO:
            return str(c["clave"])
    return "veredicto" if fila.get("veredicto") == "rechazado" else "—"


def _frases(texto: str) -> list[str]:
    return [f for f in re.split(r"(?<=[.!?])\s+(?=[A-ZÁÉÍÓÚÑ])", texto.strip()) if f]


def falta(fila: dict[str, Any]) -> str:
    """«Cuánto le faltó»: las primeras razones de la explicación del veredicto, sin el nombre del
    veredicto, sin advertencias ni la nota sobre datos pasados; con coma decimal. Si no hay
    explicación, se arma con los números del tramo de prueba."""
    razones = []
    for f in _frases(fila.get("explicacion") or ""):
        if f.rstrip(".") in NOMBRES_EN_TEXTO or f.startswith("Advertencias:"):
            continue
        if "datos pasados" in f:
            continue
        razones.append(f)
    texto = " ".join(razones[:2])
    if not texto:
        t = (fila.get("tramos") or {}).get("prueba") or {}
        if t.get("sharpe") is None and t.get("operaciones") is None:
            return "—"
        texto = f"Sharpe de prueba {_num(t.get('sharpe'))}; {t.get('operaciones', '—')} operaciones"
    texto = re.sub(r"(?<=\d)\.(?=\d)", ",", texto)
    if len(texto) > 220:
        texto = texto[:217].rstrip() + "..."
    return _celda(texto)


def _tabla(filas: dict[str, dict[str, Any]]) -> list[str]:
    cab = [
        "Estrategia",
        "Activo",
        "Operaciones",
        "Sharpe entrenamiento",
        "Sharpe prueba",
        "PF total",
        "Veredicto",
        "Primera capa que falla",
        "Cuánto le faltó",
    ]
    out = ["| " + " | ".join(cab) + " |", "|" + "---|" * len(cab)]
    for clave, f in filas.items():
        estrategia, activo = _separar(clave)
        t = f.get("tramos") or {}
        total, ent, pru = t.get("total") or {}, t.get("entrenamiento") or {}, t.get("prueba") or {}
        ops = total.get("operaciones")
        v = str(f.get("veredicto", "—"))
        celdas = [
            estrategia,
            activo,
            "—" if ops is None else str(int(ops)),
            _num(ent.get("sharpe")),
            _num(pru.get("sharpe")),
            _num(total.get("pf")),
            NOMBRE_VEREDICTO.get(v, v),
            primera_capa(f),
            falta(f),
        ]
        out.append("| " + " | ".join(_celda(c) for c in celdas) + " |")
    return out


def _dominante(causas: list[tuple[str, str]]) -> str:
    orden = [c[0] for c in CAUSAS] + [SIN_CAUSA[0]]
    nombres = {c[0]: c[1] for c in CAUSAS} | {SIN_CAUSA[0]: SIN_CAUSA[1]}
    cuenta = Counter(c for c, _ in causas)
    clave = min(cuenta, key=lambda k: (-cuenta[k], orden.index(k)))
    return f"{nombres[clave]} ({cuenta[clave]} de {len(causas)})"


def _resumen(filas: dict[str, dict[str, Any]]) -> list[str]:
    por_clave: Counter[str] = Counter()
    causas: dict[str, tuple[str, str]] = {}
    for clave, f in filas.items():
        motivos = list(f.get("motivos") or [])
        por_clave.update(set(motivos))
        causas[clave] = causa_de(motivos)
    out = ["Parejas por motivo de la validación (una pareja puede tener varios):", ""]
    if por_clave:
        for m, n in sorted(por_clave.items(), key=lambda kv: (-kv[1], kv[0])):
            out.append(f"- `{m}`: {n}")
    else:
        out.append("- Ninguna pareja tiene motivos.")
    out += ["", "Parejas por causa principal (prioridad: coste, muestra, ventaja, riesgo):", ""]
    cuenta = Counter(c[1] for c in causas.values())
    for _, nombre, _ in [*CAUSAS, (*SIN_CAUSA, frozenset())]:
        out.append(f"- {nombre}: {cuenta.get(nombre, 0)}")
    for titulo, indice in (("Por estrategia", 0), ("Por activo", 1)):
        grupos: dict[str, list[tuple[str, str]]] = {}
        for clave, causa in causas.items():
            grupos.setdefault(_separar(clave)[indice], []).append(causa)
        out += ["", f"{titulo}, la causa que domina:", ""]
        out += [f"- {g}: {_dominante(c)}" for g, c in grupos.items()]
    return out


def _ventaja(filas: dict[str, dict[str, Any]]) -> list[str]:
    con = {k: f for k, f in filas.items() if (f.get("criterio") or {}).get("ventaja")}
    if not con:
        return ["Ninguna pareja tiene ventaja con la medida válida."]
    out = []
    for clave, f in con.items():
        c = f["criterio"]
        o = f.get("operabilidad")
        if o:
            oper = (
                f"{'operable' if o.get('operable') else 'no operable'}: se pierde el "
                f"{_num(100 * float(o.get('fraccion_perdida', 0)), 1)} % de las entradas "
                f"(máximo {_num(100 * float(o.get('maximo', 0)), 1)} %)"
            )
        elif c.get("operable") is None:
            oper = "operabilidad sin simular"
        else:
            oper = "operable" if c["operable"] else "no operable"
        pendientes = c.get("explicacion") or []
        resto = "; ".join(pendientes) if pendientes else "cumple todos los criterios"
        estado = "apta" if c.get("apta") else "no apta"
        v = str(f.get("veredicto", "—"))
        out.append(
            f"- {clave.replace('|', ' / ')}: {NOMBRE_VEREDICTO.get(v, v)}, {oper}; {estado} "
            f"({resto})."
        )
    return out


def generar(filas: dict[str, Any], oro: str | None) -> str:
    """El texto completo del diagnóstico. Pura: no lee ni escribe ficheros."""
    n = len(filas)
    partes = [
        "# Diagnóstico de la fase 14",
        "",
        f"Qué le pasa a cada una de las {n} parejas de estrategia y activo cuando se miden con la "
        "medida válida. Sale de `docs/fondeo/remedida-fase14.json` (`scripts/remedir_fase14.py`): "
        "las medidas son con lotes exactos (fase 14, ADR-0060) y no se abrió ningún holdout.",
        "",
        "## 1. Una fila por pareja",
        "",
        *_tabla(filas),
        "",
        "## 2. Qué mata a cada una",
        "",
        *_resumen(filas),
        "",
        "## 3. Parejas con ventaja",
        "",
        *_ventaja(filas),
        "",
        "## 4. El caso del oro",
        "",
    ]
    oro_limpio = "\n".join(
        linea for linea in (oro or "").strip().splitlines() if linea.strip() != NOTA_FINAL
    ).strip()
    partes += [oro_limpio or "Pendiente.", "", NOTA_FINAL]
    return "\n".join(partes) + "\n"


def main() -> None:
    filas = json.loads(ENTRADA.read_text(encoding="utf-8"))
    oro = ORO.read_text(encoding="utf-8") if ORO.exists() else None
    SALIDA.write_text(generar(filas, oro), encoding="utf-8")
    print(f"{len(filas)} parejas en {SALIDA}")


if __name__ == "__main__":
    main()
