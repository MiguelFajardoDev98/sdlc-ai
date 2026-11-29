"""Interfaz de línea de comandos para iniciar la aplicación web de tareas."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Callable, Sequence

from todo_list.web import TodoWebServer, create_app_server


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    """Parsea los argumentos de línea de comandos para el servidor web."""
    parser = argparse.ArgumentParser(
        prog="todo_list",
        description="Servidor web local de Lista de Tareas con persistencia JSON.",
    )
    parser.add_argument(
        "--host",
        default="127.0.0.1",
        help="Dirección de escucha del servidor (por defecto: 127.0.0.1).",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=8000,
        help="Puerto TCP de escucha (por defecto: 8000; use 0 para puerto libre).",
    )
    parser.add_argument(
        "--data-file",
        default=str(Path("data") / "tasks.json"),
        help="Ruta del archivo JSON de persistencia (por defecto: data/tasks.json).",
    )
    return parser.parse_args(argv)


def run_server(
    argv: Sequence[str] | None = None,
    server_factory: Callable[[Path | str, str, int], TodoWebServer] = create_app_server,
) -> int:
    """Arranca el servidor HTTP local y espera hasta interrupción del usuario."""
    args = parse_args(argv)
    server = server_factory(args.data_file, args.host, args.port)
    bound_host, bound_port = server.server_address[:2]
    print(f"Servidor To-Do List activo en http://{bound_host}:{bound_port}")
    print(f"Archivo de datos JSON: {Path(args.data_file).resolve()}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nDeteniendo servidor To-Do List...")
    finally:
        server.server_close()
    return 0
