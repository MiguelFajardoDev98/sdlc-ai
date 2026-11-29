"""Pruebas unitarias para la persistencia JSON atómica del repositorio."""

import json
from pathlib import Path
import threading

import pytest

from todo_list.exceptions import StorageError, TaskNotFoundError
from todo_list.models import Task
from todo_list.repository import JsonTaskRepository


def _sample_task(task_id: str, title: str = "Tarea prueba") -> Task:
    """Construye una instancia válida de Task para pruebas de repositorio."""
    return Task(
        id=task_id,
        title=title,
        description="Descripción",
        priority="media",
        status="pendiente",
        due_date="2026-12-10",
        tags=["core"],
        depends_on=[],
        created_at="2026-11-29T10:00:00Z",
        updated_at="2026-11-29T10:00:00Z",
        completed_at=None,
    )


def test_repository_crud_and_persistence(tmp_path: Path) -> None:
    """Verifica creación, lectura, actualización, borrado y recarga desde disco."""
    db_file = tmp_path / "nested" / "tasks.json"
    repo = JsonTaskRepository(db_file)
    assert repo.file_path == db_file
    assert not repo.list_tasks()
    assert repo.get_task("missing") is None

    task = _sample_task("id-1", "Inicial")
    repo.create_task(task)

    reloaded = JsonTaskRepository(db_file)
    loaded_task = reloaded.get_task("id-1")
    assert loaded_task is not None
    assert loaded_task.title == "Inicial"

    updated = _sample_task("id-1", "Modificada")
    reloaded.update_task(updated)
    assert reloaded.get_task("id-1").title == "Modificada"

    assert reloaded.delete_task("inexistente") is False
    assert reloaded.delete_task("id-1") is True
    assert not reloaded.list_tasks()


def test_repository_errors_on_duplicate_missing_or_corrupt(tmp_path: Path) -> None:
    """Verifica manejo seguro ante duplicados, faltantes y archivos corruptos."""
    db_file = tmp_path / "tasks.json"
    repo = JsonTaskRepository(db_file)
    task = _sample_task("dup-1")
    repo.create_task(task)

    with pytest.raises(StorageError):
        repo.create_task(task)
    with pytest.raises(TaskNotFoundError):
        repo.update_task(_sample_task("no-existe"))

    db_file.write_text("{json inválido", encoding="utf-8")
    with pytest.raises(StorageError):
        repo.list_tasks()

    db_file.write_text(json.dumps({"version": 99, "tasks": []}), encoding="utf-8")
    with pytest.raises(StorageError):
        repo.list_tasks()

    db_file.write_text(json.dumps({"version": 1, "tasks": "bad"}), encoding="utf-8")
    with pytest.raises(StorageError):
        repo.list_tasks()

    db_file.write_text(json.dumps({"version": 1, "tasks": ["bad-item"]}), encoding="utf-8")
    with pytest.raises(StorageError):
        repo.list_tasks()

    db_file.write_text(json.dumps({"version": 1, "tasks": [{"id": "x"}]}), encoding="utf-8")
    with pytest.raises(StorageError):
        repo.list_tasks()


def test_repository_replace_all_and_concurrency(tmp_path: Path) -> None:
    """Verifica replace_all y consistencia bajo escrituras concurrentes."""
    db_file = tmp_path / "concurrent.json"
    repo = JsonTaskRepository(db_file)

    errors: list[Exception] = []

    def worker(idx: int) -> None:
        try:
            repo.create_task(_sample_task(f"task-{idx:02d}", f"Tarea {idx}"))
        except Exception as exc:  # pylint: disable=broad-exception-caught
            errors.append(exc)

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(10)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert not errors
    assert len(repo.list_tasks()) == 10

    repo.replace_all([_sample_task("only-1")])
    assert [item.id for item in repo.list_tasks()] == ["only-1"]
