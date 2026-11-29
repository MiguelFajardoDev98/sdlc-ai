"""Repositorio de persistencia JSON atómica y segura para tareas."""

from __future__ import annotations

import json
import os
from pathlib import Path
import tempfile
import threading
from typing import Protocol

from todo_list.exceptions import StorageError, TaskNotFoundError, ValidationError
from todo_list.models import Task

SCHEMA_VERSION = 1


class TaskRepository(Protocol):
    """Contrato abstracto del repositorio de tareas."""

    def list_tasks(self) -> list[Task]:
        """Retorna todas las tareas almacenadas."""

    def get_task(self, task_id: str) -> Task | None:
        """Retorna una tarea por su identificador o None si no existe."""

    def create_task(self, task: Task) -> Task:
        """Persiste una nueva tarea y la retorna."""

    def update_task(self, task: Task) -> Task:
        """Actualiza una tarea existente y la retorna."""

    def delete_task(self, task_id: str) -> bool:
        """Elimina una tarea por su identificador; retorna True si existía."""

    def replace_all(self, tasks: list[Task]) -> None:
        """Reemplaza atómicamente la colección completa de tareas."""


class JsonTaskRepository:
    """Implementación de TaskRepository respaldada por archivo JSON atómico."""

    def __init__(self, file_path: Path | str) -> None:
        """Inicializa el repositorio indicando la ruta del archivo JSON."""
        self._file_path = Path(file_path)
        self._lock = threading.RLock()

    @property
    def file_path(self) -> Path:
        """Retorna la ruta configurada del archivo de persistencia."""
        return self._file_path

    def _read_tasks_unlocked(self) -> list[Task]:
        """Lee y valida las tareas desde el archivo JSON sin adquirir lock."""
        if not self._file_path.exists():
            return []
        try:
            raw_text = self._file_path.read_text(encoding="utf-8")
            payload = json.loads(raw_text)
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise StorageError(
                f"No fue posible leer el archivo JSON de tareas: {exc}",
                details={"file_path": str(self._file_path)},
            ) from exc

        if not isinstance(payload, dict) or payload.get("version") != SCHEMA_VERSION:
            raise StorageError(
                "El archivo JSON de tareas tiene una estructura o versión incompatible.",
                details={"file_path": str(self._file_path)},
            )
        raw_tasks = payload.get("tasks")
        if not isinstance(raw_tasks, list):
            raise StorageError(
                "El campo 'tasks' del archivo JSON debe ser una lista.",
                details={"file_path": str(self._file_path)},
            )

        tasks: list[Task] = []
        for item in raw_tasks:
            if not isinstance(item, dict):
                raise StorageError("Cada entrada de 'tasks' debe ser un objeto JSON.")
            try:
                tasks.append(Task.from_dict(item))
            except ValidationError as exc:
                raise StorageError(
                    f"Registro de tarea corrupto en almacenamiento: {exc.message}",
                    details={"file_path": str(self._file_path)},
                ) from exc
        return tasks

    def _write_tasks_unlocked(self, tasks: list[Task]) -> None:
        """Persiste atómicamente la lista de tareas mediante archivo temporal."""
        parent_dir = self._file_path.parent
        parent_dir.mkdir(parents=True, exist_ok=True)
        payload = {
            "version": SCHEMA_VERSION,
            "tasks": [task.to_dict() for task in tasks],
        }
        serialized = json.dumps(payload, ensure_ascii=False, indent=2)
        tmp_path: str | None = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                dir=parent_dir,
                prefix=".tasks_",
                suffix=".tmp",
                delete=False,
            ) as tmp_file:
                tmp_path = tmp_file.name
                tmp_file.write(serialized)
                tmp_file.flush()
                os.fsync(tmp_file.fileno())
            os.replace(tmp_path, self._file_path)
        except OSError as exc:
            if tmp_path is not None and os.path.exists(tmp_path):
                os.unlink(tmp_path)
            raise StorageError(
                f"Error al guardar el archivo JSON de tareas: {exc}",
                details={"file_path": str(self._file_path)},
            ) from exc

    def list_tasks(self) -> list[Task]:
        """Retorna todas las tareas almacenadas ordenadas por creación e id."""
        with self._lock:
            tasks = self._read_tasks_unlocked()
            tasks.sort(key=lambda task: (task.created_at, task.id))
            return tasks

    def get_task(self, task_id: str) -> Task | None:
        """Busca una tarea por identificador y retorna None si no existe."""
        with self._lock:
            for task in self._read_tasks_unlocked():
                if task.id == task_id:
                    return task
            return None

    def create_task(self, task: Task) -> Task:
        """Agrega una nueva tarea verificando unicidad de identificador."""
        with self._lock:
            tasks = self._read_tasks_unlocked()
            if any(existing.id == task.id for existing in tasks):
                raise StorageError(
                    f"Ya existe una tarea registrada con el id '{task.id}'.",
                    details={"task_id": task.id},
                )
            tasks.append(task)
            self._write_tasks_unlocked(tasks)
            return task

    def update_task(self, task: Task) -> Task:
        """Reemplaza una tarea existente identificada por su id."""
        with self._lock:
            tasks = self._read_tasks_unlocked()
            for index, existing in enumerate(tasks):
                if existing.id == task.id:
                    tasks[index] = task
                    self._write_tasks_unlocked(tasks)
                    return task
            raise TaskNotFoundError(
                f"No existe una tarea con el identificador '{task.id}'.",
                details={"task_id": task.id},
            )

    def delete_task(self, task_id: str) -> bool:
        """Elimina una tarea por identificador; retorna True si fue eliminada."""
        with self._lock:
            tasks = self._read_tasks_unlocked()
            remaining = [task for task in tasks if task.id != task_id]
            if len(remaining) == len(tasks):
                return False
            self._write_tasks_unlocked(remaining)
            return True

    def replace_all(self, tasks: list[Task]) -> None:
        """Sobrescribe atómicamente toda la colección de tareas."""
        with self._lock:
            self._write_tasks_unlocked(tasks)
