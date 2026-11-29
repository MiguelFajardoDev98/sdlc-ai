"""Modelos de dominio, enumeraciones y excepciones para la Lista de Tareas."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from enum import Enum
from typing import Any


class Prioridad(str, Enum):
    """Niveles de prioridad permitidos para una tarea."""

    BAJA = "baja"
    MEDIA = "media"
    ALTA = "alta"


class Estado(str, Enum):
    """Estados posibles de una tarea."""

    PENDIENTE = "pendiente"
    EN_PROGRESO = "en_progreso"
    COMPLETADA = "completada"


class TodoError(Exception):
    """Excepción base de la aplicación de tareas."""

    codigo = "TODO_ERROR"
    status_http = 400


class ValidacionError(TodoError):
    """Error de validación en los datos de entrada."""

    codigo = "VALIDACION_ERROR"
    status_http = 400


class TareaNoEncontradaError(TodoError):
    """Error cuando la tarea solicitada no existe."""

    codigo = "TAREA_NO_ENCONTRADA"
    status_http = 404


class DependenciaCircularError(TodoError):
    """Error cuando se detecta una dependencia circular entre tareas."""

    codigo = "DEPENDENCIA_CIRCULAR"
    status_http = 409


class DependenciaPendienteError(TodoError):
    """Error al intentar completar una tarea con dependencias sin completar."""

    codigo = "DEPENDENCIA_PENDIENTE"
    status_http = 409


def ahora_utc_iso() -> str:
    """Devuelve la marca de tiempo actual en UTC con formato ISO-8601."""
    return datetime.now(timezone.utc).isoformat()


def validar_titulo(titulo: str) -> str:
    """Valida y normaliza el título de la tarea."""
    if not isinstance(titulo, str):
        raise ValidacionError("El título debe ser una cadena de texto.")
    limpio = titulo.strip()
    if not limpio:
        raise ValidacionError("El título de la tarea es obligatorio y no puede estar vacío.")
    if len(limpio) > 200:
        raise ValidacionError("El título no puede superar los 200 caracteres.")
    return limpio


def validar_descripcion(descripcion: str | None) -> str:
    """Normaliza la descripción opcional."""
    if descripcion is None:
        return ""
    if not isinstance(descripcion, str):
        raise ValidacionError("La descripción debe ser una cadena de texto.")
    return descripcion.strip()


def validar_prioridad(prioridad: Prioridad | str) -> Prioridad:
    """Valida y convierte la prioridad a su enumeración."""
    if isinstance(prioridad, Prioridad):
        return prioridad
    if not isinstance(prioridad, str):
        raise ValidacionError("La prioridad debe ser 'baja', 'media' o 'alta'.")
    normalizada = prioridad.strip().lower()
    try:
        return Prioridad(normalizada)
    except ValueError as exc:
        raise ValidacionError(
            f"Prioridad inválida: '{prioridad}'. Valores permitidos: baja, media, alta."
        ) from exc


def validar_estado(estado: Estado | str) -> Estado:
    """Valida y convierte el estado a su enumeración."""
    if isinstance(estado, Estado):
        return estado
    if not isinstance(estado, str):
        raise ValidacionError("El estado debe ser 'pendiente', 'en_progreso' o 'completada'.")
    normalizado = estado.strip().lower()
    try:
        return Estado(normalizado)
    except ValueError as exc:
        raise ValidacionError(
            f"Estado inválido: '{estado}'. Valores permitidos: pendiente, en_progreso, completada."
        ) from exc


def validar_fecha_limite(fecha_limite: str | None) -> str | None:
    """Valida que la fecha límite tenga formato YYYY-MM-DD."""
    if fecha_limite is None:
        return None
    if not isinstance(fecha_limite, str):
        raise ValidacionError("La fecha límite debe tener formato YYYY-MM-DD.")
    limpia = fecha_limite.strip()
    if not limpia:
        return None
    try:
        parsed = datetime.strptime(limpia, "%Y-%m-%d").date()
    except ValueError as exc:
        raise ValidacionError(
            f"Fecha límite inválida: '{fecha_limite}'. Use el formato YYYY-MM-DD."
        ) from exc
    return parsed.isoformat()


def normalizar_lista_cadenas(valores: list[str] | tuple[str, ...] | None, campo: str) -> list[str]:
    """Limpia y elimina duplicados preservando el orden en listas de texto."""
    if valores is None:
        return []
    if not isinstance(valores, (list, tuple)):
        raise ValidacionError(f"El campo '{campo}' debe ser una lista de cadenas.")
    resultado: list[str] = []
    vistos: set[str] = set()
    for item in valores:
        if not isinstance(item, str):
            raise ValidacionError(f"Todos los elementos de '{campo}' deben ser cadenas de texto.")
        limpio = item.strip()
        if limpio and limpio not in vistos:
            vistos.add(limpio)
            resultado.append(limpio)
    return resultado


@dataclass
class Tarea:
    """Representa una tarea individual dentro de la lista de tareas."""

    id: str
    titulo: str
    descripcion: str = ""
    prioridad: Prioridad = Prioridad.MEDIA
    estado: Estado = Estado.PENDIENTE
    fecha_limite: str | None = None
    etiquetas: list[str] = field(default_factory=list)
    dependencias: list[str] = field(default_factory=list)
    creada_en: str = field(default_factory=ahora_utc_iso)
    actualizada_en: str = field(default_factory=ahora_utc_iso)
    completada_en: str | None = None

    def esta_vencida(self, fecha_referencia: date | None = None) -> bool:
        """Indica si la tarea está vencida (no completada y fecha límite pasada)."""
        if self.estado == Estado.COMPLETADA or not self.fecha_limite:
            return False
        hoy = fecha_referencia or date.today()
        return date.fromisoformat(self.fecha_limite) < hoy

    def to_dict(self) -> dict[str, Any]:
        """Serializa la tarea a un diccionario compatible con JSON."""
        return {
            "id": self.id,
            "titulo": self.titulo,
            "descripcion": self.descripcion,
            "prioridad": self.prioridad.value,
            "estado": self.estado.value,
            "fecha_limite": self.fecha_limite,
            "etiquetas": list(self.etiquetas),
            "dependencias": list(self.dependencias),
            "creada_en": self.creada_en,
            "actualizada_en": self.actualizada_en,
            "completada_en": self.completada_en,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Tarea:
        """Reconstruye una instancia de Tarea desde un diccionario JSON."""
        return cls(
            id=str(data["id"]),
            titulo=validar_titulo(data["titulo"]),
            descripcion=validar_descripcion(data.get("descripcion", "")),
            prioridad=validar_prioridad(data.get("prioridad", Prioridad.MEDIA.value)),
            estado=validar_estado(data.get("estado", Estado.PENDIENTE.value)),
            fecha_limite=validar_fecha_limite(data.get("fecha_limite")),
            etiquetas=normalizar_lista_cadenas(data.get("etiquetas", []), "etiquetas"),
            dependencias=normalizar_lista_cadenas(data.get("dependencias", []), "dependencias"),
            creada_en=str(data.get("creada_en") or ahora_utc_iso()),
            actualizada_en=str(data.get("actualizada_en") or ahora_utc_iso()),
            completada_en=data.get("completada_en"),
        )
