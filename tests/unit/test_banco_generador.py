"""El generador de grafos de señal del banco (fase 15): un caso conocido por pieza, la prueba de
lookahead, la ejecución por el camino real de señal y el script del índice y el recuento."""

# ruff: noqa: E501
import json
from typing import Any

import numpy as np
import pyarrow as pa
import pytest

from core.banco.ficha import validar_ficha
from core.banco.generador import (
    EXCEPCION_SIN_STOP,
    SUPUESTO_SERVIDOR,
    desfase_fijo,
    evaluar_ficha,
    montar_lado,
    temporalidades_de,
)
from core.data.ficha import fichas_ejemplo
from core.engine.mercado import construir
from core.flujos.binarias import senal_y_direccion
from core.graph.hash import hash_logica
from core.graph.migrar import cargar

NO = {"valor": "no", "motivo": ""}


def ind(nombre: str, **extra: Any) -> dict[str, Any]:
    return {"tipo": "indicador", "nombre": nombre, "en_catalogo": True, **extra}


def px(campo: str, **extra: Any) -> dict[str, Any]:
    return {"tipo": "precio", "campo": campo, **extra}


def cte(v: float, unidad: str = "ninguna") -> dict[str, Any]:
    return {"tipo": "constante", "valor": v, "unidad": unidad}


def cmp(op: str, a: Any, b: Any) -> dict[str, Any]:
    return {"op": op, "a": a, "b": b}


def hora(h: int | None = None, m: int | None = None, zona: str = "servidor") -> dict[str, Any]:
    d: dict[str, Any] = {"tipo": "hora", "zona_horaria": zona}
    if h is not None:
        d["hora"] = h
    if m is not None:
        d["minuto"] = m
    return d


def dia(d: int | None = None, zona: str = "servidor") -> dict[str, Any]:
    return {"tipo": "dia_semana", "zona_horaria": zona, **({"dia": d} if d is not None else {})}


def ficha(arbol: Any = None, corto: Any = None, **extra: Any) -> Any:
    d: dict[str, Any] = {
        "id": "autor__repo.ea-mq5.1a2b3c4d.01", "nombre": "Prueba",
        "descripcion": "Regla de prueba.", "lados_fuente": "ambos" if corto else "largo",
        "entrada_larga": arbol, "entrada_corta": corto, "tipo_senal": "evento",
        "clase_activo": "divisas", "ejecucion": "cierre_barra",
        "rejilla": NO, "martingala": NO, "promedia_a_la_baja": NO, "arbitraje": NO,
        "usa_ticks": NO, "repinta": NO,
        "montable_binaria": {"propuesta": "si"}, "montable_spot": {"propuesta": "si"},
        "fuente": {"repo_id": "autor__repo", "ruta": "ea.mq5", "url": "https://github.com/autor/repo",
                   "licencia": "MIT", "sha256": "a" * 64, "primer_commit": "2024-01-02T10:00:00+01:00",
                   "ultimo_commit": "2025-03-04T10:00:00+01:00",
                   "fecha_publicacion": "2025-03-04T10:00:00+01:00"},
    }  # fmt: skip
    d.update(extra)
    return validar_ficha(d)


def montar(arbol: Any, lado: str = "largo", **extra: Any) -> Any:
    return montar_lado(ficha(arbol, **extra), lado)  # type: ignore[arg-type]


def nodos(m: Any) -> list[dict[str, Any]]:
    assert m.datos is not None, m.faltas
    return list(m.datos["nodos"][:-2])  # sin la orden ni el riesgo


def n(id_: str, tipo: str, entradas: dict[str, str] | None = None, **params: Any) -> dict[str, Any]:
    d: dict[str, Any] = {
        "id": id_,
        "tipo": tipo,
        "params": {k: {"valor": v} for k, v in params.items()},
    }
    if entradas:
        d["entradas"] = entradas
    return d


def senal(m: Any) -> str:
    return str(m.datos["nodos"][-2]["entradas"]["senal"])


EMA10 = ind("ema", parametros={"periodo": 10})
EMA30 = ind("ema", parametros={"periodo": 30})
N_EMA10 = n("ema1", "indicador.ema", {"serie": "precio.close"}, periodo=10)
N_EMA30 = n("ema2", "indicador.ema", {"serie": "precio.close"}, periodo=30)


# --- el caso completo, JSON a JSON --------------------------------------------------------------


def test_cruce_de_emas_grafo_completo() -> None:
    m = montar(cmp("cruza_arriba", EMA10, EMA30))
    assert m.hash is not None and m.grafo is not None
    ident = m.datos["id"]
    assert ident == f"banco-{hash_logica(cargar({**m.datos, 'id': 'banco'}))[:16]}"
    esperado = {
        "schema_version": "1.1",
        "id": ident,
        "nombre": "Banco: Prueba (largo)",
        "timeframe": "M5",
        "nodos": [
            N_EMA10, N_EMA30,
            n("cruce1", "logica.cruza_arriba", {"a": "ema1.valor", "b": "ema2.valor"}),
            n("orden", "orden.mercado", {"senal": "cruce1.evento"}, direccion="largo"),
            n("riesgo", "riesgo.lote_fijo", {"orden": "orden"}, lotes=0.01),
        ],
        "excepcion_sin_stop": EXCEPCION_SIN_STOP,
        "lienzo": {"notas": [{"id": "banco", "posicion": [0, 0], "texto": json.dumps({
            "ficha_id": "autor__repo.ea-mq5.1a2b3c4d.01", "lado": "largo",
            "fuente": {"repo_id": "autor__repo", "ruta": "ea.mq5", "url": "https://github.com/autor/repo", "sha256": "a" * 64},
            "fecha_publicacion": "2025-03-04T10:00:00+01:00", "temporalidades": ["M5", "M15"],
            "supuestos": [],
        }, ensure_ascii=False, sort_keys=True)}]},
    }  # fmt: skip
    assert m.datos == esperado
    assert hash_logica(cargar(esperado)) == m.hash


def test_determinista_y_la_misma_logica_da_el_mismo_grafo() -> None:
    a = montar(cmp("cruza_arriba", EMA10, EMA30))
    b = montar(cmp("cruza_arriba", EMA10, EMA30))
    assert a.datos == b.datos and a.hash == b.hash
    otra = ficha(
        cmp("cruza_arriba", EMA10, EMA30), id="otro__repo.x-mq5.9f9f9f9f.01", nombre="Otro"
    )
    c = montar_lado(otra, "largo")
    assert c.hash == a.hash and c.datos["id"] == a.datos["id"]  # fichas distintas, grafo idéntico
    d = montar(cmp("cruza_arriba", EMA10, ind("ema", parametros={"periodo": 31})))
    assert d.hash != a.hash


# --- operadores -------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("op", "operador"),
    [("mayor", ">"), ("menor", "<"), ("mayor_igual", ">="), ("menor_igual", "<=")],
)
def test_comparaciones(op: str, operador: str) -> None:
    m = montar(cmp(op, ind("rsi", parametros={"periodo": 14}), cte(70)))
    assert nodos(m) == [
        n("rsi1", "indicador.rsi", {"serie": "precio.close"}, periodo=14),
        n("cte1", "matematica.constante", valor=70.0),
        n("cmp1", "logica.comparar", {"a": "rsi1.valor", "b": "cte1.valor"}, operador=operador),
    ]
    assert senal(m) == "cmp1.senal"


def test_cruza_abajo_con_constante() -> None:
    m = montar(cmp("cruza_abajo", ind("rsi", parametros={"periodo": 21}), cte(30)))
    assert nodos(m)[-1] == n("cruce1", "logica.cruza_abajo", {"a": "rsi1.valor", "b": "cte1.valor"})
    assert senal(m) == "cruce1.evento"


def test_y_o_no() -> None:
    a, b, c = (
        cmp("mayor", px("cierre"), px("apertura")),
        cmp("menor", px("cierre"), cte(2)),
        cmp("mayor", px("maximo"), cte(1)),
    )
    m = montar({"op": "y", "args": [a, b, c]})
    assert nodos(m)[-2:] == [
        n("y1", "logica.y", {"a": "cmp1.senal", "b": "cmp2.senal"}),
        n("y2", "logica.y", {"a": "y1.senal", "b": "cmp3.senal"}),
    ]
    assert senal(m) == "y2.senal"
    m = montar({"op": "o", "args": [a, {"op": "no", "arg": b}]})
    assert nodos(m)[-2:] == [
        n("no1", "logica.no", {"a": "cmp2.senal"}),
        n("o1", "logica.o", {"a": "cmp1.senal", "b": "no1.senal"}),
    ]


def test_entre() -> None:
    inclusivo = {
        "op": "entre",
        "valor": ind("rsi", parametros={"periodo": 14}),
        "minimo": cte(30),
        "maximo": cte(70),
    }
    m = montar(inclusivo)
    assert nodos(m)[-1] == n(
        "rango1",
        "logica.dentro_rango",
        {"serie": "rsi1.valor", "bajo": "cte1.valor", "alto": "cte2.valor"},
    )
    m = montar({**inclusivo, "inclusivo": False})
    assert nodos(m)[-3:] == [
        n("cmp1", "logica.comparar", {"a": "rsi1.valor", "b": "cte1.valor"}, operador=">"),
        n("cmp2", "logica.comparar", {"a": "rsi1.valor", "b": "cte2.valor"}, operador="<"),
        n("y1", "logica.y", {"a": "cmp1.senal", "b": "cmp2.senal"}),
    ]


# --- operandos --------------------------------------------------------------------------------


def test_precio_y_desplazamiento() -> None:
    campos = [
        ("apertura", "open"),
        ("maximo", "high"),
        ("minimo", "low"),
        ("cierre", "close"),
        ("medio", "mediano"),
        ("tipico", "tipico"),
    ]
    for campo, puerto in campos:
        m = montar(cmp("mayor", px(campo), cte(1)))
        assert nodos(m)[-1]["entradas"]["a"] == f"precio.{puerto}"
    m = montar(cmp("mayor", px("cierre", desplazamiento=2), px("apertura", desplazamiento=1)))
    assert nodos(m) == [
        n("hace1", "logica.hace_n", {"serie": "precio.close"}, barras=2),
        n("hace2", "logica.hace_n", {"serie": "precio.open"}, barras=1),
        n("cmp1", "logica.comparar", {"a": "hace1.valor", "b": "hace2.valor"}, operador=">"),
    ]


def test_indicador_con_salida_y_desplazamiento() -> None:
    m = montar(
        cmp(
            "mayor",
            ind(
                "macd",
                parametros={"rapida": 12, "lenta": 26, "senal": 9},
                salida="histograma",
                desplazamiento=2,
            ),
            cte(0),
        )
    )
    assert nodos(m)[:2] == [
        n("macd1", "indicador.macd", {"serie": "precio.close"}, rapida=12, lenta=26, senal=9),
        n("hace1", "logica.hace_n", {"serie": "macd1.histograma"}, barras=2),
    ]
    # un indicador sin serie de entrada no la lleva; un entero escrito como decimal se acepta
    m = montar(cmp("mayor", ind("atr", parametros={"periodo": 14.0}), cte(0.001)))
    assert nodos(m)[0] == n("atr1", "indicador.atr", periodo=14)


def test_temporalidad_propia_de_un_precio() -> None:
    m = montar(cmp("mayor", px("cierre", temporalidad="H1"), px("apertura", temporalidad="H1")))
    assert nodos(m) == [
        n("tf1", "datos.otro_timeframe", timeframe="H1", precio="bid"),
        n("cmp1", "logica.comparar", {"a": "tf1.close", "b": "tf1.open"}, operador=">"),
    ]
    m = montar(cmp("mayor", px("tipico", temporalidad="H4"), cte(1)))
    assert [x["tipo"] for x in nodos(m)][:3] == [
        "datos.otro_timeframe",
        "matematica.operacion",
        "matematica.operacion",
    ]
    # la propia de la regla no se toca; otra que no sea una superior soportada, falta
    m = montar(cmp("mayor", px("cierre", temporalidad="M15"), cte(1)), temporalidad="M15")
    assert nodos(m)[0] == n("cte1", "matematica.constante", valor=1.0)
    assert montar(cmp("mayor", px("cierre", temporalidad="M15"), cte(1))).faltas == [
        "precio:temporalidad propia M15"
    ]


def test_constantes() -> None:
    assert montar(cmp("mayor", px("cierre"), cte(1.1234, "precio"))).montado
    for unidad in ("pips", "puntos", "porcentaje"):
        m = montar(cmp("mayor", px("cierre"), cte(5, unidad)))
        assert not m.montado and m.faltas == [f"constante:unidad {unidad}"]


def test_aritmetica() -> None:
    a = {"tipo": "resta", "a": px("maximo"), "b": px("minimo")}
    b = {
        "tipo": "cociente",
        "a": {"tipo": "producto", "a": px("cierre"), "b": cte(2)},
        "b": {"tipo": "suma", "a": px("medio"), "b": cte(1)},
    }
    m = montar(cmp("mayor", a, b))
    assert nodos(m) == [
        n(
            "op1",
            "matematica.operacion",
            {"a": "precio.high", "b": "precio.low"},
            operacion="resta",
        ),
        n("cte1", "matematica.constante", valor=2.0),
        n(
            "op2",
            "matematica.operacion",
            {"a": "precio.close", "b": "cte1.valor"},
            operacion="producto",
        ),
        n("cte2", "matematica.constante", valor=1.0),
        n(
            "op3",
            "matematica.operacion",
            {"a": "precio.mediano", "b": "cte2.valor"},
            operacion="suma",
        ),
        n(
            "op4",
            "matematica.operacion",
            {"a": "op2.valor", "b": "op3.valor"},
            operacion="division",
        ),
        n("cmp1", "logica.comparar", {"a": "op1.valor", "b": "op4.valor"}, operador=">"),
    ]


def test_maximo_y_minimo_de_n_barras() -> None:
    def con(k: int) -> Any:
        return montar(
            cmp(
                "mayor",
                px("cierre"),
                {"tipo": "maximo_n", "serie": px("maximo"), "n": 20, "desplazamiento": k},
            )
        )

    assert nodos(con(0))[0] == n("max1", "nivel.maximo_n", barras=20, incluir_actual="si")
    assert nodos(con(1))[0] == n("max1", "nivel.maximo_n", barras=20, incluir_actual="no")
    assert nodos(con(3))[:2] == [
        n("max1", "nivel.maximo_n", barras=20, incluir_actual="no"),
        n("hace1", "logica.hace_n", {"serie": "max1.valor"}, barras=2),
    ]
    m = montar(
        cmp(
            "menor",
            px("cierre"),
            {"tipo": "minimo_n", "serie": px("minimo"), "n": 4, "desplazamiento": 1},
        )
    )
    assert nodos(m)[0] == n("min1", "nivel.minimo_n", barras=4, incluir_actual="no")
    m = montar(cmp("menor", px("cierre"), {"tipo": "minimo_n", "serie": px("cierre"), "n": 4}))
    assert m.faltas == ["minimo_n:serie distinta del minimo del precio"]


# --- la hora y el día ---------------------------------------------------------------------------


def horario(m: Any) -> dict[str, Any]:
    return {k: v["valor"] for k, v in nodos(m)[0]["params"].items()}


def test_hora_de_servidor_es_el_reloj_broker() -> None:
    m = montar(cmp("mayor_igual", hora(), hora(8, 30)))
    assert nodos(m) == [
        n(
            "horario1",
            "filtro.horario",
            desde_hora=8,
            desde_minuto=30,
            hasta_hora=24,
            hasta_minuto=0,
            reloj="broker",
        )
    ]
    assert m.supuestos == [SUPUESTO_SERVIDOR]
    assert "hora de servidor" in m.datos["lienzo"]["notas"][0]["texto"]
    assert horario(montar(cmp("menor", hora(), hora(8)))) == dict(
        desde_hora=0, desde_minuto=0, hasta_hora=8, hasta_minuto=0, reloj="broker"
    )
    assert horario(montar(cmp("mayor", hora(), hora(8)))) == dict(
        desde_hora=8, desde_minuto=1, hasta_hora=24, hasta_minuto=0, reloj="broker"
    )
    assert horario(montar(cmp("menor_igual", hora(), hora(8)))) == dict(
        desde_hora=0, desde_minuto=0, hasta_hora=8, hasta_minuto=1, reloj="broker"
    )
    # constante op reloj: se da la vuelta (8 <= hora es hora >= 8)
    assert horario(montar(cmp("menor_igual", hora(8), hora()))) == dict(
        desde_hora=8, desde_minuto=0, hasta_hora=24, hasta_minuto=0, reloj="broker"
    )


def test_hora_entre_y_zonas() -> None:
    def entre(zona: str, a: tuple[int, int], b: tuple[int, int], inclusivo: bool = True) -> Any:
        return montar(
            {
                "op": "entre",
                "valor": hora(zona=zona),
                "minimo": hora(*a, zona=zona),
                "maximo": hora(*b, zona=zona),
                "inclusivo": inclusivo,
            }
        )

    assert horario(entre("servidor", (8, 0), (17, 0))) == dict(
        desde_hora=8, desde_minuto=0, hasta_hora=17, hasta_minuto=1, reloj="broker"
    )
    assert horario(entre("servidor", (8, 0), (17, 0), False)) == dict(
        desde_hora=8, desde_minuto=1, hasta_hora=17, hasta_minuto=0, reloj="broker"
    )
    assert horario(entre("utc", (7, 0), (9, 0)))["reloj"] == "utc"
    assert horario(entre("America/New_York", (9, 30), (16, 0)))["reloj"] == "nueva_york"
    assert horario(entre("Europe/London", (8, 0), (9, 0)))["reloj"] == "londres"
    assert horario(entre("Europe/Madrid", (8, 0), (9, 0)))["reloj"] == "madrid"
    # un desfase fijo se pasa a UTC: Etc/GMT+5 es UTC-5, 08:00-09:00 allí son 13:00-14:01 UTC
    assert horario(entre("Etc/GMT+5", (8, 0), (9, 0))) == dict(
        desde_hora=13, desde_minuto=0, hasta_hora=14, hasta_minuto=1, reloj="utc"
    )
    assert horario(entre("Etc/GMT+5", (22, 0), (23, 59))) == dict(
        desde_hora=3, desde_minuto=0, hasta_hora=5, hasta_minuto=0, reloj="utc"
    )
    cruza = horario(entre("servidor", (22, 0), (2, 0)))  # cruza la medianoche
    assert (cruza["desde_hora"], cruza["hasta_hora"], cruza["hasta_minuto"]) == (22, 2, 1)
    assert (
        desfase_fijo("Etc/GMT+5") == -300
        and desfase_fijo("Asia/Tokyo") == 540
        and desfase_fijo("Europe/Berlin") is None
    )


@pytest.mark.parametrize(
    ("zona", "pieza"),
    [("local_pc", "hora:zona local_pc"), ("desconocida", "hora:zona desconocida"),
     ("Europe/Berlin", "hora:zona Europe/Berlin con cambio de horario sin reloj en Forja")],
)  # fmt: skip
def test_hora_que_no_se_monta(zona: str, pieza: str) -> None:
    m = montar(cmp("mayor_igual", hora(zona=zona), hora(8, zona=zona)))
    assert not m.montado and m.faltas == [pieza]


def test_hora_mal_usada() -> None:
    assert montar(cmp("cruza_arriba", hora(), hora(8))).faltas == [
        "hora:cruce con la hora o el día de la barra"
    ]
    assert montar(cmp("mayor", hora(), cte(8))).faltas == [
        "hora:comparación que no es la hora de la barra con una hora fija"
    ]
    assert montar(cmp("mayor", hora(zona="utc"), hora(8))).faltas == [
        "hora:zonas distintas en la misma comparación"
    ]
    assert montar(cmp("mayor_igual", hora(), hora(0))).faltas == [
        "hora:intervalo vacío o de todo el día"
    ]
    suma = {"tipo": "suma", "a": hora(), "b": cte(1)}
    assert (
        "hora:operando fuera de una comparación con la hora de la barra"
        in montar(cmp("mayor", suma, cte(1))).faltas
    )


def test_dia_de_la_semana() -> None:
    def calendario(m: Any) -> tuple[Any, Any]:
        p = nodos(m)[0]["params"]
        return p["desde"]["valor"], p["hasta"]["valor"]

    m = montar(cmp("mayor_igual", dia(), dia(5)))
    assert nodos(m) == [
        n("dia1", "filtro.calendario", campo="dia_semana", desde=4, hasta=6, barra="esta")
    ]  # viernes a domingo
    assert calendario(montar(cmp("menor", dia(), dia(3)))) == (0, 1)  # lunes y martes
    assert calendario(
        montar({"op": "entre", "valor": dia(), "minimo": dia(2), "maximo": dia(4)})
    ) == (1, 3)
    assert montar(cmp("mayor", dia(zona="utc"), dia(5, "utc"))).faltas == ["dia_semana:zona utc"]
    assert montar(cmp("mayor_igual", dia(), dia(1))).faltas == [
        "dia_semana:intervalo vacío o de toda la semana"
    ]


# --- lo que falta ------------------------------------------------------------------------------


def test_lo_que_falta_se_cuenta_y_no_se_sustituye() -> None:
    arbol = {"op": "y", "args": [
        cmp("mayor", ind("TSI_CD", en_catalogo=False, salida="linea"), cte(0)),
        cmp("mayor", ind("bollinger", parametros={"periodo": 20}, salida="medio"), cte(1)),
        cmp("mayor", ind("sma"), cte(1)),
        cmp("mayor", ind("rsi", parametros={"periodos": 14}), cte(1)),
        cmp("mayor", ind("bollinger"), cte(1)),
        cmp("mayor", ind("supertrend", salida="alcista"), cte(1)),
        cmp("mayor", ind("ema", parametros={"periodo": 20}, temporalidad="H1"), cte(1)),
        cmp("mayor", ind("rsi", parametros={"periodo": "catorce"}), cte(1)),
        cmp("mayor", ind("rsi", parametros={"periodo": 14}, temporalidad="M1"), cte(1)),
    ]}  # fmt: skip
    m = montar(arbol)
    assert not m.montado and m.datos is None and m.grafo is None
    assert m.faltas == [
        "indicador:TSI_CD",
        "salida:bollinger.medio no existe",
        "parametro:sma.periodo sin valor",
        "parametro:rsi.periodos no existe",
        "salida:bollinger sin elegir (superior, media, inferior)",
        "salida:supertrend.alcista es senal, no una serie",
        "indicador_en_otra_temporalidad:ema@H1",
        "parametro:rsi.periodo con valor no válido",
        "indicador:rsi:temporalidad propia M1",
    ]


def test_rango_de_sesion_solo_en_hora_de_servidor() -> None:
    rango = ind("rango_sesion", parametros={"desde_hora": 2, "hasta_hora": 3}, salida="maximo")
    arbol = cmp("mayor", px("cierre"), rango)
    assert montar(arbol, zona_horaria="servidor").montado
    assert montar(arbol, zona_horaria="utc").faltas == ["rango_sesion:zona utc"]
    assert montar(arbol).faltas == ["rango_sesion:zona sin zona"]


# --- qué fichas entran --------------------------------------------------------------------------


def test_temporalidades() -> None:
    arbol = cmp("mayor", px("cierre"), cte(1))
    assert temporalidades_de(ficha(arbol)) == ["M5", "M15"]
    assert temporalidades_de(ficha(arbol, temporalidad="M5")) == ["M5"]
    assert temporalidades_de(ficha(arbol, temporalidad="H1")) is None
    ev = evaluar_ficha(ficha(arbol, temporalidad="H1"))
    assert ev.estado == "fuera" and ev.causa == "temporalidad:H1"
    assert montar(arbol, temporalidad="M15").datos["timeframe"] == "M15"


NO_MONTABLE = {"propuesta": "no", "falta": "x"}


def test_que_fichas_entran() -> None:
    arbol = cmp("mayor", px("cierre"), cte(1))
    assert evaluar_ficha(ficha(arbol)).estado == "montable"
    ev = evaluar_ficha(
        ficha(
            arbol,
            ambiguedades=["no está claro"],
            montable_binaria=NO_MONTABLE,
            montable_spot=NO_MONTABLE,
        )
    )
    assert (ev.estado, ev.causa) == ("fuera", "ambiguedad")
    ev = evaluar_ficha(
        ficha(
            arbol,
            ejecucion="orden_pendiente",
            montable_binaria=NO_MONTABLE,
            montable_spot=NO_MONTABLE,
        )
    )
    assert ev.causa == "orden_pendiente"
    ev = evaluar_ficha(
        ficha(
            arbol,
            usa_ticks={"valor": "si", "motivo": "ticks"},
            montable_binaria=NO_MONTABLE,
            montable_spot=NO_MONTABLE,
        )
    )
    assert ev.causa == "marca:usa_ticks"
    ev = evaluar_ficha(
        ficha(None, tipo_senal=None, montable_binaria=NO_MONTABLE, montable_spot=NO_MONTABLE)
    )
    assert ev.causa == "sin_arbol"
    # la rejilla y la martingala no bloquean una binaria
    assert (
        evaluar_ficha(
            ficha(arbol, rejilla={"valor": "si", "motivo": "rejilla"}, montable_spot=NO_MONTABLE)
        ).estado
        == "montable"
    )
    # sin decisión manda la propuesta: duda queda fuera pero contada aparte; una decisión manda sobre la propuesta
    duda = evaluar_ficha(ficha(arbol, montable_binaria={"propuesta": "duda", "falta": "revisar"}))
    assert (duda.estado, duda.causa) == ("duda", "propuesta:duda")
    decidida = {
        "propuesta": "duda",
        "falta": "revisar",
        "decision": "si",
        "decidido_por": "principal",
    }
    assert evaluar_ficha(ficha(arbol, montable_binaria=decidida)).estado == "montable"
    ev = evaluar_ficha(ficha(arbol, montable_binaria={**decidida, "decision": "no"}))
    assert (ev.estado, ev.causa) == ("fuera", "decision:no")
    assert evaluar_ficha(ficha(arbol, montable_binaria=NO_MONTABLE)).causa == "propuesta:no"
    # un lado que no se monta no impide el otro; sin ningún lado montable cae por la pieza
    mixta = evaluar_ficha(ficha(arbol, corto=cmp("mayor", ind("TSI", en_catalogo=False), cte(1))))
    assert (
        mixta.estado == "montable"
        and mixta.lados["largo"].montado
        and not mixta.lados["corto"].montado
    )
    caida = evaluar_ficha(ficha(cmp("mayor", ind("TSI", en_catalogo=False), cte(1))))
    assert (caida.estado, caida.causa) == ("fuera", "pieza_falta")


# --- ejecutar los grafos generados ---------------------------------------------------------------

M15 = 15 * 60 * 10**9
T0 = 1_704_672_000 * 10**9  # lunes 2024-01-08 00:00 UTC (invierno: el servidor va a UTC+2)


def _tabla(n_barras: int = 96 * 12) -> pa.Table:
    rng = np.random.Generator(np.random.PCG64(99))
    c = 2000 + np.cumsum(rng.normal(0, 1.5, n_barras))
    o = np.r_[c[0], c[:-1]]
    r = np.abs(rng.normal(0, 1.0, n_barras))
    h, lo = np.maximum(o, c) + r, np.minimum(o, c) - r
    sp = 0.2 + np.abs(rng.normal(0, 0.05, n_barras))
    return pa.table({
        "ts": T0 + np.arange(n_barras) * M15, "open": o, "high": h, "low": lo, "close": c,
        "ask_open": o + sp, "ask_high": h + sp, "ask_low": lo + sp, "ask_close": c + sp,
        "tick_volume": np.ones(n_barras),
    })  # fmt: skip


FICHA_SIMBOLO = fichas_ejemplo()["XAUUSD"]
TABLA = _tabla()


def _mercado(tabla: pa.Table = TABLA) -> Any:
    return construir(tabla, "M15", "M15", FICHA_SIMBOLO)  # quita los fines de semana del bróker


def _senal(m: Any, tabla: pa.Table = TABLA) -> tuple[np.ndarray, int]:
    return senal_y_direccion(m.grafo, _mercado(tabla))


CASOS = {
    "cruce": cmp("cruza_arriba", ind("ema", parametros={"periodo": 5}), ind("ema", parametros={"periodo": 20}, desplazamiento=1)),
    "rsi_hora": {"op": "y", "args": [
        cmp("menor", ind("rsi", parametros={"periodo": 7}, desplazamiento=2), cte(55)),
        cmp("mayor_igual", hora(), hora(6, 0)),
        cmp("mayor", px("cierre"), {"tipo": "maximo_n", "serie": px("maximo"), "n": 5, "desplazamiento": 1}),
    ]},
    "rango_entre": {"op": "o", "args": [
        {"op": "entre", "valor": px("cierre", desplazamiento=1), "minimo": ind("bollinger", parametros={"periodo": 20}, salida="inferior"), "maximo": ind("bollinger", parametros={"periodo": 20}, salida="media")},
        {"op": "no", "arg": cmp("menor", {"tipo": "resta", "a": px("maximo"), "b": px("minimo")}, cte(0.8, "precio"))},
    ]},
}  # fmt: skip


@pytest.mark.parametrize("caso", sorted(CASOS))
def test_los_grafos_generados_se_ejecutan_por_el_camino_real(caso: str) -> None:
    for lado, d in (("largo", 1), ("corto", -1)):
        m = montar_lado(
            ficha(None, corto=CASOS[caso]) if lado == "corto" else ficha(CASOS[caso]), lado
        )  # type: ignore[arg-type]
        assert m.montado, m.faltas
        s, direccion = _senal(m)
        assert direccion == d and s.dtype == bool and len(s) == _mercado().barra.n
        assert 0 < s.sum() < len(s)  # se enciende alguna vez y no siempre


@pytest.mark.parametrize("caso", sorted(CASOS))
def test_lookahead_del_generador(caso: str) -> None:
    """Con los datos cortados en t, la señal hasta t sale idéntica: el futuro no la cambia."""
    m = montar(CASOS[caso])
    completa, _ = _senal(m)
    ts_completa = _mercado().barra.ts
    for corte in (300, 517, 800, 1100):
        trozo = TABLA.slice(0, corte)
        parcial, _ = _senal(m, trozo)
        ts_parcial = _mercado(trozo).barra.ts
        k = len(ts_parcial)
        assert np.array_equal(ts_parcial, ts_completa[:k])
        assert np.array_equal(parcial, completa[:k]), (caso, corte)


def test_el_desplazamiento_es_la_barra_cerrada() -> None:
    """Desplazamiento 0 es el cierre de la barra de la señal; 1, el de la anterior."""
    close = _mercado().barra.c
    s0, _ = _senal(montar(cmp("mayor", px("cierre"), cte(2000.0))))
    assert np.array_equal(s0, close > 2000.0)
    s1, _ = _senal(montar(cmp("mayor", px("cierre", desplazamiento=1), cte(2000.0))))
    assert np.array_equal(
        s1, np.r_[False, close[:-1] > 2000.0]
    )  # la señal en t usa el cierre de t - 1


def test_la_hora_de_servidor_se_convierte_a_la_zona_de_los_datos() -> None:
    """En enero el servidor va a UTC+2: las 02:00 del servidor son las 00:00 UTC, y las 02:00 a
    02:59 (inclusive) cubren las cuatro barras M15 que abren entre las 00:00 y las 00:45 UTC."""
    ts = _mercado().barra.ts
    esperado = ((ts - T0) // (3600 * 10**9)) % 24 == 0
    ny = "America/New_York"
    servidor = {
        "op": "entre",
        "valor": hora(),
        "minimo": hora(2, 0),
        "maximo": hora(2, 59),
    }
    utc = {
        "op": "entre",
        "valor": hora(zona="utc"),
        "minimo": hora(0, 0, "utc"),
        "maximo": hora(0, 59, "utc"),
    }
    nueva_york = {
        "op": "entre",
        "valor": hora(zona=ny),
        "minimo": hora(19, 0, ny),
        "maximo": hora(19, 59, ny),
    }
    for arbol in (servidor, utc, nueva_york):  # 00:00 UTC = 19:00 de Nueva York en enero
        s, _ = _senal(montar(arbol))
        assert np.array_equal(s, esperado)
