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
