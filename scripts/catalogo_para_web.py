"""Escribe el catálogo y la compatibilidad de puertos que usan las pruebas de la web.

Las pruebas de Vitest no arrancan la API: leen esta copia. `tests/unit/test_api.py` comprueba
que sigue igual que lo que sirve la API, así que no puede quedarse vieja.

    uv run python scripts/catalogo_para_web.py
"""

import json
from pathlib import Path

from fastapi.testclient import TestClient

from api.app import crear_app

DESTINO = Path(__file__).resolve().parents[1] / "web" / "src" / "lienzo" / "pruebas"


def datos(c: TestClient) -> dict[str, object]:
    return {"catalogo": c.get("/api/catalogo").json(), "puertos": c.get("/api/puertos").json()}


def texto(d: dict[str, object]) -> str:
    return json.dumps(d, ensure_ascii=False, indent=1, sort_keys=True) + "\n"


if __name__ == "__main__":
    import tempfile

    with tempfile.TemporaryDirectory() as tmp, TestClient(crear_app(Path(tmp), web=None)) as c:
        (DESTINO / "catalogo.json").write_text(texto(datos(c)), encoding="utf-8")
    print(f"escrito {DESTINO / 'catalogo.json'}")
