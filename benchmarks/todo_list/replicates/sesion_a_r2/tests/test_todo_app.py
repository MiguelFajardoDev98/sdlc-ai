"""Pruebas unitarias y de integración HTTP para la aplicación de Lista de Tareas."""

from __future__ import annotations

import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from datetime import date
from pathlib import Path

from todo_app import (
    DependenciaCircularError,
    DependenciaPendienteError,
    Estado,
    GestorTareas,
    Prioridad,
    RepositorioJSON,
    TareaNoEncontradaError,
    ValidacionError,
)
from todo_app.server import crear_servidor


class TestGestorTareas(unittest.TestCase):
    """Pruebas de lógica de negocio y persistencia JSON."""

    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.ruta_json = Path(self.temp_dir.name) / "tareas.json"
        self.repo = RepositorioJSON(self.ruta_json)
        self.gestor = GestorTareas(self.repo)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def test_crear_y_persistir_tarea(self) -> None:
        tarea = self.gestor.crear_tarea(
            titulo="Diseñar esquema",
            descripcion="Definir JSON de persistencia",
            prioridad="alta",
            estado="en_progreso",
            fecha_limite="2026-12-15",
            etiquetas=["arquitectura", "backend", "backend"],
        )
        self.assertEqual(tarea.titulo, "Diseñar esquema")
        self.assertEqual(tarea.prioridad, Prioridad.ALTA)
        self.assertEqual(tarea.estado, Estado.EN_PROGRESO)
        self.assertEqual(tarea.etiquetas, ["arquitectura", "backend"])

        # Recargar desde disco en una nueva instancia
        gestor_recargado = GestorTareas(RepositorioJSON(self.ruta_json))
        cargada = gestor_recargado.obtener_tarea(tarea.id)
        self.assertEqual(cargada.titulo, "Diseñar esquema")
        self.assertEqual(cargada.fecha_limite, "2026-12-15")

    def test_validaciones_entrada(self) -> None:
        with self.assertRaises(ValidacionError):
            self.gestor.crear_tarea(titulo="   ")
        with self.assertRaises(ValidacionError):
            self.gestor.crear_tarea(titulo="Prueba", prioridad="urgente")
        with self.assertRaises(ValidacionError):
            self.gestor.crear_tarea(titulo="Prueba", estado="cancelada")
        with self.assertRaises(ValidacionError):
            self.gestor.crear_tarea(titulo="Prueba", fecha_limite="15/12/2026")
        with self.assertRaises(ValidacionError):
            self.gestor.crear_tarea(titulo="Prueba", dependencias=["inexistente"])

    def test_filtros_y_busqueda(self) -> None:
        self.gestor.crear_tarea(
            titulo="Comprar café",
            descripcion="Grano entero",
            prioridad="baja",
            estado="pendiente",
            etiquetas=["hogar"],
        )
        self.gestor.crear_tarea(
            titulo="Escribir tesis",
            descripcion="Capítulo de metodología",
            prioridad="alta",
            estado="en_progreso",
            fecha_limite="2026-11-01",
            etiquetas=["academico"],
        )
        t3 = self.gestor.crear_tarea(
            titulo="Enviar informe",
            prioridad="alta",
            estado="completada",
            fecha_limite="2026-11-01",
            etiquetas=["trabajo"],
        )
        self.assertEqual(t3.estado, Estado.COMPLETADA)

        altas = self.gestor.listar_tareas(prioridad="alta")
        self.assertEqual(len(altas), 2)

        en_progreso = self.gestor.listar_tareas(estado="en_progreso")
        self.assertEqual(len(en_progreso), 1)
        self.assertEqual(en_progreso[0].titulo, "Escribir tesis")

        por_texto = self.gestor.listar_tareas(busqueda="metodología")
        self.assertEqual(len(por_texto), 1)
        self.assertEqual(por_texto[0].titulo, "Escribir tesis")

        vencidas = self.gestor.listar_tareas(
            solo_vencidas=True, fecha_referencia=date(2026, 11, 29)
        )
        self.assertEqual([t.titulo for t in vencidas], ["Escribir tesis"])

    def test_bloqueo_completado_por_dependencias(self) -> None:
        base = self.gestor.crear_tarea(titulo="Instalar Python")
        app = self.gestor.crear_tarea(titulo="Ejecutar app", dependencias=[base.id])

        with self.assertRaises(DependenciaPendienteError):
            self.gestor.completar_tarea(app.id)

        with self.assertRaises(DependenciaPendienteError):
            self.gestor.actualizar_tarea(app.id, estado="completada")

        # Al completar la dependencia, ya debe permitir completar la tarea principal
        self.gestor.completar_tarea(base.id)
        completada = self.gestor.completar_tarea(app.id)
        self.assertEqual(completada.estado, Estado.COMPLETADA)
        self.assertIsNotNone(completada.completada_en)

    def test_prevencion_dependencias_circulares(self) -> None:
        a = self.gestor.crear_tarea(titulo="Tarea A")
        b = self.gestor.crear_tarea(titulo="Tarea B", dependencias=[a.id])
        c = self.gestor.crear_tarea(titulo="Tarea C", dependencias=[b.id])

        # Auto-dependencia
        with self.assertRaises(DependenciaCircularError):
            self.gestor.actualizar_tarea(a.id, dependencias=[a.id])

        # Ciclo directo A -> B -> A
        with self.assertRaises(DependenciaCircularError):
            self.gestor.actualizar_tarea(a.id, dependencias=[b.id])

        # Ciclo transitivo A -> C -> B -> A
        with self.assertRaises(DependenciaCircularError):
            self.gestor.actualizar_tarea(a.id, dependencias=[c.id])

    def test_eliminar_limpia_referencias(self) -> None:
        a = self.gestor.crear_tarea(titulo="Requisito A")
        b = self.gestor.crear_tarea(titulo="Tarea B", dependencias=[a.id])

        self.assertTrue(self.gestor.eliminar_tarea(a.id))
        with self.assertRaises(TareaNoEncontradaError):
            self.gestor.obtener_tarea(a.id)

        b_actualizada = self.gestor.obtener_tarea(b.id)
        self.assertEqual(b_actualizada.dependencias, [])

    def test_resumen_estadistico_con_vencidas(self) -> None:
        ref = date(2026, 11, 29)
        t1 = self.gestor.crear_tarea(
            titulo="Vencida pendiente", prioridad="alta", fecha_limite="2026-11-20"
        )
        self.gestor.crear_tarea(
            titulo="Vencida en progreso",
            prioridad="media",
            estado="en_progreso",
            fecha_limite="2026-11-28",
            dependencias=[t1.id],
        )
        self.gestor.crear_tarea(
            titulo="Futura", prioridad="baja", fecha_limite="2026-12-10"
        )
        self.gestor.crear_tarea(
            titulo="Completada pasada",
            prioridad="alta",
            estado="completada",
            fecha_limite="2026-10-01",
        )

        resumen = self.gestor.obtener_resumen(fecha_referencia=ref)
        self.assertEqual(resumen["total"], 4)
        self.assertEqual(resumen["por_estado"]["pendiente"], 2)
        self.assertEqual(resumen["por_estado"]["en_progreso"], 1)
        self.assertEqual(resumen["por_estado"]["completada"], 1)
        self.assertEqual(resumen["por_prioridad"]["alta"], 2)
        self.assertEqual(resumen["por_prioridad"]["media"], 1)
        self.assertEqual(resumen["por_prioridad"]["baja"], 1)
        self.assertEqual(resumen["vencidas"], 2)
        self.assertEqual(resumen["bloqueadas"], 1)
        self.assertEqual(resumen["porcentaje_completado"], 25.0)


class TestServidorHTTP(unittest.TestCase):
    """Pruebas de integración sobre el servidor HTTP y su API REST."""

    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        ruta_json = Path(self.temp_dir.name) / "api_tareas.json"
        gestor = GestorTareas(RepositorioJSON(ruta_json))
        self.servidor = crear_servidor(gestor, host="127.0.0.1", port=0)
        port = self.servidor.server_address[1]
        self.base_url = f"http://127.0.0.1:{port}"
        self.hilo = threading.Thread(target=self.servidor.serve_forever, daemon=True)
        self.hilo.start()

    def tearDown(self) -> None:
        self.servidor.shutdown()
        self.servidor.server_close()
        self.hilo.join(timeout=2)
        self.temp_dir.cleanup()

    def _request_json(
        self, path: str, method: str = "GET", body: dict | None = None
    ) -> tuple[int, dict]:
        data = json.dumps(body).encode("utf-8") if body is not None else None
        headers = {"Content-Type": "application/json"} if body is not None else {}
        req = urllib.request.Request(f"{self.base_url}{path}", data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req) as resp:
                return resp.status, json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            try:
                return exc.code, json.loads(exc.read().decode("utf-8"))
            finally:
                exc.close()

    def test_flujo_completo_api_y_estaticos(self) -> None:
        # Servir interfaz HTML, CSS y JS
        for ruta in ("/", "/static/styles.css", "/static/app.js"):
            with urllib.request.urlopen(f"{self.base_url}{ruta}") as resp:
                self.assertEqual(resp.status, 200)
                self.assertGreater(len(resp.read()), 50)

        # Crear tarea base y tarea dependiente
        status1, t1 = self._request_json(
            "/api/tareas",
            method="POST",
            body={"titulo": "Paso 1", "prioridad": "alta", "etiquetas": ["api"]},
        )
        self.assertEqual(status1, 201)

        status2, t2 = self._request_json(
            "/api/tareas",
            method="POST",
            body={"titulo": "Paso 2", "dependencias": [t1["id"]], "fecha_limite": "2020-01-01"},
        )
        self.assertEqual(status2, 201)
        self.assertTrue(t2["bloqueada"])
        self.assertTrue(t2["vencida"])

        # Intentar completar t2 antes de t1 -> 409
        status_bloqueado, err = self._request_json(
            f"/api/tareas/{t2['id']}/completar", method="POST"
        )
        self.assertEqual(status_bloqueado, 409)
        self.assertEqual(err["codigo"], "DEPENDENCIA_PENDIENTE")

        # Intentar crear ciclo t1 -> t2 -> 409
        status_ciclo, err_ciclo = self._request_json(
            f"/api/tareas/{t1['id']}",
            method="PUT",
            body={"dependencias": [t2["id"]]},
        )
        self.assertEqual(status_ciclo, 409)
        self.assertEqual(err_ciclo["codigo"], "DEPENDENCIA_CIRCULAR")

        # Completar t1 y luego t2
        s_c1, _ = self._request_json(f"/api/tareas/{t1['id']}/completar", method="POST")
        self.assertEqual(s_c1, 200)
        s_c2, t2_ok = self._request_json(f"/api/tareas/{t2['id']}/completar", method="POST")
        self.assertEqual(s_c2, 200)
        self.assertEqual(t2_ok["estado"], "completada")

        # Resumen y búsqueda
        s_res, resumen = self._request_json("/api/resumen")
        self.assertEqual(s_res, 200)
        self.assertEqual(resumen["total"], 2)
        self.assertEqual(resumen["por_estado"]["completada"], 2)
        self.assertEqual(resumen["vencidas"], 0)

        s_list, listado = self._request_json("/api/tareas?busqueda=Paso%202")
        self.assertEqual(s_list, 200)
        self.assertEqual(listado["total"], 1)

        # Eliminar t1
        s_del, del_resp = self._request_json(f"/api/tareas/{t1['id']}", method="DELETE")
        self.assertEqual(s_del, 200)
        self.assertTrue(del_resp["eliminada"])


if __name__ == "__main__":
    unittest.main()
