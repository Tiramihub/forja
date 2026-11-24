"""El generador de grafos de la segunda campaña spot, en D1 (fase 18, plan §2 y §7, ADR-0065).

Monta las **siete hipótesis publicadas** del plan §2, tal como se publicaron (**sin stop añadido**),
con nodos que ya existen: nada de este módulo es un nodo nuevo. Es determinista y no usa IA: los
mismos argumentos dan siempre el mismo grafo con el mismo id. El grafo JSON es la única fuente de
verdad: aquí solo se escribe el grafo. Todas las señales se evalúan al cierre de la barra D1 *t* y
el motor ejecuta en la apertura de *t + 1* (el día del bróker, 17:00 de Nueva York).

| # | Hipótesis | Nodos |
|---|---|---|
| H1 | Momento de 12 meses | `indicador.roc` (252), `filtro.calendario` (`habil_mes` 1) |
| H2 | Momento de 3 meses | los mismos con 63 |
| H3 | Cruce lento 50/200 | `indicador.ema` ×2, `logica.comparar` |
| H4 | Ruptura de 55 días, salida a 20 | `nivel.maximo_n`, `nivel.minimo_n`, `logica.cruza_*` |
| H5 | Ruptura de 20 días, salida a 10 | los mismos |
| H6 | Cambio de mes en índices | `filtro.calendario` (`habil_mes` −1 y 3) |
| H7 | Reversión corta en índices | `indicador.rsi` (2), `indicador.sma` (200), `salida.tiempo` |

**Un grafo por activo e hipótesis.** H1–H5 son de dos lados (largo y corto) y llevan **dos órdenes a
mercado** en el mismo grafo (`orden_largo`, `orden_corto`), cada una con su salida; así una
hipótesis con diez activos tiene diez miembros y cabe en el tope de ADR-0063 (con un grafo por lado
serían veinte). H6 y H7 son solo largos: una orden. Sin cobertura: la orden contraria solo entra
cuando la de este lado ya cerró (la salida se ejecuta antes que la entrada en la misma apertura).

**Cómo se expresa cada regla:**

- **H1/H2.** Largo si el ROC de 252 (63) días es positivo, corto si es negativo, y se revisa el
  **primer día hábil de cada mes** (`habil_mes` de 1 a 1, que se cuenta por calendario: no mira si
  mañana hay barras). La entrada larga es «revisión y ROC > 0»; la salida (señal contraria) es
  «revisión y ROC no es > 0». Fuera de la revisión no se hace nada: con una posición abierta, una
  entrada del mismo lado se ignora (sin cobertura, una sola posición por orden).
- **H3.** Siempre en el mercado: la entrada larga es el estado EMA(50) > EMA(200) y su salida el
  estado contrario (EMA(50) < EMA(200)); el corto, al revés. Al cruzar, el largo sale y el corto
  entra en la misma apertura.
- **H4/H5.** Entra el cierre que **cruza** el máximo de las N barras anteriores (el mínimo, en el
  corto) y sale el cierre que queda por debajo del mínimo de las M barras anteriores (por encima
  del máximo, en el corto): la salida «al tocar el canal contrario», con el cierre.
- **H6.** Largo del último día hábil del mes al tercero del siguiente: se entra tras el cierre del
  día hábil −1 (`habil_mes` de −1 a −1) y se sale tras el cierre del día hábil 3 (de 3 a 3), es
  decir, en la apertura del cuarto. Es la ventana «−1 a 3» del plan con su entrada y su salida.
- **H7.** Largo cuando RSI(2) < 10 con el cierre sobre la SMA(200); sale con RSI(2) > 70
  (`salida.senal_contraria`) o a los 5 días (`salida.tiempo`, 5 barras).

**El tamaño sin stop publicado.** El motor dimensiona por riesgo con la distancia a un stop
(`riesgo.porcentaje` lo exige: «el riesgo por % o por dinero necesita un stop»), y la cuenta de la
cartera también (`Operacion.dist_stop`). Las reglas publicadas no llevan stop, así que cada orden
lleva un `salida.stop_atr` de **`STOP_TAMANO_ATR` × ATR(20)** (50, el máximo que admite el nodo)
que solo sirve de **medida de volatilidad para el tamaño**: está tan lejos (50 ATR de D1: más del
30 % en un par de divisas) que no cierra ninguna operación en el caso normal, y el riesgo de cada
una es proporcional a la volatilidad: cada posición arriesga lo mismo en volatilidad (plan §2). Con
una volatilidad alta puede quedar por debajo de cero (nunca se toca) y el motor lo admite. Si un
movimiento descomunal lo toca cierra la posición, y la medida lo cuenta (`MedidaSpot.n_stops`) y
el informe lo dice. Es lo único que este módulo añade a las reglas, y hay que confirmarlo con
Adrián: el plan decía «sin stop añadido», y sin él el motor no dimensiona.
"""

import json
from dataclasses import dataclass
from typing import Any, Literal

from core.banco.generador_spot import (
    RIESGO_PCT,
    Entrada,
    GrafoSpot,
    Lado,
    _Montador,
)
from core.graph.hash import hash_logica
from core.graph.migrar import cargar

TEMPORALIDAD = "D1"
ACTIVOS_FX = (
    "EURUSD", "GBPUSD", "USDJPY", "USDCHF", "USDCAD", "AUDUSD", "NZDUSD", "EURGBP", "EURJPY",
    "XAUUSD",
)  # fmt: skip
ACTIVOS_INDICES = (
    "ES", "NQ", "USA30.IDX", "GDAXI", "EUS.IDX", "CHE.IDX", "FRA.IDX", "GBR.IDX",
)  # fmt: skip
ACTIVOS = ACTIVOS_FX + ACTIVOS_INDICES
UNIVERSOS: dict[str, tuple[str, ...]] = {"fx": ACTIVOS_FX, "indices": ACTIVOS_INDICES}

PERIODO_ATR = 20
STOP_TAMANO_ATR = (
    50.0  # el máximo del nodo; solo mide la volatilidad para el tamaño (cabecera); no es una salida
)
DIAS_REVISION = 1  # primer día hábil del mes
RSI_ENTRADA, RSI_SALIDA, RSI_PERIODO, SMA_TENDENCIA, DIAS_MAX_H7 = 10, 70, 2, 200, 5
HABIL_ENTRADA_H6, HABIL_SALIDA_H6 = -1, 3

Salida = Literal["regla"]
AMBOS: Lado = "ambos"


@dataclass(frozen=True)
class Hipotesis:
    """Una hipótesis del plan §2: su número, su regla y su universo."""

    id: str  # «H1»...«H7»
    nombre: str
    entrada: Entrada  # familia y variante (la familia es la de `numeros`, para «ya mirada»)
    universo: Literal["fx", "indices"]
    lados: tuple[Lado, ...]
    fuente: str

    @property
    def activos(self) -> tuple[str, ...]:
        return UNIVERSOS[self.universo]


def _e(familia: str, variante: str, **params: float) -> Entrada:
    return Entrada(familia, variante, tuple(params.items()))


HIPOTESIS: tuple[Hipotesis, ...] = (
    Hipotesis("H1", "Momento de 12 meses", _e("momento", "N252", n=252, revision=1), "fx",
              ("largo", "corto"), "Moskowitz, Ooi y Pedersen (2012)"),
    Hipotesis("H2", "Momento de 3 meses", _e("momento", "N63", n=63, revision=1), "fx",
              ("largo", "corto"), "Moskowitz, Ooi y Pedersen (2012)"),
    Hipotesis("H3", "Cruce lento", _e("cruce_ema", "50-200", rapida=50, lenta=200), "fx",
              ("largo", "corto"), "Faith (2003)"),
    Hipotesis("H4", "Ruptura de 55 días", _e("canal", "N55-20", entrada=55, salida=20), "fx",
              ("largo", "corto"), "Reglas tortuga"),
    Hipotesis("H5", "Ruptura de 20 días", _e("canal", "N20-10", entrada=20, salida=10), "fx",
              ("largo", "corto"), "Reglas tortuga"),
    Hipotesis("H6", "Cambio de mes en índices", _e("calendario_mes", "-1a3"), "indices",
              ("largo",), "Ariel (1987); Lakonishok y Smidt (1988)"),
    Hipotesis("H7", "Reversión corta en índices", _e("rsi", "rsi2-10", periodo=2, umbral=10),
              "indices", ("largo",), "Connors y Alvarez (2008)"),
)  # fmt: skip
IDS = tuple(h.id for h in HIPOTESIS)
FAMILIAS = tuple(dict.fromkeys(h.entrada.familia for h in HIPOTESIS))


def hipotesis(id_: str) -> Hipotesis:
    for h in HIPOTESIS:
        if h.id == id_:
            return h
    raise KeyError(f"hipótesis desconocida: {id_}")


# --- las señales de cada hipótesis, por lado -----------------------------------------------------


class _Montaje(_Montador):
    def no(self, a: str) -> str:
        return f"{self.nodo('no', 'logica.no', {'a': a})}.senal"

    def calendario(self, desde: int, hasta: int) -> str:
        n = self.nodo("calendario", "filtro.calendario", campo="habil_mes", desde=desde,
                      hasta=hasta, barra="esta")  # fmt: skip
        return f"{n}.senal"


def _mayor(lado: str) -> str:
    return ">" if lado == "largo" else "<"


def _momento(c: _Montaje, e: Entrada, lado: str) -> tuple[str, str, None]:
    """Revisión mensual: entra el primer día hábil si el ROC tiene el signo del lado; sale, el
    primer día hábil, si ya no lo tiene."""
    roc = c.indicador("roc", periodo=int(e.p("n")))
    revision = c.calendario(DIAS_REVISION, DIAS_REVISION)
    con_signo = c.comparar(roc, c.cte(0.0), _mayor(lado))
    return c.y(revision, con_signo), c.y(revision, c.no(con_signo)), None


def _cruce_ema(c: _Montaje, e: Entrada, lado: str) -> tuple[str, str, None]:
    rapida = c.indicador("ema", periodo=int(e.p("rapida")))
    lenta = c.indicador("ema", periodo=int(e.p("lenta")))
    contrario = "<" if lado == "largo" else ">"
    return c.comparar(rapida, lenta, _mayor(lado)), c.comparar(rapida, lenta, contrario), None


def _canal(c: _Montaje, e: Entrada, lado: str) -> tuple[str, str, None]:
    """Entra el cierre que cruza el máximo de N barras (mínimo, en el corto); sale el cierre que
    pasa al otro lado del canal contrario de M barras."""
    maximo, minimo = "nivel.maximo_n", "nivel.minimo_n"
    t_in, t_out = (maximo, minimo) if lado == "largo" else (minimo, maximo)
    ext_in = c.nodo("canal_entrada", t_in, barras=int(e.p("entrada")), incluir_actual="no")
    ext_out = c.nodo("canal_salida", t_out, barras=int(e.p("salida")), incluir_actual="no")
    entra = c.cruce(lado, "precio.close", f"{ext_in}.valor")  # type: ignore[arg-type]
    sale = c.comparar("precio.close", f"{ext_out}.valor", "<" if lado == "largo" else ">")
    return entra, sale, None


def _calendario_mes(c: _Montaje, e: Entrada, lado: str) -> tuple[str, str, None]:
    return (
        c.calendario(HABIL_ENTRADA_H6, HABIL_ENTRADA_H6),
        c.calendario(HABIL_SALIDA_H6, HABIL_SALIDA_H6),
        None,
    )


def _rsi(c: _Montaje, e: Entrada, lado: str) -> tuple[str, str, int]:
    rsi = c.indicador("rsi", periodo=int(e.p("periodo")))
    sma = c.indicador("sma", periodo=SMA_TENDENCIA)
    entra = c.y(c.comparar(rsi, c.cte(e.p("umbral")), "<"), c.comparar("precio.close", sma, ">"))
    return entra, c.comparar(rsi, c.cte(RSI_SALIDA), ">"), DIAS_MAX_H7


_SENALES = {
    "momento": _momento,
    "cruce_ema": _cruce_ema,
    "canal": _canal,
    "calendario_mes": _calendario_mes,
    "rsi": _rsi,
}


# --- el grafo ------------------------------------------------------------------------------------


def _datos(h: Hipotesis, simbolo: str, riesgo_pct: float, id_: str) -> dict[str, Any]:
    c = _Montaje()
    nodos_orden: list[dict[str, Any]] = []
    for lado in h.lados:
        entra, sale, dias = _SENALES[h.entrada.familia](c, h.entrada, lado)
        sufijo = lado
        o = {"orden": f"orden_{sufijo}"}
        nodos_orden += [
            {"id": f"orden_{sufijo}", "tipo": "orden.mercado", "entradas": {"senal": entra},
             "params": {"direccion": {"valor": lado}}},
            {"id": f"stop_{sufijo}", "tipo": "salida.stop_atr", "entradas": o,
             "params": {"multiplo": {"valor": STOP_TAMANO_ATR},
                        "periodo_atr": {"valor": PERIODO_ATR}}},
            {"id": f"contraria_{sufijo}", "tipo": "salida.senal_contraria",
             "entradas": {**o, "senal": sale}, "params": {}},
        ]  # fmt: skip
        if dias is not None:
            nodos_orden.append(
                {"id": f"tiempo_{sufijo}", "tipo": "salida.tiempo", "entradas": o,
                 "params": {"modo": {"valor": "barras"}, "barras": {"valor": int(dias)}}}
            )  # fmt: skip
        nodos_orden.append(
            {"id": f"riesgo_{sufijo}", "tipo": "riesgo.porcentaje", "entradas": o,
             "params": {"riesgo_pct": {"valor": float(riesgo_pct)}}}
        )  # fmt: skip
    nota = json.dumps(
        {"hipotesis": h.id, "familia": h.entrada.familia, "variante": h.entrada.variante,
         "simbolo": simbolo, "fuente": h.fuente, "plan": "fase 18, §2"},
        ensure_ascii=False, sort_keys=True,
    )  # fmt: skip
    return {
        "schema_version": "1.1",
        "id": id_,
        "nombre": f"Spot D1 {h.id}: {h.nombre} {simbolo}",
        "timeframe": TEMPORALIDAD,
        "simbolo_por_defecto": simbolo,
        "nodos": [*c.nodos, *nodos_orden],
        "lienzo": {"notas": [{"id": "spot", "posicion": [0, 0], "texto": nota}]},
    }


def montar(hip: Hipotesis | str, simbolo: str, riesgo_pct: float = RIESGO_PCT) -> GrafoSpot:
    """El grafo de una hipótesis en un activo, ya validado (G01-G12). `GrafoInvalido` si no lo
    es. Se devuelve como `GrafoSpot` (lo que miden `medida_spot` y la cartera): `entrada` lleva la
    familia y la variante, `lado` es «ambos» en H1–H5 y «largo» en H6 y H7, y `salida` «regla»."""
    h = hipotesis(hip) if isinstance(hip, str) else hip
    if simbolo not in h.activos:
        raise ValueError(f"{simbolo} no es del universo de {h.id} ({h.universo})")
    hl = hash_logica(cargar(_datos(h, simbolo, riesgo_pct, "spot")))
    datos = _datos(h, simbolo, riesgo_pct, f"spotd1-{hl[:16]}")
    grafo = cargar(datos)
    lado: Lado = h.lados[0] if len(h.lados) == 1 else AMBOS
    entrada = Entrada(h.entrada.familia, f"{h.id} {h.entrada.variante}", h.entrada.params)
    return GrafoSpot(
        simbolo,
        entrada,
        lado,
        "regla",
        datos,
        grafo,
        hash_logica(grafo),
        riesgo_pct,
        {"hipotesis": h.id},
    )


def generar(hip: Hipotesis | str, riesgo_pct: float = RIESGO_PCT) -> list[GrafoSpot]:
    """Los grafos de una hipótesis, uno por activo de su universo, en orden fijo."""
    h = hipotesis(hip) if isinstance(hip, str) else hip
    return [montar(h, a, riesgo_pct) for a in h.activos]


def generar_todos(riesgo_pct: float = RIESGO_PCT) -> list[GrafoSpot]:
    return [g for h in HIPOTESIS for g in generar(h, riesgo_pct)]
