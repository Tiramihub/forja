"""El LSTM (ADR-0017, ADR-0047): PyTorch en CPU para entrenar y ONNX para evaluar.

El modelo lee las últimas «secuencia» barras de los rasgos, de la más antigua a la más reciente,
las estandariza con la media y la desviación del entrenamiento y da la probabilidad de que el cierre
suba en «horizonte» barras (la etiqueta de `core.ia.etiquetas`). Se evalúa siempre por su ONNX con
onnxruntime en un solo hilo y en float32, como MT5. PyTorch solo se importa al entrenar.
"""

import base64
import io
from typing import Any

import numpy as np

OPSET = 17


def ventanas(x: np.ndarray, secuencia: int) -> tuple[np.ndarray, np.ndarray]:
    """Las secuencias de cada barra, [n, secuencia, k] en float32, y si son válidas (todas las
    barras con todos los rasgos y sin salirse del principio de los datos)."""
    n, k = x.shape
    out = np.zeros((n, secuencia, k), np.float32)
    ok = np.zeros(n, bool)
    finitos = np.isfinite(x).all(axis=1)
    for t in range(secuencia - 1, n):
        trozo = x[t - secuencia + 1 : t + 1]
        if finitos[t - secuencia + 1 : t + 1].all():
            out[t] = trozo.astype(np.float32)
            ok[t] = True
    return out, ok


def _modulo(k: int, ocultas: int, media: np.ndarray, desv: np.ndarray) -> Any:
    import torch

    class Lstm(torch.nn.Module):
        def __init__(self) -> None:
            super().__init__()
            self.register_buffer("media", torch.tensor(media, dtype=torch.float32))
            self.register_buffer("desv", torch.tensor(desv, dtype=torch.float32))
            self.lstm = torch.nn.LSTM(k, ocultas, batch_first=True)
            self.salida = torch.nn.Linear(ocultas, 1)

        def forward(self, x: Any) -> Any:
            z = (x - self.media) / self.desv
            y, _ = self.lstm(z)
            return torch.sigmoid(self.salida(y[:, -1, :]))

    return Lstm()


def entrenar(x: np.ndarray, y: np.ndarray, p: dict[str, Any]) -> dict[str, Any]:
    """x: [m, secuencia, k] válidas, y: sus etiquetas. Devuelve el modelo congelado (ONNX)."""
    import torch

    torch.use_deterministic_algorithms(True)
    torch.set_num_threads(1)
    semilla = int(p["semilla"])
    torch.manual_seed(semilla)
    planos = x.reshape(-1, x.shape[2]).astype(np.float64)
    media = planos.mean(axis=0)
    desv = planos.std(axis=0)
    desv[desv == 0] = 1.0
    modelo = _modulo(x.shape[2], int(p["ocultas"]), media, desv)
    opt = torch.optim.Adam(modelo.parameters(), lr=0.01)
    perdida = torch.nn.BCELoss()
    xt = torch.tensor(x, dtype=torch.float32)
    yt = torch.tensor(y, dtype=torch.float32).reshape(-1, 1)
    gen = torch.Generator().manual_seed(semilla)
    lote = 256
    modelo.train()
    for _ in range(int(p["epocas"])):
        orden = torch.randperm(len(xt), generator=gen)
        for i in range(0, len(xt), lote):
            idx = orden[i : i + lote]
            opt.zero_grad()
            loss = perdida(modelo(xt[idx]), yt[idx])
            loss.backward()
            opt.step()
    modelo.eval()
    b = io.BytesIO()
    import warnings

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        torch.onnx.export(
            modelo,
            (xt[:1],),
            b,  # type: ignore[arg-type]
            input_names=["x"],
            output_names=["p"],
            dynamic_axes={"x": {0: "n"}, "p": {0: "n"}},
            opset_version=OPSET,
            dynamo=False,
        )
    return {
        "tipo": "lstm",
        "onnx": base64.b64encode(b.getvalue()).decode("ascii"),
        "secuencia": int(x.shape[1]),
        "rasgos": int(x.shape[2]),
    }


_SESIONES: dict[str, Any] = {}


def _sesion(m: dict[str, Any]) -> Any:
    import onnxruntime as ort

    clave = m["onnx"]
    if clave not in _SESIONES:
        # Pocas a la vez: cada reentreno del walk-forward trae su modelo (revisión del cierre).
        while len(_SESIONES) >= 8:
            _SESIONES.pop(next(iter(_SESIONES)))
        op = ort.SessionOptions()
        op.intra_op_num_threads = 1
        op.inter_op_num_threads = 1
        _SESIONES[clave] = ort.InferenceSession(
            base64.b64decode(clave), op, providers=["CPUExecutionProvider"]
        )
    return _SESIONES[clave]


def predecir(m: dict[str, Any], x: np.ndarray) -> np.ndarray:
    """La probabilidad de cada barra con el modelo congelado, de una en una como el EA."""
    sec, ok = ventanas(x, int(m["secuencia"]))
    out = np.full(len(x), np.nan)
    s = _sesion(m)
    for t in np.flatnonzero(ok):
        out[t] = float(s.run(None, {"x": sec[t : t + 1]})[0][0, 0])
    return out


def muestras(
    x: np.ndarray, y: np.ndarray, secuencia: int, desde: int, hasta: int
) -> tuple[np.ndarray, np.ndarray]:
    sec, ok = ventanas(x[: max(hasta, 0)], secuencia)
    sel = np.arange(max(0, desde), max(0, hasta))
    sel = sel[ok[sel] & np.isfinite(y[sel])]
    return sec[sel], y[sel]


def walk_forward(x: np.ndarray, c: np.ndarray, p: dict[str, Any]) -> np.ndarray:
    from core.ia import etiquetas

    n = len(c)
    h, ventana, cada = int(p["horizonte"]), int(p["ventana"]), int(p["reentreno"])
    secuencia = int(p["secuencia"])
    y = etiquetas(c, h)
    prob = np.full(n, np.nan)
    t = ventana + h
    while t < n:
        xs, ys = muestras(x, y, secuencia, t - h - ventana + 1, t - h + 1)
        fin = min(n, t + cada)
        if len(ys) >= 50 and 0 < ys.mean() < 1:
            m = entrenar(xs, ys, p)
            # Solo las barras del tramo, con las «secuencia» anteriores que necesitan.
            prob[t:fin] = predecir(m, x[max(0, t - secuencia + 1) : fin])[-(fin - t) :]
        t = fin
    return prob


def congelar(x: np.ndarray, c: np.ndarray, p: dict[str, Any]) -> dict[str, Any]:
    from core.ia import etiquetas

    y = etiquetas(c, int(p["horizonte"]))
    xs, ys = muestras(x, y, int(p["secuencia"]), 0, len(c))
    if len(ys) < 50 or not 0 < ys.mean() < 1:
        raise ValueError("no hay muestras suficientes para entrenar el LSTM")
    m = entrenar(xs, ys, p)
    m["muestras"] = len(ys)
    return m
