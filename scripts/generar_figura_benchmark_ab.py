#!/usr/bin/env python3
"""Regenera la Figura del Experimento Comparativo A/B (n = 3 réplicas por condición)
a 300 DPI incorporando medias, desviaciones estándar, retrabajo y costo en tokens.
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT_DIR = Path(__file__).resolve().parent.parent
BENCH_JSON = ROOT_DIR / "docs" / "agent_efficiency_benchmark.json"
OUT_PNG = ROOT_DIR / "Entregables" / "imagenes" / "figura_10_benchmark_comparativo_ab.png"


def main() -> None:
    data = json.loads(BENCH_JSON.read_text(encoding="utf-8"))
    sb = data["summary_n3"]["baseline"]
    ss = data["summary_n3"]["sdlc_ai"]
    rem_s = data["remediation_experiment_a1"]["ai_assisted_remediation_seconds"]

    fig, axes = plt.subplots(1, 3, figsize=(14.5, 5.2), dpi=300)
    fig.patch.set_facecolor("#FFFFFF")

    c_base = "#64748B"
    c_rem = "#F59E0B"
    c_sdlc = "#2563EB"

    # Panel A: Tiempo de generación y retrabajo (en minutos)
    ax1 = axes[0]
    labels_t = ["Línea Base\n(Media n=3)", "Línea Base A1\n(+Retrabajo)", "SDLC-AI\n(Media n=3)"]
    means_min = [
        sb["latency_seconds"]["mean"] / 60.0,
        474.0 / 60.0,
        ss["latency_seconds"]["mean"] / 60.0,
    ]
    stds_min = [
        sb["latency_seconds"]["std"] / 60.0,
        0.0,
        ss["latency_seconds"]["std"] / 60.0,
    ]
    x1 = np.arange(len(labels_t))
    ax1.bar(x1[0], means_min[0], yerr=stds_min[0], capsize=5, color=c_base, width=0.52, edgecolor="#1E293B")
    ax1.bar(x1[1], 474.0 / 60.0, color=c_base, width=0.52, edgecolor="#1E293B", label="Generación")
    ax1.bar(x1[1], rem_s / 60.0, bottom=474.0 / 60.0, color=c_rem, width=0.52, edgecolor="#1E293B", label="Retrabajo asistido A1")
    ax1.bar(x1[2], means_min[2], yerr=stds_min[2], capsize=5, color=c_sdlc, width=0.52, edgecolor="#1E293B")

    ax1.text(x1[0], means_min[0] + stds_min[0] + 0.35, f"{means_min[0]:.2f} m".replace(".", ","), ha="center", fontsize=8.5, fontweight="bold")
    ax1.text(x1[1], (474.0 + rem_s) / 60.0 + 0.35, f"{(474.0 + rem_s) / 60.0:.2f} m".replace(".", ","), ha="center", fontsize=8.5, fontweight="bold")
    ax1.text(x1[2], means_min[2] + stds_min[2] + 0.35, f"{means_min[2]:.2f} m".replace(".", ","), ha="center", fontsize=8.5, fontweight="bold")

    ax1.set_xticks(x1)
    ax1.set_xticklabels(labels_t, fontsize=8.5, fontweight="bold")
    ax1.set_ylabel("Tiempo (minutos)", fontsize=9.5, fontweight="bold")
    ax1.set_ylim(0, 16.5)
    ax1.set_title("A. Tiempo Bruto vs. Retrabajo", fontsize=10.5, fontweight="bold", pad=10)
    ax1.grid(axis="y", linestyle="--", alpha=0.35)
    ax1.legend(loc="upper left", fontsize=8)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)

    # Panel B: Indicadores de calidad (Media +/- s, n=3)
    ax2 = axes[1]
    metrics_b = ["Pylint\n(/10 x10)", "Cobertura\n(pytest-cov)", "Batería Ciega\n(10 casos)"]
    base_vals = [
        sb["pylint_score"]["mean"] * 10.0,
        sb["coverage_percent"]["mean"],
        sb["blind_chaos_percent"]["mean"],
    ]
    base_errs = [
        sb["pylint_score"]["std"] * 10.0,
        sb["coverage_percent"]["std"],
        sb["blind_chaos_percent"]["std"],
    ]
    sdlc_vals = [
        ss["pylint_score"]["mean"] * 10.0,
        ss["coverage_percent"]["mean"],
        ss["blind_chaos_percent"]["mean"],
    ]
    sdlc_errs = [
        ss["pylint_score"]["std"] * 10.0,
        ss["coverage_percent"]["std"],
        ss["blind_chaos_percent"]["std"],
    ]
    x2 = np.arange(len(metrics_b))
    w = 0.34
    b_bars = ax2.bar(x2 - w / 2, base_vals, yerr=base_errs, capsize=4, width=w, color=c_base, edgecolor="#1E293B", label="Línea Base (n=3)")
    s_bars = ax2.bar(x2 + w / 2, sdlc_vals, yerr=sdlc_errs, capsize=4, width=w, color=c_sdlc, edgecolor="#1E293B", label="SDLC-AI (n=3)")

    for bar, err, val in zip(b_bars, base_errs, base_vals):
        ax2.text(bar.get_x() + bar.get_width() / 2, val + err + 1.8, f"{val:.1f}%".replace(".", ","), ha="center", fontsize=8, fontweight="bold")
    for bar, err, val in zip(s_bars, sdlc_errs, sdlc_vals):
        ax2.text(bar.get_x() + bar.get_width() / 2, val + err + 1.8, f"{val:.1f}%".replace(".", ","), ha="center", fontsize=8, fontweight="bold")

    ax2.set_xticks(x2)
    ax2.set_xticklabels(metrics_b, fontsize=8.5, fontweight="bold")
    ax2.set_ylabel("Porcentaje / Escala 0–100", fontsize=9.5, fontweight="bold")
    ax2.set_ylim(0, 118)
    ax2.set_title("B. Calidad y Resiliencia (Media ± s)", fontsize=10.5, fontweight="bold", pad=10)
    ax2.grid(axis="y", linestyle="--", alpha=0.35)
    ax2.legend(loc="lower right", fontsize=8)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)

    # Panel C: Deuda técnica residual vs Artefactos formales + Tokens
    ax3 = axes[2]
    metrics_c = ["Alertas\nPylint", "Fallos\nTC-09", "Artefactos\nFormales", "Tokens\n(miles)"]
    c_base_vals = [
        sb["pylint_warnings"]["mean"],
        3.0,  # 3/3 fallos en TC-09 en Línea Base
        0.0,
        sb["estimated_total_tokens"]["mean"] / 1000.0,
    ]
    c_sdlc_vals = [
        ss["pylint_warnings"]["mean"],
        0.0,  # 0/3 fallos en TC-09 en SDLC-AI
        5.0,
        ss["estimated_total_tokens"]["mean"] / 1000.0,
    ]
    x3 = np.arange(len(metrics_c))
    ax3.bar(x3 - w / 2, c_base_vals, width=w, color=c_base, edgecolor="#1E293B", label="Línea Base")
    ax3.bar(x3 + w / 2, c_sdlc_vals, width=w, color=c_sdlc, edgecolor="#1E293B", label="SDLC-AI")

    for idx, (bv, sv) in enumerate(zip(c_base_vals, c_sdlc_vals)):
        ax3.text(x3[idx] - w / 2, bv + 1.2, f"{bv:.1f}".replace(".", ",") if bv % 1 else f"{int(bv)}", ha="center", fontsize=8, fontweight="bold")
        ax3.text(x3[idx] + w / 2, sv + 1.2, f"{sv:.1f}".replace(".", ",") if sv % 1 else f"{int(sv)}", ha="center", fontsize=8, fontweight="bold")

    ax3.set_xticks(x3)
    ax3.set_xticklabels(metrics_c, fontsize=8.5, fontweight="bold")
    ax3.set_ylabel("Conteo / Miles de tokens", fontsize=9.5, fontweight="bold")
    ax3.set_ylim(0, 72)
    ax3.set_title("C. Deuda Técnica, Artefactos y Costo", fontsize=10.5, fontweight="bold", pad=10)
    ax3.grid(axis="y", linestyle="--", alpha=0.35)
    ax3.legend(loc="upper left", fontsize=8)
    ax3.spines["top"].set_visible(False)
    ax3.spines["right"].set_visible(False)

    fig.suptitle(
        "Experimento Controlado A/B (n = 3 réplicas por condición): Línea Base vs. Marco SDLC-AI",
        fontsize=12.5,
        fontweight="bold",
        y=0.98,
    )
    plt.tight_layout(rect=[0, 0.02, 1, 0.93])
    OUT_PNG.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT_PNG, dpi=300)
    plt.close(fig)
    print(f"Figura actualizada: {OUT_PNG}")


if __name__ == "__main__":
    main()
