"""Esquema y validación del grafo v1 (plan de la Fase 0, §1 y pruebas de §7)."""

import copy
import json
from typing import Any

import pytest

from core.graph.catalogo import CATALOGO, Catalogo, EspecParam, TipoNodo
from core.graph.esquema import Grafo, ParamNumerico, ParamOpcion
from core.graph.hash import hash_logica
from core.graph.migrar import GrafoInvalido, cargar, migrar
from core.graph.tipos import TipoPuerto, compatible
from core.graph.validar import validar, validar_datos
from tests.conftest import leer_grafo

# Hash de lógica del grafo de §5 completado. Si cambia, cambió la forma canónica o la
# lógica del fixture: es una ruptura de compatibilidad del registro de pruebas. Cambió una
# vez, en el grafo 1.1 (ADR-0024), al sacar `schema_version` del hash de lógica: desde
# entonces, migrar un grafo no cambia su identidad.
HASH_LOGICA_VALIDO = "c7dd72a5cbfe17403bd93ce353f48582640ea3c027a62df4e54dc548f7b5ae77"


def catalogo_con_repintado() -> Catalogo:
    """Catálogo de prueba con un indicador que repinta y su variante confirmada."""
    catalogo = CATALOGO.copia()
    # La variante confirmada se registra antes que el nodo que repinta.
    for tipo, repinta in (("nivel.zigzag_confirmado", False), ("nivel.zigzag", True)):
        catalogo.registrar(
            TipoNodo(
                tipo=tipo,
                categoria="nivel",
                entradas={"serie": TipoPuerto.SERIE},
                salidas={"valor": TipoPuerto.SERIE},
                repinta=repinta,
                variante_confirmada="nivel.zigzag_confirmado" if repinta else None,
                descripcion="ZigZag de prueba",
            )
        )
    return catalogo


def codigos(datos: dict[str, Any], catalogo: Catalogo = CATALOGO) -> list[str]:
    return [e.codigo for e in validar_datos(datos, catalogo)]


def nodo(datos: dict[str, Any], id_: str) -> dict[str, Any]:
    encontrado: dict[str, Any] = next(n for n in datos["nodos"] if n["id"] == id_)
    return encontrado


# --- test_grafo_valido -------------------------------------------------------------


def test_grafo_valido(grafo_valido: dict[str, Any]) -> None:
    assert validar_datos(grafo_valido) == []
    grafo = cargar(grafo_valido)
    assert isinstance(grafo, Grafo)
    # Estable entre ejecuciones: el valor está fijado en el código, no se recalcula.
    assert hash_logica(grafo) == HASH_LOGICA_VALIDO
    assert hash_logica(cargar(copy.deepcopy(grafo_valido))) == HASH_LOGICA_VALIDO


# --- test_grafo_invalido_* -----------------------------------------------------------


@pytest.mark.parametrize("codigo", [f"G{n:02d}" for n in range(1, 12)])
def test_grafo_invalido_fixture(codigo: str) -> None:
    """Cada fixture inválido da exactamente un error, el suyo."""
    catalogo = catalogo_con_repintado() if codigo == "G11" else CATALOGO
    errores = validar_datos(leer_grafo(f"invalido_{codigo}.json"), catalogo)
    assert [e.codigo for e in errores] == [codigo], errores
    assert errores[0].mensaje


def test_grafo_invalido_g00_estructura(grafo_valido: dict[str, Any]) -> None:
    del grafo_valido["timeframe"]
    assert codigos(grafo_valido) == ["G00"]
    grafo_valido["timeframe"] = "H2"
    assert codigos(grafo_valido) == ["G00"]


def test_grafo_invalido_g00_campo_desconocido(grafo_valido: dict[str, Any]) -> None:
    nodo(grafo_valido, "cruce")["color"] = "rojo"
    assert codigos(grafo_valido) == ["G00"]


def test_grafo_invalido_g00_sin_nodos(grafo_valido: dict[str, Any]) -> None:
    grafo_valido["nodos"] = []
    assert codigos(grafo_valido) == ["G00"]


def test_grafo_invalido_g01_duplicado(grafo_valido: dict[str, Any]) -> None:
    grafo_valido["nodos"].append(copy.deepcopy(nodo(grafo_valido, "ema_lenta")))
    errores = validar_datos(grafo_valido)
    assert [e.codigo for e in errores] == ["G01"]
    assert errores[0].nodo == "ema_lenta"


@pytest.mark.parametrize("id_", ["precio", "tiempo", "mercado"])
def test_grafo_invalido_g01_nombre_de_fuente(grafo_valido: dict[str, Any], id_: str) -> None:
    nodo(grafo_valido, "ema_lenta")["id"] = id_
    nodo(grafo_valido, "cruce")["entradas"]["b"] = id_
    assert "G01" in codigos(grafo_valido)


@pytest.mark.parametrize("id_", ["1ema", "ema-lenta", "_ema", "e" * 42, ""])
def test_grafo_invalido_g01_formato(grafo_valido: dict[str, Any], id_: str) -> None:
    nodo(grafo_valido, "ema_lenta")["id"] = id_
    nodo(grafo_valido, "cruce")["entradas"]["b"] = id_
    assert codigos(grafo_valido) == ["G01"]


def test_grafo_invalido_g02_fuente_como_nodo(grafo_valido: dict[str, Any]) -> None:
    nodo(grafo_valido, "ema_lenta")["tipo"] = "fuente.precio"
    assert codigos(grafo_valido) == ["G02"]


def test_grafo_invalido_g03_entrada_desconocida(grafo_valido: dict[str, Any]) -> None:
    nodo(grafo_valido, "cruce")["entradas"]["c"] = "ema_lenta"
    assert codigos(grafo_valido) == ["G03"]


@pytest.mark.parametrize("ref", ["no_existe", "no_existe.valor", "ema_lenta.histograma", "a.b.c"])
def test_grafo_invalido_g04_referencias(grafo_valido: dict[str, Any], ref: str) -> None:
    nodo(grafo_valido, "cruce")["entradas"]["b"] = ref
    # ema_lenta deja de alimentar a nadie, así que también queda suelta (G07), salvo
    # cuando la referencia apunta a ella.
    errores = codigos(grafo_valido)
    assert errores[0] == "G04"
    assert set(errores) <= {"G04", "G07"}


def test_g04_nodo_sin_salidas(grafo_valido: dict[str, Any]) -> None:
    nodo(grafo_valido, "cruce")["entradas"]["b"] = "riesgo"
    assert codigos(grafo_valido)[0] == "G04"


def test_referencia_explicita_equivale_a_la_por_defecto(grafo_valido: dict[str, Any]) -> None:
    explicito = copy.deepcopy(grafo_valido)
    nodo(explicito, "cruce")["entradas"] = {"a": "ema_rapida.valor", "b": "ema_lenta.valor"}
    assert validar_datos(explicito) == []
    assert hash_logica(cargar(explicito)) == hash_logica(cargar(grafo_valido))


def test_g05_compatibilidad_de_tipos() -> None:
    t = TipoPuerto
    # Igual con igual.
    for tipo in t:
        assert compatible(salida=tipo, entrada=tipo)
    # SENAL y EVENTO se convierten en los dos sentidos.
    assert compatible(salida=t.SENAL, entrada=t.EVENTO)
    assert compatible(salida=t.EVENTO, entrada=t.SENAL)
    # PRECIO es subtipo de SERIE: una entrada SERIE admite PRECIO...
    assert compatible(salida=t.PRECIO, entrada=t.SERIE)
    # ...pero una entrada PRECIO no admite una SERIE cualquiera (un RSI no es un precio).
    assert not compatible(salida=t.SERIE, entrada=t.PRECIO)
    # El resto, exacto.
    assert not compatible(salida=t.ENTERO, entrada=t.SERIE)
    assert not compatible(salida=t.SERIE, entrada=t.SENAL)
    assert not compatible(salida=t.TAMANO, entrada=t.SERIE)
    assert not compatible(salida=t.SENAL, entrada=t.ORDEN)


def test_g05_serie_en_senal(grafo_valido: dict[str, Any]) -> None:
    nodo(grafo_valido, "entrada")["entradas"]["senal"] = "ema_rapida"
    # cruce deja de alimentar la orden y queda suelto, y con él ema_lenta.
    errores = validar_datos(grafo_valido)
    assert [(e.codigo, e.nodo) for e in errores] == [
        ("G05", "entrada"),
        ("G07", "ema_lenta"),
        ("G07", "cruce"),
    ]


def test_g05_oscilador_no_es_precio(grafo_valido: dict[str, Any]) -> None:
    """Una SERIE (p. ej. un RSI) no puede alimentar una entrada PRECIO."""
    catalogo = CATALOGO.copia()
    catalogo.registrar(
        TipoNodo(
            tipo="salida.stop_nivel",
            categoria="salida",
            entradas={"orden": TipoPuerto.ORDEN, "nivel": TipoPuerto.PRECIO},
            es_stop=True,
            descripcion="Stop en un nivel de precio (prueba)",
        )
    )
    stop = nodo(grafo_valido, "stop")
    stop["tipo"] = "salida.stop_nivel"
    stop["params"] = {}
    stop["entradas"]["nivel"] = "ema_lenta"
    assert codigos(grafo_valido, catalogo) == ["G05"]
    stop["entradas"]["nivel"] = "precio.low"
    assert codigos(grafo_valido, catalogo) == []


def test_g06_informa_del_recorrido() -> None:
    errores = validar_datos(leer_grafo("invalido_G06.json"))
    assert "ema_lenta" in errores[0].mensaje
    assert "ema_rapida" in errores[0].mensaje
    assert "->" in errores[0].mensaje


def test_g06_autorreferencia(grafo_valido: dict[str, Any]) -> None:
    nodo(grafo_valido, "ema_rapida")["entradas"]["serie"] = "ema_rapida"
    assert codigos(grafo_valido) == ["G06"]


def test_g08_dos_riesgos(grafo_valido: dict[str, Any]) -> None:
    otro = copy.deepcopy(nodo(grafo_valido, "riesgo"))
    otro["id"] = "riesgo_2"
    grafo_valido["nodos"].append(otro)
    assert codigos(grafo_valido) == ["G08"]


def test_g09_excepcion_explicita(grafo_valido: dict[str, Any]) -> None:
    catalogo = CATALOGO  # riesgo.lote_fijo no necesita stop
    grafo_valido["nodos"] = [n for n in grafo_valido["nodos"] if n["id"] != "stop"]
    riesgo = nodo(grafo_valido, "riesgo")
    riesgo["tipo"] = "riesgo.lote_fijo"
    riesgo["params"] = {"lotes": {"valor": 0.1}}
    grafo_valido["excepcion_sin_stop"] = "   "
    assert codigos(grafo_valido, catalogo) == ["G09"]
    grafo_valido["excepcion_sin_stop"] = "Salida por tiempo a 5 barras; probado en la nota 86."
    assert codigos(grafo_valido, catalogo) == []


def test_g09_riesgo_porcentual_exige_stop(grafo_valido: dict[str, Any]) -> None:
    """El % de riesgo se calcula con la distancia al stop: la excepción no lo exime."""
    grafo_valido["nodos"] = [n for n in grafo_valido["nodos"] if n["id"] != "stop"]
    grafo_valido["excepcion_sin_stop"] = "Salida por tiempo a 5 barras; probado en la nota 86."
    errores = validar_datos(grafo_valido)
    assert [e.codigo for e in errores] == ["G09"]
    assert "riesgo.porcentaje" in errores[0].mensaje


def test_g09_cada_orden_su_stop(grafo_valido: dict[str, Any]) -> None:
    """Un stop de otra orden no cubre a esta."""
    for id_ in ("entrada", "riesgo"):
        n = copy.deepcopy(nodo(grafo_valido, id_))
        n["id"] = f"{id_}_2"
        if id_ == "riesgo":
            n["entradas"]["orden"] = "entrada_2"
        grafo_valido["nodos"].append(n)
    errores = validar_datos(grafo_valido)
    assert [(e.codigo, e.nodo) for e in errores] == [("G09", "entrada_2")]


G10_CASOS: list[tuple[str, str, Any]] = [
    ("ema_rapida", "periodo", {"valor": 20.5}),  # entero pedido por el catálogo
    ("ema_rapida", "periodo", {"valor": 0}),  # fuera del rango del catálogo
    ("ema_rapida", "periodo", {"valor": 20, "min": 0, "max": 100, "paso": 1, "optimizable": True}),
    ("ema_rapida", "periodo", {"valor": 20, "optimizable": True}),  # faltan min/max/paso
    ("ema_rapida", "periodo", {"valor": 22, "min": 5, "max": 100, "paso": 2, "optimizable": True}),
    ("ema_rapida", "periodo", {"valor": 20, "min": 50, "max": 10, "paso": 1, "optimizable": True}),
    ("ema_rapida", "periodo", {"valor": 20, "min": 5, "max": 100, "paso": 0, "optimizable": True}),
    (
        "ema_rapida",
        "periodo",
        {"valor": 20, "min": 5, "max": 100, "paso": 1.5, "optimizable": True},
    ),
    ("ema_rapida", "periodo", {"valor": "veinte"}),  # opción donde va un número
    ("ema_rapida", "suavizado", {"valor": 2}),  # parámetro desconocido
    ("entrada", "direccion", {"valor": "arriba"}),  # opción no permitida
    # «ambos» (OCO) es de las pendientes; a mercado el motor lo ejecutaría como corto
    ("entrada", "direccion", {"valor": "ambos"}),
    ("entrada", "direccion", {"valor": 1}),  # número donde va una opción
    ("stop", "multiplo", {"valor": 2.1, "min": 0.5, "max": 5, "paso": 0.25, "optimizable": True}),
    ("riesgo", "riesgo_pct", {"valor": 150.0}),
]


@pytest.mark.parametrize(("id_", "param", "valor"), G10_CASOS)
def test_g10_parametros(grafo_valido: dict[str, Any], id_: str, param: str, valor: Any) -> None:
    nodo(grafo_valido, id_).setdefault("params", {})[param] = valor
    assert codigos(grafo_valido) == ["G10"]


def test_g10_falta_parametro_sin_defecto(grafo_valido: dict[str, Any]) -> None:
    del nodo(grafo_valido, "stop")["params"]["multiplo"]
    assert codigos(grafo_valido) == ["G10"]


def test_g10_paso_con_tolerancia(grafo_valido: dict[str, Any]) -> None:
    nodo(grafo_valido, "stop")["params"]["multiplo"]["valor"] = 0.5 + 0.25 * 3 + 1e-12
    assert codigos(grafo_valido) == []


def test_g10_param_numerico_problemas() -> None:
    assert ParamNumerico(valor=5, min=1, max=10, paso=1, optimizable=True).problemas() == []
    assert ParamNumerico(valor=11, max=10).problemas()
    assert ParamNumerico(valor=0, min=1).problemas()


def test_param_opcion_y_numerico_se_distinguen(grafo_valido: dict[str, Any]) -> None:
    grafo = Grafo.model_validate(migrar(grafo_valido))
    params = {n.id: n.params for n in grafo.nodos}
    assert isinstance(params["entrada"]["direccion"], ParamOpcion)
    assert isinstance(params["ema_rapida"]["periodo"], ParamNumerico)


def test_bool_no_es_numero(grafo_valido: dict[str, Any]) -> None:
    nodo(grafo_valido, "ema_rapida")["params"]["periodo"] = {"valor": True}
    assert codigos(grafo_valido) == ["G00"]


def test_nan_no_es_numero(grafo_valido: dict[str, Any]) -> None:
    nodo(grafo_valido, "stop")["params"]["multiplo"]["valor"] = float("nan")
    assert codigos(grafo_valido) == ["G00"]


def test_g11_variante_confirmada_valida() -> None:
    datos = leer_grafo("invalido_G11.json")
    nodo(datos, "zigzag")["tipo"] = "nivel.zigzag_confirmado"
    assert codigos(datos, catalogo_con_repintado()) == []


def test_g11_menciona_la_variante() -> None:
    errores = validar_datos(leer_grafo("invalido_G11.json"), catalogo_con_repintado())
    assert "nivel.zigzag_confirmado" in errores[0].mensaje


def test_catalogo_repinta_exige_variante() -> None:
    with pytest.raises(ValueError, match="variante"):
        TipoNodo(
            tipo="nivel.fractal",
            categoria="nivel",
            salidas={"valor": TipoPuerto.SERIE},
            repinta=True,
            descripcion="sin variante",
        )


def test_catalogo_registro_exige_variante_existente() -> None:
    catalogo = CATALOGO.copia()
    with pytest.raises(ValueError, match="variante"):
        catalogo.registrar(
            TipoNodo(
                tipo="nivel.fractal",
                categoria="nivel",
                salidas={"valor": TipoPuerto.SERIE},
                repinta=True,
                variante_confirmada="nivel.fractal_confirmado",
                descripcion="variante no registrada",
            )
        )


def test_catalogo_tipo_y_categoria_coherentes() -> None:
    with pytest.raises(ValueError):
        TipoNodo(tipo="indicador.sma", categoria="logica", descripcion="x")
    with pytest.raises(ValueError):
        EspecParam(tipo="opcion")  # una opción sin opciones
    with pytest.raises(ValueError):
        EspecParam(tipo="int", min=10, max=1)


def test_catalogo_no_admite_duplicados() -> None:
    catalogo = CATALOGO.copia()
    with pytest.raises(ValueError, match="ya registrado"):
        catalogo.registrar(CATALOGO.obtener("indicador.ema"))


def test_catalogo_copia_es_independiente() -> None:
    copia = catalogo_con_repintado()
    assert "nivel.zigzag" in copia.tipos()
    assert "nivel.zigzag" not in CATALOGO.tipos()


def test_catalogo_de_ejemplo() -> None:
    tipos = set(CATALOGO.tipos())
    assert {
        "indicador.ema",
        "logica.cruza_arriba",
        "orden.mercado",
        "salida.stop_atr",
        "riesgo.porcentaje",
        "fuente.precio",
    } <= tipos
    assert CATALOGO.obtener("salida.stop_atr").es_stop
    precio = CATALOGO.fuente("precio")
    assert precio is not None
    assert set(precio.salidas) == {"open", "high", "low", "close", "tipico", "mediano"}
    assert all(p is TipoPuerto.PRECIO for p in precio.salidas.values())
    with pytest.raises(KeyError):
        CATALOGO.obtener("indicador.no_existe")


def test_cargar_lanza_con_todos_los_errores() -> None:
    with pytest.raises(GrafoInvalido) as info:
        cargar(leer_grafo("invalido_G08.json"))
    assert [e.codigo for e in info.value.errores] == ["G08"]
    assert "G08" in str(info.value)


def test_cargar_desde_texto(grafo_valido: dict[str, Any]) -> None:
    assert hash_logica(cargar(json.dumps(grafo_valido))) == HASH_LOGICA_VALIDO


def test_cargar_json_roto() -> None:
    with pytest.raises(GrafoInvalido, match="G00"):
        cargar("{no es json")


def test_cargar_rellena_defectos(grafo_valido: dict[str, Any]) -> None:
    grafo = cargar(grafo_valido)
    stop = next(n for n in grafo.nodos if n.id == "stop")
    assert "periodo_atr" in stop.params
    con_defecto = copy.deepcopy(grafo_valido)
    nodo(con_defecto, "stop")["params"]["periodo_atr"] = {"valor": 14}
    assert hash_logica(cargar(con_defecto)) == HASH_LOGICA_VALIDO


def test_validar_sobre_modelo(grafo_valido: dict[str, Any]) -> None:
    assert validar(Grafo.model_validate(migrar(grafo_valido))) == []


# --- ADR-0024: parámetros de opción optimizables (grafo 1.1) --------------------------


def con_direccion(grafo_valido: dict[str, Any], **param: Any) -> dict[str, Any]:
    d = copy.deepcopy(grafo_valido)
    nodo(d, "entrada")["params"]["direccion"] = param
    return d


def test_opcion_optimizable(grafo_valido: dict[str, Any]) -> None:
    ok = {"valor": "largo", "optimizable": True, "candidatos": ["largo", "corto"]}
    assert validar_datos(con_direccion(grafo_valido, **ok)) == []
    malos = [
        ({"valor": "largo", "optimizable": True}, "necesita candidatos"),
        ({"valor": "largo", "candidatos": ["largo", "corto"]}, "solo tienen sentido"),
        ({"valor": "largo", "optimizable": True, "candidatos": ["largo"]}, "dos candidatos"),
        ({"valor": "largo", "optimizable": True, "candidatos": ["largo", "largo"]}, "repetidos"),
        ({"valor": "largo", "optimizable": True, "candidatos": ["corto", "x"]}, "no está entre"),
        ({"valor": "largo", "optimizable": True, "candidatos": ["largo", "ambos"]}, "ambos"),
    ]
    for param, texto in malos:
        errores = validar_datos(con_direccion(grafo_valido, **param))
        assert [e.codigo for e in errores] == ["G10"], param
        assert texto in errores[0].mensaje, (param, errores[0].mensaje)


def test_opcion_optimizable_en_los_hashes(grafo_valido: dict[str, Any]) -> None:
    """Como en los numéricos: el valor de una opción optimizable cambia la lógica, pero no
    la familia; los candidatos cambian las dos."""
    from core.graph.hash import hash_familia

    def g(valor: str, candidatos: list[str]) -> Any:
        return cargar(
            con_direccion(grafo_valido, valor=valor, optimizable=True, candidatos=candidatos)
        )

    largo, corto = g("largo", ["largo", "corto"]), g("corto", ["largo", "corto"])
    assert hash_logica(largo) != hash_logica(corto)
    assert hash_familia(largo) == hash_familia(corto)
    assert hash_familia(g("corto", ["corto", "largo"])) != hash_familia(corto)
    # Una opción sin optimizar no cambia de hash por existir los campos nuevos.
    assert hash_logica(cargar(grafo_valido)) == HASH_LOGICA_VALIDO
