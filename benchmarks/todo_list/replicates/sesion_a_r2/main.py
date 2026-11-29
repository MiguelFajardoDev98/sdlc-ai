"""Punto de entrada principal para ejecutar la aplicación web de Lista de Tareas."""

from __future__ import annotations

import argparse
import webbrowser
from pathlib import Path

from todo_app.server import crear_servidor
from todo_app.service import GestorTareas
from todo_app.storage import RepositorioJSON


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Aplicación web de Lista de Tareas con persistencia JSON (librería estándar)."
    )
    parser.add_argument(
        "--host",
        default="127.0.0.1",
        help="Dirección host donde escuchar (por defecto: 127.0.0.1).",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=8000,
        help="Puerto HTTP donde escuchar (por defecto: 8000).",
    )
    parser.add_argument(
        "--data-file",
        default=str(Path(__file__).resolve().parent / "data" / "tareas.json"),
        help="Ruta del archivo JSON para persistencia.",
    )
    parser.add_argument(
        "--abrir",
        action="store_true",
        help="Abre automáticamente la interfaz web en el navegador predeterminado.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    repositorio = RepositorioJSON(args.data_file)
    gestor = GestorTareas(repositorio)
    servidor = crear_servidor(gestor, host=args.host, port=args.port)
    host_real, port_real = servidor.server_address[:2]
    url = f"http://{host_real}:{port_real}"

    print(f"Servidor de Lista de Tareas activo en {url}")
    print(f"Archivo de persistencia JSON: {Path(args.data_file).resolve()}")
    print("Presiona Ctrl+C para detener el servidor.")

    if args.abrir:
        webbrowser.open(url)

    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        print("\nDeteniendo servidor...")
    finally:
        servidor.server_close()


if __name__ == "__main__":
    main()
