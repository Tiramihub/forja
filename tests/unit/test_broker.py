"""La comparación con el bróker (plan de la fase 11, §4): un historial construido desde el propio
precio medio da desviación cero y coincidencia total; un desplazamiento plantado se detecta; el
mapa de columnas incompleto se rechaza; los OTC van aparte; decimales con coma y beneficio bruto."""

from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import numpy as np
import pyarrow as pa
import pytest

from cli.main import main
from core.data.almacen import Almacen
from core.flujos.broker import Mapa, MapaInvalido, importar_historial, leer_operaciones
from core.validate.sinteticas import serie_sintetica

MAPA = {
    "columnas": {
        "apertura": "Open time",
        "cierre": "Close time",
        "activo": "Asset",
        "direccion": "Direction",
        "importe": "Amount",
        "beneficio": "Profit",
        "precio_entrada": "Open price",
        "precio_cierre": "Close price",
    }
}
CABECERA = "Open time,Close time,Asset,Direction,Amount,Profit,Open price,Close price"


def _almacen(tmp_path: Path) -> tuple[Almacen, pa.Table]:
    t = serie_sintetica(dias=10, semilla=2, tf="M1", precio0=1.1, spread=0.00015)
    a = Almacen(tmp_path / "almacen")
    a.escribir({("EURUSD", "M1"): t}, fuente="dukascopy")
    return a, t


def _historial(t: pa.Table, n: int, desplazar_pb: float = 0.0, minutos: int = 5) -> str:
    """`n` operaciones de `minutos` minutos sobre EURUSD con los precios medios de cada minuto: el
    resultado es el que da el propio precio medio (pago del 80 %)."""
    ts = t.column("ts").to_numpy()
    medio = (t.column("open").to_numpy() + t.column("ask_open").to_numpy()) / 2
    pos = {int(x): i for i, x in enumerate(ts)}
    rng = np.random.default_rng(1)
    filas = [CABECERA]
    hechas = 0
    for i in rng.permutation(len(ts) - minutos):
        fin = int(ts[i]) + minutos * 60 * 10**9
        if fin not in pos or hechas >= n:
            continue
        e, c = medio[i], medio[pos[fin]]
        if e == c:
            continue
        d = 1 if rng.random() < 0.5 else -1
        gana = (c - e) * d > 0
        ap = datetime.fromtimestamp(int(ts[i]) / 1e9, UTC) + timedelta(seconds=20)
        ci = ap + timedelta(minutes=minutos)
        k = 1 + desplazar_pb / 1e4
        filas.append(
            f"{ap:%Y-%m-%d %H:%M:%S},{ci:%Y-%m-%d %H:%M:%S},EUR/USD,{'call' if d > 0 else 'put'},"
            f"10,{8.0 if gana else -10.0},{e * k:.6f},{c * k:.6f}"
        )
        hechas += 1
    return "\n".join(filas) + "\n"


def _importar(tmp_path: Path, a: Almacen, texto: str, mapa: dict[str, Any] = MAPA) -> Any:
    import json

    csv_ruta, mapa_ruta = tmp_path / "historial.csv", tmp_path / "mapa.json"
    csv_ruta.write_text(texto, encoding="utf-8")
    mapa_ruta.write_text(json.dumps(mapa), encoding="utf-8")
    return importar_historial(csv_ruta, mapa_ruta, almacen=a)


def test_desde_el_precio_medio_todo_cuadra(tmp_path: Path) -> None:
    a, t = _almacen(tmp_path)
    carpeta, d = _importar(tmp_path, a, _historial(t, 80))
    assert d["operaciones"] == 80 and d["con_referencia"] == 80
    assert d["cotizacion"]["desviacion_abs_mediana_pb"] == pytest.approx(
        0.0, abs=0.01
    )  # 6 decimales
    assert d["cotizacion"]["dentro_del_minuto"] == 1.0
    assert d["resultado"]["coinciden"] == 1.0 and d["resultado"]["discrepan"] == []
    assert d["pago"]["mediano"] == pytest.approx(0.8)
    assert d["acierto"]["exigido"] == pytest.approx(1 / 1.8)
    assert (carpeta / "broker.json").exists()
    assert len(list((a.raiz / "broker").iterdir())) == 1
    assert [m.simbolos for m in a.listar()] == [["EURUSD"]]  # el historial no es un dataset


def test_un_desplazamiento_plantado_se_ve(tmp_path: Path) -> None:
    a, t = _almacen(tmp_path)
    _, d = _importar(tmp_path, a, _historial(t, 60, desplazar_pb=3.0))
    assert d["cotizacion"]["desviacion_mediana_pb"] == pytest.approx(3.0, abs=0.01)


def test_el_mapa_incompleto_se_rechaza(tmp_path: Path) -> None:
    a, t = _almacen(tmp_path)
    malo = {"columnas": {k: v for k, v in MAPA["columnas"].items() if k != "importe"}}
    with pytest.raises(MapaInvalido, match="importe"):
        _importar(tmp_path, a, _historial(t, 5), malo)
    otro = {"columnas": MAPA["columnas"] | {"importe": "Stake"}}
    with pytest.raises(MapaInvalido, match="Stake"):
        _importar(tmp_path, a, _historial(t, 5), otro)


def test_coma_decimal_bruto_otc_y_resultado() -> None:
    mapa = Mapa(
        columnas={"apertura": "Hora", "duracion": "Min", "activo": "Activo", "direccion": "Dir",
                  "importe": "Importe", "beneficio": "Cobrado", "resultado": "Res"},
        formato_fecha="%d/%m/%Y %H:%M", zona="Europe/Madrid", separador=";", decimal=",",
        unidad_duracion="min", beneficio_bruto=True,
    )  # fmt: skip
    mapa.validar()
    texto = (
        "Hora;Min;Activo;Dir;Importe;Cobrado;Res\n"
        "12/11/2026 10:00;5;AUD/NZD;Arriba;10,00;18,20;Win\n"
        "12/11/2026 10:10;5;AUD/NZD (OTC);Abajo;10,00;0,00;Loss\n"
        "12/11/2026 10:20;5;AUD/NZD;Abajo;10,00;10,00;Draw\n"
        "12/11/2026 10:30;5;AUD/NZD;Lateral;10,00;0,00;Loss\n"
    )
    ops, avisos = leer_operaciones(texto, mapa)
    assert len(ops) == 3 and len(avisos) == 1 and "Lateral".lower() in avisos[0]
    gana, otc, empate = ops
    assert gana.activo == "AUDNZD" and not gana.otc and gana.pago == pytest.approx(0.82)
    assert gana.apertura == datetime(2026, 11, 12, 9, 0, tzinfo=UTC)  # Madrid en invierno, UTC+1
    assert gana.vencimiento_min == 5 and gana.direccion == 1
    assert otc.otc and otc.direccion == -1 and otc.resultado == "pierde"
    assert empate.resultado == "empate"


def test_la_cli(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: Any) -> None:
    import json

    a, t = _almacen(tmp_path)
    monkeypatch.setenv("FORJA_DATA_STORE", str(a.raiz))
    (tmp_path / "h.csv").write_text(_historial(t, 40), encoding="utf-8")
    (tmp_path / "m.json").write_text(json.dumps(MAPA), encoding="utf-8")
    codigo = main(["broker", "importar", str(tmp_path / "h.csv"), "--mapa",
                   str(tmp_path / "m.json"), "--sin-descargar"])  # fmt: skip
    assert codigo == 0
    salida = capsys.readouterr().out
    assert "40 operaciones" in salida and "coinciden" in salida and "datos pasados" in salida


# --- Fase 19 (ADR-0066): la ejecución de una regla concreta en el bróker ---------------------

TOKIO = Path(__file__).resolve().parents[1] / "fixtures" / "grafos" / "tokio-put-10m.json"
# Días de señal de la regla en la serie sintética (empieza el 2015-01-04 22:00 UTC): los días 5, 10,
# 15, 20, 25 y 30 que caen de lunes a viernes; entra en la apertura de las 00:55 UTC.
DIAS_TOKIO = ["2015-01-05", "2015-01-15", "2015-01-20", "2015-01-30", "2015-02-05", "2015-02-10"]


def _medida_tokio(tmp_path: Path) -> tuple[Almacen, pa.Table, Path]:
    import json
    import shutil

    t = serie_sintetica(dias=40, semilla=5, tf="M1", sub=4, precio0=120.0, spread=0.008)
    a = Almacen(tmp_path / "almacen")
    a.escribir({("USDJPY", "M1"): t}, fuente="dukascopy")
    carpeta = tmp_path / "medida"
    carpeta.mkdir()
    shutil.copy(TOKIO, carpeta / "estrategia.json")
    (carpeta / "binaria.json").write_text(json.dumps(
        {"modo": "binaria", "simbolo": "USDJPY", "tf": "M5", "vencimiento": 2, "pago": 0.8,
         "direccion": -1}), encoding="utf-8")  # fmt: skip
    return a, t, carpeta


def _historial_tokio(t: pa.Table, retraso_s: int, en_contra: float) -> str:
    """Un PUT de 10 min en cada día de señal, entrando `retraso_s` segundos tarde con el precio de
    ejercicio `en_contra` por debajo del medio (malo para un PUT), y uno que no es de la regla."""
    ts = t.column("ts").to_numpy()
    medio = (t.column("open").to_numpy() + t.column("ask_open").to_numpy()) / 2
    pos = {int(x): i for i, x in enumerate(ts)}
    filas = [CABECERA]
    for d in [*DIAS_TOKIO, "2015-01-07"]:
        hora = "00:55" if d != "2015-01-07" else "03:00"  # el 7 no es día de señal
        ap = datetime.fromisoformat(f"{d}T{hora}:00+00:00")
        e = medio[pos[int(ap.timestamp()) * 10**9]]
        c = medio[pos[int((ap + timedelta(minutes=10)).timestamp()) * 10**9]]
        strike = e - en_contra
        gana = c < strike
        ap2 = ap + timedelta(seconds=retraso_s)
        ci = ap2 + timedelta(minutes=10)
        filas.append(f"{ap2:%Y-%m-%d %H:%M:%S},{ci:%Y-%m-%d %H:%M:%S},USD/JPY,put,10,"
                     f"{8.0 if gana else -10.0},{strike:.3f},{c:.3f}")  # fmt: skip
    return "\n".join(filas) + "\n"


def test_la_ejecucion_de_la_regla_en_el_broker(tmp_path: Path) -> None:
    from core.flujos.broker import ejecucion_regla

    a, t, carpeta = _medida_tokio(tmp_path)
    ops, avisos = leer_operaciones(_historial_tokio(t, 7, 0.004), Mapa(columnas=MAPA["columnas"]))
    assert not avisos
    r = ejecucion_regla(a, ops, carpeta, None)
    assert r["simbolo"] == "USDJPY" and r["direccion"] == -1 and r["vencimiento_min"] == 10
    assert r["senales"] == len(DIAS_TOKIO)  # las de la regla en el periodo del historial
    assert r["casadas"] == len(DIAS_TOKIO) and r["sin_casar"] == 1 and r["sin_operar"] == 0
    assert r["retraso_s"]["mediana"] == pytest.approx(7.0)
    assert r["duracion_igual"] == 1.0
    pe = r["precio_ejercicio"]
    assert pe["n"] == len(DIAS_TOKIO)
    # 0,004 en pips de 0,01; el CSV redondea el precio a 3 decimales (0,05 pips como mucho)
    assert pe["en_contra_pips_mediana"] == pytest.approx(0.4, abs=0.05)
    assert pe["medio_diferencial_pips_mediana"] == pytest.approx(0.4, abs=1e-6)  # 0,008 / 2
    assert r["acierto"]["n"] == len(DIAS_TOKIO)


def test_sin_ejecucion_de_la_regla_en_otro_activo(tmp_path: Path) -> None:
    from core.flujos.broker import ejecucion_regla

    a, t, carpeta = _medida_tokio(tmp_path)
    texto = _historial_tokio(t, 7, 0.0).replace("USD/JPY", "EUR/USD")
    ops, _ = leer_operaciones(texto, Mapa(columnas=MAPA["columnas"]))
    r = ejecucion_regla(a, ops, carpeta, None)
    assert r["casadas"] == 0 and r["senales"] == 0


def test_la_cli_con_regla(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: Any) -> None:
    import json

    a, t, carpeta = _medida_tokio(tmp_path)
    (tmp_path / "h.csv").write_text(_historial_tokio(t, 12, 0.002), encoding="utf-8")
    (tmp_path / "m.json").write_text(json.dumps(MAPA), encoding="utf-8")
    monkeypatch.setenv("FORJA_DATA_STORE", str(a.raiz))
    args = ["broker", "importar", str(tmp_path / "h.csv"), "--mapa", str(tmp_path / "m.json")]
    codigo = main([*args, "--sin-descargar", "--regla", str(carpeta)])
    salida = capsys.readouterr().out
    assert codigo == 0
    assert f"{len(DIAS_TOKIO)} de {len(DIAS_TOKIO)} señales operadas" in salida
    assert "retraso: mediana 12 s" in salida
