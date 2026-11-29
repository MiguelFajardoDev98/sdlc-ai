"""Capa de servicio y lógica de negocio para la gestión de tareas."""

from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Callable

from todo_list.models import (
    UNSET,
    CircularDependencyError,
    DependencyError,
    Priority,
    SummaryStats,
    Task,
    TaskCreate,
    TaskNotFoundError,
    TaskStatus,
    TaskUpdate,
    ValidationError,
    format_utc_timestamp,
    generate_task_id,
    normalize_depends_on,
    normalize_tags,
    parse_priority,
    parse_status,
    validate_description,
    validate_due_date,
    validate_task_id,
    validate_title,
)
from todo_list.repository import TaskRepository


def _default_clock() -> datetime:
    """Retorna la fecha y hora actual con zona horaria local."""
    return datetime.now().astimezone()


def _normalize_optional_filter(value: str | None) -> str | None:
    """Normaliza un filtro de texto opcional convirtiendo cadenas vacías en None."""
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValidationError("El parámetro de filtro debe ser una cadena de texto.")
    cleaned = value.strip()
    return cleaned if cleaned else None


class TaskService:
    """Servicio de aplicación que coordina reglas de negocio, DAG y persistencia."""

    def __init__(
        self,
        repository: TaskRepository,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        """Inicializa el servicio con su repositorio y proveedor de reloj opcional."""
        self._repository = repository
        self._clock = clock or _default_clock

    def create_task(self, payload: TaskCreate) -> Task:
        """Crea y persiste una nueva tarea validando fronteras, dependencias y ciclos."""
        existing_tasks = self._repository.list_all()
        task_map = {task.id: task for task in existing_tasks}

        if payload.task_id is not None:
            task_id = validate_task_id(payload.task_id)
            if task_id in task_map:
                raise ValidationError(
                    f"Ya existe una tarea registrada con el identificador '{task_id}'."
                )
        else:
            task_id = generate_task_id()
            while task_id in task_map:
                task_id = generate_task_id()

        title = validate_title(payload.title)
        description = validate_description(payload.description)
        priority = parse_priority(payload.priority)
        status = parse_status(payload.status)
        due_date = validate_due_date(payload.due_date)
        tags = normalize_tags(payload.tags)
        depends_on = normalize_depends_on(payload.depends_on)

        self._validate_dependencies_exist(depends_on, task_map, target_id=task_id)
        if status == TaskStatus.COMPLETADA:
            self._ensure_dependencies_completed(depends_on, task_map, target_id=task_id)

        now_iso = format_utc_timestamp(self._clock())
        completed_at = now_iso if status == TaskStatus.COMPLETADA else None
        task = Task(
            id=task_id,
            title=title,
            description=description,
            priority=priority,
            status=status,
            due_date=due_date,
            tags=tags,
            depends_on=depends_on,
            created_at=now_iso,
            updated_at=now_iso,
            completed_at=completed_at,
        )
        return self._repository.save(task)

    def get_task(self, task_id: str) -> Task:
        """Obtiene una tarea existente por ID o lanza TaskNotFoundError."""
        cleaned_id = validate_task_id(task_id)
        task = self._repository.get_by_id(cleaned_id)
        if task is None:
            raise TaskNotFoundError(
                f"No se encontró ninguna tarea con el identificador '{cleaned_id}'."
            )
        return task

    def list_tasks(
        self,
        status: TaskStatus | str | None = None,
        priority: Priority | str | None = None,
        query: str | None = None,
        tag: str | None = None,
    ) -> list[Task]:
        """Lista tareas aplicando filtros combinados (AND) y orden determinista."""
        parsed_status = self._parse_optional_status(status)
        parsed_priority = self._parse_optional_priority(priority)
        cleaned_query = _normalize_optional_filter(query)
        cleaned_tag = _normalize_optional_filter(tag)

        tasks = self._repository.list_all()
        filtered = [
            task
            for task in tasks
            if self._matches_filters(
                task,
                status=parsed_status,
                priority=parsed_priority,
                query=cleaned_query,
                tag=cleaned_tag,
            )
        ]
        filtered.sort(key=lambda item: (item.created_at, item.id))
        return filtered

    def update_task(self, task_id: str, payload: TaskUpdate) -> Task:
        """Actualiza campos de una tarea verificando invariantes de estado y ciclos."""
        cleaned_id = validate_task_id(task_id)
        task_map = {task.id: task for task in self._repository.list_all()}
        current = task_map.get(cleaned_id)
        if current is None:
            raise TaskNotFoundError(
                f"No se encontró ninguna tarea con el identificador '{cleaned_id}'."
            )

        updated = self._build_updated_task(current, payload, task_map)
        return self._repository.save(updated)

    def _build_updated_task(
        self,
        current: Task,
        payload: TaskUpdate,
        task_map: dict[str, Task],
    ) -> Task:
        """Valida y construye la nueva versión de una tarea tras TaskUpdate."""
        new_status = current.status if payload.status is UNSET else parse_status(payload.status)
        new_depends_on = (
            list(current.depends_on)
            if payload.depends_on is UNSET
            else normalize_depends_on(payload.depends_on)
        )
        self._validate_dependencies_exist(new_depends_on, task_map, target_id=current.id)
        self._validate_acyclic_graph(current.id, new_depends_on, task_map)

        if new_status == TaskStatus.COMPLETADA:
            self._ensure_dependencies_completed(new_depends_on, task_map, target_id=current.id)
        elif current.status == TaskStatus.COMPLETADA:
            self._ensure_no_completed_dependents(current.id, task_map)

        now_iso = format_utc_timestamp(self._clock())
        completed_at = (
            (current.completed_at or now_iso)
            if new_status == TaskStatus.COMPLETADA
            else None
        )

        return Task(
            id=current.id,
            title=current.title if payload.title is UNSET else validate_title(payload.title),
            description=(
                current.description
                if payload.description is UNSET
                else validate_description(payload.description)
            ),
            priority=(
                current.priority if payload.priority is UNSET else parse_priority(payload.priority)
            ),
            status=new_status,
            due_date=(
                current.due_date
                if payload.due_date is UNSET
                else validate_due_date(payload.due_date)
            ),
            tags=list(current.tags) if payload.tags is UNSET else normalize_tags(payload.tags),
            depends_on=new_depends_on,
            created_at=current.created_at,
            updated_at=now_iso,
            completed_at=completed_at,
        )

    def complete_task(self, task_id: str) -> Task:
        """Marca una tarea como completada si todas sus dependencias están completadas."""
        return self.update_task(task_id, TaskUpdate(status=TaskStatus.COMPLETADA))

    def delete_task(self, task_id: str) -> None:
        """Elimina una tarea y limpia su referencia en las dependencias de otras tareas."""
        cleaned_id = validate_task_id(task_id)
        existing_tasks = self._repository.list_all()
        if not any(task.id == cleaned_id for task in existing_tasks):
            raise TaskNotFoundError(
                f"No se encontró ninguna tarea con el identificador '{cleaned_id}'."
            )

        now_iso = format_utc_timestamp(self._clock())
        remaining: list[Task] = []
        for task in existing_tasks:
            if task.id == cleaned_id:
                continue
            if cleaned_id in task.depends_on:
                task.depends_on = [dep for dep in task.depends_on if dep != cleaned_id]
                task.updated_at = now_iso
            remaining.append(task)
        self._repository.save_all(remaining)

    def get_summary(self, reference_date: date | str | None = None) -> SummaryStats:
        """Calcula el resumen estadístico incluyendo el conteo de tareas vencidas."""
        ref_iso = self._resolve_reference_date(reference_date)
        tasks = self._repository.list_all()
        task_map = {task.id: task for task in tasks}

        by_status = {status.value: 0 for status in TaskStatus}
        by_priority = {priority.value: 0 for priority in Priority}
        overdue = 0
        blocked = 0

        for task in tasks:
            by_status[task.status.value] += 1
            by_priority[task.priority.value] += 1
            if task.status != TaskStatus.COMPLETADA:
                if task.due_date is not None and task.due_date < ref_iso:
                    overdue += 1
                if self._has_incomplete_dependency(task, task_map):
                    blocked += 1

        total = len(tasks)
        completed_count = by_status[TaskStatus.COMPLETADA.value]
        completion_rate = round((completed_count / total) * 100, 2) if total > 0 else 0.0

        return SummaryStats(
            total=total,
            by_status=by_status,
            by_priority=by_priority,
            overdue=overdue,
            blocked=blocked,
            completion_rate=completion_rate,
        )

    def _resolve_reference_date(self, reference_date: date | str | None) -> str:
        """Convierte la fecha de referencia para cálculo de vencimiento a YYYY-MM-DD."""
        if reference_date is None:
            current = self._clock()
            if current.tzinfo is None:
                return current.replace(tzinfo=timezone.utc).date().isoformat()
            return current.date().isoformat()
        if isinstance(reference_date, date) and not isinstance(reference_date, datetime):
            return reference_date.isoformat()
        if isinstance(reference_date, str):
            validated = validate_due_date(reference_date)
            if validated is None:
                raise ValidationError("La fecha de referencia no puede estar vacía.")
            return validated
        raise ValidationError("La fecha de referencia debe ser date o texto YYYY-MM-DD.")

    @staticmethod
    def _parse_optional_status(status: TaskStatus | str | None) -> TaskStatus | None:
        """Parsea un filtro de estado opcional."""
        if status is None or isinstance(status, TaskStatus):
            return status
        cleaned = _normalize_optional_filter(status)
        return parse_status(cleaned) if cleaned is not None else None

    @staticmethod
    def _parse_optional_priority(priority: Priority | str | None) -> Priority | None:
        """Parsea un filtro de prioridad opcional."""
        if priority is None or isinstance(priority, Priority):
            return priority
        cleaned = _normalize_optional_filter(priority)
        return parse_priority(cleaned) if cleaned is not None else None

    @staticmethod
    def _matches_filters(
        task: Task,
        *,
        status: TaskStatus | None,
        priority: Priority | None,
        query: str | None,
        tag: str | None,
    ) -> bool:
        """Evalúa si una tarea satisface todos los filtros activos."""
        if status is not None and task.status != status:
            return False
        if priority is not None and task.priority != priority:
            return False
        if tag is not None:
            tag_folded = tag.casefold()
            if not any(item.casefold() == tag_folded for item in task.tags):
                return False
        if query is not None:
            needle = query.casefold()
            haystack = (
                needle in task.title.casefold()
                or needle in task.description.casefold()
                or any(needle in item.casefold() for item in task.tags)
            )
            if not haystack:
                return False
        return True

    @staticmethod
    def _validate_dependencies_exist(
        depends_on: list[str],
        task_map: dict[str, Task],
        *,
        target_id: str,
    ) -> None:
        """Verifica que no haya autodependencia y que todas las dependencias existan."""
        if target_id in depends_on:
            raise CircularDependencyError(
                f"Una tarea no puede depender de sí misma ('{target_id}').",
                details={"cycle": [target_id, target_id]},
            )
        missing = [dep_id for dep_id in depends_on if dep_id not in task_map]
        if missing:
            raise DependencyError(
                f"Las siguientes tareas previas no existen: {', '.join(missing)}.",
                details={"missing_dependencies": missing},
            )

    @staticmethod
    def _validate_acyclic_graph(
        target_id: str,
        new_depends_on: list[str],
        task_map: dict[str, Task],
    ) -> None:
        """Detecta ciclos dirigidos si target_id adopta new_depends_on."""
        visited: set[str] = set()

        def dfs(node_id: str, trail: list[str]) -> list[str] | None:
            if node_id == target_id:
                return trail
            if node_id in visited:
                return None
            visited.add(node_id)
            node = task_map.get(node_id)
            if node is None:
                return None
            for next_dep in node.depends_on:
                cycle = dfs(next_dep, [*trail, next_dep])
                if cycle is not None:
                    return cycle
            return None

        for dep_id in new_depends_on:
            cycle_path = dfs(dep_id, [target_id, dep_id])
            if cycle_path is not None:
                raise CircularDependencyError(
                    "No se permite crear una dependencia circular: "
                    f"{' -> '.join(cycle_path)}.",
                    details={"cycle": cycle_path},
                )

    @staticmethod
    def _ensure_dependencies_completed(
        depends_on: list[str],
        task_map: dict[str, Task],
        *,
        target_id: str,
    ) -> None:
        """Bloquea el completado si existe al menos una dependencia sin completar."""
        blocking = [
            task_map[dep_id]
            for dep_id in depends_on
            if task_map[dep_id].status != TaskStatus.COMPLETADA
        ]
        if blocking:
            blocking_labels = ", ".join(f"{item.title} ({item.id})" for item in blocking)
            raise DependencyError(
                f"No se puede completar la tarea '{target_id}' porque tiene tareas "
                f"previas sin completar: {blocking_labels}.",
                details={"blocking_dependencies": [item.id for item in blocking]},
            )

    @staticmethod
    def _ensure_no_completed_dependents(
        target_id: str,
        task_map: dict[str, Task],
    ) -> None:
        """Evita reabrir una tarea completada si otras tareas completadas dependen de ella."""
        completed_dependents = [
            task
            for task in task_map.values()
            if task.id != target_id
            and task.status == TaskStatus.COMPLETADA
            and target_id in task.depends_on
        ]
        if completed_dependents:
            labels = ", ".join(f"{item.title} ({item.id})" for item in completed_dependents)
            raise DependencyError(
                f"No se puede reabrir la tarea '{target_id}' mientras existan tareas "
                f"completadas que dependen de ella: {labels}.",
                details={"completed_dependents": [item.id for item in completed_dependents]},
            )

    @staticmethod
    def _has_incomplete_dependency(task: Task, task_map: dict[str, Task]) -> bool:
        """Indica si una tarea tiene alguna dependencia aún no completada."""
        return any(
            dep_id in task_map and task_map[dep_id].status != TaskStatus.COMPLETADA
            for dep_id in task.depends_on
        )
