"""Capa de servicio con lógica de negocio, grafo DAG y resumen estadístico."""

from __future__ import annotations

from datetime import date
from typing import Any
import uuid

from todo_list.exceptions import (
    CircularDependencyError,
    DependencyBlockedError,
    TaskNotFoundError,
    ValidationError,
)
from todo_list.models import (
    UNSET,
    VALID_PRIORITIES,
    VALID_STATUSES,
    Task,
    TaskCreate,
    TaskFilter,
    TaskSummary,
    TaskUpdate,
    is_task_overdue,
    utc_now_iso,
    validate_depends_on_shape,
    validate_description,
    validate_due_date,
    validate_priority,
    validate_status,
    validate_tags,
    validate_title,
)
from todo_list.repository import TaskRepository


class TaskService:
    """Servicio principal para gestionar tareas, dependencias y métricas."""

    def __init__(self, repository: TaskRepository) -> None:
        """Inicializa el servicio inyectando un repositorio de tareas."""
        self._repository = repository

    @staticmethod
    def _build_index(tasks: list[Task]) -> dict[str, Task]:
        """Construye un índice rápido por identificador de tarea."""
        return {task.id: task for task in tasks}

    @staticmethod
    def _validate_dependencies_exist(
        depends_on: list[str],
        tasks_by_id: dict[str, Task],
        target_id: str,
    ) -> None:
        """Verifica existencia de dependencias y descarta autodependencias."""
        if target_id in depends_on:
            raise CircularDependencyError(
                "Una tarea no puede depender de sí misma.",
                details={"task_id": target_id},
            )
        missing = [dep_id for dep_id in depends_on if dep_id not in tasks_by_id]
        if missing:
            raise ValidationError(
                f"Las dependencias especificadas no existen: {', '.join(missing)}.",
                details={"missing_ids": missing},
            )

    @staticmethod
    def _ensure_acyclic_dependencies(
        target_id: str,
        depends_on: list[str],
        tasks_by_id: dict[str, Task],
    ) -> None:
        """Valida mediante DFS que agregar depends_on no forme ciclos en el DAG."""
        visited: set[str] = set()
        stack = list(depends_on)
        while stack:
            current_id = stack.pop()
            if current_id == target_id:
                raise CircularDependencyError(
                    "La relación solicitada genera una dependencia circular.",
                    details={"task_id": target_id, "depends_on": depends_on},
                )
            if current_id in visited:
                continue
            visited.add(current_id)
            current_task = tasks_by_id.get(current_id)
            if current_task is not None:
                stack.extend(current_task.depends_on)

    @staticmethod
    def _find_blocking_dependencies(
        depends_on: list[str],
        tasks_by_id: dict[str, Task],
    ) -> list[dict[str, str]]:
        """Retorna las dependencias directas que aún no han sido completadas."""
        blocking: list[dict[str, str]] = []
        for dep_id in depends_on:
            dep_task = tasks_by_id.get(dep_id)
            if dep_task is not None and dep_task.status != "completada":
                blocking.append(
                    {
                        "id": dep_task.id,
                        "title": dep_task.title,
                        "status": dep_task.status,
                    }
                )
        return blocking

    @staticmethod
    def _ensure_can_complete(
        depends_on: list[str],
        tasks_by_id: dict[str, Task],
    ) -> None:
        """Bloquea el completado si existen tareas previas sin completar (BR-08)."""
        blocking = TaskService._find_blocking_dependencies(depends_on, tasks_by_id)
        if blocking:
            titles = ", ".join(item["title"] for item in blocking)
            raise DependencyBlockedError(
                f"No se puede completar la tarea porque depende de tareas sin completar: {titles}.",
                details={"blocking_dependencies": blocking},
            )

    @staticmethod
    def _ensure_can_reopen(
        task_id: str,
        previous_status: str,
        new_status: str,
        tasks: list[Task],
    ) -> None:
        """Impide reabrir una tarea si existen dependientes ya completadas."""
        if previous_status == "completada" and new_status != "completada":
            completed_dependents = [
                {"id": item.id, "title": item.title}
                for item in tasks
                if task_id in item.depends_on and item.status == "completada"
            ]
            if completed_dependents:
                titles = ", ".join(dep["title"] for dep in completed_dependents)
                raise DependencyBlockedError(
                    "No se puede reabrir una tarea mientras tenga tareas dependientes "
                    f"completadas: {titles}.",
                    details={"completed_dependents": completed_dependents},
                )

    def create_task(self, data: TaskCreate) -> Task:
        """Crea, valida y persiste una nueva tarea aplicando reglas BR-01 a BR-08."""
        title = validate_title(data.title)
        description = validate_description(data.description)
        priority = validate_priority(data.priority)
        status = validate_status(data.status)
        due_date = validate_due_date(data.due_date)
        tags = validate_tags(data.tags)
        depends_on = validate_depends_on_shape(data.depends_on)

        task_id = str(uuid.uuid4())
        tasks = self._repository.list_tasks()
        tasks_by_id = self._build_index(tasks)

        self._validate_dependencies_exist(depends_on, tasks_by_id, task_id)
        if status == "completada":
            self._ensure_can_complete(depends_on, tasks_by_id)

        now = utc_now_iso()
        task = Task(
            id=task_id,
            title=title,
            description=description,
            priority=priority,
            status=status,
            due_date=due_date,
            tags=tags,
            depends_on=depends_on,
            created_at=now,
            updated_at=now,
            completed_at=now if status == "completada" else None,
        )
        return self._repository.create_task(task)

    def get_task(self, task_id: str) -> Task:
        """Obtiene una tarea por su identificador o lanza TaskNotFoundError."""
        task = self._repository.get_task(task_id)
        if task is None:
            raise TaskNotFoundError(
                f"No se encontró la tarea con identificador '{task_id}'.",
                details={"task_id": task_id},
            )
        return task

    def list_tasks(self, filters: TaskFilter | None = None) -> list[Task]:
        """Lista tareas aplicando filtros combinados AND y orden determinista."""
        active = filters if filters is not None else TaskFilter()
        if active.status is not None:
            validate_status(active.status)
        if active.priority is not None:
            validate_priority(active.priority)

        tag_filter = active.tag.strip().lower() if active.tag else None
        search_term = active.search.strip().lower() if active.search else None

        tasks = self._repository.list_tasks()
        filtered: list[Task] = []
        for task in tasks:
            if active.status is not None and task.status != active.status:
                continue
            if active.priority is not None and task.priority != active.priority:
                continue
            if tag_filter is not None and not any(
                tag.lower() == tag_filter for tag in task.tags
            ):
                continue
            if active.overdue_only and not is_task_overdue(task, active.reference_date):
                continue
            if search_term is not None and not self._matches_search(task, search_term):
                continue
            filtered.append(task)
        return filtered

    @staticmethod
    def _matches_search(task: Task, search_term: str) -> bool:
        """Evalúa coincidencia case-insensitive en título, descripción o etiquetas."""
        if search_term in task.title.lower():
            return True
        if search_term in task.description.lower():
            return True
        return any(search_term in tag.lower() for tag in task.tags)

    @staticmethod
    def _build_updated_task(existing: Task, data: TaskUpdate, now: str) -> Task:
        """Construye la versión validada de una tarea tras aplicar TaskUpdate."""
        new_status = (
            validate_status(data.status) if data.status is not None else existing.status
        )
        completed_at = (
            (existing.completed_at if existing.completed_at else now)
            if new_status == "completada"
            else None
        )
        return Task(
            id=existing.id,
            title=validate_title(data.title) if data.title is not None else existing.title,
            description=(
                validate_description(data.description)
                if data.description is not None
                else existing.description
            ),
            priority=(
                validate_priority(data.priority)
                if data.priority is not None
                else existing.priority
            ),
            status=new_status,
            due_date=(
                validate_due_date(data.due_date)
                if data.due_date is not UNSET
                else existing.due_date
            ),
            tags=(
                validate_tags(data.tags)
                if data.tags is not None
                else list(existing.tags)
            ),
            depends_on=(
                validate_depends_on_shape(data.depends_on)
                if data.depends_on is not None
                else list(existing.depends_on)
            ),
            created_at=existing.created_at,
            updated_at=now,
            completed_at=completed_at,
        )

    def update_task(self, task_id: str, data: TaskUpdate) -> Task:
        """Actualiza campos de una tarea existente validando DAG y bloqueos."""
        tasks = self._repository.list_tasks()
        tasks_by_id = self._build_index(tasks)
        existing = tasks_by_id.get(task_id)
        if existing is None:
            raise TaskNotFoundError(
                f"No se encontró la tarea con identificador '{task_id}'.",
                details={"task_id": task_id},
            )

        candidate = self._build_updated_task(existing, data, utc_now_iso())
        self._validate_dependencies_exist(candidate.depends_on, tasks_by_id, task_id)
        self._ensure_acyclic_dependencies(task_id, candidate.depends_on, tasks_by_id)
        self._ensure_can_reopen(task_id, existing.status, candidate.status, tasks)
        if candidate.status == "completada":
            self._ensure_can_complete(candidate.depends_on, tasks_by_id)

        return self._repository.update_task(candidate)

    def complete_task(self, task_id: str) -> Task:
        """Marca una tarea como completada si todas sus dependencias lo están."""
        return self.update_task(task_id, TaskUpdate(status="completada"))

    def delete_task(self, task_id: str, force: bool = False) -> None:
        """Elimina una tarea validando integridad referencial de dependencias."""
        tasks = self._repository.list_tasks()
        if not any(task.id == task_id for task in tasks):
            raise TaskNotFoundError(
                f"No se encontró la tarea con identificador '{task_id}'.",
                details={"task_id": task_id},
            )

        dependents = [task for task in tasks if task_id in task.depends_on]
        if dependents and not force:
            titles = ", ".join(dep.title for dep in dependents)
            raise DependencyBlockedError(
                f"No se puede eliminar la tarea porque otras tareas dependen de ella: {titles}.",
                details={
                    "dependent_tasks": [
                        {"id": dep.id, "title": dep.title} for dep in dependents
                    ]
                },
            )

        if not dependents:
            self._repository.delete_task(task_id)
            return

        now = utc_now_iso()
        updated_tasks: list[Task] = []
        for task in tasks:
            if task.id == task_id:
                continue
            if task_id in task.depends_on:
                task.depends_on = [dep for dep in task.depends_on if dep != task_id]
                task.updated_at = now
            updated_tasks.append(task)
        self._repository.replace_all(updated_tasks)

    def get_summary(self, reference_date: date | None = None) -> TaskSummary:
        """Calcula el resumen estadístico incluyendo vencidas y bloqueadas."""
        tasks = self._repository.list_tasks()
        tasks_by_id = self._build_index(tasks)

        by_status = {status: 0 for status in VALID_STATUSES}
        by_priority = {priority: 0 for priority in VALID_PRIORITIES}
        overdue = 0
        blocked = 0

        for task in tasks:
            by_status[task.status] += 1
            by_priority[task.priority] += 1
            if is_task_overdue(task, reference_date):
                overdue += 1
            if task.status != "completada" and self._find_blocking_dependencies(
                task.depends_on, tasks_by_id
            ):
                blocked += 1

        total = len(tasks)
        completed = by_status["completada"]
        completion_rate = round((completed / total) * 100, 2) if total > 0 else 0.0

        return TaskSummary(
            total=total,
            by_status=by_status,
            by_priority=by_priority,
            overdue=overdue,
            blocked=blocked,
            completion_rate=completion_rate,
        )

    def serialize_task(
        self,
        task: Task,
        tasks_by_id: dict[str, Task] | None = None,
        reference_date: date | None = None,
    ) -> dict[str, Any]:
        """Serializa una tarea agregando metadatos calculados de bloqueo y vencimiento."""
        index = tasks_by_id
        if index is None:
            index = self._build_index(self._repository.list_tasks())
        blocking = self._find_blocking_dependencies(task.depends_on, index)
        payload = task.to_dict()
        payload["is_overdue"] = is_task_overdue(task, reference_date)
        payload["is_blocked"] = task.status != "completada" and len(blocking) > 0
        payload["blocking_dependencies"] = blocking
        return payload
