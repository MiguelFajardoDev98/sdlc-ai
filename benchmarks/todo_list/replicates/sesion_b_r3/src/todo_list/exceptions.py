"""Excepciones de dominio para la aplicación de Lista de Tareas."""

from __future__ import annotations

from typing import Any


class TodoAppError(Exception):
    """Excepción base de la aplicación de gestión de tareas."""

    code: str = "INTERNAL_ERROR"
    http_status: int = 500

    def __init__(
        self,
        message: str,
        *,
        code: str | None = None,
        http_status: int | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        """Inicializa el error de dominio con código y detalles estructurados."""
        super().__init__(message)
        self.message = message
        if code is not None:
            self.code = code
        if http_status is not None:
            self.http_status = http_status
        self.details: dict[str, Any] = details if details is not None else {}

    def to_dict(self) -> dict[str, Any]:
        """Serializa la excepción al formato estándar de error JSON."""
        return {
            "error": {
                "code": self.code,
                "message": self.message,
                "details": self.details,
            }
        }


class ValidationError(TodoAppError):
    """Error lanzado ante datos de entrada inválidos o reglas de frontera."""

    code = "VALIDATION_ERROR"
    http_status = 400


class TaskNotFoundError(TodoAppError):
    """Error lanzado cuando no existe una tarea con el identificador dado."""

    code = "TASK_NOT_FOUND"
    http_status = 404


class CircularDependencyError(TodoAppError):
    """Error lanzado al detectar autodependencia o ciclos en el grafo."""

    code = "CIRCULAR_DEPENDENCY"
    http_status = 409


class DependencyBlockedError(TodoAppError):
    """Error lanzado cuando una transición o borrado está bloqueado por dependencias."""

    code = "DEPENDENCY_BLOCKED"
    http_status = 409


class StorageError(TodoAppError):
    """Error lanzado ante fallos de persistencia o archivos JSON corruptos."""

    code = "STORAGE_ERROR"
    http_status = 500
