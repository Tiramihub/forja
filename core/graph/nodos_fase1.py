"""Nodos de la Fase 1 (plan de la Fase 1, §2): los 15 indicadores, niveles, lógica y
matemática, entradas, salidas y riesgo que necesita el modelo de ejecución de §7.

Son exportables los de `EXPORTABLES`, los que ya tienen plantilla en `mql/templates/`.
"""

from core.data.tiempo import DIAS_SEMANA
from core.graph.catalogo import Catalogo, EspecParam, TipoNodo
from core.graph.tipos import TipoPuerto

P = TipoPuerto
PRECIO_OHLC = ("bid", "medio")


def _int(minimo: int, maximo: int, defecto: int | None = None, desc: str = "") -> EspecParam:
    return EspecParam(tipo="int", min=minimo, max=maximo, por_defecto=defecto, descripcion=desc)


def _float(
    minimo: float, maximo: float, defecto: float | None = None, desc: str = ""
) -> EspecParam:
    return EspecParam(tipo="float", min=minimo, max=maximo, por_defecto=defecto, descripcion=desc)


def _opcion(opciones: tuple[str, ...], defecto: str, desc: str = "") -> EspecParam:
    return EspecParam(tipo="opcion", opciones=opciones, por_defecto=defecto, descripcion=desc)


def _precio() -> EspecParam:
    return _opcion(PRECIO_OHLC, "bid", "Precio de las barras: bid (como ve MT5) o medio")


def _media(nombre: str, desc: str) -> TipoNodo:
    return TipoNodo(
        tipo=f"indicador.{nombre}",
        categoria="indicador",
        entradas={"serie": P.SERIE},
        salidas={"valor": P.SERIE},
        params={"periodo": _int(1 if nombre != "dema" else 2, 10_000, desc="Barras")},
        descripcion=desc,
    )


def _salida(
    nombre: str, params: dict[str, EspecParam], desc: str, *, es_stop: bool = False
) -> TipoNodo:
    return TipoNodo(
        tipo=f"salida.{nombre}",
        categoria="salida",
        entradas={"orden": P.ORDEN},
        params=params,
        es_stop=es_stop,
        descripcion=desc,
    )


def _orden(nombre: str, desc: str) -> TipoNodo:
    return TipoNodo(
        tipo=f"orden.{nombre}",
        categoria="orden",
        entradas={"senal": P.SENAL},
        entradas_opcionales={"nivel_largo": P.PRECIO, "nivel_corto": P.PRECIO},
        salidas={"orden": P.ORDEN},
        params={
            "direccion": _opcion(("largo", "corto", "ambos"), "largo", "ambos = OCO"),
            "max_posiciones": _int(1, 100, 1),
            "cancelar": _opcion(
                ("fin_dia", "nunca", "barras"), "fin_dia", "Cuándo se cancela la orden"
            ),
            "expiracion_barras": _int(1, 100_000, 1, "Si cancelar = barras"),
            "oco_ambiguo": _opcion(
                ("descartar", "largo", "corto"),
                "descartar",
                "Si las dos órdenes del OCO se tocan en la misma barra base",
            ),
            "colocacion": _opcion(
                ("senal", "inicio_dia"),
                "senal",
                "senal: al cierre de la barra con señal; inicio_dia: en la apertura de cada día, "
                "con la señal y los niveles de la última barra cerrada",
            ),
        },
        descripcion=desc,
    )


EXPORTABLES = frozenset(
    {
        "datos.otro_timeframe",
        "filtro.calendario",
        "filtro.dia_semana",
        "filtro.horario",
        "filtro.regimen",
        "filtro.regimen_hmm",
        "guardian.anomalias",
        "guardian.pausa_drawdown",
        "guardian.pausa_perdidas",
        "guardian.pausa_regimen",
        "guardian.pausa_spread",
        "guardian.pausa_noticias",
        "riesgo.modo_recuperacion",
        "riesgo.kelly",
        "riesgo.kelly_regimen",
        "guardian.self_healer",
        "guardian.prop_firm",
        "guardian.kill_switch",
        "indicador.adx",
        "indicador.sar",
        "indicador.supertrend",
        "indicador.atr",
        "indicador.bollinger",
        "indicador.cci",
        "indicador.dema",
        "indicador.desviacion",
        "indicador.ema",
        "indicador.estocastico",
        "indicador.lwma",
        "indicador.macd",
        "indicador.rsi",
        "indicador.sma",
        "indicador.smma",
        "indicador.tema",
        "logica.comparar",
        "logica.cruza_abajo",
        "logica.cruza_arriba",
        "logica.hace_n",
        "logica.no",
        "logica.o",
        "logica.primera_barra_dia",
        "logica.primera_vez_dia",
        "logica.ultima_barra_dia",
        "logica.y",
        "matematica.constante",
        "matematica.operacion",
        "nivel.dia",
        "nivel.fijo",
        "nivel.maximo_n",
        "nivel.minimo_n",
        "nivel.rango_dias",
        "nivel.rango_sesion",
        "orden.limite",
        "orden.mercado",
        "orden.stop",
        "riesgo.dinero",
        "riesgo.lote_fijo",
        "riesgo.porcentaje",
        "salida.breakeven",
        "salida.cierre_viernes",
        "salida.objetivo_atr",
        "salida.objetivo_fijo",
        "salida.objetivo_r",
        "salida.parcial",
        "salida.senal_contraria",
        "salida.stop_atr",
        "salida.stop_fijo",
        "salida.stop_pct",
        "salida.tiempo",
        "salida.trailing_atr",
        # Fase 22 (ADR-0070)
        "salida.stop_nivel",
        "salida.objetivo_nivel",
        "guardian.rr_minimo",
        # Fase 23, parte B (ADR-0072)
        "salida.roi",
        "salida.trailing_pct",
        "salida.senal_con_beneficio",
    }
)


def registrar(c: Catalogo) -> None:
    for nodo in _nodos():
        c.registrar(nodo)
    c.marcar_exportables(EXPORTABLES)


def _nodos() -> list[TipoNodo]:
    n: list[TipoNodo] = []

    # --- fuentes y datos -------------------------------------------------------------
    n.append(
        TipoNodo(
            tipo="fuente.precio_medio",
            categoria="fuente",
            salidas={k: P.PRECIO for k in ("close", "open", "high", "low", "tipico", "mediano")},
            descripcion="Precio medio (bid+ask)/2; sin ask, bid + spread/2.",
        )
    )
    n.append(
        TipoNodo(
            tipo="datos.otro_timeframe",
            categoria="datos",
            salidas={k: P.PRECIO for k in ("close", "open", "high", "low")},
            params={"timeframe": _opcion(("M30", "H1", "H4", "D1"), "H4"), "precio": _precio()},
            descripcion="Última barra cerrada de un timeframe superior, alineada a su cierre.",
        )
    )

    # --- indicadores (los 15 de la Fase 1, fórmulas de MT5) ----------------------------
    n.append(_media("sma", "Media simple."))
    n.append(_media("smma", "Media suavizada de MT5 (arranque con la SMA)."))
    n.append(_media("lwma", "Media ponderada lineal."))
    n.append(_media("dema", "Doble EMA de MT5."))
    n.append(_media("tema", "Triple EMA de MT5."))
    n.append(
        TipoNodo(
            tipo="indicador.rsi",
            categoria="indicador",
            entradas={"serie": P.SERIE},
            salidas={"valor": P.SERIE},
            params={"periodo": _int(1, 1_000, 14)},
            descripcion="RSI con el suavizado de Wilder de MT5.",
        )
    )
    n.append(
        TipoNodo(
            tipo="indicador.macd",
            categoria="indicador",
            entradas={"serie": P.SERIE},
            salidas={"linea": P.SERIE, "senal": P.SERIE, "histograma": P.SERIE},
            params={
                "rapida": _int(1, 1_000, 12),
                "lenta": _int(1, 1_000, 26),
                "senal": _int(1, 1_000, 9),
            },
            descripcion="MACD de MT5: EMA rápida − EMA lenta; señal = SMA de la línea.",
        )
    )
    for nombre, salidas, params, desc in (
        (
            "estocastico",
            {"k": P.SERIE, "d": P.SERIE},
            {"k": _int(1, 1_000, 5), "d": _int(1, 1_000, 3), "lento": _int(1, 1_000, 3)},
            "Estocástico de MT5 (%K con ralentización y %D = SMA de %K).",
        ),
        ("cci", {"valor": P.SERIE}, {"periodo": _int(2, 1_000, 14)}, "CCI sobre el precio típico."),
        (
            "atr",
            {"valor": P.SERIE},
            {"periodo": _int(1, 1_000, 14)},
            "ATR de MT5: media simple del rango verdadero.",
        ),
        (
            "adx",
            {"adx": P.SERIE, "mas_di": P.SERIE, "menos_di": P.SERIE},
            {"periodo": _int(1, 1_000, 14)},
            "ADX de MT5 (iADX).",
        ),
        (
            "sar",
            {"valor": P.PRECIO},
            {"paso": _float(0.001, 1.0, 0.02), "maximo": _float(0.01, 1.0, 0.2)},
            "Parabolic SAR del iSAR nativo de MT5.",
        ),
        (
            "supertrend",
            {"linea": P.PRECIO, "alcista": P.SENAL},
            {"periodo": _int(1, 200, 10), "multiplicador": _float(0.1, 20.0, 3.0)},
            "Supertrend sobre el ATR de MT5: precio mediano ± multiplicador × ATR. Recorre las "
            "últimas max(50, 10 × periodo) barras en cada barra (ADR-0038).",
        ),
    ):
        n.append(
            TipoNodo(
                tipo=f"indicador.{nombre}",
                categoria="indicador",
                salidas=salidas,
                params={**params, "precio": _precio()},
                descripcion=desc,
            )
        )
    n.append(
        TipoNodo(
            tipo="indicador.bollinger",
            categoria="indicador",
            entradas={"serie": P.SERIE},
            salidas={"superior": P.SERIE, "media": P.SERIE, "inferior": P.SERIE},
            params={"periodo": _int(2, 1_000, 20), "desviaciones": _float(0.1, 10.0, 2.0)},
            descripcion="Bandas de Bollinger de MT5 (desviación poblacional).",
        )
    )
    n.append(
        TipoNodo(
            tipo="indicador.desviacion",
            categoria="indicador",
            entradas={"serie": P.SERIE},
            salidas={"valor": P.SERIE},
            params={"periodo": _int(2, 1_000, 20)},
            descripcion="Desviación estándar de MT5 (iStdDev con MODE_SMA).",
        )
    )

    # --- niveles ---------------------------------------------------------------------
    n.append(
        TipoNodo(
            tipo="nivel.dia",
            categoria="nivel",
            # «medio» (fase 22, ADR-0070): la mitad del día, PRECIO, para un objetivo en un nivel.
            salidas={"maximo": P.PRECIO, "minimo": P.PRECIO, "rango": P.SERIE, "medio": P.PRECIO},
            params={
                "cual": _opcion(
                    ("anterior", "en_curso"),
                    "anterior",
                    "anterior = día del bróker anterior; en_curso = el día hasta esta barra",
                ),
                "precio": _precio(),
            },
            descripcion=(
                "Máximo, mínimo, rango y mitad ((máximo + mínimo) / 2) de un día del bróker, "
                "sobre la serie base."
            ),
        )
    )
    n.append(
        TipoNodo(
            tipo="nivel.rango_sesion",
            categoria="nivel",
            salidas={"maximo": P.PRECIO, "minimo": P.PRECIO, "rango": P.SERIE},
            params={
                "desde_hora": _int(0, 23, 9),
                "desde_minuto": _int(0, 59, 0),
                "hasta_hora": _int(0, 24, 10),
                "hasta_minuto": _int(0, 59, 0),
                "precio": _precio(),
            },
            descripcion=(
                "Máximo, mínimo y rango de las barras que abren en la franja [desde, hasta) del "
                "día del bróker, en la hora del servidor (plan de la fase 13). Vacío hasta que "
                "cierra la última barra de la franja (no mira el futuro) y fijo después, hasta el "
                "final del día. La franja no cruza la medianoche: «desde» menor que «hasta»."
            ),
        )
    )
    n.append(
        TipoNodo(
            tipo="nivel.rango_dias",
            categoria="nivel",
            salidas={"rango_hoy": P.SERIE, "media": P.SERIE},
            params={"dias": _int(1, 1_000, 100), "precio": _precio()},
            descripcion="Rango del día en curso y media del rango de los N días anteriores.",
        )
    )
    n.append(
        TipoNodo(
            tipo="nivel.fijo",
            categoria="nivel",
            salidas={"valor": P.PRECIO},
            params={"valor": _float(0.0, 1e12)},
            descripcion="Un nivel de precio fijo.",
        )
    )
    for nombre, desc in (("maximo_n", "Máximo"), ("minimo_n", "Mínimo")):
        n.append(
            TipoNodo(
                tipo=f"nivel.{nombre}",
                categoria="nivel",
                salidas={"valor": P.PRECIO},
                params={
                    "barras": _int(1, 10_000, 20),
                    "incluir_actual": _opcion(("no", "si"), "no"),
                    "precio": _precio(),
                },
                descripcion=f"{desc} de las últimas N barras.",
            )
        )

    # --- lógica y matemática ----------------------------------------------------------
    n.append(
        TipoNodo(
            tipo="logica.cruza_abajo",
            categoria="logica",
            entradas={"a": P.SERIE, "b": P.SERIE},
            salidas={"evento": P.EVENTO},
            descripcion="Evento en la barra en que a pasa de estar por encima de b a debajo.",
        )
    )
    n.append(
        TipoNodo(
            tipo="logica.comparar",
            categoria="logica",
            entradas={"a": P.SERIE, "b": P.SERIE},
            salidas={"senal": P.SENAL},
            params={"operador": _opcion((">", "<", ">=", "<=", "==", "!="), ">")},
            descripcion="Comparación de a con b en cada barra (falso si alguno falta).",
        )
    )
    for nombre, desc in (("y", "Y lógico"), ("o", "O lógico")):
        n.append(
            TipoNodo(
                tipo=f"logica.{nombre}",
                categoria="logica",
                entradas={"a": P.SENAL, "b": P.SENAL},
                salidas={"senal": P.SENAL},
                descripcion=desc,
            )
        )
    n.append(
        TipoNodo(
            tipo="logica.no",
            categoria="logica",
            entradas={"a": P.SENAL},
            salidas={"senal": P.SENAL},
            descripcion="NO lógico",
        )
    )
    n.append(
        TipoNodo(
            tipo="logica.hace_n",
            categoria="logica",
            entradas={"serie": P.SERIE},
            salidas={"valor": P.SERIE},
            params={"barras": _int(1, 10_000, 1)},
            descripcion="Valor de la serie hace N barras.",
        )
    )
    n.append(
        TipoNodo(
            tipo="logica.primera_vez_dia",
            categoria="logica",
            entradas={"senal": P.SENAL},
            salidas={"evento": P.EVENTO},
            descripcion="Evento en la primera barra del día del bróker en que la señal es cierta.",
        )
    )
    for nombre, desc in (
        ("primera_barra_dia", "Evento en la primera barra de cada día del bróker."),
        ("ultima_barra_dia", "Evento en la barra que cierra el día del bróker (por calendario)."),
    ):
        n.append(
            TipoNodo(
                tipo=f"logica.{nombre}",
                categoria="logica",
                salidas={"evento": P.EVENTO},
                descripcion=desc,
            )
        )
    n.append(
        TipoNodo(
            tipo="filtro.horario",
            categoria="filtro",
            salidas={"senal": P.SENAL},
            params={
                "desde_hora": _int(0, 23, 0),
                "desde_minuto": _int(0, 59, 0),
                "hasta_hora": _int(0, 24, 24),
                "hasta_minuto": _int(0, 59, 0),
                "reloj": _opcion(("broker", "utc", "nueva_york", "londres", "madrid"), "broker"),
            },
            descripcion="Cierto si la barra empieza dentro de [desde, hasta) en ese reloj.",
        )
    )
    from core.regime.clasificador import ESTADOS

    n.append(
        TipoNodo(
            tipo="filtro.regimen",
            categoria="filtro",
            salidas={"senal": P.SENAL, "estado": P.SERIE},
            params={e: _opcion(("operar", "excluir"), "operar") for e in ESTADOS},
            descripcion=(
                "Régimen de la barra con el clasificador de 7 estados (core/regime, plan de la "
                "fase 5): choque, tendencia alcista o bajista por ADX y pendiente de la EMA, y sin "
                "tendencia, por el Hurst móvil (reversivo, paseo aleatorio o rango tranquilo o "
                "volátil). Solo el pasado. La señal es cierta si el estado no está excluido; el "
                "estado sale como número (0 a 6, en el orden de los parámetros)."
            ),
        )
    )
    n.append(
        TipoNodo(
            tipo="filtro.regimen_hmm",
            categoria="filtro",
            salidas={"senal": P.SENAL, "estado": P.SERIE, "probabilidad": P.SERIE},
            params={
                "estados": _int(2, 5, 3, "Estados ocultos, de menos a más volátil"),
                "ventana": _int(5, 200, 20, "Barras de la volatilidad (raíz de la media de r²)"),
                "memoria": _int(20, 2000, 300, "Barras del filtrado (memoria finita)"),
                "minimo": _int(200, 50_000, 1000, "Barras antes del primer entrenamiento"),
                "reentreno": _int(50, 50_000, 1000, "Cada cuántas barras se reentrena"),
                **{f"e{i}": _opcion(("operar", "excluir"), "operar") for i in range(1, 6)},
            },
            descripcion=(
                "Régimen con un modelo oculto de Markov gaussiano sobre el retorno y la "
                "volatilidad de cada barra (v2 de §10; plan de la fase 7). Filtrado (algoritmo "
                "forward con memoria finita), nunca suavizado: solo el pasado. Sin modelo "
                "congelado se entrena en ventana creciente; congelado, el motor y el EA usan el "
                "mismo. El estado 1 es el más tranquilo; la señal es cierta si el estado no está "
                "excluido (e1 a e5)."
            ),
        )
    )
    n.append(
        TipoNodo(
            tipo="filtro.dia_semana",
            categoria="filtro",
            salidas={"senal": P.SENAL},
            params={dia: _opcion(("operar", "excluir"), "operar") for dia in DIAS_SEMANA},
            descripcion=(
                "Cierto si el día del bróker de la barra no está excluido. Sus días son las "
                "exclusiones del Auto-Pro (ADR-0019)."
            ),
        )
    )
    n.append(
        TipoNodo(
            tipo="filtro.calendario",
            categoria="filtro",
            salidas={"senal": P.SENAL},
            params={
                "campo": _opcion(("hora", "dia_semana", "mes", "dia_mes", "habil_mes"), "hora"),
                "desde": _int(
                    -23,
                    31,
                    0,
                    "Hora 0-23, día 0-6 (0 = lunes), mes 1-12, día 1-31 o día hábil (1, 2... desde "
                    "el principio del mes; -1, -2... desde el final)",
                ),
                "hasta": _int(-23, 31, 23, "Incluido; si es menor que «desde», da la vuelta"),
                "barra": _opcion(("esta", "siguiente"), "esta"),
            },
            descripcion=(
                "Cierto si la hora, el día de la semana, el mes o el día del mes del bróker cae en "
                "[desde, hasta] (con los dos extremos). Con «siguiente», mira la barra que abre al "
                "cerrar esta (su apertura más el periodo, por calendario): se sabe antes de que "
                "abra, así que no mira el futuro, y sirve para entrar justo en esa barra (plan de "
                "la fase 9). «habil_mes» (fase 13): el n-ésimo día de lunes a viernes del mes por "
                "calendario (los festivos cuentan), desde el principio (1, 2...) o desde el final "
                "(-1 es el último); de -1 a 3 es la ventana del cambio de mes y de 4 a -4, el "
                "centro del mes."
            ),
        )
    )
    n.append(
        TipoNodo(
            tipo="filtro.azar",
            categoria="filtro",
            salidas={"senal": P.SENAL},
            params={
                "probabilidad": _float(0.0, 1.0, 0.02, "Probabilidad de señal en cada barra"),
                "semilla": _int(0, 2**31 - 1, 0),
            },
            descripcion=(
                "Señal al azar, determinista por semilla y por fecha de la barra: entradas sin "
                "ventaja para calibrar la suite (§14) y comparar contra el azar."
            ),
        )
    )
    n.append(
        TipoNodo(
            tipo="matematica.operacion",
            categoria="matematica",
            entradas={"a": P.SERIE, "b": P.SERIE},
            salidas={"valor": P.SERIE},
            params={"operacion": _opcion(("suma", "resta", "producto", "division"), "suma")},
            descripcion="a ⊕ b barra a barra (división por 0 = NaN).",
        )
    )
    n.append(
        TipoNodo(
            tipo="matematica.constante",
            categoria="matematica",
            salidas={"valor": P.SERIE},
            params={"valor": _float(-1e12, 1e12)},
            descripcion="Una serie constante, para comparar con umbrales.",
        )
    )

    # --- entradas ---------------------------------------------------------------------
    n.append(_orden("stop", "Órdenes stop en los niveles; con 'ambos', OCO."))
    n.append(_orden("limite", "Órdenes límite en los niveles; con 'ambos', OCO."))

    # --- salidas ----------------------------------------------------------------------
    unidad = _opcion(("precio", "puntos"), "precio", "Unidad de la distancia")
    n.append(
        _salida(
            "stop_fijo",
            {"distancia": _float(1e-9, 1e9), "unidad": unidad},
            "Stop a una distancia fija del precio de entrada.",
            es_stop=True,
        )
    )
    n.append(
        _salida(
            "stop_pct",
            {"pct": _float(0.001, 100.0)},
            "Stop a un % del precio de entrada.",
            es_stop=True,
        )
    )
    n.append(
        _salida(
            "objetivo_fijo",
            {"distancia": _float(1e-9, 1e9), "unidad": unidad},
            "Objetivo a una distancia fija.",
        )
    )
    n.append(
        _salida(
            "objetivo_atr",
            {"multiplo": _float(0.1, 100.0), "periodo_atr": _int(1, 1_000, 14)},
            "Objetivo a un múltiplo del ATR.",
        )
    )
    n.append(
        _salida(
            "objetivo_r",
            {"multiplo": _float(0.1, 100.0)},
            "Objetivo a un múltiplo de la distancia al stop (R).",
        )
    )
    n.append(
        _salida(
            "trailing_atr",
            {"multiplo": _float(0.1, 100.0), "periodo_atr": _int(1, 1_000, 14)},
            "Stop que sigue al precio a un múltiplo del ATR; solo se acerca.",
            es_stop=True,
        )
    )
    n.append(
        _salida(
            "breakeven",
            {"activar_r": _float(0.1, 100.0, 1.0), "margen_r": _float(0.0, 10.0, 0.0)},
            "Lleva el stop a la entrada (+ margen) cuando el beneficio llega a N R.",
        )
    )
    n.append(
        _salida(
            "parcial",
            {"fraccion": _float(0.01, 0.99, 0.5), "objetivo_r": _float(0.1, 100.0, 1.0)},
            "Cierra una fracción de la posición al llegar a N R.",
        )
    )
    n.append(
        _salida(
            "tiempo",
            {"modo": _opcion(("barras", "fin_dia"), "barras"), "barras": _int(1, 100_000, 10)},
            "Cierra tras N barras o al final del día del bróker.",
        )
    )
    n.append(
        _salida(
            "cierre_viernes",
            {"hora_broker": _int(0, 23, 23)},
            "Cierra en la apertura de la primera barra del viernes desde esa hora del bróker.",
        )
    )
    n.append(
        TipoNodo(
            tipo="salida.senal_contraria",
            categoria="salida",
            entradas={"orden": P.ORDEN, "senal": P.SENAL},
            descripcion="Cierra en la apertura siguiente a la barra en que la señal es cierta.",
        )
    )
    # Fase 22 (ADR-0070): stop y objetivo en un precio del grafo. Solo con orden.mercado (G17).
    for nombre, es_stop, que in (
        ("stop_nivel", True, "Stop"),
        ("objetivo_nivel", False, "Objetivo"),
    ):
        n.append(
            TipoNodo(
                tipo=f"salida.{nombre}",
                categoria="salida",
                entradas={"orden": P.ORDEN},
                entradas_opcionales={"nivel_largo": P.PRECIO, "nivel_corto": P.PRECIO},
                es_stop=es_stop,
                descripcion=(
                    f"{que} en el precio del nivel, leído al cierre de la barra de la señal y fijo "
                    "durante la operación (nivel_largo para los largos, nivel_corto para los "
                    "cortos). Solo con orden.mercado. Si al llenar queda del lado equivocado (el "
                    "stop en la entrada o más allá; el objetivo en la entrada o detrás), la orden "
                    "no entra y se cuenta como «nivel del lado equivocado»."
                ),
            )
        )

    # Fase 23, parte B (ADR-0072): las salidas de freqtrade con la ejecución de Forja (§7).
    # Las proporciones van en fracción, como en freqtrade (0,02 = 2 %).
    sino = ("si", "no")
    roi_params = {
        "pct_0": _float(-1.0, 100.0, 0.05, "Beneficio desde la entrada (fracción; −1 = salir)"),
        "neto": _opcion(sino, "no", "si: beneficio neto de la comisión de la ficha"),
    }
    for i in range(1, 6):
        roi_params[f"minutos_{i}"] = _int(0, 1_000_000, 0, f"Minutos del escalón {i} (0 = apagado)")
        roi_params[f"pct_{i}"] = _float(-1.0, 100.0, 0.0, f"Beneficio del escalón {i} (fracción)")
    n.append(
        TipoNodo(
            tipo="salida.roi",
            categoria="salida",
            entradas={"orden": P.ORDEN},
            entradas_opcionales={"mantener": P.SENAL},
            params=roi_params,
            descripcion=(
                "Objetivo que cambia con el tiempo (el minimal_roi de freqtrade). En cada "
                "barra de la estrategia vale el escalón de mayor minutos con apertura ≥ entrada "
                "+ minutos; su precio es entrada × (1 + pct), o el que deja ese beneficio neto de "
                "la comisión de la ficha con neto = si. −1 sale en esa barra a cualquier precio. "
                "Con «mantener» cierta en la barra cerrada, no sale por ROI en la siguiente. Se "
                "revisa con la base como cualquier objetivo (§7). Pares apagados: (0, 0) (G18)."
            ),
        )
    )
    n.append(
        TipoNodo(
            tipo="salida.trailing_pct",
            categoria="salida",
            entradas={"orden": P.ORDEN},
            params={
                "pct": _float(0.0001, 1.0, 0.02, "Distancia tras activar (fracción del cierre)"),
                "activar_pct": _float(0.0, 100.0, 0.0, "Beneficio que lo activa (fracción)"),
                "solo_tras_activar": _opcion(sino, "no", "si: no se mueve antes de activar"),
            },
            es_stop=True,
            descripcion=(
                "Trailing en %, con las dos distancias de freqtrade. Al cierre de cada barra de "
                "la estrategia: si el beneficio de ese cierre supera activar_pct, el stop pasa a "
                "cierre × (1 − pct) (y solo sube); antes de activar, sin solo_tras_activar, sigue "
                "al cierre a la distancia del stop inicial (salida.stop_pct). Actúa desde la barra "
                "siguiente: no se mueve con el máximo de la barra (más prudente que freqtrade)."
            ),
        )
    )
    n.append(
        TipoNodo(
            tipo="salida.senal_con_beneficio",
            categoria="salida",
            entradas={"orden": P.ORDEN, "senal": P.SENAL},
            params={"margen_pct": _float(-1.0, 100.0, 0.0, "Beneficio neto mínimo (fracción)")},
            descripcion=(
                "Sale en la apertura siguiente a la barra en que la señal es cierta, solo si el "
                "beneficio neto de la comisión al cierre de esa barra supera el margen "
                "(exit_profit_only con exit_profit_offset de freqtrade)."
            ),
        )
    )

    # --- riesgo -----------------------------------------------------------------------
    n.append(
        TipoNodo(
            tipo="riesgo.lote_fijo",
            categoria="riesgo",
            entradas={"orden": P.ORDEN},
            params={"lotes": _float(0.0001, 10_000.0, 0.1)},
            descripcion="Siempre el mismo tamaño.",
        )
    )
    # Fase 22 (ADR-0070): beneficio/riesgo mínimo al llenar. Un nodo aparte (no un parámetro de
    # la orden) para no cambiar el hash de ningún grafo registrado. Pide stop y objetivo (G17).
    n.append(
        TipoNodo(
            tipo="guardian.rr_minimo",
            categoria="guardian",
            entradas={"orden": P.ORDEN},
            params={"minimo": _float(0.01, 100.0, 1.0)},
            descripcion=(
                "No entra si, con el precio real de llenado y el stop ya ajustado al nivel mínimo "
                "del bróker, la distancia al objetivo es menor que «minimo» veces la distancia al "
                "stop. Se cuenta como «beneficio/riesgo mínimo». Solo con orden.mercado."
            ),
        )
    )
    n.append(
        TipoNodo(
            tipo="guardian.pausa_perdidas",
            categoria="guardian",
            entradas={"orden": P.ORDEN},
            params={"perdidas": _int(1, 50, 3), "barras": _int(1, 10_000, 24)},
            descripcion=(
                "Guardian: tras «perdidas» operaciones seguidas en pérdida de su orden, no abre "
                "nada nuevo durante «barras» barras de la estrategia (contando la del cierre). Lo "
                "que ya está abierto sigue con sus salidas. Es parte de la estrategia: el backtest "
                "y la suite lo incluyen."
            ),
        )
    )
    n.append(
        TipoNodo(
            tipo="guardian.pausa_drawdown",
            categoria="guardian",
            entradas={"orden": P.ORDEN},
            params={
                "dd_diario_pct": _float(0.0, 100.0, 3.0, "0: sin pausa diaria"),
                "dd_total_pct": _float(0.0, 100.0, 10.0, "0: sin pausa por el total"),
                "barras": _int(1, 10_000, 24, "Barras de pausa al pasar el drawdown total"),
            },
            descripcion=(
                "Guardian sobre el balance de la cuenta: si cae «dd_diario_pct» desde el inicio "
                "del día del bróker, su orden no abre nada más ese día; si cae «dd_total_pct» "
                "desde su máximo, no abre nada durante «barras» barras. Se mide al cerrar cada "
                "operación."
            ),
        )
    )
    from core.regime.clasificador import ESTADOS as _ESTADOS

    n.append(
        TipoNodo(
            tipo="guardian.pausa_regimen",
            categoria="guardian",
            entradas={"orden": P.ORDEN},
            params={
                e: _opcion(("operar", "excluir"), "excluir" if e == "choque" else "operar")
                for e in _ESTADOS
            },
            descripcion=(
                "Guardian por régimen desfavorable: con la última barra cerrada en un estado "
                "excluido, su orden no abre nada nuevo. El mismo clasificador de 7 estados que "
                "filtro.regimen; la diferencia es que la pausa queda anotada como del Guardian."
            ),
        )
    )
    n.append(
        TipoNodo(
            tipo="guardian.pausa_spread",
            categoria="guardian",
            entradas={"orden": P.ORDEN},
            params={
                "multiplo": _float(0.0, 50.0, 3.0, "0: sin la regla del múltiplo"),
                "barras": _int(2, 1000, 24, "Barras de la media del spread"),
                "max_puntos": _float(0.0, 100_000.0, 0.0, "0: sin máximo fijo"),
            },
            descripcion=(
                "Guardian por spread anómalo: no abre si el spread al abrir la barra, en puntos, "
                "pasa de «multiplo» veces su media en la apertura de las «barras» anteriores, "
                "o de «max_puntos»."
            ),
        )
    )
    n.append(
        TipoNodo(
            tipo="guardian.pausa_noticias",
            categoria="guardian",
            entradas={"orden": P.ORDEN},
            params={
                "minutos_antes": _int(0, 1440, 30, "Minutos antes del evento sin abrir"),
                "minutos_despues": _int(0, 1440, 30, "Minutos después del evento sin abrir"),
                "importancia": _opcion(
                    ("alta", "media", "baja"), "alta", "Importancia mínima del evento"
                ),
                "monedas": _opcion(
                    ("del_simbolo", "todas"),
                    "del_simbolo",
                    "Las monedas del símbolo (base y beneficio) o todas",
                ),
                "cerrar": _opcion(("no", "si"), "no", "Cerrar lo abierto al entrar en la ventana"),
            },
            descripcion=(
                "Guardian por noticias (plan de la fase 8, ADR-0053): no abre si la apertura de la "
                "barra siguiente cae entre «minutos_antes» de un evento económico y "
                "«minutos_despues» de él; con «cerrar», sale de lo abierto ahí mismo. Usa la hora "
                "programada del calendario de MT5 (forja datos calendario), que se publica con "
                "antelación, nunca el dato. Límite: el calendario no separa los eventos "
                "añadidos sin aviso, y con «cerrar» el backtest los esquiva aunque en vivo no se "
                "vieran venir."
            ),
        )
    )
    n.append(
        TipoNodo(
            tipo="guardian.anomalias",
            categoria="guardian",
            entradas={"orden": P.ORDEN},
            params={
                "z_volatilidad": _float(0.0, 20.0, 3.0, "0: sin la regla de volatilidad"),
                "spread_multiplo": _float(0.0, 50.0, 3.0, "0: sin la regla del spread"),
                "gap_atr": _float(0.0, 20.0, 1.0, "0: sin la regla del gap"),
                "congelados": _opcion(("bloquear", "ignorar"), "bloquear"),
                "barras": _int(5, 1000, 50, "Barras de la media y la desviación"),
            },
            descripcion=(
                "Guardián de anomalías (ADR-0018): no abre si el rango verdadero de la última "
                "barra pasa de «z_volatilidad» desviaciones de su media en las «barras» "
                "anteriores, si el spread al abrir pasa de «spread_multiplo» veces su media, si "
                "la apertura salta más de «gap_atr» ATR (14) del último cierre, o si la última "
                "barra está congelada (sin rango)."
            ),
        )
    )
    acciones_ks = ("ninguna", "riesgo_mitad", "sin_nuevas", "cerrar_todo", "detener")
    por_defecto_ks = ((8.0, "riesgo_mitad"), (12.0, "sin_nuevas"), (15.0, "cerrar_todo"),
                      (20.0, "detener"))  # fmt: skip
    params_ks: dict[str, EspecParam] = {}
    for i, (u, a) in enumerate(por_defecto_ks, start=1):
        params_ks[f"umbral_{i}"] = _float(
            0.0, 100.0, u, f"Drawdown del escalón {i}, en %; 0: sin él"
        )
        params_ks[f"accion_{i}"] = _opcion(acciones_ks, a)
    n.append(
        TipoNodo(
            tipo="guardian.kill_switch",
            categoria="guardian",
            entradas={"orden": P.ORDEN},
            params=params_ks,
            descripcion=(
                "Kill switch en escalones (plan de la fase 6, §3), para toda la cuenta: en cada "
                "minuto mira el drawdown de la equity desde su máximo. Cada escalón tiene su "
                "acción (riesgo a la mitad, sin entradas nuevas, cerrar todo o detener) y valen "
                "las de los escalones de debajo. Sin entradas nuevas y sin posiciones, la equity "
                "no se recupera: se reactiva a mano (ForjaKsReactivar en el EA)."
            ),
        )
    )
    n.append(
        TipoNodo(
            tipo="guardian.prop_firm",
            categoria="guardian",
            entradas={"orden": P.ORDEN},
            params={
                "capital": _float(1.0, 1e9, 10_000.0, "Capital inicial de la cuenta"),
                "perdida_diaria_pct": _float(0.0, 100.0, 4.0, "0: sin regla"),
                "diaria_sobre": _opcion(("inicial", "inicio_dia"), "inicial"),
                "perdida_total_pct": _float(0.0, 100.0, 8.0, "0: sin regla"),
                "total_tipo": _opcion(("fija", "trailing_intradia", "trailing_cierre"), "fija"),
                "objetivo_pct": _float(0.0, 1000.0, 0.0, "Al llegar, deja de operar; 0: sin él"),
                "dias_min": _int(0, 100, 0, "Días con alguna entrada antes de dar el objetivo"),
            },
            descripcion=(
                "Límites de prop firm (plan de la fase 6, §1), para toda la estrategia: en cada "
                "minuto mira la equity; con la pérdida del día o la total en su límite (pon un "
                "margen por debajo del de la empresa) o el objetivo cumplido con sus días "
                "mínimos, cierra todo y no abre más (el día o para siempre). El cierre antes del "
                "fin de semana es salida.cierre_viernes."
            ),
        )
    )
    n.append(
        TipoNodo(
            tipo="guardian.self_healer",
            categoria="guardian",
            entradas={"orden": P.ORDEN},
            entradas_opcionales={"c1": P.SENAL, "c2": P.SENAL, "c3": P.SENAL},
            params={
                "ventana": _int(5, 500, 20, "Últimos cierres de la orden que se miran"),
                "minimo": _int(3, 500, 10, "Cierres necesarios para juzgar"),
                "pf_min": _float(0.0, 10.0, 1.0, "Profit factor por debajo del cual se degrada"),
                "acierto_min_pct": _float(0.0, 100.0, 0.0, "0: sin la regla del acierto"),
                "racha_max": _int(0, 100, 0, "Pérdidas seguidas que degradan; 0: sin la regla"),
                "factor_lote": _float(0.05, 1.0, 0.5, "El lote se multiplica por esto"),
                "factor_stop": _float(0.25, 4.0, 1.0, "La distancia del stop, por esto"),
                "pf_coma": _float(
                    0.0, 10.0, 0.0, "Profit factor que pasa a coma en papel; 0: sin coma"
                ),
            },
            descripcion=(
                "Self-Healer (ADR-0018, ADR-0044), sin reoptimizar: con los últimos «ventana» "
                "cierres de la orden, si el profit factor, el acierto o la racha se degradan, "
                "recorta el lote, ajusta el stop y desactiva la condición desactivable (c1 a c3) "
                "que más pierde: no se abre nada con ella activa. Con el profit factor por "
                "debajo de «pf_coma», pasa a coma: opera en papel hasta recuperar «pf_min»."
            ),
        )
    )
    n.append(
        TipoNodo(
            tipo="riesgo.modo_recuperacion",
            categoria="riesgo",
            entradas={"orden": P.ORDEN},
            params={
                "riesgo_pct": _float(0.01, 100.0, 1.0, "% del capital por operación"),
                "dd_pct": _float(
                    0.1, 100.0, 5.0, "Drawdown del balance que activa la recuperación"
                ),
                "factor": _float(0.0, 1.0, 0.5, "El riesgo se multiplica por esto mientras dura"),
            },
            requiere_stop=True,
            descripcion=(
                "Modo recuperación (ADR-0018): arriesga «riesgo_pct» del capital, y mientras el "
                "balance esté «dd_pct» por debajo de su máximo, «factor» veces eso (a la mitad, "
                "por defecto)."
            ),
        )
    )

    def kelly() -> dict[str, EspecParam]:
        return {
            "fraccion": _float(0.01, 1.0, 0.25, "Fracción del Kelly completo"),
            "inicial_pct": _float(0.01, 100.0, 1.0, "% de riesgo hasta tener «minimo» cierres"),
            "piso_pct": _float(0.0, 100.0, 0.25, "% mínimo, también con Kelly negativo"),
            "ventana": _int(10, 500, 100, "Últimos cierres de la orden que se miran"),
            "minimo": _int(5, 500, 30, "Cierres necesarios para usar el Kelly"),
        }

    n.append(
        TipoNodo(
            tipo="riesgo.kelly",
            categoria="riesgo",
            entradas={"orden": P.ORDEN},
            params={**kelly(), "tope_pct": _float(0.01, 100.0, 2.0, "% máximo de riesgo")},
            requiere_stop=True,
            descripcion=(
                "Kelly fraccional con tope: arriesga «fraccion» veces el Kelly (acierto menos "
                "fallo entre la relación ganancia/pérdida) de los últimos «ventana» cierres de la "
                "orden, entre «piso_pct» y «tope_pct». Hasta tener «minimo» cierres, «inicial_pct»."
            ),
        )
    )
    topes_regimen = {
        "tendencia_alcista": 2.0,
        "tendencia_bajista": 2.0,
        "rango_tranquilo": 1.0,
        "rango_volatil": 0.5,
        "choque": 0.25,
        "reversivo": 1.0,
        "paseo_aleatorio": 0.5,
    }
    n.append(
        TipoNodo(
            tipo="riesgo.kelly_regimen",
            categoria="riesgo",
            entradas={"orden": P.ORDEN},
            params={
                **kelly(),
                **{
                    f"tope_{e}": _float(0.01, 100.0, topes_regimen[e], f"% máximo en {e}")
                    for e in _ESTADOS
                },
            },
            requiere_stop=True,
            descripcion=(
                "Kelly fraccional con su tope por régimen (ADR-0018): como riesgo.kelly, con el "
                "tope del estado del clasificador de 7 estados en la última barra cerrada. En su "
                "calentamiento, el tope más bajo."
            ),
        )
    )
    n.append(
        TipoNodo(
            tipo="riesgo.dinero",
            categoria="riesgo",
            entradas={"orden": P.ORDEN},
            params={"importe": _float(0.01, 1e9)},
            requiere_stop=True,
            descripcion="Tamaño tal que el stop cueste ese importe en la divisa de la cuenta.",
        )
    )
    return n
