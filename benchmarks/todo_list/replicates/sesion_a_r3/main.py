"""Punto de entrada CLI para ejecutar la aplicación Web de Lista de Tareas."""

from __future__ import annotations

import argparse
from pathlib import Path

from todo_app.server import run_server


def parse_args() -> argparse.Namespace:
    """Procesa los argumentos de línea de comandos."""
    parser = argparse.ArgumentParser(
        description="Aplicación Web de Lista de Tareas con persistencia JSON."
    )
    parser.add_argument(
        "--host",
        default="127.0.0.1",
        help="Dirección de escucha (por defecto: 127.0.0.1).",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=8000,
        help="Puerto HTTP en localhost (por defecto: 8000).",
    )
    parser.add_argument(
        "--data",
        default=str(Path(__file__).resolve().parent / "tareas.json"),
        help="Ruta del archivo JSON de persistencia.",
    )
    return parser.parse_args()


def main() -> None:
    """Inicia el servidor web local."""
    args = parse_args()
    run_server(host=args.host, port=args.port, data_file=args.data)


if __name__ == "__main__":
    main()
