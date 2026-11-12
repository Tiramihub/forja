"""El Strategy Tester y el terminal de MT5 por línea de comandos (§11).

Es el mismo circuito que la exportación de la fase 1: un `.ini` que arranca el terminal, hace
el trabajo y lo cierra, y el resultado en `Common\\Files\\Forja\\`. Si el terminal no deja
resultado, se lee su registro para decir por qué.
"""

import re
import subprocess
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from typing import Literal

from core.mql.terminal import (
    ErrorCompilacionMql,
    carpeta_terminal,
    compilar,
    mt5,
)

MODELOS = {"1m_ohlc": 1, "ticks_reales": 4}
TIEMPO_MAXIMO_S = 1800
_NETO = re.compile(
    r"(?:Total Net Profit|Beneficio Neto Total)\s*:\s*</td>\s*<td[^>]*>\s*(?:<b>)?\s*(-?[\d\s.,]+)",
    re.IGNORECASE,
)
_CUENTA = re.compile(
    r"authorization on (?P<servidor>\S+) failed \((?P<causa>[^)]*)\)"
    r"|(?P<entro>authorized on \S+)"
    r"|(?P<sin_cuenta>account is not specified)",
    re.IGNORECASE,
)


class ErrorTerminal(RuntimeError):
    pass


@dataclass(frozen=True)
class ConfigTester:
    simbolo: str
    periodo: str
    desde: date
    hasta: date
    deposito: float = 10_000.0
    apalancamiento: int = 100
    modelo: Literal["1m_ohlc", "ticks_reales"] = "1m_ohlc"
    divisa: str = "USD"
    diagnostico: bool = False  # el EA vuelca también el valor de cada nodo en cada barra


@dataclass(frozen=True)
class SalidaTester:
    volcado: str  # el CSV del EA
    neto_informe: float | None  # None si el informe no se pudo leer
    diagnostico: str | None = None  # el valor de cada nodo en cada barra, si se pidió


def cuenta_del_terminal(terminal: Path) -> tuple[str, str] | None:
    """La cuenta (número y servidor) con la que quedó el terminal, de su `common.ini`."""
    ini = terminal / "config" / "common.ini"
    if not ini.exists():
        return None
    seccion = ""
    datos: dict[str, str] = {}
    for linea in ini.read_bytes().decode("utf-16", errors="ignore").splitlines():
        if linea.startswith("["):
            seccion = linea.strip()
        elif seccion == "[Common]" and "=" in linea:
            clave, valor = linea.split("=", 1)
            datos[clave.strip()] = valor.strip()
    if not datos.get("Login") or not datos.get("Server"):
        return None
    return datos["Login"], datos["Server"]


def seccion_cuenta(cuenta: tuple[str, str]) -> str:
    """Un `.ini` de arranque debe decir la cuenta: sin ella, el terminal prueba otra o ninguna, y
    el tester no arranca. La contraseña nunca va aquí: sale de la base de cuentas del terminal."""
    return f"[Common]\nLogin={cuenta[0]}\n\n"


def _cuenta_o_error(terminal: Path) -> tuple[str, str]:
    cuenta = cuenta_del_terminal(terminal)
    if cuenta is None:
        raise ErrorTerminal(
            "el terminal no tiene cuenta: entra en una demo en MT5 (Archivo > Abrir una cuenta), "
            "ciérralo y vuelve a lanzar esto."
        )
    return cuenta


def ini_tester(
    experto: str, c: ConfigTester, informe: str, set_fichero: str, cuenta: tuple[str, str]
) -> str:
    """`experto` e `informe` van relativos a `MQL5\\Experts` y a la carpeta del terminal."""
    return seccion_cuenta(cuenta) + "\n".join(
        [
            "[Tester]",
            f"Expert={experto}",
            f"Symbol={c.simbolo}",
            f"Period={c.periodo}",
            f"Model={MODELOS[c.modelo]}",
            "ExecutionMode=0",
            "Optimization=0",
            "ForwardMode=0",
            "Visual=0",
            f"FromDate={c.desde:%Y.%m.%d}",
            f"ToDate={c.hasta + timedelta(days=1):%Y.%m.%d}",  # el tester acaba al empezar ese día
            f"Deposit={c.deposito:.0f}",
            f"Currency={c.divisa}",
            f"Leverage={c.apalancamiento}",
            f"ExpertParameters={set_fichero}",
            f"Report={informe}",
            "ReplaceReport=1",
            "ShutdownTerminal=1",
            "",
        ]
    )


def set_tester(parametros: dict[str, str]) -> str:
    return "".join(f"{k}={v}\n" for k, v in parametros.items())


def beneficio_del_informe(html: str) -> float | None:
    """El beneficio neto del informe del tester, solo para cruzarlo con el volcado. El
    informe depende del idioma del terminal: si no se reconoce, no hay cruce."""
    m = _NETO.search(html)
    if m is None:
        return None
    texto = re.sub(r"\s", "", m.group(1)).replace(",", ".")
    try:
        return float(texto)
    except ValueError:
        return None


def motivo_del_terminal(registro: str) -> str | None:
    """Por qué el terminal no pudo trabajar, si su registro lo dice. Cuenta lo último que pasó
    con la cuenta: el registro es de todo el día, y un fallo anterior ya puede estar resuelto."""
    eventos = list(_CUENTA.finditer(registro))
    if not eventos or eventos[-1]["entro"]:
        return None
    m = eventos[-1]
    if m["sin_cuenta"]:
        return (
            "el terminal arranca sin cuenta: entra en ella en MT5, marcando Guardar contraseña, "
            "porque el tester arranca sin ventana y no puede pedirla. Luego ciérralo y vuelve a "
            "lanzar esto."
        )
    return (
        f"el terminal no entra en la cuenta de {m['servidor']} ({m['causa']}). Las cuentas demo "
        "caducan: abre una nueva en MT5 (Archivo > Abrir una cuenta) y vuelve a lanzar esto."
    )


def _registro_de_hoy(terminal: Path) -> str:
    """El último registro del terminal: los suyos se llaman por la fecha, y al lado hay otros
    (metaeditor.log) que no interesan."""
    registros = sorted(f for f in (terminal / "Logs").glob("*.log") if f.stem.isdigit())
    if not registros:
        return ""
    return registros[-1].read_bytes().decode("utf-16", errors="ignore")


def terminal_abierto() -> bool:
    salida = subprocess.run(
        ["tasklist", "/FI", "IMAGENAME eq terminal64.exe"],
        capture_output=True,
        text=True,
        check=False,
    ).stdout
    return "terminal64.exe" in salida


def _lanzar(terminal: Path, ini: Path) -> None:
    """El terminal lee su configuración al arrancar: abierto, no haría caso del `.ini`."""
    if terminal_abierto():
        raise ErrorTerminal("MT5 está abierto: ciérralo, el tester lo arranca por comandos")
    try:
        subprocess.run(
            [str(mt5() / "terminal64.exe"), f"/config:{ini}"], check=False, timeout=TIEMPO_MAXIMO_S
        )
    except subprocess.TimeoutExpired as e:
        raise ErrorTerminal(
            f"MT5 no ha terminado en {TIEMPO_MAXIMO_S} s: mira el terminal y ciérralo a mano"
        ) from e


def _no_escribio(terminal: Path, que: str) -> ErrorTerminal:
    motivo = motivo_del_terminal(_registro_de_hoy(terminal))
    return ErrorTerminal(motivo or f"MT5 no escribió {que}: mira la pestaña Diario del terminal")


def ejecutar(
    texto_mq5: str, id_ea: str, c: ConfigTester, destino: Path, *, ajeno: bool = False
) -> SalidaTester:
    """Compila el EA, lo pasa por el tester con el volcado encendido y devuelve lo que dejó.
    `ajeno`: un EA que no es de Forja (no tiene volcado): solo cuenta el informe del tester."""
    try:
        compilar(texto_mq5, id_ea, destino, ajeno=ajeno)
    except ErrorCompilacionMql as e:
        raise ErrorTerminal(f"el EA no compila: {e}") from e
    terminal = carpeta_terminal()
    comun = terminal.parent / "Common" / "Files" / "Forja"
    comun.mkdir(parents=True, exist_ok=True)
    volcado = comun / f"volcado_{id_ea}.csv"
    volcado.unlink(missing_ok=True)
    diag = comun / f"diag_{id_ea}.csv"
    diag.unlink(missing_ok=True)

    perfiles = terminal / "MQL5" / "Profiles" / "Tester"
    perfiles.mkdir(parents=True, exist_ok=True)
    set_nombre = f"forja_{id_ea}.set"
    (perfiles / set_nombre).write_text(
        set_tester(
            {"ForjaVolcado": "true", "ForjaDiagnostico": "true" if c.diagnostico else "false"}
        ),
        encoding="utf-16",
        newline="\n",
    )
    informe_rel = f"Forja\\informe_{id_ea}"
    (terminal / "Forja").mkdir(exist_ok=True)
    informe = terminal / "Forja" / f"informe_{id_ea}.htm"
    informe.unlink(missing_ok=True)
    ini = terminal / f"forja_tester_{id_ea}.ini"
    ini.write_text(
        ini_tester(f"Forja\\{id_ea}", c, informe_rel, set_nombre, _cuenta_o_error(terminal)),
        encoding="utf-16",
        newline="\n",
    )
    _lanzar(terminal, ini)
    if not volcado.exists() and not ajeno:
        raise _no_escribio(terminal, "el volcado de operaciones")
    neto = None
    if informe.exists():
        neto = beneficio_del_informe(informe.read_bytes().decode("utf-16", errors="ignore"))
    return SalidaTester(
        volcado.read_text(encoding="ascii") if volcado.exists() else "",
        neto,
        diag.read_text(encoding="ascii") if c.diagnostico and diag.exists() else None,
    )


def exportar_calendario(dias: int = 7300, simbolo: str = "EURUSD") -> Path:
    """Vuelca el calendario económico de MT5 con `exportar_calendario.mq5` (plan de la fase 8,
    §1) y devuelve el CSV. El terminal tiene que conectar: el calendario solo existe en línea."""
    terminal = carpeta_terminal()
    destino = terminal / "MQL5" / "Scripts" / "Forja"
    destino.mkdir(parents=True, exist_ok=True)
    raiz = Path(__file__).resolve().parents[2] / "mql" / "export_scripts"
    fuente = raiz / "exportar_calendario.mq5"
    texto = (
        fuente.read_text(encoding="utf-8")
        .replace("input int InpDias = 7300;", f"input int InpDias = {int(dias)};")
        .replace("#property script_show_inputs\n", "")
    )
    mq5 = destino / fuente.name
    mq5.write_text(texto, encoding="utf-16")
    log = destino / "compilacion_calendario.log"
    log.unlink(missing_ok=True)
    editor = str(mt5() / "MetaEditor64.exe")
    subprocess.run([editor, f"/compile:{mq5}", f"/log:{log}"], check=False, timeout=300)
    if not log.exists() or " 0 error" not in log.read_bytes().decode("utf-16", errors="ignore"):
        raise ErrorTerminal("no compila el script del calendario")
    ini = terminal / "forja_calendario.ini"
    ini.write_text(
        seccion_cuenta(_cuenta_o_error(terminal))
        + f"[StartUp]\nScript=Forja\\exportar_calendario\nSymbol={simbolo}\nPeriod=H1\n"
        + "ShutdownTerminal=1\n",
        encoding="utf-16",
    )
    salida = terminal.parent / "Common" / "Files" / "Forja" / "calendario.csv"
    # El CSV de ahora lo leen los EAs y el tester: se aparta y, si el terminal falla, vuelve.
    anterior = salida.with_suffix(".csv.anterior")
    if salida.exists():
        salida.replace(anterior)
    _lanzar(terminal, ini)
    if not salida.exists():
        if anterior.exists():
            anterior.replace(salida)
        raise _no_escribio(terminal, "el calendario")
    anterior.unlink(missing_ok=True)
    return salida


def exportar_barras(simbolo: str, tf: str, barras: int) -> Path:
    """Vuelca las barras del bróker con `exportar_datos.mq5`, y devuelve el CSV."""
    terminal = carpeta_terminal()
    destino = terminal / "MQL5" / "Scripts" / "Forja"
    destino.mkdir(parents=True, exist_ok=True)
    fuente = Path(__file__).resolve().parents[2] / "mql" / "export_scripts" / "exportar_datos.mq5"
    # Sin el diálogo de parámetros: con el terminal a la vista se quedaría esperando respuesta.
    texto = (
        fuente.read_text(encoding="utf-8")
        .replace("input int  InpBarras = 100000;", f"input int  InpBarras = {barras};")
        .replace("#property script_show_inputs\n", "")
    )
    mq5 = destino / fuente.name
    mq5.write_text(texto, encoding="utf-16")
    log = destino / "compilacion_datos.log"
    log.unlink(missing_ok=True)  # uno viejo diría «0 errores» aunque hoy no se compile
    editor = str(mt5() / "MetaEditor64.exe")
    subprocess.run([editor, f"/compile:{mq5}", f"/log:{log}"], check=False, timeout=300)
    if not log.exists() or " 0 error" not in log.read_bytes().decode("utf-16", errors="ignore"):
        raise ErrorTerminal("no compila el script de exportación")
    ini = terminal / "forja_datos.ini"
    ini.write_text(
        seccion_cuenta(_cuenta_o_error(terminal))
        + f"[StartUp]\nScript=Forja\\exportar_datos\nSymbol={simbolo}\nPeriod={tf}\n"
        + "ShutdownTerminal=1\n",
        encoding="utf-16",
    )
    salida = terminal.parent / "Common" / "Files" / "Forja" / f"{simbolo}_{tf}.csv"
    salida.unlink(missing_ok=True)
    _lanzar(terminal, ini)
    if not salida.exists():
        raise _no_escribio(terminal, "las barras")
    return salida
