"""El generador de grafos de la campaña spot en H1 (fase 17, plan §2 y paso 5).

Amplía el de la fase 15 (`core/banco/generador.py`, que monta señales de fichas, a mercado y con
lote fijo) con lo que pide la campaña spot: las entradas de evento del plan §2, el stop y el
objetivo en ATR, la salida por tiempo y el riesgo por stop. Es determinista y no usa IA: los mismos
argumentos dan siempre el mismo grafo, con el mismo id. **El grafo JSON es la única fuente de
verdad**: aquí solo se escribe el grafo; el motor y el generador MQL lo leen tal cual.

**Qué sale.** Por activo, una entrada (familia y variante) × lado × salida:

- Las entradas son **eventos** que se evalúan al cierre de la barra *t*; el motor ejecuta en la
  apertura de *t + 1* (nada de este módulo mira la barra en formación ni el futuro). El lado corto
  es el simétrico del largo: `cruza_abajo` por `cruza_arriba`, `<` por `>`, el mínimo de N barras
  por el máximo, la banda superior por la inferior y los umbrales de RSI reflejados (10 → 90,
  30 → 70).
- Salida `stop_objetivo`: `salida.stop_atr` 2 y `salida.objetivo_atr` 3 (ATR 14). Salida `tiempo`:
  `salida.tiempo` a 24 barras con `salida.stop_atr` 2.
- Riesgo por stop: `riesgo.porcentaje` (el lote sale del % de riesgo y de la distancia al stop).
- **Sin cobertura:** cada grafo lleva una sola orden a mercado, y el motor compila su
  `max_posiciones` en 1 (el valor por defecto; `orden.mercado` no tiene ese parámetro): si hay una
  posición abierta de esa orden, la segunda señal se ignora (el motor la cuenta como
  `maximo_de_posiciones`).
  La exclusión entre el largo y el corto del mismo activo (grafos distintos) la impone la cartera
  como una sola cuenta (paso 6 del plan, ADR-0063), no este módulo.

**El rango asiático** (decisión de Adrián, plan §2): las horas son nuestras y van en **hora del
bróker** por definición (Nueva York + 7, `core/data/tiempo.py`), sin nodo nuevo. El rango es el de
`nivel.rango_sesion` de 02:00 a 09:00 (existe cuando cierra la barra de las 08:00; antes está
vacío) y la ruptura (el cierre cruza el máximo del rango, o el mínimo en el corto) solo cuenta en
barras que abren de 09:00 a 12:00 (`filtro.horario` con el reloj del bróker). El bróker va
a Londres + 2 salvo unas tres semanas al año en que los cambios de horario de EE. UU. y de
Europa no coinciden: esas semanas la ventana va una hora corrida respecto a Londres, y se acepta.
El guard de `generador.py` que exige la zona `servidor` es de las fichas del banco (fase 15) y no
se toca. Con ella, el plan da 13 × 2 × 2 = 52 grafos por activo.
"""

import json
from dataclasses import dataclass, field
from typing import Any, Literal

from core.graph.catalogo import CATALOGO
from core.graph.esquema import Grafo
from core.graph.hash import hash_logica
from core.graph.migrar import cargar

# «ambos» y «regla» son de la campaña en D1 (`generador_d1`): un grafo con las dos órdenes y la
# salida que trae la propia regla. La campaña en H1 solo usa los otros.
Lado = Literal["largo", "corto", "ambos"]
LADOS: tuple[Lado, ...] = ("largo", "corto")
Salida = Literal["stop_objetivo", "tiempo", "regla"]
SALIDAS: tuple[Salida, ...] = ("stop_objetivo", "tiempo")

TEMPORALIDAD = "H1"
ACTIVOS = ("EURUSD", "GBPUSD", "USDJPY", "USDCHF", "USDCAD", "AUDUSD", "NZDUSD", "XAUUSD")
STOP_ATR = 2.0
OBJETIVO_ATR = 3.0
PERIODO_ATR = 14
BARRAS_TIEMPO = 24
# Provisional: el riesgo por componente lo fija el registro previo (plan §4, paso 8).
RIESGO_PCT = 1.0

# Lo que pide el plan (§2) y lo que este generador monta.
ENTRADAS_DEL_PLAN = 13
GRAFOS_POR_ACTIVO_DEL_PLAN = ENTRADAS_DEL_PLAN * len(LADOS) * len(SALIDAS)  # 52
PIEZAS_QUE_FALTAN: dict[str, str] = {}  # todas las entradas del plan se montan


@dataclass(frozen=True)
class Entrada:
    """Una entrada del plan: la familia, su variante y los parámetros con que se monta."""

    familia: str
    variante: str  # texto estable: «10-50», «N20», «k2.0»...
    params: tuple[tuple[str, float], ...]

    @property
    def nombre(self) -> str:
        return f"{self.familia} {self.variante}"

    def p(self, clave: str) -> float:
        return dict(self.params)[clave]


def _e(familia: str, variante: str, **params: float) -> Entrada:
    return Entrada(familia, variante, tuple(params.items()))


ENTRADAS: tuple[Entrada, ...] = (
    _e("cruce_ema", "10-50", rapida=10, lenta=50),
    _e("cruce_ema", "20-100", rapida=20, lenta=100),
    _e("cruce_ema", "50-200", rapida=50, lenta=200),
    _e("canal", "N20", n=20),
    _e("canal", "N55", n=55),
    _e("momento", "N24", n=24),
    _e("momento", "N120", n=120),
    _e("bollinger", "k2.0", k=2.0),
    _e("bollinger", "k2.5", k=2.5),
    _e("rsi", "rsi2-10", periodo=2, umbral=10),
    _e("rsi", "rsi14-30", periodo=14, umbral=30),
    _e("barra_grande", "2.5atr", multiplo=2.5),
    _e("rango_asiatico", "02-09_09-12"),
)
FAMILIAS = tuple(dict.fromkeys(e.familia for e in ENTRADAS))
GRAFOS_POR_ACTIVO = len(ENTRADAS) * len(LADOS) * len(SALIDAS)  # 52


class _Montador:
    """Va añadiendo nodos sin repetir uno idéntico: los mismos nodos dan los mismos ids."""

    def __init__(self) -> None:
        self.nodos: list[dict[str, Any]] = []
        self._claves: dict[str, str] = {}
        self._cuentas: dict[str, int] = {}

    def nodo(
        self, prefijo: str, tipo: str, entradas: dict[str, str] | None = None, **params: Any
    ) -> str:
        nodo: dict[str, Any] = {
            "id": "",
            "tipo": tipo,
            "params": {k: {"valor": v} for k, v in params.items()},
        }
        if entradas:
            nodo["entradas"] = dict(entradas)
        clave = json.dumps({k: v for k, v in nodo.items() if k != "id"}, sort_keys=True)
        if clave in self._claves:
            return self._claves[clave]
        n = self._cuentas.get(prefijo, 0) + 1
        self._cuentas[prefijo] = n
        nodo["id"] = f"{prefijo}{n}"
        self._claves[clave] = nodo["id"]
        self.nodos.append(nodo)
        return str(nodo["id"])

    def cte(self, valor: float) -> str:
        return f"{self.nodo('cte', 'matematica.constante', valor=float(valor))}.valor"

    def cruce(self, lado: Lado, a: str, b: str) -> str:
        tipo = "logica.cruza_arriba" if lado == "largo" else "logica.cruza_abajo"
        return f"{self.nodo('cruce', tipo, {'a': a, 'b': b})}.evento"

    def comparar(self, a: str, b: str, operador: str) -> str:
        return f"{self.nodo('cmp', 'logica.comparar', {'a': a, 'b': b}, operador=operador)}.senal"

    def y(self, a: str, b: str) -> str:
        return f"{self.nodo('y', 'logica.y', {'a': a, 'b': b})}.senal"

    def indicador(self, nombre: str, salida: str = "valor", **params: Any) -> str:
        tipo = f"indicador.{nombre}"
        con_serie = "serie" in CATALOGO.obtener(tipo).entradas  # el ATR no lee una serie
        n = self.nodo(nombre, tipo, {"serie": "precio.close"} if con_serie else None, **params)
        return f"{n}.{salida}"


def _mayor(lado: Lado) -> str:
    """El comparador del lado largo (`>`) o su simétrico (`<`)."""
    return ">" if lado == "largo" else "<"


# --- una función por familia: la señal (un evento al cierre de la barra) -----------------------


def _cruce_ema(c: _Montador, e: Entrada, lado: Lado) -> str:
    rapida = c.indicador("ema", periodo=int(e.p("rapida")))
    lenta = c.indicador("ema", periodo=int(e.p("lenta")))
    return c.cruce(lado, rapida, lenta)


def _canal(c: _Montador, e: Entrada, lado: Lado) -> str:
    """El cierre supera el máximo de las N barras anteriores (en el corto, rompe su mínimo). Es
    un evento: la barra anterior no estaba ya fuera del canal."""
    tipo = "nivel.maximo_n" if lado == "largo" else "nivel.minimo_n"
    extremo = c.nodo("canal", tipo, barras=int(e.p("n")), incluir_actual="no")
    return c.cruce(lado, "precio.close", f"{extremo}.valor")


def _momento(c: _Montador, e: Entrada, lado: Lado) -> str:
    roc = c.indicador("roc", periodo=int(e.p("n")))
    return c.cruce(lado, roc, c.cte(0.0))


def _bollinger(c: _Montador, e: Entrada, lado: Lado) -> str:
    """El cierre vuelve dentro de las bandas tras cerrar fuera por abajo (en el corto, por
    arriba): el cierre cruza de vuelta la banda inferior (la superior en el corto)."""
    salida = "inferior" if lado == "largo" else "superior"
    banda = c.indicador("bollinger", salida, periodo=20, desviaciones=float(e.p("k")))
    return c.cruce(lado, "precio.close", banda)


def _rsi(c: _Montador, e: Entrada, lado: Lado) -> str:
    """El RSI cruza el umbral (10 o 30) hacia arriba con el cierre sobre la SMA(200); en el corto
    el umbral reflejado (90 o 70) hacia abajo con el cierre bajo la SMA(200)."""
    rsi = c.indicador("rsi", periodo=int(e.p("periodo")))
    umbral = e.p("umbral") if lado == "largo" else 100.0 - e.p("umbral")
    cruce = c.cruce(lado, rsi, c.cte(umbral))
    sma = c.indicador("sma", periodo=200)
    return c.y(cruce, c.comparar("precio.close", sma, _mayor(lado)))


def _barra_grande(c: _Montador, e: Entrada, lado: Lado) -> str:
    """La barra tuvo un rango de más de 2,5 ATR(14) y cerró a la baja (en el corto, al alza): se
    entra en la apertura siguiente, contra la barra."""
    rango = f"{c.nodo('rango', 'matematica.operacion', {'a': 'precio.high', 'b': 'precio.low'}, operacion='resta')}.valor"  # noqa: E501
    atr = c.indicador("atr", periodo=PERIODO_ATR)
    umbral = f"{c.nodo('umbral', 'matematica.operacion', {'a': atr, 'b': c.cte(e.p('multiplo'))}, operacion='producto')}.valor"  # noqa: E501
    grande = c.comparar(rango, umbral, ">")
    contra = c.comparar("precio.close", "precio.open", "<" if lado == "largo" else ">")
    return c.y(grande, contra)


def _rango_asiatico(c: _Montador, e: Entrada, lado: Lado) -> str:
    """El cierre supera el máximo del rango de 02:00 a 09:00 del bróker (en el corto, rompe su
    mínimo), solo en barras que abren de 09:00 a 12:00 del bróker. El rango no existe hasta que
    cierra la barra de las 08:00: no mira el futuro."""
    rango = c.nodo(
        "rango", "nivel.rango_sesion",
        desde_hora=2, desde_minuto=0, hasta_hora=9, hasta_minuto=0,
    )  # fmt: skip
    extremo = f"{rango}.{'maximo' if lado == 'largo' else 'minimo'}"
    ventana = c.nodo(
        "horario", "filtro.horario",
        desde_hora=9, desde_minuto=0, hasta_hora=12, hasta_minuto=0, reloj="broker",
    )  # fmt: skip
    return c.y(c.cruce(lado, "precio.close", extremo), f"{ventana}.senal")


_SENALES = {
    "cruce_ema": _cruce_ema,
    "canal": _canal,
    "momento": _momento,
    "bollinger": _bollinger,
    "rsi": _rsi,
    "barra_grande": _barra_grande,
    "rango_asiatico": _rango_asiatico,
}


# --- el grafo ----------------------------------------------------------------------------------


@dataclass
class GrafoSpot:
    """Un grafo generado, con lo que lo identifica."""

    simbolo: str
    entrada: Entrada
    lado: Lado
    salida: Salida
    datos: dict[str, Any]  # el grafo como se escribe, con su id definitivo
    grafo: Grafo  # el mismo, cargado y normalizado
    hash: str  # `hash_logica`
    riesgo_pct: float = RIESGO_PCT
    extra: dict[str, Any] = field(default_factory=dict)

    @property
    def clave(self) -> str:
        """Identifica la combinación en el registro previo: activo, entrada, lado y salida."""
        return f"{self.simbolo}|{self.entrada.nombre}|{self.lado}|{self.salida}"


def _datos(
    e: Entrada, lado: Lado, salida: Salida, simbolo: str, riesgo_pct: float, id_: str
) -> dict[str, Any]:
    c = _Montador()
    senal = _SENALES[e.familia](c, e, lado)
    o = {"orden": "orden"}
    nodos = [
        *c.nodos,
        {"id": "orden", "tipo": "orden.mercado", "entradas": {"senal": senal},
         "params": {"direccion": {"valor": lado}}},
        {"id": "stop", "tipo": "salida.stop_atr", "entradas": o,
         "params": {"multiplo": {"valor": STOP_ATR}, "periodo_atr": {"valor": PERIODO_ATR}}},
    ]  # fmt: skip
    if salida == "stop_objetivo":
        nodos.append(
            {"id": "objetivo", "tipo": "salida.objetivo_atr", "entradas": o,
             "params": {"multiplo": {"valor": OBJETIVO_ATR},
                        "periodo_atr": {"valor": PERIODO_ATR}}}
        )  # fmt: skip
    else:
        nodos.append(
            {"id": "salida_tiempo", "tipo": "salida.tiempo", "entradas": o,
             "params": {"modo": {"valor": "barras"}, "barras": {"valor": BARRAS_TIEMPO}}}
        )  # fmt: skip
    nodos.append(
        {"id": "riesgo", "tipo": "riesgo.porcentaje", "entradas": o,
         "params": {"riesgo_pct": {"valor": float(riesgo_pct)}}}
    )  # fmt: skip
    nota = json.dumps(
        {"familia": e.familia, "variante": e.variante, "lado": lado, "salida": salida,
         "simbolo": simbolo, "plan": "fase 17, §2"},
        ensure_ascii=False, sort_keys=True,
    )  # fmt: skip
    return {
        "schema_version": "1.1",
        "id": id_,
        "nombre": f"Spot H1: {e.nombre} ({lado}, {salida}) {simbolo}",
        "timeframe": TEMPORALIDAD,
        "simbolo_por_defecto": simbolo,
        "nodos": nodos,
        "lienzo": {"notas": [{"id": "spot", "posicion": [0, 0], "texto": nota}]},
    }


def montar(
    entrada: Entrada,
    lado: Lado,
    salida: Salida,
    simbolo: str,
    riesgo_pct: float = RIESGO_PCT,
) -> GrafoSpot:
    """El grafo de una combinación, ya validado (G01-G12). `GrafoInvalido` si no lo es."""
    h = hash_logica(cargar(_datos(entrada, lado, salida, simbolo, riesgo_pct, "spot")))
    datos = _datos(entrada, lado, salida, simbolo, riesgo_pct, f"spot-{h[:16]}")
    grafo = cargar(datos)  # el id sale de la lógica: lógica igual, grafo igual
    return GrafoSpot(simbolo, entrada, lado, salida, datos, grafo, hash_logica(grafo), riesgo_pct)


def generar(simbolo: str, riesgo_pct: float = RIESGO_PCT) -> list[GrafoSpot]:
    """Todos los grafos de un activo, en un orden fijo: entrada, lado, salida."""
    return [
        montar(e, lado, salida, simbolo, riesgo_pct)
        for e in ENTRADAS
        for lado in LADOS
        for salida in SALIDAS
    ]


def generar_todos(
    simbolos: tuple[str, ...] = ACTIVOS, riesgo_pct: float = RIESGO_PCT
) -> list[GrafoSpot]:
    """Los grafos de todos los activos (52 por activo)."""
    return [g for s in simbolos for g in generar(s, riesgo_pct)]
