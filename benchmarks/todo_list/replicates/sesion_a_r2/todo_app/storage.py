"""Capa de persistencia en archivo JSON con escritura atómica."""

from __future__ import annotations

import json
import os
import tempfile
import threading
from pathlib import Path

from todo_app.models import Tarea, TodoError


class RepositorioJSON:
    """Administra la lectura y escritura de tareas en un archivo JSON."""

    def __init__(self, ruta_archivo: str | Path) -> None:
        self.ruta_archivo = Path(ruta_archivo)
        self._lock = threading.RLock()
        self.ruta_archivo.parent.mkdir(parents=True, exist_ok=True)
        if not self.ruta_archivo.exists():
            self.guardar_todas({})

    def cargar_todas(self) -> dict[str, Tarea]:
        """Carga todas las tareas desde el archivo JSON."""
        with self._lock:
            if not self.ruta_archivo.exists():
                return {}
            try:
                contenido = self.ruta_archivo.read_text(encoding="utf-8").strip()
                if not contenido:
                    return {}
                crudo = json.loads(contenido)
            except json.JSONDecodeError as exc:
                raise TodoError(
                    f"El archivo de persistencia '{self.ruta_archivo}' contiene JSON inválido."
                ) from exc

            lista_cruda = crudo.get("tareas", []) if isinstance(crudo, dict) else crudo
            if not isinstance(lista_cruda, list):
                raise TodoError("Formato de almacenamiento inválido en el archivo JSON.")

            tareas: dict[str, Tarea] = {}
            for item in lista_cruda:
                tarea = Tarea.from_dict(item)
                tareas[tarea.id] = tarea
            return tareas

    def guardar_todas(self, tareas: dict[str, Tarea]) -> None:
        """Guarda todas las tareas en el archivo JSON de manera atómica."""
        with self._lock:
            payload = {
                "version": 1,
                "tareas": [t.to_dict() for t in tareas.values()],
            }
            serializado = json.dumps(payload, ensure_ascii=False, indent=2)
            directorio = self.ruta_archivo.parent
            fd, ruta_temporal = tempfile.mkstemp(
                prefix=".tmp_tareas_", suffix=".json", dir=str(directorio)
            )
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as archivo_tmp:
                    archivo_tmp.write(serializado)
                    archivo_tmp.flush()
                    os.fsync(archivo_tmp.fileno())
                os.replace(ruta_temporal, self.ruta_archivo)
            except Exception:
                if os.path.exists(ruta_temporal):
                    os.unlink(ruta_temporal)
                raise
