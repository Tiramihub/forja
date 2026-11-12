"""`forja datos importar | descargar | calidad | listar`."""

import argparse
import json
import re
import sys
from datetime import UTC, date, datetime
from pathlib import Path

from cli.config import raiz_almacen, raiz_dukascopy
from core.data.almacen import Almacen
from core.data.descargar import DiscoInsuficiente, ErrorDescarga, SinDatos
from core.data.descargar.catalogo import Mercado, buscar, seleccionar
from core.data.descargar.catalogo import cargar as cargar_catalogo
from core.data.descargar.dukascopy import EscalaInconsistente
from core.data.descargar.fichas import TablaSinAprobar, cargar_costes, generar_fichas
from core.data.ficha import fichas_ejemplo
from core.data.importar import Importado, binance, mt5
from core.data.importar.dukascopy import importar as importar_dukascopy
from core.data.importar.dukascopy import localizar
from core.data.remuestreo import TF_NS
from core.flujos.datos import guardar_importado
from core.flujos.descarga import Opciones, ResultadoDescarga, descargado, descargar_mercado
from core.progreso import Progreso, avisar


def _fecha(texto: str | None) -> datetime | None:
    return None if texto is None else datetime.fromisoformat(texto).replace(tzinfo=UTC)


def _leer_fuente(args: argparse.Namespace) -> tuple[Importado, str, str, str, str]:
    """(datos importados, símbolo, timeframe, fuente para el manifiesto, nota)."""
    if args.fuente == "dukascopy":
        if not args.simbolo:
            raise ValueError("--simbolo es obligatorio con Dukascopy")
        simbolo = args.simbolo.upper()
        carpeta, tf = localizar(raiz_dukascopy(), simbolo)
        r = importar_dukascopy(carpeta, simbolo, desde=_fecha(args.desde), hasta=_fecha(args.hasta))
        return r, simbolo, tf, "dukascopy", f"Importado de {carpeta}"
    if not args.fichero:
        raise ValueError(f"--fichero es obligatorio con {args.fuente}")
    ficheros = [Path(f) for f in args.fichero]
    if args.fuente == "mt5":
        meta = mt5.cabecera(ficheros[0])
        simbolo = (args.simbolo or meta.get("simbolo", "")).upper()
        tf = args.tf or meta.get("timeframe", "")
        if not simbolo or tf not in TF_NS:
            raise ValueError(
                "el CSV de MT5 no dice el símbolo o el timeframe: usa --simbolo y --tf"
            )
        r = mt5.importar(ficheros[0], zona_servidor=args.zona_servidor)
        servidor = re.sub(r"[^a-z0-9_.-]+", "-", meta.get("servidor", "desconocido").lower())
        return r, simbolo, tf, f"mt5:{servidor}", f"Exportado de MT5 ({args.zona_servidor})"
    if not args.simbolo or args.tf not in TF_NS:
        raise ValueError("Binance necesita --simbolo y --tf")
    r = binance.importar(ficheros)
    return r, args.simbolo.upper(), args.tf, "binance", "Klines públicos de Binance"


def importar(args: argparse.Namespace) -> int:
    try:
        r, simbolo, tf, fuente, nota = _leer_fuente(args)
    except (FileNotFoundError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    g = guardar_importado(r, simbolo, tf, fuente=fuente, nota=nota, raiz_almacen=raiz_almacen())
    if g.ya_existia:
        print(f"{simbolo} {tf}: ya está en el almacén como {g.dataset_id}")
        return 0
    print(f"{simbolo} {tf}: dataset {g.dataset_id}, {g.filas} barras, {g.desde} a {g.hasta}")
    print(f"  holdout del activo desde {g.corte}")
    print(
        f"  relleno eliminado {g.calidad.get('barras_relleno_eliminadas', 0)}, "
        f"huecos {g.calidad['huecos']['numero']}, cobertura {g.calidad['cobertura_pct']} %"
    )
    return 0


def _hace(texto: str | None) -> date | None:
    return None if texto is None else date.fromisoformat(texto)


def mercados_de(args: argparse.Namespace) -> list[Mercado]:
    """Los mercados del catálogo que pide `forja datos descargar`. KeyError o ValueError si los
    argumentos no bastan."""
    catalogo = cargar_catalogo()
    if args.todos:
        return seleccionar(catalogo, prioridad_max=args.prioridad, fuente=args.fuente)
    if args.fuente and args.simbolo:
        return [buscar(catalogo, args.simbolo, args.fuente)]
    raise ValueError("indica --fuente y --simbolo, o bien --todos")


def opciones_descarga(args: argparse.Namespace) -> Opciones:
    return Opciones(
        backend=args.backend,
        hilos=args.hilos,
        intervalo_s=args.intervalo,
        ticks_si_faltan=not args.sin_ticks,
        minimo_disco_gb=args.minimo_disco_gb,
        borrar_cache=args.borrar_cache,
    )


def lanzar_descarga(
    args: argparse.Namespace, progreso: Progreso | None = None
) -> ResultadoDescarga:
    """Un solo mercado de `forja datos descargar --fuente F --simbolo S`, como trabajo de la API:
    el mismo catálogo, las mismas opciones y el mismo camino que el comando (ADR-0023)."""
    if args.todos:
        raise ValueError("desde la interfaz se descarga un mercado cada vez")
    [m] = mercados_de(args)

    def avance(hecho: int, total: int) -> None:
        if total > 0:
            avisar(progreso, "descarga", min(max(hecho, 1), total), total, m.simbolo)

    return descargar_mercado(
        m,
        raiz_almacen(),
        desde=_hace(args.desde),
        hasta=_hace(args.hasta),
        opciones=opciones_descarga(args),
        progreso=avance,
        rango_parcial=args.rango_parcial,
    )


def descargar(args: argparse.Namespace) -> int:
    """0 = todo bien; 2 = argumentos; 3 = alerta de calidad (se para); 4 = fallo de descarga o
    de disco (se para). Con `--todos`, volver a lanzarlo salta lo ya descargado."""
    try:
        mercados = mercados_de(args)
        desde, hasta = _hace(args.desde), _hace(args.hasta)
    except (KeyError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    raiz = raiz_almacen()
    almacen = Almacen(raiz)
    pendientes = [m for m in mercados if args.rehacer or not descargado(almacen, m.simbolo)]
    print(f"{len(pendientes)} mercados por descargar de {len(mercados)} elegidos")
    if args.simulacro:
        for m in pendientes:
            print(f"  P{m.prioridad} {m.fuente:9s} {m.simbolo:14s} {m.clase:13s} desde {m.desde}")
        return 0
    opciones = opciones_descarga(args)
    sin_datos: list[str] = []
    for i, m in enumerate(pendientes, start=1):
        print(f"[{i}/{len(pendientes)}] {m.simbolo} ({m.fuente} {m.codigo}, P{m.prioridad})",
              flush=True)  # fmt: skip
        try:
            r = descargar_mercado(
                m,
                raiz,
                desde=desde,
                hasta=hasta,
                opciones=opciones,
                rango_parcial=args.rango_parcial,
            )
        except SinDatos as e:
            print(f"  SIN DATOS: {m.simbolo}: {e}", file=sys.stderr)
            sin_datos.append(m.simbolo)
            continue
        except (ErrorDescarga, DiscoInsuficiente, EscalaInconsistente, ValueError) as e:
            print(f"error: {m.simbolo}: {e}", file=sys.stderr)
            return 4
        estado = "ya estaba" if r.ya_existia else "guardado"
        print(
            f"  {estado}: dataset {r.dataset_id}, {r.filas} barras, {r.desde} a {r.hasta}, "
            f"{r.segundos} s"
        )
        print(f"  holdout desde {r.corte}; {json.dumps(r.resumen, ensure_ascii=False)}")
        if r.alertas:
            for a in r.alertas:
                print(f"  ALERTA: {a}", file=sys.stderr)
            print(f"parada: {m.simbolo} tiene alertas de calidad; revisar antes de seguir",
                  file=sys.stderr)  # fmt: skip
            return 3
    if sin_datos:
        print(f"mercados sin datos en la fuente: {', '.join(sin_datos)}", file=sys.stderr)
        return 5
    return 0


def fichas(args: argparse.Namespace) -> int:
    """Muestra el estado de la tabla de costes por clase y, con --generar, escribe las fichas
    de los mercados del catálogo que aún no tienen una. Se niega mientras la tabla sea una
    propuesta sin aprobar."""
    tabla = cargar_costes()
    print(f"tabla de costes por clase: {tabla.estado}")
    if not args.generar:
        for clase, c in tabla.clases.items():
            print(f"  {clase:14s} contrato {c.contrato:g}, comisión {c.comision:g} "
                  f"({c.comision_modo}), swap {c.swap_largo:g}/{c.swap_corto:g} "
                  f"({c.swap_modo})  [{c.base}]")  # fmt: skip
        return 0
    try:
        escritas = generar_fichas(
            cargar_catalogo(), tabla, Path(args.destino), existentes=set(fichas_ejemplo())
        )
    except TablaSinAprobar as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    print(f"{len(escritas)} fichas escritas en {args.destino}")
    return 0


def calidad(args: argparse.Namespace) -> int:
    almacen = Almacen(raiz_almacen())
    if not almacen.existe(args.dataset_id):
        print(f"error: no existe el dataset {args.dataset_id}", file=sys.stderr)
        return 2
    print(json.dumps(almacen.calidad(args.dataset_id), indent=2, ensure_ascii=False))
    return 0


def listar(_: argparse.Namespace) -> int:
    for m in Almacen(raiz_almacen()).listar():
        simbolos = ",".join(m.simbolos)
        tfs = ",".join(m.timeframes)
        rango = f"{m.desde} a {m.hasta}"
        print(f"{m.dataset_id}  {m.fuente:10s} {simbolos:12s} {tfs:6s} {rango}  {m.filas}")
    return 0


def calendario(args: argparse.Namespace) -> int:
    """El calendario de noticias (plan de la fase 8, §1): exportado del de MT5 o de un CSV propio.
    Se guarda en el almacén y se escribe el CSV que lee el EA en el tester."""
    from core.data import calendario as cal

    raiz = raiz_almacen()
    try:
        if args.csv:
            tabla = cal.importar_propio(Path(args.csv).read_text(encoding="utf-8"))
            fuente = f"csv propio: {Path(args.csv).name}"
        else:
            from core.mql.tester import ErrorTerminal, exportar_calendario

            try:
                ruta = exportar_calendario(args.dias)
            except ErrorTerminal as e:
                print(f"error: {e}", file=sys.stderr)
                return 1
            tabla = cal.importar_mt5(ruta.read_text(encoding="ascii", errors="replace"),
                                     args.zona_servidor)  # fmt: skip
            fuente = f"MT5 ({args.zona_servidor})"
        man = cal.guardar(raiz, tabla, fuente)
    except (cal.ErrorCalendario, OSError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    if args.csv and not args.sin_ea:
        try:
            from core.vivo.interruptor import carpeta_comun

            cal.escribir_para_ea(tabla, carpeta_comun() / "calendario.csv", args.zona_servidor)
        except (OSError, KeyError) as e:
            print(f"aviso: no se escribió el CSV del EA (sin MT5 en este equipo): {e}")
    print(f"  {man['eventos']} eventos ({man['alta']} de importancia alta), {man['desde'][:10]} a "
          f"{man['hasta'][:10]}; monedas: {', '.join(man['monedas'][:12])}")  # fmt: skip
    return 0


def registrar(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    p = sub.add_parser("datos", help="importar y revisar datos")
    s = p.add_subparsers(dest="accion", required=True)
    i = s.add_parser("importar", help="importa un símbolo al almacén")
    i.add_argument("--fuente", required=True, choices=["dukascopy", "mt5", "binance"])
    i.add_argument("--simbolo", help="obligatorio con Dukascopy y Binance")
    i.add_argument("--fichero", nargs="+", help="CSV de MT5, o CSV/ZIP de Binance")
    i.add_argument("--tf", help="timeframe (Binance; en MT5 sale del CSV)")
    i.add_argument(
        "--zona-servidor", default="ny+7", help="MT5: ny+7 (por defecto), eet o fijo:<horas>"
    )
    i.add_argument("--desde")
    i.add_argument("--hasta")
    i.set_defaults(func=importar)
    d = s.add_parser("descargar", help="descarga mercados del catálogo (Dukascopy, Binance)")
    d.add_argument("--fuente", choices=["dukascopy", "binance"])
    d.add_argument("--simbolo", help="símbolo del catálogo (EURUSD, BTCUSDT...)")
    d.add_argument("--todos", action="store_true", help="todo el catálogo (o la --fuente)")
    d.add_argument("--prioridad", type=int, choices=[1, 2, 3], default=3,
                   help="con --todos: hasta esta prioridad (1, 2 o 3)")  # fmt: skip
    d.add_argument("--desde", help="AAAA-MM-DD; por defecto el primer día con datos")
    d.add_argument("--hasta", help="AAAA-MM-DD exclusivo; por defecto hoy")
    d.add_argument("--backend", choices=["jetta", "datafeed"], default="jetta")
    d.add_argument("--hilos", type=int, default=4)
    d.add_argument("--intervalo", type=float, default=0.1, help="segundos entre peticiones")
    d.add_argument("--sin-ticks", action="store_true", help="no rellenar días con ticks")
    d.add_argument("--minimo-disco-gb", type=float, default=20.0)
    d.add_argument("--borrar-cache", action="store_true", help="borra lo bajado al guardar")
    d.add_argument("--rehacer", action="store_true", help="con --todos: también los ya bajados")
    d.add_argument(
        "--rango-parcial",
        action="store_true",
        help="permite un --desde/--hasta parcial en un mercado sin holdout fijado",
    )
    d.add_argument("--simulacro", action="store_true", help="solo lista lo que se descargaría")
    d.set_defaults(func=descargar)
    f = s.add_parser("fichas", help="fichas de los mercados del catálogo (costes por clase)")
    f.add_argument("--generar", action="store_true", help="escribe las fichas (tabla aprobada)")
    f.add_argument("--destino", default="core/data/fichas")
    f.set_defaults(func=fichas)
    c = s.add_parser("calidad", help="muestra el reporte de calidad de un dataset")
    c.add_argument("dataset_id")
    c.set_defaults(func=calidad)
    s.add_parser("listar", help="lista los datasets del almacén").set_defaults(func=listar)
    k = s.add_parser("calendario", help="calendario de noticias: del de MT5 o de un CSV propio")
    k.add_argument("--dias", type=int, default=7300, help="días hacia atrás (exportando de MT5)")
    k.add_argument("--csv", help="un CSV propio: fecha_utc,moneda,importancia,nombre")
    k.add_argument("--zona-servidor", default="eet", help="eet (MetaQuotes-Demo) o ny+7")
    k.add_argument("--sin-ea", action="store_true", help="no escribir el CSV del EA en MT5")
    k.set_defaults(func=calendario)
