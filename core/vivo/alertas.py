"""Alertas (plan de la fase 7, §5; respuesta 2): en el panel siempre y, por fuera, una notificación
de Windows y, si Adrián lo configura, Telegram.

- **Panel:** cada alerta va a `vivo/alertas.jsonl` del almacén; la API la enseña.
- **Windows:** un globo en la bandeja con PowerShell (sin instalar nada). Si falla, la alerta sigue
  en el panel.
- **Telegram (opcional):** solo si existen las variables de entorno `FORJA_TELEGRAM_TOKEN` y
  `FORJA_TELEGRAM_CHAT`, que pone Adrián. Forja nunca pide, guarda ni enseña el token.

Una alerta nunca cambia nada en una cuenta.
"""

import json
import os
import subprocess
import sys
import urllib.parse
import urllib.request
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal

Nivel = Literal["info", "aviso", "alerta"]
MAX_LEIDAS = 500


@dataclass(frozen=True)
class Alerta:
    momento: str
    nivel: Nivel
    origen: str  # "papel:<id>", "vigilancia:<estrategia>", "deriva:<id>"
    texto: str


def _fichero(raiz: Path) -> Path:
    c = raiz / "vivo"
    c.mkdir(parents=True, exist_ok=True)
    return c / "alertas.jsonl"


def guardar(raiz: Path, nivel: Nivel, origen: str, texto: str) -> Alerta:
    a = Alerta(datetime.now(UTC).isoformat(timespec="seconds"), nivel, origen, texto)
    with _fichero(raiz).open("a", encoding="utf-8") as f:
        f.write(json.dumps(asdict(a), ensure_ascii=False) + "\n")
    return a


def leer(raiz: Path, maximo: int = MAX_LEIDAS) -> list[dict[str, Any]]:
    """Las últimas alertas, la más reciente primero."""
    ruta = _fichero(raiz)
    if not ruta.exists():
        return []
    filas = []
    for lin in ruta.read_text(encoding="utf-8").splitlines()[-maximo:]:
        try:
            filas.append(json.loads(lin))
        except json.JSONDecodeError:
            continue  # una línea a medio escribir
    return filas[::-1]


def _windows(titulo: str, texto: str) -> bool:
    if sys.platform != "win32":
        return False
    seguro = (texto.replace("'", "''"))[:240]
    t = titulo.replace("'", "''")
    guion = (
        "Add-Type -AssemblyName System.Windows.Forms;"
        "$n = New-Object System.Windows.Forms.NotifyIcon;"
        "$n.Icon = [System.Drawing.SystemIcons]::Information;"
        f"$n.BalloonTipTitle = '{t}'; $n.BalloonTipText = '{seguro}';"
        "$n.Visible = $true; $n.ShowBalloonTip(8000); Start-Sleep -Seconds 9; $n.Dispose()"
    )
    try:
        subprocess.Popen(
            ["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", guion],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )  # fmt: skip
    except OSError:
        return False
    return True


def _telegram(texto: str) -> bool:
    token, chat = os.environ.get("FORJA_TELEGRAM_TOKEN"), os.environ.get("FORJA_TELEGRAM_CHAT")
    if not token or not chat:
        return False
    datos = urllib.parse.urlencode({"chat_id": chat, "text": texto}).encode()
    try:
        urllib.request.urlopen(
            f"https://api.telegram.org/bot{token}/sendMessage", data=datos, timeout=10
        ).close()
    except Exception:
        return False
    return True


def avisar(raiz: Path, nivel: Nivel, origen: str, texto: str, *, fuera: bool = True) -> Alerta:
    """Al panel siempre; fuera (Windows y Telegram) las de nivel aviso o alerta."""
    a = guardar(raiz, nivel, origen, texto)
    if fuera and nivel != "info" and not os.environ.get("FORJA_SIN_NOTIFICACIONES"):
        _windows(f"Forja: {nivel}", f"{origen}: {texto}")
        _telegram(f"Forja ({nivel}) {origen}: {texto}")
    return a
