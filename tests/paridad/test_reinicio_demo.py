"""Reiniciar un EA con posiciones abiertas, de verdad, en una cuenta demo (plan de la fase 3).

El Strategy Tester no reinicia nada, así que esto va con el terminal operando en vivo. Abre
operaciones, por eso no corre con `-m mt5` a secas: pide `FORJA_PRUEBA_DEMO=1` y mercado abierto.

El EA de la prueba solo arranca en una cuenta demo (`ACCOUNT_TRADE_MODE_DEMO`) y escribe, en cada
barra, lo que hay en el servidor y lo que recuerda. Se comprueba, tras un cierre forzado y tras uno
normal, que no se pierde nada, que no abre de más y que sigue gestionando lo anterior.

Al acabar deja la demo como estaba: cierra lo abierto por la prueba, y restaura la configuración
y el perfil del terminal.
"""

import os
import shutil
import subprocess
import time
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest

from core.graph.hash import hash_logica
from core.graph.migrar import cargar
from core.mql.generador import generar
from core.mql.terminal import carpeta_terminal, compilar, hay_terminal, mt5
from core.mql.tester import cuenta_del_terminal, seccion_cuenta, terminal_abierto

pytestmark = [
    pytest.mark.mt5,
    pytest.mark.skipif(not hay_terminal(), reason="no hay MT5 en este PC"),
    pytest.mark.skipif(
        os.environ.get("FORJA_PRUEBA_DEMO") != "1",
        reason="abre operaciones en la demo: se pide con FORJA_PRUEBA_DEMO=1",
    ),
]

ID_EA = "prueba-reinicio-demo"
PERFIL = "ForjaPrueba"
BARRAS_TIEMPO = 3
ESPERA_ESTADO_S = 240
ESPERA_SALIDA_S = 420


def _v(x: Any) -> dict[str, Any]:
    return {"valor": x}


def _grafo() -> Any:
    """En M1, para no esperar: una posición que se renueva cada 3 barras y un OCO lejano."""
    return cargar(
        {
            "schema_version": "1.1",
            "id": ID_EA,
            "nombre": "Prueba de reinicio en demo",
            "simbolo_por_defecto": "EURUSD",
            "timeframe": "M1",
            "nodos": [
                {"id": "siempre", "tipo": "filtro.horario"},
                {"id": "techo", "tipo": "nivel.maximo_n", "params": {"barras": _v(240)}},
                {"id": "suelo", "tipo": "nivel.minimo_n", "params": {"barras": _v(240)}},
                {
                    "id": "entra",
                    "tipo": "orden.mercado",
                    "entradas": {"senal": "siempre"},
                    "params": {"direccion": _v("largo")},
                },
                {
                    "id": "riesgo_entra",
                    "tipo": "riesgo.lote_fijo",
                    "entradas": {"orden": "entra"},
                    "params": {"lotes": _v(0.01)},
                },
                {
                    "id": "stop_entra",
                    "tipo": "salida.stop_fijo",
                    "entradas": {"orden": "entra"},
                    "params": {"distancia": _v(1000), "unidad": _v("puntos")},
                },
                {
                    "id": "tiempo_entra",
                    "tipo": "salida.tiempo",
                    "entradas": {"orden": "entra"},
                    "params": {"modo": _v("barras"), "barras": _v(BARRAS_TIEMPO)},
                },
                {
                    "id": "ruptura",
                    "tipo": "orden.stop",
                    "entradas": {
                        "senal": "siempre",
                        "nivel_largo": "techo",
                        "nivel_corto": "suelo",
                    },
                    "params": {"direccion": _v("ambos"), "cancelar": _v("nunca")},
                },
                {
                    "id": "riesgo_ruptura",
                    "tipo": "riesgo.lote_fijo",
                    "entradas": {"orden": "ruptura"},
                    "params": {"lotes": _v(0.01)},
                },
                {
                    "id": "stop_ruptura",
                    "tipo": "salida.stop_fijo",
                    "entradas": {"orden": "ruptura"},
                    "params": {"distancia": _v(1000), "unidad": _v("puntos")},
                },
            ],
        }
    )


@dataclass(frozen=True)
class Estado:
    evento: str
    tiempo: int
    posiciones: dict[int, int]  # ticket -> orden del grafo
    pendientes: dict[int, int]
    recuerda: dict[int, tuple[bool, int, int, int]]  # ticket -> abierta, orden, par, barra
    barra: int


def _tickets(texto: str) -> dict[int, int]:
    return {int(t): int(o) for t, o in (x.split("=") for x in texto.split(",") if x)}


def leer_traza(ruta: Path) -> list[Estado]:
    if not ruta.exists():
        return []
    estados = []
    for linea in ruta.read_text(encoding="ascii").splitlines():
        campos = linea.split("|")
        if len(campos) != 6:
            continue  # una línea a medio escribir
        recuerda = {}
        for x in campos[4].split(","):
            if x:
                t, a, o, p, b = x.split("=")
                recuerda[int(t)] = (a == "1", int(o), int(p), int(b))
        estados.append(
            Estado(
                campos[0],
                int(campos[1]),
                _tickets(campos[2]),
                _tickets(campos[3]),
                recuerda,
                int(campos[5]),
            )
        )
    return estados


def test_leer_traza(tmp_path: Path) -> None:
    ruta = tmp_path / "traza.txt"
    ruta.write_text("barra|5|10=0,|20=1,21=1,|10=1=0=0=-2,20=0=1=21=0,|7\nmedia|", encoding="ascii")
    e = leer_traza(ruta)
    assert len(e) == 1 and e[0].posiciones == {10: 0} and e[0].pendientes == {20: 1, 21: 1}
    assert e[0].recuerda[10] == (True, 0, 0, -2) and e[0].recuerda[20] == (False, 1, 21, 0)
    assert e[0].barra == 7


def _esperar(condicion: Callable[[], Any], segundos: float, que: str) -> Any:
    limite = time.monotonic() + segundos
    while time.monotonic() < limite:
        valor = condicion()
        if valor:
            return valor
        time.sleep(2)
    raise AssertionError(f"no llegó en {segundos:.0f} s: {que}")


def _script_de_limpieza(magico: int) -> str:
    return f"""#include <Trade/Trade.mqh>
void OnStart()
  {{
   if((ENUM_ACCOUNT_TRADE_MODE)AccountInfoInteger(ACCOUNT_TRADE_MODE) != ACCOUNT_TRADE_MODE_DEMO)
      return;
   for(int espera = 0; espera < 60 && !TerminalInfoInteger(TERMINAL_CONNECTED); espera++)
      Sleep(500);
   CTrade comercio;
   for(int p = PositionsTotal() - 1; p >= 0; p--)
     {{
      ulong t = PositionGetTicket(p);
      long m = PositionGetInteger(POSITION_MAGIC);
      if(t != 0 && m >= {magico} && m < {magico + 2})
         comercio.PositionClose(t);
     }}
   for(int o = OrdersTotal() - 1; o >= 0; o--)
     {{
      ulong t = OrderGetTicket(o);
      long m = OrderGetInteger(ORDER_MAGIC);
      if(t != 0 && m >= {magico} && m < {magico + 2})
         comercio.OrderDelete(t);
     }}
   int quedan = 0;
   for(int p = PositionsTotal() - 1; p >= 0; p--)
     {{
      ulong t = PositionGetTicket(p);
      long m = PositionGetInteger(POSITION_MAGIC);
      if(t != 0 && m >= {magico} && m < {magico + 2})
         quedan++;
     }}
   for(int o = OrdersTotal() - 1; o >= 0; o--)
     {{
      ulong t = OrderGetTicket(o);
      long m = OrderGetInteger(ORDER_MAGIC);
      if(t != 0 && m >= {magico} && m < {magico + 2})
         quedan++;
     }}
   int f = FileOpen("Forja\\\\limpieza_demo.txt", FILE_WRITE | FILE_TXT | FILE_ANSI | FILE_COMMON);
   FileWriteString(f, IntegerToString(quedan) + "\\n");
   FileClose(f);
  }}
"""


class Terminal:
    """El terminal de verdad, con el EA de la prueba puesto en un perfil aparte."""

    def __init__(self, destino: Path) -> None:
        self.base = carpeta_terminal()
        self.comun = self.base.parent / "Common" / "Files" / "Forja"
        self.traza = self.comun / f"traza_{ID_EA}.txt"
        self.perfiles = self.base / "MQL5" / "Profiles" / "Charts"
        self.copia = destino / "copia"
        cuenta = cuenta_del_terminal(self.base)
        assert cuenta is not None, "el terminal no tiene cuenta"
        self.cuenta = cuenta
        self.ini = self.base / "forja_reinicio.ini"
        self.ini.write_text(
            seccion_cuenta(cuenta)
            + f"[Charts]\nProfileLast={PERFIL}\n\n"
            + "[Experts]\nAllowLiveTrading=1\nEnabled=1\n\n"
            + f"[StartUp]\nExpert=Forja\\{ID_EA}\nSymbol=EURUSD\nPeriod=M1\n",
            encoding="utf-16",
        )

    def guardar(self) -> None:
        shutil.copy2(self.base / "config" / "common.ini", self._copia("common.ini"))
        shutil.copytree(self.perfiles / "Default", self.copia / "Default")
        self.preparar_perfil()

    def _copia(self, nombre: str) -> Path:
        self.copia.mkdir(parents=True, exist_ok=True)
        return self.copia / nombre

    def preparar_perfil(self) -> None:
        """Un perfil limpio: si no, al arrancar quedarían dos EA, el guardado y el del `.ini`."""
        shutil.rmtree(self.perfiles / PERFIL, ignore_errors=True)
        shutil.copytree(self.copia / "Default", self.perfiles / PERFIL)

    def restaurar(self) -> None:
        shutil.rmtree(self.perfiles / PERFIL, ignore_errors=True)
        shutil.rmtree(self.perfiles / "Default", ignore_errors=True)
        shutil.copytree(self.copia / "Default", self.perfiles / "Default")
        shutil.copy2(self.copia / "common.ini", self.base / "config" / "common.ini")

    def lanzar(self, ini: Path | None = None) -> None:
        assert not terminal_abierto()
        subprocess.Popen([str(mt5() / "terminal64.exe"), f"/config:{ini or self.ini}"])

    def forzar_cierre(self) -> None:
        subprocess.run(
            ["taskkill", "/F", "/IM", "terminal64.exe"], check=False, capture_output=True
        )
        _esperar(lambda: not terminal_abierto(), 30, "que muera el terminal")

    def cerrar(self) -> None:
        subprocess.run(["taskkill", "/IM", "terminal64.exe"], check=False, capture_output=True)
        _esperar(lambda: not terminal_abierto(), 60, "que se cierre el terminal")

    def estados(self) -> list[Estado]:
        return leer_traza(self.traza)

    def limpiar_demo(self, magico: int, destino: Path) -> int:
        carpeta = self.base / "MQL5" / "Scripts" / "Forja"
        carpeta.mkdir(parents=True, exist_ok=True)
        fuente = carpeta / "limpiar_demo.mq5"
        fuente.write_text(_script_de_limpieza(magico), encoding="utf-16")
        subprocess.run(
            [str(mt5() / "MetaEditor64.exe"), f"/compile:{fuente}", f"/log:{destino / 'l.log'}"],
            check=False,
        )
        hecho = self.comun / "limpieza_demo.txt"
        hecho.unlink(missing_ok=True)
        ini = self.base / "forja_limpiar.ini"
        ini.write_text(
            seccion_cuenta(self.cuenta)
            + "[Experts]\nAllowLiveTrading=1\nEnabled=1\n\n"
            + "[StartUp]\nScript=Forja\\limpiar_demo\nSymbol=EURUSD\nPeriod=M1\n"
            + "ShutdownTerminal=1\n",
            encoding="utf-16",
        )
        self.lanzar(ini)
        _esperar(hecho.exists, 120, "que acabe la limpieza")
        _esperar(lambda: not terminal_abierto(), 60, "que se cierre tras limpiar")
        return int(hecho.read_text(encoding="ascii").strip())


@pytest.fixture
def terminal(tmp_path: Path) -> Iterator[Terminal]:
    if terminal_abierto():
        pytest.skip("MT5 está abierto: la prueba lo arranca por línea de comandos")
    t = Terminal(tmp_path)
    t.guardar()
    magico = int(hash_logica(_grafo())[:7], 16)
    quedan = None
    try:
        yield t
    finally:
        if terminal_abierto():
            t.forzar_cierre()
        try:
            quedan = t.limpiar_demo(magico, tmp_path)
        finally:
            if terminal_abierto():
                t.forzar_cierre()
            t.restaurar()
            shutil.copy2(t.traza, tmp_path / "traza.txt") if t.traza.exists() else None
    assert quedan == 0, f"quedaron {quedan} operaciones de la prueba en la demo"


def _sin_abrir_de_mas(estados: list[Estado]) -> None:
    for e in estados:
        por_orden = list(e.posiciones.values())
        assert por_orden.count(0) <= 1, f"la orden 0 abrió de más: {e}"
        ocupa = por_orden.count(1) + list(e.pendientes.values()).count(1) / 2
        assert ocupa <= 1, f"la orden 1 abrió de más: {e}"


def test_reiniciar_con_posiciones_abiertas(terminal: Terminal, tmp_path: Path) -> None:
    g = _grafo()
    compilar(generar(g, auxiliar={"traza": True}), ID_EA, tmp_path / "ea")
    terminal.traza.unlink(missing_ok=True)

    # 1. Arranca y coge posición y OCO.
    terminal.lanzar()

    def con_todo() -> Estado | None:
        for e in reversed(terminal.estados()):
            if e.evento == "barra" and 0 in e.posiciones.values() and len(e.pendientes) == 2:
                return e
        return None

    antes = _esperar(con_todo, ESPERA_ESTADO_S, "la posición y las dos patas del OCO")
    posicion = next(t for t, o in antes.posiciones.items() if o == 0)
    # La barra en que entró: la primera que la muestra.
    entrada = next(e for e in terminal.estados() if posicion in e.posiciones).tiempo // 60
    _sin_abrir_de_mas(terminal.estados())

    # 2. Se cae de golpe, sin OnDeinit, y vuelve: recuerda lo mismo, y el OCO sigue siendo un OCO.
    terminal.forzar_cierre()
    vistos = len(terminal.estados())
    terminal.preparar_perfil()
    terminal.lanzar()

    def inicio_nuevo() -> Estado | None:
        for e in terminal.estados()[vistos:]:
            if e.evento == "inicio":
                return e
        return None

    tras_caida = _esperar(inicio_nuevo, 90, "que el EA arranque tras la caída")
    assert set(tras_caida.recuerda) == set(tras_caida.posiciones) | set(tras_caida.pendientes)
    assert set(tras_caida.pendientes) >= set(antes.pendientes)
    assert all(tras_caida.recuerda[t][0] for t in tras_caida.posiciones)
    a, b = sorted(antes.pendientes)
    assert tras_caida.recuerda[a][2] == b and tras_caida.recuerda[b][2] == a, "se perdió el OCO"

    # 3. Sigue gestionando lo de antes: la posición sale por tiempo, y se renueva una sola vez.
    def salio_y_renovo() -> Estado | None:
        for e in terminal.estados()[vistos:]:
            nuevas = [t for t, o in e.posiciones.items() if o == 0 and t != posicion]
            if e.evento == "barra" and posicion not in e.posiciones and nuevas:
                return e
        return None

    salida = _esperar(salio_y_renovo, ESPERA_SALIDA_S, "que la posición de antes salga por tiempo")
    assert salida.tiempo // 60 - entrada >= BARRAS_TIEMPO, (
        "el reinicio adelantó la salida por tiempo"
    )
    despues = terminal.estados()[vistos:]
    # Tras arrancar no se decide en la barra en curso, ni siquiera con el historial atrasado.
    primera = next(e for e in despues if e.evento == "barra")
    assert primera.tiempo // 60 > tras_caida.tiempo // 60, "decidió en la barra en que arrancó"
    _sin_abrir_de_mas(despues)
    assert sum(e.evento == "inicio" for e in despues) == 1, "hay dos EA en el gráfico"
    assert set(despues[-1].pendientes) >= set(antes.pendientes) or despues[-1].posiciones, (
        "se perdieron las pendientes sin que se tocara ninguna"
    )

    # 4. Un cierre normal, con OnDeinit, y otro arranque.
    terminal.cerrar()
    vistos = len(terminal.estados())
    ultimo = terminal.estados()[-1]
    terminal.preparar_perfil()
    terminal.lanzar()
    tras_cierre = _esperar(inicio_nuevo, 90, "que el EA arranque tras el cierre normal")
    assert set(tras_cierre.recuerda) == set(tras_cierre.posiciones) | set(tras_cierre.pendientes)
    assert set(ultimo.posiciones) & set(tras_cierre.posiciones) or not ultimo.posiciones

    def otra_barra() -> bool:
        return any(e.evento == "barra" for e in terminal.estados()[vistos:])

    _esperar(otra_barra, 120, "una barra tras el cierre normal")
    _sin_abrir_de_mas(terminal.estados()[vistos:])
