"""Lógica de negocio y gestión de tareas con dependencias y estadísticas."""

from __future__ import annotations

import threading
import uuid
from datetime import date
from typing import Any

from todo_app.models import (
    DependenciaCircularError,
    DependenciaPendienteError,
    Estado,
    Prioridad,
    Tarea,
    TareaNoEncontradaError,
    ValidacionError,
    ahora_utc_iso,
    normalizar_lista_cadenas,
    validar_descripcion,
    validar_estado,
    validar_fecha_limite,
    validar_prioridad,
    validar_titulo,
)
from todo_app.storage import RepositorioJSON

_SIN_CAMBIO: Any = object()


class GestorTareas:
    """Servicio principal para crear, consultar, actualizar, completar y eliminar tareas."""

    def __init__(self, repositorio: RepositorioJSON) -> None:
        self.repositorio = repositorio
        self._lock = threading.RLock()
        self._tareas: dict[str, Tarea] = self.repositorio.cargar_todas()

    def _generar_id(self) -> str:
        """Genera un identificador corto único de 8 caracteres."""
        while True:
            candidato = uuid.uuid4().hex[:8]
            if candidato not in self._tareas:
                return candidato

    def _validar_dependencias(self, tarea_id: str, dependencias: list[str]) -> list[str]:
        """Valida existencia de dependencias y previene ciclos directos o indirectos."""
        limpias = normalizar_lista_cadenas(dependencias, "dependencias")
        for dep_id in limpias:
            if dep_id == tarea_id:
                raise DependenciaCircularError("Una tarea no puede depender de sí misma.")
            if dep_id not in self._tareas:
                raise ValidacionError(
                    f"La tarea dependiente '{dep_id}' no existe en el registro."
                )

        # Búsqueda en profundidad desde cada dependencia para detectar si alcanza a tarea_id
        for dep_id in limpias:
            visitados: set[str] = set()
            pila = [dep_id]
            while pila:
                actual_id = pila.pop()
                if actual_id == tarea_id:
                    raise DependenciaCircularError(
                        f"Dependencia circular detectada: '{tarea_id}' no puede depender de '{dep_id}'."
                    )
                if actual_id in visitados:
                    continue
                visitados.add(actual_id)
                actual = self._tareas.get(actual_id)
                if actual:
                    pila.extend(actual.dependencias)

        return limpias

    def _obtener_dependencias_pendientes(self, dependencias: list[str]) -> list[Tarea]:
        """Retorna las tareas requeridas que aún no están completadas."""
        pendientes: list[Tarea] = []
        for dep_id in dependencias:
            dep = self._tareas.get(dep_id)
            if dep is not None and dep.estado != Estado.COMPLETADA:
                pendientes.append(dep)
        return pendientes

    def _validar_completado_permitido(self, dependencias: list[str]) -> None:
        """Bloquea el completado si existen dependencias sin completar."""
        pendientes = self._obtener_dependencias_pendientes(dependencias)
        if pendientes:
            detalle = ", ".join(f"{t.titulo} ({t.id})" for t in pendientes)
            raise DependenciaPendienteError(
                f"No se puede completar la tarea porque tiene dependencias sin completar: {detalle}."
            )

    def crear_tarea(
        self,
        titulo: str,
        descripcion: str = "",
        prioridad: Prioridad | str = Prioridad.MEDIA,
        estado: Estado | str = Estado.PENDIENTE,
        fecha_limite: str | None = None,
        etiquetas: list[str] | None = None,
        dependencias: list[str] | None = None,
    ) -> Tarea:
        """Crea y persiste una nueva tarea validando sus campos y dependencias."""
        with self._lock:
            tarea_id = self._generar_id()
            titulo_valido = validar_titulo(titulo)
            descripcion_valida = validar_descripcion(descripcion)
            prioridad_valida = validar_prioridad(prioridad)
            estado_valido = validar_estado(estado)
            fecha_valida = validar_fecha_limite(fecha_limite)
            etiquetas_validas = normalizar_lista_cadenas(etiquetas or [], "etiquetas")
            deps_validas = self._validar_dependencias(tarea_id, dependencias or [])

            if estado_valido == Estado.COMPLETADA:
                self._validar_completado_permitido(deps_validas)

            ahora = ahora_utc_iso()
            tarea = Tarea(
                id=tarea_id,
                titulo=titulo_valido,
                descripcion=descripcion_valida,
                prioridad=prioridad_valida,
                estado=estado_valido,
                fecha_limite=fecha_valida,
                etiquetas=etiquetas_validas,
                dependencias=deps_validas,
                creada_en=ahora,
                actualizada_en=ahora,
                completada_en=ahora if estado_valido == Estado.COMPLETADA else None,
            )
            self._tareas[tarea.id] = tarea
            self.repositorio.guardar_todas(self._tareas)
            return tarea

    def obtener_tarea(self, tarea_id: str) -> Tarea:
        """Obtiene una tarea por su identificador o lanza TareaNoEncontradaError."""
        with self._lock:
            tarea = self._tareas.get(tarea_id)
            if tarea is None:
                raise TareaNoEncontradaError(f"No existe una tarea con el id '{tarea_id}'.")
            return tarea

    def listar_tareas(
        self,
        estado: Estado | str | None = None,
        prioridad: Prioridad | str | None = None,
        busqueda: str | None = None,
        etiqueta: str | None = None,
        solo_vencidas: bool = False,
        fecha_referencia: date | None = None,
    ) -> list[Tarea]:
        """Lista tareas aplicando filtros opcionales por estado, prioridad, texto, etiqueta y vencimiento."""
        with self._lock:
            estado_filtro = validar_estado(estado) if estado not in (None, "") else None
            prioridad_filtro = (
                validar_prioridad(prioridad) if prioridad not in (None, "") else None
            )
            termino = busqueda.strip().lower() if isinstance(busqueda, str) else ""
            etiqueta_filtro = etiqueta.strip().lower() if isinstance(etiqueta, str) else ""

            resultado: list[Tarea] = []
            for tarea in self._tareas.values():
                if estado_filtro is not None and tarea.estado != estado_filtro:
                    continue
                if prioridad_filtro is not None and tarea.prioridad != prioridad_filtro:
                    continue
                if solo_vencidas and not tarea.esta_vencida(fecha_referencia):
                    continue
                if etiqueta_filtro and not any(
                    et.lower() == etiqueta_filtro for et in tarea.etiquetas
                ):
                    continue
                if termino:
                    en_titulo = termino in tarea.titulo.lower()
                    en_desc = termino in tarea.descripcion.lower()
                    en_etiquetas = any(termino in et.lower() for et in tarea.etiquetas)
                    en_id = termino in tarea.id.lower()
                    if not (en_titulo or en_desc or en_etiquetas or en_id):
                        continue
                resultado.append(tarea)

            orden_prioridad = {
                Prioridad.ALTA: 0,
                Prioridad.MEDIA: 1,
                Prioridad.BAJA: 2,
            }
            resultado.sort(
                key=lambda t: (
                    t.estado == Estado.COMPLETADA,
                    orden_prioridad[t.prioridad],
                    t.fecha_limite or "9999-12-31",
                    t.creada_en,
                )
            )
            return resultado

    def actualizar_tarea(
        self,
        tarea_id: str,
        titulo: str | None = None,
        descripcion: str | None = None,
        prioridad: Prioridad | str | None = None,
        estado: Estado | str | None = None,
        fecha_limite: str | None = _SIN_CAMBIO,
        etiquetas: list[str] | None = None,
        dependencias: list[str] | None = None,
    ) -> Tarea:
        """Actualiza parcialmente una tarea existente manteniendo integridad de dependencias."""
        with self._lock:
            tarea = self.obtener_tarea(tarea_id)

            nuevo_titulo = validar_titulo(titulo) if titulo is not None else tarea.titulo
            nueva_desc = (
                validar_descripcion(descripcion) if descripcion is not None else tarea.descripcion
            )
            nueva_prioridad = (
                validar_prioridad(prioridad) if prioridad is not None else tarea.prioridad
            )
            nuevo_estado = validar_estado(estado) if estado is not None else tarea.estado
            nueva_fecha = (
                validar_fecha_limite(fecha_limite)
                if fecha_limite is not _SIN_CAMBIO
                else tarea.fecha_limite
            )
            nuevas_etiquetas = (
                normalizar_lista_cadenas(etiquetas, "etiquetas")
                if etiquetas is not None
                else list(tarea.etiquetas)
            )
            nuevas_deps = (
                self._validar_dependencias(tarea_id, dependencias)
                if dependencias is not None
                else list(tarea.dependencias)
            )

            if nuevo_estado == Estado.COMPLETADA:
                self._validar_completado_permitido(nuevas_deps)

            ahora = ahora_utc_iso()
            tarea.titulo = nuevo_titulo
            tarea.descripcion = nueva_desc
            tarea.prioridad = nueva_prioridad
            tarea.estado = nuevo_estado
            tarea.fecha_limite = nueva_fecha
            tarea.etiquetas = nuevas_etiquetas
            tarea.dependencias = nuevas_deps
            tarea.actualizada_en = ahora
            if nuevo_estado == Estado.COMPLETADA:
                if tarea.completada_en is None:
                    tarea.completada_en = ahora
            else:
                tarea.completada_en = None

            self.repositorio.guardar_todas(self._tareas)
            return tarea

    def completar_tarea(self, tarea_id: str) -> Tarea:
        """Marca una tarea como completada si no tiene dependencias sin completar."""
        with self._lock:
            tarea = self.obtener_tarea(tarea_id)
            self._validar_completado_permitido(tarea.dependencias)
            if tarea.estado != Estado.COMPLETADA:
                ahora = ahora_utc_iso()
                tarea.estado = Estado.COMPLETADA
                tarea.actualizada_en = ahora
                tarea.completada_en = ahora
                self.repositorio.guardar_todas(self._tareas)
            return tarea

    def eliminar_tarea(self, tarea_id: str) -> bool:
        """Elimina una tarea y limpia referencias hacia ella en dependencias de otras tareas."""
        with self._lock:
            self.obtener_tarea(tarea_id)
            del self._tareas[tarea_id]
            ahora = ahora_utc_iso()
            for otra in self._tareas.values():
                if tarea_id in otra.dependencias:
                    otra.dependencias = [dep for dep in otra.dependencias if dep != tarea_id]
                    otra.actualizada_en = ahora
            self.repositorio.guardar_todas(self._tareas)
            return True

    def obtener_resumen(self, fecha_referencia: date | None = None) -> dict[str, Any]:
        """Calcula métricas estadísticas de todas las tareas, incluyendo vencidas y bloqueadas."""
        with self._lock:
            por_estado = {e.value: 0 for e in Estado}
            por_prioridad = {p.value: 0 for p in Prioridad}
            vencidas = 0
            bloqueadas = 0

            for tarea in self._tareas.values():
                por_estado[tarea.estado.value] += 1
                por_prioridad[tarea.prioridad.value] += 1
                if tarea.esta_vencida(fecha_referencia):
                    vencidas += 1
                if tarea.estado != Estado.COMPLETADA and self._obtener_dependencias_pendientes(
                    tarea.dependencias
                ):
                    bloqueadas += 1

            total = len(self._tareas)
            completadas = por_estado[Estado.COMPLETADA.value]
            porcentaje_completado = round((completadas / total) * 100, 1) if total > 0 else 0.0

            return {
                "total": total,
                "por_estado": por_estado,
                "por_prioridad": por_prioridad,
                "vencidas": vencidas,
                "bloqueadas": bloqueadas,
                "porcentaje_completado": porcentaje_completado,
            }

    def serializar_tarea(
        self, tarea: Tarea, fecha_referencia: date | None = None
    ) -> dict[str, Any]:
        """Convierte una tarea en diccionario enriquecido con estado de bloqueo y vencimiento."""
        with self._lock:
            data = tarea.to_dict()
            pendientes = self._obtener_dependencias_pendientes(tarea.dependencias)
            detalle_deps = []
            for dep_id in tarea.dependencias:
                dep = self._tareas.get(dep_id)
                if dep is not None:
                    detalle_deps.append(
                        {
                            "id": dep.id,
                            "titulo": dep.titulo,
                            "estado": dep.estado.value,
                        }
                    )
            data["vencida"] = tarea.esta_vencida(fecha_referencia)
            data["bloqueada"] = bool(pendientes) and tarea.estado != Estado.COMPLETADA
            data["dependencias_pendientes"] = [
                {"id": p.id, "titulo": p.titulo, "estado": p.estado.value}
                for p in pendientes
            ]
            data["dependencias_detalle"] = detalle_deps
            return data
