"""Los proveedores del Copilot (ADR-0049): Claude Code por defecto y Ollama solo de reserva.

Los dos reciben lo mismo (un prompt de sistema, el mensaje y el esquema JSON de la respuesta) y
devuelven lo mismo: los datos del esquema, más quién respondió. Ninguno usa clave de API: Claude
Code va con la sesión del usuario y Ollama corre en el PC.
"""

import json
import os
import shutil
import subprocess
import tempfile
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol

MODELO_CLAUDE = "claude-opus-5-5"
MODELO_LOCAL = "gemma4:12b-it-qat"
URL_OLLAMA = "http://127.0.0.1:11434"
# Variables que harían que Claude Code cobrase por la API en vez de usar la sesión del usuario.
VARIABLES_DE_PAGO = ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN")


class NoDisponible(Exception):
    """El proveedor no puede responder ahora (no está, sin sesión, sin red, sin cupo, se cayó)."""


@dataclass
class Respuesta:
    datos: dict[str, Any]
    proveedor: str  # "claude_code" u "ollama"
    modelo: str
    segundos: float
    coste_referencia_usd: float | None = None  # el de lista que informa Claude Code; no se cobra
    avisos: list[str] = field(default_factory=list)


class Proveedor(Protocol):
    nombre: str

    def pedir(
        self, sistema: str, mensaje: str, esquema: dict[str, Any], *, web: bool = False
    ) -> Respuesta: ...


Lanzador = Callable[..., subprocess.CompletedProcess[str]]


@dataclass
class ClaudeCode:
    """`claude -p` sin herramientas (con `web`, solo WebSearch y WebFetch), sin sesión guardada,
    sin MCP y en una carpeta vacía, para que no cargue el CLAUDE.md del proyecto."""

    modelo: str = MODELO_CLAUDE
    ejecutable: str | None = None
    carpeta: Path | None = None
    tiempo_max: float = 300.0
    # Buscar y leer fuentes tarda más: hasta 3 min en las pruebas (revisión del cierre de la 6b).
    tiempo_max_web: float = 900.0
    lanzar: Lanzador = subprocess.run
    nombre: str = "claude_code"

    def comando(self, ruta_sistema: Path, esquema: dict[str, Any], web: bool) -> list[str]:
        exe = self.ejecutable or shutil.which("claude")
        if exe is None:
            raise NoDisponible("Claude Code no está instalado")
        return [
            exe,
            "-p",
            "--output-format",
            "json",
            "--model",
            self.modelo,
            "--tools",
            "WebSearch,WebFetch" if web else "",
            # En -p no hay a quién pedir permiso: sin esto, la búsqueda se denegaría.
            "--allowedTools",
            "WebSearch,WebFetch" if web else "",
            "--no-session-persistence",
            "--strict-mcp-config",
            # Sin ajustes ni CLAUDE.md del usuario o del proyecto: ni su contexto personal viaja
            # en cada llamada ni cambia cómo responde (sin esto, saludaba con el canario).
            "--setting-sources",
            "",
            "--system-prompt-file",
            str(ruta_sistema),
            "--json-schema",
            json.dumps(esquema, ensure_ascii=False, separators=(",", ":")),
        ]

    @staticmethod
    def entorno() -> dict[str, str]:
        """El del proceso sin las variables de pago: así nunca gasta dinero de la API."""
        return {k: v for k, v in os.environ.items() if k not in VARIABLES_DE_PAGO}

    def pedir(
        self, sistema: str, mensaje: str, esquema: dict[str, Any], *, web: bool = False
    ) -> Respuesta:
        inicio = time.monotonic()
        with tempfile.TemporaryDirectory(dir=self.carpeta, prefix="copiloto-") as tmp:
            ruta = Path(tmp) / "sistema.txt"
            ruta.write_text(sistema, encoding="utf-8")
            cmd = self.comando(ruta, esquema, web)
            limite = self.tiempo_max_web if web else self.tiempo_max
            try:
                p = self.lanzar(
                    cmd,
                    input=mensaje,
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    cwd=tmp,
                    env=self.entorno(),
                    timeout=limite,
                )
            except FileNotFoundError as e:
                raise NoDisponible("Claude Code no está instalado") from e
            except subprocess.TimeoutExpired as e:
                raise NoDisponible(f"Claude Code tardó más de {limite:.0f} s") from e
        return self._leer(p, time.monotonic() - inicio)

    def _leer(self, p: subprocess.CompletedProcess[str], segundos: float) -> Respuesta:
        try:
            d = json.loads(p.stdout)
        except json.JSONDecodeError as e:
            detalle = (p.stderr or p.stdout or "").strip().splitlines()
            raise NoDisponible(
                f"Claude Code no respondió ({detalle[-1] if detalle else f'código {p.returncode}'})"
            ) from e
        if d.get("is_error") or d.get("subtype") != "success":
            raise NoDisponible(f"Claude Code: {d.get('result') or d.get('subtype') or 'error'}")
        datos = d.get("structured_output")
        if not isinstance(datos, dict):
            raise NoDisponible("Claude Code no devolvió la respuesta con el esquema pedido")
        coste = d.get("total_cost_usd")
        return Respuesta(
            datos,
            self.nombre,
            self.modelo,
            segundos,
            float(coste) if isinstance(coste, int | float) else None,
        )


Enviar = Callable[[str, dict[str, Any] | None, float], dict[str, Any]]


def _http(url: str, cuerpo: dict[str, Any] | None, tiempo: float) -> dict[str, Any]:
    datos = json.dumps(cuerpo).encode("utf-8") if cuerpo is not None else None
    req = urllib.request.Request(url, data=datos, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=tiempo) as r:
        out: dict[str, Any] = json.loads(r.read().decode("utf-8"))
        return out


@dataclass
class Ollama:
    """El modelo local, con la salida estructurada de Ollama (`format` con el esquema)."""

    modelo: str = MODELO_LOCAL
    url: str = URL_OLLAMA
    tiempo_max: float = 600.0
    # Con 4.096 el modelo ya ocupa 8,5 GB (un 28 % va a la CPU): más contexto lo hace más lento.
    # Al modelo local le llega el catálogo resumido a los nodos que hacen falta, no entero.
    contexto: int = 16_384
    enviar: Enviar = _http
    nombre: str = "ollama"

    def pedir(
        self, sistema: str, mensaje: str, esquema: dict[str, Any], *, web: bool = False
    ) -> Respuesta:
        inicio = time.monotonic()
        cuerpo = {
            "model": self.modelo,
            "messages": [
                {"role": "system", "content": sistema},
                {"role": "user", "content": mensaje},
            ],
            "format": esquema,
            "stream": False,
            # Sin razonamiento: con él, Gemma 4 12B tardaba 7 veces más y fallaba una suma.
            "think": False,
            "options": {"temperature": 0, "num_ctx": self.contexto},
        }
        try:
            d = self.enviar(f"{self.url}/api/chat", cuerpo, self.tiempo_max)
        except (urllib.error.URLError, OSError, TimeoutError) as e:
            raise NoDisponible(f"Ollama no responde en {self.url}") from e
        if "error" in d:
            raise NoDisponible(f"Ollama: {d['error']}")
        try:
            datos = json.loads(d["message"]["content"])
        except (KeyError, TypeError, json.JSONDecodeError) as e:
            raise NoDisponible("Ollama no devolvió JSON con el esquema pedido") from e
        avisos = []
        if web:
            avisos.append(
                "El modelo local no busca en la web: la idea sale de lo que sabe, sin fuentes."
            )
        return Respuesta(datos, self.nombre, self.modelo, time.monotonic() - inicio, None, avisos)


@dataclass
class ConReserva:
    """El principal (Claude Code); si no puede, la reserva (Ollama), avisando."""

    principal: Proveedor
    reserva: Proveedor | None
    nombre: str = "con_reserva"

    def pedir(
        self,
        sistema: str,
        mensaje: str,
        esquema: dict[str, Any],
        *,
        web: bool = False,
        sistema_reserva: str | None = None,
    ) -> Respuesta:
        """`sistema_reserva`: el prompt para el modelo local (con el catálogo resumido)."""
        try:
            return self.principal.pedir(sistema, mensaje, esquema, web=web)
        except NoDisponible as e:
            if self.reserva is None:
                raise
            motivo = str(e)
        try:
            r = self.reserva.pedir(sistema_reserva or sistema, mensaje, esquema, web=web)
        except NoDisponible as e:
            raise NoDisponible(f"{motivo}; y el modelo local tampoco: {e}") from e
        r.avisos.insert(0, f"{motivo}: responde el modelo local ({r.modelo}), bastante más flojo.")
        return r


def por_defecto(
    *, modelo: str = MODELO_CLAUDE, modelo_local: str = MODELO_LOCAL, carpeta: Path | None = None
) -> ConReserva:
    return ConReserva(ClaudeCode(modelo=modelo, carpeta=carpeta), Ollama(modelo=modelo_local))
