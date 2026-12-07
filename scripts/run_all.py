#!/usr/bin/env python3
"""Orquestador multiplataforma (Linux, macOS, Windows) de Quality Gates SDLC-AI.

Reemplaza la dependencia exclusiva de Bash (`run.sh`) ejecutando en Python estándar
los cuatro bloques del repositorio: arnés raíz, `case_studies/docx_to_markdown`,
`case_studies/retail_inventory`, `case_studies/todo_list` y la batería ciega A/B.

Uso:
    python scripts/run_all.py [all|harness|docx|retail|todo]
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from typing import List, Optional

ROOT_DIR = Path(__file__).resolve().parent.parent


def _run(cmd: List[str], cwd: Path, pythonpath: Optional[Path] = None) -> None:
    """Ejecuta un subproceso con codificación UTF-8 garantizada."""
    env = os.environ.copy()
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    if pythonpath is not None:
        env["PYTHONPATH"] = str(pythonpath)
    rel_cwd = cwd.relative_to(ROOT_DIR) if cwd != ROOT_DIR else "."
    print(f"  $ {' '.join(cmd)}  (cwd={rel_cwd})")
    subprocess.run(cmd, cwd=str(cwd), env=env, check=True)


def run_harness() -> None:
    """Ejecuta las pruebas de contrato de gobernanza y habilidades del arnés raíz."""
    print("[PASO 1] Verificando contratos de gobernanza y habilidades del arnés agéntico...")
    _run([sys.executable, "-m", "pytest", "tests/"], cwd=ROOT_DIR, pythonpath=ROOT_DIR)
    print("  [OK] Arnés operativo y contratos de agentes certificados.\n")


def run_docx() -> None:
    """Certifica Pylint y cobertura del subproyecto docx_to_markdown."""
    print("[PASO 2] Verificando Caso de Estudio Base: case_studies/docx_to_markdown/...")
    sub_dir = ROOT_DIR / "case_studies" / "docx_to_markdown"
    src_dir = sub_dir / "src"
    _run(
        [sys.executable, "-m", "pylint", "src/docx_to_markdown", "tests"],
        cwd=sub_dir,
        pythonpath=src_dir,
    )
    _run(
        [
            sys.executable,
            "-m",
            "pytest",
            "tests/",
            "--cov=src/docx_to_markdown",
            "--cov-report=term-missing",
        ],
        cwd=sub_dir,
        pythonpath=src_dir,
    )
    print("  [OK] Caso de estudio docx_to_markdown certificado.\n")


def run_retail() -> None:
    """Certifica pruebas, cobertura, Pylint y ejecución E2E de retail_inventory."""
    print("[PASO 3] Verificando Caso de Estudio 1: case_studies/retail_inventory/...")
    sub_dir = ROOT_DIR / "case_studies" / "retail_inventory"
    _run(
        [sys.executable, "-m", "pytest", "tests/", "--cov=src", "--cov-report=term-missing"],
        cwd=sub_dir,
        pythonpath=sub_dir,
    )
    _run([sys.executable, "-m", "pylint", "src/"], cwd=sub_dir, pythonpath=sub_dir)
    _run([sys.executable, "src/main.py"], cwd=sub_dir, pythonpath=sub_dir)
    print("  [OK] Caso de estudio retail_inventory certificado.\n")


def run_todo() -> None:
    """Certifica pruebas, Pylint, servidor HTTP y batería ciega A/B de todo_list."""
    print("[PASO 4] Verificando Caso de Estudio 2: case_studies/todo_list/ y Benchmark A/B...")
    sub_dir = ROOT_DIR / "case_studies" / "todo_list"
    src_dir = sub_dir / "src"
    _run(
        [
            sys.executable,
            "-m",
            "pytest",
            "tests/",
            "--cov=src/todo_list",
            "--cov-report=term-missing",
        ],
        cwd=sub_dir,
        pythonpath=src_dir,
    )
    _run(
        [sys.executable, "-m", "pylint", "src/todo_list", "tests"],
        cwd=sub_dir,
        pythonpath=src_dir,
    )
    _run(
        [sys.executable, "-m", "todo_list.web", "--check", "--port", "8082"],
        cwd=sub_dir,
        pythonpath=src_dir,
    )
    chaos_script = str(ROOT_DIR / "benchmarks" / "todo_list" / "blind_chaos_suite.py")
    _run([sys.executable, chaos_script], cwd=ROOT_DIR)
    print("  [OK] Caso de estudio todo_list y batería ciega certificados.\n")


def main() -> None:
    """Punto de entrada CLI para ejecutar bloques individuales o la suite completa."""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")

    target = sys.argv[1] if len(sys.argv) > 1 else "all"
    runners = {
        "harness": [run_harness],
        "docx": [run_docx],
        "retail": [run_retail],
        "todo": [run_todo],
        "benchmark": [run_todo],
        "all": [run_harness, run_docx, run_retail, run_todo],
    }
    if target not in runners:
        print("Uso: python scripts/run_all.py [all|harness|docx|retail|todo]")
        sys.exit(1)

    print("=" * 80)
    print("  SDLC-AI: Runner Multiplataforma de Quality Gates")
    print("=" * 80)
    for fn in runners[target]:
        fn()
    print("=" * 80)
    print("  VERIFICACIÓN MULTIPLATAFORMA COMPLETADA SIN ERRORES")
    print("=" * 80)


if __name__ == "__main__":
    main()
