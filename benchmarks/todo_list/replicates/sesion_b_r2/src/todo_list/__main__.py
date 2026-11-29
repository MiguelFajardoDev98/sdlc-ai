"""Punto de entrada ejecutable mediante `python -m todo_list`."""

from __future__ import annotations

import sys

from todo_list.cli import run_server

if __name__ == "__main__":  # pragma: no cover
    sys.exit(run_server())
