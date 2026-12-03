#!/usr/bin/env python3
"""Generador de alta precisión para la Figura 2: Flujo Metodológico en Dos Etapas.

Utiliza matplotlib para garantizar un diseño vectorial sin solapamiento de líneas,
textos o cajas, con corredor limpio inter-etapas y tipografía académica a 300 DPI.
"""

from pathlib import Path
import shutil
import matplotlib.pyplot as plt
from matplotlib import patches

BASE_DIR = Path(__file__).resolve().parents[2]
ENTREGABLES_IMG = BASE_DIR / "Entregables" / "imagenes"
DOCS_IMG = BASE_DIR / "docs" / "imagenes"


def draw_methodological_flowchart(output_path: Path) -> None:
    """Dibuja el diagrama metodológico en dos etapas sin solapamientos."""
    fig, ax = plt.subplots(figsize=(16.5, 10.0), dpi=300)
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 100)
    ax.axis("off")

    fig.patch.set_facecolor("#FFFFFF")
    ax.set_facecolor("#FFFFFF")

    # =========================================================================
    # CONTENEDOR 1: ETAPA 1 (FASE DE ESPECIFICACIÓN ASISTIDA) -> y=52..97
    # =========================================================================
    box_e1 = patches.FancyBboxPatch(
        (2.5, 52.0), 95.0, 45.0,
        boxstyle="round,pad=0.6,rounding_size=1.5",
        facecolor="#F4F8FC", edgecolor="#2B6CB0",
        linewidth=2.2, linestyle="--"
    )
    ax.add_patch(box_e1)

    ax.text(
        50, 94.8,
        "ETAPA 1: FASE DE ESPECIFICACIÓN ASISTIDA (COLABORACIÓN INVESTIGADOR - AGENTES)",
        ha="center", va="center", fontsize=12.5, fontweight="bold", color="#1A365D"
    )
    ax.text(
        50, 92.2,
        "Objetivo: Transformar la necesidad en requisitos formales EARS sin ambigüedades antes de escribir código",
        ha="center", va="center", fontsize=9.5, fontstyle="italic", color="#4A5568"
    )

    # Cajas Etapa 1: 5 nodos de ancho 14.4 con separación de 4.5 unidades entre bordes visibles
    # x_starts: 4.5, 23.4, 42.3, 61.2, 80.1 (pad=0.35 -> bordes en +-0.35)
    e1_nodes = [
        {
            "x": 4.5, "w": 14.4, "fc": "#EBF8FF", "ec": "#3182CE", "lw": 1.8,
            "t1": "INVESTIGADOR", "t1c": "#2B6CB0",
            "t2": "HUMANO", "t2c": "#2B6CB0", "t2_mono": False,
            "body": "• Elicitación de negocio\n• Reglas del problema\n• Validación de supuestos\n• Criterios de aceptación",
            "bc": "#2D3748",
        },
        {
            "x": 23.4, "w": 14.4, "fc": "#EBF8FF", "ec": "#3182CE", "lw": 1.8,
            "t1": "AGENTE ANALISTA", "t1c": "#2B6CB0",
            "t2": "(Analyst_Agent)", "t2c": "#4A5568", "t2_mono": False,
            "body": "• Desglose en historias\n• Sintaxis formal EARS\n• Criterios Gherkin\n• Carga de skills",
            "bc": "#2D3748",
        },
        {
            "x": 42.3, "w": 14.4, "fc": "#EDF2F7", "ec": "#718096", "lw": 1.8,
            "t1": "BORRADOR SRS", "t1c": "#2D3748",
            "t2": "(spec_draft.md)", "t2c": "#4A5568", "t2_mono": True,
            "body": "• Historias de Usuario\n• Cláusulas EARS\n• Reglas de frontera\n• Sin aprobar aún",
            "bc": "#4A5568",
        },
        {
            "x": 61.2, "w": 14.4, "fc": "#FFF5F5", "ec": "#E53E3E", "lw": 1.8,
            "t1": "AGENTE AUDITOR", "t1c": "#9B2C2C",
            "t2": "(Auditor_Agent)", "t2c": "#742A2A", "t2_mono": False,
            "body": "• Detecta ambigüedades\n• Exige verificabilidad\n• audit_report.md\n• Dictamen final",
            "bc": "#4A5568",
        },
        {
            "x": 80.1, "w": 15.2, "fc": "#FEFCBF", "ec": "#D69E2E", "lw": 2.0,
            "t1": "PUNTO DE CONTROL", "t1c": "#B7791F",
            "t2": "WAITING_APPROVAL", "t2c": "#975A16", "t2_mono": True,
            "body": "Pausa de seguridad:\nRequiere aprobación\nhumana explícita",
            "bc": "#744210",
        },
    ]

    for nd in e1_nodes:
        cx = nd["x"] + nd["w"] / 2.0
        box = patches.FancyBboxPatch(
            (nd["x"], 70.5), nd["w"], 17.5,
            boxstyle="round,pad=0.35,rounding_size=0.9",
            facecolor=nd["fc"], edgecolor=nd["ec"], linewidth=nd["lw"]
        )
        ax.add_patch(box)
        ax.text(cx, 85.0, nd["t1"], ha="center", va="center", fontsize=9.5, fontweight="bold", color=nd["t1c"])
        ax.text(
            cx, 82.3, nd["t2"], ha="center", va="center",
            fontsize=8.3 if nd["t2_mono"] else 8.8,
            fontfamily="monospace" if nd["t2_mono"] else "sans-serif",
            fontstyle="normal" if nd["t2_mono"] else "italic",
            fontweight="bold" if nd["t2"] == "HUMANO" else "normal",
            color=nd["t2c"],
        )
        ax.text(cx, 76.0, nd["body"], ha="center", va="center", fontsize=7.8, color=nd["bc"], linespacing=1.3)

    # Flechas horizontales Etapa 1 con fondo sólido para cero solapamientos
    e1_arrows = [
        (19.25, 23.05, "<->", "#2B6CB0", "Requerimientos\ny alcance", True),
        (38.15, 41.95, "->", "#2B6CB0", "Emite borrador\nEARS", False),
        (57.05, 60.85, "<->", "#C53030", "Auditoría\nestricta", True),
        (75.95, 79.75, "->", "#DD6B20", "Dictamen\naprobado", False),
    ]
    for x0, x1, style, col, lbl, bold in e1_arrows:
        ax.annotate(
            "", xy=(x1, 79.2), xytext=(x0, 79.2),
            arrowprops=dict(arrowstyle=style, color=col, lw=2.0)
        )
        ax.text(
            (x0 + x1) / 2.0, 81.2, lbl, ha="center", va="bottom",
            fontsize=7.4, fontweight="bold" if bold else "normal", color=col,
            bbox=dict(facecolor="#F4F8FC", edgecolor="none", pad=1.2),
        )

    # Fila inferior de Etapa 1: Aprobación humana -> Comando -> Requisito Congelado
    ax.annotate(
        "", xy=(87.7, 63.0), xytext=(87.7, 70.15),
        arrowprops=dict(arrowstyle="->", color="#D69E2E", lw=2.0)
    )
    ax.text(
        89.0, 66.6, "Validación\nhumana", ha="left", va="center",
        fontsize=7.6, color="#B7791F", fontweight="bold",
        bbox=dict(facecolor="#F4F8FC", edgecolor="none", pad=1.0),
    )

    p_cmd = patches.FancyBboxPatch(
        (53.5, 55.2), 40.5, 7.4,
        boxstyle="round,pad=0.35,rounding_size=0.8",
        facecolor="#FEFCBF", edgecolor="#D69E2E", linewidth=1.6
    )
    ax.add_patch(p_cmd)
    ax.text(73.75, 60.1, "COMANDO DE AUTORIZACIÓN:  /approve-spec sprint_XX", ha="center", va="center", fontsize=8.6, fontfamily="monospace", fontweight="bold", color="#975A16")
    ax.text(73.75, 57.2, "El investigador humano valida formalmente que el SRS cumple los objetivos", ha="center", va="center", fontsize=7.6, color="#744210")

    ax.annotate(
        "", xy=(48.0, 58.9), xytext=(53.15, 58.9),
        arrowprops=dict(arrowstyle="->", color="#2B6CB0", lw=2.2)
    )

    p_srs = patches.FancyBboxPatch(
        (6.0, 54.8), 41.5, 8.2,
        boxstyle="round,pad=0.35,rounding_size=1.0",
        facecolor="#EBF8FF", edgecolor="#2B6CB0", linewidth=2.2
    )
    ax.add_patch(p_srs)
    ax.text(26.75, 60.3, "REQUISITO CONGELADO E INMUTABLE (spec.md v1.0)", ha="center", va="center", fontsize=9.8, fontweight="bold", color="#1A365D")
    ax.text(26.75, 57.0, "Línea base formal de ingeniería • Handoff contractual para el pipeline autónomo", ha="center", va="center", fontsize=7.9, color="#2B6CB0")

    # =========================================================================
    # CORREDOR BLANCO INTER-ETAPAS (y=44.6..51.4) PARA TRANSICIÓN LIMPIA
    # =========================================================================
    ax.annotate(
        "", xy=(26.75, 44.6), xytext=(26.75, 54.45),
        arrowprops=dict(arrowstyle="->", color="#22543D", lw=3.0)
    )
    ax.text(
        28.3, 48.0,
        "Transición de Estado: Despacho del Sprint al Pipeline Autónomo",
        ha="left", va="center", fontsize=9.0, fontweight="bold", color="#22543D",
        bbox=dict(facecolor="#FFFFFF", edgecolor="none", pad=1.8),
    )

    # =========================================================================
    # CONTENEDOR 2: ETAPA 2 (PIPELINE DE EJECUCIÓN AUTÓNOMA) -> y=2..44
    # =========================================================================
    box_e2 = patches.FancyBboxPatch(
        (2.5, 2.0), 95.0, 42.0,
        boxstyle="round,pad=0.6,rounding_size=1.5",
        facecolor="#F0FFF4", edgecolor="#2F855A",
        linewidth=2.2
    )
    ax.add_patch(box_e2)

    ax.text(
        50, 41.8,
        "ETAPA 2: PIPELINE DE EJECUCIÓN AUTÓNOMA (SIN INTERVENCIÓN HUMANA)",
        ha="center", va="center", fontsize=12.5, fontweight="bold", color="#22543D"
    )
    ax.text(
        50, 39.2,
        "Ejecución en ciclo cerrado guiada por contratos técnicos, TDD y compuertas automáticas de calidad",
        ha="center", va="center", fontsize=9.5, fontstyle="italic", color="#2F855A"
    )

    # Nodos Etapa 2: 4 cajas con >= 4.2 unidades de separación entre bordes visibles
    # Arquitecto: x=4.5..22.5 (w=18.0)
    # Desarrollador: x=27.5..46.0 (w=18.5)
    # Tester: x=51.5..73.5 (w=22.0)
    # DevOps: x=78.5..95.5 (w=17.0)
    e2_nodes = [
        (4.5, 18.0, "AGENTE ARQUITECTO", "(Architect_Agent)",
         "• Diseño modular TDD\n• Contratos de datos\n• Diagramas Mermaid\n• Firmas tipadas\n\nArtefacto de salida:\nspecs/sprint_XX/plan.md"),
        (27.5, 18.5, "AGENTE DESARROLLADOR", "(Developer_Agent)",
         "• Codificación en Python\n• Tipado estático PEP 484\n• Convenciones PEP 8\n• Desacoplamiento modular\n\nArtefacto de salida:\nsrc/*.py"),
        (51.5, 22.0, "AGENTE TESTER (QA)", "(Tester_Agent — Closed-Loop QA)",
         "• Suites automatizadas: tests/test_*.py\n• Cobertura estructural: pytest-cov ≥ 80%\n• Calidad estática: pylint ≥ 7.0 (meta 10/10)\n• Precisión analítica: Macro F1 ≥ 0.80\n\nArtefacto de salida: logs/qa_report.json"),
        (78.5, 17.0, "AGENTE DEVOPS", "(DevOps_Agent)",
         "• Ejecución: run.sh / run_all.py\n• Empaquetado y portabilidad\n• Exportación de reportes\n• Consolidación de telemetría:\n  logs/execution_metrics.json"),
    ]

    for x, w, title, sub, body in e2_nodes:
        cx = x + w / 2.0
        box = patches.FancyBboxPatch(
            (x, 8.5), w, 25.5,
            boxstyle="round,pad=0.35,rounding_size=1.0",
            facecolor="#E6FFFA", edgecolor="#319795", linewidth=1.9
        )
        ax.add_patch(box)
        ax.text(cx, 31.2, title, ha="center", va="center", fontsize=9.6, fontweight="bold", color="#234E52")
        ax.text(cx, 28.6, sub, ha="center", va="center", fontsize=8.5, fontstyle="italic", color="#285E61")
        ax.text(cx, 18.5, body, ha="center", va="center", fontsize=7.6, color="#234E52", linespacing=1.35)

    # Flecha Arquitecto -> Desarrollador
    ax.annotate(
        "", xy=(27.15, 21.2), xytext=(22.85, 21.2),
        arrowprops=dict(arrowstyle="->", color="#2F855A", lw=2.2)
    )
    ax.text(
        25.0, 23.2, "Diseño Técnico\n(plan.md)", ha="center", va="bottom", fontsize=7.6, color="#22543D",
        bbox=dict(facecolor="#F0FFF4", edgecolor="none", pad=1.2),
    )

    # Bucle cerrado Desarrollador <-> Tester
    ax.annotate(
        "", xy=(51.15, 25.2), xytext=(46.35, 25.2),
        arrowprops=dict(arrowstyle="->", color="#2F855A", lw=2.0)
    )
    ax.text(
        48.75, 27.0, "Código para\nverificación", ha="center", va="bottom", fontsize=7.2, color="#22543D",
        bbox=dict(facecolor="#F0FFF4", edgecolor="none", pad=1.2),
    )

    ax.annotate(
        "", xy=(46.35, 16.5), xytext=(51.15, 16.5),
        arrowprops=dict(arrowstyle="->", color="#C53030", lw=2.0)
    )
    ax.text(
        48.75, 14.3, "Reporte fallos\n(iteración ≤ 5)", ha="center", va="top", fontsize=7.2, color="#C53030", fontweight="bold",
        bbox=dict(facecolor="#F0FFF4", edgecolor="none", pad=1.2),
    )

    # Flecha Tester -> DevOps
    ax.annotate(
        "", xy=(78.15, 21.2), xytext=(73.85, 21.2),
        arrowprops=dict(arrowstyle="->", color="#2F855A", lw=2.2)
    )
    ax.text(
        76.0, 23.2, "Quality Gates\nSuperados", ha="center", va="bottom", fontsize=7.6, fontweight="bold", color="#22543D",
        bbox=dict(facecolor="#F0FFF4", edgecolor="none", pad=1.2),
    )

    plt.tight_layout()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    plt.savefig(output_path, dpi=300, bbox_inches="tight", facecolor=fig.get_facecolor(), edgecolor="none")
    plt.close(fig)
    print(f"[OK] Diagrama metodológico generado exitosamente en: {output_path}")


def main() -> None:
    """Genera y sincroniza la Figura 2 en Entregables/ y docs/."""
    dest1 = ENTREGABLES_IMG / "figura_02_diagrama_metodologico.png"
    dest2 = DOCS_IMG / "figura_02_diagrama_metodologico.png"
    draw_methodological_flowchart(dest1)
    if DOCS_IMG.exists():
        shutil.copy2(dest1, dest2)
        print(f"[OK] Copiado a: {dest2}")


if __name__ == "__main__":
    main()
