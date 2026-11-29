"""Punto de entrada CLI para ejecutar el servidor web de Lista de Tareas."""

from __future__ import annotations

import argparse
from pathlib import Path

from todo_list.server import run_server


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Interpreta los argumentos de línea de comandos del servidor."""
    parser = argparse.ArgumentParser(
        prog="todo_list",
        description="Aplicación web de Lista de Tareas en español (librería estándar).",
    )
    parser.add_argument(
        "--host",
        default="127.0.0.1",
        help="Dirección IP o host donde escuchar (por defecto: 127.0.0.1).",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=8000,
        help="Puerto TCP de escucha (por defecto: 8000).",
    )
    parser.add_argument(
        "--data-file",
        type=Path,
        default=Path("data/tasks.json"),
        help="Ruta al archivo JSON de persistencia (por defecto: data/tasks.json).",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    """Inicia la aplicación web con los parámetros configurados."""
    args = parse_args(argv)
    run_server(host=args.host, port=args.port, data_file=args.data_file)


if __name__ == "__main__":
    main()
