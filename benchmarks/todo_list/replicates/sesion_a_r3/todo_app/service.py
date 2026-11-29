"""Lógica de negocio y API de servicio para la gestión de tareas."""

from __future__ import annotations

import threading
from datetime import date
from typing import Any

from .exceptions import (
    CircularDependencyError,
    DependencyBlockedError,
    TaskNotFoundError,
    ValidationError,
)
from .models import (
    ESTADOS,
    PRIORIDADES,
    Task,
    normalize_string_list,
    utc_now_iso,
    validate_descripcion,
    validate_estado,
    validate_fecha_limite,
    validate_prioridad,
    validate_titulo,
)
from .storage import JsonTaskRepository

_UPDATABLE_FIELDS = frozenset(
    {
        "titulo",
        "descripcion",
        "prioridad",
        "estado",
        "fecha_limite",
        "etiquetas",
        "dependencias",
    }
)


class TaskService:
    """Servicio principal para crear, consultar, actualizar, completar y eliminar tareas."""

    def __init__(self, repository: JsonTaskRepository) -> None:
        self.repository = repository
        self._lock = threading.RLock()

    def _load_index(self) -> tuple[list[Task], dict[str, Task]]:
        tasks = self.repository.load_all()
        return tasks, {task.id: task for task in tasks}

    def _validate_dependencies(
        self,
        task_id: str,
        dependencias: list[str],
        tasks_by_id: dict[str, Task],
    ) -> None:
        """Verifica existencia de dependencias y ausencia de ciclos."""
        for dep_id in dependencias:
            if dep_id == task_id:
                raise CircularDependencyError("Una tarea no puede depender de sí misma.")
            if dep_id not in tasks_by_id:
                raise ValidationError(f"La tarea previa '{dep_id}' no existe.")

        # Búsqueda en profundidad desde las dependencias propuestas para evitar ciclos hacia task_id.
        visitados: set[str] = set()
        pila = list(dependencias)
        while pila:
            actual_id = pila.pop()
            if actual_id == task_id:
                raise CircularDependencyError(
                    "Las dependencias seleccionadas generan una dependencia circular."
                )
            if actual_id in visitados:
                continue
            visitados.add(actual_id)
            actual_task = tasks_by_id.get(actual_id)
            if actual_task:
                pila.extend(actual_task.dependencias)

    def _get_blocking_dependencies(
        self,
        dependencias: list[str],
        tasks_by_id: dict[str, Task],
    ) -> list[Task]:
        """Devuelve las tareas previas que aún no están completadas."""
        bloqueantes: list[Task] = []
        for dep_id in dependencias:
            dep_task = tasks_by_id.get(dep_id)
            if dep_task is not None and dep_task.estado != "completada":
                bloqueantes.append(dep_task)
        return bloqueantes

    def _ensure_dependencies_completed(
        self,
        dependencias: list[str],
        tasks_by_id: dict[str, Task],
    ) -> None:
        """Impide completar una tarea si tiene dependencias sin completar."""
        bloqueantes = self._get_blocking_dependencies(dependencias, tasks_by_id)
        if bloqueantes:
            nombres = ", ".join(f"'{t.titulo}'" for t in bloqueantes)
            raise DependencyBlockedError(
                f"No se puede completar la tarea porque depende de tareas sin completar: {nombres}."
            )

    def crear_tarea(
        self,
        titulo: str,
        descripcion: str = "",
        prioridad: str = "media",
        estado: str = "pendiente",
        fecha_limite: str | None = None,
        etiquetas: list[str] | None = None,
        dependencias: list[str] | None = None,
    ) -> Task:
        """Crea y persiste una nueva tarea validando campos y dependencias."""
        with self._lock:
            tasks, tasks_by_id = self._load_index()
            deps_limpias = normalize_string_list(dependencias or [], "dependencias")
            estado_valido = validate_estado(estado)
            ahora = utc_now_iso()
            nueva = Task(
                titulo=validate_titulo(titulo),
                descripcion=validate_descripcion(descripcion),
                prioridad=validate_prioridad(prioridad),
                estado=estado_valido,
                fecha_limite=validate_fecha_limite(fecha_limite),
                etiquetas=normalize_string_list(etiquetas or [], "etiquetas"),
                dependencias=deps_limpias,
                creada_en=ahora,
                actualizada_en=ahora,
                completada_en=ahora if estado_valido == "completada" else None,
            )
            self._validate_dependencies(nueva.id, nueva.dependencias, tasks_by_id)
            if nueva.estado == "completada":
                self._ensure_dependencies_completed(nueva.dependencias, tasks_by_id)

            tasks.append(nueva)
            self.repository.save_all(tasks)
            return nueva

    def listar_tareas(
        self,
        estado: str | None = None,
        prioridad: str | None = None,
        busqueda: str | None = None,
        etiqueta: str | None = None,
        solo_vencidas: bool = False,
    ) -> list[Task]:
        """Lista tareas aplicando filtros opcionales de estado, prioridad, etiqueta y búsqueda."""
        with self._lock:
            tasks, _ = self._load_index()

        estado_filtro = validate_estado(estado) if estado else None
        prioridad_filtro = validate_prioridad(prioridad) if prioridad else None
        texto_filtro = busqueda.strip().lower() if isinstance(busqueda, str) and busqueda.strip() else None
        etiqueta_filtro = etiqueta.strip().lower() if isinstance(etiqueta, str) and etiqueta.strip() else None
        hoy = date.today()

        resultado: list[Task] = []
        for task in tasks:
            if estado_filtro and task.estado != estado_filtro:
                continue
            if prioridad_filtro and task.prioridad != prioridad_filtro:
                continue
            if etiqueta_filtro and not any(tag.lower() == etiqueta_filtro for tag in task.etiquetas):
                continue
            if solo_vencidas and not task.is_overdue(hoy):
                continue
            if texto_filtro:
                contenido = " ".join(
                    [task.titulo, task.descripcion, " ".join(task.etiquetas)]
                ).lower()
                if texto_filtro not in contenido:
                    continue
            resultado.append(task)
        return resultado

    def obtener_tarea(self, task_id: str) -> Task:
        """Obtiene una tarea por su identificador o lanza TaskNotFoundError."""
        with self._lock:
            _, tasks_by_id = self._load_index()
        task = tasks_by_id.get(task_id)
        if task is None:
            raise TaskNotFoundError(f"No existe una tarea con el ID '{task_id}'.")
        return task

    def actualizar_tarea(self, task_id: str, **cambios: Any) -> Task:
        """Actualiza los campos permitidos de una tarea existente."""
        desconocidos = set(cambios) - _UPDATABLE_FIELDS
        if desconocidos:
            lista = ", ".join(sorted(desconocidos))
            raise ValidationError(f"Campos no válidos para actualización: {lista}.")

        with self._lock:
            tasks, tasks_by_id = self._load_index()
            task = tasks_by_id.get(task_id)
            if task is None:
                raise TaskNotFoundError(f"No existe una tarea con el ID '{task_id}'.")

            nuevo_titulo = validate_titulo(cambios["titulo"]) if "titulo" in cambios else task.titulo
            nueva_desc = (
                validate_descripcion(cambios["descripcion"])
                if "descripcion" in cambios
                else task.descripcion
            )
            nueva_prioridad = (
                validate_prioridad(cambios["prioridad"])
                if "prioridad" in cambios
                else task.prioridad
            )
            nuevo_estado = (
                validate_estado(cambios["estado"])
                if "estado" in cambios
                else task.estado
            )
            nueva_fecha = (
                validate_fecha_limite(cambios["fecha_limite"])
                if "fecha_limite" in cambios
                else task.fecha_limite
            )
            nuevas_etiquetas = (
                normalize_string_list(cambios["etiquetas"], "etiquetas")
                if "etiquetas" in cambios
                else list(task.etiquetas)
            )
            nuevas_deps = (
                normalize_string_list(cambios["dependencias"], "dependencias")
                if "dependencias" in cambios
                else list(task.dependencias)
            )

            self._validate_dependencies(task.id, nuevas_deps, tasks_by_id)
            if nuevo_estado == "completada":
                self._ensure_dependencies_completed(nuevas_deps, tasks_by_id)

            ahora = utc_now_iso()
            task.titulo = nuevo_titulo
            task.descripcion = nueva_desc
            task.prioridad = nueva_prioridad
            task.estado = nuevo_estado
            task.fecha_limite = nueva_fecha
            task.etiquetas = nuevas_etiquetas
            task.dependencias = nuevas_deps
            task.actualizada_en = ahora
            if nuevo_estado == "completada":
                task.completada_en = task.completada_en or ahora
            else:
                task.completada_en = None

            self.repository.save_all(tasks)
            return task

    def completar_tarea(self, task_id: str) -> Task:
        """Marca una tarea como completada si todas sus dependencias previas están completadas."""
        return self.actualizar_tarea(task_id, estado="completada")

    def eliminar_tarea(self, task_id: str) -> Task:
        """Elimina una tarea y limpia su referencia en las dependencias de otras tareas."""
        with self._lock:
            tasks, tasks_by_id = self._load_index()
            eliminada = tasks_by_id.get(task_id)
            if eliminada is None:
                raise TaskNotFoundError(f"No existe una tarea con el ID '{task_id}'.")

            restantes: list[Task] = []
            ahora = utc_now_iso()
            for task in tasks:
                if task.id == task_id:
                    continue
                if task_id in task.dependencias:
                    task.dependencias = [dep for dep in task.dependencias if dep != task_id]
                    task.actualizada_en = ahora
                restantes.append(task)

            self.repository.save_all(restantes)
            return eliminada

    def obtener_resumen(self, fecha_referencia: date | None = None) -> dict[str, Any]:
        """Calcula estadísticas generales, por estado, prioridad, bloqueadas y vencidas."""
        with self._lock:
            tasks, tasks_by_id = self._load_index()

        hoy = fecha_referencia or date.today()
        por_estado = {estado: 0 for estado in ESTADOS}
        por_prioridad = {prioridad: 0 for prioridad in PRIORIDADES}
        vencidas = 0
        bloqueadas = 0

        for task in tasks:
            por_estado[task.estado] += 1
            por_prioridad[task.prioridad] += 1
            if task.is_overdue(hoy):
                vencidas += 1
            if task.estado != "completada" and self._get_blocking_dependencies(
                task.dependencias, tasks_by_id
            ):
                bloqueadas += 1

        total = len(tasks)
        completadas = por_estado["completada"]
        porcentaje = round((completadas / total) * 100, 1) if total > 0 else 0.0

        return {
            "total": total,
            "por_estado": por_estado,
            "por_prioridad": por_prioridad,
            "tareas_vencidas": vencidas,
            "tareas_bloqueadas": bloqueadas,
            "porcentaje_completado": porcentaje,
        }

    def serializar_tarea(self, task: Task, tasks_by_id: dict[str, Task] | None = None) -> dict[str, Any]:
        """Devuelve un diccionario enriquecido con estado de vencimiento y dependencias."""
        if tasks_by_id is None:
            with self._lock:
                _, tasks_by_id = self._load_index()

        bloqueantes = self._get_blocking_dependencies(task.dependencias, tasks_by_id)
        deps_info = []
        for dep_id in task.dependencias:
            dep_task = tasks_by_id.get(dep_id)
            if dep_task:
                deps_info.append(
                    {
                        "id": dep_task.id,
                        "titulo": dep_task.titulo,
                        "estado": dep_task.estado,
                    }
                )

        data = task.to_dict()
        data["vencida"] = task.is_overdue()
        data["bloqueada"] = task.estado != "completada" and len(bloqueantes) > 0
        data["dependencias_info"] = deps_info
        return data

    def listar_tareas_detalladas(
        self,
        estado: str | None = None,
        prioridad: str | None = None,
        busqueda: str | None = None,
        etiqueta: str | None = None,
        solo_vencidas: bool = False,
    ) -> list[dict[str, Any]]:
        """Lista tareas filtradas con metadatos enriquecidos para la interfaz web."""
        with self._lock:
            _, tasks_by_id = self._load_index()
            tasks = self.listar_tareas(
                estado=estado,
                prioridad=prioridad,
                busqueda=busqueda,
                etiqueta=etiqueta,
                solo_vencidas=solo_vencidas,
            )
            return [self.serializar_tarea(task, tasks_by_id) for task in tasks]
