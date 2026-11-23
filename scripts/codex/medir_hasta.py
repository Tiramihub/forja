"""Mide una regla de un solo lado hasta una fecha tope (anterior al corte del holdout del
registro): tramos de entrenamiento y prueba, y el control de beta (ADR-0005). Registra la
prueba. Se usa para las reglas protegidas de la fase 18, que solo se miran hasta 2017-12-31.

Uso: python scripts/codex/medir_hasta.py <grafo.json> <SIMBOLO> <YYYY-MM-DD> <salida.json>
No abre el holdout: la tabla se corta en la fecha tope, que es anterior al corte del registro.
"""

import dataclasses
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pyarrow as pa

sys.path.insert(0, ".")
from cli.config import raiz_almacen  # noqa: E402
from core.data.almacen import Almacen  # noqa: E402
from core.data.ficha import fichas_ejemplo  # noqa: E402
from core.data.remuestreo import TF_NS  # noqa: E402
from core.engine.motor import Config  # noqa: E402
from core.flujos.backtest import a_ns, asegurar_corte, elegir_dataset, serie_conversion  # noqa: E402
from core.graph.migrar import cargar_fichero  # noqa: E402
from core.trials.registro import Registro  # noqa: E402
from core.validate.config import ConfigValidacion  # noqa: E402
from core.validate.contexto import Contexto  # noqa: E402
from core.validate.significacion import control_beta  # noqa: E402


def main(ruta: str, simbolo: str, hasta: str, salida: str) -> None:
    almacen = Almacen(raiz_almacen())
    grafo = cargar_fichero(Path(ruta))
    ficha = fichas_ejemplo()[simbolo]
    ds = elegir_dataset(almacen, simbolo, None)
    tf_base = almacen.tf_base(ds, simbolo)
    tabla = almacen.leer(ds.dataset_id, simbolo, tf_base)
    conversion = serie_conversion(almacen, ficha)
    with Registro(almacen.raiz / "forja.sqlite") as registro:
        ts = tabla.column("ts").to_numpy()
        corte_registro = a_ns(asegurar_corte(registro, simbolo, tf_base, ts))
        tope = a_ns(hasta)
        assert tope <= corte_registro, "el tope debe ser anterior al corte del holdout"
        paso = TF_NS[tf_base]
        sel = (ts + paso) <= tope
        tabla = tabla.filter(pa.array(np.asarray(sel)))
        ctx = Contexto(
            grafo=grafo, tabla=tabla, simbolo=simbolo, ficha=ficha, tf_base=tf_base,
            tf=grafo.timeframe, registro=registro, raiz=almacen.raiz, corte_ns=tope,
            dataset_id=ds.dataset_id, motor=Config(lotes="exactos"), semilla=0,
            conversion=conversion,
        )  # fmt: skip
        idx = ctx.espacio.actual
        ej = ctx.ejecutar(idx, ctx.desde, ctx.fin)
        is_, oos, total = ctx.tramos(ej)
        registro.registrar(ctx.prueba(grafo, "backtest", total, seleccion=True))
        beta = control_beta(ctx, idx, ConfigValidacion().significacion)

    def m(x: object) -> dict:
        d = dataclasses.asdict(x)  # type: ignore[call-overload]
        return {k: v for k, v in d.items() if not isinstance(v, (list, np.ndarray))}

    iso = lambda n: datetime.fromtimestamp(n / 1e9, tz=UTC).strftime("%Y-%m-%d")  # noqa: E731
    out = {
        "grafo": ruta, "simbolo": simbolo, "dataset_id": ds.dataset_id,
        "desde": iso(ctx.desde), "hasta": iso(ctx.fin), "corte_registro": iso(corte_registro),
        "entrenamiento": m(is_), "prueba": m(oos), "total": m(total),
        "beta": {"aplica": beta.aplica, "pasa": beta.pasa, "motivo": beta.motivo,
                 "media_real_R": beta.media_real, "media_referencia_R": beta.media_referencia,
                 "t": beta.t, "diferencia_oos": beta.diferencia_oos, "hora": beta.hora,
                 "referencia": beta.referencia_tipo,
                 "reparto": {k: dataclasses.asdict(v) for k, v in beta.reparto.items()},
                 "espejo_sharpe": getattr(beta.espejo, "sharpe", None)},
    }  # fmt: skip
    Path(salida).write_text(json.dumps(out, indent=1, ensure_ascii=False, default=float), encoding="utf-8")
    print(json.dumps({k: out[k] for k in ("simbolo", "desde", "hasta")}), "n", total.operaciones,
          "PF", total.pf, "Sharpe", total.sharpe, "t_beta", beta.t)


if __name__ == "__main__":
    main(*sys.argv[1:5])
