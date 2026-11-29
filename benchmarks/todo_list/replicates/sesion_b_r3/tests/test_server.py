"""Pruebas de integración HTTP REST, archivos estáticos y CLI."""

from __future__ import annotations

from collections.abc import Iterator
from http.client import HTTPConnection
import json
from pathlib import Path
import threading
from typing import Any
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import pytest

from todo_list import __main__ as cli_main
from todo_list.server import TodoHTTPServer, create_server


@pytest.fixture(name="live_server")
def fixture_live_server(tmp_path: Path) -> Iterator[tuple[TodoHTTPServer, str]]:
    """Levanta un servidor HTTP real en un puerto efímero de localhost."""
    server = create_server(host="127.0.0.1", port=0, data_file=tmp_path / "api_tasks.json")
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    host, port = server.server_address[:2]
    base_url = f"http://{host}:{port}"
    try:
        yield server, base_url
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


def _request_json(
    url: str,
    method: str = "GET",
    payload: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
) -> tuple[int, dict[str, Any]]:
    """Ejecuta una petición HTTP y retorna (status_code, body_json)."""
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req_headers = {"Content-Type": "application/json"} if payload is not None else {}
    if headers:
        req_headers.update(headers)
    req = Request(url, data=data, headers=req_headers, method=method)
    try:
        with urlopen(req, timeout=5) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except HTTPError as err:
        return err.code, json.loads(err.read().decode("utf-8"))


def _request_raw(
    url: str,
    method: str = "GET",
    raw_body: bytes | None = None,
    headers: dict[str, str] | None = None,
) -> tuple[int, str, str]:
    """Ejecuta una petición HTTP sin parseo automático de JSON."""
    req = Request(url, data=raw_body, headers=headers or {}, method=method)
    try:
        with urlopen(req, timeout=5) as resp:
            return (
                resp.status,
                resp.headers.get("Content-Type", ""),
                resp.read().decode("utf-8"),
            )
    except HTTPError as err:
        return (
            err.code,
            err.headers.get("Content-Type", ""),
            err.read().decode("utf-8"),
        )


def test_static_frontend_and_health(live_server: tuple[TodoHTTPServer, str]) -> None:
    """Verifica el servido del panel web español, CSS, JS, health y protección de rutas."""
    _, base_url = live_server

    status_html, ctype_html, body_html = _request_raw(f"{base_url}/")
    assert status_html == 200
    assert "text/html" in ctype_html
    assert 'lang="es"' in body_html
    assert "Gestor Inteligente de Tareas" in body_html

    status_css, ctype_css, _ = _request_raw(f"{base_url}/static/styles.css")
    assert status_css == 200
    assert "text/css" in ctype_css

    status_js, ctype_js, _ = _request_raw(f"{base_url}/static/app.js")
    assert status_js == 200
    assert "javascript" in ctype_js

    status_traversal, _, _ = _request_raw(f"{base_url}/static/../models.py")
    assert status_traversal == 404

    code, health = _request_json(f"{base_url}/api/health")
    assert code == 200
    assert health == {"status": "ok"}


def test_http_crud_and_dependencies(live_server: tuple[TodoHTTPServer, str]) -> None:
    """Verifica creación, bloqueo de completado y prevención de ciclos vía REST."""
    _, base_url = live_server

    code1, dep_task = _request_json(
        f"{base_url}/api/tasks",
        method="POST",
        payload={
            "title": "Preparar datos",
            "priority": "alta",
            "due_date": "2026-11-01",
            "tags": ["etl"],
        },
    )
    assert code1 == 201
    dep_id = dep_task["id"]

    code2, child_task = _request_json(
        f"{base_url}/api/tasks",
        method="POST",
        payload={
            "title": "Entrenar modelo",
            "priority": "media",
            "depends_on": [dep_id],
        },
    )
    assert code2 == 201
    child_id = child_task["id"]

    code_block, err_block = _request_json(
        f"{base_url}/api/tasks/{child_id}/complete",
        method="POST",
        payload={},
    )
    assert code_block == 409
    assert err_block["error"]["code"] == "DEPENDENCY_BLOCKED"

    code_cyc, err_cyc = _request_json(
        f"{base_url}/api/tasks/{dep_id}",
        method="PUT",
        payload={"depends_on": [child_id]},
    )
    assert code_cyc == 409
    assert err_cyc["error"]["code"] == "CIRCULAR_DEPENDENCY"

    code_done, done_dep = _request_json(
        f"{base_url}/api/tasks/{dep_id}/complete",
        method="POST",
        payload={},
    )
    assert code_done == 200
    assert done_dep["status"] == "completada"


def test_http_filters_summary_and_delete(
    live_server: tuple[TodoHTTPServer, str],
) -> None:
    """Verifica PATCH, filtros, resumen de vencidas y borrado seguro/forzado."""
    _, base_url = live_server

    parent = _request_json(
        f"{base_url}/api/tasks",
        method="POST",
        payload={"title": "Base", "status": "completada"},
    )[1]
    child = _request_json(
        f"{base_url}/api/tasks",
        method="POST",
        payload={
            "title": "Entrenar modelo",
            "depends_on": [parent["id"]],
        },
    )[1]

    status_code, patched = _request_json(
        f"{base_url}/api/tasks/{child['id']}",
        method="PATCH",
        payload={"status": "en_progreso", "due_date": "2026-11-10"},
    )
    assert status_code == 200
    assert patched["status"] == "en_progreso"

    status_code, list_resp = _request_json(
        f"{base_url}/api/tasks?overdue=true&reference_date=2026-11-29&search=modelo"
    )
    assert status_code == 200
    assert len(list_resp["tasks"]) == 1
    assert list_resp["summary"]["overdue"] == 1

    status_code, summary = _request_json(
        f"{base_url}/api/summary?reference_date=2026-11-29"
    )
    assert status_code == 200
    assert summary["total"] == 2
    assert summary["overdue"] == 1

    status_code, single = _request_json(f"{base_url}/api/tasks/{child['id']}")
    assert status_code == 200
    assert single["id"] == child["id"]

    status_code, err_del = _request_json(
        f"{base_url}/api/tasks/{parent['id']}",
        method="DELETE",
    )
    assert status_code == 409
    assert err_del["error"]["code"] == "DEPENDENCY_BLOCKED"

    status_code, del_resp = _request_json(
        f"{base_url}/api/tasks/{parent['id']}?force=true",
        method="DELETE",
    )
    assert status_code == 200
    assert del_resp == {"deleted": True, "id": parent["id"]}


def test_http_error_edges_and_cli(
    live_server: tuple[TodoHTTPServer, str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verifica errores HTTP 400, 404, 413, 415 y entrada CLI."""
    server, base_url = live_server

    assert _request_json(
        f"{base_url}/api/tasks",
        method="POST",
        payload={"description": "sin título"},
    )[0] == 400
    assert _request_json(f"{base_url}/api/tasks/no-existe")[0] == 404
    assert _request_json(f"{base_url}/api/desconocido")[0] == 404
    assert _request_json(f"{base_url}/api/desconocido", method="PUT", payload={})[0] == 404
    assert _request_json(f"{base_url}/api/desconocido", method="DELETE")[0] == 404
    assert _request_json(f"{base_url}/api/desconocido", method="POST", payload={})[0] == 404

    code_415, _, _ = _request_raw(
        f"{base_url}/api/tasks",
        method="POST",
        raw_body=b'{"title":"x"}',
        headers={"Content-Type": "text/plain"},
    )
    assert code_415 == 415

    code_400, _, _ = _request_raw(
        f"{base_url}/api/tasks",
        method="POST",
        raw_body=b"{bad-json",
        headers={"Content-Type": "application/json"},
    )
    assert code_400 == 400

    host, port = server.server_address[:2]
    conn = HTTPConnection(host, port, timeout=5)
    try:
        conn.putrequest("POST", "/api/tasks")
        conn.putheader("Content-Type", "application/json")
        conn.putheader("Content-Length", "1048577")
        conn.endheaders()
        resp = conn.getresponse()
        assert resp.status == 413
    finally:
        conn.close()

    args = cli_main.parse_args(
        ["--host", "0.0.0.0", "--port", "9090", "--data-file", "t.json"]
    )
    assert args.host == "0.0.0.0"
    assert args.port == 9090
    assert args.data_file == Path("t.json")

    captured: dict[str, Any] = {}

    def fake_run_server(**kwargs: Any) -> None:
        captured.update(kwargs)

    monkeypatch.setattr(cli_main, "run_server", fake_run_server)
    cli_main.main(["--host", "127.0.0.1", "--port", "8123", "--data-file", "d.json"])
    assert captured == {"host": "127.0.0.1", "port": 8123, "data_file": Path("d.json")}
