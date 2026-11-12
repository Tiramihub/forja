"""Nodos del catálogo de la fase 5 (plan de la fase 5, §3): lógica nueva, indicadores nativos y
calculados y los reconstruidos de StratOS con definición pública. Cada uno tiene su evaluador
(`core/engine/series_catalogo.py`), su golden en el tester, su prueba de lookahead y sus dos
plantillas MQL.
"""

from core.graph.catalogo import Catalogo, EspecParam, TipoNodo
from core.graph.tipos import TipoPuerto as P
from core.regime.clasificador import ESTADOS as _ESTADOS

EXPORTABLES = frozenset(
    {
        "estructura.fractales",
        "ia.bosque",
        "ia.perceptron",
        "ia.enjambre",
        "ia.puerta_confianza",
        "ia.smart_router",
        "ia.pattern_scalp",
        "ia.qlearning",
        "ia.lstm",
        "estructura.fvg",
        "estructura.liquidez",
        "estructura.order_blocks",
        "estructura.rupturas",
        "estructura.swings",
        "indicador.donchian",
        "indicador.heikin_ashi",
        "indicador.hma",
        "indicador.keltner",
        "indicador.percentil_atr",
        "indicador.stoch_rsi",
        "indicador.tdi",
        "indicador.ttm_squeeze",
        "indicador.wavetrend",
        "indicador.vwap_sesion",
        "nivel.pivotes",
        "indicador.aroon",
        "indicador.ichimoku",
        "indicador.kama",
        "indicador.mfi",
        "indicador.momentum",
        "indicador.obv",
        "indicador.roc",
        "indicador.williams_r",
        "logica.barras_desde",
        "logica.dentro_rango",
        "logica.retener",
        "matematica.absoluto",
        "matematica.min_max",
        "matematica.pendiente",
    }
)


def _int(minimo: int, maximo: int, defecto: int, desc: str = "") -> EspecParam:
    return EspecParam(tipo="int", min=minimo, max=maximo, por_defecto=defecto, descripcion=desc)


def _opcion(opciones: tuple[str, ...], defecto: str, desc: str = "") -> EspecParam:
    return EspecParam(tipo="opcion", opciones=opciones, por_defecto=defecto, descripcion=desc)


def _precio() -> EspecParam:
    return _opcion(("bid", "medio"), "bid", "Precio de las barras: bid (como ve MT5) o medio")


def _swing() -> dict[str, EspecParam]:
    return {
        "izquierda": _int(1, 50, 3, "Barras anteriores que el swing supera"),
        "derecha": _int(1, 50, 3, "Barras siguientes que lo confirman"),
        "ventana": _int(2, 2000, 200, "Barras hacia atrás que se miran"),
        "precio": _precio(),
    }


DEF = "Definición exacta en core/indicators/estructura.py. "


def _ia() -> dict[str, EspecParam]:
    return {
        "horizonte": _int(1, 200, 10, "Barras hasta el cierre que se predice"),
        "umbral": EspecParam(
            tipo="float",
            min=0.5,
            max=0.99,
            por_defecto=0.55,
            descripcion="Probabilidad mínima para la señal",
        ),
        "ventana": _int(100, 50_000, 2000, "Barras con que se entrena"),
        "reentreno": _int(10, 10_000, 500, "Cada cuántas barras se vuelve a entrenar"),
        "semilla": _int(0, 2**31 - 1, 0),
    }


def registrar(c: Catalogo) -> None:
    for nodo in _nodos():
        c.registrar(nodo)
    c.marcar_exportables(EXPORTABLES)


def _nodos() -> list[TipoNodo]:
    return [
        # --- indicadores nativos de MT5 ---------------------------------------------------
        TipoNodo(
            tipo="indicador.kama",
            categoria="indicador",
            entradas={"serie": P.SERIE},
            salidas={"valor": P.SERIE},
            params={
                "periodo": _int(1, 500, 10),
                "rapida": _int(1, 100, 2, "Periodo de la EMA rápida"),
                "lenta": _int(2, 500, 30, "Periodo de la EMA lenta"),
            },
            descripcion=(
                "Media adaptativa de Kaufman (iAMA de MT5). En MQL4, que no la tiene, el EA la "
                "calcula igual desde el inicio del historial."
            ),
        ),
        TipoNodo(
            tipo="indicador.williams_r",
            categoria="indicador",
            salidas={"valor": P.SERIE},
            params={"periodo": _int(1, 1000, 14), "precio": _precio()},
            descripcion="Williams %R de MT5 (iWPR), de -100 a 0.",
        ),
        TipoNodo(
            tipo="indicador.mfi",
            categoria="indicador",
            salidas={"valor": P.SERIE},
            params={"periodo": _int(1, 1000, 14), "precio": _precio()},
            descripcion="Money Flow Index de MT5 (iMFI) con el volumen de ticks, de 0 a 100.",
        ),
        TipoNodo(
            tipo="indicador.momentum",
            categoria="indicador",
            entradas={"serie": P.SERIE},
            salidas={"valor": P.SERIE},
            params={"periodo": _int(1, 1000, 14)},
            descripcion="Momentum de MT5 (iMomentum): x · 100 / x hace N barras.",
        ),
        TipoNodo(
            tipo="indicador.ichimoku",
            categoria="indicador",
            salidas={
                "tenkan": P.PRECIO,
                "kijun": P.PRECIO,
                "nube_a": P.PRECIO,
                "nube_b": P.PRECIO,
            },
            params={
                "tenkan": _int(1, 500, 9),
                "kijun": _int(1, 500, 26),
                "senkou": _int(1, 1000, 52),
                "precio": _precio(),
            },
            descripcion=(
                "Ichimoku de MT5 (iIchimoku). Las nubes son las que se ven sobre la barra: las "
                "calculadas hace «kijun» barras. Sin la Chikou, que mira el futuro."
            ),
        ),
        # --- reconstruidos de StratOS con definición pública (respuesta 3 del plan) -------
        TipoNodo(
            tipo="indicador.wavetrend",
            categoria="indicador",
            salidas={"wt1": P.SERIE, "wt2": P.SERIE},
            params={
                "canal": _int(1, 200, 10, "EMA del precio típico y de su desviación"),
                "media": _int(1, 200, 21, "EMA del índice"),
                "precio": _precio(),
            },
            descripcion=(
                "WaveTrend de LazyBear: el índice del canal, (ap − EMA) / (0,015 · desviación), "
                "suavizado con otra EMA (wt1) y su media de 4 barras (wt2). Con memoria finita: "
                "las EMA arrancan 10 · (canal + media) barras atrás, y el EA las calcula igual."
            ),
        ),
        TipoNodo(
            tipo="indicador.tdi",
            categoria="indicador",
            entradas={"serie": P.SERIE},
            salidas={
                "linea": P.SERIE,
                "senal": P.SERIE,
                "base": P.SERIE,
                "superior": P.SERIE,
                "inferior": P.SERIE,
            },
            params={
                "rsi": _int(1, 500, 13),
                "linea": _int(1, 100, 2, "Media del RSI: la línea de precio"),
                "senal": _int(1, 100, 7, "Media del RSI: la línea de señal"),
                "base": _int(2, 500, 34, "Media del RSI: la base, y la de sus bandas"),
                "desviaciones": EspecParam(tipo="float", min=0.1, max=10.0, por_defecto=1.6185),
            },
            descripcion=(
                "Traders Dynamic Index: medias simples del RSI de MT5 (la línea, la señal y la "
                "base) y bandas a ± desviaciones de la base (desviación poblacional del RSI)."
            ),
        ),
        TipoNodo(
            tipo="indicador.ttm_squeeze",
            categoria="indicador",
            salidas={"squeeze": P.SENAL, "momento": P.SERIE},
            params={
                "periodo": _int(2, 500, 20),
                "desviaciones": EspecParam(tipo="float", min=0.1, max=10.0, por_defecto=2.0),
                "multiplo": EspecParam(tipo="float", min=0.1, max=10.0, por_defecto=1.5),
                "precio": _precio(),
            },
            descripcion=(
                "TTM Squeeze (versión de LazyBear): squeeze mientras las Bollinger caben dentro "
                "del Keltner (media simple ± múltiplo · ATR de MT5). El momento es la regresión "
                "lineal del cierre frente al centro del canal de N barras."
            ),
        ),
        # --- IA (ADR-0017, ADR-0043) --------------------------------------------------------
        TipoNodo(
            tipo="ia.perceptron",
            categoria="ia",
            entradas={"x1": P.SERIE},
            entradas_opcionales={"x2": P.SERIE, "x3": P.SERIE, "x4": P.SERIE},
            salidas={"senal": P.SENAL, "probabilidad": P.SERIE},
            params=_ia(),
            descripcion=(
                "Perceptrón (regresión logística) que estima si el cierre subirá en «horizonte» "
                "barras con los rasgos x1 a x4. Sin modelo congelado, se entrena en walk-forward "
                "(cada «reentreno» barras, con las «ventana» anteriores); congelado, el motor y el "
                "EA usan el mismo. Señal: probabilidad por encima de «umbral»."
            ),
        ),
        TipoNodo(
            tipo="ia.bosque",
            categoria="ia",
            entradas={"x1": P.SERIE},
            entradas_opcionales={"x2": P.SERIE, "x3": P.SERIE, "x4": P.SERIE},
            salidas={"senal": P.SENAL, "probabilidad": P.SERIE},
            params={
                **_ia(),
                "arboles": _int(1, 100, 20),
                "profundidad": _int(1, 8, 4),
            },
            descripcion=(
                "Bosque aleatorio (árboles CART) que estima si el cierre subirá en «horizonte» "
                "barras con los rasgos x1 a x4. Se entrena en walk-forward y se congela para "
                "exportar, como el perceptrón."
            ),
        ),
        TipoNodo(
            tipo="ia.enjambre",
            categoria="ia",
            entradas={"x1": P.SERIE},
            entradas_opcionales={"x2": P.SERIE, "x3": P.SERIE, "x4": P.SERIE},
            salidas={"senal": P.SENAL, "votos": P.SERIE, "probabilidad": P.SERIE},
            params={
                **{k: v for k, v in _ia().items() if k != "umbral"},
                "modelos": _int(3, 9, 5, "Modelos que votan"),
                "votos": _int(1, 9, 3, "Votos de subida para la señal"),
                "profundidad": _int(1, 8, 3, "Profundidad de los árboles"),
            },
            descripcion=(
                "Enjambre de modelos que votan (ADR-0045): perceptrones y árboles alternos, cada "
                "uno con su muestra y su semilla. Señal: al menos «votos» votan que el cierre "
                "subirá en «horizonte» barras. Walk-forward y congelado, como el perceptrón."
            ),
        ),
        TipoNodo(
            tipo="ia.lstm",
            categoria="ia",
            entradas={"x1": P.SERIE},
            entradas_opcionales={"x2": P.SERIE, "x3": P.SERIE, "x4": P.SERIE},
            salidas={"senal": P.SENAL, "probabilidad": P.SERIE},
            params={
                **{k: v for k, v in _ia().items() if k != "reentreno"},
                "reentreno": _int(10, 10_000, 2000, "Cada cuántas barras se vuelve a entrenar"),
                "secuencia": _int(4, 64, 16, "Barras que lee el LSTM"),
                "ocultas": _int(2, 32, 8, "Unidades de la capa LSTM"),
                "epocas": _int(1, 100, 10, "Pasadas por las muestras al entrenar"),
            },
            descripcion=(
                "LSTM (ADR-0047), solo MT5: lee las últimas «secuencia» barras de x1 a x4 y estima "
                "si el cierre subirá en «horizonte» barras. Se entrena con PyTorch en walk-forward "
                "y se congela como ONNX; el EA lo ejecuta de forma nativa."
            ),
        ),
        TipoNodo(
            tipo="ia.qlearning",
            categoria="ia",
            entradas={"x1": P.SERIE},
            entradas_opcionales={"x2": P.SERIE, "x3": P.SERIE},
            salidas={
                "compra": P.SENAL,
                "venta": P.SENAL,
                "cierra": P.SENAL,
                "posicion": P.SERIE,
            },
            params={
                "tramos": _int(2, 5, 3, "Tramos de cada rasgo"),
                "memoria": _int(5, 500, 48, "Barras con que el agente llega a su posición"),
                "ventana": _int(200, 50_000, 3000, "Barras con que se entrena"),
                "reentreno": _int(10, 10_000, 500, "Cada cuántas barras se vuelve a entrenar"),
                "episodios": _int(1, 200, 20, "Pasadas por las barras de entrenamiento"),
                "alpha": EspecParam(
                    tipo="float",
                    min=0.001,
                    max=1.0,
                    por_defecto=0.1,
                    descripcion="Tasa de aprendizaje",
                ),
                "gamma": EspecParam(
                    tipo="float",
                    min=0.0,
                    max=0.999,
                    por_defecto=0.9,
                    descripcion="Descuento de la recompensa futura",
                ),
                "epsilon": EspecParam(
                    tipo="float",
                    min=0.0,
                    max=1.0,
                    por_defecto=0.1,
                    descripcion="Exploración al entrenar",
                ),
                "coste_pct": EspecParam(
                    tipo="float",
                    min=0.0,
                    max=1.0,
                    por_defecto=0.02,
                    descripcion="Coste de cada cambio de posición, en %",
                ),
                "semilla": _int(0, 2**31 - 1, 0),
            },
            descripcion=(
                "Agente de Q-learning (ADR-0046): estados por tramos de x1 a x3 y su posición; "
                "acciones esperar, comprar, vender y cerrar. Se entrena en walk-forward y se "
                "congela; en vivo no aprende. Salidas: entra largo, entra corto, cierra y posición."
            ),
        ),
        TipoNodo(
            tipo="ia.puerta_confianza",
            categoria="ia",
            entradas={"senal": P.SENAL, "probabilidad": P.SERIE},
            salidas={"senal": P.SENAL},
            params={
                "umbral": EspecParam(
                    tipo="float", min=0.5, max=0.99, por_defecto=0.6, descripcion="Confianza mínima"
                ),
                "lado": _opcion(("largo", "corto"), "largo"),
            },
            descripcion=(
                "Puerta de confianza (ADR-0045): deja pasar la señal solo si el modelo confía: "
                "probabilidad de subida de «umbral» o más para un largo, o de bajada para un corto."
            ),
        ),
        TipoNodo(
            tipo="ia.smart_router",
            categoria="ia",
            entradas={},
            entradas_opcionales={f"s_{e}": P.SENAL for e in _ESTADOS},
            salidas={"senal": P.SENAL, "estado": P.SERIE},
            params={},
            descripcion=(
                "Smart Router (ADR-0045): en cada barra, la señal de la sub-estrategia conectada "
                "al régimen de esa barra (el clasificador de 7 estados). Sin sub-estrategia para "
                "ese estado, no hay señal."
            ),
        ),
        TipoNodo(
            tipo="ia.pattern_scalp",
            categoria="ia",
            entradas={"serie": P.SERIE},
            salidas={
                "probabilidad": P.SERIE,
                "similitud": P.SERIE,
                "senal_largo": P.SENAL,
                "senal_corto": P.SENAL,
            },
            params={
                "patron": _int(5, 100, 20, "Retornos del patrón (L)"),
                "vecinos": _int(5, 200, 30, "Tramos parecidos que se miran (K)"),
                "horizonte": _int(1, 50, 5, "Barras del desenlace (H)"),
                "memoria": _int(100, 5000, 2000, "Barras del pasado donde se buscan"),
                "peso_markov": EspecParam(
                    tipo="float",
                    min=0.0,
                    max=1.0,
                    por_defecto=0.5,
                    descripcion="Peso de la parte de Markov (0: solo vecinos)",
                ),
                "umbral": EspecParam(
                    tipo="float",
                    min=0.51,
                    max=0.99,
                    por_defecto=0.6,
                    descripcion="Probabilidad para la señal",
                ),
            },
            descripcion=(
                "Pattern Scalp (reconstrucción; plan de la fase 8, ADR-0053): busca en la memoria "
                "los «vecinos» tramos más parecidos al actual (correlación de Pearson de los "
                "últimos «patron» retornos), solo entre los que ya conocen su desenlace, y da la "
                "probabilidad de subir en «horizonte» barras (bayes con prior Beta(1, 1), "
                "combinada con una cadena de Markov). Señal de largo por encima de «umbral» y de "
                "corto por debajo de 1 − umbral. Sus «velas del futuro» son una proyección del "
                "Quant Lab: nunca entran en el motor."
            ),
        ),
        # --- indicadores calculados ---------------------------------------------------------
        TipoNodo(
            tipo="estructura.swings",
            categoria="estructura",
            salidas={
                "alto": P.EVENTO,
                "bajo": P.EVENTO,
                "nivel_alto": P.PRECIO,
                "nivel_bajo": P.PRECIO,
                "tendencia": P.SERIE,
            },
            params=_swing(),
            descripcion=(
                DEF + "Swings confirmados (el ZigZag sin repintar): un swing alto supera los "
                "máximos de las «izquierda» barras anteriores y no lo superan las «derecha» "
                "siguientes; el evento va al confirmarse. Nivel: el del último de la ventana. "
                "Tendencia: +1 si suben los dos últimos altos y bajos, −1 si bajan, 0 si no."
            ),
        ),
        TipoNodo(
            tipo="estructura.rupturas",
            categoria="estructura",
            salidas={
                "bos_alcista": P.EVENTO,
                "bos_bajista": P.EVENTO,
                "choch_alcista": P.EVENTO,
                "choch_bajista": P.EVENTO,
            },
            params=_swing(),
            descripcion=(
                DEF + "BOS y CHoCH: el cierre cruza el nivel del último swing alto o bajo. Es "
                "CHoCH si la ruptura anterior de la ventana fue en sentido contrario; si no, BOS."
            ),
        ),
        TipoNodo(
            tipo="estructura.fvg",
            categoria="estructura",
            salidas={
                "alcista": P.EVENTO,
                "bajista": P.EVENTO,
                "alcista_superior": P.PRECIO,
                "alcista_inferior": P.PRECIO,
                "bajista_superior": P.PRECIO,
                "bajista_inferior": P.PRECIO,
            },
            params={"ventana": _int(1, 2000, 100), "precio": _precio()},
            descripcion=(
                DEF + "Fair value gaps de 3 velas: alcista si el mínimo de la barra supera el "
                "máximo de dos antes. Sale el más reciente sin rellenar de la ventana: uno se "
                "rellena cuando el precio llega a su borde lejano."
            ),
        ),
        TipoNodo(
            tipo="estructura.order_blocks",
            categoria="estructura",
            salidas={
                "alcista_superior": P.PRECIO,
                "alcista_inferior": P.PRECIO,
                "alcista_estado": P.SERIE,
                "bajista_superior": P.PRECIO,
                "bajista_inferior": P.PRECIO,
                "bajista_estado": P.SERIE,
            },
            params={**_swing(), "ventana": _int(2, 1000, 100, "Barras hacia atrás que se miran")},
            descripcion=(
                DEF + "Order blocks con mitigación de 3 estados: la última vela contraria antes "
                "de una ruptura. Estado 1 activo, 2 mitigado (el precio entró en la zona); los "
                "invalidados (un cierre la atraviesa) dejan de salir, y entonces el estado es 0."
            ),
        ),
        TipoNodo(
            tipo="estructura.liquidez",
            categoria="estructura",
            salidas={
                "nivel_alto": P.PRECIO,
                "nivel_bajo": P.PRECIO,
                "barrida_alta": P.EVENTO,
                "barrida_baja": P.EVENTO,
            },
            params={
                **_swing(),
                "tolerancia_pct": EspecParam(
                    tipo="float",
                    min=0.0,
                    max=5.0,
                    por_defecto=0.05,
                    descripcion="Diferencia máxima entre dos swings «iguales», en %",
                ),
            },
            descripcion=(
                DEF + "Zonas de liquidez: dos swings altos (o bajos) de la ventana casi iguales. "
                "Barrida: el máximo pasa el nivel y el cierre vuelve por debajo."
            ),
        ),
        TipoNodo(
            tipo="indicador.hma",
            categoria="indicador",
            entradas={"serie": P.SERIE},
            salidas={"valor": P.SERIE},
            params={"periodo": _int(2, 1000, 21)},
            descripcion=(
                "Media de Hull: LWMA(2 · LWMA(x, N/2) − LWMA(x, N), √N), con las LWMA de MT5 y "
                "N/2 y √N redondeados hacia abajo."
            ),
        ),
        TipoNodo(
            tipo="indicador.stoch_rsi",
            categoria="indicador",
            entradas={"serie": P.SERIE},
            salidas={"k": P.SERIE, "d": P.SERIE},
            params={
                "rsi": _int(1, 500, 14, "Periodo del RSI"),
                "estocastico": _int(1, 500, 14, "Barras del estocástico sobre el RSI"),
                "k": _int(1, 100, 3, "Media de %K"),
                "d": _int(1, 100, 3, "Media de %D"),
            },
            descripcion=(
                "Estocástico del RSI de MT5: (RSI − mínimo) / (máximo − mínimo) · 100 en N "
                "barras (50 si el RSI está plano), %K su media simple y %D la de %K."
            ),
        ),
        TipoNodo(
            tipo="indicador.keltner",
            categoria="indicador",
            salidas={"superior": P.PRECIO, "media": P.PRECIO, "inferior": P.PRECIO},
            params={
                "periodo": _int(1, 1000, 20, "EMA del cierre"),
                "periodo_atr": _int(1, 1000, 10),
                "multiplo": EspecParam(tipo="float", min=0.1, max=20.0, por_defecto=2.0),
                "precio": _precio(),
            },
            descripcion="Canal de Keltner: EMA del cierre ± múltiplo · ATR (los de MT5).",
        ),
        TipoNodo(
            tipo="indicador.donchian",
            categoria="indicador",
            salidas={"superior": P.PRECIO, "media": P.PRECIO, "inferior": P.PRECIO},
            params={"periodo": _int(1, 5000, 20), "precio": _precio()},
            descripcion="Canal de Donchian: máximo y mínimo de las N últimas barras.",
        ),
        TipoNodo(
            tipo="indicador.percentil_atr",
            categoria="indicador",
            salidas={"valor": P.SERIE},
            params={
                "periodo_atr": _int(1, 1000, 14),
                "ventana": _int(2, 5000, 100),
                "precio": _precio(),
            },
            descripcion=(
                "Percentil del ATR de la barra entre los de las últimas «ventana» barras: el % "
                "que no pasa de él, de 0 a 100."
            ),
        ),
        TipoNodo(
            tipo="indicador.vwap_sesion",
            categoria="indicador",
            salidas={"valor": P.PRECIO},
            params={"precio": _precio()},
            descripcion=(
                "VWAP del día del bróker: precio típico ponderado por el volumen de ticks, desde "
                "la primera barra del día hasta esta."
            ),
        ),
        TipoNodo(
            tipo="nivel.pivotes",
            categoria="nivel",
            salidas={k: P.PRECIO for k in ("pp", "r1", "r2", "r3", "s1", "s2", "s3")},
            params={
                "tipo": _opcion(("clasico", "fibonacci", "camarilla"), "clasico"),
                "precio": _precio(),
            },
            descripcion=(
                "Pivotes con el máximo, el mínimo y el cierre del día del bróker anterior: "
                "clásicos, de Fibonacci (0,382, 0,618 y 1 del rango) o Camarilla (1,1/12, 1,1/6 "
                "y 1,1/4 del rango desde el cierre)."
            ),
        ),
        TipoNodo(
            tipo="indicador.heikin_ashi",
            categoria="indicador",
            salidas={
                "apertura": P.PRECIO,
                "maximo": P.PRECIO,
                "minimo": P.PRECIO,
                "cierre": P.PRECIO,
            },
            params={"precio": _precio()},
            descripcion=(
                "Velas Heikin Ashi. La apertura es recursiva y arranca 64 barras atrás (memoria "
                "finita, como el Supertrend del ADR-0038): lo olvidado no llega a 1e-19."
            ),
        ),
        TipoNodo(
            tipo="indicador.roc",
            categoria="indicador",
            entradas={"serie": P.SERIE},
            salidas={"valor": P.SERIE},
            params={"periodo": _int(1, 1000, 12)},
            descripcion="Tasa de cambio en %: (x − x hace N) / x hace N · 100.",
        ),
        TipoNodo(
            tipo="indicador.aroon",
            categoria="indicador",
            salidas={"arriba": P.SERIE, "abajo": P.SERIE},
            params={"periodo": _int(1, 1000, 14), "precio": _precio()},
            descripcion=(
                "Aroon: 100 · (N − barras desde el máximo, o el mínimo, de las últimas N + 1) / N. "
                "Con empate cuenta el más reciente."
            ),
        ),
        TipoNodo(
            tipo="indicador.obv",
            categoria="indicador",
            salidas={"valor": P.SERIE},
            params={"barras": _int(1, 5000, 20), "precio": _precio()},
            descripcion=(
                "OBV de las últimas N barras: suma del volumen de ticks con el signo del cambio "
                "del cierre. El OBV acumulado depende de dónde empieza el histórico; este no."
            ),
        ),
        TipoNodo(
            tipo="estructura.fractales",
            categoria="estructura",
            salidas={
                "arriba": P.EVENTO,
                "abajo": P.EVENTO,
                "nivel_arriba": P.PRECIO,
                "nivel_abajo": P.PRECIO,
            },
            params={
                "ventana": _int(1, 5000, 200, "Barras que vale el nivel de un fractal"),
                "precio": _precio(),
            },
            descripcion=(
                "Fractales de Bill Williams como los de MT5, confirmados: el de una barra se sabe "
                "dos barras después, y el evento va ahí. El nivel es el del último confirmado en "
                "las últimas «ventana» barras."
            ),
        ),
        # --- lógica y matemática ----------------------------------------------------------
        TipoNodo(
            tipo="matematica.absoluto",
            categoria="matematica",
            entradas={"serie": P.SERIE},
            salidas={"valor": P.SERIE},
            descripcion="Valor absoluto de la serie, barra a barra.",
        ),
        TipoNodo(
            tipo="matematica.min_max",
            categoria="matematica",
            entradas={"a": P.SERIE, "b": P.SERIE},
            salidas={"valor": P.SERIE},
            params={"operacion": _opcion(("min", "max"), "max")},
            descripcion="El menor o el mayor de a y b, barra a barra; sin uno de los dos, NaN.",
        ),
        TipoNodo(
            tipo="matematica.pendiente",
            categoria="matematica",
            entradas={"serie": P.SERIE},
            salidas={"valor": P.SERIE},
            params={"barras": _int(1, 1000, 5)},
            descripcion="Cuánto cambia la serie por barra: (x[t] − x[t−N]) / N.",
        ),
        TipoNodo(
            tipo="logica.dentro_rango",
            categoria="logica",
            entradas={"serie": P.SERIE, "bajo": P.SERIE, "alto": P.SERIE},
            salidas={"senal": P.SENAL},
            descripcion="Cierto si bajo ≤ serie ≤ alto; falso si falta alguno.",
        ),
        TipoNodo(
            tipo="logica.barras_desde",
            categoria="logica",
            entradas={"senal": P.SENAL},
            salidas={"valor": P.SERIE},
            params={"maximo": _int(1, 5000, 100, "Tope: más allá, vale esto")},
            descripcion=(
                "Barras desde la última vez que la señal fue cierta (0 en esa misma barra), con "
                "un tope: si no lo fue en las últimas «maximo» barras, vale «maximo». El tope "
                "hace que el EA lo calcule igual con las barras que tiene."
            ),
        ),
        TipoNodo(
            tipo="logica.retener",
            categoria="logica",
            entradas={"senal": P.SENAL},
            salidas={"senal": P.SENAL},
            params={"barras": _int(1, 1000, 3)},
            descripcion=(
                "Cierta si la señal lo fue en alguna de las últimas N barras, esta incluida."
            ),
        ),
    ]
