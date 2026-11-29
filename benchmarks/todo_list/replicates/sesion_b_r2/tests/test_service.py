"""Pruebas unitarias de lógica de negocio, dependencias, filtros y resumen."""

from __future__ import annotations

from datetime import date, datetime

import pytest

from todo_list.models import (
    CircularDependencyError,
    DependencyError,
    Priority,
    TaskCreate,
    TaskNotFoundError,
    TaskStatus,
    TaskUpdate,
    ValidationError,
)
from todo_list.repository import JsonTaskRepository
from todo_list.service import TaskService


def test_create_get_and_duplicate_id(service: TaskService) -> None:
    """Verifica creación, obtención por ID y rechazo de ID duplicado."""
    created = service.create_task(
        TaskCreate(
            task_id="t-1",
            title="Configurar entorno",
            description="Usar librería estándar",
            priority="alta",
            due_date="2026-12-10",
            tags=["setup", "python"],
        )
    )
    assert created.id == "t-1"
    assert created.priority == Priority.ALTA
    assert created.status == TaskStatus.PENDIENTE
    assert created.completed_at is None

    fetched = service.get_task("t-1")
    assert fetched.title == "Configurar entorno"

    with pytest.raises(ValidationError):
        service.create_task(TaskCreate(task_id="t-1", title="Duplicada"))

    with pytest.raises(TaskNotFoundError):
        service.get_task("inexistente")


def test_list_tasks_filters_and_search(service: TaskService) -> None:
    """Verifica filtrado combinado por estado, prioridad, etiqueta y texto."""
    service.create_task(
        TaskCreate(
            task_id="a",
            title="Informe financiero",
            description="Revisar balances Q4",
            priority="alta",
            status="pendiente",
            tags=["finanzas", "urgente"],
        )
    )
    service.create_task(
        TaskCreate(
            task_id="b",
            title="Comprar café",
            description="Supermercado",
            priority="baja",
            status="en_progreso",
            tags=["oficina"],
        )
    )
    service.create_task(
        TaskCreate(
            task_id="c",
            title="Auditoría interna",
            description="Preparar informe de riesgos",
            priority="alta",
            status="completada",
            tags=["finanzas"],
        )
    )

    assert [t.id for t in service.list_tasks()] == ["a", "b", "c"]
    assert [t.id for t in service.list_tasks(status="pendiente", priority="alta")] == ["a"]
    assert [t.id for t in service.list_tasks(query="INFORME")] == ["a", "c"]
    assert [t.id for t in service.list_tasks(tag="FINANZAS", status="completada")] == ["c"]
    assert [t.id for t in service.list_tasks(query="oficina")] == ["b"]
    assert [t.id for t in service.list_tasks(status=" ", priority="")] == ["a", "b", "c"]

    with pytest.raises(ValidationError):
        service.list_tasks(query=123)  # type: ignore[arg-type]


def test_complete_task_blocked_by_incomplete_dependencies(service: TaskService) -> None:
    """Bloquea completado si hay tareas previas sin completar y permite tras completarlas."""
    t_a = service.create_task(TaskCreate(task_id="A", title="Diseñar esquema"))
    t_b = service.create_task(
        TaskCreate(task_id="B", title="Implementar API", depends_on=[t_a.id])
    )

    with pytest.raises(DependencyError):
        service.complete_task(t_b.id)

    with pytest.raises(DependencyError):
        service.update_task(t_b.id, TaskUpdate(status=TaskStatus.COMPLETADA))

    with pytest.raises(DependencyError):
        service.create_task(
            TaskCreate(
                task_id="C",
                title="Desplegar",
                status=TaskStatus.COMPLETADA,
                depends_on=[t_a.id],
            )
        )

    completed_a = service.complete_task(t_a.id)
    assert completed_a.status == TaskStatus.COMPLETADA
    assert completed_a.completed_at is not None

    completed_b = service.complete_task(t_b.id)
    assert completed_b.status == TaskStatus.COMPLETADA
    assert completed_b.completed_at is not None


def test_reopening_completed_task_blocked_when_dependents_completed(
    service: TaskService,
) -> None:
    """Impide reabrir una tarea completada si tareas dependientes ya están completadas."""
    service.create_task(TaskCreate(task_id="A", title="Base", status="completada"))
    service.create_task(
        TaskCreate(task_id="B", title="Derivada", status="completada", depends_on=["A"])
    )

    with pytest.raises(DependencyError):
        service.update_task("A", TaskUpdate(status="pendiente"))

    service.update_task("B", TaskUpdate(status="en_progreso"))
    reopened_a = service.update_task("A", TaskUpdate(status="pendiente"))
    assert reopened_a.status == TaskStatus.PENDIENTE
    assert reopened_a.completed_at is None


def test_circular_and_missing_dependencies_rejected(service: TaskService) -> None:
    """Detecta autodependencia, ciclos de 2 nodos, ciclos transitivos y faltantes."""
    service.create_task(TaskCreate(task_id="A", title="A"))
    service.create_task(TaskCreate(task_id="B", title="B", depends_on=["A"]))
    service.create_task(TaskCreate(task_id="C", title="C", depends_on=["B"]))

    with pytest.raises(CircularDependencyError):
        service.create_task(TaskCreate(task_id="SELF", title="Self", depends_on=["SELF"]))

    with pytest.raises(CircularDependencyError):
        service.update_task("A", TaskUpdate(depends_on=["A"]))

    with pytest.raises(CircularDependencyError):
        service.update_task("A", TaskUpdate(depends_on=["B"]))

    with pytest.raises(CircularDependencyError):
        service.update_task("A", TaskUpdate(depends_on=["C"]))

    with pytest.raises(DependencyError):
        service.create_task(TaskCreate(task_id="D", title="D", depends_on=["NO_EXISTE"]))


def test_update_fields_and_clear_due_date(service: TaskService) -> None:
    """Verifica actualización parcial de campos y limpieza de due_date con None."""
    service.create_task(
        TaskCreate(
            task_id="U1",
            title="Original",
            description="Desc 1",
            due_date="2026-12-20",
            tags=["uno"],
        )
    )
    updated = service.update_task(
        "U1",
        TaskUpdate(
            title="Actualizado",
            priority="alta",
            due_date=None,
            tags=["dos", "tres"],
        ),
    )
    assert updated.title == "Actualizado"
    assert updated.description == "Desc 1"
    assert updated.priority == Priority.ALTA
    assert updated.due_date is None
    assert updated.tags == ["dos", "tres"]

    with pytest.raises(TaskNotFoundError):
        service.update_task("NOPE", TaskUpdate(title="X"))


def test_delete_task_cleans_dependents(service: TaskService) -> None:
    """Verifica que eliminar una tarea limpia su ID de depends_on en dependientes."""
    service.create_task(TaskCreate(task_id="A", title="A"))
    service.create_task(TaskCreate(task_id="B", title="B", depends_on=["A"]))

    service.delete_task("A")
    with pytest.raises(TaskNotFoundError):
        service.get_task("A")

    b_after = service.get_task("B")
    assert b_after.depends_on == []

    with pytest.raises(TaskNotFoundError):
        service.delete_task("A")


def test_summary_statistics_and_overdue_count(service: TaskService) -> None:
    """Verifica totales, bloqueadas, tasa de completado y conteo exacto de vencidas."""
    empty_stats = service.get_summary(reference_date="2026-11-29")
    assert empty_stats.total == 0
    assert empty_stats.overdue == 0
    assert empty_stats.completion_rate == 0.0

    service.create_task(
        TaskCreate(
            task_id="1",
            title="Vencida pendiente",
            priority="alta",
            status="pendiente",
            due_date="2026-11-20",
        )
    )
    service.create_task(
        TaskCreate(
            task_id="2",
            title="Vence hoy",
            priority="media",
            status="en_progreso",
            due_date="2026-11-29",
            depends_on=["1"],
        )
    )
    service.create_task(
        TaskCreate(
            task_id="3",
            title="Completada antigua",
            priority="baja",
            status="completada",
            due_date="2026-10-01",
        )
    )

    stats = service.get_summary(reference_date=date(2026, 11, 29))
    assert stats.total == 3
    assert stats.by_status == {"pendiente": 1, "en_progreso": 1, "completada": 1}
    assert stats.by_priority == {"baja": 1, "media": 1, "alta": 1}
    assert stats.overdue == 1
    assert stats.blocked == 1
    assert stats.completion_rate == 33.33

    default_stats = service.get_summary()
    assert default_stats.overdue == 1

    with pytest.raises(ValidationError):
        service.get_summary(reference_date="")
    with pytest.raises(ValidationError):
        service.get_summary(reference_date=123)  # type: ignore[arg-type]


def test_default_clock_naive_fallback(repo: JsonTaskRepository) -> None:
    """Verifica manejo de reloj sin zona horaria explícita."""
    svc = TaskService(repository=repo, clock=lambda: datetime(2026, 11, 29, 8, 0, 0))
    svc.create_task(TaskCreate(title="Vencida", due_date="2026-11-28"))
    summary = svc.get_summary()
    assert summary.overdue == 1
