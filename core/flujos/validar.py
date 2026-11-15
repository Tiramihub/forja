"""Flujos de `forja validar` y `forja examen` (§9, plan de la Fase 2 §4), reutilizables por
la API.

- **`validar_en_almacen`** lee la serie del almacén, corta el holdout con el corte del
  registro (o lo fija) y pasa la suite: capas 1-8 y el preveredicto. Deja en
  `resultados/validacion-<clave>/`:
  - `informe.json`;
  - `reporte.html`;
  - `estrategia.json`, la combinación elegida, que es la que examina `forja examen`;
  - `manifest.json`.
- **`examinar_en_almacen`** abre el holdout de esa combinación una sola vez y da el
  veredicto final (capa 9).

El multiactivo usa, si no se dicen otros, los activos de la misma clase que hay en el
almacén, cada uno con su propio corte.
"""

import json
import shlex
from dataclasses import asdict, dataclass, field, is_dataclass
from pathlib import Path
from typing import Any

import numpy as np

import core
from core.canonico import sha256_canonico
from core.data.almacen import Almacen
from core.data.ficha import FichaSimbolo, fichas_ejemplo, hash_ficha
from core.data.formato import ts_a_iso
from core.data.remuestreo import TF_NS
from core.engine.motor import Config, aviso_descartes
from core.flujos.backtest import (
    ErrorBacktest,
    a_ns,
    asegurar_corte,
    costes_de,
    elegir_dataset,
    params_de,
    ref_conversion,
    serie_conversion,
)
from core.flujos.optimizar import aviso_borde
from core.graph.esquema import Grafo
from core.graph.hash import hash_completo, hash_logica
from core.graph.migrar import cargar, cargar_fichero
from core.optimize.meseta import en_el_borde
from core.progreso import Progreso
from core.reportes.validacion import generar_validacion
from core.trials.manifiesto import Manifiesto, plataforma_actual
from core.trials.registro import Registro
from core.validate.config import ConfigValidacion
from core.validate.examen import ResultadoExamen, examen
from core.validate.multiactivo import Activo
from core.validate.particion import recortar
from core.validate.sensibilidad import con_valores
from core.validate.suite import Informe, validar
from core.validate.veredicto import AVISO


@dataclass
class Validacion:
    carpeta: Path
    informe: Informe
    avisos: list[str] = field(default_factory=list)
    motor: Config | None = None  # el del motor con que se midió (lotes exactos o reales)

    @property
    def veredicto(self) -> str:
        return self.informe.veredicto


@dataclass
class Examen:
    carpeta: Path
    resultado: ResultadoExamen
    avisos: list[str] = field(default_factory=list)


def _ficha(simbolo: str, fichas: dict[str, FichaSimbolo] | None = None) -> FichaSimbolo:
    ficha = (fichas or fichas_ejemplo()).get(simbolo)
    if ficha is None:
        raise ErrorBacktest(f"no hay ficha de símbolo para {simbolo}")
    return ficha


def _activos(
    almacen: Almacen,
    registro: Registro,
    simbolo: str,
    ficha: FichaSimbolo,
    nombres: list[str] | None,
    fichas: dict[str, FichaSimbolo],
) -> list[Activo]:
    """Los otros activos del multiactivo, cada uno cortado en su propio holdout. Si los elige
    Forja, se salta el que no se pueda convertir a la divisa de la cuenta: su falta no invalida
    la estrategia. Si los pide el usuario, es un error."""
    automaticos = nombres is None
    if nombres is None:
        en_almacen = sorted({s for m in almacen.listar() for s in m.simbolos})
        nombres = [
            s for s in en_almacen if s in fichas and s != simbolo and fichas[s].clase == ficha.clase
        ]
    out = []
    for s in nombres:
        if s == simbolo:
            continue
        ficha_s = _ficha(s, fichas)
        try:
            conversion = serie_conversion(almacen, ficha_s)
        except ErrorBacktest:
            if automaticos:
                continue
            raise
        ds = elegir_dataset(almacen, s, None)
        tf_base = almacen.tf_base(ds, s)
        t = almacen.leer(ds.dataset_id, s, tf_base)
        ts = t.column("ts").to_numpy()
        corte = a_ns(asegurar_corte(registro, s, tf_base, ts))
        out.append(
            Activo(
                s,
                recortar(t, int(ts[0]), corte, TF_NS[tf_base]),
                ficha_s,
                tf_base,
                corte,
                ds.dataset_id,
                conversion,
            )
        )
    return out


def validar_en_almacen(
    estrategia: Grafo | Path,
    simbolo: str,
    tf: str | None = None,
    *,
    almacen: Almacen,
    registro: Registro | None = None,
    registro_ruta: Path | None = None,
    config: ConfigValidacion | None = None,
    motor: Config | None = None,
    semilla: int = 0,
    procesos: int = 1,
    dataset_id: str | None = None,
    activos: list[str] | None = None,
    base: Path | None = None,
    comando: list[str] | None = None,
    fichas: dict[str, FichaSimbolo] | None = None,
    progreso: Progreso | None = None,
) -> Validacion:
    """`fichas`: las fichas de los símbolos (por defecto, las del paquete)."""
    if registro is None:
        with Registro(registro_ruta or almacen.raiz / "forja.sqlite") as propio:
            return validar_en_almacen(
                estrategia,
                simbolo,
                tf,
                almacen=almacen,
                registro=propio,
                config=config,
                motor=motor,
                semilla=semilla,
                procesos=procesos,
                dataset_id=dataset_id,
                activos=activos,
                base=base,
                comando=comando,
                fichas=fichas,
                progreso=progreso,
            )
    fichas = fichas or fichas_ejemplo()
    cfg = config or ConfigValidacion()
    # La validación mide con lotes exactos (fase 14, ADR-0060): la ventaja, con el riesgo pedido
    # y sin perder entradas por el lote mínimo.
    motor = motor or Config(lotes="exactos")
    grafo = estrategia if isinstance(estrategia, Grafo) else cargar_fichero(estrategia)
    tf = tf or grafo.timeframe
    ficha = _ficha(simbolo, fichas)
    ds = elegir_dataset(almacen, simbolo, dataset_id)
    tf_base = almacen.tf_base(ds, simbolo)
    tabla = almacen.leer(ds.dataset_id, simbolo, tf_base)
    conversion = serie_conversion(almacen, ficha)
    clave = sha256_canonico(
        {
            "hash_completo": hash_completo(grafo),
            "dataset_id": ds.dataset_id,
            "simbolo": simbolo,
            "tf": tf,
            "config": cfg.model_dump(mode="json"),
            "motor": _motor_clave(motor),
            "motor_version": core.MOTOR_VERSION,
            "ficha": hash_ficha(ficha),
            "semilla": semilla,
            "activos": activos,
        }
        | ({"conversion": conversion.dataset_id} if conversion else {})
    )
    carpeta_rel = Path("resultados") / f"validacion-{clave[:16]}"
    carpeta = almacen.raiz / carpeta_rel
    carpeta.mkdir(parents=True, exist_ok=True)
    manifiesto_ruta = (carpeta_rel / "manifest.json").as_posix()
    otros = _activos(almacen, registro, simbolo, ficha, activos, fichas)
    inf = validar(
        grafo,
        tabla,
        simbolo=simbolo,
        ficha=ficha,
        tf_base=tf_base,
        tf=tf,
        registro=registro,
        config=cfg,
        semilla=semilla,
        raiz=almacen.raiz,
        dataset_id=ds.dataset_id,
        motor=motor,
        activos=otros,
        procesos=procesos,
        manifiesto_ruta=manifiesto_ruta,
        conversion=conversion,
        progreso=progreso,
    )
    elegido = con_valores(grafo, inf.elegida)
    if isinstance(estrategia, Path):
        try:
            ruta = estrategia.resolve().relative_to((base or Path.cwd()).resolve()).as_posix()
        except ValueError:
            ruta = str(estrategia.resolve())
    else:
        ruta = f"{carpeta_rel.as_posix()}/estrategia.json"
    datos = resumen(inf)
    opt = inf.optimizacion
    borde = en_el_borde(opt.resultado.espacio, opt.elegida()) if opt is not None else []
    datos |= {
        "borde": borde,
        "estrategia": {
            "ruta": ruta,
            "id": grafo.id,
            "hash_logica": hash_logica(grafo),
            "hash_logica_elegida": hash_logica(elegido),
        },
        "simbolo": simbolo,
        "tf": tf,
        "tf_base": tf_base,
        "dataset_id": ds.dataset_id,
        "corte_holdout": ts_a_iso(inf.corte_holdout_ns),
        "activos": [a.simbolo for a in otros],
        "conversion": ref_conversion(conversion),
        "motor": asdict(motor),
    }
    (carpeta / "estrategia.json").write_text(
        elegido.model_dump_json(indent=2, exclude_none=True) + "\n", encoding="utf-8"
    )
    (carpeta / "informe.json").write_text(_volcar(datos), encoding="utf-8")
    manifiesto = Manifiesto(
        plataforma=plataforma_actual(),
        estrategia={
            "hash_logica": hash_logica(elegido),
            "hash_completo": hash_completo(elegido),
            "ruta": ruta,
        },
        dataset={
            "dataset_id": ds.dataset_id,
            "simbolo": simbolo,
            "timeframe": tf_base,
            "desde": ts_a_iso(int(tabla.column("ts")[0].as_py())),
            "hasta": ts_a_iso(inf.corte_holdout_ns),
        },
        conversion=ref_conversion(conversion),
        ficha={
            "simbolo": simbolo,
            "vigente_desde": ficha.vigente_desde.isoformat(),
            "hash": hash_ficha(ficha),
        },
        costes=costes_de(ficha, motor),
        params=params_de(elegido),
        semilla=semilla,
        comando=shlex.join(comando) if comando else f"forja validar {ruta} --data {simbolo}",
    )
    manifiesto.guardar(carpeta / "manifest.json")
    (carpeta / "reporte.html").write_text(
        generar_validacion(datos, manifiesto.model_dump(mode="json")), encoding="utf-8"
    )
    avisos = [
        f"Holdout de {simbolo} desde {datos['corte_holdout']}: no se ha usado. Lo abre una sola "
        "vez `forja examen`.",
    ]
    if borde:
        avisos.append(aviso_borde(borde))
    if aviso := aviso_descartes(inf.descartes):
        avisos.append(aviso)
    if cfg.reducida:
        avisos.append("Configuración reducida: sirve para probar, no para un veredicto de verdad.")
    from core.engine.noticias import aviso_cobertura

    if aviso := aviso_cobertura(elegido, int(tabla.column("ts")[0].as_py())):
        avisos.append(aviso)
    return Validacion(carpeta, inf, avisos, motor)


def _motor_clave(motor: Config) -> dict[str, Any]:
    """La configuración del motor en la identidad de la carpeta: con lotes reales, la de siempre
    (el campo `lotes` no existía), para que una validación ya hecha así siga en su carpeta."""
    d = asdict(motor)
    if d["lotes"] == "reales":
        del d["lotes"]
    return d


def examinar_en_almacen(
    carpeta: Path,
    *,
    almacen: Almacen,
    registro: Registro,
    motor: Config | None = None,
    fichas: dict[str, FichaSimbolo] | None = None,
) -> Examen:
    """El examen de la combinación que eligió una validación (su carpeta de resultados)."""
    carpeta = Path(carpeta).resolve()
    manifiesto = f"{carpeta.relative_to(almacen.raiz.resolve()).as_posix()}/manifest.json"
    datos = json.loads((carpeta / "informe.json").read_text(encoding="utf-8"))
    elegido = cargar((carpeta / "estrategia.json").read_text(encoding="utf-8"))
    if hash_logica(elegido) != datos["estrategia"]["hash_logica_elegida"]:
        raise ErrorBacktest(
            "estrategia.json no es la combinación que se validó: no se abre el holdout"
        )
    simbolo, tf = datos["simbolo"], datos["tf"]
    ds = elegir_dataset(almacen, simbolo, datos["dataset_id"])
    tabla = almacen.leer(ds.dataset_id, simbolo, datos["tf_base"])
    cfg = ConfigValidacion.model_validate(datos["config"])
    ficha = _ficha(simbolo, fichas)
    # El holdout se gasta una sola vez: tiene que medir lo mismo que se validó.
    if hash_ficha(ficha) != Manifiesto.leer(carpeta / "manifest.json").ficha.hash:
        raise ErrorBacktest(
            f"la ficha de {simbolo} ha cambiado desde la validación: repite `forja validar` con "
            "los costes nuevos. No se abre el holdout"
        )
    validado = Config(**datos["motor"]) if "motor" in datos else None  # informes antiguos, None
    if motor is not None and validado is not None and motor != validado:
        raise ErrorBacktest(
            "la configuración del motor no es la de la validación: no se abre el holdout"
        )
    motor = motor or validado
    r = examen(
        elegido,
        tabla,
        simbolo=simbolo,
        ficha=ficha,
        tf_base=datos["tf_base"],
        tf=tf,
        registro=registro,
        preveredicto=datos["veredicto"],
        motivos=datos["motivos"],
        raiz=almacen.raiz,
        config=cfg,
        dataset_id=ds.dataset_id,
        motor=motor,
        manifiesto_ruta=manifiesto,
        # La misma conversión que tuvo la validación, aunque luego haya otro dataset del par.
        conversion=serie_conversion(
            almacen, ficha, dataset_id=(datos.get("conversion") or {}).get("dataset_id")
        ),
    )
    salida = {
        "apertura_id": r.apertura_id,
        "aperturas_del_activo": r.aperturas,
        "gastado": r.gastado,
        "holdout": _plano(r.holdout),
        "dsr": _plano(r.dsr),
        "criterios": [_plano(c) for c in r.criterios],
        "pasa": r.pasa,
        "veredicto": r.veredicto,
        "motivos": r.motivos,
        "explicacion": r.explicacion,
    }
    (carpeta / "examen.json").write_text(_volcar(salida), encoding="utf-8")
    return Examen(carpeta, r)


# --- serialización ----------------------------------------------------------------


def _plano(x: Any) -> Any:
    if is_dataclass(x) and not isinstance(x, type):
        return {k: _plano(v) for k, v in vars(x).items() if not isinstance(v, np.ndarray)}
    if isinstance(x, dict):
        return {str(k): _plano(v) for k, v in x.items()}
    if isinstance(x, list | tuple):
        return [_plano(v) for v in x]
    if isinstance(x, np.generic):
        return x.item()
    if isinstance(x, float) and not np.isfinite(x):
        return None
    return x


def _volcar(datos: dict[str, Any]) -> str:
    return json.dumps(_plano(datos), indent=2, ensure_ascii=False) + "\n"


def resumen(inf: Informe) -> dict[str, Any]:
    """Lo que va al `informe.json` y al reporte HTML."""
    wf = {
        modo: {
            "reducidas": r.reducidas,
            "wfe": r.wfe,
            "pct_rentables": r.pct_rentables,
            "ventanas": [
                {
                    "k": v.ventana.k,
                    "prueba_desde": ts_a_iso(v.ventana.oos_desde),
                    "prueba_hasta": ts_a_iso(v.ventana.oos_hasta),
                    "valores": v.valores,
                    "sharpe_dentro": v.is_.sharpe,
                    "sharpe_fuera": v.oos.sharpe,
                    "neto_fuera": v.oos.neto,
                }
                for v in r.ventanas
            ],
        }
        for modo, r in (inf.walkforward or {}).items()
    }
    s = inf.sensibilidad
    mc = inf.montecarlo
    b = inf.beta
    return {
        "veredicto": inf.veredicto,
        "preveredicto": inf.preveredicto,
        "motivos": inf.motivos,
        "explicacion": inf.explicacion,
        "aviso": AVISO,
        "capas": [_plano(c) for c in inf.capas],
        "elegida": inf.elegida,
        "descartes": inf.descartes,
        "tramos": {
            "entrenamiento": _plano(inf.entrenamiento),
            "prueba": _plano(inf.prueba),
            "total": _plano(inf.total),
        },
        "hash_familia": inf.hash_familia,
        "pruebas_familia": inf.pruebas_familia,
        "semilla": inf.semilla,
        "config": inf.config.model_dump(mode="json"),
        "embudo": [_plano(f) for f in inf.embudo.filtros] if inf.embudo else [],
        "walkforward": wf,
        "beta": None
        if b is None
        else _plano(b) | {"referencia_n": len(b.referencia), "espejo": _plano(b.espejo)},
        "dsr": _plano(inf.dsr),
        "azar": None
        if inf.azar is None
        else _plano(inf.azar) | {"medias_p": np.percentile(inf.azar.medias, [5, 50, 95]).tolist()},
        "pbo": None if inf.pbo is None else _plano(inf.pbo),
        "sensibilidad": None
        if s is None
        else {
            "clase": s.clase,
            "pct": s.pct,
            "parametros": s.parametros,
            "variantes": [
                {
                    "nivel": v.variante.nivel,
                    "param": v.variante.param,
                    "valores": v.variante.valores,
                    "pasa": v.pasa,
                    "primer_fallo": v.primer_fallo,
                    "sharpe_fuera": v.sharpe_oos,
                }
                for v in s.variantes
            ],
        },
        "montecarlo": None
        if mc is None
        else {
            "neto_base": mc.neto_base,
            "dd_historico_pct": mc.dd_historico_pct,
            "dd_p95_pct": mc.dd_p95_pct,
            "ruina_pct": mc.ruina_pct,
            "aprueba_dd": mc.aprueba_dd,
            "aprueba_ruina": mc.aprueba_ruina,
            "bootstrap": _percentiles(mc.bootstrap.finales),
            "bloques": _percentiles(mc.bloques.finales),
            "omitir": _percentiles(mc.omitir.finales),
            "ruido": _percentiles(mc.ruido.finales),
            "desplazado": _percentiles(mc.desplazado.finales),
            "prob_perdida_pct": mc.bootstrap.prob_perdida_pct,
            "costes": [_plano(e) for e in mc.costes],
            "retraso": _plano(mc.retraso),
            "abanico": mc.abanico,
        },
        "multiactivo": None
        if inf.multiactivo is None
        else {
            "celdas": [
                {"simbolo": a, "tf": t} | _plano(c) for (a, t), c in inf.multiactivo.celdas.items()
            ],
            "relacionados": inf.multiactivo.relacionados,
            "pct_relacionados": inf.multiactivo.pct_relacionados,
        },
        "regimen": None if inf.regimen is None else _plano(inf.regimen),
        "cementerio": inf.cementerio,
    }


def _percentiles(x: np.ndarray) -> dict[str, float | None]:
    if not len(x):
        return {"p5": None, "p50": None, "p95": None}
    p5, p50, p95 = np.percentile(x, [5, 50, 95])
    return {"p5": float(p5), "p50": float(p50), "p95": float(p95)}
