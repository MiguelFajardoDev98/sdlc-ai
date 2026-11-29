"""Capa de repositorio y persistencia atómica en archivo JSON."""

from __future__ import annotations

import json
import os
from pathlib import Path
import tempfile
import threading
from typing import Any, Protocol

from todo_list.models import StorageError, Task, TodoError

SCHEMA_VERSION = 1


def _clone_task(task: Task) -> Task:
    """Crea una copia defensiva independiente de una entidad Task."""
    return Task(
        id=task.id,
        title=task.title,
        description=task.description,
        priority=task.priority,
        status=task.status,
        due_date=task.due_date,
        tags=list(task.tags),
        depends_on=list(task.depends_on),
        created_at=task.created_at,
        updated_at=task.updated_at,
        completed_at=task.completed_at,
    )


class TaskRepository(Protocol):
    """Contrato abstracto para la persistencia de tareas."""

    def list_all(self) -> list[Task]:
        """Retorna todas las tareas almacenadas."""

    def get_by_id(self, task_id: str) -> Task | None:
        """Busca una tarea por su identificador."""

    def save(self, task: Task) -> Task:
        """Crea o actualiza una tarea en el almacenamiento."""

    def save_all(self, tasks: list[Task]) -> None:
        """Reemplaza la colección completa de tareas almacenadas."""

    def delete(self, task_id: str) -> bool:
        """Elimina una tarea por su identificador; retorna True si existía."""


class JsonTaskRepository:
    """Repositorio de tareas respaldado por un archivo JSON con escritura atómica."""

    def __init__(self, file_path: Path | str) -> None:
        """Inicializa el repositorio apuntando a la ruta del archivo JSON."""
        self._file_path = Path(file_path)
        self._lock = threading.RLock()

    @property
    def file_path(self) -> Path:
        """Retorna la ruta del archivo JSON configurado."""
        return self._file_path

    def list_all(self) -> list[Task]:
        """Lee y retorna copias de todas las tareas almacenadas en disco."""
        with self._lock:
            return [_clone_task(task) for task in self._read_tasks()]

    def get_by_id(self, task_id: str) -> Task | None:
        """Retorna una copia de la tarea con el ID dado o None si no existe."""
        with self._lock:
            for task in self._read_tasks():
                if task.id == task_id:
                    return _clone_task(task)
            return None

    def save(self, task: Task) -> Task:
        """Inserta o actualiza una tarea y persiste el archivo JSON."""
        with self._lock:
            tasks = self._read_tasks()
            stored = _clone_task(task)
            replaced = False
            for idx, existing in enumerate(tasks):
                if existing.id == stored.id:
                    tasks[idx] = stored
                    replaced = True
                    break
            if not replaced:
                tasks.append(stored)
            self._write_tasks(tasks)
            return _clone_task(stored)

    def save_all(self, tasks: list[Task]) -> None:
        """Persiste atómicamente la lista completa de tareas proporcionada."""
        with self._lock:
            clones = [_clone_task(task) for task in tasks]
            self._write_tasks(clones)

    def delete(self, task_id: str) -> bool:
        """Elimina la tarea con el ID especificado; retorna True si fue eliminada."""
        with self._lock:
            tasks = self._read_tasks()
            filtered = [task for task in tasks if task.id != task_id]
            if len(filtered) == len(tasks):
                return False
            self._write_tasks(filtered)
            return True

    def _read_tasks(self) -> list[Task]:
        """Carga y valida las tareas desde el archivo JSON."""
        if not self._file_path.exists():
            return []
        try:
            raw_text = self._file_path.read_text(encoding="utf-8")
        except OSError as exc:
            raise StorageError(
                f"No se pudo leer el archivo de tareas '{self._file_path}': {exc}"
            ) from exc

        if not raw_text.strip():
            return []

        try:
            payload: Any = json.loads(raw_text)
        except json.JSONDecodeError as exc:
            raise StorageError(
                f"El archivo JSON '{self._file_path}' está corrupto o mal formado."
            ) from exc

        if not isinstance(payload, dict) or not isinstance(payload.get("tasks"), list):
            raise StorageError(
                "Estructura JSON inválida: se esperaba un objeto con la lista 'tasks'."
            )

        tasks: list[Task] = []
        for item in payload["tasks"]:
            try:
                tasks.append(Task.from_dict(item))
            except TodoError as exc:
                raise StorageError(
                    f"Registro de tarea inválido en '{self._file_path}': {exc.message}"
                ) from exc
        return tasks

    def _write_tasks(self, tasks: list[Task]) -> None:
        """Escribe atómicamente la lista de tareas al archivo JSON en UTF-8."""
        payload = {
            "version": SCHEMA_VERSION,
            "tasks": [task.to_dict() for task in tasks],
        }
        try:
            self._file_path.parent.mkdir(parents=True, exist_ok=True)
            serialized = json.dumps(payload, indent=2, ensure_ascii=False)
            tmp_path: str | None = None
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                dir=str(self._file_path.parent),
                prefix=".tasks_",
                suffix=".tmp",
                delete=False,
            ) as tmp_file:
                tmp_path = tmp_file.name
                tmp_file.write(serialized)
                tmp_file.write("\n")
                tmp_file.flush()
                os.fsync(tmp_file.fileno())
            os.replace(tmp_path, self._file_path)
        except OSError as exc:
            if "tmp_path" in locals() and tmp_path and os.path.exists(tmp_path):
                try:
                    os.unlink(tmp_path)
                except OSError:
                    pass
            raise StorageError(
                f"Error al guardar el archivo de tareas '{self._file_path}': {exc}"
            ) from exc
