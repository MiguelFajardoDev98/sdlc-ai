#!/usr/bin/env python3
"""Genera las Figuras 1 y 7 actualizadas a 300 DPI con matplotlib (sin rutas locales).

- Figura 1 (`figura_01_estructura_arnes.png`): Estructura modular actual del arnés
  multiproyecto (raíz agnóstica, `case_studies/`, `benchmarks/`, `scripts/` y 11 skills).
- Figura 7 (`figura_05_ejecucion_pipeline_retail.png`): Consola limpia de ejecución
  multiplataforma (`python3 scripts/run_all.py retail`) con 30 pruebas, 90% cov,
  Pylint 10.00/10, 450 SKUs, TQS 7.78% y Delta T 79.04%.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib import patches

BASE_DIR = Path(__file__).resolve().parents[2]
ENTREGABLES_IMG = BASE_DIR / "Entregables" / "imagenes"
DOCS_IMG = BASE_DIR / "docs" / "imagenes"


def _save_both(fig: plt.Figure, filename: str) -> None:
    ENTREGABLES_IMG.mkdir(parents=True, exist_ok=True)
    DOCS_IMG.mkdir(parents=True, exist_ok=True)
    dest1 = ENTREGABLES_IMG / filename
    fig.savefig(dest1, dpi=300, bbox_inches="tight", facecolor=fig.get_facecolor(), edgecolor="none")
    shutil.copy2(dest1, DOCS_IMG / filename)
    plt.close(fig)
    print(f"[OK] Generada: {dest1}")


def build_figura_01_estructura_arnes() -> None:
    """Genera la Figura 1: Arquitectura modular del arnés y catálogo de 11 skills."""
    fig, ax = plt.subplots(figsize=(15.5, 8.6), dpi=300)
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 100)
    ax.axis("off")
    fig.patch.set_facecolor("#FFFFFF")
    ax.set_facecolor("#FFFFFF")

    ax.text(
        50, 96.5,
        "Estructura Modular del Framework SDLC-AI y Catálogo de Habilidades",
        ha="center", va="center", fontsize=14, fontweight="bold", color="#1A365D"
    )
    ax.text(
        50, 93.3,
        "Desacoplamiento entre el motor de gobernanza en raíz y los casos de estudio aislados en case_studies/",
        ha="center", va="center", fontsize=10, fontstyle="italic", color="#4A5568"
    )

    # Panel izquierdo: Árbol real del repositorio
    left_box = patches.FancyBboxPatch(
        (2.0, 4.0), 47.0, 86.0,
        boxstyle="round,pad=0.6,rounding_size=1.2",
        facecolor="#0F172A", edgecolor="#1E293B", linewidth=1.8
    )
    ax.add_patch(left_box)
    ax.text(
        4.0, 87.2,
        "REPOSITORIO PÚBLICO: sdlc-ai/ (Arquitectura Multiproyecto)",
        ha="left", va="center", fontsize=9.8, fontweight="bold", color="#38BDF8", fontfamily="monospace"
    )

    tree_lines = [
        ("SDLC-AI/  (Motor y Gobernanza Universal)", "#F8FAFC", True),
        ("├── .agents/skills/          # 11 habilidades modulares (carga progresiva)", "#93C5FD", False),
        ("├── .opencode/               # 6 agentes + /feature, /approve-spec, /status", "#93C5FD", False),
        ("├── .github/workflows/ci.yml # CI Ubuntu + Windows (permissions: read)", "#93C5FD", False),
        ("├── AGENTS.md                # Contratos de rol y política de contexto", "#CBD5E1", False),
        ("├── ANTIGRAVITY.md           # Máquina de 10 estados y handoffs YAML", "#CBD5E1", False),
        ("├── MEMORY.md                # Cronograma, estado vivo y ADRs 001-008", "#CBD5E1", False),
        ("├── docs/                    # constitution.md, runbook, CONTEXTO, benchmark", "#CBD5E1", False),
        ("├── scripts/", "#CBD5E1", False),
        ("│   ├── run_all.py           # Orquestador multiplataforma (CI/CD)", "#86EFAC", False),
        ("│   ├── validate_agent_harness.py  # Verificador de contratos del arnés", "#86EFAC", False),
        ("│   └── thesis/              # Scripts de figuras, métricas y auditoría APA 7", "#94A3B8", False),
        ("├── tests/test_agent_harness.py    # 4 pruebas de contrato del arnés", "#86EFAC", False),
        ("├── run.sh · pyproject.toml · requirements.txt · LICENSE (MIT)", "#CBD5E1", False),
        ("│", "#475569", False),
        ("├── case_studies/            # LOS 3 PROYECTOS GENERADOS CON AGENTES", "#FBBF24", True),
        ("│   ├── docx_to_markdown/    # Validación base: 19 tests, 97% cov, Pylint 10", "#34D399", False),
        ("│   ├── retail_inventory/    # Caso principal: 30 tests, 90% cov, F1=0.9606", "#34D399", False),
        ("│   └── todo_list/           # Sesión B1 A/B: 12 tests, 97% cov, Pylint 10", "#34D399", False),
        ("│", "#475569", False),
        ("└── benchmarks/todo_list/    # Experimento A/B (n=3: A1-A3 vs B1-B3 + caos)", "#F472B6", True),
    ]
    y_pos = 83.2
    for txt, col, bold in tree_lines:
        ax.text(
            3.8, y_pos, txt, ha="left", va="center",
            fontsize=7.6, color=col, fontfamily="monospace",
            fontweight="bold" if bold else "normal"
        )
        y_pos -= 3.85

    # Panel derecho: Catálogo de 11 skills y capas de gobernanza
    right_box = patches.FancyBboxPatch(
        (51.5, 4.0), 46.5, 86.0,
        boxstyle="round,pad=0.6,rounding_size=1.2",
        facecolor="#F8FAFC", edgecolor="#CBD5E1", linewidth=1.8
    )
    ax.add_patch(right_box)
    ax.text(
        74.75, 87.2,
        "GOBERNANZA, CARGA PROGRESIVA Y SEGURIDAD",
        ha="center", va="center", fontsize=10.5, fontweight="bold", color="#1E3A8A"
    )

    cards = [
        (
            53.5, 65.5, 42.5, 18.5, "#EFF6FF", "#2563EB",
            "1. Catálogo de 11 Habilidades (.agents/skills/)",
            "• Ingeniería y Documentos: python_architect, web_engineering,\n"
            "  document_conversion (activadas según dominio del task_id)\n"
            "• Analítica y Datos: data_science, big_data, math_statistics,\n"
            "  business_intelligence\n"
            "• Negocio y Retail: retail_strategist, logistics_distribution,\n"
            "  product_analysis, sales_market"
        ),
        (
            53.5, 44.5, 42.5, 18.5, "#ECFDF5", "#059669",
            "2. Política de Contexto y Contratos (.opencode/ + docs/)",
            "• Carga progresiva: cada rol carga solo las skills pertinentes\n"
            "• Handoffs mínimos en YAML (objetivo, entradas, restricciones)\n"
            "• Puertas de calidad (docs/constitution.md): Pylint ≥ 7.0 (meta 10),\n"
            "  Pytest-cov ≥ 80%, Macro F1 ≥ 0.80, ΔT ≥ 30%\n"
            "• Compuerta humana obligatoria: WAITING_APPROVAL (/approve-spec)"
        ),
        (
            53.5, 23.5, 42.5, 18.5, "#FFFBEB", "#D97706",
            "3. Controles de Seguridad, Privacidad y CI",
            "• Credenciales en .env (excluido por .gitignore; sin claves en Git)\n"
            "• Controles OWASP: cabeceras CSP/nosniff/DENY en todo_list,\n"
            "  anti-path traversal en docx_to_markdown y anti-fórmulas Excel\n"
            "• GitHub Actions CI (Ubuntu + Windows, Python 3.11/3.12,\n"
            "  permissions: contents: read, pip install -r requirements.txt)"
        ),
        (
            53.5, 6.5, 42.5, 14.5, "#F5F3FF", "#7C3AED",
            "4. Resumen Verificado del Ecosistema (65 Pruebas + Caos)",
            "• 4 pruebas de contrato del arnés raíz + 19 docx + 30 retail + 12 todo\n"
            "• Pylint 10.00/10 en los 3 casos de estudio · Cobertura 90%–97%\n"
            "• Batería ciega A/B (n=3): 93.3 ± 5.8% (SDLC-AI) vs 73.3 ± 5.8%"
        ),
    ]

    for x, y, w, h, fc, ec, title, body in cards:
        card = patches.FancyBboxPatch(
            (x, y), w, h,
            boxstyle="round,pad=0.35,rounding_size=0.9",
            facecolor=fc, edgecolor=ec, linewidth=1.6
        )
        ax.add_patch(card)
        ax.text(x + 1.2, y + h - 2.3, title, ha="left", va="center", fontsize=9.3, fontweight="bold", color=ec)
        ax.text(x + 1.2, y + h / 2.0 - 1.3, body, ha="left", va="center", fontsize=7.9, color="#1E293B", linespacing=1.35)

    _save_both(fig, "figura_01_estructura_arnes.png")


def build_figura_05_consola_retail() -> None:
    """Genera la Figura 7 capturando la ejecución real de scripts/run_all.py retail."""
    env = os.environ.copy()
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUNBUFFERED"] = "1"
    res = subprocess.run(
        [sys.executable, "-u", "scripts/run_all.py", "retail"],
        cwd=str(BASE_DIR),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        check=True,
    )
    raw = res.stdout
    # Sanitizar rutas locales por si apareciera el path del equipo
    raw = raw.replace(str(BASE_DIR), "~/sdlc-ai")
    raw = re.sub(r"/usr/bin/python3", "python3", raw)

    # Extraer líneas clave manteniendo fielmente la salida real de pytest, pylint y main.py
    kept: list[str] = [
        "$ python3 scripts/run_all.py retail",
        "",
    ]
    for line in raw.splitlines():
        if line.startswith("tests/test_") and ("PASSED" in line or "100%" in line):
            continue
        if line.startswith("collecting") or line.startswith("plugins:") or line.startswith("cachedir:"):
            continue
        if line.strip() == "":
            if kept and kept[-1] != "":
                kept.append("")
            continue
        kept.append(line)

    # Compactar bloque de tests individual si quedara muy largo; conservar tabla completa de cobertura, pylint y resumen
    final_lines: list[str] = []
    for ln in kept:
        if len(ln) > 106:
            ln = ln[:103] + "..."
        final_lines.append(ln)

    fig, ax = plt.subplots(figsize=(13.5, 8.2), dpi=300)
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 100)
    ax.axis("off")
    fig.patch.set_facecolor("#FFFFFF")
    ax.set_facecolor("#FFFFFF")

    term = patches.FancyBboxPatch(
        (1.5, 2.0), 97.0, 96.0,
        boxstyle="round,pad=0.4,rounding_size=1.2",
        facecolor="#0D1117", edgecolor="#30363D", linewidth=1.8
    )
    ax.add_patch(term)

    # Barra superior tipo terminal
    header = patches.FancyBboxPatch(
        (1.5, 92.5), 97.0, 5.5,
        boxstyle="round,pad=0.4,rounding_size=1.0",
        facecolor="#161B22", edgecolor="#30363D", linewidth=1.0
    )
    ax.add_patch(header)
    for cx, col in ((4.0, "#FF5F56"), (6.0, "#FFBD2E"), (8.0, "#27C93F")):
        ax.add_patch(patches.Circle((cx, 95.25), radius=0.75, facecolor=col))
    ax.text(
        50, 95.25,
        "Terminal — Verificación Automatizada de Quality Gates (case_studies/retail_inventory/)",
        ha="center", va="center", fontsize=9.2, fontweight="bold", color="#C9D1D9", fontfamily="monospace"
    )

    y = 89.2
    step = min(2.45, 84.0 / max(len(final_lines), 1))
    for ln in final_lines:
        color = "#E6EDF3"
        weight = "normal"
        if ln.startswith("$ "):
            color, weight = "#58A6FF", "bold"
        elif "PASSED" in ln or "passed in" in ln or "[OK]" in ln or "10.00/10" in ln or "VERIFICACIÓN" in ln or "Hipótesis Aprobada: True" in ln:
            color, weight = "#3FB950", "bold"
        elif ln.startswith("TOTAL") or "Delta T" in ln or "Tasa de Quiebre" in ln:
            color, weight = "#F2CC60", "bold"
        elif ln.startswith("=") or ln.startswith("-") or ln.startswith("  $ "):
            color = "#8B949E"
        elif "INFO" in ln:
            color = "#79C0FF"

        ax.text(3.2, y, ln, ha="left", va="center", fontsize=7.6, color=color, fontfamily="monospace", fontweight=weight)
        y -= step

    _save_both(fig, "figura_05_ejecucion_pipeline_retail.png")


def main() -> None:
    """Genera las Figuras 1 y 7 actualizadas."""
    build_figura_01_estructura_arnes()
    build_figura_05_consola_retail()


if __name__ == "__main__":
    main()
