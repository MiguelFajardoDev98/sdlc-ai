"""Servidor HTTP y API REST en librería estándar para la Lista de Tareas."""

from __future__ import annotations

import json
import mimetypes
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, unquote, urlparse

from todo_app.models import TodoError, ValidacionError
from todo_app.service import GestorTareas

STATIC_DIR = Path(__file__).resolve().parent / "static"


class TodoHTTPServer(ThreadingHTTPServer):
    """Servidor HTTP con acceso al gestor de tareas."""

    daemon_threads = True

    def __init__(
        self,
        server_address: tuple[str, int],
        gestor: GestorTareas,
    ) -> None:
        self.gestor = gestor
        super().__init__(server_address, TodoRequestHandler)


class TodoRequestHandler(BaseHTTPRequestHandler):
    """Manejador de peticiones HTTP para la API REST y los archivos estáticos."""

    server: TodoHTTPServer

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        """Silencia los logs estándar en pruebas o los formatea de forma concisa."""
        return

    def _enviar_json(self, payload: Any, status: int = HTTPStatus.OK) -> None:
        cuerpo = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(cuerpo)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(cuerpo)

    def _enviar_error_json(
        self, mensaje: str, codigo: str = "ERROR", status: int = HTTPStatus.BAD_REQUEST
    ) -> None:
        self._enviar_json({"error": mensaje, "codigo": codigo}, status=status)

    def _enviar_archivo_estatico(self, ruta_relativa: str) -> None:
        objetivo = (STATIC_DIR / ruta_relativa).resolve()
        if not str(objetivo).startswith(str(STATIC_DIR.resolve())) or not objetivo.is_file():
            self._enviar_error_json("Recurso no encontrado.", "NO_ENCONTRADO", HTTPStatus.NOT_FOUND)
            return

        tipo_mime, _ = mimetypes.guess_type(str(objetivo))
        if not tipo_mime:
            tipo_mime = "application/octet-stream"
        if tipo_mime.startswith("text/") or tipo_mime == "application/javascript":
            tipo_mime = f"{tipo_mime}; charset=utf-8"

        contenido = objetivo.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", tipo_mime)
        self.send_header("Content-Length", str(len(contenido)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(contenido)

    def _leer_cuerpo_json(self) -> dict[str, Any]:
        try:
            longitud = int(self.headers.get("Content-Length", "0"))
        except ValueError as exc:
            raise ValidacionError("Encabezado Content-Length inválido.") from exc

        if longitud <= 0:
            return {}
        crudo = self.rfile.read(longitud)
        try:
            datos = json.loads(crudo.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ValidacionError("El cuerpo de la petición no contiene JSON válido.") from exc

        if not isinstance(datos, dict):
            raise ValidacionError("El cuerpo JSON debe ser un objeto.")
        return datos

    def _manejar_excepcion(self, exc: Exception) -> None:
        if isinstance(exc, TodoError):
            self._enviar_error_json(str(exc), exc.codigo, exc.status_http)
            return
        self._enviar_error_json(
            f"Error interno del servidor: {exc}",
            "ERROR_INTERNO",
            HTTPStatus.INTERNAL_SERVER_ERROR,
        )

    def do_GET(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        ruta = parsed.path

        try:
            if ruta in ("/", "/index.html"):
                self._enviar_archivo_estatico("index.html")
                return
            if ruta.startswith("/static/"):
                relativa = unquote(ruta[len("/static/") :])
                self._enviar_archivo_estatico(relativa)
                return

            if ruta == "/api/resumen":
                resumen = self.server.gestor.obtener_resumen()
                self._enviar_json(resumen)
                return

            if ruta == "/api/tareas":
                params = parse_qs(parsed.query)
                estado = params.get("estado", [None])[0]
                prioridad = params.get("prioridad", [None])[0]
                busqueda = params.get("busqueda", [None])[0]
                etiqueta = params.get("etiqueta", [None])[0]
                solo_vencidas_str = (params.get("solo_vencidas", ["false"])[0] or "").lower()
                solo_vencidas = solo_vencidas_str in ("1", "true", "si", "sí")

                tareas = self.server.gestor.listar_tareas(
                    estado=estado,
                    prioridad=prioridad,
                    busqueda=busqueda,
                    etiqueta=etiqueta,
                    solo_vencidas=solo_vencidas,
                )
                serializadas = [self.server.gestor.serializar_tarea(t) for t in tareas]
                self._enviar_json({"tareas": serializadas, "total": len(serializadas)})
                return

            if ruta.startswith("/api/tareas/"):
                tarea_id = unquote(ruta[len("/api/tareas/") :]).strip("/")
                if not tarea_id or "/" in tarea_id:
                    self._enviar_error_json("Ruta de tarea inválida.", "RUTA_INVALIDA", HTTPStatus.NOT_FOUND)
                    return
                tarea = self.server.gestor.obtener_tarea(tarea_id)
                self._enviar_json(self.server.gestor.serializar_tarea(tarea))
                return

            self._enviar_error_json("Ruta no encontrada.", "NO_ENCONTRADO", HTTPStatus.NOT_FOUND)
        except Exception as exc:  # noqa: BLE001
            self._manejar_excepcion(exc)

    def do_POST(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        ruta = parsed.path

        try:
            if ruta == "/api/tareas":
                datos = self._leer_cuerpo_json()
                tarea = self.server.gestor.crear_tarea(
                    titulo=datos.get("titulo", ""),
                    descripcion=datos.get("descripcion", ""),
                    prioridad=datos.get("prioridad", "media"),
                    estado=datos.get("estado", "pendiente"),
                    fecha_limite=datos.get("fecha_limite"),
                    etiquetas=datos.get("etiquetas"),
                    dependencias=datos.get("dependencias"),
                )
                self._enviar_json(
                    self.server.gestor.serializar_tarea(tarea),
                    status=HTTPStatus.CREATED,
                )
                return

            if ruta.startswith("/api/tareas/") and ruta.endswith("/completar"):
                segmento = ruta[len("/api/tareas/") : -len("/completar")].strip("/")
                if not segmento or "/" in segmento:
                    self._enviar_error_json("Ruta inválida.", "RUTA_INVALIDA", HTTPStatus.NOT_FOUND)
                    return
                tarea = self.server.gestor.completar_tarea(unquote(segmento))
                self._enviar_json(self.server.gestor.serializar_tarea(tarea))
                return

            self._enviar_error_json("Ruta no encontrada.", "NO_ENCONTRADO", HTTPStatus.NOT_FOUND)
        except Exception as exc:  # noqa: BLE001
            self._manejar_excepcion(exc)

    def _actualizar_desde_request(self) -> None:
        parsed = urlparse(self.path)
        ruta = parsed.path
        if not ruta.startswith("/api/tareas/"):
            self._enviar_error_json("Ruta no encontrada.", "NO_ENCONTRADO", HTTPStatus.NOT_FOUND)
            return

        tarea_id = unquote(ruta[len("/api/tareas/") :]).strip("/")
        if not tarea_id or "/" in tarea_id:
            self._enviar_error_json("Ruta de tarea inválida.", "RUTA_INVALIDA", HTTPStatus.NOT_FOUND)
            return

        datos = self._leer_cuerpo_json()
        kwargs: dict[str, Any] = {}
        for campo in ("titulo", "descripcion", "prioridad", "estado", "fecha_limite", "etiquetas", "dependencias"):
            if campo in datos:
                kwargs[campo] = datos[campo]

        tarea = self.server.gestor.actualizar_tarea(tarea_id, **kwargs)
        self._enviar_json(self.server.gestor.serializar_tarea(tarea))

    def do_PUT(self) -> None:  # noqa: N802
        try:
            self._actualizar_desde_request()
        except Exception as exc:  # noqa: BLE001
            self._manejar_excepcion(exc)

    def do_PATCH(self) -> None:  # noqa: N802
        try:
            self._actualizar_desde_request()
        except Exception as exc:  # noqa: BLE001
            self._manejar_excepcion(exc)

    def do_DELETE(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        ruta = parsed.path

        try:
            if not ruta.startswith("/api/tareas/"):
                self._enviar_error_json("Ruta no encontrada.", "NO_ENCONTRADO", HTTPStatus.NOT_FOUND)
                return

            tarea_id = unquote(ruta[len("/api/tareas/") :]).strip("/")
            if not tarea_id or "/" in tarea_id:
                self._enviar_error_json("Ruta de tarea inválida.", "RUTA_INVALIDA", HTTPStatus.NOT_FOUND)
                return

            self.server.gestor.eliminar_tarea(tarea_id)
            self._enviar_json({"eliminada": True, "id": tarea_id})
        except Exception as exc:  # noqa: BLE001
            self._manejar_excepcion(exc)


def crear_servidor(
    gestor: GestorTareas,
    host: str = "127.0.0.1",
    port: int = 8000,
) -> TodoHTTPServer:
    """Crea una instancia configurada del servidor HTTP."""
    return TodoHTTPServer((host, port), gestor)
