"""Registro de pruebas y aperturas del holdout (plan de la Fase 0, §4; ADR-0003)."""

import sqlite3
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

import core
from core.trials.registro import (
    AVISO_HOLDOUT_GASTADO,
    CorteYaFijado,
    FamiliaVetada,
    HoldoutNoAbierto,
    HoldoutYaAbierto,
    Prueba,
    Registro,
    calcular_corte,
)

HL = "a" * 64
HF = "f" * 64


def prueba(**cambios: Any) -> Prueba:
    base: dict[str, Any] = {
        "hash_logica": HL,
        "hash_familia": HF,
        "dataset_id": "0123456789abcdef",
        "simbolo": "XAUUSD",
        "timeframe": "H1",
        "tramo": "is",
        "desde": "2013-01-01T00:00:00Z",
        "hasta": "2020-12-31T23:00:00Z",
        "tipo": "backtest",
        "params": {"ema_rapida.periodo": 20, "stop.multiplo": 2.0},
        "costes_hash": "c" * 64,
        "semilla": 86,
        "manifiesto_ruta": "resultados/1/manifest.json",
    }
    base.update(cambios)
    return Prueba(**base)


@pytest.fixture
def registro(tmp_path: Path) -> Iterator[Registro]:
    with Registro(tmp_path / "forja.sqlite") as r:
        yield r


def test_tablas_del_plan(registro: Registro, tmp_path: Path) -> None:
    con = sqlite3.connect(tmp_path / "forja.sqlite")
    tablas = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    con.close()
    assert {"prueba", "apertura_holdout", "corte_holdout"} <= tablas


def test_registro_dedupe(registro: Registro) -> None:
    """La misma prueba dos veces suma 1; con otra semilla o tramo suma 2."""
    id1 = registro.registrar(prueba())
    assert registro.registrar(prueba()) == id1
    assert registro.contar(HF) == 1
    # El orden de los parámetros no cambia la identidad.
    assert (
        registro.registrar(prueba(params={"stop.multiplo": 2.0, "ema_rapida.periodo": 20})) == id1
    )
    assert registro.contar(HF) == 1

    registro.registrar(prueba(semilla=87))
    assert registro.contar(HF) == 2
    registro.registrar(prueba(tramo="oos"))
    assert registro.contar(HF) == 3
    registro.registrar(prueba(params={"ema_rapida.periodo": 21, "stop.multiplo": 2.0}))
    assert registro.contar(HF) == 4
    registro.registrar(prueba(motor_version="9.9.9"))
    assert registro.contar(HF) == 5
    # Otro periodo del mismo tramo (otra configuración de walk-forward) es otra prueba.
    registro.registrar(prueba(tramo="wf_3", desde="2017-01-01T00:00:00Z"))
    registro.registrar(prueba(tramo="wf_3", desde="2018-01-01T00:00:00Z"))
    assert registro.contar(HF) == 7


def test_robustez_no_suma_a_n(registro: Registro) -> None:
    registro.registrar(prueba())
    for tipo in ("sensibilidad", "montecarlo", "azar", "paridad"):
        registro.registrar(prueba(tipo=tipo, semilla=1))
    assert registro.contar(HF) == 1
    assert registro.contar(HF, cuenta_seleccion=False) == 4
    assert registro.contar(HF, cuenta_seleccion=None) == 5
    # Una prueba de robustez no puede declararse de selección.
    with pytest.raises(ValueError, match="robustez"):
        prueba(tipo="montecarlo", cuenta_seleccion=True)
    # Un backtest sí puede marcarse como de robustez (p. ej. multiactivo sin reoptimizar).
    registro.registrar(prueba(simbolo="XAGUSD", cuenta_seleccion=False))
    assert registro.contar(HF) == 1


def test_prueba_valida_campos() -> None:
    for malo in ({"tramo": "train"}, {"tipo": "magia"}, {"hash_logica": "xyz"}, {"tramo": "wf_"}):
        with pytest.raises(ValueError):
            prueba(**malo)
    assert prueba().motor_version == core.MOTOR_VERSION
    assert prueba(tramo="wf_12").tramo == "wf_12"


def test_guarda_lo_necesario(registro: Registro) -> None:
    pid = registro.registrar(
        prueba(metricas={"n": 312, "pf": 1.31}, retornos_ruta="resultados/1/retornos.parquet")
    )
    p = registro.obtener(pid)
    assert p.metricas == {"n": 312, "pf": 1.31}
    assert p.retornos_ruta == "resultados/1/retornos.parquet"
    assert p.params == {"ema_rapida.periodo": 20, "stop.multiplo": 2.0}
    assert registro.existe(pid)
    assert not registro.existe(pid + 1000)


def test_calcular_corte() -> None:
    """El 20 % final se mide en tiempo de calendario, no en barras."""
    desde = datetime(2010, 1, 1, tzinfo=UTC)
    hasta = datetime(2020, 1, 1, tzinfo=UTC)
    corte = calcular_corte(desde, hasta)
    assert corte.tzinfo is not None
    assert (hasta - corte) / (hasta - desde) == pytest.approx(0.2, abs=1e-9)
    # 2010-2020 tiene 3652 días: el 80 % cae el 31 de diciembre de 2017, no el 1 de enero.
    assert datetime(2017, 12, 1, tzinfo=UTC) < corte < datetime(2018, 1, 1, tzinfo=UTC)
    with pytest.raises(ValueError):
        calcular_corte(hasta, desde)


def test_holdout(registro: Registro) -> None:
    """El corte se fija una vez por activo; la misma estrategia no abre dos veces; se
    cuentan las aperturas por activo."""
    # Sin corte fijado no se puede abrir.
    with pytest.raises(HoldoutNoAbierto, match="corte"):
        registro.abrir_holdout("XAUUSD", "H1", HL)

    corte = registro.fijar_corte("XAUUSD", "H1", "2023-06-01T00:00:00Z")
    assert corte == "2023-06-01T00:00:00Z"
    # Fijarlo otra vez igual no hace nada; moverlo falla (no se mueve con datos nuevos).
    assert registro.fijar_corte("XAUUSD", "H1", "2023-06-01T00:00:00Z") == corte
    with pytest.raises(CorteYaFijado):
        registro.fijar_corte("XAUUSD", "H1", "2024-01-01T00:00:00Z")
    assert registro.corte("XAUUSD", "H1") == corte
    assert registro.corte("EURUSD", "H1") is None

    a = registro.abrir_holdout("XAUUSD", "H1", HL)
    assert a.previas == 0
    with pytest.raises(HoldoutYaAbierto):
        registro.abrir_holdout("XAUUSD", "H1", HL)
    b = registro.abrir_holdout("XAUUSD", "H1", "b" * 64)
    assert b.previas == 1
    assert registro.aperturas("XAUUSD", "H1") == 2

    # El corte es del activo: otro timeframe lo comparte y no puede moverlo.
    assert registro.corte("XAUUSD", "M15") == corte
    with pytest.raises(CorteYaFijado):
        registro.fijar_corte("XAUUSD", "H4", "2024-08-10T00:00:00Z")
    # Una sola apertura por estrategia y activo (ADR-0027): otro timeframe no da otra.
    with pytest.raises(HoldoutYaAbierto):
        registro.abrir_holdout("XAUUSD", "M15", HL)
    assert registro.abrir_holdout("XAUUSD", "M15", "c" * 64).previas == 2
    assert registro.aperturas("XAUUSD", "M15") == registro.aperturas("XAUUSD") == 3
    # Otro activo lleva su propia cuenta.
    registro.fijar_corte("EURUSD", "H1", "2023-06-01T00:00:00Z")
    assert registro.abrir_holdout("EURUSD", "H1", HL).previas == 0
    assert registro.aperturas("EURUSD") == 1


def test_familia_vetada_tras_un_examen_fallido(registro: Registro) -> None:
    """Si una estrategia falla el holdout de un activo, ninguna de su familia vuelve a
    examinarse en él: sería reoptimizar con el holdout a la vista (§9, ADR-0027)."""
    registro.fijar_corte("XAUUSD", "H1", "2023-06-01T00:00:00Z")
    registro.fijar_corte("EURUSD", "H1", "2023-06-01T00:00:00Z")
    fam = "f" * 64
    a = registro.abrir_holdout("XAUUSD", "H1", HL, familia=fam)
    # Mientras no falla, una hermana sí puede examinarse.
    b = registro.abrir_holdout("XAUUSD", "H1", "b" * 64, familia=fam)
    registro.cerrar_holdout(b.id, "robusto")
    registro.cerrar_holdout(a.id, "rechazado")
    with pytest.raises(FamiliaVetada, match="XAUUSD"):
        registro.abrir_holdout("XAUUSD", "H1", "c" * 64, familia=fam)
    # El veto es del activo y de la familia.
    registro.abrir_holdout("EURUSD", "H1", "c" * 64, familia=fam)
    registro.abrir_holdout("XAUUSD", "H1", "d" * 64, familia="e" * 64)


def test_migra_las_aperturas_a_una_por_activo(tmp_path: Path) -> None:
    ruta = tmp_path / "viejo.sqlite"
    with Registro(ruta) as r:
        r.fijar_corte("XAUUSD", "H1", "2023-06-01T00:00:00Z")
    con = sqlite3.connect(ruta)
    con.executescript(
        "DROP TABLE apertura_holdout; CREATE TABLE apertura_holdout (id INTEGER PRIMARY KEY, "
        "creada TEXT NOT NULL, simbolo TEXT NOT NULL, timeframe TEXT NOT NULL, corte TEXT NOT "
        "NULL, hash_logica TEXT NOT NULL, prueba_id INTEGER REFERENCES prueba(id), veredicto "
        "TEXT, UNIQUE (simbolo, timeframe, hash_logica));"
    )
    filas = [
        ("2026-10-01T00:00:00Z", "XAUUSD", "H1", "2023-06-01T00:00:00Z", HL, None, "moderado"),
        ("2026-10-02T00:00:00Z", "XAUUSD", "H4", "2023-06-01T00:00:00Z", HL, None, None),
    ]
    con.executemany(
        "INSERT INTO apertura_holdout (creada, simbolo, timeframe, corte, hash_logica, "
        "prueba_id, veredicto) VALUES (?, ?, ?, ?, ?, ?, ?)",
        filas,
    )
    con.commit()
    con.close()
    with Registro(ruta) as r:
        # Las dos aperturas antiguas se conservan (cuentan), pero ya no cabe una tercera.
        assert r.aperturas("XAUUSD") == 2
        with pytest.raises(HoldoutYaAbierto):
            r.abrir_holdout("XAUUSD", "M15", HL)


def test_migra_el_corte_por_timeframe(tmp_path: Path) -> None:
    """Un registro antiguo (un corte por símbolo y timeframe) pasa a uno por activo, el más
    antiguo."""
    ruta = tmp_path / "viejo.sqlite"
    con = sqlite3.connect(ruta)
    con.execute(
        "CREATE TABLE corte_holdout (simbolo TEXT, timeframe TEXT, corte TEXT NOT NULL, "
        "fijado TEXT NOT NULL, PRIMARY KEY (simbolo, timeframe))"
    )
    con.executemany(
        "INSERT INTO corte_holdout VALUES (?, ?, ?, ?)",
        [
            ("XAUUSD", "H1", "2024-01-04T04:36:00Z", "2026-10-28T00:00:00Z"),
            ("XAUUSD", "H4", "2024-08-10T00:00:00Z", "2026-10-29T00:00:00Z"),
        ],
    )
    con.commit()
    con.close()
    with Registro(ruta) as r:
        assert r.corte("XAUUSD") == "2024-01-04T04:36:00Z"
        assert r.corte("XAUUSD", "H4") == "2024-01-04T04:36:00Z"


def test_holdout_gastado(registro: Registro) -> None:
    registro.fijar_corte("XAUUSD", "H1", "2023-06-01T00:00:00Z")
    for i in range(AVISO_HOLDOUT_GASTADO):
        assert not registro.holdout_gastado("XAUUSD", "H1")
        registro.abrir_holdout("XAUUSD", "H1", f"{i:064x}")
    assert AVISO_HOLDOUT_GASTADO == 5
    assert registro.holdout_gastado("XAUUSD", "H1")


def test_prueba_en_holdout_exige_apertura(registro: Registro) -> None:
    """Toda ejecución en el holdout queda ligada a su apertura registrada."""
    with pytest.raises(HoldoutNoAbierto):
        registro.registrar(prueba(tramo="holdout"))
    registro.fijar_corte("XAUUSD", "H1", "2023-06-01T00:00:00Z")
    apertura = registro.abrir_holdout("XAUUSD", "H1", HL)
    pid = registro.registrar(prueba(tramo="holdout"))  # se liga a la apertura
    registro.cerrar_holdout(apertura.id, "aprobado")
    fila = registro.apertura(apertura.id)
    assert (fila["prueba_id"], fila["veredicto"], fila["corte"]) == (
        pid,
        "aprobado",
        "2023-06-01T00:00:00Z",
    )
    # Repetir exactamente la misma ejecución no suma; otra distinta (otra semilla) no tiene
    # apertura libre y se rechaza.
    assert registro.registrar(prueba(tramo="holdout")) == pid
    with pytest.raises(HoldoutYaAbierto):
        registro.registrar(prueba(tramo="holdout", semilla=1))


def test_persiste_entre_conexiones(tmp_path: Path) -> None:
    ruta = tmp_path / "forja.sqlite"
    with Registro(ruta) as r:
        pid = r.registrar(prueba())
    with Registro(ruta) as r:
        assert r.registrar(prueba()) == pid
        assert r.contar(HF) == 1


def test_registrar_varias(registro: Registro) -> None:
    """En una sola transacción, con el mismo dedupe que una a una."""
    ids = registro.registrar_varias([prueba(semilla=s) for s in (1, 2, 1, 3)])
    assert ids[0] == ids[2] and len(set(ids)) == 3
    assert registro.registrar(prueba(semilla=2)) == ids[1]
    assert registro.contar(HF) == 3
    with pytest.raises(ValueError, match="holdout"):
        registro.registrar_varias([prueba(tramo="holdout")])


def test_repetir_como_seleccion_la_hace_contar(registro: Registro) -> None:
    """Una celda del multiactivo (backtest sin selección) que luego se prueba a mano como
    estrategia es la misma prueba, y desde entonces cuenta. Al revés no se descuenta."""
    base = {
        "hash_logica": HL, "hash_familia": HF, "dataset_id": "d", "simbolo": "XAUUSD",
        "timeframe": "H4", "tramo": "completo", "tipo": "backtest", "params": {},
        "costes_hash": HF, "manifiesto_ruta": "m.json",
    }  # fmt: skip
    i = registro.registrar(Prueba(**base, cuenta_seleccion=False))
    assert registro.contar(HF) == 0
    assert registro.registrar(Prueba(**base)) == i
    assert registro.contar(HF) == 1
    registro.registrar(Prueba(**base, cuenta_seleccion=False))
    assert registro.contar(HF) == 1


def test_quien_abrio_el_holdout_de_un_activo(tmp_path: Path) -> None:
    """Antes del examen se enseña qué estrategias abrieron ya el holdout (pregunta 12)."""
    with Registro(tmp_path / "forja.sqlite") as reg:
        reg.fijar_corte("XAUUSD", "H1", "2024-01-01T00:00:00+00:00")
        assert reg.aperturas_de("XAUUSD") == []
        reg.abrir_holdout("XAUUSD", "H1", "a" * 64)
        reg.abrir_holdout("XAUUSD", "M15", "b" * 64)
        lista = reg.aperturas_de("XAUUSD")
    pares = [(x["hash_logica"], x["timeframe"]) for x in lista]
    assert pares == [("a" * 64, "H1"), ("b" * 64, "M15")]
    assert len(lista) == 2 and all(x["veredicto"] is None for x in lista)


def _fijar_cortes(ruta: str) -> list[str]:
    """En un proceso aparte: fija el corte de 300 activos, como un trabajo de la cola."""
    with Registro(Path(ruta)) as reg:
        return [reg.fijar_corte(f"S{i}", "H1", "2024-01-01T00:00:00+00:00") for i in range(300)]


def test_fijar_el_corte_a_la_vez_desde_varios_procesos(tmp_path: Path) -> None:
    """La cola corre trabajos en paralelo: dos que fijan el corte de un activo nuevo a la vez no
    pueden fallar con «UNIQUE constraint failed» (pasaba con el Auto-Pro y un backtest)."""
    from concurrent.futures import ProcessPoolExecutor

    ruta = tmp_path / "forja.sqlite"
    Registro(ruta).cerrar()
    with ProcessPoolExecutor(8) as grupo:
        cortes = list(grupo.map(_fijar_cortes, [str(ruta)] * 8))
    assert all(c == cortes[0] for c in cortes)
    with Registro(ruta) as reg:
        assert reg.corte("S299") == cortes[0][299]
