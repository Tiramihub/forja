"""`forja web`: arranca la API en 127.0.0.1 (§14; plan de la Fase 4, §2)."""

import argparse


def ejecutar(args: argparse.Namespace) -> int:
    import uvicorn

    from api.app import crear_app

    if args.host == "127.0.0.1":
        print(f"Forja en http://127.0.0.1:{args.puerto} (solo en este PC). Ctrl+C para parar.")
    else:  # en un contenedor (docker-compose.yml lo publica solo en el 127.0.0.1 de la máquina)
        print(f"Forja escuchando en {args.host}:{args.puerto}. Ctrl+C para parar.")
    uvicorn.run(crear_app(), host=args.host, port=args.puerto, log_level="warning")
    return 0


def registrar(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    p = sub.add_parser("web", help="arranca la interfaz y la API, solo en este PC")
    p.add_argument("--puerto", type=int, default=8765)
    p.add_argument(
        "--host", default="127.0.0.1", help="por defecto solo este PC; 0.0.0.0 en un contenedor"
    )
    p.set_defaults(func=ejecutar)
