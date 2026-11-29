"""Servidor HTTP REST y de archivos estáticos usando librería estándar."""

from __future__ import annotations

from datetime import date
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import logging
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

from todo_list.exceptions import TodoAppError, ValidationError
from todo_list.models import UNSET, TaskCreate, TaskFilter, TaskUpdate, validate_due_date
from todo_list.repository import JsonTaskRepository
from todo_list.service import TaskService

LOGGER = logging.getLogger(__name__)
MAX_BODY_BYTES = 1_048_576
WEB_DIR = Path(__file__).resolve().parent / "web"
STATIC_FILES: dict[str, str] = {
    "styles.css": "text/css; charset=utf-8",
    "app.js": "application/javascript; charset=utf-8",
}


class TodoHTTPServer(ThreadingHTTPServer):
    """Servidor HTTP multihilo con referencia inyectada a TaskService."""

    daemon_threads = True
    allow_reuse_address = True

    def __init__(
        self,
        server_address: tuple[str, int],
        request_handler_class: type[BaseHTTPRequestHandler],
        service: TaskService,
    ) -> None:
        """Inicializa el servidor HTTP asociando la instancia de TaskService."""
        self.service = service
        super().__init__(server_address, request_handler_class)


class TodoRequestHandler(BaseHTTPRequestHandler):
    """Manejador de peticiones HTTP REST y recursos estáticos del panel web."""

    server: TodoHTTPServer

    def log_message(self, format: str, *args: Any) -> None:  # pylint: disable=redefined-builtin
        """Redirige los logs del servidor HTTP al módulo estándar logging."""
        LOGGER.debug(format, *args)

    def _send_json(self, status_code: int, payload: dict[str, Any]) -> None:
        """Envía una respuesta JSON UTF-8 con cabeceras de seguridad básicas."""
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status_code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        if self.close_connection:
            self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(body)

    def _send_error_json(
        self,
        status_code: int,
        code: str,
        message: str,
        details: dict[str, Any] | None = None,
    ) -> None:
        """Envía una respuesta de error estructurada en formato JSON."""
        self._send_json(
            status_code,
            {
                "error": {
                    "code": code,
                    "message": message,
                    "details": details if details is not None else {},
                }
            },
        )

    def _send_static_file(self, filename: str, content_type: str) -> None:
        """Sirve un archivo estático permitido desde el directorio web."""
        file_path = WEB_DIR / filename
        if not file_path.is_file():
            self._send_error_json(
                HTTPStatus.NOT_FOUND,
                "NOT_FOUND",
                f"Recurso estático no encontrado: {filename}",
            )
            return
        content = file_path.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def _read_json_body(self, *, allow_empty: bool = False) -> dict[str, Any]:
        """Lee y valida el cuerpo JSON respetando tamaño máximo y Content-Type."""
        raw_length = self.headers.get("Content-Length")
        if raw_length is None:
            if allow_empty:
                return {}
            raise ValidationError("Se requiere cabecera Content-Length con cuerpo JSON.")
        try:
            content_length = int(raw_length)
        except ValueError as exc:
            raise ValidationError("La cabecera Content-Length no es válida.") from exc
        if content_length < 0:
            raise ValidationError("La cabecera Content-Length no puede ser negativa.")
        if content_length > MAX_BODY_BYTES:
            self.close_connection = True
            raise TodoAppError(
                "El tamaño de la petición supera el límite permitido de 1 MiB.",
                code="PAYLOAD_TOO_LARGE",
                http_status=HTTPStatus.REQUEST_ENTITY_TOO_LARGE,
            )
        if content_length == 0:
            if allow_empty:
                return {}
            raise ValidationError("El cuerpo de la petición JSON no puede estar vacío.")

        content_type = self.headers.get("Content-Type", "")
        if "application/json" not in content_type.lower():
            raise TodoAppError(
                "El tipo de contenido debe ser application/json.",
                code="UNSUPPORTED_MEDIA_TYPE",
                http_status=HTTPStatus.UNSUPPORTED_MEDIA_TYPE,
            )

        raw_bytes = self.rfile.read(content_length)
        try:
            parsed = json.loads(raw_bytes.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ValidationError(f"JSON inválido en la petición: {exc}") from exc
        if not isinstance(parsed, dict):
            raise ValidationError("El cuerpo JSON debe ser un objeto.")
        return parsed

    @staticmethod
    def _parse_bool_param(query: dict[str, list[str]], key: str) -> bool:
        """Interpreta un parámetro booleano en query string."""
        raw_values = query.get(key)
        if not raw_values:
            return False
        raw = raw_values[0].strip().lower()
        if raw in ("true", "1", "si", "sí"):
            return True
        if raw in ("false", "0", "no", ""):
            return False
        raise ValidationError(
            f"Valor booleano inválido para el parámetro '{key}': {raw_values[0]}."
        )

    @staticmethod
    def _parse_reference_date(query: dict[str, list[str]]) -> date | None:
        """Valida parámetro opcional reference_date=YYYY-MM-DD."""
        raw_values = query.get("reference_date")
        if not raw_values or not raw_values[0].strip():
            return None
        normalized = validate_due_date(raw_values[0])
        return date.fromisoformat(normalized) if normalized is not None else None

    def _handle_exception(self, exc: Exception) -> None:
        """Mapea excepciones de dominio o inesperadas a respuestas JSON."""
        if isinstance(exc, TodoAppError):
            self._send_json(exc.http_status, exc.to_dict())
            return
        LOGGER.exception("Error inesperado procesando petición HTTP")
        self._send_error_json(
            HTTPStatus.INTERNAL_SERVER_ERROR,
            "INTERNAL_ERROR",
            "Error interno del servidor.",
        )

    def _handle_list_tasks(self, query: dict[str, list[str]]) -> None:
        """Procesa GET /api/tasks con filtros y resumen estadístico."""
        ref_date = self._parse_reference_date(query)
        filters = TaskFilter(
            status=query.get("status", [None])[0] or None,
            priority=query.get("priority", [None])[0] or None,
            tag=query.get("tag", [None])[0] or None,
            search=query.get("search", [None])[0] or None,
            overdue_only=self._parse_bool_param(query, "overdue"),
            reference_date=ref_date,
        )
        all_tasks = self.server.service.list_tasks()
        index = {task.id: task for task in all_tasks}
        filtered = self.server.service.list_tasks(filters)
        summary = self.server.service.get_summary(reference_date=ref_date)
        self._send_json(
            HTTPStatus.OK,
            {
                "tasks": [
                    self.server.service.serialize_task(
                        task, tasks_by_id=index, reference_date=ref_date
                    )
                    for task in filtered
                ],
                "summary": summary.to_dict(),
            },
        )

    def _dispatch_get(self, path: str, query: dict[str, list[str]]) -> None:
        """Enruta solicitudes GET hacia recursos estáticos o endpoints de API."""
        if path == "/":
            self._send_static_file("index.html", "text/html; charset=utf-8")
        elif path.startswith("/static/"):
            asset = path[len("/static/") :]
            content_type = STATIC_FILES.get(asset)
            if content_type is None:
                self._send_error_json(
                    HTTPStatus.NOT_FOUND, "NOT_FOUND", "Recurso no encontrado."
                )
            else:
                self._send_static_file(asset, content_type)
        elif path == "/api/health":
            self._send_json(HTTPStatus.OK, {"status": "ok"})
        elif path == "/api/summary":
            ref_date = self._parse_reference_date(query)
            summary = self.server.service.get_summary(reference_date=ref_date)
            self._send_json(HTTPStatus.OK, summary.to_dict())
        elif path == "/api/tasks":
            self._handle_list_tasks(query)
        elif path.startswith("/api/tasks/") and path.count("/") == 3:
            task_id = path.split("/")[3]
            task = self.server.service.get_task(task_id)
            self._send_json(HTTPStatus.OK, self.server.service.serialize_task(task))
        else:
            self._send_error_json(
                HTTPStatus.NOT_FOUND, "NOT_FOUND", "Ruta no encontrada."
            )

    def do_GET(self) -> None:  # pylint: disable=invalid-name
        """Atiende rutas GET de vistas estáticas y consulta de API."""
        parsed = urlparse(self.path)
        try:
            self._dispatch_get(parsed.path, parse_qs(parsed.query))
        except Exception as exc:  # pylint: disable=broad-exception-caught
            self._handle_exception(exc)

    def do_POST(self) -> None:  # pylint: disable=invalid-name
        """Atiende creación de tareas y acción de completado."""
        path = urlparse(self.path).path
        try:
            if path == "/api/tasks":
                payload = self._read_json_body()
                if "title" not in payload:
                    raise ValidationError(
                        "El campo 'title' es obligatorio.",
                        details={"field": "title"},
                    )
                task = self.server.service.create_task(
                    TaskCreate(
                        title=payload["title"],
                        description=payload.get("description", ""),
                        priority=payload.get("priority", "media"),
                        status=payload.get("status", "pendiente"),
                        due_date=payload.get("due_date"),
                        tags=payload.get("tags"),
                        depends_on=payload.get("depends_on"),
                    )
                )
                self._send_json(
                    HTTPStatus.CREATED, self.server.service.serialize_task(task)
                )
                return
            if path.startswith("/api/tasks/") and path.endswith("/complete"):
                parts = path.strip("/").split("/")
                if len(parts) == 4 and parts[0] == "api" and parts[1] == "tasks":
                    self._read_json_body(allow_empty=True)
                    task = self.server.service.complete_task(parts[2])
                    self._send_json(
                        HTTPStatus.OK, self.server.service.serialize_task(task)
                    )
                    return
            self._send_error_json(
                HTTPStatus.NOT_FOUND, "NOT_FOUND", "Ruta no encontrada."
            )
        except Exception as exc:  # pylint: disable=broad-exception-caught
            self._handle_exception(exc)

    def _handle_update_request(self) -> None:
        """Procesa actualización parcial o total vía PUT/PATCH /api/tasks/{id}."""
        path = urlparse(self.path).path
        try:
            if not path.startswith("/api/tasks/") or path.count("/") != 3:
                self._send_error_json(
                    HTTPStatus.NOT_FOUND, "NOT_FOUND", "Ruta no encontrada."
                )
                return
            task_id = path.split("/")[3]
            payload = self._read_json_body()
            due_date = payload["due_date"] if "due_date" in payload else UNSET
            task = self.server.service.update_task(
                task_id,
                TaskUpdate(
                    title=payload.get("title"),
                    description=payload.get("description"),
                    priority=payload.get("priority"),
                    status=payload.get("status"),
                    due_date=due_date,
                    tags=payload.get("tags"),
                    depends_on=payload.get("depends_on"),
                ),
            )
            self._send_json(HTTPStatus.OK, self.server.service.serialize_task(task))
        except Exception as exc:  # pylint: disable=broad-exception-caught
            self._handle_exception(exc)

    def do_PUT(self) -> None:  # pylint: disable=invalid-name
        """Atiende peticiones PUT para actualizar tareas."""
        self._handle_update_request()

    def do_PATCH(self) -> None:  # pylint: disable=invalid-name
        """Atiende peticiones PATCH para actualizar tareas."""
        self._handle_update_request()

    def do_DELETE(self) -> None:  # pylint: disable=invalid-name
        """Atiende peticiones DELETE /api/tasks/{id} con soporte opcional ?force=true."""
        parsed = urlparse(self.path)
        path = parsed.path
        query = parse_qs(parsed.query)
        try:
            if not path.startswith("/api/tasks/") or path.count("/") != 3:
                self._send_error_json(
                    HTTPStatus.NOT_FOUND, "NOT_FOUND", "Ruta no encontrada."
                )
                return
            task_id = path.split("/")[3]
            force = self._parse_bool_param(query, "force")
            self.server.service.delete_task(task_id, force=force)
            self._send_json(HTTPStatus.OK, {"deleted": True, "id": task_id})
        except Exception as exc:  # pylint: disable=broad-exception-caught
            self._handle_exception(exc)


def create_server(
    host: str = "127.0.0.1",
    port: int = 8000,
    data_file: Path | str = "tasks.json",
) -> TodoHTTPServer:
    """Construye y retorna una instancia configurada de TodoHTTPServer."""
    repository = JsonTaskRepository(data_file)
    service = TaskService(repository)
    return TodoHTTPServer((host, port), TodoRequestHandler, service)


def run_server(
    host: str = "127.0.0.1",
    port: int = 8000,
    data_file: Path | str = "tasks.json",
) -> None:
    """Inicia el servidor HTTP hasta recibir interrupción de teclado."""
    server = create_server(host=host, port=port, data_file=data_file)
    actual_host, actual_port = server.server_address[:2]
    print(f"Servidor To-Do List ejecutándose en http://{actual_host}:{actual_port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
