"""El flujo de la segunda campaña spot, en D1 (fase 18, ADR-0065): siete carteras, una por
hipótesis.

Los pasos son los de `core/flujos/spot_campana.py` (matriz, tiempos, calibrar, descubrir, elegir,
confirmar, informe) y los trabajadores, la medida y la cuenta son los mismos: lo que la fase 17
llevaba fijo (activos, temporalidad, fecha de confirmación, bloque, umbral de coste, número de
pruebas) sale de la matriz (`fase: 18`, `parametros`). Aquí está lo que cambia:

- **`matriz_d1`**: las 66 combinaciones y las 7 carteras, el inicio fiable y el primer dato
  de cada activo, lo «ya mirado» de `docs/spot18/numeros.json` y los tramos (los índices descubren
  con los datos que haya antes de 2018, marcados «poco fiables»; sin ninguno, «sin descubrimiento»;
  su confirmación empieza en 2018-01-01 o en su inicio fiable, lo más tarde).
- **`descubrir_d1`**: mide cada miembro con descubrimiento, contrasta cada cartera y corrige por
  Benjamini-Hochberg sobre las siete.
- **`elegir_d1`**: una hipótesis o «ninguna».
- **`confirmar_d1`**: una sola vez, con la cartera medida con el swap de la ficha y con swap cero:
  P1-a pide pasar con las dos.
- **`calibrar_d1`**: por cartera, con señales barajadas y efectos plantados en la cartera.

Nada abre el holdout: cada tramo acaba antes del corte del activo (`contexto_activo`).
"""

import pickle
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np

from core.banco import campana_d1 as cd
from core.banco import campana_spot as cb
from core.banco import generador_d1 as gd
from core.banco.campana import escribir_json, leer_json
from core.banco.campana_spot import ErrorSpot
from core.banco.cartera_spot import Candidata
from core.banco.contraste_cartera import ALFA_KS, ComponenteSintetico
from core.banco.medida_spot import MedidaSpot
from core.data.almacen import Almacen
from core.data.ficha import fichas_ejemplo
from core.data.formato import ts_a_iso
from core.flujos import spot_campana as fs
from core.flujos.backtest import asegurar_corte, elegir_dataset
from core.progreso import Progreso, avisar
from core.propfirm.empresa import cargar_empresa, perfil_prop
from core.trials.registro import Registro


def matriz_d1(
    *,
    almacen: Almacen,
    registro: Registro,
    salida: Path,
    activos: list[str] | None = None,
    inicios: dict[str, str] | None = None,
    parametros: dict[str, Any] | None = None,
    hipotesis: list[str] | None = None,
    confirmacion_desde: str = cd.CONFIRMACION_DESDE,
    numeros_ruta: Path | None = None,
    exigir_numeros: bool = False,
    avisos: list[str] | None = None,
) -> dict[str, Any]:
    """Escribe la matriz de las siete carteras y la devuelve. Lee del almacén solo el dataset, el
    timeframe base, el primer dato y el corte del holdout de cada activo (`asegurar_corte`: fija el
    de los que aún no lo tengan) y de `numeros.json` lo «ya mirado» y el inicio fiable (si no está,
    «pendiente»). No mide nada. Si ya hay otra distinta en `salida`, se niega: la matriz se fija
    una vez. `inicios`: el inicio fiable de un activo, si no se quiere el de `numeros.json`."""
    pedidos = {x.upper() for x in activos} if activos else None
    nombres = [a for a in gd.ACTIVOS if pedidos is None or a in pedidos]
    if hipotesis is not None:
        usados = {a for h in hipotesis for a in gd.hipotesis(h).activos}
        nombres = [a for a in nombres if a in usados]
    if numeros_ruta is None:
        candidato = fs.RAIZ_REPO / cd.RUTA_NUMEROS
        numeros_ruta = candidato if candidato.exists() else None
    numeros = cd.leer_numeros(numeros_ruta)
    if numeros.estado == "pendiente" and avisos is not None:
        avisos.append(f"{cd.RUTA_NUMEROS} no está: nada marcado «ya mirada» (entrada preparada)")
    info: dict[str, dict[str, Any]] = {}
    for sim in nombres:
        if sim not in fichas_ejemplo():
            raise ErrorSpot(f"{sim}: no hay ficha de símbolo")
        ds = elegir_dataset(almacen, sim, None)
        tf_base = almacen.tf_base(ds, sim)
        ts = almacen.leer(ds.dataset_id, sim, tf_base).column("ts").to_numpy()
        info[sim] = {
            "dataset_id": ds.dataset_id, "tf_base": tf_base, "primer_ts": ts_a_iso(int(ts[0])),
            "corte": asegurar_corte(registro, sim, tf_base, ts),
        }  # fmt: skip
        if (inicios or {}).get(sim):
            info[sim]["inicio_fiable"] = (inicios or {})[sim]
    mz = cd.construir_matriz_d1(
        activos=info, parametros=cd.con_parametros_d1(parametros), numeros=numeros,
        confirmacion_desde=confirmacion_desde, hipotesis=hipotesis, exigir_numeros=exigir_numeros,
    )  # fmt: skip
    if avisos is not None:
        for a, t in mz["tramos"].items():
            if t["sin_descubrimiento"]:
                avisos.append(f"{a}: sin descubrimiento (sin datos suficientes antes de 2018)")
            elif t["poco_fiable"]:
                avisos.append(
                    f"{a}: descubrimiento desde {t['inicio']}, antes del inicio fiable "
                    f"({t['inicio_fiable']}): poco fiable"
                )
    previa = leer_json(Path(salida))
    if previa is not None and previa.get("hash") != mz["hash"]:
        raise ErrorSpot(
            f"ya hay otra matriz fijada en {salida} ({str(previa.get('hash'))[:16]}): la matriz se "
            "fija antes de medir y no se cambia"
        )
    escribir_json(Path(salida), mz)
    return dict(mz)


def descubrir_d1(
    *,
    almacen: Almacen,
    mz: dict[str, Any],
    salida: Path,
    salida_md: Path,
    workers: int = 1,
    progreso: Progreso | None = None,
) -> dict[str, Any]:
    """Mide cada miembro con descubrimiento en su tramo (cuentan como selección), contrasta cada
    cartera, corrige por Benjamini-Hochberg sobre las de la matriz y escribe el informe para que
    Adrián elija **una** hipótesis o ninguna. Los «sin descubrimiento» no se miden. Reanudable por
    combinación."""
    carpeta = fs.carpeta_de(almacen, mz)
    idx = fs._indices(mz)
    items = [
        {"id": c["id"], "activo": c["activo"], "tipo": "descubrimiento",
         "salida": str(fs._ruta_ligera(carpeta, "descubrimiento", c["activo"], idx[c["id"]]))}
        for c in cd.con_descubrimiento(mz)
    ]  # fmt: skip
    pend = [it for it in items if not Path(it["salida"]).exists()]
    fs._ejecutar(fs._tareas(almacen, mz, pend), workers, progreso, "descubrimiento")
    ligeras = {it["id"]: cb.leer_ligera(Path(it["salida"])) for it in items}
    desc = cd.resumen_descubrimiento_d1(mz, ligeras)
    previo = leer_json(Path(salida))
    if previo is not None and previo.get("hash") != desc["hash"]:
        raise ErrorSpot(
            "ya hay otro descubrimiento escrito y no coincide con lo medido: ¿cambió algo?"
        )
    escribir_json(Path(salida), desc)
    Path(salida_md).parent.mkdir(parents=True, exist_ok=True)
    Path(salida_md).write_text(cd.informe_descubrimiento_d1_md(desc, mz), encoding="utf-8")
    return dict(leer_json(Path(salida)))


def elegir_d1(
    *,
    almacen: Almacen,
    mz: dict[str, Any],
    desc: dict[str, Any],
    componentes: list[str],
    salida: Path,
    confirmacion_ruta: Path,
) -> dict[str, Any]:
    """La elección de Adrián: **una** hipótesis («H3») o «ninguna» (la confirmación no se abre).
    Más de una se rechaza: la cartera de la confirmación tiene como mucho 10 miembros (ADR-0063) y
    juntar hipótesis lo rompería. Después de la confirmación ya no se puede cambiar."""
    carpeta = fs.carpeta_de(almacen, mz)
    if (carpeta / "confirmacion-1").exists() or Path(confirmacion_ruta).exists():
        raise ErrorSpot(
            "la cartera ya se confirmó: una cartera nueva es descriptiva (para confirmarla hace "
            "falta otro tramo, el holdout, con permiso de Adrián)"
        )
    if len(componentes) != 1:
        raise ErrorSpot("se elige una sola hipótesis (p. ej. «H3») o «ninguna»")
    h = componentes[0]
    el = cd.construir_eleccion_d1(mz, desc, None if h.lower() == "ninguna" else h.upper())
    escribir_json(Path(salida), el)
    return dict(leer_json(Path(salida)))


def _marca_de_confirmacion(
    carpeta: Path, el: dict[str, Any], commit: str, salida: Path, segundo_uso: bool
) -> tuple[int, Path]:
    uso = fs.siguiente_uso(carpeta)
    if uso > 1 and not segundo_uso:
        raise ErrorSpot(
            f"la cartera ya se confirmó (uso {uso - 1}): la confirmación se abre una sola vez. Un "
            "error posterior se repite con `--segundo-uso`, que lo marca y publica las dos"
        )
    if uso == 1 and segundo_uso:
        raise ErrorSpot("no hay una primera confirmación: `--segundo-uso` repite una ya hecha")
    if uso == 1 and fs._ruta_resultado(salida, 1).exists():
        raise ErrorSpot(f"ya existe {salida}: la confirmación se abre una sola vez")
    carp_uso = carpeta / f"confirmacion-{uso}"
    carp_uso.mkdir(parents=True, exist_ok=True)
    marca = carp_uso / "iniciada.json"
    if marca.exists():
        if leer_json(marca)["eleccion"] != el["hash"]:
            raise ErrorSpot("hay una confirmación empezada con otra elección")
    else:
        ahora = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
        escribir_json(
            marca, {"eleccion": el["hash"], "commit": commit, "uso": uso, "inicio": ahora}
        )
    return uso, carp_uso


def confirmar_d1(
    *,
    almacen: Almacen,
    registro: Registro,
    mz: dict[str, Any],
    desc: dict[str, Any],
    eleccion_ruta: Path,
    salida: Path,
    repo: Path,
    segundo_uso: bool = False,
    workers: int = 1,
    progreso: Progreso | None = None,
) -> dict[str, Any]:
    """La confirmación de la hipótesis elegida, **una sola vez**, con la cartera medida **dos
    veces**: con el swap de la ficha y con swap cero (ADR-0065). P1-a exige pasar con las dos: el
    contraste con p < 0,01 y `forja fondeo` apta. Se registra una prueba (la del swap de la ficha,
    que cuenta); la de swap cero es una variante que no cuenta. Sin hipótesis elegida («ninguna»),
    la confirmación no se abre. El tramo de cada miembro es el de la matriz (para los índices,
    desde 2018-01-01 o su inicio fiable, lo más tarde)."""
    el = leer_json(Path(eleccion_ruta))
    if el is None:
        raise ErrorSpot(f"no existe la elección {eleccion_ruta}: `spot-campana elegir`")
    cd.comprobar_eleccion_d1(el, mz, desc)
    if el["hipotesis"] is None:
        raise ErrorSpot("no se eligió ninguna hipótesis: la confirmación no se abre")
    commit = cb.comprobar_commiteado(Path(eleccion_ruta), Path(repo))
    carpeta = fs.carpeta_de(almacen, mz)
    uso, carp_uso = _marca_de_confirmacion(carpeta, el, commit, salida, segundo_uso)

    ids = [c["id"] for c in el["componentes"]]
    por_id = {c["id"]: c for c in mz["combinaciones"]}
    idx = fs._indices(mz)
    p = mz["parametros"]
    variantes = {"con_swap": "confirmacion", "sin_swap": "confirmacion_sin_swap"}
    avisar(progreso, "confirmacion", 1, 4)
    items = [
        {"id": i, "activo": por_id[i]["activo"], "tipo": tipo,
         "salida": str(carp_uso / f"{idx[i]:03d}-{v}.pkl")}
        for v, tipo in variantes.items()
        for i in ids
    ]  # fmt: skip
    fs._ejecutar(
        fs._tareas(almacen, mz, [it for it in items if not Path(it["salida"]).exists()]),
        workers, progreso, "confirmacion",
    )  # fmt: skip
    medidas: dict[str, dict[str, MedidaSpot]] = {
        v: {i: pickle.loads(Path(carp_uso / f"{idx[i]:03d}-{v}.pkl").read_bytes()) for i in ids}
        for v in variantes
    }
    cand: dict[str, Candidata | None] = {}
    for i in ids:
        if por_id[i].get("sin_descubrimiento"):
            cand[i] = None
        else:
            lig = cb.leer_ligera(
                fs._ruta_ligera(carpeta, "descubrimiento", por_id[i]["activo"], idx[i])
            )
            cand[i] = lig.candidata(ya_mirada=por_id[i]["ya_mirada"])
    ya = {i for i in ids if por_id[i]["ya_mirada"]}
    limpias = [i for i in ids if i not in ya]
    todas_ya = not limpias
    vol = float(p["vol_objetivo"])
    f, _ = cd.factores_cartera(cand, ids, vol)
    if not np.allclose(f, [c["factor_riesgo"] for c in el["componentes"]], rtol=1e-9):
        raise ErrorSpot("los factores de riesgo de la elección no son los que da el descubrimiento")
    f_sin: dict[str, float] | None = None
    if ya and limpias and any(cand[i] is not None for i in limpias):
        fl, _ = cd.factores_cartera({i: cand[i] for i in limpias}, limpias, vol)
        f_sin = dict(zip(limpias, (float(x) for x in fl), strict=True))

    # El contraste por bloques contra cada referencia, con y sin swap, con y sin las «ya mirada».
    avisar(progreso, "contraste", 2, 4)
    contrastes: dict[str, dict[str, dict[str, Any]]] = {}
    for v in variantes:
        conf = {i: cb.ligera_de(m) for i, m in medidas[v].items()}
        contrastes[v] = {
            tipo: cd.contraste_de_confirmacion(
                conf,
                ids,
                f,
                ya,
                f_sin,
                tipo,
                bloque=int(p["bloque"]),
                remuestreos=int(p["remuestreos_cartera"]),
                semilla=cb.semilla_de(p["semilla"], "contraste", tipo),
            )
            for tipo in cd.tipos_de_referencia(list(conf.values()))
        }
    tipo0 = next(iter(contrastes["con_swap"]))
    p_v = {v: max(x["p_p1a"] for x in contrastes[v].values()) for v in variantes}
    sharpe_conf = contrastes["con_swap"][tipo0]["sharpe"]
    sharpe_puerta = contrastes["con_swap"][tipo0]["sharpe_puerta"]

    # La cuenta única y `forja fondeo`, con y sin swap, completa y sin las «ya mirada».
    avisar(progreso, "fondeo", 3, 4)
    pf = p["perfil"]
    emp = cargar_empresa(fs.RAIZ_REPO / "docs" / "fondeo" / "empresas" / f"{pf['empresa']}.json")
    perfil = perfil_prop(emp, pf["programa"], pf["capital"])
    fichas = {s: fichas_ejemplo()[s] for s in {por_id[i]["activo"] for i in ids}}
    cuentas: dict[str, dict[str, Any]] = {}
    for v in variantes:
        completa = fs.cuenta_y_fondeo(mz, [medidas[v][i] for i in ids], f, perfil, fichas)
        sin_ya = (
            fs.cuenta_y_fondeo(
                mz, [medidas[v][i] for i in limpias],
                np.array([f_sin[i] for i in limpias]), perfil, fichas,
            )
            if ya and f_sin is not None
            else None
        )  # fmt: skip
        cuentas[v] = {"completa": completa, "sin_ya_miradas": sin_ya}
    aptas = {}
    for v, c in cuentas.items():
        cu = c["completa"] if not ya else c["sin_ya_miradas"]
        aptas[v] = bool(cu["criterio"]["apta"]) if cu is not None else False

    # P1-b: la escalera con el Sharpe de la confirmación, sin recorte, solo si P1-a pasa.
    escalera = fs.escalera_p1b(sharpe_puerta, mz) if sharpe_puerta is not None else None
    pu = cd.puertas_d1(
        p_con_swap=p_v["con_swap"], p_sin_swap=p_v["sin_swap"], apta_con_swap=aptas["con_swap"],
        apta_sin_swap=aptas["sin_swap"],
        sharpe=float(sharpe_puerta) if sharpe_puerta is not None else 0.0,
        prob_millon=None if escalera is None else escalera["mantiene"], parametros=p,
        todas_ya_miradas=todas_ya,
    )  # fmt: skip

    # Una sola prueba del registro, con sus miembros enlazados (ADR-0063); la de swap cero es una
    # variante que no cuenta.
    avisar(progreso, "registro", 4, 4)
    ruta_res = str(fs._ruta_resultado(salida, uso))
    fac = type("Factores", (), {"factores": f})()
    pruebas = {
        v: fs._registrar_cartera(
            registro,
            mz,
            el,
            medidas[v],
            ids,
            fac,
            p_v[v],
            sharpe_conf,
            uso,
            ruta_res,
            tipo_semilla=tipo0,
            seleccion=(v == "con_swap"),
            extra={
                "cartera.swap": "ficha" if v == "con_swap" else "cero",
                "cartera.hipotesis": el["hipotesis"],
            },
        )
        for v in variantes
    }
    conf_con = {i: cb.ligera_de(m) for i, m in medidas["con_swap"].items()}
    datos = cb.sellar(
        {
            "version": cd.VERSION,
            "fase": cd.FASE,
            "uso": uso,
            "segundo_uso": uso > 1,
            "huella_matriz": mz["hash"],
            "huella_descubrimiento": desc["hash"],
            "eleccion": {
                "hash": el["hash"],
                "commit": commit,
                "origen": el["origen"],
                "hipotesis": el["hipotesis"],
            },
            "prueba_id": pruebas["con_swap"],
            "prueba_id_sin_swap": pruebas["sin_swap"],
            "miembros": [
                {
                    "id": i,
                    "ya_mirada": i in ya,
                    "factor_riesgo": float(x),
                    "n_operaciones": conf_con[i].n_operaciones,
                    "sharpe_confirmacion": conf_con[i].sharpe,
                    "n_stops": conf_con[i].n_stops,
                    "sin_descubrimiento": cand[i] is None,
                    "tramo": [
                        ts_a_iso(medidas["con_swap"][i].desde),
                        ts_a_iso(medidas["con_swap"][i].hasta),
                    ],
                }
                for i, x in zip(ids, f, strict=True)
            ],
            "contrastes": contrastes,
            "p_contraste_p1a": max(p_v.values()),
            "p_por_swap": p_v,
            "sharpe_confirmacion": sharpe_conf,
            "sharpe_confirmacion_puerta": sharpe_puerta,
            "cuenta": cuentas,
            "escalera": escalera,
            "puertas": pu,
            "avisos": [a["texto"] for a in el["avisos"]],
            "nota": fs.NOTA,
        }
    )
    escribir_json(carp_uso / "resultado.json", datos)
    escribir_json(fs._ruta_resultado(salida, uso), datos)
    return dict(datos)


# --- La calibración por cartera -------------------------------------------------------------------


def _fabrica_d1(
    carpeta: Path, mz: dict[str, Any], ids: list[str], tipo: str
) -> Callable[[int], list[ComponenteSintetico]]:
    """El universo sin ventaja de una semilla con datos reales para una cartera: cada miembro con
    su señal barajada, la serie de la primera parte de la calibración («descubrimiento») y la de la
    segunda («confirmación») con su referencia `tipo`. Un miembro sin descubrimiento, o sin
    variación en la primera parte, no se puede dimensionar y no entra."""
    idx = fs._indices(mz)
    por_id = {c["id"]: c for c in mz["combinaciones"]}
    usables = [i for i in ids if not por_id[i].get("sin_descubrimiento")]

    def fabrica(semilla: int) -> list[ComponenteSintetico]:
        out: list[ComponenteSintetico] = []
        for i in usables:
            c = por_id[i]
            base = carpeta / "calibracion" / str(semilla)
            d = cb.leer_ligera(fs._ruta_ligera(base, "", c["activo"], idx[i], "-d"))
            k = cb.leer_ligera(fs._ruta_ligera(base, "", c["activo"], idx[i], "-c"))
            if float(np.std(d.rend)) == 0.0:
                continue
            out.append(
                ComponenteSintetico(
                    d.candidata(ya_mirada=c["ya_mirada"]), k.dias, k.rend, k.referencia(tipo)
                )
            )
        return out

    return fabrica


def _otra_referencia(carpeta: Path, mz: dict[str, Any], ids: list[str], semilla: int) -> str:
    """La segunda referencia de ADR-0005 de una cartera de un lado: «diaria» o «todas_las_barras»
    (regla de calendario), según lo que dejó la medida de la calibración."""
    idx = fs._indices(mz)
    por_id = {c["id"]: c for c in mz["combinaciones"]}
    for i in ids:
        if por_id[i].get("sin_descubrimiento"):
            continue
        base = carpeta / "calibracion" / str(semilla)
        k = cb.leer_ligera(fs._ruta_ligera(base, "", por_id[i]["activo"], idx[i], "-c"))
        otras = [t for t in k.referencias if t != "azar"]
        if otras:
            return otras[0]
    return "azar"


def calibrar_d1(
    *,
    almacen: Almacen,
    mz: dict[str, Any],
    salida: Path,
    workers: int = 1,
    repeticion: bool = False,
    progreso: Progreso | None = None,
) -> dict[str, Any]:
    """La calibración del plan §6 por cartera, solo sobre el descubrimiento partido (nunca la
    confirmación): las señales de cada miembro barajadas (`medir_combinacion(barajar=...)`, con el
    nulo de varias órdenes) y, por hipótesis, el p del contraste de su cartera contra su referencia
    en cada semilla. Sin ventaja: como mucho el 1 % a p < 0,01 y el 5 % a p < 0,05, y KS p > 0,01
    (informado). Con ventaja: un efecto de Sharpe 0,5, 0,8 y 1,2 plantado en la cartera. Todo como
    no selección. Los índices parten su tramo corto en dos: el informe avisa de que es ruido. Una
    primera vuelta y, si falla, una repetición con las semillas nuevas de la matriz."""
    from scipy import stats

    from core.banco.contraste_cartera import cadena

    cal = mz["parametros"]["calibracion"]
    previo = leer_json(Path(salida)) or {}
    intentos: list[dict[str, Any]] = list(previo.get("intentos", []))
    if previo and previo.get("huella_matriz") != mz["hash"]:
        raise ErrorSpot("la calibración escrita es de otra matriz")
    if repeticion:
        if len(intentos) != 1 or intentos[0]["pasa"]:
            raise ErrorSpot("la repetición solo vale una vez, tras una primera vuelta que falló")
    elif intentos:
        raise ErrorSpot("la calibración ya está hecha (la repetición es `--repeticion`)")
    base = cal["semilla_base_repeticion"] if repeticion else cal["semilla_base"]
    semillas = [base + k for k in range(int(cal["semillas"]))]
    carpeta = fs.carpeta_de(almacen, mz)
    idx = fs._indices(mz)
    items = []
    for s_ in semillas:
        for c in cd.con_descubrimiento(mz):
            for seg in ("d", "c"):
                ruta = fs._ruta_ligera(
                    carpeta / "calibracion" / str(s_), "", c["activo"], idx[c["id"]], f"-{seg}"
                )
                if not ruta.exists():
                    items.append(
                        {"id": c["id"], "activo": c["activo"], "tipo": "calibracion",
                         "segmento": seg, "salida": str(ruta),
                         "semilla": cb.semilla_de(s_, "barajada", c["id"], seg)}
                    )  # fmt: skip
    fs._ejecutar(fs._tareas(almacen, mz, items), workers, progreso, "calibracion")
    p_ = mz["parametros"]
    vol = float(p_["vol_objetivo"])
    por_id = {c["id"]: c for c in mz["combinaciones"]}
    por_hip: dict[str, Any] = {}
    for cart in mz["carteras"]:
        ids = list(cart["miembros"])
        if all(por_id[i].get("sin_descubrimiento") for i in ids):
            continue
        tipos = ["signo"]
        if len(cart["lados"]) == 1:
            tipos = ["azar", _otra_referencia(carpeta, mz, ids, semillas[0])]
        fabs = {t: _fabrica_d1(carpeta, mz, ids, t) for t in tipos}
        ps: list[float] = []
        vacias = 0
        efectos: dict[float, list[float]] = {float(e): [] for e in cal["efectos"]}
        for s_ in semillas:
            u_t = {t: fabs[t](s_) for t in tipos}
            if not all(u_t.values()):
                vacias += 1
                continue
            kw = {"vol_objetivo": vol, "remuestreos": cal["remuestreos"], "bloque": p_["bloque"],
                  "semilla": s_ + 1_000_003}  # fmt: skip
            ps.append(max(cadena(u, ids=[c.candidata.id for c in u], **kw).p for u in u_t.values()))
            for e in efectos:
                efectos[e].append(
                    max(
                        cd.p_con_efecto(u, [c.candidata.id for c in u], e, **kw)
                        for u in u_t.values()
                    )
                )
        x = np.asarray(ps)
        ks = float(stats.kstest(ps, "uniform").pvalue) if ps else 0.0
        r01 = float((x < 0.01).mean()) if len(x) else 0.0
        r05 = float((x < 0.05).mean()) if len(x) else 0.0
        parte = [por_id[i]["activo"] for i in ids if not por_id[i].get("sin_descubrimiento")]
        por_hip[cart["hipotesis"]] = {
            "referencias": tipos, "semillas_con_cartera": len(ps), "sin_cartera": vacias,
            "rechazo_001": r01, "rechazo_005": r05, "ks_p": ks,
            # Criterio del plan §6 (el de la fase 17, decisión de Adrián): por el umbral; la
            # prueba KS se informa, no decide.
            "pasa": bool(len(x) and r01 <= 0.01 + 1e-9 and r05 <= 0.05 + 1e-9),
            "ks_pasa": bool(ks > ALFA_KS),
            "ruido_por_pocos_datos": any(
                mz["tramos"][a]["calibracion"]["partida_a_la_mitad"] for a in parte
            ),
            "p": [float(v) for v in ps],
            "con_ventaja": [
                {"efecto": e, "detecta": float((np.asarray(v) < 0.01).mean()) if v else 0.0,
                 "p_mediana": float(np.median(v)) if v else 1.0}
                for e, v in efectos.items()
            ],
        }  # fmt: skip
    intento = {
        "repeticion": repeticion,
        "metodo": {
            "version": fs.version_medida(mz),
            "referencia_con_costes": fs.referencia_con_costes(mz),
        },
        "semilla_base": base,
        "semillas": len(semillas),
        "hipotesis": por_hip,
        "pasa": all(h["pasa"] for h in por_hip.values()),
    }
    intentos.append(intento)
    estado = (
        "pasa" if intento["pasa"]
        else ("falla_se_repite_una_vez" if not repeticion else "falla_dos_veces_se_para")
    )  # fmt: skip
    datos = {
        "fase": cd.FASE, "huella_matriz": mz["hash"], "parametros": cal, "intentos": intentos,
        "estado": estado,
        "que_valida": "el contraste de cada cartera contra su referencia (signo al azar en H1–H5; "
        "ADR-0005 en H6–H7); no el filtro de BH, que solo le quita candidatas. Los índices parten "
        "su tramo corto en dos: su calibración es ruido",
    }  # fmt: skip
    escribir_json(Path(salida), datos)
    return dict(leer_json(Path(salida)))


# --- El informe -----------------------------------------------------------------------------------


def informe_md_d1(
    mz: dict[str, Any],
    tiempos_: dict[str, Any] | None,
    calibracion: dict[str, Any] | None,
    desc: dict[str, Any] | None,
    eleccion: dict[str, Any] | None,
    confirmaciones: list[dict[str, Any]],
) -> str:
    """El informe de la campaña en D1: todo lo que haya y «pendiente» de lo que no."""
    _p, _pct = fs._p, fs._pct
    t = mz["totales"]
    p = mz["parametros"]
    out = [
        "# Campaña spot en D1 (fase 18)",
        "",
        f"Matriz `{mz['hash'][:16]}`: {t['pruebas']} carteras (una por hipótesis, hasta 10 "
        f"miembros) y {t['combinaciones']} combinaciones en {len(t['por_activo'])} activos; "
        f"{t['ya_miradas']} «ya mirada» (numeros: {mz['numeros']['estado']}), "
        f"{t['poco_fiables']} con descubrimiento poco fiable y {t['sin_descubrimiento']} sin "
        "descubrimiento. La confirmación llega hasta el corte del holdout, que no se abre.",
        "",
        "## Tramos de cada activo",
        "",
        "| Activo | Primer dato | Inicio fiable | Descubrimiento | Confirmación desde | Nota |",
        "|---|---|---|---|---|---|",
    ]
    for a, x in mz["tramos"].items():
        d = x["descubrimiento"]
        nota = (
            "sin descubrimiento"
            if x["sin_descubrimiento"]
            else ("poco fiable" if x["poco_fiable"] else "")
        )
        out.append(
            f"| {a} | {x['primer_dato']} | {x['inicio_fiable']} | "
            f"{'—' if d is None else d['desde'] + ' a ' + d['hasta']} | "
            f"{x['confirmacion']['desde']} | {nota} |"
        )
    out += [
        "",
        "## Parámetros del registro previo",
        "",
        "| Parámetro | Valor |",
        "|---|---|",
        f"| Temporalidad | {p['temporalidad']} |",
        f"| Bloque del contraste | {p['bloque']} días hábiles |",
        f"| Umbral de coste | {_pct(p['coste_max'])} de la ganancia bruta |",
        f"| Riesgo base por miembro | {p['riesgo_pct']} % (stop del tamaño de 50 ATR(20)) |",
        f"| Volatilidad diaria de la cartera | {_pct(p['vol_objetivo'])} |",
        f"| Límite al dólar | {p['cuenta'].get('max_divisa_neta')} posiciones netas |",
        f"| Cuenta | {p['cuenta']['capital']:g}, lotes «{p['cuenta']['redondeo_lote']}» |",
        f"| Perfil de la empresa | {p['perfil']['empresa']} {p['perfil']['programa']} "
        f"{p['perfil']['capital']:g} |",
        f"| Puertas | p < {p['puertas']['p1a_p']} con y sin swap; escalera ≥ "
        f"{_pct(p['puertas']['p1b_prob_min'])}; auditoría con Sharpe > "
        f"{p['puertas']['auditoria_sharpe']} |",
        f"| Semilla base | {p['semilla']} |",
        "",
        "## Tiempos",
        "",
    ]
    if tiempos_:
        s = tiempos_["segundos_por_combinacion"]
        horas = _p(tiempos_["calibracion_estimada_s"] / 3600, 1)
        out += [
            f"{tiempos_['combinaciones_medidas']} combinaciones medidas: {_p(s['media'], 1)} s de "
            f"media por combinación. Calibración estimada: {horas} h (secuencial).",
            "",
        ]
    else:
        out += ["Pendiente.", ""]
    out += ["## Calibración (no mira la confirmación)", ""]
    if calibracion:
        efectos = [float(e) for e in calibracion["parametros"]["efectos"]]
        cols = " | ".join(f"Efecto {_p(e, 1)}" for e in efectos)
        for k, it in enumerate(calibracion["intentos"], 1):
            out += [
                f"**Intento {k}{' (repetición)' if it['repeticion'] else ''}**, {it['semillas']} "
                f"semillas: {'pasa' if it['pasa'] else 'NO pasa'}.",
                "",
                f"| Hipótesis | Rechazo a 0,01 | Rechazo a 0,05 | KS p | Pasa | {cols} | Nota |",
                "|---|---|---|---|---|" + "---|" * len(efectos) + "---|",
            ]
            for h, x in it["hipotesis"].items():
                v = {f["efecto"]: f for f in x["con_ventaja"]}
                aviso = "ruido: pocos datos" if x["ruido_por_pocos_datos"] else ""
                detecta = " | ".join(_pct(v[e]["detecta"]) for e in efectos)
                out.append(
                    f"| {h} | {_pct(x['rechazo_001'])} | {_pct(x['rechazo_005'])} | "
                    f"{_p(x['ks_p'])} | {'sí' if x['pasa'] else 'NO'} | {detecta} | {aviso} |"
                )
            out.append("")
        out += [f"Estado: {calibracion['estado']}. {calibracion['que_valida']}.", ""]
    else:
        out += ["Pendiente.", ""]
    out += ["## Descubrimiento", ""]
    if desc:
        e = desc["embudo"]
        out += [
            f"De {e['carteras']} carteras, {e['spread_x15']} son candidatas (Sharpe en las dos "
            f"mitades: {e['sharpe_mitades']}; q de BH: {e['q_bh']}; coste: {e['coste']}). "
            "Todas, con sus métricas, en `docs/spot18/descubrimiento.md`.",
            "",
        ]
    else:
        out += ["Pendiente.", ""]
    out += ["## Elección de Adrián", ""]
    if eleccion:
        if eleccion["hipotesis"] is None:
            out += ["Ninguna: la confirmación no se abre y el tramo queda intacto.", ""]
        else:
            out += [f"**{eleccion['hipotesis']}** {eleccion.get('nombre', '')}", "",
                    "| Miembro | Ya mirada | Factor de riesgo | Origen del factor |",
                    "|---|---|---|---|"]  # fmt: skip
            out += [
                f"| {c['id']} | {'sí' if c['ya_mirada'] else 'no'} | "
                f"{_p(c['factor_riesgo'], 3)} | {c['origen_factor']} |"
                for c in eleccion["componentes"]
            ]
            out += [""] + [f"- Aviso: {a['texto']}" for a in eleccion["avisos"]] + [""]
    else:
        out += ["Pendiente.", ""]
    out += ["## Confirmación", ""]
    if not confirmaciones:
        out += ["Pendiente: se abre una sola vez, con la elección en un commit.", ""]
    for c in confirmaciones:
        titulo = f"### Uso {c['uso']}" + (" (segundo uso: repetición)" if c["segundo_uso"] else "")
        out += [titulo, ""]
        for v, tipos in c["contrastes"].items():
            for tipo, x in tipos.items():
                out.append(
                    f"- Contraste ({v.replace('_', ' ')}) contra la referencia «{tipo}»: "
                    f"p = {_p(x['p'], 4)}; sin las «ya mirada»: {_p(x['p_sin_ya_miradas'], 4)}."
                )
        out.append(f"- Sharpe de la confirmación: {_p(c['sharpe_confirmacion'], 2)} "
                   f"(el de la puerta: {_p(c['sharpe_confirmacion_puerta'], 2)}).")  # fmt: skip
        for v, cuentas in c["cuenta"].items():
            for nombre, cu in cuentas.items():
                if cu is None:
                    continue
                out.append(
                    f"- Cuenta única ({v.replace('_', ' ')}, {nombre.replace('_', ' ')}), "
                    f"{cu['perfil']}: pasa el {_pct(cu['p_pasar'])}, rompe la diaria el "
                    f"{_pct(cu['p_violar']['diaria'])} y la total el "
                    f"{_pct(cu['p_violar']['total'])}; "
                    f"{'APTA' if cu['criterio']['apta'] else 'no apta'}"
                    f"{fs._porque(cu['criterio'])}."
                )
        e = c["escalera"]
        if e:
            out.append(
                f"- Escalera con empresas (Sharpe {_p(e['sharpe'], 2)}, {e['cuentas']} cuentas, "
                f"{e['dias']} días, sin recorte): mantiene 1 M el {_pct(e['mantiene'])}."
            )
        pu = c["puertas"]
        con, sin = pu["con_swap"], pu["sin_swap"]
        out += [
            f"- **P1-a: {'sí' if pu['p1a'] else 'no'}** (con swap: p = {_p(con['p'], 4)}, "
            f"{'apta' if con['apta'] else 'no apta'}; sin swap: p = {_p(sin['p'], 4)}, "
            f"{'apta' if sin['apta'] else 'no apta'}). "
            f"**P1-b: {'sí' if pu['p1b'] else 'no'}.** {pu['estado']}.",
            "",
        ]
    out += [fs.NOTA, ""]
    return "\n".join(out)


def escribir_informe_d1(
    *,
    mz: dict[str, Any],
    salida: Path,
    tiempos_ruta: Path,
    calibracion_ruta: Path,
    descubrimiento_ruta: Path,
    eleccion_ruta: Path,
    confirmacion_ruta: Path,
) -> Path:
    confs = []
    uso = 1
    while True:
        c = leer_json(fs._ruta_resultado(confirmacion_ruta, uso))
        if c is None:
            break
        cb.comprobar_sello(c, f"la confirmación {uso}")
        confs.append(c)
        uso += 1
    texto = informe_md_d1(
        mz, leer_json(tiempos_ruta), leer_json(calibracion_ruta), leer_json(descubrimiento_ruta),
        leer_json(eleccion_ruta), confs,
    )  # fmt: skip
    Path(salida).parent.mkdir(parents=True, exist_ok=True)
    Path(salida).write_text(texto, encoding="utf-8")
    return Path(salida)
