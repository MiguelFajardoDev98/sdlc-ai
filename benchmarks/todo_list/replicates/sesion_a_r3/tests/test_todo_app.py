"""Pruebas unitarias y de integración para la aplicación de Lista de Tareas."""

from __future__ import annotations

import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from datetime import date, timedelta
from pathlib import Path

from todo_app import (
    CircularDependencyError,
    DependencyBlockedError,
    JsonTaskRepository,
    TaskNotFoundError,
    TaskService,
    ValidationError,
    create_server,
)


class TaskServiceTests(unittest.TestCase):
    """Pruebas de la lógica de negocio y persistencia JSON."""

    def setUp(self) -> None:
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.data_file = Path(self.tmp_dir.name) / "tareas.json"
        self.repo = JsonTaskRepository(self.data_file)
        self.service = TaskService(self.repo)

    def tearDown(self) -> None:
        self.tmp_dir.cleanup()

    def test_crear_y_persistir_tarea(self) -> None:
        tarea = self.service.crear_tarea(
            titulo="Diseñar esquema",
            descripcion="Definir estructura JSON",
            prioridad="alta",
            estado="en_progreso",
            fecha_limite="2026-12-31",
            etiquetas=["arquitectura", "backend", "backend"],
        )
        self.assertEqual(tarea.titulo, "Diseñar esquema")
        self.assertEqual(tarea.etiquetas, ["arquitectura", "backend"])

        # Recargar desde disco con un nuevo servicio
        nuevo_servicio = TaskService(JsonTaskRepository(self.data_file))
        recuperada = nuevo_servicio.obtener_tarea(tarea.id)
        self.assertEqual(recuperada.titulo, "Diseñar esquema")
        self.assertEqual(recuperada.prioridad, "alta")
        self.assertEqual(recuperada.estado, "en_progreso")

    def test_validaciones_basicas(self) -> None:
        with self.assertRaises(ValidationError):
            self.service.crear_tarea(titulo="   ")
        with self.assertRaises(ValidationError):
            self.service.crear_tarea(titulo="Valida", prioridad="urgente")
        with self.assertRaises(ValidationError):
            self.service.crear_tarea(titulo="Valida", estado="archivada")
        with self.assertRaises(ValidationError):
            self.service.crear_tarea(titulo="Valida", fecha_limite="2026-02-30")
        with self.assertRaises(ValidationError):
            self.service.crear_tarea(titulo="Valida", dependencias=["no-existe"])

    def test_filtros_y_busqueda_por_texto(self) -> None:
        ayer = (date.today() - timedelta(days=1)).isoformat()
        manana = (date.today() + timedelta(days=1)).isoformat()

        self.service.crear_tarea(
            titulo="Comprar café",
            descripcion="Grano colombiano",
            prioridad="baja",
            estado="pendiente",
            fecha_limite=ayer,
            etiquetas=["hogar"],
        )
        self.service.crear_tarea(
            titulo="Entregar informe final",
            descripcion="Revisar conclusiones de arquitectura",
            prioridad="alta",
            estado="en_progreso",
            fecha_limite=manana,
            etiquetas=["tesis", "urgente"],
        )
        self.service.crear_tarea(
            titulo="Backup antiguo",
            prioridad="alta",
            estado="completada",
            fecha_limite=ayer,
            etiquetas=["sistema"],
        )

        self.assertEqual(len(self.service.listar_tareas(estado="pendiente")), 1)
        self.assertEqual(len(self.service.listar_tareas(prioridad="alta")), 2)
        self.assertEqual(len(self.service.listar_tareas(busqueda="arquitectura")), 1)
        self.assertEqual(len(self.service.listar_tareas(etiqueta="tesis")), 1)
        vencidas = self.service.listar_tareas(solo_vencidas=True)
        self.assertEqual(len(vencidas), 1)
        self.assertEqual(vencidas[0].titulo, "Comprar café")

    def test_bloqueo_completado_por_dependencias(self) -> None:
        previa = self.service.crear_tarea(titulo="Instalar Python")
        dependiente = self.service.crear_tarea(
            titulo="Ejecutar servidor",
            dependencias=[previa.id],
        )

        with self.assertRaises(DependencyBlockedError):
            self.service.completar_tarea(dependiente.id)

        with self.assertRaises(DependencyBlockedError):
            self.service.actualizar_tarea(dependiente.id, estado="completada")

        self.service.completar_tarea(previa.id)
        completada = self.service.completar_tarea(dependiente.id)
        self.assertEqual(completada.estado, "completada")
        self.assertIsNotNone(completada.completada_en)

    def test_evita_dependencias_circulares(self) -> None:
        t1 = self.service.crear_tarea(titulo="Tarea 1")
        t2 = self.service.crear_tarea(titulo="Tarea 2", dependencias=[t1.id])
        t3 = self.service.crear_tarea(titulo="Tarea 3", dependencias=[t2.id])

        # Auto-dependencia
        with self.assertRaises(CircularDependencyError):
            self.service.actualizar_tarea(t1.id, dependencias=[t1.id])

        # Ciclo directo t1 -> t2 -> t1
        with self.assertRaises(CircularDependencyError):
            self.service.actualizar_tarea(t1.id, dependencias=[t2.id])

        # Ciclo indirecto de 3 nodos t1 -> t3 -> t2 -> t1
        with self.assertRaises(CircularDependencyError):
            self.service.actualizar_tarea(t1.id, dependencias=[t3.id])

    def test_eliminar_limpia_referencias_y_resumen(self) -> None:
        ayer = (date.today() - timedelta(days=2)).isoformat()
        t1 = self.service.crear_tarea(titulo="Base", prioridad="alta", fecha_limite=ayer)
        t2 = self.service.crear_tarea(
            titulo="Derivada",
            prioridad="media",
            dependencias=[t1.id],
        )
        self.service.crear_tarea(titulo="Lista", estado="completada", fecha_limite=ayer)

        resumen = self.service.obtener_resumen()
        self.assertEqual(resumen["total"], 3)
        self.assertEqual(resumen["tareas_vencidas"], 1)
        self.assertEqual(resumen["tareas_bloqueadas"], 1)
        self.assertEqual(resumen["por_estado"]["completada"], 1)
        self.assertEqual(resumen["por_prioridad"]["alta"], 1)

        self.service.eliminar_tarea(t1.id)
        t2_actualizada = self.service.obtener_tarea(t2.id)
        self.assertEqual(t2_actualizada.dependencias, [])

        with self.assertRaises(TaskNotFoundError):
            self.service.obtener_tarea(t1.id)


class HttpServerIntegrationTests(unittest.TestCase):
    """Pruebas de integración sobre el servidor HTTP local y la API REST."""

    def setUp(self) -> None:
        self.tmp_dir = tempfile.TemporaryDirectory()
        data_file = Path(self.tmp_dir.name) / "api_tareas.json"
        self.server = create_server(host="127.0.0.1", port=0, data_file=data_file, quiet=True)
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)
        self.tmp_dir.cleanup()

    def _request(
        self,
        path: str,
        method: str = "GET",
        body: dict | None = None,
    ) -> tuple[int, dict]:
        url = f"http://127.0.0.1:{self.port}{path}"
        data = json.dumps(body).encode("utf-8") if body is not None else None
        headers = {"Content-Type": "application/json"} if body is not None else {}
        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req) as resp:
                return resp.status, json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as err:
            with err:
                return err.code, json.loads(err.read().decode("utf-8"))

    def test_frontend_y_flujo_completo_api(self) -> None:
        for ruta, esperado in [
            ("/", "Gestor de Tareas"),
            ("/styles.css", ".app-shell"),
            ("/app.js", "/api/tasks"),
        ]:
            with urllib.request.urlopen(f"http://127.0.0.1:{self.port}{ruta}") as resp:
                contenido = resp.read().decode("utf-8")
                self.assertEqual(resp.status, 200)
                self.assertIn(esperado, contenido)

        status, health = self._request("/api/health")
        self.assertEqual(status, 200)
        self.assertEqual(health["status"], "ok")

        status, res_a = self._request(
            "/api/tasks",
            method="POST",
            body={
                "titulo": "Paso 1",
                "prioridad": "alta",
                "fecha_limite": "2020-01-01",
                "etiquetas": ["inicio"],
            },
        )
        self.assertEqual(status, 201)
        id_a = res_a["task"]["id"]

        status, res_b = self._request(
            "/api/tasks",
            method="POST",
            body={
                "titulo": "Paso 2",
                "dependencias": [id_a],
            },
        )
        self.assertEqual(status, 201)
        id_b = res_b["task"]["id"]

        # Intentar completar Paso 2 antes que Paso 1 debe retornar 409
        status, err = self._request(f"/api/tasks/{id_b}/complete", method="POST")
        self.assertEqual(status, 409)
        self.assertIn("depende de tareas sin completar", err["error"])

        # Intentar crear ciclo Paso 1 -> Paso 2 debe retornar 409
        status, err_ciclo = self._request(
            f"/api/tasks/{id_a}",
            method="PUT",
            body={"dependencias": [id_b]},
        )
        self.assertEqual(status, 409)
        self.assertIn("circular", err_ciclo["error"])

        # Resumen refleja 1 vencida y 1 bloqueada
        status, summary = self._request("/api/summary")
        self.assertEqual(status, 200)
        self.assertEqual(summary["tareas_vencidas"], 1)
        self.assertEqual(summary["tareas_bloqueadas"], 1)

        # Completar Paso 1 y luego Paso 2
        status, _ = self._request(f"/api/tasks/{id_a}/complete", method="POST")
        self.assertEqual(status, 200)
        status, ok_b = self._request(f"/api/tasks/{id_b}/complete", method="POST")
        self.assertEqual(status, 200)
        self.assertEqual(ok_b["task"]["estado"], "completada")

        # Eliminar Paso 1
        status, _ = self._request(f"/api/tasks/{id_a}", method="DELETE")
        self.assertEqual(status, 200)


if __name__ == "__main__":
    unittest.main()
