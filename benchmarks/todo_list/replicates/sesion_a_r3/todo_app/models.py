"""Modelos de datos y funciones de validación para las tareas."""

from __future__ import annotations

import re
import uuid
from dataclasses import asdict, dataclass, field
from datetime import date, datetime, timezone
from typing import Any

from .exceptions import ValidationError

PRIORIDADES: tuple[str, ...] = ("baja", "media", "alta")
ESTADOS: tuple[str, ...] = ("pendiente", "en_progreso", "completada")
_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def utc_now_iso() -> str:
    """Devuelve la marca de tiempo actual en UTC en formato ISO 8601."""
    return datetime.now(timezone.utc).isoformat()


def validate_titulo(titulo: Any) -> str:
    """Valida que el título sea un texto no vacío."""
    if not isinstance(titulo, str):
        raise ValidationError("El título debe ser una cadena de texto.")
    limpio = titulo.strip()
    if not limpio:
        raise ValidationError("El título de la tarea no puede estar vacío.")
    return limpio


def validate_descripcion(descripcion: Any) -> str:
    """Normaliza y valida la descripción opcional."""
    if descripcion is None:
        return ""
    if not isinstance(descripcion, str):
        raise ValidationError("La descripción debe ser una cadena de texto.")
    return descripcion.strip()


def validate_prioridad(prioridad: Any) -> str:
    """Valida que la prioridad sea una de las permitidas."""
    if not isinstance(prioridad, str) or prioridad not in PRIORIDADES:
        permitidas = ", ".join(PRIORIDADES)
        raise ValidationError(f"Prioridad inválida. Valores permitidos: {permitidas}.")
    return prioridad


def validate_estado(estado: Any) -> str:
    """Valida que el estado sea uno de los permitidos."""
    if not isinstance(estado, str) or estado not in ESTADOS:
        permitidos = ", ".join(ESTADOS)
        raise ValidationError(f"Estado inválido. Valores permitidos: {permitidos}.")
    return estado


def validate_fecha_limite(fecha_limite: Any) -> str | None:
    """Valida que la fecha límite tenga formato YYYY-MM-DD válido o sea None."""
    if fecha_limite is None:
        return None
    if not isinstance(fecha_limite, str):
        raise ValidationError("La fecha límite debe tener formato YYYY-MM-DD.")
    limpia = fecha_limite.strip()
    if not limpia:
        return None
    if not _DATE_RE.match(limpia):
        raise ValidationError("La fecha límite debe cumplir el formato YYYY-MM-DD.")
    try:
        date.fromisoformat(limpia)
    except ValueError as exc:
        raise ValidationError("La fecha límite no es una fecha de calendario válida.") from exc
    return limpia


def normalize_string_list(items: Any, field_name: str) -> list[str]:
    """Normaliza una lista de cadenas eliminando duplicados y vacíos."""
    if items is None:
        return []
    if not isinstance(items, list):
        raise ValidationError(f"El campo '{field_name}' debe ser una lista.")
    resultado: list[str] = []
    vistos: set[str] = set()
    for item in items:
        if not isinstance(item, str):
            raise ValidationError(f"Todos los elementos de '{field_name}' deben ser texto.")
        limpio = item.strip()
        if limpio and limpio not in vistos:
            vistos.add(limpio)
            resultado.append(limpio)
    return resultado


@dataclass
class Task:
    """Representa una tarea dentro de la aplicación."""

    titulo: str
    descripcion: str = ""
    prioridad: str = "media"
    estado: str = "pendiente"
    fecha_limite: str | None = None
    etiquetas: list[str] = field(default_factory=list)
    dependencias: list[str] = field(default_factory=list)
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    creada_en: str = field(default_factory=utc_now_iso)
    actualizada_en: str = field(default_factory=utc_now_iso)
    completada_en: str | None = None

    def is_overdue(self, reference_date: date | None = None) -> bool:
        """Indica si la tarea está vencida respecto a la fecha de referencia."""
        if self.estado == "completada" or not self.fecha_limite:
            return False
        hoy = reference_date or date.today()
        return date.fromisoformat(self.fecha_limite) < hoy

    def to_dict(self) -> dict[str, Any]:
        """Serializa la tarea a un diccionario compatible con JSON."""
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Task:
        """Construye una instancia de Task validando sus campos desde un diccionario."""
        if not isinstance(data, dict):
            raise ValidationError("Los datos de la tarea deben ser un objeto.")
        task_id = data.get("id")
        if not isinstance(task_id, str) or not task_id.strip():
            task_id = str(uuid.uuid4())
        ahora = utc_now_iso()
        return cls(
            id=task_id.strip(),
            titulo=validate_titulo(data.get("titulo")),
            descripcion=validate_descripcion(data.get("descripcion", "")),
            prioridad=validate_prioridad(data.get("prioridad", "media")),
            estado=validate_estado(data.get("estado", "pendiente")),
            fecha_limite=validate_fecha_limite(data.get("fecha_limite")),
            etiquetas=normalize_string_list(data.get("etiquetas", []), "etiquetas"),
            dependencias=normalize_string_list(data.get("dependencias", []), "dependencias"),
            creada_en=str(data.get("creada_en") or ahora),
            actualizada_en=str(data.get("actualizada_en") or ahora),
            completada_en=data.get("completada_en"),
        )
