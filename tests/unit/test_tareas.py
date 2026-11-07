"""De las opciones de un trabajo a los argumentos del CLI, y de vuelta (repetir desde un
manifiesto)."""

import pytest

from cli.main import construir_parser
from workers.cola import ErrorPeticion
from workers.tareas import TAREAS, argumentos, opciones_de

EJEMPLOS = [
    ["forja", "backtest", "a.json", "--data", "XAUUSD", "--tf", "H1", "--sin-costes"],
    [
        "forja",
        "optimizar",
        "a.json",
        "--data",
        "XAUUSD",
        "--metodo",
        "sobol",
        "--presupuesto",
        "50",
    ],
    ["forja", "autopro", "a.json", "--data", "XAUUSD", "--exclusiones", "dias,horas"],
    ["forja", "validar", "a.json", "--data", "XAUUSD", "--rapida", "--semilla", "3"],
    ["forja", "validar-lote", "carpeta", "--data", "XAUUSD,EURUSD"],
    ["forja", "examen", "resultados/validacion-x"],
    ["forja", "estres", "a.json", "--data", "XAUUSD", "--modelo", "garch", "--caminos", "50"],
    ["forja", "exportar", "a.json", "--mql4"],
    ["forja", "paridad", "a.json", "--desde", "2024-01-01", "--hasta", "2024-02-01"],
]


@pytest.mark.parametrize("argv", EJEMPLOS, ids=[a[1] for a in EJEMPLOS])
def test_ida_y_vuelta(argv: list[str]) -> None:
    comando, opciones = opciones_de(argv)
    assert comando in TAREAS
    analizar = construir_parser().parse_args
    a, b = vars(analizar(argumentos(comando, opciones))), vars(analizar(argv[1:]))
    a.pop("func"), b.pop("func")
    assert a == b


def test_lo_que_no_es_un_trabajo_no_se_repite() -> None:
    with pytest.raises(ErrorPeticion):
        opciones_de(["forja", "datos", "importar"])
    with pytest.raises(ErrorPeticion):
        opciones_de(["forja", "backtest"])  # falta la estrategia


def test_descargar_es_forja_datos_descargar(monkeypatch: pytest.MonkeyPatch, tmp_path) -> None:  # type: ignore[no-untyped-def]
    """Un mercado del catálogo, por el mismo analizador y el mismo camino que el comando, en su
    propio carril de la cola."""
    from core.flujos import descarga
    from workers import tareas

    assert argumentos("descargar", {"fuente": "dukascopy", "simbolo": "EURUSD"}) == [
        "datos", "descargar", "--fuente", "dukascopy", "--simbolo", "EURUSD",
    ]  # fmt: skip
    assert TAREAS["descargar"].descarga and not TAREAS["descargar"].pesada
    with pytest.raises(ErrorPeticion):
        tareas.analizar("descargar", {"fuente": "otra", "simbolo": "EURUSD"})
    with pytest.raises(ErrorPeticion):
        opciones_de(["forja", "descargar"])

    llamadas = []

    def falso(m, raiz, **kw):  # type: ignore[no-untyped-def]
        llamadas.append((m.simbolo, m.fuente, kw["rango_parcial"]))
        kw["progreso"](3, 10)
        return descarga.ResultadoDescarga(
            m.simbolo, m.fuente, "abc", False, 10, "d", "h", "c", 1.0, ["ojo"], {}
        )

    monkeypatch.setattr("cli.datos.descargar_mercado", falso)
    monkeypatch.setenv("FORJA_DATA_STORE", str(tmp_path))
    avances = []
    r = tareas.descargar({"fuente": "dukascopy", "simbolo": "eurusd"}, avances.append)
    assert llamadas == [("EURUSD", "dukascopy", False)]
    assert r["alertas"] == ["ojo"] and r["dataset_id"] == "abc"
    assert [(a.etapa, a.paso, a.pasos) for a in avances] == [("descarga", 3, 10)]
    with pytest.raises(ValueError, match="un mercado"):
        tareas.descargar({"todos": True}, avances.append)
