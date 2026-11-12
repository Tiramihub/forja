"""El calendario de noticias (plan de la fase 8, §1): el CSV de MT5 y el propio, a UTC, y el CSV
que lee el EA en el tester, en hora del servidor."""

from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pytest

from core.data import calendario as cal

MT5 = """# forja exportar_calendario v1
# servidor=MetaQuotes-Demo
time_servidor,moneda,importancia,evento_id,nombre
{t1},USD,3,840010001,Nonfarm Payrolls
{t1},USD,3,840010001,Nonfarm Payrolls
{t2},EUR,2,999010002,ZEW; Economic Sentiment
{hueco},USD,1,840010003,En el cambio de hora
"""


def _s(*a: int) -> int:
    return int(datetime(*a, tzinfo=UTC).timestamp())


def test_el_csv_de_mt5_pasa_a_utc() -> None:
    # 2025-01-10 15:30 en Atenas (UTC+2) = 13:30 UTC; julio: UTC+3.
    t1, t2 = _s(2025, 1, 10, 15, 30), _s(2025, 7, 15, 12, 0)
    hueco = _s(2025, 3, 30, 3, 30)  # no existe en Atenas: se lee una hora después
    t = cal.importar_mt5(MT5.format(t1=t1, t2=t2, hueco=hueco), "eet")
    assert t.num_rows == 3  # el repetido, una vez
    ts = t.column("ts").to_pylist()
    assert ts[0] == _s(2025, 1, 10, 13, 30) * 10**9
    assert ts[1] == _s(2025, 3, 30, 1, 30) * 10**9  # 04:30 de Atenas, ya en verano
    assert ts[2] == _s(2025, 7, 15, 9, 0) * 10**9
    assert t.column("importancia").to_pylist() == [3, 1, 2]
    with pytest.raises(cal.ErrorCalendario, match="time_servidor"):
        cal.importar_mt5("fecha,moneda\n1,USD\n")


def test_el_csv_propio() -> None:
    texto = ("fecha_utc,moneda,importancia,nombre\n2025-01-10T13:30:00Z,usd,alta,NFP\n"
             "2025-01-09 10:00,EUR,2,PMI, con coma\n")  # fmt: skip
    t = cal.importar_propio(texto)
    assert t.column("moneda").to_pylist() == ["EUR", "USD"]
    assert t.column("importancia").to_pylist() == [2, 3]
    assert t.column("nombre").to_pylist() == ["PMI, con coma", "NFP"]
    # El id es estable entre procesos (no usa el hash de Python).
    assert (
        cal.importar_propio(texto).column("evento_id").to_pylist()
        == t.column("evento_id").to_pylist()
    )
    with pytest.raises(cal.ErrorCalendario, match="cabecera"):
        cal.importar_propio("fecha,moneda\n")
    with pytest.raises(cal.ErrorCalendario, match="importancia"):
        cal.importar_propio("fecha_utc,moneda,importancia\n2025-01-01,USD,muchisima\n")


def test_guardar_leer_y_el_csv_del_ea(tmp_path: Path) -> None:
    t1, t2 = _s(2025, 1, 10, 15, 30), _s(2025, 7, 15, 12, 0)
    t = cal.importar_mt5(MT5.format(t1=t1, t2=t2, hueco=t2 + 60), "eet")
    man = cal.guardar(tmp_path, t, "MT5 (eet)")
    assert man["eventos"] == 3 and man["alta"] == 1 and man["monedas"] == ["EUR", "USD"]
    assert cal.leer(tmp_path).equals(t) and cal.sha(tmp_path)
    ruta = cal.escribir_para_ea(t, tmp_path / "Common" / "calendario.csv", "eet")
    # Vuelve a la hora del servidor de la que salió: el motor y el EA ven lo mismo.
    assert cal.importar_mt5(ruta.read_text(encoding="ascii"), "eet").equals(t)


def test_ida_y_vuelta_de_la_zona() -> None:
    from core.data.importar.mt5 import a_utc

    s = np.array([_s(2024, 1, 1, 0, 0), _s(2024, 6, 1, 12, 0), _s(2024, 10, 27, 5, 0)])
    for zona in ("eet", "ny+7", "fijo:2"):
        assert (cal.de_utc(a_utc(s, zona), zona) == s).all(), zona


def test_las_monedas_de_cada_simbolo() -> None:
    from core.data.ficha import fichas_ejemplo

    f = fichas_ejemplo()
    assert cal.monedas_de(f["XAUUSD"]) == ("USD", "XAU")
    assert cal.monedas_de(f["EURUSD"]) == ("EUR", "USD")
    assert cal.monedas_de(f["GDAXI"]) == ("EUR",)


def test_el_activo_lee_el_almacen_del_proceso(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("FORJA_DATA_STORE", str(tmp_path))
    assert cal.activo()[0] is None
    t = cal.importar_propio("fecha_utc,moneda,importancia\n2025-01-10T13:30:00Z,USD,3\n")
    cal.guardar(tmp_path, t, "csv")
    tabla, raiz = cal.activo()
    assert raiz == tmp_path and tabla is not None and tabla.num_rows == 1


def test_una_exportacion_fallida_no_borra_el_csv_del_ea(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Revisión del cierre de la fase 8: si el terminal no escribe, vuelve el CSV de antes (lo
    leen los EAs y el tester)."""
    from core.mql import tester

    terminal = tmp_path / "Terminal" / "ABC"
    (terminal / "MQL5" / "Scripts").mkdir(parents=True)
    comun = tmp_path / "Terminal" / "Common" / "Files" / "Forja"
    comun.mkdir(parents=True)
    (comun / "calendario.csv").write_text("el de antes\n", encoding="ascii")

    def compilar(orden: list[str], **_: object) -> None:
        log = next(a for a in orden if a.startswith("/log:"))[5:]
        Path(log).write_bytes(" 0 errors".encode("utf-16"))

    monkeypatch.setattr(tester, "carpeta_terminal", lambda: terminal)
    monkeypatch.setattr(tester, "mt5", lambda: tmp_path)
    monkeypatch.setattr(tester.subprocess, "run", compilar)
    monkeypatch.setattr(tester, "_cuenta_o_error", lambda t: None)
    monkeypatch.setattr(tester, "seccion_cuenta", lambda c: "")
    monkeypatch.setattr(tester, "_lanzar", lambda t, ini: None)  # el terminal no escribe nada
    with pytest.raises(tester.ErrorTerminal):
        tester.exportar_calendario(10)
    assert (comun / "calendario.csv").read_text(encoding="ascii") == "el de antes\n"
