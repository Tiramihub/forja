"""Golden de los modelos congelados en MT5 (marca `mt5`; plan de la fase 3 §8): un script evalúa
cada modelo en una rejilla de entradas y lo compara con Python. Con `FORJA_ACTUALIZAR_GOLDEN=1`
guarda lo medido para la CI (`tests/golden/test_golden_modelos.py`)."""

import gzip
import os
import subprocess
from pathlib import Path

import pytest

from core.mql.modelos import Onnx, codigo_modelo, evaluar
from core.mql.terminal import carpeta_terminal, compilar, hay_terminal, mt5
from core.mql.tester import cuenta_del_terminal, seccion_cuenta, terminal_abierto
from tests.paridad import modelos_referencia as r

pytestmark = [
    pytest.mark.mt5,
    pytest.mark.skipif(not hay_terminal(), reason="no hay MT5 en este PC"),
]

DATOS = Path(__file__).resolve().parents[1] / "golden" / "datos"
TOLERANCIA = 1e-9
TOLERANCIA_FLOAT = 1e-5  # ONNX calcula en 32 bits


def _script() -> str:
    partes = [""]
    llamadas = []
    iniciar = []
    for nombre, m in r.todos().items():
        partes.append(codigo_modelo(m, f"m_{nombre}"))
        llamadas.append(f'   Escribir(f, "{nombre}", m_{nombre});')
        if isinstance(m, Onnx):
            iniciar.append(f'   if(!m_{nombre}_iniciar()) Print("Forja: ONNX no carga");')
    filas = ",\n".join("   {" + ", ".join(repr(v) for v in x) + "}" for x in r.rejilla())
    partes.append(
        f"""typedef double (*Funcion)(const double &x[]);
const double REJILLA[][{r.RASGOS}] =
  {{
{filas}
  }};

void Escribir(const int f, const string nombre, Funcion g)
  {{
   double x[{r.RASGOS}];
   for(int i = 0; i < ArrayRange(REJILLA, 0); i++)
     {{
      for(int k = 0; k < {r.RASGOS}; k++)
         x[k] = REJILLA[i][k];
      string valor = DoubleToString(g(x), 12);
      FileWriteString(f, nombre + "," + IntegerToString(i) + "," + valor + "\\n");
     }}
  }}

void OnStart()
  {{
{chr(10).join(iniciar)}
   int f = FileOpen("Forja\\\\modelos.csv", FILE_WRITE | FILE_TXT | FILE_ANSI | FILE_COMMON);
{chr(10).join(llamadas)}
   FileClose(f);
  }}
"""
    )
    return "\n".join(partes)


def _lanzar_script(destino: Path) -> Path:
    terminal = carpeta_terminal()
    carpeta = terminal / "MQL5" / "Scripts" / "Forja"
    carpeta.mkdir(parents=True, exist_ok=True)
    fuente = carpeta / "golden_modelos.mq5"
    fuente.write_text(_script(), encoding="utf-16")
    log = destino / "compilacion.log"
    subprocess.run(
        [str(mt5() / "MetaEditor64.exe"), f"/compile:{fuente}", f"/log:{log}"], check=False
    )
    registro = log.read_bytes().decode("utf-16", errors="ignore")
    assert " 0 error" in registro, registro[-2000:]
    salida = terminal.parent / "Common" / "Files" / "Forja" / "modelos.csv"
    salida.unlink(missing_ok=True)
    cuenta = cuenta_del_terminal(terminal)
    assert cuenta is not None
    ini = terminal / "forja_modelos.ini"
    ini.write_text(
        seccion_cuenta(cuenta)
        + "[StartUp]\nScript=Forja\\golden_modelos\nSymbol=EURUSD\nPeriod=H1\nShutdownTerminal=1\n",
        encoding="utf-16",
    )
    subprocess.run([str(mt5() / "terminal64.exe"), f"/config:{ini}"], check=False, timeout=300)
    assert salida.exists(), "el script no escribió los valores"
    return salida


def test_compila(tmp_path: Path) -> None:
    c = compilar(
        "void OnStart() {}\n" + _script().split("void OnStart()")[0] + "\n",
        "prueba-modelos",
        tmp_path,
    )
    assert "0 errors, 0 warnings" in c.registro


def test_mt5_evalua_como_python(tmp_path: Path) -> None:
    if terminal_abierto():
        pytest.skip("MT5 está abierto: el script lo arranca por línea de comandos")
    salida = _lanzar_script(tmp_path)
    filas = [x.split(",") for x in salida.read_text(encoding="ascii").splitlines() if x]
    rejilla = r.rejilla()
    modelos = r.todos()
    assert len(filas) == len(rejilla) * len(modelos)
    malas = []
    for nombre, i, valor in filas:
        x = rejilla[int(i)]
        m = modelos[nombre]
        if isinstance(m, Onnx):
            esperado, tol = r.referencia_onnx(x), TOLERANCIA_FLOAT
        else:
            esperado, tol = evaluar(m, x), TOLERANCIA
        if abs(float(valor) - esperado) > tol * max(1.0, abs(esperado)):
            malas.append(f"{nombre}{x}: MT5 {valor}, Python {esperado}")
    assert not malas, f"{len(malas)} diferencias; la primera: {malas[0]}"
    if os.environ.get("FORJA_ACTUALIZAR_GOLDEN") == "1":
        with gzip.GzipFile(DATOS / "modelos.csv.gz", "wb", mtime=0) as f:
            f.write(salida.read_bytes())
