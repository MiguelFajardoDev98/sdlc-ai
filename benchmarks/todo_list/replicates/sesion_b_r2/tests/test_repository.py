"""Pruebas unitarias para la capa de persistencia JSON."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from todo_list.models import Priority, StorageError, Task, TaskStatus
from todo_list.repository import JsonTaskRepository


def _make_task(task_id: str, title: str = "Tarea") -> Task:
    """Construye una entidad Task mínima para pruebas de repositorio."""
    return Task(
        id=task_id,
        title=title,
        priority=Priority.MEDIA,
        status=TaskStatus.PENDIENTE,
        created_at="2026-11-29T10:00:00Z",
        updated_at="2026-11-29T10:00:00Z",
    )


def test_repository_starts_empty_when_file_missing(repo: JsonTaskRepository) -> None:
    """Verifica que un archivo inexistente retorna lista vacía sin crear archivo aún."""
    assert repo.list_all() == []
    assert repo.get_by_id("no-existe") is None
    assert repo.delete("no-existe") is False


def test_repository_save_get_update_and_delete(tmp_path: Path) -> None:
    """Verifica ciclo completo de persistencia y recarga desde disco."""
    data_file = tmp_path / "nested" / "tasks.json"
    repo = JsonTaskRepository(data_file)
    assert repo.file_path == data_file

    t1 = _make_task("t1", "Primera")
    saved = repo.save(t1)
    saved.title = "Mutación externa"
    assert repo.get_by_id("t1") is not None
    assert repo.get_by_id("t1").title == "Primera"  # type: ignore[union-attr]

    t1_updated = _make_task("t1", "Primera editada")
    repo.save(t1_updated)
    assert len(repo.list_all()) == 1
    assert repo.list_all()[0].title == "Primera editada"

    reloaded = JsonTaskRepository(data_file)
    assert reloaded.get_by_id("t1").title == "Primera editada"  # type: ignore[union-attr]

    assert repo.delete("t1") is True
    assert repo.list_all() == []


def test_repository_save_all(repo: JsonTaskRepository) -> None:
    """Verifica reemplazo atómico de colección completa."""
    repo.save_all([_make_task("a", "A"), _make_task("b", "B")])
    ids = [item.id for item in repo.list_all()]
    assert ids == ["a", "b"]


def test_repository_handles_empty_whitespace_and_corrupt_json(tmp_path: Path) -> None:
    """Valida manejo de archivo vacío y errores ante JSON corrupto o inválido."""
    data_file = tmp_path / "tasks.json"
    repo = JsonTaskRepository(data_file)

    data_file.write_text("   \n", encoding="utf-8")
    assert repo.list_all() == []

    data_file.write_text("{corrupto", encoding="utf-8")
    with pytest.raises(StorageError):
        repo.list_all()

    data_file.write_text(json.dumps({"wrong": []}), encoding="utf-8")
    with pytest.raises(StorageError):
        repo.list_all()

    data_file.write_text(json.dumps({"tasks": [{"id": "bad"}]}), encoding="utf-8")
    with pytest.raises(StorageError):
        repo.list_all()


def test_repository_raises_storage_error_on_os_failures(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verifica traducción de OSError en lectura y escritura a StorageError."""
    directory_as_file = tmp_path / "dir_path"
    directory_as_file.mkdir()
    bad_repo = JsonTaskRepository(directory_as_file)
    with pytest.raises(StorageError):
        bad_repo.list_all()

    data_file = tmp_path / "write_fail.json"
    repo = JsonTaskRepository(data_file)

    def _fail_replace(_src: str | Path, _dst: str | Path) -> None:
        raise OSError("disco lleno")

    monkeypatch.setattr("todo_list.repository.os.replace", _fail_replace)
    with pytest.raises(StorageError):
        repo.save(_make_task("x"))
