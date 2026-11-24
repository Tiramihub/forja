"""Grafos de Forja para las tres reglas swing de Codex (S01, S02, S03), D1, solo largos.

Las reglas son las del paquete de Codex (`reglas.json`): entrada con la señal al cierre de t y
ejecucion en la apertura de t+1 (como en Forja), stop 2 ATR(14) y caducidad de 10 sesiones.
- S01 «Double 7s»: cierre sobre SMA200 y cierre en el mínimo de los últimos 7 cierres; sale
  cuando el cierre es el máximo de los últimos 7 cierres.
- S02 «RSI(2)»: cierre sobre SMA200 y RSI(2) < 5; sale al cerrar sobre SMA5.
- S03 «IBS»: IBS = (cierre - mínimo)/(máximo - mínimo) <= 0,20; sale en la apertura de la sesión
  siguiente a la entrada (una sesión).
Solo escribe JSON; no ejecuta nada. Reutiliza `_Montador` del repositorio (solo lectura).
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, ".")
from core.banco.generador_spot import _Montador
from core.graph.hash import hash_logica
from core.graph.migrar import cargar

RIESGO_PCT = 1.0
STOP_ATR, PERIODO_ATR, DIAS_MAX = 2.0, 14, 10


def _op(c: _Montador, a: str, b: str, op: str) -> str:
    return f"{c.nodo('op', 'matematica.operacion', {'a': a, 'b': b}, operacion=op)}.valor"


def _hace(c: _Montador, serie: str, n: int) -> str:
    return f"{c.nodo('hace', 'logica.hace_n', {'serie': serie}, barras=n)}.valor"


def _todos(c: _Montador, señales: list[str]) -> str:
    s = señales[0]
    for x in señales[1:]:
        s = c.y(s, x)
    return s


def _entrada_salida(c: _Montador, regla: str) -> tuple[str, str, int | None]:
    cierre = "precio.close"
    if regla == "S01":
        sma = c.indicador("sma", periodo=200)
        minimo = [c.comparar(cierre, _hace(c, cierre, k), "<=") for k in range(1, 7)]
        maximo = [c.comparar(cierre, _hace(c, cierre, k), ">=") for k in range(1, 7)]
        return c.y(c.comparar(cierre, sma, ">"), _todos(c, minimo)), _todos(c, maximo), DIAS_MAX
    if regla == "S02":
        sma200 = c.indicador("sma", periodo=200)
        sma5 = c.indicador("sma", periodo=5)
        rsi = c.indicador("rsi", periodo=2)
        entra = c.y(c.comparar(cierre, sma200, ">"), c.comparar(rsi, c.cte(5.0), "<"))
        return entra, c.comparar(cierre, sma5, ">"), DIAS_MAX
    if regla == "S03":
        ibs = _op(
            c,
            _op(c, cierre, "precio.low", "resta"),
            _op(c, "precio.high", "precio.low", "resta"),
            "division",
        )
        return c.comparar(ibs, c.cte(0.20), "<="), "", 1
    raise ValueError(regla)


NOMBRES = {"S01": "Double 7s largo", "S02": "RSI(2) largo", "S03": "IBS largo"}


def datos(regla: str, simbolo: str) -> dict:
    def armar(id_: str) -> dict:
        c = _Montador()
        entra, sale, dias = _entrada_salida(c, regla)
        o = {"orden": "orden"}
        nodos = [
            {
                "id": "orden",
                "tipo": "orden.mercado",
                "entradas": {"senal": entra},
                "params": {"direccion": {"valor": "largo"}},
            },
            {
                "id": "stop",
                "tipo": "salida.stop_atr",
                "entradas": o,
                "params": {"multiplo": {"valor": STOP_ATR}, "periodo_atr": {"valor": PERIODO_ATR}},
            },
            {
                "id": "dur",
                "tipo": "salida.tiempo",
                "entradas": o,
                "params": {"modo": {"valor": "barras"}, "barras": {"valor": int(dias)}},
            },
            {
                "id": "riesgo",
                "tipo": "riesgo.porcentaje",
                "entradas": o,
                "params": {"riesgo_pct": {"valor": RIESGO_PCT}},
            },
        ]
        if sale:
            nodos.append(
                {
                    "id": "contraria",
                    "tipo": "salida.senal_contraria",
                    "entradas": {**o, "senal": sale},
                    "params": {},
                }
            )
        nota = json.dumps(
            {
                "regla": regla,
                "fuente": "Codex (reglas.json), reescrita para Forja",
                "simbolo": simbolo,
            },
            ensure_ascii=False,
            sort_keys=True,
        )
        return {
            "schema_version": "1.1",
            "id": id_,
            "nombre": f"Codex {regla} {NOMBRES[regla]} {simbolo}",
            "timeframe": "D1",
            "simbolo_por_defecto": simbolo,
            "nodos": [*c.nodos, *nodos],
            "lienzo": {"notas": [{"id": "codex", "posicion": [0, 0], "texto": nota}]},
        }

    hl = hash_logica(cargar(armar("codex")))
    return armar(f"codex-{regla.lower()}-{hl[:12]}")


if __name__ == "__main__":
    salida = Path(sys.argv[1])
    salida.mkdir(parents=True, exist_ok=True)
    for regla in ("S01", "S02", "S03"):
        for s in ("NQ", "ES", "GDAXI", "USA30.IDX"):
            d = datos(regla, s)
            cargar(d)  # valida
            (salida / f"{regla}-{s}.json").write_text(
                json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8"
            )
            print(regla, s, d["id"])
