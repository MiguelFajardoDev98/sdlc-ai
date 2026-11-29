"""Servidor HTTP y API REST en librería estándar para la Lista de Tareas."""

from __future__ import annotations

import json
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, unquote, urlparse

from .exceptions import TaskError, ValidationError
from .service import TaskService
from .storage import JsonTaskRepository

STATIC_DIR = Path(__file__).resolve().parent / "static"

_STATIC_FILES: dict[str, tuple[str, str]] = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/index.html": ("index.html", "text/html; charset=utf-8"),
    "/styles.css": ("styles.css", "text/css; charset=utf-8"),
    "/app.js": ("app.js", "application/javascript; charset=utf-8"),
}


class TodoHTTPServer(ThreadingHTTPServer):
    """Servidor HTTP con referencia al servicio de tareas y modo silencioso opcional."""

    daemon_threads = True

    def __init__(
        self,
        server_address: tuple[str, int],
        service: TaskService,
        quiet: bool = False,
    ) -> None:
        self.service = service
        self.quiet = quiet
        super().__init__(server_address, TodoRequestHandler)


class TodoRequestHandler(BaseHTTPRequestHandler):
    """Manejador de peticiones HTTP para archivos estáticos y endpoints JSON."""

    server: TodoHTTPServer

    def log_message(self, format: str, *args: Any) -> None:
        if not self.server.quiet:
            super().log_message(format, *args)

    def _send_json(self, status: int, payload: dict[str, Any]) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _send_static(self, filename: str, content_type: str) -> None:
        file_path = STATIC_DIR / filename
        if not file_path.is_file():
            self._send_json(HTTPStatus.NOT_FOUND, {"error": "Recurso estático no encontrado."})
            return
        content = file_path.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def _read_json_body(self) -> dict[str, Any]:
        length_header = self.headers.get("Content-Length")
        if length_header is None:
            return {}
        try:
            length = int(length_header)
        except ValueError as exc:
            raise ValidationError("Encabezado Content-Length inválido.") from exc
        if length <= 0:
            return {}
        raw = self.rfile.read(length)
        try:
            data = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ValidationError("El cuerpo de la petición no es JSON válido.") from exc
        if not isinstance(data, dict):
            raise ValidationError("El cuerpo JSON debe ser un objeto.")
        return data

    def _handle_error(self, error: Exception) -> None:
        if isinstance(error, TaskError):
            self._send_json(error.status_code, {"error": str(error)})
        else:
            self._send_json(
                HTTPStatus.INTERNAL_SERVER_ERROR,
                {"error": "Error interno inesperado en el servidor."},
            )

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path

        if path in _STATIC_FILES:
            filename, content_type = _STATIC_FILES[path]
            self._send_static(filename, content_type)
            return

        try:
            if path == "/api/health":
                self._send_json(HTTPStatus.OK, {"status": "ok"})
                return

            if path == "/api/summary":
                summary = self.server.service.obtener_resumen()
                self._send_json(HTTPStatus.OK, summary)
                return

            if path == "/api/tasks":
                qs = parse_qs(parsed.query)
                estado = qs.get("estado", [None])[0]
                prioridad = qs.get("prioridad", [None])[0]
                busqueda = qs.get("busqueda", [None])[0]
                etiqueta = qs.get("etiqueta", [None])[0]
                solo_vencidas_raw = (qs.get("solo_vencidas", ["false"])[0] or "").lower()
                solo_vencidas = solo_vencidas_raw in {"1", "true", "si", "sí"}

                tasks = self.server.service.listar_tareas_detalladas(
                    estado=estado,
                    prioridad=prioridad,
                    busqueda=busqueda,
                    etiqueta=etiqueta,
                    solo_vencidas=solo_vencidas,
                )
                self._send_json(HTTPStatus.OK, {"tasks": tasks})
                return

            if path.startswith("/api/tasks/"):
                task_id = unquote(path[len("/api/tasks/") :]).strip("/")
                if task_id and "/" not in task_id:
                    task = self.server.service.obtener_tarea(task_id)
                    self._send_json(
                        HTTPStatus.OK,
                        {"task": self.server.service.serializar_tarea(task)},
                    )
                    return

            self._send_json(HTTPStatus.NOT_FOUND, {"error": "Ruta no encontrada."})
        except Exception as exc:
            self._handle_error(exc)

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path

        try:
            if path == "/api/tasks":
                data = self._read_json_body()
                task = self.server.service.crear_tarea(
                    titulo=data.get("titulo"),
                    descripcion=data.get("descripcion", ""),
                    prioridad=data.get("prioridad", "media"),
                    estado=data.get("estado", "pendiente"),
                    fecha_limite=data.get("fecha_limite"),
                    etiquetas=data.get("etiquetas", []),
                    dependencias=data.get("dependencias", []),
                )
                self._send_json(
                    HTTPStatus.CREATED,
                    {"task": self.server.service.serializar_tarea(task)},
                )
                return

            if path.startswith("/api/tasks/") and path.endswith("/complete"):
                inner = path[len("/api/tasks/") : -len("/complete")].strip("/")
                if inner and "/" not in inner:
                    task_id = unquote(inner)
                    task = self.server.service.completar_tarea(task_id)
                    self._send_json(
                        HTTPStatus.OK,
                        {"task": self.server.service.serializar_tarea(task)},
                    )
                    return

            self._send_json(HTTPStatus.NOT_FOUND, {"error": "Ruta no encontrada."})
        except Exception as exc:
            self._handle_error(exc)

    def do_PUT(self) -> None:
        self._handle_update()

    def do_PATCH(self) -> None:
        self._handle_update()

    def _handle_update(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path

        try:
            if path.startswith("/api/tasks/"):
                task_id = unquote(path[len("/api/tasks/") :]).strip("/")
                if task_id and "/" not in task_id:
                    data = self._read_json_body()
                    task = self.server.service.actualizar_tarea(task_id, **data)
                    self._send_json(
                        HTTPStatus.OK,
                        {"task": self.server.service.serializar_tarea(task)},
                    )
                    return

            self._send_json(HTTPStatus.NOT_FOUND, {"error": "Ruta no encontrada."})
        except Exception as exc:
            self._handle_error(exc)

    def do_DELETE(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path

        try:
            if path.startswith("/api/tasks/"):
                task_id = unquote(path[len("/api/tasks/") :]).strip("/")
                if task_id and "/" not in task_id:
                    task = self.server.service.eliminar_tarea(task_id)
                    self._send_json(HTTPStatus.OK, {"deleted": task.to_dict()})
                    return

            self._send_json(HTTPStatus.NOT_FOUND, {"error": "Ruta no encontrada."})
        except Exception as exc:
            self._handle_error(exc)


def create_server(
    host: str = "127.0.0.1",
    port: int = 8000,
    data_file: str | Path = "tareas.json",
    quiet: bool = False,
) -> TodoHTTPServer:
    """Crea y configura una instancia del servidor web de Lista de Tareas."""
    repository = JsonTaskRepository(data_file)
    service = TaskService(repository)
    return TodoHTTPServer((host, port), service=service, quiet=quiet)


def run_server(
    host: str = "127.0.0.1",
    port: int = 8000,
    data_file: str | Path = "tareas.json",
) -> None:
    """Inicia el servidor HTTP en localhost hasta recibir interrupción."""
    server = create_server(host=host, port=port, data_file=data_file)
    actual_host, actual_port = server.server_address
    print(f"Servidor de Lista de Tareas activo en http://{actual_host}:{actual_port}")
    print(f"Archivo de persistencia JSON: {Path(data_file).resolve()}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nDeteniendo el servidor...")
    finally:
        server.server_close()
