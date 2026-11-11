"""El importador de EAs (§11; plan de la fase 7, §3).

- **Vuelta completa:** un `.mq5`/`.mq4` de Forja lleva su grafo dentro; se lee y se comprueba que
  su `hash_logica` es el de la cabecera. Si no, alguien lo editó a mano: se avisa.
- **EAs simples:** un analizador de patrones (no un compilador) para lo común:
  - indicadores: `iMA` (SMA, EMA, SMMA, LWMA), `iRSI`, `iMACD`, `iBands`, `iATR`, `iStochastic`,
    `iADX` e `iCCI`, con su handle y `CopyBuffer` (MQL5) o con su valor y desplazamiento (MQL4);
  - condiciones en un `if`: cruces (`a[1] > b[1] && a[2] <= b[2]`) y comparaciones con un número;
  - órdenes: `trade.Buy/Sell` (CTrade) u `OrderSend` con `OP_BUY/OP_SELL` o `ORDER_TYPE_BUY/SELL`,
    con el lote, y el stop y el objetivo en puntos (`ask - SL * _Point`);
  - los `input`/`extern` numéricos dan los valores.
- **Lo que no entiende** sale con su línea exacta, y se le puede pasar al Copilot. La equivalencia
  no se da por leer el código: se confirma en el tester de MT5.
"""

import re
from dataclasses import dataclass, field
from typing import Any, Literal

from core.graph.esquema import Grafo
from core.graph.hash import hash_logica
from core.graph.migrar import GrafoInvalido, cargar, migrar
from core.mql.generador import FIN_GRAFO, INICIO_GRAFO, ErrorExportacion, grafo_de_mq

PRECIOS = {"PRICE_CLOSE": "precio.close", "PRICE_OPEN": "precio.open", "PRICE_HIGH": "precio.high",
           "PRICE_LOW": "precio.low", "PRICE_MEDIAN": "precio.mediano",
           "PRICE_TYPICAL": "precio.tipico"}  # fmt: skip
MEDIAS = {"MODE_SMA": "indicador.sma", "MODE_EMA": "indicador.ema", "MODE_SMMA": "indicador.smma",
          "MODE_LWMA": "indicador.lwma"}  # fmt: skip
INDICADORES = ("iMA", "iRSI", "iMACD", "iBands", "iATR", "iStochastic", "iADX", "iCCI")
# Buffer de MT5 → puerto del nodo.
PUERTOS = {
    "iMACD": ["linea", "senal"],
    "iBands": ["media", "superior", "inferior"],
    "iStochastic": ["k", "d"],
    "iADX": ["adx", "mas_di", "menos_di"],
}
CONTRARIO = {">": "<=", ">=": "<", "<": ">=", "<=": ">"}


@dataclass
class Linea:
    numero: int
    texto: str
    motivo: str


@dataclass
class Importado:
    grafo: Grafo | None
    origen: Literal["forja", "patrones", "ninguno"]
    avisos: list[str] = field(default_factory=list)
    no_entendido: list[Linea] = field(default_factory=list)


def _sin_comentarios(texto: str) -> list[str]:
    sin_bloques = re.sub(r"/\*.*?\*/", lambda m: "\n" * m.group().count("\n"), texto, flags=re.S)
    return [re.sub(r"//.*$", "", lin) for lin in sin_bloques.splitlines()]


def _argumentos(s: str) -> list[str]:
    """Los argumentos de primer nivel de una llamada (sin partir los paréntesis de dentro)."""
    out, nivel, actual = [], 0, ""
    for c in s:
        if c == "(":
            nivel += 1
        elif c == ")":
            nivel -= 1
        if c == "," and nivel == 0:
            out.append(actual.strip())
            actual = ""
        else:
            actual += c
    if actual.strip():
        out.append(actual.strip())
    return out


def _condicion_if(linea: str) -> tuple[str, int] | None:
    """La condición de un `if` de la línea (entre sus paréntesis, aunque dentro haya otros) y
    dónde termina; None si no hay `if` o no se cierra en la línea."""
    m = re.search(r"\bif\s*\(", linea)
    if not m:
        return None
    nivel, i = 1, m.end()
    while i < len(linea) and nivel:
        nivel += {"(": 1, ")": -1}.get(linea[i], 0)
        i += 1
    if nivel:
        return None
    return linea[m.end() : i - 1], i


def _llamada(linea: str, nombre: str) -> list[str] | None:
    m = re.search(rf"\b{nombre}\s*\(", linea)
    if not m:
        return None
    nivel, i = 1, m.end()
    while i < len(linea) and nivel:
        nivel += {"(": 1, ")": -1}.get(linea[i], 0)
        i += 1
    return _argumentos(linea[m.end() : i - 1])


@dataclass
class _Serie:
    nodo: str
    puerto: str | None
    desplazamiento: int = 1  # 1: la última barra cerrada


class _Analizador:
    def __init__(self, texto: str) -> None:
        self.lineas = _sin_comentarios(texto)
        self.constantes: dict[str, float] = {}
        self.nodos: list[dict[str, Any]] = []
        self.handles: dict[str, tuple[str, str]] = {}  # var → (nodo, función)
        self.series: dict[str, _Serie] = {}  # array (MQL5) o valor (MQL4) → serie
        self.no_entendido: list[Linea] = []
        self.avisos: list[str] = []
        self.copiados: dict[str, int] = {}  # array de CopyBuffer → su línea
        self.como_serie: set[str] = set()
        self.timeframe = "H1"

    # --- valores ---------------------------------------------------------------------------

    def numero(self, s: str) -> float | None:
        s = s.strip()
        try:
            return float(s)
        except ValueError:
            return self.constantes.get(s)

    def leer_constantes(self) -> None:
        tipos = r"(?:int|double|float|long|uint|ulong)"
        patron = re.compile(
            r"^\s*(?:input|extern|sinput|static|const)?\s*(?:const\s+)?"
            + tipos
            + r"\s+(\w+)\s*=\s*([-+]?[\d.]+)\s*;"
        )
        for lin in self.lineas:
            m = patron.match(lin)
            if m:
                self.constantes[m.group(1)] = float(m.group(2))
        tf = re.search(r"PERIOD_(M1|M5|M15|M30|H1|H4|D1)\b", "\n".join(self.lineas))
        if tf:
            self.timeframe = tf.group(1)

    # --- indicadores -----------------------------------------------------------------------

    def _id(self, base: str) -> str:
        ids = {n["id"] for n in self.nodos}
        k = 1
        while f"{base}{k}" in ids:
            k += 1
        return f"{base}{k}"

    def indicador(self, funcion: str, args: list[str], mql4: bool) -> tuple[str, int] | None:
        """El nodo del indicador y, en MQL4, el desplazamiento (último argumento)."""
        a = args[2:]  # símbolo y timeframe fuera
        desp = 0
        if mql4:
            if not a:
                return None
            d = self.numero(a[-1])
            if d is None:
                return None
            desp = int(d)
            a = a[:-1]
        n: dict[str, Any]
        try:
            if funcion == "iMA":
                periodo, _, modo, precio = a[0], a[1], a[2], a[3]
                n = {"tipo": MEDIAS[modo], "entradas": {"serie": PRECIOS[precio]},
                     "params": {"periodo": {"valor": int(self.numero(periodo) or 0)}}}  # fmt: skip
            elif funcion == "iRSI":
                n = {"tipo": "indicador.rsi", "entradas": {"serie": PRECIOS[a[1]]},
                     "params": {"periodo": {"valor": int(self.numero(a[0]) or 0)}}}  # fmt: skip
            elif funcion == "iMACD":
                n = {"tipo": "indicador.macd", "entradas": {"serie": PRECIOS[a[3]]},
                     "params": {"rapida": {"valor": int(self.numero(a[0]) or 0)},
                                "lenta": {"valor": int(self.numero(a[1]) or 0)},
                                "senal": {"valor": int(self.numero(a[2]) or 0)}}}  # fmt: skip
            elif funcion == "iBands":
                # MQL5: periodo, desplazamiento, desviaciones, precio; MQL4: periodo, desviaciones,
                # desplazamiento, precio.
                desv = a[1] if mql4 else a[2]
                params = {
                    "periodo": {"valor": int(self.numero(a[0]) or 0)},
                    "desviaciones": {"valor": float(self.numero(desv) or 0)},
                }
                n = {"tipo": "indicador.bollinger", "entradas": {"serie": PRECIOS[a[3]]},
                     "params": params}  # fmt: skip
            elif funcion == "iATR":
                n = {
                    "tipo": "indicador.atr",
                    "params": {"periodo": {"valor": int(self.numero(a[0]) or 0)}},
                }
            elif funcion == "iStochastic":
                n = {"tipo": "indicador.estocastico",
                     "params": {"k": {"valor": int(self.numero(a[0]) or 0)},
                                "d": {"valor": int(self.numero(a[1]) or 0)},
                                "lento": {"valor": int(self.numero(a[2]) or 0)}}}  # fmt: skip
            elif funcion == "iADX":
                n = {
                    "tipo": "indicador.adx",
                    "params": {"periodo": {"valor": int(self.numero(a[0]) or 0)}},
                }
            elif funcion == "iCCI":
                n = {
                    "tipo": "indicador.cci",
                    "params": {"periodo": {"valor": int(self.numero(a[0]) or 0)}},
                }
            else:
                return None
        except IndexError, KeyError:
            return None
        # El mismo indicador con los mismos valores es el mismo nodo.
        for previo in self.nodos:
            if {k: v for k, v in previo.items() if k != "id"} == n:
                return previo["id"], desp
        n = {"id": self._id(funcion[1:].lower())} | n
        self.nodos.append(n)
        return n["id"], desp

    def leer_indicadores(self) -> None:
        for numero, linea in enumerate(self.lineas, start=1):
            for lin in linea.split(";"):  # cada sentencia, aunque vayan varias en una línea
                self._sentencia(numero, lin)
        self._comprobar_series()

    def _sentencia(self, numero: int, lin: str) -> None:
        for f in INDICADORES:
            args = _llamada(lin, f)
            if args is None:
                continue
            destino = re.search(rf"(\w+)\s*=\s*{f}\s*\(", lin)
            mql4 = self._parece_mql4(f, args)
            r = self.indicador(f, args, mql4)
            if r is None or destino is None:
                self.no_entendido.append(
                    Linea(numero, lin.strip(), f"{f} con argumentos que no reconoce")
                )
                continue
            nodo, desp = r
            if mql4:
                puerto = self._puerto_mql4(f, args)
                self.series[destino.group(1)] = _Serie(nodo, puerto, desp)
            else:
                self.handles[destino.group(1)] = (nodo, f)
        buf = _llamada(lin, "CopyBuffer")
        if buf and len(buf) == 5 and buf[0] in self.handles:
            nodo, f = self.handles[buf[0]]
            b = int(self.numero(buf[1]) or 0)
            puertos = PUERTOS.get(f)
            self.series[buf[4].strip()] = _Serie(
                nodo, puertos[b] if puertos and b < len(puertos) else None, 0
            )
            self.copiados[buf[4].strip()] = numero
        como_serie = re.search(r"ArraySetAsSeries\s*\(\s*(\w+)\s*,\s*true\s*\)", lin)
        if como_serie:
            self.como_serie.add(como_serie.group(1))

    def _comprobar_series(self) -> None:
        """Con CopyBuffer, el índice 1 es la última barra cerrada solo si el array va como serie
        (`ArraySetAsSeries(a, true)`). Si no, lo que se lee no es lo que se importa."""
        for nombre, numero in sorted(self.copiados.items(), key=lambda x: x[1]):
            if nombre not in self.como_serie:
                self.no_entendido.append(Linea(
                    numero, self.lineas[numero - 1].strip(),
                    f"{nombre} no va como serie (ArraySetAsSeries): su índice 1 no sería la "
                    "última barra cerrada; se importa como si lo fuera",
                ))  # fmt: skip

    @staticmethod
    def _parece_mql4(f: str, args: list[str]) -> bool:
        """MQL4 lleva el desplazamiento al final: un argumento más que en MQL5."""
        mql5 = {"iMA": 6, "iRSI": 4, "iMACD": 6, "iBands": 6, "iATR": 3, "iStochastic": 7,
                "iADX": 3, "iCCI": 4}[f]  # fmt: skip
        return len(args) > mql5

    @staticmethod
    def _puerto_mql4(f: str, args: list[str]) -> str | None:
        modos = {"MODE_MAIN": 0, "MODE_SIGNAL": 1, "MODE_UPPER": 1, "MODE_LOWER": 2,
                 "MODE_PLUSDI": 1, "MODE_MINUSDI": 2}  # fmt: skip
        puertos = PUERTOS.get(f)
        if not puertos:
            return None
        for a in args:
            if a in modos and modos[a] < len(puertos):
                return puertos[modos[a]]
        return puertos[0]

    # --- condiciones y órdenes -------------------------------------------------------------

    def termino(self, s: str) -> tuple[str, int] | float | None:
        """Una serie con su desplazamiento, o un número."""
        s = s.strip()
        m = re.fullmatch(r"(\w+)\s*\[\s*(\w+)\s*\]", s)
        if m and m.group(1) in self.series:
            serie = self.series[m.group(1)]
            desp = self.numero(m.group(2))
            if desp is None:
                return None
            ref = serie.nodo + (f".{serie.puerto}" if serie.puerto else "")
            return ref, int(desp)
        if s in self.series:
            serie = self.series[s]
            ref = serie.nodo + (f".{serie.puerto}" if serie.puerto else "")
            return ref, serie.desplazamiento
        return self.numero(s)

    def condicion(self, texto: str) -> str | None:
        """El id del nodo de señal de una condición con &&, o None si no la entiende."""
        atomos = []
        for parte in re.split(r"&&", texto):
            m = re.fullmatch(r"\s*\(?\s*(.+?)\s*(>=|<=|>|<)\s*(.+?)\s*\)?\s*", parte)
            if not m:
                return None
            a, op, b = self.termino(m.group(1)), m.group(2), self.termino(m.group(3))
            if a is None or b is None:
                return None
            atomos.append((a, op, b))
        senales: list[str] = []
        usados: set[int] = set()
        for i, (a, op, b) in enumerate(atomos):
            if i in usados or not isinstance(a, tuple) or not isinstance(b, tuple) or a[1] != 1:
                continue
            for j, (a2, op2, b2) in enumerate(atomos):
                if j == i or j in usados or not isinstance(a2, tuple) or not isinstance(b2, tuple):
                    continue
                if (a[0], b[0]) == (a2[0], b2[0]) and a2[1] == a[1] + 1 and b2[1] == b[1] + 1 \
                        and op2 == CONTRARIO[op]:  # fmt: skip
                    tipo = "logica.cruza_arriba" if op in (">", ">=") else "logica.cruza_abajo"
                    senales.append(self._nodo(tipo, {"a": a[0], "b": b[0]}))
                    usados |= {i, j}
                    break
        for i, (a, op, b) in enumerate(atomos):
            if i in usados:
                continue
            # La barra 1 es la última cerrada (la del motor). La 0 aún no ha cerrado (miraría el
            # futuro del motor) y las de antes solo se entienden dentro de un cruce.
            if (isinstance(a, tuple) and a[1] != 1) or (isinstance(b, tuple) and b[1] != 1):
                return None
            refa = a[0] if isinstance(a, tuple) else self._constante(a)
            refb = b[0] if isinstance(b, tuple) else self._constante(b)
            senales.append(self._nodo("logica.comparar", {"a": refa, "b": refb},
                                      {"operador": {"valor": op}}))  # fmt: skip
        if not senales:
            return None
        actual = senales[0]
        for s in senales[1:]:
            actual = self._nodo("logica.y", {"a": actual, "b": s})
        return actual

    def _constante(self, v: float) -> str:
        return self._nodo("matematica.constante", {}, {"valor": {"valor": float(v)}})

    def _nodo(
        self, tipo: str, entradas: dict[str, str], params: dict[str, Any] | None = None
    ) -> str:
        n = {"tipo": tipo, "entradas": entradas} | ({"params": params} if params else {})
        for previo in self.nodos:
            if {k: v for k, v in previo.items() if k != "id"} == n:
                return str(previo["id"])
        base = tipo.split(".")[1]
        n = {"id": self._id(base)} | n
        self.nodos.append(n)
        return str(n["id"])

    def orden_en(self, inicio: int) -> tuple[str, int, list[str]] | None:
        """La primera orden del bloque que empieza en la línea `inicio` (índice 0): el bloque entre
        llaves, o la sentencia única del `if` (en su misma línea o en la siguiente)."""
        cabeza = self.lineas[inicio]
        cond = _condicion_if(cabeza)
        resto = cabeza[cond[1] :] if cond else ""
        if ";" in resto and "{" not in resto:
            fin = inicio + 1  # `if(...) sentencia;`: solo esta línea
        elif "{" in cabeza or (
            inicio + 1 < len(self.lineas) and self.lineas[inicio + 1].strip().startswith("{")
        ):
            fin = min(len(self.lineas), inicio + 60)
        else:
            fin = min(len(self.lineas), inicio + 2)  # la sentencia de la línea siguiente
        nivel = 0
        empezado = False
        for k in range(inicio, fin):
            lin = self.lineas[k]
            if re.search(r"\b(?:trade|\w+)\.Buy\s*\(|OP_BUY\b|ORDER_TYPE_BUY\b", lin):
                return "largo", k, _llamada(lin, "Buy") or _llamada(lin, "OrderSend") or []
            if re.search(r"\b(?:trade|\w+)\.Sell\s*\(|OP_SELL\b|ORDER_TYPE_SELL\b", lin):
                return "corto", k, _llamada(lin, "Sell") or _llamada(lin, "OrderSend") or []
            nivel += lin.count("{") - lin.count("}")
            empezado = empezado or "{" in lin
            if empezado and nivel <= 0 and k > inicio:
                break
        return None

    def distancia(self, nombre: str) -> float | None:
        """La distancia en puntos de `sl = precio - X * _Point` (o `+`)."""
        patron = re.compile(rf"\b{nombre}\s*=\s*[\w.()]+\s*[-+]\s*(\w+)\s*\*\s*_?Point")
        for lin in self.lineas:
            m = patron.search(lin)
            if m:
                return self.numero(m.group(1))
        return None


def _forja(texto: str) -> Importado:
    g = grafo_de_mq(texto)
    avisos = []
    m = re.search(r"^// hash_logica: ([0-9a-f]{64})$", texto, flags=re.M)
    if m and m.group(1) != hash_logica(g):
        avisos.append(
            "El EA no coincide con el grafo que lleva dentro: alguien lo editó a mano. "
            "Se importa el grafo; lo editado en el código se pierde."
        )
    return Importado(g, "forja", avisos)


def importar_ea(texto: str, nombre: str = "importado") -> Importado:
    if INICIO_GRAFO in texto and FIN_GRAFO in texto:
        try:
            return _forja(texto)
        except (ErrorExportacion, GrafoInvalido, ValueError) as e:
            return Importado(None, "ninguno", [f"Parece de Forja, pero su grafo no se lee: {e}"])
    a = _Analizador(texto)
    a.leer_constantes()
    a.leer_indicadores()
    ordenes: dict[str, dict[str, Any]] = {}
    for k, lin in enumerate(a.lineas):
        cond = _condicion_if(lin)
        if cond is None:
            continue
        orden = a.orden_en(k)
        if orden is None:
            continue
        lado, linea_orden, args = orden
        senal = a.condicion(cond[0])
        if senal is None:
            a.no_entendido.append(Linea(k + 1, lin.strip(), "una condición que no reconoce"))
            continue
        if lado in ordenes:
            a.no_entendido.append(
                Linea(k + 1, lin.strip(), f"otra entrada en {lado}: solo se toma la primera")
            )
            continue
        # CTrade: Buy(lote, símbolo, precio, sl, tp); OrderSend de MQL4: (símbolo, tipo, lote,
        # precio, deslizamiento, sl, tp, ...).
        envio = "OrderSend" in a.lineas[linea_orden]
        il, isl, itp = (2, 5, 6) if envio else (0, 3, 4)
        lotes = a.numero(args[il]) if len(args) > il else None
        sl = a.distancia(_nombre_arg(args, isl) or "sl")
        tp = a.distancia(_nombre_arg(args, itp) or "tp")
        ordenes[lado] = {"senal": senal, "lotes": lotes, "sl": sl, "tp": tp}
    if not ordenes:
        a.avisos.append("No se encontró ninguna entrada que entender: pásalo al Copilot.")
        return Importado(None, "ninguno", a.avisos, a.no_entendido)
    nodos = list(a.nodos)
    for lado, o in ordenes.items():
        id_ = "compra" if lado == "largo" else "venta"
        nodos.append({"id": id_, "tipo": "orden.mercado", "entradas": {"senal": o["senal"]},
                      "params": {"direccion": {"valor": lado}}})  # fmt: skip
        nodos.append({"id": f"riesgo_{id_}", "tipo": "riesgo.lote_fijo", "entradas": {"orden": id_},
                      "params": {"lotes": {"valor": float(o["lotes"] or 0.1)}}})  # fmt: skip
        if o["lotes"] is None:
            a.avisos.append(f"No se leyó el lote de la {id_}: queda en 0,1.")
        if o["sl"]:
            distancia = {"distancia": {"valor": float(o["sl"])}, "unidad": {"valor": "puntos"}}
            nodos.append({"id": f"stop_{id_}", "tipo": "salida.stop_fijo",
                          "entradas": {"orden": id_}, "params": distancia})  # fmt: skip
        else:
            a.avisos.append(f"La {id_} no tiene un stop que se entienda: añade uno en el lienzo.")
        if o["tp"]:
            distancia = {"distancia": {"valor": float(o["tp"])}, "unidad": {"valor": "puntos"}}
            nodos.append({"id": f"objetivo_{id_}", "tipo": "salida.objetivo_fijo",
                          "entradas": {"orden": id_}, "params": distancia})  # fmt: skip
    datos = {"schema_version": "1.1", "id": _id(nombre), "nombre": f"Importado: {nombre}",
             "timeframe": a.timeframe, "nodos": nodos}  # fmt: skip
    g: Grafo | None
    try:
        g = cargar(datos)
    except GrafoInvalido as e:
        # Se devuelve igual, para completarlo en el lienzo (falta un stop, por ejemplo).
        a.avisos += [f"El grafo importado no valida todavía: {x}" for x in e.errores]
        try:
            g = Grafo.model_validate(migrar(datos))
        except GrafoInvalido, ValueError:
            g = None
    a.avisos.append("Importado por patrones: confirma la equivalencia en el tester de MT5 antes de "
                    "fiarte (§11).")  # fmt: skip
    return Importado(g, "patrones", a.avisos, a.no_entendido)


def _nombre_arg(args: list[str], i: int) -> str | None:
    if i < len(args) and re.fullmatch(r"\w+", args[i].strip()):
        return args[i].strip()
    return None


def _id(nombre: str) -> str:
    s = re.sub(r"[^a-z0-9_-]+", "-", nombre.lower()).strip("-")[:60]
    return s if s and s[0].isalnum() else f"ea-{s}"[:64]
