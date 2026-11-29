"""Configuración compartida y fixtures base para la suite de pruebas."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
import sys
from typing import Callable

import pytest

SRC_DIR = str(Path(__file__).resolve().parents[1] / "src")
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

from todo_list.repository import JsonTaskRepository  # noqa: E402  pylint: disable=wrong-import-position
from todo_list.service import TaskService  # noqa: E402  pylint: disable=wrong-import-position


def make_incremental_clock(initial: datetime | None = None) -> Callable[[], datetime]:
    """Crea un reloj determinista que avanza un segundo en cada llamada."""
    state = {"current": initial or datetime(2026, 11, 29, 12, 0, 0, tzinfo=timezone.utc)}

    def _tick() -> datetime:
        moment = state["current"]
        state["current"] = moment.replace(second=(moment.second + 1) % 60)
        return moment

    return _tick


@pytest.fixture(name="repo")
def fixture_repo(tmp_path: Path) -> JsonTaskRepository:
    """Provee un repositorio JSON aislado en un directorio temporal."""
    return JsonTaskRepository(tmp_path / "data" / "tasks.json")


@pytest.fixture(name="clock")
def fixture_clock() -> Callable[[], datetime]:
    """Provee un reloj determinista para pruebas de servicio."""
    return make_incremental_clock()


@pytest.fixture(name="service")
def fixture_service(
    repo: JsonTaskRepository, clock: Callable[[], datetime]
) -> TaskService:
    """Provee un TaskService respaldado por repositorio temporal y reloj fijo."""
    return TaskService(repository=repo, clock=clock)
