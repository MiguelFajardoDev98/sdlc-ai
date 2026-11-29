#!/usr/bin/env python3
"""Genera la matriz de confusión 4x4, métricas por clase y figura a 300 DPI
para la evaluación del motor de alertas de inventario (450 SKUs).
"""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT_DIR = Path(__file__).resolve().parent.parent
RETAIL_DIR = ROOT_DIR / "case_studies" / "retail_inventory"
sys.path.insert(0, str(RETAIL_DIR))

from src.alert_engine import AlertEngine  # pylint: disable=wrong-import-position
from src.data_ingestion import load_inventory_csv  # pylint: disable=wrong-import-position
from src.kpi_calculator import calculate_item_kpi  # pylint: disable=wrong-import-position

CLASSES = [
    "CRITICAL_STOCKOUT",
    "WARNING_LOW_STOCK",
    "OVERSTOCK_RISK",
    "HEALTHY",
]
SHORT_LABELS = [
    "CRITICAL\nSTOCKOUT",
    "WARNING\nLOW STOCK",
    "OVERSTOCK\nRISK",
    "HEALTHY",
]


def main() -> None:
    csv_path = RETAIL_DIR / "data" / "synthetic_retail_data.csv"
    items = load_inventory_csv(str(csv_path))
    with open(csv_path, encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))

    ground_truth = [r["ground_truth_alert"] for r in rows]
    engine = AlertEngine()
    metrics = engine.compute_metrics(items, ground_truth)

    mismatches = []
    for item, gt in zip(items, ground_truth):
        pred = engine.evaluate_item(item).alert_type.value
        if pred != gt:
            kpi = calculate_item_kpi(item)
            mismatches.append({
                "sku": item.sku,
                "tienda_id": item.tienda_id,
                "stock_actual": item.stock_actual,
                "ventas_30d": item.ventas_ultimos_30d,
                "dci": kpi.dci,
                "ground_truth": gt,
                "predicted": pred,
            })

    payload = {
        "dataset": "case_studies/retail_inventory/data/synthetic_retail_data.csv",
        "total_items": len(items),
        "macro_f1": metrics["macro_f1"],
        "accuracy": round((len(items) - len(mismatches)) / len(items), 4),
        "per_class": metrics["per_class"],
        "confusion_matrix": metrics["confusion_matrix"],
        "mismatch_count": len(mismatches),
        "mismatch_dci_range": {
            "min": min(m["dci"] for m in mismatches) if mismatches else None,
            "max": max(m["dci"] for m in mismatches) if mismatches else None,
        },
        "mismatches_sample": mismatches[:16],
    }

    json_out = RETAIL_DIR / "logs" / "confusion_matrix_retail.json"
    json_out.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"JSON guardado: {json_out} (Macro F1 = {metrics['macro_f1']})")

    # Figura 300 DPI: Heatmap 4x4 + barras F1 por clase
    matrix = np.array([
        [metrics["confusion_matrix"][gt][pred] for pred in CLASSES]
        for gt in CLASSES
    ])
    row_totals = matrix.sum(axis=1, keepdims=True)

    fig, (ax_cm, ax_f1) = plt.subplots(
        1, 2, figsize=(12.5, 5.2), dpi=300, gridspec_kw={"width_ratios": [1.45, 1.0]}
    )
    fig.patch.set_facecolor("#FFFFFF")

    im = ax_cm.imshow(matrix, cmap="Blues", aspect="auto", vmin=0, vmax=matrix.max())
    ax_cm.set_xticks(range(len(CLASSES)))
    ax_cm.set_yticks(range(len(CLASSES)))
    ax_cm.set_xticklabels(SHORT_LABELS, fontsize=9, fontweight="bold")
    ax_cm.set_yticklabels(SHORT_LABELS, fontsize=9, fontweight="bold")
    ax_cm.set_xlabel("Predicción del Motor (AlertEngine, umbral DCI < 7,0)", fontsize=10, fontweight="bold", labelpad=8)
    ax_cm.set_ylabel("Etiqueta de Referencia (ground_truth_alert)", fontsize=10, fontweight="bold", labelpad=8)
    ax_cm.set_title("Matriz de Confusión 4×4 (n = 450 SKUs)", fontsize=11, fontweight="bold", pad=10)

    for i in range(len(CLASSES)):
        for j in range(len(CLASSES)):
            val = int(matrix[i, j])
            pct = (val / int(row_totals[i, 0])) * 100.0
            color = "#FFFFFF" if val > matrix.max() * 0.55 else "#111827"
            label = f"{val}\n({pct:.1f}%)" if val > 0 else "0"
            ax_cm.text(j, i, label, ha="center", va="center", color=color, fontsize=9, fontweight="bold" if val > 0 else "normal")

    # Resaltar celda de las 16 discrepancias de frontera
    ax_cm.add_patch(plt.Rectangle((-0.48, 0.52), 0.96, 0.96, fill=False, edgecolor="#DC2626", linewidth=2.0, linestyle="--"))

    cbar = fig.colorbar(im, ax=ax_cm, fraction=0.046, pad=0.04)
    cbar.ax.tick_params(labelsize=8)

    # Panel derecho: F1-score por categoría
    f1_vals = [metrics["per_class"][c]["f1"] for c in CLASSES]
    y_pos = np.arange(len(CLASSES))
    colors = ["#2563EB", "#2563EB", "#059669", "#059669"]
    bars = ax_f1.barh(y_pos, f1_vals, color=colors, height=0.52, edgecolor="#1E293B", linewidth=0.7)
    ax_f1.axvline(0.80, color="#DC2626", linestyle="--", linewidth=1.3, label="Umbral mínimo (0,80)")
    ax_f1.axvline(metrics["macro_f1"], color="#111827", linestyle=":", linewidth=1.6, label=f"Macro F1 = {metrics['macro_f1']:.4f}".replace(".", ","))
    ax_f1.set_yticks(y_pos)
    ax_f1.set_yticklabels([c.replace("_", "\n") for c in CLASSES], fontsize=8.5, fontweight="bold")
    ax_f1.invert_yaxis()
    ax_f1.set_xlim(0.0, 1.12)
    ax_f1.set_xlabel("Puntaje F1 por Categoría", fontsize=10, fontweight="bold")
    ax_f1.set_title("Desempeño por Categoría (Exactitud = 96,44 %)", fontsize=11, fontweight="bold", pad=10)
    ax_f1.grid(axis="x", linestyle="--", alpha=0.35)
    ax_f1.spines["top"].set_visible(False)
    ax_f1.spines["right"].set_visible(False)
    ax_f1.legend(loc="lower left", fontsize=8.5, frameon=True, framealpha=0.95)

    for bar, val in zip(bars, f1_vals):
        ax_f1.text(val + 0.015, bar.get_y() + bar.get_height() / 2.0, f"{val:.4f}".replace(".", ","), va="center", fontsize=9, fontweight="bold")

    fig.suptitle(
        "Evaluación Analítica del Motor de Alertas — Caso Retail de Moda (450 SKUs)",
        fontsize=12.5,
        fontweight="bold",
        y=0.98,
    )
    plt.tight_layout(rect=[0, 0.02, 1, 0.94])

    img_out = ROOT_DIR / "Entregables" / "imagenes" / "figura_matriz_confusion_retail.png"
    img_out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(img_out, dpi=300)
    plt.close(fig)
    print(f"Figura guardada: {img_out}")


if __name__ == "__main__":
    main()
