# ruff: noqa
"""La escalera de fondeo (objetivo 1 M) con las reglas de las empresas, leídas de sus perfiles
`PerfilEmpresa` (`docs/fondeo/empresas/*.json`, plan de la fase 16, tarea 6). Es un guion de
planificación, no parte de Forja: la tarea E1 de la fase 18 lo sustituye. `escalera.py` y su
`salida.txt` no se tocan: son la referencia que este guion tiene que reproducir (con una empresa
ficticia con las mismas reglas, `tests/unit/test_escalera_empresas.py`).

Qué sale de cada perfil (sin cifras a mano):
- Empresa: tope por operador y si cuenta también los retos, máximo de retos y de fondeadas a la vez.
- Programa: reparto, primer cobro y frecuencia (en días hábiles, tal cual vienen: no se convierten
  de días de calendario, lo que es prudente), mínimo de cobro si está verificado, devolución de la
  cuota («Se devuelve con el primer cobro» o «No reembolsable»; otro texto deja el programa fuera).
- Tamaño: precio y el `PerfilProp` (fases con su objetivo y días mínimos y máximos, pérdida diaria
  sobre el inicial o el inicio del día, pérdida máxima fija o `trailing_cierre`).

Nada de lo que el reto necesite y esté sin verificar se rellena con un valor por defecto: ese
empresa, programa o tamaño queda fuera y la salida lo lista al principio. También queda fuera lo
que este modelo de cierres diarios no sabe simular: pérdida máxima `trailing_intradia`, regla de
consistencia, tarifa de EA aparte, EA prohibido, moneda distinta de la base, precio no verificado.

Supuestos (`--supuestos`): solo rellenan datos `sin_verificar`; cada uno aplicado sale en la cabecera
de la salida. Un programa cuyo perfil solo trae la fase 1 (marca «Fase 2 sin ver» en sus
`aproximaciones`) queda fuera salvo que un supuesto `fase_2` aporte la segunda fase.

Supuestos que se mantienen de `escalera.py`: rentabilidad diaria normal de media
Sharpe*vol/raiz(252), igual para todas las cuentas; un solo movimiento de fase por día; la fondeada
cobra el reparto del beneficio y el saldo vuelve al inicial; con la caja se compra el reto más
grande que se pueda pagar; si mueren todas las cuentas se vuelven a comprar las de 5.000 del
principio, como mucho RONDAS veces en total (tope de bolsillo).

Lo nuevo:
- Regla de compra: el reto más grande que se pueda pagar y que quepa bajo el tope de su empresa;
  a igual tamaño, la empresa con más margen bajo su tope; luego el precio menor; luego el orden.
  Cabe si hay margen (tope menos lo comprometido) para su tamaño, y menos retos que el máximo. Lo
  comprometido son todas las cuentas si el tope cuenta los retos, o solo las fondeadas si no.
- Cuentas a la vez (`limites_cuentas` del perfil, si está verificado): una cuenta cuenta, de reto o
  fondeada, en cada límite con el que casa (empresa, tamaño y, si lo dice, programa); no se compra
  si alguno está lleno. Sin el dato no se limita y la cabecera lo dice (optimista).
- Si al pasar el último escalón no hay hueco (máximo de fondeadas, o tope que no cuenta los retos),
  la cuenta se queda en esa fase, expuesta a las reglas, hasta que lo haya.
- `trailing_cierre`: suelo = mínimo(máximo de cierre - pérdida máxima, 0); como `core/propfirm`.
- Una semilla por celda, derivada con un hash estable de (semilla base, días, cuentas, Sharpe,
  volatilidad): cambiar la rejilla no altera las demás celdas.
- Pérdida diaria: se compara el movimiento del día con lo que permite la regla (sobre el inicial:
  `r <= -pct`; sobre el inicio del día: `r <= -pct*(1+equity)`), con cierres diarios.

Uso: uv run python -I docs/objetivo-1m/referencia/escalera_empresas.py [--empresas ftmo,fxify]
     (salida por defecto: docs/objetivo-1m/referencia/salida_empresas.txt)
No usa precios de mercado ni estrategias: no va al registro de pruebas. Código de salida 2 si no
queda nada simulable.
"""

import argparse
import hashlib
import json
import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np

RAIZ = Path(__file__).resolve().parents[3]
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

from core.propfirm.empresa import PerfilEmpresa, cargar_empresa  # noqa: E402

CARPETA = RAIZ / "docs" / "fondeo" / "empresas"
SALIDA = Path(__file__).resolve().parent / "salida_empresas.txt"
SEMILLA = 20261116
RONDAS = 3
OBJ = 1_000_000
INICIAL = 5_000
MANTENER = 20
DIAS = (252, 190, 165)
CUENTAS = (1, 5, 10, 20)
SHARPE = (0.0, 1.0, 1.5, 2.0, 3.0)
VOL = (0.010, 0.015)


# --------------------------------------------------------------------------- modelo de la simulación


@dataclass(frozen=True, slots=True)
class Fase:
    objetivo: float  # fracción del capital
    dias_min: int
    dias_max: int  # días hábiles; 0 sin límite


@dataclass(frozen=True, slots=True)
class Empresa:
    nombre: str
    tope: float
    incluye_retos: bool
    max_retos: int | None  # None: sin límite
    max_fondeadas: int | None


@dataclass(frozen=True, slots=True)
class Producto:
    """Un tamaño de un programa de una empresa, con todo lo que la simulación necesita."""

    e: int  # índice de la empresa
    empresa: str
    programa: str
    capital: float
    precio: float
    fases: tuple[Fase, ...]
    diaria: float  # fracción; 0 sin regla
    diaria_sobre_inicio: bool
    total: float  # fracción; 0 sin regla
    trailing: bool
    reparto: float
    primer: int
    frecuencia: int
    minimo: float | None
    devuelve: bool


@dataclass(frozen=True, slots=True)
class Limite:
    """Cuentas a la vez (retos y fondeadas) de unos tamaños de una empresa (`LimiteCuentas`)."""

    e: int
    programas: frozenset[str]  # vacío: todos los programas de la empresa
    capitales: frozenset[float]
    maximo: int

    def casa(self, p: "Producto") -> bool:
        return p.e == self.e and p.capital in self.capitales and (
            not self.programas or p.programa in self.programas
        )


@dataclass(frozen=True, slots=True)
class Mundo:
    empresas: tuple[Empresa, ...]
    productos: tuple[Producto, ...]
    limites: tuple[Limite, ...] = ()


class _Cuenta:
    __slots__ = ("p", "fase", "eq", "peak", "dias", "cobrada")

    def __init__(self, p: Producto):
        self.p = p
        self.fase = 0  # len(p.fases): fondeada
        self.eq = 0.0
        self.peak = 0.0
        self.dias = 0
        self.cobrada = False


@dataclass(slots=True)
class Resultado:
    toca: bool
    mantiene: bool
    bolsillo: float
    max_fond: float
    cobrado: float  # cobros de las fondeadas
    reembolsos: float  # cuotas devueltas con el primer cobro
    cuotas: float  # todas las cuotas pagadas (bolsillo y caja)
    caja: float  # caja final
    min_caja: float


def camino(
    mundo: Mundo,
    rng,
    sharpe: float,
    vol: float,
    n0: int,
    dias: int,
    rondas: int = RONDAS,
    obj: float = OBJ,
    inicial: float = INICIAL,
    mantener: int = MANTENER,
    auditar=None,
) -> Resultado:
    emp = mundo.empresas
    prods = mundo.productos
    n_e = len(emp)
    r = rng.normal(sharpe * vol / np.sqrt(252), vol, dias)
    cuentas: list[_Cuenta] = []
    usado = [0.0] * n_e  # lo comprometido según la regla de cada empresa
    n_retos = [0] * n_e
    n_fond = [0] * n_e
    caja = bolsillo = cuotas = cobrado = reembolsos = 0.0
    min_caja = 0.0
    rondas_hechas = 1
    toca, seguidos, mantiene, max_fond = False, 0, False, 0.0
    iniciales = [p for p in prods if p.capital == inicial]
    precio_min = min((p.precio for p in prods), default=float("inf"))
    lims = mundo.limites
    n_lim = [0] * len(lims)  # cuentas vivas (retos y fondeadas) de cada límite
    lims_de = {id(p): tuple(j for j, lm in enumerate(lims) if lm.casa(p)) for p in prods}

    def cabe(p: Producto) -> bool:
        e = emp[p.e]
        if e.max_retos is not None and n_retos[p.e] >= e.max_retos:
            return False
        if any(n_lim[j] >= lims[j].maximo for j in lims_de[id(p)]):
            return False
        return e.tope - usado[p.e] >= p.capital

    def alta(p: Producto):
        cuentas.append(_Cuenta(p))
        n_retos[p.e] += 1
        for j in lims_de[id(p)]:
            n_lim[j] += 1
        if emp[p.e].incluye_retos:
            usado[p.e] += p.capital

    def baja(p: Producto):
        for j in lims_de[id(p)]:
            n_lim[j] -= 1

    def comprar_bolsillo():
        nonlocal bolsillo, cuotas
        for _ in range(n0):
            op = [(emp[p.e].tope - usado[p.e], -p.precio, -i, p) for i, p in enumerate(iniciales) if cabe(p)]
            if not op:
                break
            p = max(op, key=lambda x: x[:3])[3]
            alta(p)
            bolsillo += p.precio
            cuotas += p.precio

    comprar_bolsillo()
    for d in range(dias):
        while caja >= precio_min:
            op = [
                (p.capital, emp[p.e].tope - usado[p.e], -p.precio, -i, p)
                for i, p in enumerate(prods)
                if p.precio <= caja and cabe(p)
            ]
            if not op:
                break
            p = max(op, key=lambda x: x[:4])[4]
            caja -= p.precio
            cuotas += p.precio
            alta(p)
        if not cuentas and rondas_hechas < rondas:
            rondas_hechas += 1
            comprar_bolsillo()
        min_caja = min(min_caja, caja)
        rd = r[d]
        vivas = []
        for c in cuentas:
            p = c.p
            e = p.e
            k = len(p.fases)
            contada = emp[e].incluye_retos or c.fase == k
            viva = True
            if p.diaria > 0:
                base = 1.0 + c.eq if p.diaria_sobre_inicio else 1.0
                if rd <= -p.diaria * base:
                    viva = False
            if viva:
                c.eq += rd
                c.dias += 1
                if p.total > 0:
                    suelo = min(c.peak - p.total, 0.0) if p.trailing else -p.total
                    if c.eq <= suelo:
                        viva = False
                    elif p.trailing and c.eq > c.peak:
                        c.peak = c.eq
            if not viva:
                if c.fase == k:
                    n_fond[e] -= 1
                else:
                    n_retos[e] -= 1
                if contada:
                    usado[e] -= p.capital
                baja(p)
                continue
            if c.fase < k:
                f = p.fases[c.fase]
                if c.eq >= f.objetivo and c.dias >= f.dias_min:
                    if c.fase < k - 1:
                        c.fase += 1
                        c.eq = c.peak = 0.0
                        c.dias = 0
                    else:
                        E = emp[e]
                        hueco = (E.max_fondeadas is None or n_fond[e] < E.max_fondeadas) and (
                            E.incluye_retos or usado[e] + p.capital <= E.tope
                        )
                        if hueco:
                            c.fase = k
                            c.eq = c.peak = 0.0
                            c.dias = 0
                            n_retos[e] -= 1
                            n_fond[e] += 1
                            if not E.incluye_retos:
                                usado[e] += p.capital
                elif f.dias_max and c.dias >= f.dias_max:
                    n_retos[e] -= 1
                    if contada:
                        usado[e] -= p.capital
                    baja(p)
                    continue
            else:
                umbral = p.frecuencia if c.cobrada else p.primer
                if c.dias >= umbral and c.eq > 0:
                    pago = p.reparto * c.eq * p.capital
                    if p.minimo is None or pago >= p.minimo:
                        caja += pago
                        cobrado += pago
                        if p.devuelve and not c.cobrada:
                            caja += p.precio
                            reembolsos += p.precio
                        c.cobrada = True
                        c.eq = c.peak = 0.0
                        c.dias = 0
            vivas.append(c)
        cuentas = vivas
        fond = sum(c.p.capital for c in cuentas if c.fase == len(c.p.fases))
        max_fond = max(max_fond, fond)
        if fond >= obj:
            toca = True
            seguidos += 1
            mantiene = mantiene or seguidos >= mantener
        else:
            seguidos = 0
        if auditar is not None:
            auditar(d, cuentas, caja)
    return Resultado(toca, mantiene, bolsillo, max_fond, cobrado, reembolsos, cuotas, caja, min_caja)


# --------------------------------------------------------------------------- rejilla


def semilla_celda(base: int, dias: int, n0: int, sharpe: float, vol: float) -> int:
    """Semilla estable (no usa `hash()`, que cambia entre ejecuciones) de una celda."""
    clave = f"{int(base)}|{int(dias)}|{int(n0)}|{float(sharpe):.6f}|{float(vol):.6f}"
    return int.from_bytes(hashlib.blake2b(clave.encode(), digest_size=8).digest(), "big")


def simular_celda(
    mundo: Mundo, dias: int, n0: int, sharpe: float, vol: float, caminos: int, base: int = SEMILLA,
    **kw,
) -> dict:
    rng = np.random.default_rng(semilla_celda(base, dias, n0, sharpe, vol))
    R = [camino(mundo, rng, sharpe, vol, n0, dias, **kw) for _ in range(caminos)]
    b = np.array([x.bolsillo for x in R])
    return {
        "dias": dias, "n0": n0, "sharpe": sharpe, "vol": vol, "caminos": caminos,
        "toca": float(np.mean([x.toca for x in R])),
        "mantiene": float(np.mean([x.mantiene for x in R])),
        "cobro": float(np.mean([x.cobrado > 0 for x in R])),
        "mediana_max": int(np.median([x.max_fond for x in R])),
        "bolsillo_medio": float(b.mean()),
        "bolsillo_sd": float(b.std(ddof=1)) if len(b) > 1 else 0.0,
        "bolsillo_p90": float(np.percentile(b, 90)),
    }


def linea(c: dict) -> str:
    return (
        f"{c['dias']} {c['n0']:2d} {c['sharpe']:3.1f} {c['vol']*100:3.1f}% | {c['toca']*100:5.1f}% | "
        f"{c['mantiene']*100:5.1f}% | {c['cobro']*100:5.1f}% | {c['mediana_max']:>8} | "
        f"{c['bolsillo_medio']:6.0f} | {c['bolsillo_p90']:6.0f}"
    )


def rejilla(mundo, dias=DIAS, cuentas=CUENTAS, sharpe=SHARPE, vol=VOL, caminos=2000, base=SEMILLA, **kw):
    return [
        simular_celda(mundo, di, n0, sh, v, caminos, base, **kw)
        for di in dias
        for n0 in cuentas
        for sh in sharpe
        for v in vol
    ]


# --------------------------------------------------------------------------- de los perfiles al mundo


def _falta(d, nombre: str, faltas: list[str]) -> bool:
    if d.estado != "verificado":
        faltas.append(f"{nombre} {d.estado.replace('_', ' ')}")
        return True
    return False


FASE_2_SIN_VER = "Fase 2 sin ver"  # marca en `aproximaciones`: el perfil lleva solo la fase 1


def _fase_extra(prog, sp, etq: str, aplicados: list[str] | None):
    """(fase a añadir | None, motivo de exclusión | None) para un programa cuyo perfil está incompleto
    (una `aproximaciones` que empieza por `FASE_2_SIN_VER`). Sin supuesto `fase_2` el programa queda
    fuera; con él se añade esa fase (objetivo, días mínimos, días máximos) a todos sus tamaños. Un
    programa completo no se toca nunca."""
    if not any(a.startswith(FASE_2_SIN_VER) for a in prog.aproximaciones):
        return None, None
    s = sp.get("fase_2")
    if not s:
        return None, "fase 2 sin ver y sin supuesto (el perfil solo trae la fase 1)"
    v = s["valor"]
    f = Fase(v["objetivo_pct"] / 100, int(v.get("dias_min", 0)), int(v.get("dias_max", 0)))
    if aplicados is not None:
        aplicados.append(
            f"{etq} fase 2 = objetivo {v['objetivo_pct']:g} %, mínimo {f.dias_min} días: {s['motivo']}"
        )
    return f, None


def _devolucion(texto: str | None) -> bool | None:
    t = (texto or "").strip().lower()
    if t.startswith("se devuelve con el primer cobro"):
        return True
    if t.startswith("no reembolsable"):
        return False
    return None


def _sup(d, sup, clave: str, etq: str, aplicados: list[str] | None):
    """Rellena un dato `sin_verificar` con su supuesto, si lo hay. Un dato verificado (o que no
    aplica) nunca se toca. Cada supuesto aplicado se anota en `aplicados`."""
    if d.estado != "sin_verificar" or not sup or clave not in sup:
        return d
    s = sup[clave]
    if aplicados is not None:
        aplicados.append(f"{etq} = {s['valor']}: {s['motivo']}")
    return d.model_copy(update={"estado": "verificado", "valor": s["valor"]})


def preparar(
    empresas: list[PerfilEmpresa], moneda: str = "USD", inicial: float = INICIAL,
    supuestos: dict | None = None, aplicados: list[str] | None = None,
):
    """De los perfiles al `Mundo` simulable. Devuelve (mundo, entran, fuera): `entran` son líneas
    de texto y `fuera` pares (qué, [motivos]) de lo que no se simula y por qué.

    `supuestos` (opcional, `--supuestos`): {nombre de empresa: {"empresa": {campo: {valor, motivo}},
    "programas": {programa: {"cobro.primer_dia": ..., "devolucion_cuota": ...,
    "devolucion_interpretada": ..., "precios": {capital: ...}, "fase_2": {valor: {objetivo_pct,
    dias_min, dias_max}, motivo}}}}. Solo rellena lo `sin_verificar`; `fase_2` completa un perfil
    que lleva la marca `FASE_2_SIN_VER` en `aproximaciones` (sin supuesto, ese programa queda fuera);
    `devolucion_interpretada` solo da sentido (True/False) a un texto verificado que el guion no
    entiende, sin cambiarlo. Lo aplicado se anota en `aplicados`."""
    emp_sim: list[Empresa] = []
    prods: list[Producto] = []
    limites: list[Limite] = []
    entran: list[str] = []
    fuera: list[tuple[str, list[str]]] = []
    for pe in empresas:
        faltas: list[str] = []
        sup_e = (supuestos or {}).get(pe.nombre, {})
        if pe.moneda != moneda:
            faltas.append(f"moneda {pe.moneda} (la simulación va en {moneda}, sin conversión)")
        dat = {}
        for nombre in ("tope_operador", "tope_incluye_retos", "max_cuentas_retos", "max_cuentas_fondeadas"):
            dat[nombre] = _sup(getattr(pe, nombre), sup_e.get("empresa"), nombre, f"{pe.nombre} {nombre}", aplicados)
            _falta(dat[nombre], nombre, faltas)
        ok_emp = not faltas
        if not ok_emp:
            fuera.append((pe.nombre + " (empresa entera)", faltas))
        e = len(emp_sim)
        if ok_emp:
            lc = pe.limites_cuentas
            if lc is not None and lc.estado == "verificado" and lc.valor:
                for x in lc.valor:
                    limites.append(Limite(e, frozenset(x.programas), frozenset(float(c) for c in x.capitales), x.maximo))
                txt = "; ".join(
                    f"{x.maximo} a la vez de {'/'.join(f'{c:g}' for c in x.capitales)}"
                    + (f" ({', '.join(x.programas)})" if x.programas else "")
                    for x in lc.valor
                )
                entran.append(f"{pe.nombre}: cuentas a la vez: {txt}")
            else:
                entran.append(f"{pe.nombre}: límite de cuentas a la vez sin leer; no se limita (optimista)")
            lim = lambda d: None if d.valor == "sin_limite" else int(d.valor)
            emp_sim.append(
                Empresa(
                    pe.nombre, float(dat["tope_operador"].valor), bool(dat["tope_incluye_retos"].valor),
                    lim(dat["max_cuentas_retos"]), lim(dat["max_cuentas_fondeadas"]),
                )
            )
        for prog in pe.programas:
            fp: list[str] = []
            sp = sup_e.get("programas", {}).get(prog.nombre, {})
            etq = f"{pe.nombre} / {prog.nombre}"
            primer = _sup(prog.cobro.primer_dia, sp, "cobro.primer_dia", f"{etq} cobro.primer_dia", aplicados)
            frec = _sup(prog.cobro.frecuencia_dias, sp, "cobro.frecuencia_dias", f"{etq} cobro.frecuencia_dias", aplicados)
            repa = _sup(prog.cobro.reparto, sp, "cobro.reparto", f"{etq} cobro.reparto", aplicados)
            devc = _sup(prog.devolucion_cuota, sp, "devolucion_cuota", f"{etq} devolucion_cuota", aplicados)
            _falta(primer, "cobro.primer_dia", fp)
            _falta(frec, "cobro.frecuencia_dias", fp)
            _falta(repa, "cobro.reparto", fp)
            dev = None
            if not _falta(devc, "devolucion_cuota", fp):
                dev = _devolucion(devc.valor)
                if dev is None and "devolucion_interpretada" in sp:
                    s = sp["devolucion_interpretada"]
                    dev = bool(s["valor"])
                    if aplicados is not None:
                        aplicados.append(
                            f"{etq} devolucion_cuota (texto verificado «{devc.valor}») "
                            f"interpretada como {'se devuelve con el primer cobro' if dev else 'no se devuelve'}: {s['motivo']}"
                        )
                if dev is None:
                    fp.append(f"devolucion_cuota no interpretable: «{devc.valor}»")
            f2, motivo_f2 = _fase_extra(prog, sp, etq, aplicados)
            if motivo_f2:
                fp.append(motivo_f2)
            if prog.ea.permitido.estado == "verificado" and prog.ea.permitido.valor is False:
                fp.append("EA prohibido")
            if prog.ea.tarifa.estado == "verificado" and (prog.ea.tarifa.valor or 0) > 0:
                fp.append(f"tarifa de EA aparte de {prog.ea.tarifa.valor:g} (no modelada)")
            if not prog.tamanos:
                fp.append("sin tamaños leídos (precios y reglas del reto)")
            minimo = prog.cobro.minimo.valor if prog.cobro.minimo.estado == "verificado" else None
            elegidos: list[Producto] = []
            for t in prog.tamanos:
                ft: list[str] = []
                precio = _sup(t.precio, sp.get("precios"), f"{t.capital:g}", f"{etq} {t.capital:g} precio", aplicados)
                _falta(precio, "precio", ft)
                if t.perfil is None:
                    ft.append("sin perfil (reglas del reto)")
                else:
                    pf = t.perfil
                    if pf.total_tipo == "trailing_intradia":
                        ft.append("pérdida máxima trailing_intradia (no simulable con cierres diarios)")
                    if pf.consistencia_pct > 0:
                        ft.append(f"regla de consistencia del {pf.consistencia_pct:g} % (no simulada)")
                    if f2 is not None and len(pf.fases) != 1:
                        ft.append("el supuesto de la fase 2 solo completa un perfil de una fase")
                tmax = prog.ea.tamano_max
                if tmax.estado == "verificado" and t.capital > (tmax.valor or 0):
                    ft.append(f"por encima del tamaño máximo con EA ({tmax.valor:g})")
                if ft:
                    fuera.append((f"{pe.nombre} / {prog.nombre} {t.capital:g}", ft))
                    continue
                if fp or not ok_emp:
                    continue
                pf = t.perfil
                elegidos.append(
                    Producto(
                        e, pe.nombre, prog.nombre, float(t.capital), float(precio.valor),
                        tuple(Fase(f.objetivo_pct / 100, f.dias_min, f.dias_habiles_max) for f in pf.fases)
                        + ((f2,) if f2 is not None else ()),
                        pf.perdida_diaria_pct / 100, pf.diaria_sobre == "inicio_dia",
                        pf.perdida_total_pct / 100, pf.total_tipo == "trailing_cierre",
                        repa.valor / 100, int(primer.valor),
                        int(frec.valor),
                        None if minimo is None else float(minimo), bool(dev),
                    )
                )
            if fp:
                fuera.append((f"{pe.nombre} / {prog.nombre} (programa entero)", fp))
            elif ok_emp and elegidos:
                prods += elegidos
                tams = ", ".join(f"{x.capital:g} ({x.precio:g})" for x in elegidos)
                nota = "" if minimo is not None else "; mínimo de cobro sin verificar: no se aplica"
                entran.append(f"{pe.nombre} / {prog.nombre}: {tams}{nota}")
    # Una empresa sin productos no pinta nada en la compra, pero se queda: sus índices valen.
    return Mundo(tuple(emp_sim), tuple(prods), tuple(limites)), entran, fuera


def informe(nombres, entran, fuera, mundo, inicial, aplicados=None) -> list[str]:
    out = [f"Empresas leídas: {', '.join(nombres)}"]
    if aplicados:
        out.append("Supuestos aplicados (no son datos verificados):")
        out += [f"  {x}" for x in aplicados]
    out.append("Entran en la simulación (programa: tamaños y precio):")
    out += [f"  {x}" for x in entran] or ["  ninguna"]
    out.append("Fuera por datos sin verificar o no simulables:")
    for que, motivos in fuera:
        out.append(f"  {que}: " + "; ".join(motivos))
    if not fuera:
        out.append("  nada")
    if mundo.productos and not any(p.capital == inicial for p in mundo.productos):
        out.append(f"  AVISO: ningún reto de {inicial:g} entre los que entran: no se puede empezar")
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Escalera de fondeo con las reglas de las empresas")
    ap.add_argument("--carpeta", default=str(CARPETA))
    ap.add_argument("--empresas", default="", help="nombres de fichero sin .json, separados por comas")
    ap.add_argument("--salida", default=str(SALIDA))
    ap.add_argument("--caminos", type=int, default=2000)
    ap.add_argument("--dias", default=",".join(map(str, DIAS)))
    ap.add_argument("--cuentas", default=",".join(map(str, CUENTAS)))
    ap.add_argument("--sharpe", default=",".join(map(str, SHARPE)))
    ap.add_argument("--vol", default=",".join(map(str, VOL)))
    ap.add_argument("--semilla", type=int, default=SEMILLA)
    ap.add_argument("--rondas", type=int, default=RONDAS)
    ap.add_argument("--objetivo", type=float, default=OBJ)
    ap.add_argument("--inicial", type=float, default=INICIAL)
    ap.add_argument("--mantener", type=int, default=MANTENER)
    ap.add_argument("--moneda", default="USD")
    ap.add_argument("--supuestos", default="", help="JSON de supuestos para los campos sin verificar")
    a = ap.parse_args(argv)
    carpeta = Path(a.carpeta)
    nombres = [x.strip() for x in a.empresas.split(",") if x.strip()] or sorted(
        p.stem for p in carpeta.glob("*.json")
    )
    lista = lambda s, tipo: [tipo(x) for x in s.split(",") if x.strip()]
    perfiles = []
    for n in nombres:
        ruta = carpeta / f"{n}.json"
        if not ruta.is_file():
            print(f"No existe el perfil {ruta}", file=sys.stderr)
            return 2
        perfiles.append(cargar_empresa(ruta))
    sup = None
    if a.supuestos:
        sup = json.loads(Path(a.supuestos).read_text(encoding="utf-8")).get("empresas", {})
    aplicados: list[str] = []
    mundo, entran, fuera = preparar(perfiles, a.moneda, a.inicial, sup, aplicados)
    cab = informe(nombres, entran, fuera, mundo, a.inicial, aplicados)
    simulable = bool(mundo.productos) and any(p.capital == a.inicial for p in mundo.productos)
    cab_tabla = [
        f"N={a.caminos} caminos por celda; RONDAS={a.rondas}; semilla base {a.semilla} (una por celda)",
        "dias n0 sharpe vol | toca 1M | mantiene 20d | algun cobro | mediana max fondeado | bolsillo medio | bolsillo p90",
    ]
    salida = Path(a.salida)
    if not simulable:
        msg = "No queda nada simulable con estos perfiles (ver arriba qué falta de cada empresa)."
        salida.write_text("\n".join(cab + ["", msg]) + "\n", encoding="utf-8")
        print("\n".join(cab + ["", msg]), file=sys.stderr)
        return 2
    filas = []
    kw = dict(rondas=a.rondas, obj=a.objetivo, inicial=a.inicial, mantener=a.mantener)
    for c in rejilla(
        mundo, lista(a.dias, int), lista(a.cuentas, int), lista(a.sharpe, float), lista(a.vol, float),
        a.caminos, a.semilla, **kw,
    ):
        filas.append(linea(c))
    salida.write_text("\n".join(cab + [""] + cab_tabla + filas) + "\n", encoding="utf-8")
    print(f"Escrito {salida} ({len(filas)} celdas)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
