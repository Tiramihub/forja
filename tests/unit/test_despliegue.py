"""El despliegue (plan de la fase 7, §6). Aquí no hay Docker: se comprueba que el Dockerfile y el
docker-compose.yml apuntan a lo que existe y que la API nunca queda abierta a la red. La prueba de
la imagen de verdad («arranca y responde /api/estado») lleva la marca `docker`."""

import re
import shutil
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]


def test_el_dockerfile_copia_lo_que_existe() -> None:
    texto = (RAIZ / "Dockerfile").read_text(encoding="utf-8")
    for origen in re.findall(r"^COPY (?!--from)(\S+)", texto, flags=re.M):
        assert (RAIZ / origen).exists(), origen
    # Los paquetes del wheel van todos a la imagen, y las plantillas MQL con ellos.
    for paquete in ("core", "api", "cli", "workers", "copiloto", "mql"):
        assert f"COPY {paquete} ./{paquete}" in texto


def test_compose_solo_publica_en_local_y_usa_redis() -> None:
    texto = (RAIZ / "docker-compose.yml").read_text(encoding="utf-8")
    puertos = re.findall(r'-\s*"([^"]+:\d+:\d+)"', texto)
    assert puertos and all(p.startswith("127.0.0.1:") for p in puertos)
    assert texto.count("FORJA_REDIS_URL: redis://redis:6379/0") == 2
    assert '"forja", "worker"' in texto


def test_forja_web_acepta_host() -> None:
    from cli.main import construir_parser

    args = construir_parser().parse_args(["web", "--host", "0.0.0.0"])
    assert args.host == "0.0.0.0"
    assert construir_parser().parse_args(["web"]).host == "127.0.0.1"


@pytest.mark.docker
@pytest.mark.skipif(shutil.which("docker") is None, reason="no hay Docker en este equipo")
def test_la_imagen_arranca_y_responde() -> None:  # pragma: no cover - solo con Docker
    subprocess.run(["docker", "compose", "up", "-d", "--build"], cwd=RAIZ, check=True)
    try:
        import time
        import urllib.request

        for _ in range(60):
            try:
                with urllib.request.urlopen("http://127.0.0.1:8765/api/estado", timeout=2) as r:
                    assert b"forja" in r.read()
                    return
            except OSError:
                time.sleep(2)
        raise AssertionError("la API del contenedor no respondió")
    finally:
        subprocess.run(["docker", "compose", "down"], cwd=RAIZ, check=False)
