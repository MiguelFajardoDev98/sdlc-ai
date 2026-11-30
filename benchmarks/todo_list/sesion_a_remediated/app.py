#!/usr/bin/env python3
"""Servidor Web y API REST para la aplicación de Lista de Tareas (To-Do List)."""

from __future__ import annotations

import argparse
import json
import mimetypes
import os
import re
import sys
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, Optional, Tuple
from urllib.parse import parse_qs, unquote, urlparse

from gestor_tareas import (
    ErrorDependenciaCircular,
    ErrorTareaBloqueada,
    ErrorTareaNoEncontrada,
    ErrorValidacionTarea,
    GestorTareas,
)

DIRECTORIO_BASE = Path(__file__).resolve().parent
DIRECTORIO_ESTATICO = DIRECTORIO_BASE / "static"
RUTA_JSON_DEFECTO = DIRECTORIO_BASE / "tareas.json"
PUERTO_DEFECTO = 8081


def _parse_bool_param(valor: Optional[str]) -> Optional[bool]:
    """Interpreta un parámetro booleano de query string."""
    if valor is None or valor.strip() == "":
        return None
    norm = valor.strip().lower()
    if norm in ("true", "1", "si", "sí"):
        return True
    if norm in ("false", "0", "no"):
        return False
    return None


class ManejadorTareasHTTP(BaseHTTPRequestHandler):
    """Manejador HTTP para servir la interfaz Web moderna y la API REST."""

    gestor: GestorTareas = None  # type: ignore

    def log_message(self, format: str, *args: Any) -> None:  # pylint: disable=redefined-builtin
        """Registro silencioso o formateado en consola."""
        if os.environ.get("SILENCIAR_LOGS_HTTP") == "1":
            return
        sys.stderr.write(
            f"[{self.log_date_time_string()}] {self.address_string()} - {format % args}\n"
        )

    def _enviar_json(self, codigo: int, payload: Dict[str, Any]) -> None:
        """Serializa y envía una respuesta JSON con cabeceras CORS."""
        cuerpo = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(codigo)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(cuerpo)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header(
            "Access-Control-Allow-Methods", "GET, POST, PUT, PATCH, DELETE, OPTIONS"
        )
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()
        self.wfile.write(cuerpo)

    def _enviar_archivo_estatico(self, ruta_archivo: Path) -> None:
        """Envía un archivo estático con su MIME correspondiente."""
        if not ruta_archivo.exists() or not ruta_archivo.is_file():
            self._enviar_json(
                HTTPStatus.NOT_FOUND,
                {"ok": False, "error": "Recurso estático no encontrado."},
            )
            return

        tipo_mime, _ = mimetypes.guess_type(str(ruta_archivo))
        if not tipo_mime:
            tipo_mime = "application/octet-stream"
        if tipo_mime.startswith("text/") or tipo_mime in (
            "application/javascript",
            "application/json",
        ):
            tipo_mime = f"{tipo_mime}; charset=utf-8"

        contenido = ruta_archivo.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", tipo_mime)
        self.send_header("Content-Length", str(len(contenido)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(contenido)

    def _leer_cuerpo_json(self) -> Dict[str, Any]:
        """Lee y valida el cuerpo JSON de una petición."""
        longitud_str = self.headers.get("Content-Length", "0")
        try:
            longitud = int(longitud_str)
        except ValueError:
            longitud = 0

        if longitud <= 0:
            return {}

        crudo = self.rfile.read(longitud).decode("utf-8")
        if not crudo.strip():
            return {}
        try:
            datos = json.loads(crudo)
            if not isinstance(datos, dict):
                raise ErrorValidacionTarea("El cuerpo JSON debe ser un objeto.")
            return datos
        except json.JSONDecodeError as exc:
            raise ErrorValidacionTarea(
                f"JSON mal formado en la solicitud: {exc.msg}"
            ) from exc

    def _manejar_excepcion_negocio(self, exc: Exception) -> None:
        """Traduce excepciones de dominio a códigos HTTP JSON estructurados."""
        if isinstance(exc, ErrorTareaNoEncontrada):
            msg = str(exc.args[0] if exc.args else exc)
            self._enviar_json(
                HTTPStatus.NOT_FOUND,
                {"ok": False, "codigo": "NO_ENCONTRADA", "error": msg},
            )
        elif isinstance(exc, ErrorDependenciaCircular):
            self._enviar_json(
                HTTPStatus.BAD_REQUEST,
                {"ok": False, "codigo": "DEPENDENCIA_CIRCULAR", "error": str(exc)},
            )
        elif isinstance(exc, ErrorTareaBloqueada):
            self._enviar_json(
                HTTPStatus.BAD_REQUEST,
                {"ok": False, "codigo": "TAREA_BLOQUEADA", "error": str(exc)},
            )
        elif isinstance(exc, ErrorValidacionTarea):
            self._enviar_json(
                HTTPStatus.BAD_REQUEST,
                {"ok": False, "codigo": "ERROR_VALIDACION", "error": str(exc)},
            )
        else:
            self._enviar_json(
                HTTPStatus.INTERNAL_SERVER_ERROR,
                {"ok": False, "codigo": "ERROR_INTERNO", "error": f"Error: {exc}"},
            )

    def _responder_listado_tareas(self, parametros: Dict[str, list[str]]) -> None:
        """Procesa GET /api/tareas con filtros y búsqueda."""
        busqueda = (
            parametros.get("busqueda", [None])[0]
            or parametros.get("q", [None])[0]
            or parametros.get("buscar", [None])[0]
        )
        tareas = self.gestor.listar_tareas(
            estado=parametros.get("estado", [None])[0],
            prioridad=parametros.get("prioridad", [None])[0],
            busqueda=busqueda,
            etiqueta=parametros.get("etiqueta", [None])[0],
            vencidas=_parse_bool_param(parametros.get("vencidas", [None])[0]),
        )
        self._enviar_json(
            HTTPStatus.OK,
            {
                "ok": True,
                "total_filtradas": len(tareas),
                "tareas": tareas,
                "estadisticas": self.gestor.obtener_estadisticas(),
            },
        )

    def _despachar_get(self, ruta: str, parametros: Dict[str, list[str]]) -> None:
        """Despacha rutas GET estáticas y de API REST."""
        coincidencia = re.match(r"^/api/tareas/([^/]+)/?$", ruta)
        if ruta in ("/", "/index.html"):
            self._enviar_archivo_estatico(DIRECTORIO_ESTATICO / "index.html")
        elif ruta.startswith("/static/"):
            relativo = ruta[len("/static/"):]
            ruta_segura = (DIRECTORIO_ESTATICO / relativo).resolve()
            if not str(ruta_segura).startswith(str(DIRECTORIO_ESTATICO.resolve())):
                self._enviar_json(
                    HTTPStatus.FORBIDDEN, {"ok": False, "error": "Acceso denegado."}
                )
            else:
                self._enviar_archivo_estatico(ruta_segura)
        elif ruta in ("/styles.css", "/app.js"):
            self._enviar_archivo_estatico(DIRECTORIO_ESTATICO / ruta.lstrip("/"))
        elif ruta in ("/api/estadisticas", "/api/estadisticas/"):
            est = self.gestor.obtener_estadisticas()
            self._enviar_json(
                HTTPStatus.OK, {"ok": True, "estadisticas": est, **est}
            )
        elif ruta in ("/api/tareas", "/api/tareas/"):
            self._responder_listado_tareas(parametros)
        elif coincidencia:
            tarea = self.gestor.obtener_tarea(coincidencia.group(1))
            self._enviar_json(HTTPStatus.OK, {"ok": True, "tarea": tarea})
        else:
            self._enviar_json(
                HTTPStatus.NOT_FOUND,
                {"ok": False, "error": f"Ruta '{ruta}' no encontrada."},
            )

    def do_OPTIONS(self) -> None:  # pylint: disable=invalid-name
        """Responde peticiones preflight CORS."""
        self.send_response(HTTPStatus.NO_CONTENT)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header(
            "Access-Control-Allow-Methods", "GET, POST, PUT, PATCH, DELETE, OPTIONS"
        )
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_GET(self) -> None:  # pylint: disable=invalid-name
        """Atiende solicitudes HTTP GET."""
        url = urlparse(self.path)
        try:
            self._despachar_get(unquote(url.path), parse_qs(url.query))
        except (ErrorValidacionTarea, ErrorTareaNoEncontrada, OSError) as exc:
            self._manejar_excepcion_negocio(exc)

    def do_POST(self) -> None:  # pylint: disable=invalid-name
        """Atiende solicitudes HTTP POST para crear tareas y cambiar estado."""
        ruta = unquote(urlparse(self.path).path)
        try:
            if ruta in ("/api/tareas", "/api/tareas/"):
                datos = self._leer_cuerpo_json()
                nueva = self.gestor.crear_tarea(
                    datos.get("titulo", ""),
                    datos.get("descripcion", ""),
                    datos.get("prioridad", "media"),
                    datos.get("estado", "pendiente"),
                    datos.get("fecha_limite"),
                    datos.get("etiquetas", []),
                    datos.get("dependencias", []),
                    datos.get("id"),
                )
                self._enviar_json(
                    HTTPStatus.CREATED,
                    {
                        "ok": True,
                        "mensaje": "Tarea creada correctamente.",
                        "tarea": nueva,
                        "estadisticas": self.gestor.obtener_estadisticas(),
                    },
                )
                return

            coincidencia_comp = re.match(r"^/api/tareas/([^/]+)/completar/?$", ruta)
            if coincidencia_comp:
                actualizada = self.gestor.completar_tarea(coincidencia_comp.group(1))
                self._enviar_json(
                    HTTPStatus.OK,
                    {
                        "ok": True,
                        "mensaje": "Tarea marcada como completada.",
                        "tarea": actualizada,
                        "estadisticas": self.gestor.obtener_estadisticas(),
                    },
                )
                return

            coincidencia_est = re.match(r"^/api/tareas/([^/]+)/estado/?$", ruta)
            if coincidencia_est:
                datos = self._leer_cuerpo_json()
                nuevo_estado = datos.get("estado", "")
                actualizada = self.gestor.cambiar_estado(
                    coincidencia_est.group(1), nuevo_estado
                )
                self._enviar_json(
                    HTTPStatus.OK,
                    {
                        "ok": True,
                        "mensaje": f"Estado actualizado a '{nuevo_estado}'.",
                        "tarea": actualizada,
                        "estadisticas": self.gestor.obtener_estadisticas(),
                    },
                )
                return

            self._enviar_json(
                HTTPStatus.NOT_FOUND,
                {"ok": False, "error": f"Ruta POST '{ruta}' no encontrada."},
            )
        except (ErrorValidacionTarea, ErrorTareaNoEncontrada, OSError) as exc:
            self._manejar_excepcion_negocio(exc)

    def do_PUT(self) -> None:  # pylint: disable=invalid-name
        """Atiende solicitudes HTTP PUT."""
        self._manejar_actualizacion_http()

    def do_PATCH(self) -> None:  # pylint: disable=invalid-name
        """Atiende solicitudes HTTP PATCH."""
        self._manejar_actualizacion_http()

    def _manejar_actualizacion_http(self) -> None:
        """Procesa PUT/PATCH para completar o actualizar tareas."""
        ruta = unquote(urlparse(self.path).path)
        try:
            coincidencia_comp = re.match(r"^/api/tareas/([^/]+)/completar/?$", ruta)
            if coincidencia_comp:
                actualizada = self.gestor.completar_tarea(coincidencia_comp.group(1))
                self._enviar_json(
                    HTTPStatus.OK,
                    {
                        "ok": True,
                        "mensaje": "Tarea marcada como completada.",
                        "tarea": actualizada,
                        "estadisticas": self.gestor.obtener_estadisticas(),
                    },
                )
                return

            coincidencia_tarea = re.match(r"^/api/tareas/([^/]+)/?$", ruta)
            if coincidencia_tarea:
                cambios = self._leer_cuerpo_json()
                actualizada = self.gestor.actualizar_tarea(
                    coincidencia_tarea.group(1), cambios
                )
                self._enviar_json(
                    HTTPStatus.OK,
                    {
                        "ok": True,
                        "mensaje": "Tarea actualizada correctamente.",
                        "tarea": actualizada,
                        "estadisticas": self.gestor.obtener_estadisticas(),
                    },
                )
                return

            self._enviar_json(
                HTTPStatus.NOT_FOUND,
                {"ok": False, "error": f"Ruta de actualización '{ruta}' no encontrada."},
            )
        except (ErrorValidacionTarea, ErrorTareaNoEncontrada, OSError) as exc:
            self._manejar_excepcion_negocio(exc)

    def do_DELETE(self) -> None:  # pylint: disable=invalid-name
        """Atiende solicitudes HTTP DELETE."""
        ruta = unquote(urlparse(self.path).path)
        try:
            coincidencia = re.match(r"^/api/tareas/([^/]+)/?$", ruta)
            if coincidencia:
                eliminada = self.gestor.eliminar_tarea(coincidencia.group(1))
                self._enviar_json(
                    HTTPStatus.OK,
                    {
                        "ok": True,
                        "mensaje": "Tarea eliminada correctamente.",
                        "tarea": eliminada,
                        "estadisticas": self.gestor.obtener_estadisticas(),
                    },
                )
                return

            self._enviar_json(
                HTTPStatus.NOT_FOUND,
                {"ok": False, "error": f"Ruta DELETE '{ruta}' no encontrada."},
            )
        except (ErrorValidacionTarea, ErrorTareaNoEncontrada, OSError) as exc:
            self._manejar_excepcion_negocio(exc)


def crear_servidor(
    host: str = "127.0.0.1",
    puerto: int = PUERTO_DEFECTO,
    ruta_archivo: str | Path = RUTA_JSON_DEFECTO,
) -> Tuple[ThreadingHTTPServer, GestorTareas]:
    """Crea y configura una instancia del servidor HTTP con su GestorTareas."""
    gestor = GestorTareas(ruta_archivo=ruta_archivo)

    class ManejadorConfigurado(ManejadorTareasHTTP):
        """Subclase aislada que enlaza la instancia del gestor."""

    ManejadorConfigurado.gestor = gestor
    servidor = ThreadingHTTPServer((host, puerto), ManejadorConfigurado)
    return servidor, gestor


def main() -> None:
    """Punto de entrada CLI para el servidor HTTP."""
    parser = argparse.ArgumentParser(
        description="Servidor Web de Lista de Tareas en Python estándar."
    )
    parser.add_argument("--host", default=os.environ.get("HOST", "127.0.0.1"))
    parser.add_argument(
        "--port",
        "--puerto",
        dest="puerto",
        type=int,
        default=int(os.environ.get("PORT", PUERTO_DEFECTO)),
    )
    parser.add_argument(
        "--archivo",
        default=os.environ.get("TAREAS_JSON", str(RUTA_JSON_DEFECTO)),
    )
    args = parser.parse_args()

    servidor, _ = crear_servidor(
        host=args.host, puerto=args.puerto, ruta_archivo=args.archivo
    )
    print(f"Servidor iniciado en http://localhost:{args.puerto}")
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        print("\nDeteniendo el servidor...")
    finally:
        servidor.server_close()


if __name__ == "__main__":
    main()
