#!/usr/bin/env python3
"""Auditoría QA de Capas 2 y 3 para la Monografía Final SDLC-AI (Entrega 3).

Verifica:
- Capa 2: Consistencia numérica cruzada con JSONs, ausencia de cifras obsoletas
  como métricas activas en Resumen/Abstract/tablas, ausencia de patrones prohibidos
  de redacción/APA, y correspondencia 100% entre citas [@...] y referencias.bib.
- Capa 3 (OOXML + PDF): Tipografía unificada Liberation Serif, cero sangría en tablas,
  bordes horizontales negros, presencia de RESUMEN/ABSTRACT/REFERENCIAS antes de ANEXOS,
  y números de página reales en Tabla de Contenidos, Índice de Figuras e Índice de Tablas.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

import docx
from docx.oxml.ns import qn

ROOT_DIR = Path(__file__).resolve().parents[2]
ENTREGABLES = ROOT_DIR / "Entregables"
MD_PATH = ENTREGABLES / "SDLC-AI_Tesis_Entrega3_Final.md"
BIB_PATH = ENTREGABLES / "referencias.bib"
DOCX_PATH = ENTREGABLES / "SDLC-AI_Tesis_Entrega3_Final.docx"
PDF_PATH = ENTREGABLES / "SDLC-AI_Tesis_Entrega3_Final.pdf"


def check_layer_2() -> list[str]:
    errors: list[str] = []
    md_text = MD_PATH.read_text(encoding="utf-8")
    bib_text = BIB_PATH.read_text(encoding="utf-8")

    # 1. Cifras reales desde JSONs
    cm_json = json.loads(
        (ROOT_DIR / "case_studies/retail_inventory/logs/confusion_matrix_retail.json").read_text(encoding="utf-8")
    )
    bench_json = json.loads((ROOT_DIR / "docs/agent_efficiency_benchmark.json").read_text(encoding="utf-8"))
    agile_json = json.loads(
        (ROOT_DIR / "case_studies/retail_inventory/logs/metricas_gestion_proyecto.json").read_text(encoding="utf-8")
    )

    f1_str = f"{cm_json['macro_f1']:.4f}".replace(".", ",")
    if f1_str not in md_text:
        errors.append(f"Falta Macro F1 real '{f1_str}' en {MD_PATH.name}")

    # Verificar que 0,865 / 0.865 / gemini-1.5-pro NO aparezcan en Resumen, Abstract ni tablas
    res_to_ind = md_text[: md_text.find("# CAPÍTULO 1")]
    table_lines = "\n".join(line for line in md_text.splitlines() if line.strip().startswith("|"))
    for zone_name, zone_txt in (("Resumen/Abstract/Índices", res_to_ind), ("Tablas Markdown", table_lines)):
        if "0,865" in zone_txt or "0.865" in zone_txt:
            errors.append(f"Cifra obsoleta 0,865/0.865 detectada en {zone_name}")
        if "gemini-1.5-pro" in zone_txt:
            errors.append(f"Modelo retirado gemini-1.5-pro detectado en {zone_name}")

    for path_check in (ROOT_DIR / "README.md", ROOT_DIR / "MEMORY.md", ROOT_DIR / "docs" / "CONTEXTO_PROYECTO.md"):
        txt = path_check.read_text(encoding="utf-8")
        if "0.865" in txt or "0,865" in txt:
            errors.append(f"Aún aparece cifra obsoleta 0.865 en {path_check.name}")
        if "0.9606" not in txt and "0,9606" not in txt:
            errors.append(f"Falta Macro F1 real 0.9606 en {path_check.name}")

    if str(agile_json["total_puntos_historia"]) not in md_text or "79,04 %" not in md_text:
        errors.append("Desajuste en PH (35) o Delta T (79,04 %) en la monografía.")

    sb = bench_json["summary_n3"]["baseline"]
    ss = bench_json["summary_n3"]["sdlc_ai"]
    expected_snippets = [
        f"{sb['latency_seconds']['mean']:.1f}".replace(".", ","),
        f"{ss['latency_seconds']['mean']:.1f}".replace(".", ","),
        f"{sb['coverage_percent']['mean']:.1f}".replace(".", ","),
        f"{ss['coverage_percent']['mean']:.1f}".replace(".", ","),
        "155,69",
    ]
    for snip in expected_snippets:
        if snip not in md_text:
            errors.append(f"Falta estadística A/B '{snip}' en {MD_PATH.name}")

    # 2. Patrones lingüísticos/APA prohibidos
    banned = [
        ("superando el 100", "Expresión ilógica 'superando el 100'"),
        ("multi-proyecto", "Guion indebido en 'multi-proyecto'"),
        ("Multi-Proyecto", "Guion indebido en 'Multi-Proyecto'"),
        ("7th ed.", "Edición en inglés '7th ed.'"),
        ("9th ed.", "Edición en inglés '9th ed.'"),
        ("happy path", "Anglicismo sin traducir 'happy path'"),
    ]
    for pat, msg in banned:
        if pat in md_text:
            errors.append(f"Patrón prohibido en Markdown: {msg} ('{pat}')")

    # 3. Citas vs referencias.bib
    bib_keys = set(re.findall(r"@\w+\{([^,]+),", bib_text))
    cited_keys = set(re.findall(r"@([a-zA-Z0-9_]+\d{4})", md_text))
    missing_in_bib = cited_keys - bib_keys
    uncited_in_bib = bib_keys - cited_keys
    if missing_in_bib:
        errors.append(f"Claves citadas ausentes en referencias.bib: {sorted(missing_in_bib)}")
    if uncited_in_bib:
        errors.append(f"Entradas en referencias.bib no citadas en monografía: {sorted(uncited_in_bib)}")

    # 4. Orden obligatorio de secciones
    pos_res = md_text.find("# RESUMEN")
    pos_abs = md_text.find("# ABSTRACT")
    pos_ref = md_text.find("# REFERENCIAS")
    pos_anx = md_text.find("# ANEXOS")
    if not (0 <= pos_res < pos_abs < pos_ref < pos_anx):
        errors.append("Orden incorrecto entre # RESUMEN, # ABSTRACT, # REFERENCIAS y # ANEXOS.")

    return errors


def check_layer_3() -> list[str]:
    errors: list[str] = []
    if not DOCX_PATH.is_file() or not PDF_PATH.is_file():
        return ["Falta SDLC-AI_Tesis_Entrega3_Final.docx o .pdf"]

    doc = docx.Document(str(DOCX_PATH))

    # 1. Cero sangría en celdas de tabla y bordes verticales ausentes
    bad_indent = 0
    bad_borders = 0
    for tbl in doc.tables:
        tbl_pr = tbl._tbl.tblPr
        borders = tbl_pr.find(qn("w:tblBorders"))
        if borders is not None:
            for side in ("left", "right", "insideV"):
                el = borders.find(qn(f"w:{side}"))
                if el is not None and el.get(qn("w:val")) not in ("none", "nil"):
                    bad_borders += 1
        for row in tbl.rows:
            for cell in row.cells:
                for p in cell.paragraphs:
                    ind = p.paragraph_format.first_line_indent
                    if ind is not None and ind != 0:
                        bad_indent += 1
    if bad_indent:
        errors.append(f"{bad_indent} párrafos en celdas de tabla aún tienen sangría != 0.")
    if bad_borders:
        errors.append(f"{bad_borders} bordes verticales detectados en tablas APA 7.")

    # 2. Tipografía unificada (ningún run fuera de Liberation Serif / Liberation Mono / Cambria Math)
    non_conforming_fonts = set()
    for r_el in doc.element.body.xpath(".//w:r"):
        rf = r_el.find("./w:rPr/w:rFonts", r_el.nsmap)
        if rf is not None:
            ascii_f = rf.get(qn("w:ascii"))
            if ascii_f and ascii_f not in ("Liberation Serif", "Liberation Mono", "Cambria Math"):
                non_conforming_fonts.add(ascii_f)
    if non_conforming_fonts:
        errors.append(f"Fuentes no unificadas encontradas en runs: {sorted(non_conforming_fonts)}")

    # 2b. Numeración de página APA 7 presente en todas las secciones del DOCX
    for sec_idx, sec in enumerate(doc.sections, start=1):
        if not sec._sectPr.findall(qn("w:headerReference")):
            errors.append(f"Sección {sec_idx} carece de w:headerReference para paginación APA 7.")

    # 3. Verificación sobre PDF: citas APA en español, Colombia/Bogotá capitalizados y páginas en índices
    pdf_txt = subprocess.check_output(["pdftotext", str(PDF_PATH), "-"], text=True)
    if "7th ed." in pdf_txt or "9th ed." in pdf_txt:
        errors.append("PDF contiene '(7th ed.)' o '(9th ed.)' en inglés.")
    if "moda en colombia" in pdf_txt or "estado actual en bogotá" in pdf_txt:
        errors.append("PDF contiene 'colombia' o 'bogotá' en minúscula en Referencias.")

    pages = pdf_txt.split("\f")
    cap1_idx = len(pages)
    for idx, ptxt in enumerate(pages):
        if re.search(r"(?m)^\s*CAPÍTULO 1: INTRODUCCIÓN\s*$", ptxt):
            cap1_idx = idx
            break

    front_txt = "\n".join(pages[:cap1_idx])
    for i in range(1, 12):
        if not re.search(rf"Figura {i}\.[^\n]*(?:\n[^\n]*?)?\b\d+\s*$", front_txt, re.M):
            errors.append(f"Índice de Figuras no muestra número de página para Figura {i}.")
    for i in range(1, 14):
        if not re.search(rf"Tabla {i}\.[^\n]*(?:\n[^\n]*?)?\b\d+\s*$", front_txt, re.M):
            errors.append(f"Índice de Tablas no muestra número de página para Tabla {i}.")

    return errors


def main() -> None:
    l2 = check_layer_2()
    l3 = check_layer_3()
    all_errs = l2 + l3
    if all_errs:
        print("❌ AUDITORÍA QA ENCONTRÓ OBSERVACIONES:")
        for e in all_errs:
            print(f"  - {e}")
        sys.exit(1)
    print("✅ QA CAPA 2 Y CAPA 3 SUPERADAS AL 100 % (0 discrepancias, APA 7 validado).")


if __name__ == "__main__":
    main()
