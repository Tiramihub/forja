"""El interruptor del EA (plan de la fase 7, §5).

Desde fuera de MetaTrader no se puede poner una variable global del terminal, así que la orden de
parar es un fichero en la carpeta común de MT5, `Common\\Files\\Forja\\parar_<id>.txt`, que el EA
generado mira una vez por segundo (fuera del tester): mientras exista, cierra lo suyo, borra sus
pendientes y no abre nada. Al borrarlo, vuelve a operar. Es la misma carpeta del volcado del
watchdog. Forja no entra en la cuenta: solo escribe ese fichero.

El interruptor automático son las reglas del Guardian y del kill switch, que ya van dentro del EA
y del motor (ADR-0019, fase 6).
"""

import re
from datetime import UTC, datetime
from pathlib import Path

_ID = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")


def _fichero(comun: Path, ea_id: str) -> Path:
    if not _ID.match(ea_id):
        raise ValueError(f"id de EA no válido: {ea_id!r}")
    return comun / f"parar_{ea_id}.txt"


def parar_ea(comun: Path, ea_id: str, motivo: str = "manual") -> Path:
    comun.mkdir(parents=True, exist_ok=True)
    ruta = _fichero(comun, ea_id)
    ruta.write_text(f"{datetime.now(UTC).isoformat(timespec='seconds')} {motivo}\n",
                    encoding="ascii", errors="replace")  # fmt: skip
    return ruta


def reanudar_ea(comun: Path, ea_id: str) -> None:
    _fichero(comun, ea_id).unlink(missing_ok=True)


def ea_parado(comun: Path, ea_id: str) -> bool:
    return _fichero(comun, ea_id).exists()


def carpeta_comun() -> Path:
    """`Common\\Files\\Forja` del terminal del PC (la del volcado del watchdog)."""
    from core.mql.terminal import carpeta_terminal

    return carpeta_terminal().parent / "Common" / "Files" / "Forja"
