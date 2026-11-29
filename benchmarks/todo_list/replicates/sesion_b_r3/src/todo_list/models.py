"""Modelos de dominio, DTOs y validadores de frontera para tareas."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from enum import Enum
import re
from typing import Any

from todo_list.exceptions import ValidationError


class UnsetType(Enum):
    """Tipo centinela para distinguir parámetros omitidos de None explícito."""

    UNSET = "UNSET"

    def __repr__(self) -> str:
        """Representación legible del centinela."""
        return "UNSET"


UNSET = UnsetType.UNSET

VALID_PRIORITIES: tuple[str, ...] = ("baja", "media", "alta")
VALID_STATUSES: tuple[str, ...] = ("pendiente", "en_progreso", "completada")

MAX_TITLE_LENGTH = 200
MAX_DESCRIPTION_LENGTH = 2000
MAX_TAG_LENGTH = 50
MAX_TAGS_COUNT = 20
_DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def utc_now_iso() -> str:
    """Retorna el timestamp actual en UTC con formato ISO 8601 terminado en Z."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def validate_title(value: Any) -> str:
    """Valida y normaliza el título de una tarea según la regla BR-01."""
    if not isinstance(value, str):
        raise ValidationError(
            "El título debe ser una cadena de texto.",
            details={"field": "title"},
        )
    cleaned = value.strip()
    if not cleaned:
        raise ValidationError(
            "El título no puede estar vacío.",
            details={"field": "title"},
        )
    if len(cleaned) > MAX_TITLE_LENGTH:
        raise ValidationError(
            f"El título no puede superar los {MAX_TITLE_LENGTH} caracteres.",
            details={"field": "title", "max_length": MAX_TITLE_LENGTH},
        )
    return cleaned


def validate_description(value: Any) -> str:
    """Valida y normaliza la descripción de una tarea según la regla BR-02."""
    if value is None:
        return ""
    if not isinstance(value, str):
        raise ValidationError(
            "La descripción debe ser una cadena de texto.",
            details={"field": "description"},
        )
    cleaned = value.strip()
    if len(cleaned) > MAX_DESCRIPTION_LENGTH:
        raise ValidationError(
            f"La descripción no puede superar los {MAX_DESCRIPTION_LENGTH} caracteres.",
            details={"field": "description", "max_length": MAX_DESCRIPTION_LENGTH},
        )
    return cleaned


def validate_priority(value: Any) -> str:
    """Valida la prioridad contra el dominio cerrado BR-03."""
    if not isinstance(value, str) or value not in VALID_PRIORITIES:
        raise ValidationError(
            f"Prioridad inválida. Valores permitidos: {', '.join(VALID_PRIORITIES)}.",
            details={"field": "priority", "allowed": list(VALID_PRIORITIES)},
        )
    return value


def validate_status(value: Any) -> str:
    """Valida el estado contra el dominio cerrado BR-03."""
    if not isinstance(value, str) or value not in VALID_STATUSES:
        raise ValidationError(
            f"Estado inválido. Valores permitidos: {', '.join(VALID_STATUSES)}.",
            details={"field": "status", "allowed": list(VALID_STATUSES)},
        )
    return value


def validate_due_date(value: Any) -> str | None:
    """Valida y normaliza una fecha límite en formato estricto YYYY-MM-DD (BR-04)."""
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValidationError(
            "La fecha límite debe ser una cadena en formato YYYY-MM-DD.",
            details={"field": "due_date"},
        )
    cleaned = value.strip()
    if cleaned == "":
        return None
    if not _DATE_PATTERN.match(cleaned):
        raise ValidationError(
            "La fecha límite debe cumplir el formato exacto YYYY-MM-DD.",
            details={"field": "due_date", "value": cleaned},
        )
    try:
        date.fromisoformat(cleaned)
    except ValueError as exc:
        raise ValidationError(
            f"La fecha límite '{cleaned}' no es una fecha calendario válida.",
            details={"field": "due_date", "value": cleaned},
        ) from exc
    return cleaned


def validate_tags(value: Any) -> list[str]:
    """Valida y deduplica etiquetas case-insensitive preservando orden (BR-05)."""
    if value is None:
        return []
    if not isinstance(value, list):
        raise ValidationError(
            "Las etiquetas deben enviarse como una lista de textos.",
            details={"field": "tags"},
        )
    normalized: list[str] = []
    seen: set[str] = set()
    for item in value:
        if not isinstance(item, str):
            raise ValidationError(
                "Cada etiqueta debe ser una cadena de texto.",
                details={"field": "tags"},
            )
        cleaned = item.strip()
        if not cleaned:
            raise ValidationError(
                "Las etiquetas no pueden contener valores vacíos.",
                details={"field": "tags"},
            )
        if len(cleaned) > MAX_TAG_LENGTH:
            raise ValidationError(
                f"Cada etiqueta puede tener como máximo {MAX_TAG_LENGTH} caracteres.",
                details={"field": "tags", "max_length": MAX_TAG_LENGTH},
            )
        lowered = cleaned.lower()
        if lowered not in seen:
            seen.add(lowered)
            normalized.append(cleaned)
    if len(normalized) > MAX_TAGS_COUNT:
        raise ValidationError(
            f"No se permiten más de {MAX_TAGS_COUNT} etiquetas únicas por tarea.",
            details={"field": "tags", "max_items": MAX_TAGS_COUNT},
        )
    return normalized


def validate_depends_on_shape(value: Any) -> list[str]:
    """Valida tipo y formato de los IDs en depends_on y los deduplica."""
    if value is None:
        return []
    if not isinstance(value, list):
        raise ValidationError(
            "Las dependencias deben enviarse como una lista de identificadores.",
            details={"field": "depends_on"},
        )
    result: list[str] = []
    seen: set[str] = set()
    for item in value:
        if not isinstance(item, str) or not item.strip():
            raise ValidationError(
                "Cada identificador de dependencia debe ser un texto no vacío.",
                details={"field": "depends_on"},
            )
        cleaned = item.strip()
        if cleaned not in seen:
            seen.add(cleaned)
            result.append(cleaned)
    return result


def is_task_overdue(task: Task, reference_date: date | None = None) -> bool:
    """Determina si una tarea está vencida respecto a la fecha de referencia."""
    if task.due_date is None or task.status == "completada":
        return False
    today = reference_date if reference_date is not None else date.today()
    return date.fromisoformat(task.due_date) < today


@dataclass(slots=True)
class Task:  # pylint: disable=too-many-instance-attributes
    """Entidad principal de tarea del dominio."""

    id: str
    title: str
    description: str
    priority: str
    status: str
    due_date: str | None
    tags: list[str] = field(default_factory=list)
    depends_on: list[str] = field(default_factory=list)
    created_at: str = field(default_factory=utc_now_iso)
    updated_at: str = field(default_factory=utc_now_iso)
    completed_at: str | None = None

    def to_dict(self) -> dict[str, Any]:
        """Convierte la tarea en un diccionario serializable a JSON."""
        return {
            "id": self.id,
            "title": self.title,
            "description": self.description,
            "priority": self.priority,
            "status": self.status,
            "due_date": self.due_date,
            "tags": list(self.tags),
            "depends_on": list(self.depends_on),
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "completed_at": self.completed_at,
        }

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> Task:
        """Reconstruye una entidad Task desde un diccionario validado."""
        required_keys = (
            "id",
            "title",
            "priority",
            "status",
            "created_at",
            "updated_at",
        )
        for key in required_keys:
            if key not in raw:
                raise ValidationError(
                    f"Falta el campo obligatorio '{key}' en la tarea almacenada.",
                    details={"field": key},
                )
        task_id = raw["id"]
        if not isinstance(task_id, str) or not task_id.strip():
            raise ValidationError("El campo 'id' debe ser una cadena no vacía.")
        created_at = raw["created_at"]
        updated_at = raw["updated_at"]
        if not isinstance(created_at, str) or not isinstance(updated_at, str):
            raise ValidationError("Los timestamps de auditoría deben ser texto ISO 8601.")
        completed_at = raw.get("completed_at")
        if completed_at is not None and not isinstance(completed_at, str):
            raise ValidationError("El campo 'completed_at' debe ser texto o None.")
        return cls(
            id=task_id.strip(),
            title=validate_title(raw["title"]),
            description=validate_description(raw.get("description", "")),
            priority=validate_priority(raw["priority"]),
            status=validate_status(raw["status"]),
            due_date=validate_due_date(raw.get("due_date")),
            tags=validate_tags(raw.get("tags", [])),
            depends_on=validate_depends_on_shape(raw.get("depends_on", [])),
            created_at=created_at,
            updated_at=updated_at,
            completed_at=completed_at,
        )


@dataclass(frozen=True, slots=True)
class TaskCreate:
    """DTO inmutable de entrada para la creación de tareas."""

    title: str
    description: str = ""
    priority: str = "media"
    status: str = "pendiente"
    due_date: str | None = None
    tags: list[str] | None = None
    depends_on: list[str] | None = None


@dataclass(frozen=True, slots=True)
class TaskUpdate:
    """DTO inmutable de entrada para la actualización parcial de tareas."""

    title: str | None = None
    description: str | None = None
    priority: str | None = None
    status: str | None = None
    due_date: str | None | UnsetType = UNSET
    tags: list[str] | None = None
    depends_on: list[str] | None = None


@dataclass(frozen=True, slots=True)
class TaskFilter:
    """DTO de criterios de filtrado y búsqueda para listar tareas."""

    status: str | None = None
    priority: str | None = None
    tag: str | None = None
    search: str | None = None
    overdue_only: bool = False
    reference_date: date | None = None


@dataclass(frozen=True, slots=True)
class TaskSummary:
    """Resumen estadístico consolidado del estado de las tareas."""

    total: int
    by_status: dict[str, int]
    by_priority: dict[str, int]
    overdue: int
    blocked: int
    completion_rate: float

    def to_dict(self) -> dict[str, Any]:
        """Convierte el resumen estadístico a un diccionario serializable."""
        return {
            "total": self.total,
            "by_status": dict(self.by_status),
            "by_priority": dict(self.by_priority),
            "overdue": self.overdue,
            "blocked": self.blocked,
            "completion_rate": self.completion_rate,
        }
