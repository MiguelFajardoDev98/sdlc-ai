"""Pruebas unitarias para modelos, DTOs y validadores de frontera."""

from datetime import date

import pytest

from todo_list.exceptions import ValidationError
from todo_list.models import (
    MAX_DESCRIPTION_LENGTH,
    MAX_TAG_LENGTH,
    MAX_TAGS_COUNT,
    MAX_TITLE_LENGTH,
    UNSET,
    Task,
    TaskSummary,
    is_task_overdue,
    validate_depends_on_shape,
    validate_description,
    validate_due_date,
    validate_priority,
    validate_status,
    validate_tags,
    validate_title,
)


def test_validate_title_boundaries() -> None:
    """Verifica longitud mínima, recorte y rechazo de título vacío o largo."""
    assert validate_title("  Estudiar Python  ") == "Estudiar Python"
    assert len(validate_title("a" * MAX_TITLE_LENGTH)) == MAX_TITLE_LENGTH

    with pytest.raises(ValidationError):
        validate_title("   ")
    with pytest.raises(ValidationError):
        validate_title("a" * (MAX_TITLE_LENGTH + 1))
    with pytest.raises(ValidationError):
        validate_title(123)


def test_validate_description_boundaries() -> None:
    """Verifica normalización de None y límite máximo de descripción."""
    assert validate_description(None) == ""
    assert validate_description("  Detalle  ") == "Detalle"
    assert len(validate_description("x" * MAX_DESCRIPTION_LENGTH)) == MAX_DESCRIPTION_LENGTH

    with pytest.raises(ValidationError):
        validate_description("x" * (MAX_DESCRIPTION_LENGTH + 1))
    with pytest.raises(ValidationError):
        validate_description(["no texto"])


def test_validate_priority_and_status() -> None:
    """Verifica dominios cerrados de prioridad y estado."""
    for prio in ("baja", "media", "alta"):
        assert validate_priority(prio) == prio
    for st in ("pendiente", "en_progreso", "completada"):
        assert validate_status(st) == st

    with pytest.raises(ValidationError):
        validate_priority("urgente")
    with pytest.raises(ValidationError):
        validate_status("cancelada")


def test_validate_due_date_formats_and_calendar() -> None:
    """Verifica formato YYYY-MM-DD, fechas inválidas y normalización de vacío."""
    assert validate_due_date(None) is None
    assert validate_due_date("   ") is None
    assert validate_due_date("2026-12-31") == "2026-12-31"

    with pytest.raises(ValidationError):
        validate_due_date("31/12/2026")
    with pytest.raises(ValidationError):
        validate_due_date("2026-02-30")
    with pytest.raises(ValidationError):
        validate_due_date(20261231)


def test_validate_tags_deduplication_and_limits() -> None:
    """Verifica deduplicación case-insensitive y topes de etiquetas."""
    assert not validate_tags(None)
    assert validate_tags(["Backend", "backend", " API "]) == ["Backend", "API"]

    with pytest.raises(ValidationError):
        validate_tags("backend")
    with pytest.raises(ValidationError):
        validate_tags([123])
    with pytest.raises(ValidationError):
        validate_tags(["   "])
    with pytest.raises(ValidationError):
        validate_tags(["a" * (MAX_TAG_LENGTH + 1)])
    with pytest.raises(ValidationError):
        validate_tags([f"tag-{idx}" for idx in range(MAX_TAGS_COUNT + 1)])


def test_validate_depends_on_shape() -> None:
    """Verifica forma y deduplicación de identificadores de dependencia."""
    assert not validate_depends_on_shape(None)
    assert validate_depends_on_shape(["id-1", "id-2", "id-1"]) == ["id-1", "id-2"]

    with pytest.raises(ValidationError):
        validate_depends_on_shape("id-1")
    with pytest.raises(ValidationError):
        validate_depends_on_shape(["  "])


def test_task_serialization_and_overdue_logic() -> None:
    """Verifica to_dict, from_dict, centinela UNSET y detección de vencidas."""
    assert repr(UNSET) == "UNSET"
    task = Task(
        id="t-1",
        title="Revisar PR",
        description="Código crítico",
        priority="alta",
        status="pendiente",
        due_date="2026-11-20",
        tags=["qa"],
        depends_on=[],
        created_at="2026-11-01T10:00:00Z",
        updated_at="2026-11-01T10:00:00Z",
        completed_at=None,
    )
    rebuilt = Task.from_dict(task.to_dict())
    assert rebuilt == task
    assert is_task_overdue(task, reference_date=date(2026, 11, 21)) is True
    assert is_task_overdue(task, reference_date=date(2026, 11, 20)) is False

    completed = Task(
        id="t-2",
        title="Hecha",
        description="",
        priority="baja",
        status="completada",
        due_date="2026-11-01",
    )
    assert is_task_overdue(completed, reference_date=date(2026, 11, 21)) is False

    summary = TaskSummary(
        total=1,
        by_status={"pendiente": 1, "en_progreso": 0, "completada": 0},
        by_priority={"baja": 0, "media": 0, "alta": 1},
        overdue=1,
        blocked=0,
        completion_rate=0.0,
    )
    assert summary.to_dict()["overdue"] == 1


def test_task_from_dict_rejects_corrupt_fields() -> None:
    """Verifica errores de validación cuando faltan campos o tienen tipos inválidos."""
    with pytest.raises(ValidationError):
        Task.from_dict({"id": "x"})
    with pytest.raises(ValidationError):
        Task.from_dict(
            {
                "id": "",
                "title": "A",
                "priority": "media",
                "status": "pendiente",
                "created_at": "2026-11-01T00:00:00Z",
                "updated_at": "2026-11-01T00:00:00Z",
            }
        )
    with pytest.raises(ValidationError):
        Task.from_dict(
            {
                "id": "1",
                "title": "A",
                "priority": "media",
                "status": "pendiente",
                "created_at": 123,
                "updated_at": "2026-11-01T00:00:00Z",
            }
        )
    with pytest.raises(ValidationError):
        Task.from_dict(
            {
                "id": "1",
                "title": "A",
                "priority": "media",
                "status": "pendiente",
                "created_at": "2026-11-01T00:00:00Z",
                "updated_at": "2026-11-01T00:00:00Z",
                "completed_at": 999,
            }
        )
