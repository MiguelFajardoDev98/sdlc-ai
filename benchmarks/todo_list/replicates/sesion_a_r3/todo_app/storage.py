"""Persistencia en archivo JSON para las tareas."""

from __future__ import annotations

import json
import os
import tempfile
import threading
from pathlib import Path

from .models import Task


class JsonTaskRepository:
    """Repositorio de tareas respaldado por un archivo JSON con escritura atómica."""

    def __init__(self, file_path: str | Path) -> None:
        self.file_path = Path(file_path)
        self._lock = threading.RLock()
        self._ensure_storage_exists()

    def _ensure_storage_exists(self) -> None:
        """Crea el directorio padre y el archivo JSON inicial si no existen."""
        with self._lock:
            self.file_path.parent.mkdir(parents=True, exist_ok=True)
            if not self.file_path.exists():
                self._write_payload({"tasks": []})

    def load_all(self) -> list[Task]:
        """Carga y deserializa todas las tareas almacenadas en el archivo JSON."""
        with self._lock:
            self._ensure_storage_exists()
            raw = self.file_path.read_text(encoding="utf-8").strip()
            if not raw:
                return []
            payload = json.loads(raw)
            if isinstance(payload, list):
                items = payload
            elif isinstance(payload, dict):
                items = payload.get("tasks", [])
            else:
                raise ValueError("Formato inválido en el archivo JSON de tareas.")
            return [Task.from_dict(item) for item in items]

    def save_all(self, tasks: list[Task]) -> None:
        """Guarda de forma atómica todas las tareas en el archivo JSON."""
        with self._lock:
            self.file_path.parent.mkdir(parents=True, exist_ok=True)
            payload = {"tasks": [task.to_dict() for task in tasks]}
            self._write_payload(payload)

    def _write_payload(self, payload: dict[str, object]) -> None:
        """Escribe el diccionario JSON usando un archivo temporal y reemplazo atómico."""
        fd, temp_name = tempfile.mkstemp(
            dir=str(self.file_path.parent),
            prefix=f".{self.file_path.stem}_",
            suffix=".tmp",
        )
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as tmp_file:
                json.dump(payload, tmp_file, ensure_ascii=False, indent=2)
                tmp_file.write("\n")
            os.replace(temp_name, self.file_path)
        except Exception:
            if os.path.exists(temp_name):
                os.unlink(temp_name)
            raise
