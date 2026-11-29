"""Pruebas unitarias para la capa de servicio, DAG de dependencias y resumen."""

from datetime import date
from pathlib import Path

import pytest

from todo_list.exceptions import (
    CircularDependencyError,
    DependencyBlockedError,
    TaskNotFoundError,
    ValidationError,
)
from todo_list.models import TaskCreate, TaskFilter, TaskUpdate
from todo_list.repository import JsonTaskRepository
from todo_list.service import TaskService


@pytest.fixture(name="service")
def fixture_service(tmp_path: Path) -> TaskService:
    """Provee un TaskService aislado respaldado por un JSON temporal."""
    repo = JsonTaskRepository(tmp_path / "tasks.json")
    return TaskService(repo)


def test_create_get_and_update_task(service: TaskService) -> None:
    """Verifica creación, consulta, actualización parcial y limpieza de due_date."""
    created = service.create_task(
        TaskCreate(
            title="Configurar entorno",
            description="Instalar python",
            priority="alta",
            due_date="2026-12-05",
            tags=["devops", "DevOps", "base"],
        )
    )
    assert created.status == "pendiente"
    assert created.tags == ["devops", "base"]
    assert created.completed_at is None

    fetched = service.get_task(created.id)
    assert fetched.id == created.id

    updated = service.update_task(
        created.id,
        TaskUpdate(
            title="Configurar entorno prod",
            status="en_progreso",
            due_date=None,
        ),
    )
    assert updated.title == "Configurar entorno prod"
    assert updated.status == "en_progreso"
    assert updated.due_date is None

    with pytest.raises(TaskNotFoundError):
        service.get_task("inexistente")
    with pytest.raises(TaskNotFoundError):
        service.update_task("inexistente", TaskUpdate(title="X"))


def test_dependency_dag_and_cycle_prevention(service: TaskService) -> None:
    """Verifica rechazo de dependencias inexistentes, autodependencias y ciclos."""
    with pytest.raises(ValidationError):
        service.create_task(TaskCreate(title="Huerfana", depends_on=["no-existe"]))

    task_a = service.create_task(TaskCreate(title="Tarea A"))
    task_b = service.create_task(TaskCreate(title="Tarea B", depends_on=[task_a.id]))
    task_c = service.create_task(TaskCreate(title="Tarea C", depends_on=[task_b.id]))

    with pytest.raises(CircularDependencyError):
        service.update_task(task_a.id, TaskUpdate(depends_on=[task_a.id]))

    with pytest.raises(CircularDependencyError):
        service.update_task(task_a.id, TaskUpdate(depends_on=[task_b.id]))

    with pytest.raises(CircularDependencyError):
        service.update_task(task_a.id, TaskUpdate(depends_on=[task_c.id]))


def test_completion_blocking_and_reopen_guard(service: TaskService) -> None:
    """Verifica bloqueo al completar antes que dependencias y al reabrir padres."""
    dep = service.create_task(TaskCreate(title="Base de datos"))
    child = service.create_task(TaskCreate(title="API REST", depends_on=[dep.id]))

    with pytest.raises(DependencyBlockedError) as exc_info:
        service.complete_task(child.id)
    assert exc_info.value.details["blocking_dependencies"][0]["id"] == dep.id

    with pytest.raises(DependencyBlockedError):
        service.create_task(
            TaskCreate(title="Directa", status="completada", depends_on=[dep.id])
        )

    done_dep = service.complete_task(dep.id)
    assert done_dep.status == "completada"
    assert done_dep.completed_at is not None

    done_child = service.complete_task(child.id)
    assert done_child.status == "completada"

    with pytest.raises(DependencyBlockedError):
        service.update_task(dep.id, TaskUpdate(status="pendiente"))

    reopened_child = service.update_task(child.id, TaskUpdate(status="en_progreso"))
    assert reopened_child.completed_at is None
    reopened_dep = service.update_task(dep.id, TaskUpdate(status="pendiente"))
    assert reopened_dep.status == "pendiente"


def test_delete_task_integrity_and_force(service: TaskService) -> None:
    """Verifica protección referencial al eliminar y modo force=True."""
    with pytest.raises(TaskNotFoundError):
        service.delete_task("no-existe")

    parent = service.create_task(TaskCreate(title="Diseño"))
    child = service.create_task(TaskCreate(title="Implementación", depends_on=[parent.id]))

    with pytest.raises(DependencyBlockedError):
        service.delete_task(parent.id, force=False)

    service.delete_task(parent.id, force=True)
    reloaded_child = service.get_task(child.id)
    assert reloaded_child.depends_on == []

    service.delete_task(child.id)
    assert service.list_tasks() == []


def test_filters_search_and_summary(service: TaskService) -> None:
    """Verifica filtros combinados, búsqueda de texto, vencidas y resumen."""
    empty_summary = service.get_summary(reference_date=date(2026, 11, 29))
    assert empty_summary.total == 0
    assert empty_summary.completion_rate == 0.0

    t1 = service.create_task(
        TaskCreate(
            title="Diseñar API",
            description="Esquema OpenAPI",
            priority="alta",
            status="completada",
            due_date="2026-11-10",
            tags=["backend"],
        )
    )
    t2 = service.create_task(
        TaskCreate(
            title="Implementar UI",
            description="Panel en español",
            priority="media",
            status="en_progreso",
            due_date="2026-11-20",
            tags=["frontend", "web"],
            depends_on=[t1.id],
        )
    )
    t3 = service.create_task(
        TaskCreate(
            title="Despliegue",
            description="Script de arranque",
            priority="alta",
            status="pendiente",
            due_date="2026-12-15",
            tags=["devops"],
            depends_on=[t2.id],
        )
    )

    ref = date(2026, 11, 29)
    assert len(service.list_tasks(TaskFilter(priority="alta"))) == 2
    assert len(service.list_tasks(TaskFilter(status="en_progreso"))) == 1
    assert [t.id for t in service.list_tasks(TaskFilter(tag="WEB"))] == [t2.id]
    assert [t.id for t in service.list_tasks(TaskFilter(search="ESPAÑOL"))] == [t2.id]
    assert [t.id for t in service.list_tasks(TaskFilter(search="devops"))] == [t3.id]
    assert [
        t.id
        for t in service.list_tasks(TaskFilter(overdue_only=True, reference_date=ref))
    ] == [t2.id]

    summary = service.get_summary(reference_date=ref)
    assert summary.total == 3
    assert summary.by_status == {"pendiente": 1, "en_progreso": 1, "completada": 1}
    assert summary.by_priority == {"baja": 0, "media": 1, "alta": 2}
    assert summary.overdue == 1
    assert summary.blocked == 1
    assert summary.completion_rate == 33.33

    serialized = service.serialize_task(t3, reference_date=ref)
    assert serialized["is_blocked"] is True
    assert serialized["is_overdue"] is False
    assert serialized["blocking_dependencies"][0]["id"] == t2.id
