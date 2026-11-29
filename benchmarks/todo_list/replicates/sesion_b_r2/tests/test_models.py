"""Pruebas unitarias para modelos de dominio, validaciones y DTOs."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from todo_list.models import (
    UNSET,
    MAX_DESCRIPTION_LENGTH,
    MAX_ID_LENGTH,
    MAX_TAG_LENGTH,
    MAX_TAGS_COUNT,
    MAX_TITLE_LENGTH,
    Priority,
    SummaryStats,
    Task,
    TaskStatus,
    TodoError,
    ValidationError,
    format_utc_timestamp,
    normalize_depends_on,
    normalize_tags,
    parse_priority,
    parse_status,
    validate_description,
    validate_due_date,
    validate_task_id,
    validate_title,
)


def test_unset_sentinel_repr() -> None:
    """Verifica la representación textual del centinela UNSET."""
    assert repr(UNSET) == "UNSET"


def test_todo_error_payload() -> None:
    """Verifica la serialización de excepciones de dominio."""
    err = TodoError("Fallo controlado", code="CUSTOM", details={"field": "title"})
    assert err.to_error_payload() == {
        "error": {
            "code": "CUSTOM",
            "message": "Fallo controlado",
            "details": {"field": "title"},
        }
    }


def test_format_utc_timestamp_naive_and_aware() -> None:
    """Verifica conversión a UTC desde datetimes naive y con zona horaria."""
    naive = datetime(2026, 11, 29, 15, 30, 0)
    assert format_utc_timestamp(naive) == "2026-11-29T15:30:00Z"
    aware = datetime(2026, 11, 29, 15, 30, 0, tzinfo=timezone.utc)
    assert format_utc_timestamp(aware) == "2026-11-29T15:30:00Z"


def test_validate_task_id_boundaries() -> None:
    """Valida reglas de longitud y tipo para identificadores."""
    assert validate_task_id("  abc-123  ") == "abc-123"
    with pytest.raises(ValidationError):
        validate_task_id(123)
    with pytest.raises(ValidationError):
        validate_task_id("   ")
    with pytest.raises(ValidationError):
        validate_task_id("x" * (MAX_ID_LENGTH + 1))


def test_validate_title_boundaries() -> None:
    """Valida título obligatorio, recorte y longitud máxima."""
    assert validate_title("  Revisar PR  ") == "Revisar PR"
    with pytest.raises(ValidationError):
        validate_title(None)
    with pytest.raises(ValidationError):
        validate_title("   ")
    with pytest.raises(ValidationError):
        validate_title("a" * (MAX_TITLE_LENGTH + 1))


def test_validate_description_boundaries() -> None:
    """Valida descripción opcional, tipo y longitud máxima."""
    assert validate_description(None) == ""
    assert validate_description("  Detalle  ") == "Detalle"
    with pytest.raises(ValidationError):
        validate_description(42)
    with pytest.raises(ValidationError):
        validate_description("d" * (MAX_DESCRIPTION_LENGTH + 1))


def test_parse_priority_and_status() -> None:
    """Verifica conversión y rechazo de valores inválidos en enums."""
    assert parse_priority(Priority.ALTA) == Priority.ALTA
    assert parse_priority("  ALTA ") == Priority.ALTA
    with pytest.raises(ValidationError):
        parse_priority(10)
    with pytest.raises(ValidationError):
        parse_priority("urgente")

    assert parse_status(TaskStatus.EN_PROGRESO) == TaskStatus.EN_PROGRESO
    assert parse_status(" Completada ") == TaskStatus.COMPLETADA
    with pytest.raises(ValidationError):
        parse_status(None)
    with pytest.raises(ValidationError):
        parse_status("cancelada")


def test_validate_due_date_boundaries() -> None:
    """Valida formato estricto YYYY-MM-DD y rechazo de fechas inválidas."""
    assert validate_due_date(None) is None
    assert validate_due_date("   ") is None
    assert validate_due_date(" 2026-12-01 ") == "2026-12-01"
    with pytest.raises(ValidationError):
        validate_due_date(20261201)
    with pytest.raises(ValidationError):
        validate_due_date("01-12-2026")
    with pytest.raises(ValidationError):
        validate_due_date("2026-02-30")


def test_normalize_tags_boundaries() -> None:
    """Valida limpieza, deduplicación y límites en etiquetas."""
    assert not normalize_tags(None)
    assert normalize_tags([" Backend ", "backend", "", "API"]) == ["Backend", "API"]
    with pytest.raises(ValidationError):
        normalize_tags("no-lista")
    with pytest.raises(ValidationError):
        normalize_tags([123])
    with pytest.raises(ValidationError):
        normalize_tags(["t" * (MAX_TAG_LENGTH + 1)])
    with pytest.raises(ValidationError):
        normalize_tags([f"tag-{i}" for i in range(MAX_TAGS_COUNT + 1)])


def test_normalize_depends_on_boundaries() -> None:
    """Valida deduplicación y tipos de lista de dependencias."""
    assert not normalize_depends_on(None)
    assert normalize_depends_on([" a ", "b", "a"]) == ["a", "b"]
    with pytest.raises(ValidationError):
        normalize_depends_on("a")


def test_task_serialization_roundtrip_and_invalid_dicts() -> None:
    """Verifica to_dict, from_dict y validaciones estructurales de Task."""
    task = Task(
        id="t1",
        title="Escribir pruebas",
        description="Cobertura alta",
        priority=Priority.ALTA,
        status=TaskStatus.COMPLETADA,
        due_date="2026-12-01",
        tags=["qa"],
        depends_on=["t0"],
        created_at="2026-11-29T10:00:00Z",
        updated_at="2026-11-29T10:05:00Z",
        completed_at="2026-11-29T10:05:00Z",
    )
    restored = Task.from_dict(task.to_dict())
    assert restored == task

    pending = Task.from_dict(
        {"id": "t2", "title": "Pendiente", "status": "pendiente", "completed_at": "ignored"}
    )
    assert pending.completed_at is None

    with pytest.raises(ValidationError):
        Task.from_dict(["no-dict"])  # type: ignore[arg-type]
    with pytest.raises(ValidationError):
        Task.from_dict({"id": "t3"})
    with pytest.raises(ValidationError):
        Task.from_dict({"id": "t4", "title": "X", "completed_at": 999})


def test_summary_stats_to_dict() -> None:
    """Verifica la serialización de SummaryStats."""
    stats = SummaryStats(
        total=2,
        by_status={"pendiente": 1, "en_progreso": 0, "completada": 1},
        by_priority={"baja": 0, "media": 1, "alta": 1},
        overdue=1,
        blocked=0,
        completion_rate=50.0,
    )
    assert stats.to_dict()["overdue"] == 1
