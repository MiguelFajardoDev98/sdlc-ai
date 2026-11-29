"""Modelos de dominio, DTOs, validaciones de frontera y excepciones."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from enum import Enum
import re
from typing import Any, Mapping
import uuid

MAX_ID_LENGTH = 64
MAX_TITLE_LENGTH = 200
MAX_DESCRIPTION_LENGTH = 2000
MAX_TAGS_COUNT = 20
MAX_TAG_LENGTH = 40
DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class _UnsetSentinel(Enum):
    """Centinela tipado para distinguir campos omitidos en actualizaciones."""

    UNSET = "UNSET"

    def __repr__(self) -> str:
        """Retorna representación legible del centinela."""
        return "UNSET"


UNSET = _UnsetSentinel.UNSET


class TodoError(Exception):
    """Excepción base del dominio de la aplicación de tareas."""

    http_status: int = 500
    default_code: str = "INTERNAL_ERROR"

    def __init__(
        self,
        message: str,
        code: str | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        """Inicializa la excepción con mensaje, código y detalles opcionales."""
        super().__init__(message)
        self.message = message
        self.code = code or self.default_code
        self.details = details or {}

    def to_error_payload(self) -> dict[str, Any]:
        """Serializa la excepción al formato estándar de error JSON."""
        return {
            "error": {
                "code": self.code,
                "message": self.message,
                "details": self.details,
            }
        }


class ValidationError(TodoError):
    """Error de validación de datos de entrada o reglas de formato."""

    http_status = 422
    default_code = "VALIDATION_ERROR"


class TaskNotFoundError(TodoError):
    """Error lanzado cuando no existe una tarea con el identificador indicado."""

    http_status = 404
    default_code = "NOT_FOUND"


class DependencyError(TodoError):
    """Error de conflicto por dependencias incompletas, inexistentes o bloqueos."""

    http_status = 409
    default_code = "DEPENDENCY_ERROR"


class CircularDependencyError(DependencyError):
    """Error lanzado al detectar una dependencia circular directa o transitiva."""

    http_status = 409
    default_code = "CIRCULAR_DEPENDENCY"


class StorageError(TodoError):
    """Error de lectura o escritura en la capa de persistencia JSON."""

    http_status = 500
    default_code = "STORAGE_ERROR"


class Priority(str, Enum):
    """Niveles de prioridad permitidos para una tarea."""

    BAJA = "baja"
    MEDIA = "media"
    ALTA = "alta"


class TaskStatus(str, Enum):
    """Estados válidos del ciclo de vida de una tarea."""

    PENDIENTE = "pendiente"
    EN_PROGRESO = "en_progreso"
    COMPLETADA = "completada"


def format_utc_timestamp(moment: datetime) -> str:
    """Formatea un objeto datetime en timestamp ISO-8601 UTC."""
    if moment.tzinfo is None:
        utc_moment = moment.replace(tzinfo=timezone.utc)
    else:
        utc_moment = moment.astimezone(timezone.utc)
    return utc_moment.strftime("%Y-%m-%dT%H:%M:%SZ")


def generate_task_id() -> str:
    """Genera un identificador único corto de 12 caracteres hexadecimales."""
    return uuid.uuid4().hex[:12]


def validate_task_id(task_id: Any) -> str:
    """Valida y normaliza el identificador de una tarea."""
    if not isinstance(task_id, str):
        raise ValidationError("El identificador de la tarea debe ser una cadena de texto.")
    cleaned = task_id.strip()
    if not cleaned:
        raise ValidationError("El identificador de la tarea no puede estar vacío.")
    if len(cleaned) > MAX_ID_LENGTH:
        raise ValidationError(
            f"El identificador no puede superar los {MAX_ID_LENGTH} caracteres."
        )
    return cleaned


def validate_title(title: Any) -> str:
    """Valida y normaliza el título obligatorio de una tarea."""
    if not isinstance(title, str):
        raise ValidationError("El título debe ser una cadena de texto.")
    cleaned = title.strip()
    if not cleaned:
        raise ValidationError("El título de la tarea es obligatorio y no puede estar vacío.")
    if len(cleaned) > MAX_TITLE_LENGTH:
        raise ValidationError(
            f"El título no puede superar los {MAX_TITLE_LENGTH} caracteres."
        )
    return cleaned


def validate_description(description: Any) -> str:
    """Valida y normaliza la descripción opcional de una tarea."""
    if description is None:
        return ""
    if not isinstance(description, str):
        raise ValidationError("La descripción debe ser una cadena de texto.")
    cleaned = description.strip()
    if len(cleaned) > MAX_DESCRIPTION_LENGTH:
        raise ValidationError(
            f"La descripción no puede superar los {MAX_DESCRIPTION_LENGTH} caracteres."
        )
    return cleaned


def parse_priority(value: Any) -> Priority:
    """Convierte y valida un valor hacia el enum Priority."""
    if isinstance(value, Priority):
        return value
    if not isinstance(value, str):
        raise ValidationError("La prioridad debe ser una cadena válida (baja, media, alta).")
    normalized = value.strip().lower()
    try:
        return Priority(normalized)
    except ValueError as exc:
        raise ValidationError(
            f"Prioridad inválida: '{value}'. Valores permitidos: baja, media, alta."
        ) from exc


def parse_status(value: Any) -> TaskStatus:
    """Convierte y valida un valor hacia el enum TaskStatus."""
    if isinstance(value, TaskStatus):
        return value
    if not isinstance(value, str):
        raise ValidationError(
            "El estado debe ser una cadena válida (pendiente, en_progreso, completada)."
        )
    normalized = value.strip().lower()
    try:
        return TaskStatus(normalized)
    except ValueError as exc:
        raise ValidationError(
            f"Estado inválido: '{value}'. Valores permitidos: pendiente, en_progreso, completada."
        ) from exc


def validate_due_date(due_date: Any) -> str | None:
    """Valida una fecha límite en formato estricto YYYY-MM-DD."""
    if due_date is None:
        return None
    if not isinstance(due_date, str):
        raise ValidationError("La fecha límite debe tener formato YYYY-MM-DD.")
    cleaned = due_date.strip()
    if not cleaned:
        return None
    if not DATE_PATTERN.match(cleaned):
        raise ValidationError(
            f"Formato de fecha inválido: '{due_date}'. Use estrictamente YYYY-MM-DD."
        )
    try:
        date.fromisoformat(cleaned)
    except ValueError as exc:
        raise ValidationError(
            f"Fecha límite inexistente: '{due_date}'. Verifique año, mes y día."
        ) from exc
    return cleaned


def normalize_tags(tags: Any) -> list[str]:
    """Valida, limpia y deduplica la lista de etiquetas de una tarea."""
    if tags is None:
        return []
    if not isinstance(tags, (list, tuple)):
        raise ValidationError("Las etiquetas deben enviarse como una lista de textos.")
    result: list[str] = []
    seen: set[str] = set()
    for raw_tag in tags:
        if not isinstance(raw_tag, str):
            raise ValidationError("Cada etiqueta debe ser una cadena de texto.")
        cleaned = raw_tag.strip()
        if not cleaned:
            continue
        if len(cleaned) > MAX_TAG_LENGTH:
            raise ValidationError(
                f"La etiqueta '{cleaned}' supera el máximo de {MAX_TAG_LENGTH} caracteres."
            )
        key = cleaned.casefold()
        if key not in seen:
            seen.add(key)
            result.append(cleaned)
    if len(result) > MAX_TAGS_COUNT:
        raise ValidationError(
            f"Una tarea no puede tener más de {MAX_TAGS_COUNT} etiquetas."
        )
    return result


def normalize_depends_on(depends_on: Any) -> list[str]:
    """Valida y deduplica la lista de identificadores de tareas previas."""
    if depends_on is None:
        return []
    if not isinstance(depends_on, (list, tuple)):
        raise ValidationError("Las dependencias deben enviarse como una lista de IDs.")
    result: list[str] = []
    seen: set[str] = set()
    for raw_id in depends_on:
        dep_id = validate_task_id(raw_id)
        if dep_id not in seen:
            seen.add(dep_id)
            result.append(dep_id)
    return result


@dataclass(slots=True)
class Task:  # pylint: disable=too-many-instance-attributes
    """Entidad de dominio que representa una tarea persistida."""

    id: str
    title: str
    description: str = ""
    priority: Priority = Priority.MEDIA
    status: TaskStatus = TaskStatus.PENDIENTE
    due_date: str | None = None
    tags: list[str] = field(default_factory=list)
    depends_on: list[str] = field(default_factory=list)
    created_at: str = ""
    updated_at: str = ""
    completed_at: str | None = None

    def to_dict(self) -> dict[str, Any]:
        """Convierte la tarea en un diccionario serializable a JSON."""
        return {
            "id": self.id,
            "title": self.title,
            "description": self.description,
            "priority": self.priority.value,
            "status": self.status.value,
            "due_date": self.due_date,
            "tags": list(self.tags),
            "depends_on": list(self.depends_on),
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "completed_at": self.completed_at,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> Task:
        """Reconstruye una instancia validada de Task desde un diccionario."""
        if not isinstance(data, Mapping):
            raise ValidationError("El registro de tarea debe ser un objeto JSON válido.")
        if "id" not in data or "title" not in data:
            raise ValidationError("Todo registro de tarea requiere los campos 'id' y 'title'.")
        status = parse_status(data.get("status", TaskStatus.PENDIENTE))
        completed_at = data.get("completed_at")
        if completed_at is not None and not isinstance(completed_at, str):
            raise ValidationError("El campo 'completed_at' debe ser texto ISO-8601 o nulo.")
        if status != TaskStatus.COMPLETADA:
            completed_at = None
        return cls(
            id=validate_task_id(data["id"]),
            title=validate_title(data["title"]),
            description=validate_description(data.get("description", "")),
            priority=parse_priority(data.get("priority", Priority.MEDIA)),
            status=status,
            due_date=validate_due_date(data.get("due_date")),
            tags=normalize_tags(data.get("tags")),
            depends_on=normalize_depends_on(data.get("depends_on")),
            created_at=str(data.get("created_at") or ""),
            updated_at=str(data.get("updated_at") or ""),
            completed_at=completed_at,
        )


@dataclass(frozen=True, slots=True)
class TaskCreate:  # pylint: disable=too-many-instance-attributes
    """DTO de entrada para la creación de nuevas tareas."""

    title: str
    description: str = ""
    priority: Priority | str = Priority.MEDIA
    status: TaskStatus | str = TaskStatus.PENDIENTE
    due_date: str | None = None
    tags: list[str] = field(default_factory=list)
    depends_on: list[str] = field(default_factory=list)
    task_id: str | None = None


@dataclass(frozen=True, slots=True)
class TaskUpdate:
    """DTO de entrada para actualización parcial de tareas existentes."""

    title: str | _UnsetSentinel = UNSET
    description: str | _UnsetSentinel = UNSET
    priority: Priority | str | _UnsetSentinel = UNSET
    status: TaskStatus | str | _UnsetSentinel = UNSET
    due_date: str | None | _UnsetSentinel = UNSET
    tags: list[str] | _UnsetSentinel = UNSET
    depends_on: list[str] | _UnsetSentinel = UNSET


@dataclass(frozen=True, slots=True)
class SummaryStats:
    """Resumen estadístico agregado de las tareas almacenadas."""

    total: int
    by_status: dict[str, int]
    by_priority: dict[str, int]
    overdue: int
    blocked: int
    completion_rate: float

    def to_dict(self) -> dict[str, Any]:
        """Convierte las estadísticas en un diccionario serializable a JSON."""
        return {
            "total": self.total,
            "by_status": dict(self.by_status),
            "by_priority": dict(self.by_priority),
            "overdue": self.overdue,
            "blocked": self.blocked,
            "completion_rate": self.completion_rate,
        }
