"""Estrategias de verdad conocida para calibrar la suite (§14)."""

from typing import Any

from core.data.ficha import FichaSimbolo, fichas_ejemplo
from core.graph.esquema import Grafo
from core.graph.migrar import cargar


def ficha_sintetica() -> FichaSimbolo:
    """Contrato 1 y sin comisión ni swap: los costes son el spread de la serie y el slippage."""
    base = fichas_ejemplo()["XAUUSD"].model_dump()
    base |= {
        "simbolo": "SINT",
        "contrato": 1.0,
        "lote_min": 0.01,
        "lote_paso": 0.01,
        "lote_max": 1000.0,
        "comision_modo": "ninguna",
        "comision": 0.0,
        "swap_modo": "dinero_por_lote",
        "swap_largo": 0.0,
        "swap_corto": 0.0,
        "stops_nivel_min_puntos": 0,
    }
    return FichaSimbolo.model_validate(base)


def opt(valor: float, minimo: float, maximo: float, paso: float) -> dict[str, Any]:
    return {"valor": valor, "min": minimo, "max": maximo, "paso": paso, "optimizable": True}


def fijo(valor: Any) -> dict[str, Any]:
    return {"valor": valor}


def _orden(sufijo: str, senal: str, direccion: str, salidas: list[dict[str, Any]]) -> list[Any]:
    o = f"entrada_{sufijo}"
    nodos: list[dict[str, Any]] = [
        {"id": o, "tipo": "orden.mercado", "entradas": {"senal": senal},
         "params": {"direccion": fijo(direccion)}},
        {"id": f"riesgo_{sufijo}", "tipo": "riesgo.lote_fijo", "entradas": {"orden": o},
         "params": {"lotes": fijo(1.0)}},
    ]  # fmt: skip
    for s in salidas:
        nodos.append({**s, "id": f"{s['id']}_{sufijo}", "entradas": {"orden": o}})
    return nodos


def _grafo(id_: str, nodos: list[dict[str, Any]]) -> Grafo:
    return cargar(
        {"schema_version": "1.0", "id": id_, "nombre": id_, "timeframe": "H1", "nodos": nodos}
    )


def salidas_azar() -> list[dict[str, Any]]:
    return [
        {"id": "stop", "tipo": "salida.stop_fijo",
         "params": {"distancia": opt(1.0, 0.5, 2.0, 0.5), "unidad": fijo("precio")}},
        {"id": "objetivo", "tipo": "salida.objetivo_fijo",
         "params": {"distancia": opt(2.0, 1.0, 4.0, 1.0), "unidad": fijo("precio")}},
        {"id": "tiempo", "tipo": "salida.tiempo",
         "params": {"modo": fijo("barras"), "barras": fijo(24)}},
    ]  # fmt: skip


def azar(semilla: int, lado: str, probabilidad: float = 0.02) -> Grafo:
    """Entradas al azar (nodo `filtro.azar`) con salidas optimizables: no hay ventaja que
    encontrar, y optimizar las salidas no debe fabricarla."""
    nodos: list[dict[str, Any]] = []
    lados = ("largo", "corto") if lado == "ambos" else (lado,)
    for i, direccion in enumerate(lados):
        nodos.append(
            {"id": f"azar_{direccion}", "tipo": "filtro.azar",
             "params": {"probabilidad": fijo(probabilidad), "semilla": fijo(semilla * 2 + i)}}
        )  # fmt: skip
        nodos += _orden(direccion, f"azar_{direccion}", direccion, salidas_azar())
    return _grafo(f"azar-{lado}-{semilla}", nodos)


def ventaja(hora: int = 10, barras: int = 4, lados: tuple[str, ...] = ("largo", "corto")) -> Grafo:
    """Explota la ventaja plantada de `sinteticas.Ventaja`: al cierre de la barra que acaba
    a la `hora` del bróker, entra en la dirección de esa barra y sale por tiempo. Con un
    solo lado, solo ese (para el control de beta)."""
    nodos: list[dict[str, Any]] = [
        {"id": "en_hora", "tipo": "filtro.horario",
         "params": {"desde_hora": fijo(hora - 1), "hasta_hora": fijo(hora)}},
    ]  # fmt: skip
    for lado, nombre, operador in (("largo", "sube", ">"), ("corto", "baja", "<")):
        if lado in lados:
            nodos += [
                {"id": nombre, "tipo": "logica.comparar",
                 "entradas": {"a": "precio.close", "b": "precio.open"},
                 "params": {"operador": fijo(operador)}},
                {"id": f"senal_{lado}", "tipo": "logica.y",
                 "entradas": {"a": nombre, "b": "en_hora"}},
            ]  # fmt: skip
    salidas = [
        {"id": "stop", "tipo": "salida.stop_fijo",
         "params": {"distancia": fijo(3.0), "unidad": fijo("precio")}},
        {"id": "tiempo", "tipo": "salida.tiempo",
         "params": {"modo": fijo("barras"), "barras": opt(barras, 2, 6, 1)}},
    ]  # fmt: skip
    for lado in lados:
        nodos += _orden(lado, f"senal_{lado}", lado, salidas)
    return _grafo("ventaja" if len(lados) == 2 else f"ventaja-{lados[0]}", nodos)


def solo_compras_cruce_ema() -> Grafo:
    """Compra en el cruce de dos medias, sin ventaja propia: en una serie con deriva, gana
    solo por la deriva."""
    nodos: list[dict[str, Any]] = [
        {"id": "rapida", "tipo": "indicador.ema", "entradas": {"serie": "precio.close"},
         "params": {"periodo": opt(20, 10, 30, 5)}},
        {"id": "lenta", "tipo": "indicador.ema", "entradas": {"serie": "precio.close"},
         "params": {"periodo": opt(100, 50, 150, 25)}},
        {"id": "cruce", "tipo": "logica.cruza_arriba", "entradas": {"a": "rapida", "b": "lenta"}},
    ]  # fmt: skip
    salidas = [
        {"id": "stop", "tipo": "salida.stop_fijo",
         "params": {"distancia": fijo(3.0), "unidad": fijo("precio")}},
        {"id": "tiempo", "tipo": "salida.tiempo",
         "params": {"modo": fijo("barras"), "barras": fijo(48)}},
    ]  # fmt: skip
    nodos += _orden("largo", "cruce", "largo", salidas)
    return _grafo("deriva", nodos)


def muchos_parametros() -> Grafo:
    """Diez parámetros optimizables (seis de la entrada y las dos salidas de cada lado) y
    ninguna ventaja: optimizada a fondo sobre un paseo aleatorio, la suite debe verla Frágil
    o Rechazada."""
    nodos: list[dict[str, Any]] = [
        {"id": "rapida", "tipo": "indicador.ema", "entradas": {"serie": "precio.close"},
         "params": {"periodo": opt(20, 5, 50, 5)}},
        {"id": "lenta", "tipo": "indicador.ema", "entradas": {"serie": "precio.close"},
         "params": {"periodo": opt(100, 60, 200, 20)}},
        {"id": "rsi", "tipo": "indicador.rsi", "entradas": {"serie": "precio.close"},
         "params": {"periodo": opt(15, 5, 30, 5)}},
        {"id": "umbral", "tipo": "matematica.constante", "params": {"valor": opt(50, 30, 70, 5)}},
        {"id": "cien", "tipo": "matematica.constante", "params": {"valor": fijo(100)}},
        {"id": "umbral_corto", "tipo": "matematica.operacion",
         "entradas": {"a": "cien", "b": "umbral"}, "params": {"operacion": fijo("resta")}},
        {"id": "en_hora", "tipo": "filtro.horario",
         "params": {"desde_hora": opt(6, 0, 12, 1), "hasta_hora": opt(18, 12, 24, 1)}},
        {"id": "arriba", "tipo": "logica.comparar", "entradas": {"a": "rapida", "b": "lenta"},
         "params": {"operador": fijo(">")}},
        {"id": "abajo", "tipo": "logica.comparar", "entradas": {"a": "rapida", "b": "lenta"},
         "params": {"operador": fijo("<")}},
        {"id": "fuerte", "tipo": "logica.comparar", "entradas": {"a": "rsi", "b": "umbral"},
         "params": {"operador": fijo(">")}},
        {"id": "debil", "tipo": "logica.comparar", "entradas": {"a": "rsi", "b": "umbral_corto"},
         "params": {"operador": fijo("<")}},
        {"id": "l1", "tipo": "logica.y", "entradas": {"a": "arriba", "b": "fuerte"}},
        {"id": "senal_largo", "tipo": "logica.y", "entradas": {"a": "l1", "b": "en_hora"}},
        {"id": "c1", "tipo": "logica.y", "entradas": {"a": "abajo", "b": "debil"}},
        {"id": "senal_corto", "tipo": "logica.y", "entradas": {"a": "c1", "b": "en_hora"}},
    ]  # fmt: skip
    salidas = [
        {"id": "stop", "tipo": "salida.stop_fijo",
         "params": {"distancia": opt(1.5, 0.5, 3.0, 0.5), "unidad": fijo("precio")}},
        {"id": "objetivo", "tipo": "salida.objetivo_fijo",
         "params": {"distancia": opt(2.0, 0.5, 5.0, 0.5), "unidad": fijo("precio")}},
    ]  # fmt: skip
    nodos += _orden("largo", "senal_largo", "largo", salidas)
    nodos += _orden("corto", "senal_corto", "corto", salidas)
    return _grafo("muchos", nodos)
