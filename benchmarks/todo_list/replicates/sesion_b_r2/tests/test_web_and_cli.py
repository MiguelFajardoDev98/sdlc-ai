"""Pruebas de integración HTTP REST, interfaz estática y CLI."""

from __future__ import annotations

import json
from pathlib import Path
import threading
from typing import Any, Iterator
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import pytest

from todo_list.cli import parse_args, run_server
from todo_list.web import MAX_BODY_BYTES, TodoWebServer, create_app_server


def _http_call(
    base_url: str,
    method: str,
    path: str,
    payload: dict[str, Any] | str | None = None,
    headers: dict[str, str] | None = None,
) -> tuple[int, dict[str, str], bytes]:
    """Ejecuta una petición HTTP real y retorna código, cabeceras y cuerpo."""
    body_bytes: bytes | None = None
    req_headers = dict(headers or {})
    if isinstance(payload, dict):
        body_bytes = json.dumps(payload).encode("utf-8")
        req_headers.setdefault("Content-Type", "application/json")
    elif isinstance(payload, str):
        body_bytes = payload.encode("utf-8")

    request = Request(f"{base_url}{path}", data=body_bytes, headers=req_headers, method=method)
    try:
        with urlopen(request, timeout=5) as response:
            return response.status, dict(response.headers.items()), response.read()
    except HTTPError as exc:
        return exc.code, dict(exc.headers.items()), exc.read()


@pytest.fixture(name="live_server")
def fixture_live_server(tmp_path: Path) -> Iterator[tuple[str, TodoWebServer]]:
    """Levanta un servidor HTTP real en un puerto efímero para pruebas end-to-end."""
    server = create_app_server(tmp_path / "tasks.json", host="127.0.0.1", port=0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    host, port = server.server_address[:2]
    try:
        yield f"http://{host}:{port}", server
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


def test_web_serves_spanish_ui_and_static_assets(live_server: tuple[str, TodoWebServer]) -> None:
    """Verifica carga de HTML en español, CSS, JS y protección contra path traversal."""
    base_url, _ = live_server

    status, headers, body = _http_call(base_url, "GET", "/")
    assert status == 200
    assert "text/html" in headers["Content-Type"]
    html = body.decode("utf-8")
    assert '<html lang="es">' in html
    assert "Gestor de Tareas" in html

    css_status, css_headers, _ = _http_call(base_url, "GET", "/static/styles.css")
    assert css_status == 200
    assert "text/css" in css_headers["Content-Type"]

    js_status, js_headers, _ = _http_call(base_url, "GET", "/static/app.js")
    assert js_status == 200
    assert "application/javascript" in js_headers["Content-Type"]

    missing_status, _, _ = _http_call(base_url, "GET", "/static/no_existe.js")
    assert missing_status == 404

    traversal_status, _, _ = _http_call(base_url, "GET", "/static/../models.py")
    assert traversal_status == 403

    backslash_status, _, _ = _http_call(base_url, "GET", "/static/sub%5Cfile.js")
    assert backslash_status == 403


def test_api_crud_and_dependencies(
    live_server: tuple[str, TodoWebServer],
) -> None:
    """Verifica flujo CRUD completo, bloqueo de completado y prevención de ciclos."""
    base_url, _ = live_server

    health_status, _, health_body = _http_call(base_url, "GET", "/api/health")
    assert health_status == 200
    assert json.loads(health_body) == {"status": "ok"}

    status_a, _, body_a = _http_call(
        base_url,
        "POST",
        "/api/tasks",
        {"title": "Paso 1", "priority": "alta", "due_date": "2026-11-20", "tags": ["backend"]},
    )
    assert status_a == 201
    id_a = json.loads(body_a)["task"]["id"]

    status_b, _, body_b = _http_call(
        base_url,
        "POST",
        "/api/tasks",
        {"title": "Paso 2", "description": "Depende del paso 1", "depends_on": [id_a]},
    )
    assert status_b == 201
    id_b = json.loads(body_b)["task"]["id"]

    blocked = _http_call(base_url, "POST", f"/api/tasks/{id_b}/complete", "{}")
    assert blocked[0] == 409
    assert json.loads(blocked[2])["error"]["code"] == "DEPENDENCY_ERROR"

    cycle = _http_call(
        base_url, "PATCH", f"/api/tasks/{id_a}", {"depends_on": [id_b]}
    )
    assert cycle[0] == 409
    assert json.loads(cycle[2])["error"]["code"] == "CIRCULAR_DEPENDENCY"

    put_resp = _http_call(
        base_url, "PUT", f"/api/tasks/{id_a}", {"status": "en_progreso"}
    )
    assert put_resp[0] == 200
    assert json.loads(put_resp[2])["task"]["status"] == "en_progreso"

    assert _http_call(base_url, "POST", f"/api/tasks/{id_a}/complete")[0] == 200
    assert _http_call(base_url, "POST", f"/api/tasks/{id_b}/complete")[0] == 200

    del_resp = _http_call(base_url, "DELETE", f"/api/tasks/{id_a}")
    assert del_resp[0] == 200
    assert json.loads(del_resp[2])["deleted_id"] == id_a


def test_api_filters_get_and_summary(
    live_server: tuple[str, TodoWebServer],
) -> None:
    """Verifica consulta individual, filtros combinados y resumen de vencidas."""
    base_url, _ = live_server

    _, _, body_a = _http_call(
        base_url,
        "POST",
        "/api/tasks",
        {"title": "Tarea vencida", "priority": "alta", "due_date": "2026-11-20"},
    )
    task_a = json.loads(body_a)["task"]
    _http_call(
        base_url,
        "POST",
        "/api/tasks",
        {"title": "Tarea bloqueada", "priority": "media", "depends_on": [task_a["id"]]},
    )

    list_status, _, list_body = _http_call(
        base_url, "GET", "/api/tasks?status=pendiente&priority=alta&q=vencida"
    )
    assert list_status == 200
    assert json.loads(list_body)["count"] == 1

    get_status, _, get_body = _http_call(base_url, "GET", f"/api/tasks/{task_a['id']}")
    assert get_status == 200
    assert json.loads(get_body)["task"]["title"] == "Tarea vencida"

    summary_status, _, summary_body = _http_call(
        base_url, "GET", "/api/summary?reference_date=2026-11-29"
    )
    assert summary_status == 200
    summary = json.loads(summary_body)["summary"]
    assert summary["total"] == 2
    assert summary["overdue"] == 1
    assert summary["blocked"] == 1


def test_api_error_handling_for_malformed_requests(
    live_server: tuple[str, TodoWebServer],
) -> None:
    """Verifica respuestas 400, 404 y 422 ante entradas inválidas y rutas desconocidas."""
    base_url, _ = live_server

    assert _http_call(base_url, "GET", "/api/desconocido")[0] == 404
    assert _http_call(base_url, "POST", "/api/tasks/extra/ruta", "{}")[0] == 404
    assert _http_call(base_url, "PUT", "/api/desconocido", "{}")[0] == 404
    assert _http_call(base_url, "DELETE", "/api/desconocido")[0] == 404
    assert _http_call(base_url, "GET", "/api/tasks/no-existe")[0] == 404
    assert _http_call(base_url, "DELETE", "/api/tasks/no-existe")[0] == 404
    assert _http_call(base_url, "POST", "/api/tasks/no-existe/complete")[0] == 404

    assert _http_call(base_url, "POST", "/api/tasks", "no-json")[0] == 400
    assert _http_call(base_url, "POST", "/api/tasks", "[]")[0] == 400
    assert _http_call(base_url, "POST", "/api/tasks", "")[0] == 400
    assert _http_call(base_url, "POST", "/api/tasks", None)[0] == 400
    assert (
        _http_call(
            base_url,
            "POST",
            "/api/tasks",
            "{}",
            headers={"Content-Length": str(MAX_BODY_BYTES + 1)},
        )[0]
        == 400
    )

    missing_title = _http_call(base_url, "POST", "/api/tasks", {"description": "sin titulo"})
    assert missing_title[0] == 422

    bad_filter = _http_call(base_url, "GET", "/api/tasks?status=invalido")
    assert bad_filter[0] == 422

    bad_summary = _http_call(base_url, "GET", "/api/summary?reference_date=bad-date")
    assert bad_summary[0] == 422

    bad_patch = _http_call(base_url, "PATCH", "/api/tasks/id1", {"campo_extra": 1})
    assert bad_patch[0] == 422


def test_cli_parse_args_and_run_server(tmp_path: Path) -> None:
    """Verifica parseo de argumentos CLI y ciclo de arranque/cierre en run_server."""
    args = parse_args(["--host", "127.0.0.1", "--port", "9090", "--data-file", "custom.json"])
    assert args.host == "127.0.0.1"
    assert args.port == 9090
    assert args.data_file == "custom.json"

    class FakeServer:
        """Servidor simulado para verificar invocación desde run_server."""

        def __init__(self) -> None:
            self.server_address = ("127.0.0.1", 8123)
            self.closed = False

        def serve_forever(self) -> None:
            """Simula interrupción por teclado del usuario."""
            raise KeyboardInterrupt

        def server_close(self) -> None:
            """Registra el cierre limpio del servidor."""
            self.closed = True

    fake = FakeServer()
    exit_code = run_server(
        ["--data-file", str(tmp_path / "cli.json"), "--port", "0"],
        server_factory=lambda _df, _h, _p: fake,  # type: ignore[arg-type, return-value]
    )
    assert exit_code == 0
    assert fake.closed is True
