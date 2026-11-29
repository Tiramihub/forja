# ruff: noqa: E501
"""Saca del almacén (fuera de git) las hipótesis de las campañas de las fases 9 a 12 y las deja en
`campanas-9-12.jsonl`, para que el catálogo único las incluya sin depender del almacén.

- Radiografías spot: fase 9 (`campana-868ad941`, patrones v1), fase 10 sobre el precio medio
  (`campana-b587fb3d`, patrones v2) y fase 12 con horizontes de 1, 3 y 6 barras (`campana-0049f4c7`).
- Binarias: fase 10 (`binarias-13a1d38e`) y fase 11, la v3 sin las barras anómalas (`binarias-e43b2aba`).

Cada hipótesis lleva lo que dio en el descubrimiento y en la confirmación, si cubrió el coste y, si
llegó, el veredicto de su validación.

Uso: uv run python docs/catalogo/exportar_campanas.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ))

from cli.config import raiz_almacen  # noqa: E402

CAMPANAS = {
    "campana-868ad941ffe8acf7": ("9", "radiografía spot (patrones v1)"),
    "campana-b587fb3d1fea0fae": ("10", "radiografía spot sobre el precio medio (patrones v2)"),
    "campana-0049f4c71bebef57": ("12", "campaña spot v3 (horizontes de 1, 3 y 6 barras)"),
    "binarias-13a1d38e470ab2df": ("10", "campaña binaria"),
    "binarias-e43b2aba3a9152b9": ("11", "campaña binaria v3 (sin barras anómalas)"),
}


def main() -> int:
    res = Path(raiz_almacen()) / "resultados"
    filas = []
    for carpeta, (fase, nombre) in CAMPANAS.items():
        d = res / carpeta
        conf = json.loads((d / "confirmacion.json").read_text(encoding="utf-8"))["hipotesis"]
        valid = {}
        if (d / "validaciones").exists():
            for f in (d / "validaciones").glob("*.json"):
                valid[f.stem] = json.loads(f.read_text(encoding="utf-8"))
        binaria = carpeta.startswith("binarias")
        for h in conf:
            de = {k: (0 if v is None else v) for k, v in (h.get("descubrimiento") or {}).items()}
            co = {k: (0 if v is None else v) for k, v in (h.get("confirmacion") or {}).items()}
            v = valid.get(h["id"])
            if binaria:
                res_txt = (
                    f"descubrimiento: {100 * de.get('acierto', 0):.1f} % en {de.get('n')} contratos; "
                    f"confirmación: {100 * co.get('acierto', 0):.1f} % en {co.get('n')} (equilibrio 55,6 %)"
                )
                veredicto = (
                    "confirmada (luego cae con la ejecución real, fase 19)"
                    if h.get("confirmada")
                    else "no confirmada"
                )
            else:
                res_txt = (
                    f"descubrimiento: ventaja {1e4 * de.get('ventaja', 0):+.2f} pb en {de.get('n')} barras (q {de.get('q', 1):.3f}); "
                    f"confirmación: ventaja {1e4 * co.get('ventaja', 0):+.2f} pb, coste {1e4 * co.get('coste', 0):.2f} pb"
                )
                if v:
                    veredicto = f"validación: {v.get('veredicto')}"
                elif h.get("cubre_coste"):
                    veredicto = "confirmada y cubre el coste"
                elif h.get("confirmada"):
                    veredicto = "confirmada, no cubre el coste"
                else:
                    veredicto = "no confirmada"
            filas.append({
                "id": f"campana{fase}:{carpeta[:16]}:{h['id']}" + (f":h{h['horizonte']}" if h.get("horizonte") else ""),
                "coleccion": nombre, "fase": fase,
                "nombre": f"{h.get('seccion')}: {h.get('patron')}" + (f" (horizonte {h['horizonte']})" if h.get("horizonte") else ""),
                "origen": f"campaña propia ({carpeta})", "activo": h.get("simbolo"), "temporalidad": h.get("tf"),
                "lado": ("call" if h.get("direccion", 0) > 0 else "put") if binaria else ("largo" if h.get("direccion", 0) > 0 else "corto"),
                "tipo": f"binaria ({h.get('vencimiento')} barras)" if binaria else "spot (hipótesis de radiografía)",
                "montable": "sí", "estado": "medida", "resultado": res_txt, "veredicto": veredicto,
                "ruta": f"data_store/resultados/{carpeta}/confirmacion.json",
            })  # fmt: skip
    salida = RAIZ / "docs" / "catalogo" / "campanas-9-12.jsonl"
    with open(salida, "w", encoding="utf-8") as o:
        for f in filas:
            o.write(json.dumps(f, ensure_ascii=False) + "\n")
    print(len(filas), "hipótesis")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
