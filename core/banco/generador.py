"""El generador de grafos de señal del banco de reglas (fase 15, plan §3; ADR-0061).

Convierte la entrada de cada lado de una ficha en un grafo de Forja con **una sola orden** de ese
lado, a mercado, cuya señal es el árbol de condición de la ficha. Nada más: ni stop, ni objetivo,
ni salida de la ficha (una binaria solo usa la señal; el grafo lleva `excepcion_sin_stop`, como el
resto de reglas que mide `forja binaria`, y un riesgo de lote fijo para cumplir G08). Es
determinista y no usa IA: la misma ficha da siempre el mismo grafo, con los mismos ids.

**Una función por pieza.** Cada operador y cada operando del vocabulario de la ficha tiene la suya
(`_op_*`, `_cond_*`). Lo que el catálogo de nodos no puede expresar **no se fuerza ni se sustituye
por algo parecido**: se anota como pieza que falta (`Montaje.faltas`) y el lado no se monta. Las
piezas se nombran `tipo:detalle` (`indicador:TSI_CD`, `hora:zona local_pc`...) para poder contarlas.

**Cómo se lee el tiempo** (el motor decide al cierre de la barra *t* y entra en la apertura de
*t + 1*):
- `desplazamiento` 0 de la ficha es la barra recién cerrada, el valor de la serie en *t*;
  `desplazamiento` *k*, `logica.hace_n(barras=k)`: el valor en *t − k*. Nunca se mira la barra en
  formación ni el futuro.
- `cruza_arriba` / `cruza_abajo` son los nodos `logica.cruza_*`: la diferencia pasa de ≤ 0 a > 0
  entre *t − 1* y *t*, que es la definición de la ficha.
- Una `hora` o un `dia_semana` sin valor es el reloj de la barra de la señal (su apertura): se
  traduce a `filtro.horario` y `filtro.calendario` con `barra: esta`.

**Horas** (decisión de quien coordina, ficha del grafo y recuento): los datos de Forja guardan
`ts` en UTC. Una hora en zona `servidor` se interpreta como la de un servidor MetaTrader habitual
(EET: UTC+2 en invierno y UTC+3 en verano, con el cambio de horario de EE. UU.), que es el reloj
`broker` de Forja (NY+7); `utc` y los nombres IANA se convierten exactamente: con el reloj
correspondiente si Forja lo tiene (`utc`, Nueva York, Londres, Madrid) o, si la zona tiene un
desfase fijo en todo el periodo de los datos, desplazando las horas a UTC. `local_pc` y
`desconocida` no se montan, ni una zona con cambio de horario que Forja no tiene como reloj.

**Precio.** Todo sale del precio bid, como el gráfico de MetaTrader y como los parámetros por
defecto del catálogo; el contrato binario mide después sobre el precio medio.
"""

import json
import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Literal
from zoneinfo import ZoneInfo

from core.banco.ficha import (
    CampoPrecio,
    CondComparacion,
    CondEntre,
    CondLogica,
    CondNo,
    Ficha,
    OpAritmetica,
    OpConstante,
    OpDiaSemana,
    OpExtremo,
    OpHora,
    OpIndicador,
    OpPrecio,
    nombres_catalogo,
)
from core.canonico import sha256_canonico
from core.graph.catalogo import CATALOGO, EspecParam
from core.graph.esquema import Grafo
from core.graph.hash import hash_logica
from core.graph.migrar import GrafoInvalido, cargar
from core.graph.tipos import TipoPuerto

Lado = Literal["largo", "corto"]
LADOS: tuple[Lado, ...] = ("largo", "corto")
TEMPORALIDADES_MEDIDAS = ("M5", "M15")
# Las que `datos.otro_timeframe` sabe dar (y que no son menores que M5 ni M15).
TF_SUPERIORES = ("M30", "H1", "H4", "D1")
EXCEPCION_SIN_STOP = (
    "Regla de binarias (ADR-0061): el contrato solo usa la señal de entrada; sin stop ni salida"
)
SUPUESTO_SERVIDOR = (
    "hora de servidor = servidor MetaTrader habitual (EET: UTC+2 en invierno y UTC+3 en verano, "
    "con el cambio de horario de EE. UU.), el reloj broker de Forja (NY+7); los datos están en UTC"
)
# Relojes de `filtro.horario` y la zona IANA que cada uno es.
_RELOJES: dict[str, str] = {
    "servidor": "broker",
    "utc": "utc",
    "America/New_York": "nueva_york",
    "Europe/London": "londres",
    "Europe/Madrid": "madrid",
}
_CAMPO_PRECIO: dict[str, str] = {
    "apertura": "open",
    "maximo": "high",
    "minimo": "low",
    "cierre": "close",
    "medio": "mediano",
    "tipico": "tipico",
}
_COMPARADORES = {"mayor": ">", "menor": "<", "mayor_igual": ">=", "menor_igual": "<="}
_INVERSO = {"mayor": "menor", "menor": "mayor", "mayor_igual": "menor_igual",
            "menor_igual": "mayor_igual"}  # fmt: skip
_ARITMETICA = {"suma": "suma", "resta": "resta", "producto": "producto", "cociente": "division"}
DIA = 1440


@dataclass
class Montaje:
    """El resultado de montar un lado de una ficha."""

    lado: Lado
    datos: dict[str, Any] | None = None  # el grafo como se escribe (con su id definitivo)
    grafo: Grafo | None = None  # el mismo, cargado y normalizado por `cargar`
    hash: str | None = None  # `hash_logica` del grafo cargado
    faltas: list[str] = field(default_factory=list)
    supuestos: list[str] = field(default_factory=list)

    @property
    def montado(self) -> bool:
        return self.grafo is not None


def desfase_fijo(zona: str) -> int | None:
    """El desfase respecto a UTC, en minutos, si es el mismo en todo el periodo de los datos
    (2000-2035); `None` si cambia (horario de verano) o la zona no existe."""
    try:
        tz = ZoneInfo(zona)
    except Exception:
        return None
    vistos: set[int] = set()
    for año in range(2000, 2036):
        for mes in range(1, 13):
            for dia in (1, 15):
                off = datetime(año, mes, dia, 12, tzinfo=tz).utcoffset()
                if off is None:
                    return None
                vistos.add(int(off.total_seconds() // 60))
                if len(vistos) > 1:
                    return None
    return vistos.pop()


def reloj_de(zona: str) -> tuple[str, int] | str:
    """(reloj de `filtro.horario`, desplazamiento en minutos a sumar a las horas locales) o, si no
    se puede montar, el motivo (la pieza que falta)."""
    if zona in _RELOJES:
        return _RELOJES[zona], 0
    if zona in ("local_pc", "desconocida"):
        return f"hora:zona {zona}"
    off = desfase_fijo(zona)
    if off is None:
        return f"hora:zona {zona} con cambio de horario sin reloj en Forja"
    return "utc", -off


def temporalidades_de(ficha: Ficha) -> list[str] | None:
    """Las de la campaña en que se mide la regla, o `None` si no se mide en esta fase."""
    if ficha.temporalidad is None:
        return list(TEMPORALIDADES_MEDIDAS)
    if ficha.temporalidad in TEMPORALIDADES_MEDIDAS:
        return [ficha.temporalidad]
    return None


def _tipo_de(nombre: str) -> str | None:
    if nombre not in nombres_catalogo():
        return None
    for cat in ("indicador", "nivel", "estructura"):
        if CATALOGO.buscar(f"{cat}.{nombre}") is not None:
            return f"{cat}.{nombre}"
    return None


def _num(v: Any) -> bool:
    return isinstance(v, int | float) and not isinstance(v, bool)


class _Constructor:
    """Va añadiendo los nodos de la señal; no repite un nodo idéntico y recoge lo que falta."""

    def __init__(self, ficha: Ficha, lado: Lado, tfs: list[str]) -> None:
        self.ficha = ficha
        self.lado = lado
        self.tfs = tfs
        self.nodos: list[dict[str, Any]] = []
        self.faltas: list[str] = []
        self.supuestos: list[str] = []
        self._claves: dict[str, str] = {}
        self._cuentas: dict[str, int] = {}

    # --- utilidades -------------------------------------------------------------------------

    def falta(self, pieza: str) -> None:
        if pieza not in self.faltas:
            self.faltas.append(pieza)

    def supuesto(self, texto: str) -> None:
        if texto not in self.supuestos:
            self.supuestos.append(texto)

    def nodo(
        self,
        prefijo: str,
        tipo: str,
        entradas: dict[str, str] | None = None,
        **params: Any,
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

    def _desplazar(self, ref: str | None, k: int) -> str | None:
        """El valor de la serie hace `k` barras cerradas (0 es la barra recién cerrada)."""
        if ref is None or k == 0:
            return ref
        return f"{self.nodo('hace', 'logica.hace_n', {'serie': ref}, barras=k)}.valor"

    def _tf_propia(self, tf: str | None, pieza: str) -> tuple[bool, str | None]:
        """(ok, temporalidad superior a usar). Una temporalidad distinta de la de la regla solo se
        monta si es una de las superiores que sabe dar `datos.otro_timeframe`."""
        if tf is None or tf == self.ficha.temporalidad:
            return True, None
        if tf in TF_SUPERIORES:
            return True, tf
        self.falta(f"{pieza}:temporalidad propia {tf}")
        return False, None

    # --- operandos --------------------------------------------------------------------------

    def operando(self, o: Any) -> str | None:
        if isinstance(o, OpIndicador):
            return self._op_indicador(o)
        if isinstance(o, OpPrecio):
            return self._op_precio(o)
        if isinstance(o, OpConstante):
            return self._op_constante(o)
        if isinstance(o, OpAritmetica):
            return self._op_aritmetica(o)
        if isinstance(o, OpExtremo):
            return self._op_extremo(o)
        if isinstance(o, OpHora):
            self.falta("hora:operando fuera de una comparación con la hora de la barra")
        elif isinstance(o, OpDiaSemana):
            self.falta("dia_semana:operando fuera de una comparación con el día de la barra")
        return None

    def _serie_precio(self, campo: CampoPrecio, tf: str | None) -> str:
        """La serie de precio de la barra de la regla o de una temporalidad superior."""
        if tf is None:
            return f"precio.{_CAMPO_PRECIO[campo]}"
        otro = self.nodo("tf", "datos.otro_timeframe", timeframe=tf, precio="bid")
        if campo in ("apertura", "maximo", "minimo", "cierre"):
            return f"{otro}.{_CAMPO_PRECIO[campo]}"
        suma = self.nodo(
            "suma", "matematica.operacion", {"a": f"{otro}.high", "b": f"{otro}.low"},
            operacion="suma",
        )  # fmt: skip
        if campo == "medio":
            dos = self.nodo("cte", "matematica.constante", valor=2.0)
            return f"{self.nodo('div', 'matematica.operacion', {'a': f'{suma}.valor', 'b': f'{dos}.valor'}, operacion='division')}.valor"  # noqa: E501
        suma3 = self.nodo(
            "suma", "matematica.operacion", {"a": f"{suma}.valor", "b": f"{otro}.close"},
            operacion="suma",
        )  # fmt: skip
        tres = self.nodo("cte", "matematica.constante", valor=3.0)
        return f"{self.nodo('div', 'matematica.operacion', {'a': f'{suma3}.valor', 'b': f'{tres}.valor'}, operacion='division')}.valor"  # noqa: E501

    def _op_precio(self, o: OpPrecio) -> str | None:
        ok, tf = self._tf_propia(o.temporalidad, "precio")
        if not ok:
            return None
        return self._desplazar(self._serie_precio(o.campo, tf), o.desplazamiento)

    def _op_constante(self, o: OpConstante) -> str | None:
        if o.unidad not in ("ninguna", "precio"):
            self.falta(f"constante:unidad {o.unidad}")
            return None
        return f"{self.nodo('cte', 'matematica.constante', valor=float(o.valor))}.valor"

    def _op_aritmetica(self, o: OpAritmetica) -> str | None:
        a, b = self.operando(o.a), self.operando(o.b)
        if a is None or b is None:
            return None
        n = self.nodo("op", "matematica.operacion", {"a": a, "b": b}, operacion=_ARITMETICA[o.tipo])
        return f"{n}.valor"

    def _op_extremo(self, o: OpExtremo) -> str | None:
        esperado = "maximo" if o.tipo == "maximo_n" else "minimo"
        s = o.serie
        if not isinstance(s, OpPrecio) or s.campo != esperado:
            self.falta(f"{o.tipo}:serie distinta del {esperado} del precio")
            return None
        ok, tf = self._tf_propia(s.temporalidad, o.tipo)
        if not ok:
            return None
        if tf is not None:
            self.falta(f"{o.tipo}:temporalidad propia {tf}")
            return None
        # La ventana termina en `desplazamiento`: con 0 incluye la barra recién cerrada; con 1 es
        # la de las `n` anteriores; con k > 1, la de k = 1 desplazada k - 1 barras.
        tipo = "nivel.maximo_n" if o.tipo == "maximo_n" else "nivel.minimo_n"
        n = self.nodo(
            "max" if o.tipo == "maximo_n" else "min", tipo,
            barras=o.n, incluir_actual="si" if o.desplazamiento == 0 else "no",
        )  # fmt: skip
        return self._desplazar(f"{n}.valor", max(o.desplazamiento - 1, 0))

    def _op_indicador(self, o: OpIndicador) -> str | None:
        pieza = o.nombre
        if not o.en_catalogo or (tipo := _tipo_de(o.nombre)) is None:
            self.falta(f"indicador:{o.nombre}")
            return None
        ok, tf = self._tf_propia(o.temporalidad, f"indicador:{pieza}")
        if not ok:
            return None
        if tf is not None:
            # Los periodos de un indicador cuentan barras de la temporalidad de la regla: una EMA
            # de una serie escalonada de otra temporalidad no es la EMA de esa temporalidad.
            self.falta(f"indicador_en_otra_temporalidad:{o.nombre}@{tf}")
            return None
        spec = CATALOGO.obtener(tipo)
        buenos = True
        params: dict[str, Any] = {}
        for k, v in o.parametros.items():
            e = spec.params.get(k)
            if e is None:
                self.falta(f"parametro:{pieza}.{k} no existe")
                buenos = False
                continue
            valor = _valor_param(e, v)
            if valor is None:
                self.falta(f"parametro:{pieza}.{k} con valor no válido")
                buenos = False
            else:
                params[k] = valor
        for k, e in spec.params.items():
            if k not in params and e.por_defecto is None and k not in o.parametros:
                self.falta(f"parametro:{pieza}.{k} sin valor")
                buenos = False
        salida = o.salida
        if salida is None:
            if len(spec.salidas) == 1:
                salida = next(iter(spec.salidas))
            else:
                self.falta(f"salida:{pieza} sin elegir ({', '.join(spec.salidas)})")
                buenos = False
        elif salida not in spec.salidas:
            self.falta(f"salida:{pieza}.{salida} no existe")
            buenos = False
        if salida is not None and salida in spec.salidas:
            t = spec.salidas[salida]
            if t not in (TipoPuerto.SERIE, TipoPuerto.PRECIO):
                self.falta(f"salida:{pieza}.{salida} es {t.value}, no una serie")
                buenos = False
        if tipo == "nivel.rango_sesion":
            if self.ficha.zona_horaria != "servidor":
                self.falta(f"rango_sesion:zona {self.ficha.zona_horaria or 'sin zona'}")
                buenos = False
            else:
                self.supuesto(SUPUESTO_SERVIDOR)
        if not buenos or salida is None:
            return None
        entradas = {"serie": "precio.close"} if "serie" in spec.entradas else None
        n = self.nodo(o.nombre, tipo, entradas, **params)
        return self._desplazar(f"{n}.{salida}", o.desplazamiento)

    # --- condiciones ------------------------------------------------------------------------

    def condicion(self, c: Any) -> str | None:
        if isinstance(c, CondLogica):
            return self._cond_logica(c)
        if isinstance(c, CondNo):
            return self._cond_no(c)
        if isinstance(c, CondComparacion):
            return self._cond_comparacion(c)
        if isinstance(c, CondEntre):
            return self._cond_entre(c)
        self.falta(f"condicion:{type(c).__name__}")  # pragma: no cover (no hay otras)
        return None

    def _cond_logica(self, c: CondLogica) -> str | None:
        refs = [self.condicion(h) for h in c.args]  # todas, para contar todo lo que falta
        if any(r is None for r in refs):
            return None
        tipo, pref = ("logica.y", "y") if c.op == "y" else ("logica.o", "o")
        acum = refs[0]
        assert acum is not None
        for r in refs[1:]:
            assert r is not None
            acum = f"{self.nodo(pref, tipo, {'a': acum, 'b': r})}.senal"
        return acum

    def _cond_no(self, c: CondNo) -> str | None:
        r = self.condicion(c.arg)
        return None if r is None else f"{self.nodo('no', 'logica.no', {'a': r})}.senal"

    def _cond_comparacion(self, c: CondComparacion) -> str | None:
        if _es_reloj(c.a) or _es_reloj(c.b) or _es_hora_o_dia(c.a) or _es_hora_o_dia(c.b):
            return self._cond_reloj(c)
        a, b = self.operando(c.a), self.operando(c.b)
        if a is None or b is None:
            return None
        if c.op in ("cruza_arriba", "cruza_abajo"):
            tipo = "logica." + c.op
            return f"{self.nodo('cruce', tipo, {'a': a, 'b': b})}.evento"
        n = self.nodo("cmp", "logica.comparar", {"a": a, "b": b}, operador=_COMPARADORES[c.op])
        return f"{n}.senal"

    def _cond_entre(self, c: CondEntre) -> str | None:
        if _es_reloj(c.valor):
            return self._entre_reloj(c)
        if any(_es_hora_o_dia(x) for x in (c.valor, c.minimo, c.maximo)):
            self.falta("hora:rango con un operando que no es la hora de la barra")
            return None
        v, lo, hi = self.operando(c.valor), self.operando(c.minimo), self.operando(c.maximo)
        if v is None or lo is None or hi is None:
            return None
        if c.inclusivo:
            n = self.nodo("rango", "logica.dentro_rango", {"serie": v, "bajo": lo, "alto": hi})
            return f"{n}.senal"
        mayor = self.nodo("cmp", "logica.comparar", {"a": v, "b": lo}, operador=">")
        menor = self.nodo("cmp", "logica.comparar", {"a": v, "b": hi}, operador="<")
        return f"{self.nodo('y', 'logica.y', {'a': f'{mayor}.senal', 'b': f'{menor}.senal'})}.senal"

    # --- la hora y el día de la barra ----------------------------------------------------------

    def _cond_reloj(self, c: CondComparacion) -> str | None:
        """`reloj op constante` o `constante op reloj` (de la hora o del día de la semana)."""
        a, b = c.a, c.b
        if c.op in ("cruza_arriba", "cruza_abajo"):
            self.falta("hora:cruce con la hora o el día de la barra")
            return None
        op: str = c.op
        if _es_reloj(b) and _es_const_reloj(a):  # constante op reloj: se da la vuelta
            a, b, op = b, a, _INVERSO[op]
        if not (_es_reloj(a) and _es_const_reloj(b)) or type(a) is not type(b):
            self.falta("hora:comparación que no es la hora de la barra con una hora fija")
            return None
        if isinstance(a, OpHora):
            assert isinstance(b, OpHora)
            ini, fin = _intervalo_comparacion(op, _minutos(b))
            return self._horario(a, b, ini, fin)
        assert isinstance(a, OpDiaSemana) and isinstance(b, OpDiaSemana)
        assert b.dia is not None
        d = b.dia
        lo, hi = {
            "mayor": (d + 1, 8), "mayor_igual": (d, 8), "menor": (1, d), "menor_igual": (1, d + 1),
        }[op]  # fmt: skip
        return self._dia(a, b, lo, hi)

    def _entre_reloj(self, c: CondEntre) -> str | None:
        v, lo, hi = c.valor, c.minimo, c.maximo
        if isinstance(v, OpHora) and isinstance(lo, OpHora) and isinstance(hi, OpHora):
            if not (_es_const_reloj(lo) and _es_const_reloj(hi)):
                self.falta("hora:rango que no son dos horas fijas")
                return None
            a = _minutos(lo) + (0 if c.inclusivo else 1)
            b = _minutos(hi) + (1 if c.inclusivo else 0)
            if _minutos(lo) > _minutos(hi):
                b += DIA  # el rango cruza la medianoche
            return self._horario(v, lo, a, b, hi)
        if isinstance(v, OpDiaSemana) and isinstance(lo, OpDiaSemana):
            if not isinstance(hi, OpDiaSemana) or lo.dia is None or hi.dia is None:
                self.falta("dia_semana:rango que no son dos días fijos")
                return None
            a = lo.dia + (0 if c.inclusivo else 1)
            b = hi.dia + (1 if c.inclusivo else 0)  # exclusivo
            if lo.dia > hi.dia:
                b += 7
            return self._dia(v, lo, a, b, hi)
        self.falta("hora:rango que no son dos horas fijas")
        return None

    def _horario(
        self, reloj: OpHora, ref: OpHora, ini: int, fin: int, ref2: OpHora | None = None
    ) -> str | None:
        """`filtro.horario` para la hora de la barra en [ini, fin) minutos del día de su zona."""
        zonas = {reloj.zona_horaria, ref.zona_horaria} | ({ref2.zona_horaria} if ref2 else set())
        if len(zonas) != 1:
            self.falta("hora:zonas distintas en la misma comparación")
            return None
        zona = zonas.pop()
        r = reloj_de(zona)
        if isinstance(r, str):
            self.falta(r)
            return None
        nombre, shift = r
        largo = fin - ini
        if largo <= 0 or largo >= DIA:
            self.falta("hora:intervalo vacío o de todo el día")
            return None
        if zona == "servidor":
            self.supuesto(SUPUESTO_SERVIDOR)
        desde, hasta = (ini + shift) % DIA, (fin + shift) % DIA
        hasta = hasta or DIA  # las 24:00
        n = self.nodo(
            "horario", "filtro.horario",
            desde_hora=desde // 60, desde_minuto=desde % 60,
            hasta_hora=hasta // 60, hasta_minuto=hasta % 60, reloj=nombre,
        )  # fmt: skip
        return f"{n}.senal"

    def _dia(
        self, reloj: OpDiaSemana, ref: OpDiaSemana, a: int, b: int, ref2: OpDiaSemana | None = None
    ) -> str | None:
        """`filtro.calendario` por día de la semana: los días a..b-1 (1 lunes ... 7 domingo)."""
        zonas = {reloj.zona_horaria, ref.zona_horaria} | ({ref2.zona_horaria} if ref2 else set())
        if zonas != {"servidor"}:
            self.falta(f"dia_semana:zona {sorted(zonas)[0] if len(zonas) == 1 else 'distintas'}")
            return None
        largo = b - a
        if largo <= 0 or largo >= 7:
            self.falta("dia_semana:intervalo vacío o de toda la semana")
            return None
        self.supuesto(SUPUESTO_SERVIDOR)
        desde, hasta = (a - 1) % 7, (b - 2) % 7  # 0 lunes ... 6 domingo, hasta incluido
        n = self.nodo(
            "dia", "filtro.calendario", campo="dia_semana", desde=desde, hasta=hasta, barra="esta"
        )  # fmt: skip
        return f"{n}.senal"


def _es_reloj(o: Any) -> bool:
    """La hora o el día de la barra de la señal (la hora o el día sin valor)."""
    return (isinstance(o, OpHora) and o.hora is None) or (
        isinstance(o, OpDiaSemana) and o.dia is None
    )


def _es_hora_o_dia(o: Any) -> bool:
    return isinstance(o, OpHora | OpDiaSemana)


def _es_const_reloj(o: Any) -> bool:
    return (isinstance(o, OpHora) and o.hora is not None) or (
        isinstance(o, OpDiaSemana) and o.dia is not None
    )


def _minutos(o: OpHora) -> int:
    assert o.hora is not None
    return o.hora * 60 + (o.minuto or 0)


def _intervalo_comparacion(op: str, c: int) -> tuple[int, int]:
    """[ini, fin) minutos del día en que `hora op c` es cierta."""
    return {
        "mayor": (c + 1, DIA), "mayor_igual": (c, DIA), "menor": (0, c), "menor_igual": (0, c + 1),
    }[op]  # fmt: skip


def _valor_param(e: EspecParam, v: Any) -> Any:
    """El valor de la ficha como parámetro del catálogo, o None si no vale."""
    if e.tipo == "opcion":
        return v if isinstance(v, str) and v in (e.opciones or ()) else None
    if not _num(v):
        return None
    if e.tipo == "int":
        if isinstance(v, float) and not v.is_integer():
            return None
        v = int(v)
    else:
        v = float(v)
    if (e.min is not None and v < e.min) or (e.max is not None and v > e.max):
        return None
    return v


# --- el grafo ----------------------------------------------------------------------------------


def _nombre_grafo(ficha: Ficha, lado: Lado) -> str:
    return f"Banco: {ficha.nombre} ({lado})"


def _metadatos(ficha: Ficha, lado: Lado, tfs: list[str], supuestos: list[str]) -> str:
    f = ficha.fuente
    d = {
        "ficha_id": ficha.id,
        "lado": lado,
        "fuente": {"repo_id": f.repo_id, "ruta": f.ruta, "url": f.url, "sha256": f.sha256},
        "fecha_publicacion": f.fecha_publicacion,
        "temporalidades": tfs,
        "supuestos": supuestos,
    }
    return json.dumps(d, ensure_ascii=False, sort_keys=True)


def montar_lado(ficha: Ficha, lado: Lado) -> Montaje:
    """El grafo de señal de un lado de la ficha, o lo que falta para poder montarlo."""
    arbol = ficha.entrada_larga if lado == "largo" else ficha.entrada_corta
    m = Montaje(lado)
    tfs = temporalidades_de(ficha)
    if arbol is None:
        m.faltas.append("lado:sin árbol de entrada")
        return m
    if tfs is None:
        m.faltas.append(f"temporalidad:{ficha.temporalidad}")
        return m
    c = _Constructor(ficha, lado, tfs)
    senal = c.condicion(arbol)
    m.supuestos = c.supuestos
    if senal is None or c.faltas:
        m.faltas = c.faltas or ["condicion:sin señal"]
        return m
    nodos = [
        *c.nodos,
        {"id": "orden", "tipo": "orden.mercado", "entradas": {"senal": senal},
         "params": {"direccion": {"valor": lado}}},
        {"id": "riesgo", "tipo": "riesgo.lote_fijo", "entradas": {"orden": "orden"},
         "params": {"lotes": {"valor": 0.01}}},
    ]  # fmt: skip

    def datos(id_: str) -> dict[str, Any]:
        return {
            "schema_version": "1.1",
            "id": id_,
            "nombre": _nombre_grafo(ficha, lado),
            "timeframe": tfs[0],
            "nodos": nodos,
            "excepcion_sin_stop": EXCEPCION_SIN_STOP,
            "lienzo": {"notas": [{"id": "banco", "posicion": [0, 0],
                                  "texto": _metadatos(ficha, lado, tfs, c.supuestos)}]},
        }  # fmt: skip

    try:
        h = hash_logica(cargar(datos("banco")))
        final = datos(f"banco-{h[:16]}")  # el id sale de la lógica: lógica igual, grafo igual
        grafo = cargar(final)
    except GrafoInvalido as e:
        m.faltas = [f"validacion:{x.codigo} {x.mensaje}" for x in e.errores]
        return m
    m.datos, m.grafo, m.hash = final, grafo, hash_logica(grafo)
    return m


# --- qué fichas entran -------------------------------------------------------------------------

Estado = Literal["montable", "fuera", "duda"]


@dataclass
class EvaluacionFicha:
    ficha_id: str
    estado: Estado
    causa: str | None = None  # la primera de `causas`, cuando no se monta
    causas: list[str] = field(default_factory=list)
    temporalidades: list[str] = field(default_factory=list)
    lados: dict[str, Montaje] = field(default_factory=dict)

    @property
    def montados(self) -> list[Montaje]:
        return [m for m in self.lados.values() if m.montado]


def causas_de_exclusion(ficha: Ficha) -> list[str]:
    """Por qué no entra una ficha a montarse en binarias, por orden de prioridad: los bloqueos
    duros, la decisión (o la propuesta mientras no haya decisión) y la temporalidad."""
    out: list[str] = []
    for b in ficha.bloqueos_duros("binaria"):
        if b.startswith("marca "):
            out.append(f"marca:{b.split()[1]}")
        elif "ambigüedades" in b:
            out.append("ambiguedad")
        elif "orden pendiente" in b:
            out.append("orden_pendiente")
        elif "sin árbol" in b:
            out.append("sin_arbol")
        else:  # pragma: no cover (no hay más bloqueos)
            out.append(f"bloqueo:{b}")
    mb = ficha.montable_binaria
    if mb.decision == "no":
        out.append("decision:no")
    elif mb.decision is None and mb.propuesta != "si":
        out.append(f"propuesta:{mb.propuesta}")
    if temporalidades_de(ficha) is None:
        out.append(f"temporalidad:{ficha.temporalidad}")
    return out


def evaluar_ficha(ficha: Ficha) -> EvaluacionFicha:
    """Decide si la ficha entra y monta cada lado con árbol. Una ficha en `duda` (sin decisión y
    con la propuesta en duda) no se monta, pero se cuenta aparte."""
    causas = causas_de_exclusion(ficha)
    ev = EvaluacionFicha(ficha.id, "fuera", causas=causas)
    if causas:
        ev.causa = causas[0]
        if causas == ["propuesta:duda"]:
            ev.estado = "duda"
        return ev
    ev.temporalidades = temporalidades_de(ficha) or []
    for lado in LADOS:
        if (ficha.entrada_larga if lado == "largo" else ficha.entrada_corta) is not None:
            ev.lados[lado] = montar_lado(ficha, lado)
    if any(m.montado for m in ev.lados.values()):
        ev.estado = "montable"
    else:
        ev.causa = "pieza_falta"
        ev.causas = ["pieza_falta"]
    return ev


def fichero_seguro(texto: str) -> str:
    """Un id de ficha como nombre de fichero (sin separadores de ruta)."""
    return re.sub(r"[^A-Za-z0-9._-]", "_", texto)


def hash_sin_temporalidad(m: Montaje) -> str | None:
    """El hash de la lógica sin el campo `timeframe`: dos reglas iguales medidas en otra
    temporalidad la comparten."""
    if m.grafo is None:
        return None
    from core.graph.hash import forma

    f = forma(m.grafo, "logica")
    f.pop("timeframe", None)
    f.pop("id", None)  # el id sale de la lógica con su temporalidad
    return sha256_canonico(f)
