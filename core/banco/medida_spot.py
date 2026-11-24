"""El adaptador de la campaña spot: del motor a lo que necesita la cartera (fase 17, plan §3 a §5,
ADR-0063).

`medir_combinacion` ejecuta un grafo de `generador_spot` en un activo y un tramo `[desde, hasta)`
**con el motor normal** (costes activos, comisión de ADR-0064, swap, lotes exactos) y construye lo
que piden `cartera_spot`, `cuenta_cartera` y `contraste_cartera`:

- la serie diaria de rendimientos y los días con posición, para la `Candidata` (con el Sharpe de
  cada mitad del tramo: `Candidata.de_serie`);
- las `Operacion` a riesgo base (`riesgo_pct / 100`), con el valor del punto a la entrada y a la
  salida, el margen por lote y el coste (comisión + swap) por lote, todo en moneda de la cuenta y
  tal como los cobró el motor; y las `Barras` H1 para marcar a mercado;
- la **referencia de ADR-0005** de la combinación, como serie diaria alineada con la de la regla:
  `azar` (el valor esperado de entradas estratificadas por trimestre y hora, con la misma
  dirección, distancias y salida por tiempo) y `diaria` (el control de beta: entrar cada día a la
  hora mediana). Reutiliza `significacion` (`posiciones`, `estratificador`, `gemelos_k`,
  `referencia_diaria`): aquí solo se pasa de R por entrada a rendimiento por día;
- los datos de los filtros del plan §3: operaciones, coste frente a la ganancia bruta media y si
  sigue en positivo con el diferencial ×1,5.

**Unidades de la referencia.** Cada entrada de la referencia vale `R × riesgo_pct / 100` el día en
que sale (la regla, con su equity marcada, mueve lo mismo de otra manera: el día de salida frente
al flotante, ceros de media). La referencia lleva el diferencial y el slippage (van en `R`, como en
`significacion`).

**La referencia paga los costes de su regla (versión 2 de la medida, 2026-11-23).** En la versión 1
la referencia no llevaba la comisión ni el swap y la regla sí los pagaba: con señales al azar la
regla perdía siempre frente a su referencia y el contraste salía sesgado hacia 1 (la calibración dio
KS p = 5e-21, con el 31 % de los p por encima de 0,9). Con `referencia_con_costes`, cada entrada de
cada referencia (azar y diaria) paga además, en las mismas unidades (R × riesgo), la **comisión más
el swap medios por operación de su regla en ese mismo tramo**: `coste_medio_r`, calculado de las
operaciones del motor como `(comisión − swap) × conv(salida) / riesgo` (es lo que el motor cobró y
anotó). Así la referencia paga, por construcción, lo mismo que la regla en media.

Por qué la media y no el coste de cada gemelo con sus propias noches y su propio stop: se probó
(cada gemelo con las fórmulas del motor) y la comisión sale idéntica, pero el swap no: en las reglas
de stop y objetivo los gemelos de ADR-0005 salen, además, por el tiempo que duró la posición real
(`limite_tiempo`), de modo que duran menos que la regla y pagan casi la mitad de swap (en la
referencia diaria, que usa la duración mediana, ninguno). El coste por gemelo habría dejado la
referencia más barata que su regla y el sesgo, al revés, en contra del contraste. La media por
operación de la regla no depende de cómo duren los gemelos. Lo que se pierde es que el coste de una
entrada no varía con su stop ni con sus noches: no mueve la media del contraste, que es lo que
decide. Aviso: el coste medio sale de las operaciones de la propia regla en el tramo, y el swap de
una operación ganadora (que dura más) pesa algo más que el de una perdedora; es un efecto de segundo
orden y, si acaso, va en contra de la regla.

**La campaña en D1 (fase 18, ADR-0065), con `d1=True`.** Cambia la referencia, no el motor:

- **Reglas de dos lados (H1–H5, grafos «ambos»): el signo al azar.** La referencia son las mismas
  posiciones (las mismas barras de entrada, el mismo tamaño y la misma duración) con la dirección
  sorteada al 50 % (`_referencia_signo`: los gemelos del motor con el signo al azar, con su
  diferencial y su slippage, y la comisión y el swap medios de la regla de la versión 2). La
  pregunta es la de la hipótesis: ¿acierta la dirección más que una moneda? La referencia de
  ADR-0005, que conserva la dirección, gana casi lo mismo que una tendencia de meses y no ve nada
  (la calibración sintética lo muestra: `tests/calibration/test_calibracion_signo_al_azar.py`).
  Aviso: un activo con deriva y una regla con más largos que cortos cobran la deriva frente a una
  moneda al 50 %: es lo que la referencia mide, y la calibración con señales barajadas lo enseñará.
- **Reglas de un lado (H6–H7): la referencia de ADR-0005** (más el control de beta), con los
  gemelos estratificados por **trimestre y día de la semana** (`estratos_d1`; la hora se queda solo
  para que los gemelos entren a la apertura del día, como la regla).
- **Aparte y descriptivo:** `descriptivo["comprar_y_mantener"]`, el activo comprado y mantenido con
  la misma exposición (la fracción de días con posición de la regla y la misma unidad de riesgo);
  no cuenta en `p_referencia` ni en ningún filtro.
- `n_stops`: cuántas operaciones cerró el stop del tamaño (`generador_d1.STOP_TAMANO_ATR`).

**El swap, con y sin.** Solo existe el swap de hoy: `sin_swap(ctx)` da el mismo contexto con el
swap de la ficha a cero, y P1-a pide pasar con los dos (`campana_d1`).

**Registro.** Cada ejecución se anota: la de la regla como `backtest` con `cuenta_seleccion` el que
diga quien llama (`seleccion=True` en el descubrimiento; `False` en la confirmación descriptiva y
en la calibración), y las variantes (diferencial ×1,5, sin costes) y las referencias como pruebas
que no cuentan para la selección. Todo antes del corte del holdout: el contexto no admite otra cosa
(ADR-0003).
"""

from dataclasses import dataclass, field, replace

import numpy as np

from core.banco import cartera_spot as cs
from core.banco.calibracion import senal_al_azar
from core.banco.cartera_spot import Candidata, FiltrosDescubrimiento
from core.banco.contraste_cartera import ComponenteSintetico, contraste_bloques
from core.banco.cuenta_cartera import Barras, Operacion, ParametrosCuenta
from core.banco.generador_spot import GrafoSpot
from core.binarias import hora_de_entrada
from core.campana.medir import Tramos
from core.data.ficha import FichaSimbolo
from core.data.formato import ts_a_iso
from core.data.tiempo import Calendario
from core.engine import nucleo as nu
from core.engine.mercado import Mercado
from core.engine.motor import Config, Resultado, ejecutar_plan
from core.flujos.backtest import costes_de, params_cuenta, params_de
from core.graph.hash import hash_familia, hash_logica
from core.trials.registro import Prueba, TipoPrueba
from core.validate.contexto import Contexto
from core.validate.significacion import (
    GEMELOS_POR_LOTE,
    Posiciones,
    de_calendario,
    estratificador,
    gemelos_k,
    lados,
    posiciones,
    referencia_diaria,
)
from core.validate.tramos import metricas_tramo

SORTEOS = 100  # entradas estratificadas por posición real: el valor esperado de la referencia
REMUESTREOS = 1000  # del contraste de cada combinación (el de la cartera usa 10.000)
MIN_DIAS_CONTRASTE = 20
# La versión del método de medida. 1: la referencia sin comisión ni swap (primer intento de la
# calibración); 2: la referencia paga los costes medios de su regla (`referencia_con_costes`).
# Va en los parámetros de la matriz de la campaña: cambiarla cambia su huella.
VERSION_MEDIDA = 2
# La versión 3 es la de la campaña en D1 (fase 18): la referencia de signo al azar en las reglas de
# dos lados y los gemelos estratificados por trimestre y día de la semana en las de un lado.
VERSION_MEDIDA_D1 = 3


def config_spot(**cambios: float | int | bool | str) -> Config:
    """El motor de la campaña: costes activos y lotes exactos (plan §3)."""
    return Config(lotes="exactos", **cambios)  # type: ignore[arg-type]


@dataclass(frozen=True, eq=False)
class SerieReferencia:
    tipo: str  # «azar», «diaria» o «todas_las_barras»
    rend: np.ndarray  # un valor por día de `MedidaSpot.dias`
    entradas: int  # cuántas entradas tiene la referencia (la media, en `azar`)
    p: float  # p-valor por bloques de «la regla le gana» (1 si no se puede contrastar)


@dataclass(frozen=True, eq=False)
class MedidaSpot:
    grafo: GrafoSpot
    desde: int
    hasta: int
    tramo: str
    dias: np.ndarray  # un valor por día del bróker con barras en el tramo
    rend: np.ndarray  # a riesgo base, sobre la equity marcada al cierre de cada día (motor)
    posicion: np.ndarray  # bool: hubo posición ese día
    operaciones: list[Operacion]  # a riesgo base; `con_factor` las escala
    barras: Barras
    n_operaciones: int
    neto: float  # dinero del motor, sobre `capital`
    capital: float
    sharpe: float
    coste_pct_bruta: float  # coste medio por operación / ganancia bruta media (inf si no gana)
    positivo_spread_x15: bool | None  # None si no se midió
    referencias: dict[str, SerieReferencia] = field(default_factory=dict)
    coste_medio_r: float = 0.0  # lo que la referencia paga por entrada, en R (0 sin la opción)
    descartes: dict[str, int] = field(default_factory=dict)
    avisos: list[str] = field(default_factory=list)
    # Series aparte, solo descriptivas (no cuentan en `p_referencia` ni en los filtros): en D1,
    # «comprar_y_mantener» con la misma exposición.
    descriptivo: dict[str, np.ndarray] = field(default_factory=dict)
    n_stops: int = 0  # operaciones cerradas por el stop del tamaño (D1)
    # Para juntar los filtros de coste y de diferencial de varias medidas en una cartera (fase 18):
    # ganancia bruta y coste medios por operación y neto con el diferencial ×1,5, en dinero del
    # motor a riesgo base (None sin la variante).
    bruta_media: float = 0.0
    coste_medio: float = 0.0
    neto_x15: float | None = None

    @property
    def id(self) -> str:
        return self.grafo.clave

    @property
    def p_referencia(self) -> float:
        """Tiene que ganar a las dos referencias (ADR-0005): el mayor de sus p-valores."""
        return max((r.p for r in self.referencias.values()), default=1.0)

    def candidata(
        self, *, hasta_dia: int | None = None, q_bh: float | None = None, ya_mirada: bool = False
    ) -> Candidata:
        """La candidata del tramo: sus series cortadas en `hasta_dia` (por defecto, el último día)
        y el Sharpe de cada mitad. Con `q_bh` (cuando ya se corrigieron las 416), con los datos de
        los filtros del plan §3."""
        hasta_dia = int(self.dias[-1]) if hasta_dia is None else hasta_dia
        filtros = (
            None
            if q_bh is None
            else FiltrosDescubrimiento(
                self.n_operaciones, q_bh, self.coste_pct_bruta, bool(self.positivo_spread_x15)
            )
        )
        g = self.grafo
        return Candidata.de_serie(
            self.id, g.simbolo, g.lado, g.entrada.familia, self.dias, self.rend, self.posicion,
            hasta_dia, filtros, ya_mirada,
        )  # fmt: skip


def con_factor(operaciones: list[Operacion], factor: float) -> list[Operacion]:
    """Las operaciones con el riesgo escalado por el factor de riesgo del componente (§4)."""
    return [replace(o, riesgo=o.riesgo * factor) for o in operaciones]


def a_componente(
    descubrimiento: MedidaSpot,
    confirmacion: MedidaSpot,
    tipo_ref: str = "azar",
    *,
    hasta_dia: int | None = None,
    q_bh: float | None = None,
    ya_mirada: bool = False,
) -> ComponenteSintetico:
    """Lo que consume `contraste_cartera.cadena`: la candidata del descubrimiento y, aparte, las
    series de la confirmación con su referencia (el nombre «sintético» viene de la calibración)."""
    if descubrimiento.id != confirmacion.id:
        raise ValueError("el descubrimiento y la confirmación son de combinaciones distintas")
    ref = confirmacion.referencias[tipo_ref]
    return ComponenteSintetico(
        descubrimiento.candidata(hasta_dia=hasta_dia, q_bh=q_bh, ya_mirada=ya_mirada),
        confirmacion.dias,
        confirmacion.rend,
        ref.rend,
    )


def parametros_cuenta(
    ficha: FichaSimbolo,
    capital: float,
    calendario: Calendario,
    *,
    exactos: bool = True,
    **cambios: float | bool,
) -> ParametrosCuenta:
    """Los parámetros de la cuenta de la cartera con los lotes de la ficha (`exactos`: sin
    redondeo ni mínimo, como la validación del plan §3) y el calendario del bróker."""
    paso = 1e-9 if exactos else ficha.lote_paso
    minimo = 1e-9 if exactos else ficha.lote_min
    return ParametrosCuenta(
        capital,
        paso,
        minimo,
        ficha.lote_max,
        calendario=calendario,
        **cambios,  # type: ignore[arg-type]
    )


# --- Del motor a la cuenta ----------------------------------------------------------------------


def barras_de(m: Mercado, simbolo: str) -> Barras:
    """Las barras de la estrategia (H1) del mercado, para marcar a mercado."""
    b = m.barra
    vp = m.ficha.contrato * m.conversion[m.i0]
    return Barras(simbolo, b.ts, b.dia, b.o, b.ao, b.h, b.lo, b.ah, b.al, b.c, b.ac, vp)


def operaciones_de(m: Mercado, r: Resultado, g: GrafoSpot) -> list[Operacion]:
    """Las operaciones del motor como `Operacion` a riesgo base. Lo que el motor ya calculó se
    copia: los precios con el diferencial y el slippage, la distancia al stop, y la comisión y el
    swap convertidos con la cotización de la barra de salida (`neto = (bruto − com + swap) × conv`).
    El valor del punto de la entrada dimensiona (lote = riesgo / (dist × contrato × conv)) y el
    de la salida cobra."""
    t = r.operaciones
    if t.num_rows == 0:
        return []
    col = {n: t.column(n).to_numpy(zero_copy_only=False) for n in t.column_names}
    conv, contrato = m.conversion, m.ficha.contrato
    k_e, k_s = col["k_entrada"].astype(np.int64), col["k_salida"].astype(np.int64)
    lotes = col["lotes"]
    vp_e, vp_s = contrato * conv[k_e], contrato * conv[k_s]
    margen = contrato * col["precio_entrada"] * conv[k_e] / r.config.apalancamiento
    coste = (col["comision"] - col["swap"]) * conv[k_s] / np.where(lotes > 0, lotes, 1.0)
    riesgo = g.riesgo_pct / 100.0
    return [
        Operacion(
            componente=g.clave, simbolo=g.simbolo, direccion=int(col["direccion"][i]),
            t_entrada=int(col["entrada_ts"][i]), t_salida=int(col["salida_ts"][i]),
            precio_entrada=float(col["precio_entrada"][i]),
            precio_salida=float(col["precio_salida"][i]),
            dist_stop=float(col["dist_stop"][i]), riesgo=riesgo, valor_punto=float(vp_e[i]),
            margen_lote=float(margen[i]), coste_lote=float(coste[i]),
            valor_punto_salida=float(vp_s[i]),
        )
        for i in range(t.num_rows)
    ]  # fmt: skip


def _dias_con_posicion(m: Mercado, r: Resultado, dias: np.ndarray) -> np.ndarray:
    t = r.operaciones
    out = np.zeros(len(dias), bool)
    if t.num_rows == 0:
        return out
    d_e = m.base.dia[t.column("k_entrada").to_numpy().astype(np.int64)]
    d_s = m.base.dia[t.column("k_salida").to_numpy().astype(np.int64)]
    i0 = np.searchsorted(dias, d_e, side="left")
    i1 = np.searchsorted(dias, d_s, side="right")
    marca = np.zeros(len(dias) + 1, np.int64)
    np.add.at(marca, i0, 1)
    np.add.at(marca, i1, -1)
    out = np.cumsum(marca)[: len(dias)] > 0
    return out


# --- La referencia de ADR-0005 como serie diaria -------------------------------------------------


def _a_diario(
    m: Mercado, dias: np.ndarray, k_salida: np.ndarray, r_valor: np.ndarray, escala: float
) -> np.ndarray:
    """La suma de lo que valen las entradas (en R) el día en que salen, por `escala`."""
    i = np.minimum(np.searchsorted(dias, m.base.dia[k_salida]), len(dias) - 1)
    out: np.ndarray = np.bincount(i, weights=r_valor, minlength=len(dias)) * escala
    return out


def coste_medio_r(m: Mercado, r: Resultado) -> float:
    """La comisión menos el swap medios por operación de la regla, en R: `(comisión − swap) ×
    conv(salida) / riesgo` de cada operación (el dinero que cobró el motor entre el riesgo que
    anotó). Es lo que paga cada entrada de la referencia en la versión 2 de la medida."""
    t = r.operaciones
    if t.num_rows == 0:
        return 0.0
    col = {n: t.column(n).to_numpy(zero_copy_only=False) for n in t.column_names}
    riesgo = col["riesgo"]
    ok = riesgo > 0
    if not ok.any():
        return 0.0
    k_s = col["k_salida"].astype(np.int64)
    coste = (col["comision"] - col["swap"]) * m.conversion[k_s] / np.where(ok, riesgo, 1.0)
    return float(coste[ok].mean())


def estratos_d1(m: Mercado) -> np.ndarray:
    """Los estratos de la campaña en D1 (ADR-0065), uno por barra base: trimestre y día de la
    semana del bróker (y la hora, que en D1 es siempre la apertura del día: solo sirve para que los
    gemelos entren a la apertura, como la regla)."""
    b = m.base
    mes = b.dia.astype("datetime64[D]").astype("datetime64[M]").astype(np.int64)
    estr: np.ndarray = ((mes // 3) * 7 + b.dia_semana) * 24 + b.hora_broker // 60
    return estr


def _referencia_azar(
    m: Mercado,
    r: Resultado,
    cfg: Config,
    g: GrafoSpot,
    pos: Posiciones,
    dias: np.ndarray,
    sorteos: int,
    semilla: int,
    coste_r: float = 0.0,
    d1: bool = False,
) -> np.ndarray:
    """El valor esperado, día a día, de entradas estratificadas por trimestre y hora (ADR-0005):
    el promedio de `sorteos` juegos de gemelos. Cada gemelo paga además `coste_r` (R) de comisión
    y swap (versión 2 de la medida). En D1 (`d1`), por trimestre y día de la semana."""
    sortear = estratificador(m, pos, not de_calendario(g.grafo), estratos_d1(m) if d1 else None)
    rng = np.random.default_rng([semilla, 17])
    n_pos = len(pos)
    filas = max(1, GEMELOS_POR_LOTE // n_pos)
    total = np.zeros(len(dias))
    escala = g.riesgo_pct / 100.0 / sorteos
    for f0 in range(0, sorteos, filas):
        f = min(filas, sorteos - f0)
        kk = sortear(rng, f)
        res, xi = gemelos_k(
            m, r, cfg, kk.ravel(), np.tile(pos.d, f), np.tile(pos.dist_stop, f),
            np.tile(pos.dist_obj, f), np.tile(pos.orden, f), np.tile(pos.duracion, f),
        )  # fmt: skip
        total += _a_diario(m, dias, xi, res - coste_r, escala)
    return total


def _referencia_signo(
    m: Mercado,
    r: Resultado,
    cfg: Config,
    g: GrafoSpot,
    pos: Posiciones,
    dias: np.ndarray,
    sorteos: int,
    semilla: int,
    coste_r: float = 0.0,
    modo: str = "moneda",
) -> np.ndarray:
    """La referencia de signo al azar (ADR-0065), día a día: las **mismas posiciones** (las mismas
    barras base de entrada, la distancia del stop del tamaño, la duración y el tamaño de la regla)
    con la dirección sorteada al 50 %, en el promedio de `sorteos` sorteos. Cada gemelo lleva el
    diferencial y el slippage del motor y paga además `coste_r` de comisión y swap (R), como la
    referencia de la versión 2. Solo cambia el signo: lo que la regla gane de más es dirección.

    `modo` (`parametros.medida.referencia_signo`): «moneda» (el 50 % por posición), «permutacion»
    (los signos de la regla repartidos al azar entre sus posiciones) o «rotacion»: los gemelos
    **conservan el signo y la duración de cada posición** y se mueven todos juntos un desplazamiento
    al azar de días (circular, dentro de los datos). Conserva la exposición neta en días (largos
    menos cortos) y rompe solo la alineación con el precio: una regla sin información la conserva
    (aunque el activo tenga deriva y la regla pase más días largos que cortos), y una que sigue
    regímenes la pierde."""
    rng = np.random.default_rng([semilla, 18])
    n_pos = len(pos)
    if modo == "rotacion":
        cand = m.i0[m.i0 < m.base.n - 1]
        tope = int(np.searchsorted(cand, m.base.n - 2 - int(pos.duracion.max())))
        if tope < 2:
            modo = "permutacion"  # no hay sitio para desplazar: lo más parecido
        else:
            j0 = np.searchsorted(cand, pos.k) % tope
    filas = max(1, GEMELOS_POR_LOTE // n_pos)
    total = np.zeros(len(dias))
    escala = g.riesgo_pct / 100.0 / sorteos
    for f0 in range(0, sorteos, filas):
        f = min(filas, sorteos - f0)
        ks = np.tile(pos.k, f)
        if modo == "rotacion":
            desp = rng.integers(1, tope, (f, 1))
            ks = cand[(j0[None, :] + desp) % tope].ravel()
            signo = np.tile(pos.d.astype(float), (f, 1))
        elif modo == "permutacion":  # los signos de la regla, repartidos entre sus posiciones
            signo = rng.permuted(np.tile(pos.d.astype(float), (f, 1)), axis=1)
        else:
            signo = rng.integers(0, 2, (f, n_pos)) * 2.0 - 1.0
        res, xi = gemelos_k(
            m, r, cfg, ks, signo.ravel(), np.tile(pos.dist_stop, f),
            np.tile(pos.dist_obj, f), np.tile(pos.orden, f), np.tile(pos.duracion, f),
        )  # fmt: skip
        total += _a_diario(m, dias, xi, res - coste_r, escala)
    return total


def _comprar_y_mantener(
    m: Mercado, r: Resultado, g: GrafoSpot, dias: np.ndarray, posicion: np.ndarray
) -> np.ndarray:
    """Descriptivo (ADR-0065): el activo comprado y mantenido, con la misma exposición que la regla
    (la fracción de días con posición) y la misma unidad de riesgo (la distancia del stop del
    tamaño, ATR(20) × `STOP_TAMANO_ATR`, de la barra anterior). Un valor por día de `dias`, en las
    unidades de las referencias (R × riesgo). Sin costes: es solo la deriva del activo."""
    b = m.barra
    unidad = r.plan.s_val[0][:-1]
    ok = np.isfinite(unidad) & (unidad > 0)
    valor = np.where(ok, np.diff(b.c) / np.where(ok, unidad, 1.0), 0.0)
    i = np.minimum(np.searchsorted(dias, b.dia[1:]), len(dias) - 1)
    exposicion = float(np.mean(posicion)) if len(posicion) else 0.0
    out: np.ndarray = (
        np.bincount(i, weights=valor, minlength=len(dias)) * g.riesgo_pct / 100.0 * exposicion
    )
    return out


def sin_swap(ctx: Contexto) -> Contexto:
    """El mismo contexto con el swap de la ficha a cero (solo existe el swap de hoy: P1-a se mide
    con el de la ficha y sin él). El hash de costes de las pruebas cambia: no se mezclan."""
    ficha = ctx.ficha.model_copy(update={"swap_largo": 0.0, "swap_corto": 0.0})
    return replace(ctx, ficha=ficha)


def _p_contra(rend: np.ndarray, ref: np.ndarray, semilla: int, remuestreos: int) -> float:
    """El p-valor por bloques de que la regla le gana a su referencia (1,0 si faltan días)."""
    dif = rend - ref
    dif = dif[np.isfinite(dif)]
    if len(dif) < MIN_DIAS_CONTRASTE:
        return 1.0
    return contraste_bloques(dif, remuestreos=remuestreos, semilla=semilla).p


# --- La medida -----------------------------------------------------------------------------------


def _prueba(
    ctx: Contexto,
    g: GrafoSpot,
    cfg: Config,
    tipo: TipoPrueba,
    tramo: str,
    desde: int,
    hasta: int,
    seleccion: bool,
    metricas: dict[str, object],
    semilla: int,
    extra: dict[str, object] | None = None,
) -> Prueba:
    return Prueba(
        hash_logica=hash_logica(g.grafo),
        hash_familia=hash_familia(g.grafo),
        dataset_id=ctx.dataset_id,
        simbolo=g.simbolo,
        timeframe=ctx.tf,
        tramo=tramo,
        desde=ts_a_iso(desde),
        hasta=ts_a_iso(hasta),
        tipo=tipo,
        cuenta_seleccion=seleccion,
        params=params_de(g.grafo) | params_cuenta(cfg) | (extra or {}),
        costes_hash=costes_de(ctx.ficha, cfg).hash,
        semilla=semilla,
        metricas=metricas,
        manifiesto_ruta=ctx.manifiesto_ruta or "resultados/validacion/manifest.json",
    )


def plan_barajado(m: Mercado, r: Resultado, semilla: int) -> Resultado:
    """El nulo de la calibración (plan §6, «sin ventaja»): el mismo plan con la señal barajada en
    el tiempo. Conserva el número de encendidos por hora de entrada, en posiciones al azar dentro
    de cada hora y sin dos seguidas (`senal_al_azar`); todo lo demás del plan (distancias, salidas,
    riesgo) es el del grafo real. En un grafo de varias órdenes (la campaña en D1, H1–H5: largo y
    corto) cada orden baraja su entrada, y su salida por señal contraria si la lleva: una salida
    real daría información de la tendencia a unas entradas al azar. Con una sola orden y sin señal
    contraria (la fase 17) es lo de siempre, con la misma semilla."""
    plan = r.plan
    n = m.barra.n
    hora = hora_de_entrada(m)
    todo = Tramos(hora >= 0, np.zeros(n, bool), 0)  # un solo tramo: el de la medida
    rng = np.random.default_rng(semilla)
    senal = plan.senal.copy()
    co = plan.co_senal.copy()
    for o in range(plan.senal.shape[0]):
        senal[o] = senal_al_azar(plan.senal[o], hora, todo, rng)
    for o in range(plan.senal.shape[0]):
        if plan.o_int[o, nu.I_CONTRARIA] == 1:
            co[o] = senal_al_azar(plan.co_senal[o], hora, todo, rng)
    return replace(r, plan=replace(plan, senal=senal, co_senal=co))


def medir_combinacion(
    ctx: Contexto,
    g: GrafoSpot,
    desde: int,
    hasta: int,
    *,
    tramo: str,
    seleccion: bool,
    semilla: int,
    sorteos: int = SORTEOS,
    remuestreos: int = REMUESTREOS,
    con_spread_x15: bool = True,
    con_referencias: bool = True,
    con_sin_costes: bool = True,
    barajar: int | None = None,
    referencia_con_costes: bool = False,
    d1: bool = False,
    signo: str = "moneda",
) -> MedidaSpot:
    """Una combinación en `[desde, hasta)` de `ctx` (un activo, su ficha y sus datos antes del corte
    del holdout). `tramo`: la etiqueta del registro («is» el descubrimiento, «oos» la confirmación,
    «simulado» la calibración); `seleccion`: si cuenta para la selección (ver la cabecera).

    `barajar` (semilla): el nulo de la calibración, la misma medida con la señal del grafo
    barajada en el tiempo (`plan_barajado`); se anota en los parámetros de cada prueba.
    `con_sin_costes` en falso se salta la variante sin costes (el coste frente a la ganancia bruta
    queda en infinito): solo para la calibración, que no filtra.
    `referencia_con_costes` (versión 2 de la medida): las referencias pagan la comisión y el swap
    medios de la regla (cabecera); la campaña spot lo activa desde su matriz. Se anota en las
    pruebas de las referencias, para no confundirlas con las de la versión 1."""
    if g.simbolo != ctx.simbolo:
        raise ValueError(f"{g.clave} no es del activo del contexto ({ctx.simbolo})")
    cfg = ctx.motor
    m, r = ctx.ejecutar_motor(g.grafo, desde, hasta)
    plan_r = r
    extra_base: dict[str, object] | None = None
    if barajar is not None:
        plan_r = plan_barajado(m, r, barajar)
        r = ejecutar_plan(plan_r.plan, m, cfg)
        extra_base = {"calibracion.barajada": int(barajar)}

    def correr(motor: Config) -> Resultado:
        if barajar is None:
            return ctx.ejecutar_motor(g.grafo, desde, hasta, motor=motor)[1]
        return ejecutar_plan(plan_r.plan, m, motor)

    ej = ctx.ejecucion(m, r)
    dias, rend = ej.dias, ej.retornos
    posicion = _dias_con_posicion(m, r, dias)
    pos = posiciones(m, r)
    ops = operaciones_de(m, r, g)
    barras = barras_de(m, g.simbolo)
    mt = metricas_tramo(ej, desde, hasta)
    finito = rend[np.isfinite(rend)]
    avisos: list[str] = []

    # Los filtros del plan §3: el coste frente a la ganancia bruta y el diferencial ×1,5.
    neto = float(r.operaciones.column("neto").to_numpy().sum()) if len(ops) else 0.0
    sin: Resultado | None = correr(replace(cfg, sin_costes=True)) if con_sin_costes else None
    neto_sin = (
        float(sin.operaciones.column("neto").to_numpy().sum())
        if sin is not None and sin.operaciones.num_rows
        else 0.0
    )
    n = len(ops)
    bruta_media = neto_sin / n if n else 0.0
    coste_medio = (neto_sin - neto) / n if n else 0.0
    coste_pct = coste_medio / bruta_media if bruta_media > 0 else float("inf")
    positivo15: bool | None = None
    neto15: float | None = None
    r15: Resultado | None = None
    if con_spread_x15:
        r15 = correr(replace(cfg, spread_mult=1.5))
        t15 = r15.operaciones
        neto15 = float(t15.column("neto").to_numpy().sum()) if t15.num_rows else 0.0
        positivo15 = bool(t15.num_rows and neto15 > 0)

    referencias: dict[str, SerieReferencia] = {}
    descriptivo: dict[str, np.ndarray] = {}
    coste_r = 0.0
    marca_costes: dict[str, object] = {}
    pruebas = [
        _prueba(
            ctx, g, cfg, "backtest", tramo, desde, hasta, seleccion,
            {"n": mt.operaciones, "neto": mt.neto, "pf": mt.pf, "sharpe": mt.sharpe,
             "max_dd_pct": mt.max_dd_pct},
            semilla, extra_base,
        ),
    ]  # fmt: skip
    if sin is not None:
        pruebas.append(
            _prueba(
                ctx, g, replace(cfg, sin_costes=True), "backtest", tramo, desde, hasta, False,
                {"n": sin.operaciones.num_rows, "neto": neto_sin}, semilla, extra_base,
            )
        )  # fmt: skip
    if r15 is not None:
        pruebas.append(
            _prueba(
                ctx, g, replace(cfg, spread_mult=1.5), "backtest", tramo, desde, hasta, False,
                {"n": r15.operaciones.num_rows, "positivo": bool(positivo15)}, semilla,
                extra_base,
            )
        )  # fmt: skip
    if con_referencias and len(pos):
        escala = g.riesgo_pct / 100.0
        coste_r = coste_medio_r(m, r) if referencia_con_costes else 0.0
        if referencia_con_costes:
            marca_costes = {"referencia.con_costes": VERSION_MEDIDA}
        if d1:
            marca_costes = marca_costes | {"referencia.d1": VERSION_MEDIDA_D1}
        lg = lados(g.grafo)
        if d1 and len(lg) == 2:  # dos lados: el signo al azar sustituye a ADR-0005 (ADR-0065)
            r_signo = _referencia_signo(m, r, cfg, g, pos, dias, sorteos, semilla, coste_r, signo)
            referencias["signo"] = SerieReferencia(
                "signo", r_signo, len(pos), _p_contra(rend, r_signo, semilla + 1, remuestreos)
            )
            pruebas.append(
                _prueba(
                    ctx, g, cfg, "azar", tramo, desde, hasta, False,
                    {"n": len(pos), "p": referencias["signo"].p}, semilla,
                    {"referencia": "signo", "signo.sorteos": sorteos}
                    | ({"signo.modo": signo} if signo != "moneda" else {}) | marca_costes
                    | (extra_base or {}),
                )
            )  # fmt: skip
        else:
            r_azar = _referencia_azar(m, r, cfg, g, pos, dias, sorteos, semilla, coste_r, d1)
            referencias["azar"] = SerieReferencia(
                "azar", r_azar, len(pos), _p_contra(rend, r_azar, semilla + 1, remuestreos)
            )
            pruebas.append(
                _prueba(
                    ctx, g, cfg, "azar", tramo, desde, hasta, False,
                    {"n": len(pos), "p": referencias["azar"].p}, semilla,
                    {"referencia": "azar", "azar.sorteos": sorteos} | marca_costes
                    | (extra_base or {}),
                )
            )  # fmt: skip
            if len(lg) == 1 and len(pos) >= 2:
                k_ref, res_ref, k_sal, hora, tipo = referencia_diaria(m, r, cfg, g.grafo, pos, lg)
                if len(k_ref):
                    r_dia = _a_diario(m, dias, k_sal, res_ref - coste_r, escala)
                    referencias[tipo] = SerieReferencia(
                        tipo, r_dia, len(k_ref), _p_contra(rend, r_dia, semilla + 2, remuestreos)
                    )
                    pruebas.append(
                        _prueba(
                            ctx, g, cfg, "azar", tramo, desde, hasta, False,
                            {"n": len(k_ref), "p": referencias[tipo].p}, semilla,
                            {"beta.referencia": tipo, "beta.hora": -1 if hora is None else hora}
                            | marca_costes | (extra_base or {}),
                        )
                    )  # fmt: skip
                else:
                    avisos.append("la referencia diaria no tiene entradas")
        if d1:
            descriptivo["comprar_y_mantener"] = _comprar_y_mantener(m, r, g, dias, posicion)
    elif con_referencias:
        avisos.append("sin operaciones: no hay referencia")
    ctx.registro.registrar_varias(pruebas)

    return MedidaSpot(
        grafo=g, desde=desde, hasta=hasta, tramo=tramo, dias=dias, rend=rend, posicion=posicion,
        operaciones=ops, barras=barras, n_operaciones=n, neto=neto, capital=cfg.capital,
        sharpe=cs.sharpe_anual(finito), coste_pct_bruta=coste_pct,
        positivo_spread_x15=positivo15, referencias=referencias, coste_medio_r=coste_r,
        descartes=dict(r.descartes),
        avisos=avisos, descriptivo=descriptivo, bruta_media=bruta_media, coste_medio=coste_medio,
        neto_x15=neto15,
        n_stops=int(sum(x == "stop" for x in r.operaciones.column("motivo").to_pylist()))
        if len(ops) else 0,
    )  # fmt: skip
