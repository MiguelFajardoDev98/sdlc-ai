"""Excepciones de dominio para la aplicación de Lista de Tareas."""


class TaskError(Exception):
    """Excepción base para errores de negocio en tareas."""

    status_code: int = 400

    def __init__(self, message: str, status_code: int | None = None) -> None:
        super().__init__(message)
        if status_code is not None:
            self.status_code = status_code


class ValidationError(TaskError):
    """Error de validación en los datos de entrada de una tarea."""

    status_code: int = 400


class TaskNotFoundError(TaskError):
    """Error cuando no se encuentra la tarea solicitada."""

    status_code: int = 404


class CircularDependencyError(TaskError):
    """Error cuando una asignación de dependencias produce un ciclo."""

    status_code: int = 409


class DependencyBlockedError(TaskError):
    """Error cuando se intenta completar una tarea con dependencias incompletas."""

    status_code: int = 409
