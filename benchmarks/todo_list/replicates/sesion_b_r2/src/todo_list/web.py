"""Servidor HTTP local y API REST JSON usando exclusivamente librería estándar."""

from __future__ import annotations

from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import logging
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, unquote, urlparse

from todo_list.models import (
    UNSET,
    Priority,
    TaskCreate,
    TaskStatus,
    TaskUpdate,
    TodoError,
    ValidationError,
)
from todo_list.repository import JsonTaskRepository
from todo_list.service import TaskService

LOGGER = logging.getLogger(__name__)
MAX_BODY_BYTES = 1_048_576
DEFAULT_STATIC_DIR = Path(__file__).resolve().parent / "static"

CONTENT_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "application/javascript; charset=utf-8",
    ".json": "application/json; charset=utf-8",
}


class BadRequestError(TodoError):
    """Error lanzado ante peticiones HTTP malformadas o JSON inválido."""

    http_status = 400
    default_code = "BAD_REQUEST"


def _ensure_json_object(payload: Any) -> dict[str, Any]:
    """Valida que el cuerpo JSON deserializado sea un diccionario."""
    if not isinstance(payload, dict):
        raise BadRequestError("El cuerpo de la petición debe ser un objeto JSON.")
    return payload


def _build_task_create(data: dict[str, Any]) -> TaskCreate:
    """Construye un DTO TaskCreate a partir de un objeto JSON."""
    if "title" not in data:
        raise ValidationError("El campo 'title' es obligatorio para crear una tarea.")
    return TaskCreate(
        title=data["title"],
        description=data.get("description", ""),
        priority=data.get("priority", Priority.MEDIA),
        status=data.get("status", TaskStatus.PENDIENTE),
        due_date=data.get("due_date"),
        tags=data.get("tags", []),
        depends_on=data.get("depends_on", []),
        task_id=data.get("id"),
    )


def _build_task_update(data: dict[str, Any]) -> TaskUpdate:
    """Construye un DTO TaskUpdate conservando campos omitidos como UNSET."""
    allowed_fields = {
        "title",
        "description",
        "priority",
        "status",
        "due_date",
        "tags",
        "depends_on",
    }
    unknown = set(data.keys()) - allowed_fields
    if unknown:
        unknown_list = ", ".join(sorted(unknown))
        raise ValidationError(
            f"Campos no reconocidos en la actualización: {unknown_list}."
        )
    return TaskUpdate(
        title=data["title"] if "title" in data else UNSET,
        description=data["description"] if "description" in data else UNSET,
        priority=data["priority"] if "priority" in data else UNSET,
        status=data["status"] if "status" in data else UNSET,
        due_date=data["due_date"] if "due_date" in data else UNSET,
        tags=data["tags"] if "tags" in data else UNSET,
        depends_on=data["depends_on"] if "depends_on" in data else UNSET,
    )


class TodoWebServer(ThreadingHTTPServer):
    """Servidor HTTP multihilo que mantiene referencias al servicio y estáticos."""

    daemon_threads = True
    allow_reuse_address = True

    def __init__(
        self,
        server_address: tuple[str, int],
        service: TaskService,
        static_dir: Path | None = None,
    ) -> None:
        """Inicializa el servidor HTTP enlazado a TaskService."""
        self.service = service
        self.static_dir = (static_dir or DEFAULT_STATIC_DIR).resolve()
        super().__init__(server_address, TodoRequestHandler)


class TodoRequestHandler(BaseHTTPRequestHandler):
    """Manejador de peticiones HTTP para la interfaz web y la API REST."""

    server: TodoWebServer

    def log_message(self, format: str, *args: Any) -> None:  # pylint: disable=redefined-builtin
        """Registra peticiones mediante logging estándar evitando ruido en consola."""
        LOGGER.debug("%s - %s", self.address_string(), format % args)

    def do_GET(self) -> None:  # pylint: disable=invalid-name
        """Atiende peticiones GET de UI, estáticos y recursos de la API."""
        parsed = urlparse(self.path)
        path = parsed.path
        query_params = parse_qs(parsed.query, keep_blank_values=True)

        if path == "/":
            self._serve_static_file("index.html")
            return
        if path.startswith("/static/"):
            rel_path = unquote(path[len("/static/"):])
            self._serve_static_file(rel_path)
            return
        if path == "/api/health":
            self._send_json(HTTPStatus.OK, {"status": "ok"})
            return
        if path == "/api/summary":
            self._handle_get_summary(query_params)
            return
        if path == "/api/tasks":
            self._handle_list_tasks(query_params)
            return
        if path.startswith("/api/tasks/"):
            task_id = self._extract_task_id(path, suffix="")
            if task_id is not None:
                self._handle_get_task(task_id)
                return
        self._send_not_found_route(path)

    def do_POST(self) -> None:  # pylint: disable=invalid-name
        """Atiende peticiones POST de creación y completado de tareas."""
        path = urlparse(self.path).path
        if path == "/api/tasks":
            self._handle_create_task()
            return
        if path.startswith("/api/tasks/") and path.endswith("/complete"):
            task_id = self._extract_task_id(path, suffix="/complete")
            if task_id is not None:
                self._handle_complete_task(task_id)
                return
        self._send_not_found_route(path)

    def do_PUT(self) -> None:  # pylint: disable=invalid-name
        """Atiende actualizaciones mediante método HTTP PUT."""
        self._handle_put_or_patch()

    def do_PATCH(self) -> None:  # pylint: disable=invalid-name
        """Atiende actualizaciones parciales mediante método HTTP PATCH."""
        self._handle_put_or_patch()

    def do_DELETE(self) -> None:  # pylint: disable=invalid-name
        """Atiende la eliminación de tareas por identificador."""
        path = urlparse(self.path).path
        if path.startswith("/api/tasks/"):
            task_id = self._extract_task_id(path, suffix="")
            if task_id is not None:
                self._handle_delete_task(task_id)
                return
        self._send_not_found_route(path)

    def _handle_put_or_patch(self) -> None:
        """Procesa peticiones PUT/PATCH sobre /api/tasks/{id}."""
        path = urlparse(self.path).path
        if path.startswith("/api/tasks/"):
            task_id = self._extract_task_id(path, suffix="")
            if task_id is not None:
                self._handle_update_task(task_id)
                return
        self._send_not_found_route(path)

    def _handle_list_tasks(self, query_params: dict[str, list[str]]) -> None:
        """Ejecuta listado filtrado de tareas."""
        try:
            status = self._first_param(query_params, "status")
            priority = self._first_param(query_params, "priority")
            tag = self._first_param(query_params, "tag")
            query = self._first_param(query_params, "query")
            if query is None:
                query = self._first_param(query_params, "q")
            tasks = self.server.service.list_tasks(
                status=status,
                priority=priority,
                query=query,
                tag=tag,
            )
            self._send_json(
                HTTPStatus.OK,
                {"tasks": [item.to_dict() for item in tasks], "count": len(tasks)},
            )
        except TodoError as exc:
            self._send_todo_error(exc)

    def _handle_get_task(self, task_id: str) -> None:
        """Obtiene el detalle de una tarea por ID."""
        try:
            task = self.server.service.get_task(task_id)
            self._send_json(HTTPStatus.OK, {"task": task.to_dict()})
        except TodoError as exc:
            self._send_todo_error(exc)

    def _handle_create_task(self) -> None:
        """Crea una tarea desde JSON recibido en el cuerpo HTTP."""
        try:
            body = self._read_json_body(required=True)
            payload = _build_task_create(body)
            task = self.server.service.create_task(payload)
            self._send_json(HTTPStatus.CREATED, {"task": task.to_dict()})
        except TodoError as exc:
            self._send_todo_error(exc)

    def _handle_update_task(self, task_id: str) -> None:
        """Actualiza una tarea existente desde JSON recibido."""
        try:
            body = self._read_json_body(required=True)
            payload = _build_task_update(body)
            task = self.server.service.update_task(task_id, payload)
            self._send_json(HTTPStatus.OK, {"task": task.to_dict()})
        except TodoError as exc:
            self._send_todo_error(exc)

    def _handle_complete_task(self, task_id: str) -> None:
        """Marca como completada la tarea indicada si sus dependencias lo permiten."""
        try:
            self._read_json_body(required=False)
            task = self.server.service.complete_task(task_id)
            self._send_json(HTTPStatus.OK, {"task": task.to_dict()})
        except TodoError as exc:
            self._send_todo_error(exc)

    def _handle_delete_task(self, task_id: str) -> None:
        """Elimina una tarea existente por su ID."""
        try:
            self.server.service.delete_task(task_id)
            self._send_json(HTTPStatus.OK, {"deleted_id": task_id})
        except TodoError as exc:
            self._send_todo_error(exc)

    def _handle_get_summary(self, query_params: dict[str, list[str]]) -> None:
        """Retorna el resumen estadístico de tareas."""
        try:
            ref_date = self._first_param(query_params, "reference_date")
            summary = self.server.service.get_summary(reference_date=ref_date)
            self._send_json(HTTPStatus.OK, {"summary": summary.to_dict()})
        except TodoError as exc:
            self._send_todo_error(exc)

    def _read_json_body(self, *, required: bool) -> dict[str, Any]:
        """Lee y valida el cuerpo JSON de la petición."""
        raw_length = self.headers.get("Content-Length")
        if raw_length is None:
            if not required:
                return {}
            raise BadRequestError("Falta la cabecera Content-Length o el cuerpo JSON.")
        try:
            content_length = int(raw_length)
        except ValueError as exc:
            raise BadRequestError("La cabecera Content-Length no es válida.") from exc
        if content_length < 0:
            raise BadRequestError("Content-Length no puede ser negativo.")
        if content_length > MAX_BODY_BYTES:
            raise BadRequestError(
                f"El cuerpo de la petición excede el límite de {MAX_BODY_BYTES} bytes."
            )
        if content_length == 0:
            if not required:
                return {}
            raise BadRequestError("El cuerpo JSON no puede estar vacío.")
        raw_bytes = self.rfile.read(content_length)
        try:
            decoded = raw_bytes.decode("utf-8")
            parsed = json.loads(decoded)
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise BadRequestError("El cuerpo enviado no es un JSON UTF-8 válido.") from exc
        return _ensure_json_object(parsed)

    def _serve_static_file(self, relative_path: str) -> None:
        """Sirve un archivo estático de forma segura previniendo path traversal."""
        if not relative_path or "\\" in relative_path:
            self._send_json(
                HTTPStatus.FORBIDDEN,
                {
                    "error": {
                        "code": "FORBIDDEN",
                        "message": "Acceso denegado al recurso solicitado.",
                        "details": {},
                    }
                },
            )
            return
        static_root = self.server.static_dir
        candidate = (static_root / relative_path).resolve()
        if candidate != static_root and static_root not in candidate.parents:
            self._send_json(
                HTTPStatus.FORBIDDEN,
                {
                    "error": {
                        "code": "FORBIDDEN",
                        "message": "Acceso denegado: ruta fuera del directorio permitido.",
                        "details": {},
                    }
                },
            )
            return
        if not candidate.is_file():
            self._send_json(
                HTTPStatus.NOT_FOUND,
                {
                    "error": {
                        "code": "NOT_FOUND",
                        "message": f"Archivo estático no encontrado: '{relative_path}'.",
                        "details": {},
                    }
                },
            )
            return
        content_type = CONTENT_TYPES.get(candidate.suffix, "application/octet-stream")
        data = candidate.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def _send_json(self, status_code: int, payload: dict[str, Any]) -> None:
        """Envía una respuesta JSON UTF-8 con cabeceras estándar."""
        encoded = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status_code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(encoded)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(encoded)

    def _send_todo_error(self, exc: TodoError) -> None:
        """Serializa y envía una excepción de dominio con su código HTTP."""
        self._send_json(exc.http_status, exc.to_error_payload())

    def _send_not_found_route(self, path: str) -> None:
        """Responde 404 para rutas inexistentes."""
        self._send_json(
            HTTPStatus.NOT_FOUND,
            {
                "error": {
                    "code": "NOT_FOUND",
                    "message": f"Ruta no encontrada: '{path}'.",
                    "details": {"path": path},
                }
            },
        )

    @staticmethod
    def _extract_task_id(path: str, *, suffix: str) -> str | None:
        """Extrae el identificador de tarea desde rutas /api/tasks/{id}{suffix}."""
        prefix = "/api/tasks/"
        if not path.startswith(prefix):
            return None
        remainder = path[len(prefix):]
        if suffix:
            if not remainder.endswith(suffix):
                return None
            remainder = remainder[: -len(suffix)]
        if not remainder or "/" in remainder:
            return None
        return unquote(remainder)

    @staticmethod
    def _first_param(query_params: dict[str, list[str]], key: str) -> str | None:
        """Obtiene el primer valor de un parámetro query si fue enviado."""
        values = query_params.get(key)
        if not values:
            return None
        return values[0]


def create_app_server(
    data_file: Path | str,
    host: str = "127.0.0.1",
    port: int = 8000,
) -> TodoWebServer:
    """Construye el servidor completo conectando repositorio JSON y servicio."""
    repository = JsonTaskRepository(data_file)
    service = TaskService(repository)
    return TodoWebServer((host, port), service=service)
