#!/usr/bin/env python3
"""
Script de compilación y post-procesamiento bajo Normas APA 7.ª edición
para los entregables de tesis del framework SDLC-AI.

Características:
- Unificación tipográfica estricta en Liberation Serif (equivalente métrico de Times New Roman).
- Tablas APA 7 (bordes horizontales negros, cero sangría en celdas, anchos proporcionales
  sin palabras partidas, secciones horizontales automáticas para tablas anchas).
- Sincronización en dos pasadas de números de página reales en Tabla de Contenidos,
  Índice de Figuras e Índice de Tablas.

Uso:
    python3 scripts/thesis/build_apa_deliverable.py [1|2|3|all] [--with-pdf]
"""

from __future__ import annotations

from copy import deepcopy
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Dict, List, Tuple

import docx
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_LEADER
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Inches, Pt, RGBColor

BASE_DIR = Path(__file__).resolve().parents[2]
ENTREGABLES_DIR = BASE_DIR / "Entregables"
BIB_FILE = ENTREGABLES_DIR / "referencias.bib"
CSL_FILE = Path(os.environ.get("PANDOC_APA_CSL", str(Path.home() / ".local/share/pandoc/csl/apa.csl")))
REF_DOCX = Path(
    os.environ.get("APA_REF_DOCX", str(Path.home() / "Projects/Agent_Skills/academico/templates/custom-reference.docx"))
)
FIX_SCRIPT = Path(
    os.environ.get("APA_FIX_SCRIPT", str(Path.home() / "Projects/Agent_Skills/academico/scripts/fix_apa_docx.py"))
)

TARGETS = {
    "1": "SDLC-AI_Tesis_Entrega1",
    "2": "SDLC-AI_Tesis_Entrega2",
    "3": "SDLC-AI_Tesis_Entrega3_Final",
}

SERIF_FONT = "Liberation Serif"
MONO_FONT = "Liberation Mono"
PORTRAIT_CONTENT_DXA = 9360   # 6.5 in (8.5 - 2*1.0)
LANDSCAPE_CONTENT_DXA = 12960  # 9.0 in (11.0 - 2*1.0)


def compile_with_pandoc(doc_md: Path, docx_out: Path) -> None:
    print(f"[1/4] Compilando {doc_md.name} a DOCX con Pandoc + Citeproc + ToC (APA 7)...")
    cmd = [
        "pandoc",
        str(doc_md),
        f"--resource-path=.:{ENTREGABLES_DIR}:{ENTREGABLES_DIR / 'imagenes'}",
        "--toc",
        "--toc-depth=3",
        "-M",
        "toc-title=Tabla de contenidos",
        "--citeproc",
        f"--csl={CSL_FILE}",
        f"--bibliography={BIB_FILE}",
        f"--reference-doc={REF_DOCX}",
        "-o",
        str(docx_out),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, check=True)
    if res.stderr.strip():
        print(f"  [Pandoc stderr] {res.stderr.strip()}")
    print(f"  -> Pandoc completado: {docx_out.name}")


def run_table_indent_fix(docx_out: Path) -> None:
    print("[2/4] Ejecutando fix_apa_docx.py para eliminar sangría en tablas...")
    cmd = ["python3", str(FIX_SCRIPT), str(docx_out)]
    res = subprocess.run(cmd, capture_output=True, text=True, check=True)
    if res.stdout.strip():
        print(f"  -> {res.stdout.strip()}")


def _set_run_font(run_el: OxmlElement, font_name: str, color_hex: str | None = "000000") -> None:
    rpr = run_el.find(qn("w:rPr"))
    if rpr is None:
        rpr = OxmlElement("w:rPr")
        run_el.insert(0, rpr)
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.insert(0, rfonts)
    for attr in ("ascii", "hAnsi", "cs", "eastAsia", "asciiTheme", "hAnsiTheme", "cstheme", "eastAsiaTheme"):
        if qn(f"w:{attr}") in rfonts.attrib:
            del rfonts.attrib[qn(f"w:{attr}")]
    rfonts.set(qn("w:ascii"), font_name)
    rfonts.set(qn("w:hAnsi"), font_name)
    rfonts.set(qn("w:cs"), font_name)
    rfonts.set(qn("w:eastAsia"), font_name)

    if color_hex is not None:
        col = rpr.find(qn("w:color"))
        if col is None:
            col = OxmlElement("w:color")
            rpr.append(col)
        col.set(qn("w:val"), color_hex)
        if qn("w:themeColor") in col.attrib:
            del col.attrib[qn("w:themeColor")]


def unify_typography(doc: docx.Document) -> None:
    """Unifica todas las fuentes de estilos y runs en Liberation Serif y texto negro APA 7."""
    heading_sizes = {
        "Title": 16,
        "Subtitle": 12,
        "Heading 1": 13,
        "Heading 2": 12,
        "Heading 3": 12,
        "Heading 4": 12,
        "Heading 5": 12,
        "TOC Heading": 13,
        "TOC 1": 11,
        "TOC 2": 11,
        "TOC 3": 11,
    }
    mono_styles = {"Verbatim Char", "Source Code", "VerbatimChar"}

    for style in doc.styles:
        sname = style.name or ""
        if sname in mono_styles:
            if hasattr(style, "font") and style.font:
                style.font.name = MONO_FONT
                style.font.size = Pt(10)
            continue
        if hasattr(style, "font") and style.font:
            style.font.name = SERIF_FONT
            style.font.color.rgb = RGBColor(0, 0, 0)
            if sname in heading_sizes:
                style.font.size = Pt(heading_sizes[sname])
                if sname.startswith("Heading") or sname in ("Title", "TOC Heading"):
                    style.font.bold = True
                if sname == "Heading 3":
                    style.font.italic = True
            elif sname in ("Normal", "Body Text", "First Paragraph", "Compact", "Block Text", "Bibliography"):
                style.font.size = Pt(12)
        if hasattr(style, "_element"):
            rpr = style._element.find(qn("w:rPr"))
            if rpr is not None:
                rfonts = rpr.find(qn("w:rFonts"))
                if rfonts is not None:
                    for attr in list(rfonts.attrib):
                        del rfonts.attrib[attr]
                    rfonts.set(qn("w:ascii"), SERIF_FONT)
                    rfonts.set(qn("w:hAnsi"), SERIF_FONT)
                    rfonts.set(qn("w:cs"), SERIF_FONT)

    # Normalizar todos los runs del cuerpo y encabezados/pies de página
    target_roots = [doc.element.body]
    seen_hdr_ftr = set()
    for sec in doc.sections:
        for container in (sec.header, sec.footer):
            if container is not None and id(container._element) not in seen_hdr_ftr:
                seen_hdr_ftr.add(id(container._element))
                target_roots.append(container._element)

    for root_el in target_roots:
        for r_el in root_el.xpath(".//w:r"):
            rstyle = r_el.find("./w:rPr/w:rStyle", r_el.nsmap)
            style_val = rstyle.get(qn("w:val")) if rstyle is not None else ""
            if style_val in mono_styles or "Verbatim" in style_val or "Code" in style_val:
                _set_run_font(r_el, MONO_FONT, color_hex="000000")
            else:
                _set_run_font(r_el, SERIF_FONT, color_hex="000000")


def _set_border_element(parent: OxmlElement, edge: str, val: str, sz: str = "8", color: str = "000000") -> None:
    el = parent.find(qn(f"w:{edge}"))
    if el is None:
        el = OxmlElement(f"w:{edge}")
        parent.append(el)
    el.set(qn("w:val"), val)
    if val != "none":
        el.set(qn("w:sz"), sz)
        el.set(qn("w:space"), "0")
        el.set(qn("w:color"), color)
    else:
        for attr in ("w:sz", "w:space", "w:color"):
            if qn(attr) in el.attrib:
                del el.attrib[qn(attr)]


def _compute_column_widths_dxa(table: docx.table.Table, total_width_dxa: int) -> List[int]:
    """Calcula anchos proporcionales garantizando un piso mínimo por palabra indivisible."""
    ncols = len(table.columns)
    avg_lens = [4.0] * ncols
    floor_widths = [720] * ncols
    char_dxas = [92] * ncols

    for c_idx in range(ncols):
        col_texts: List[str] = []
        has_omath = False
        has_pm = False
        col_max_token_dxa = 540
        for r_idx, row in enumerate(table.rows):
            cell = row.cells[c_idx]
            eff_txt = "".join(
                t_el.text or "" for t_el in cell._tc.xpath(".//*[local-name()='t']")
            ).strip()
            col_texts.append(eff_txt)
            if "±" in eff_txt:
                has_pm = True
            if cell._tc.xpath(".//*[local-name()='oMath']"):
                has_omath = True

            # Medir tokens por run respetando negrita de cabecera y fuente monoespaciada
            for p in cell.paragraphs:
                for run in p.runs:
                    sname = run.style.name if run.style and run.style.name else ""
                    is_mono = "Verbatim" in sname or "Code" in sname
                    r_txt = run.text or ""
                    if not r_txt.strip():
                        continue
                    per_char = 116 if is_mono else (104 if (r_idx == 0 or run.bold) else 92)
                    for tok in re.split(r"[\s/]+", r_txt.strip()):
                        if tok:
                            tok_len = min(len(tok), 30)
                            col_max_token_dxa = max(col_max_token_dxa, tok_len * per_char)

            # Respaldo sobre texto completo de la celda (ej. paréntesis pegados a código)
            for tok in eff_txt.split():
                if "_" in tok or "." in tok:
                    tok_len = min(len(tok), 30)
                    col_max_token_dxa = max(col_max_token_dxa, tok_len * 114)

        if col_texts:
            floor_w = max(720, col_max_token_dxa + 180)
            if has_omath:
                floor_w = max(floor_w, 1220)
            if has_pm:
                floor_w = max(floor_w, 1650)
            floor_widths[c_idx] = floor_w
            avg_lens[c_idx] = max(
                4.0,
                sum(min(len(t), 60) for t in col_texts) / max(len(col_texts), 1),
            )

    floor_sum = sum(floor_widths)
    if floor_sum >= total_width_dxa:
        scale = total_width_dxa / float(floor_sum)
        widths = [max(600, int(fw * scale)) for fw in floor_widths]
    else:
        remaining = total_width_dxa - floor_sum
        weights = [
            max(120.0, av * cdxa - fw)
            for av, cdxa, fw in zip(avg_lens, char_dxas, floor_widths)
        ]
        w_sum = sum(weights) or 1.0
        widths = [
            fw + int(round((w / w_sum) * remaining))
            for fw, w in zip(floor_widths, weights)
        ]

    # Ajuste exacto para sumar total_width_dxa
    diff = total_width_dxa - sum(widths)
    if diff != 0 and widths:
        max_idx = max(range(ncols), key=lambda i: widths[i])
        widths[max_idx] = max(600, widths[max_idx] + diff)
    return widths


def _is_wide_table(table: docx.table.Table) -> bool:
    """Determina si una tabla necesita página horizontal (paisaje) para lectura cómoda."""
    ncols = len(table.columns)
    if ncols >= 7:
        return True
    if ncols >= 5:
        total_header_chars = sum(len(c.text.strip()) for c in table.rows[0].cells)
        if total_header_chars > 95:
            return True
    return False


def _make_sect_pr_xml(
    landscape: bool,
    hdr_ftr_refs: List[OxmlElement] | None = None,
) -> OxmlElement:
    if landscape:
        xml = (
            f'<w:sectPr {nsdecls("w")}>'
            '<w:pgSz w:w="15840" w:h="12240" w:orient="landscape"/>'
            '<w:pgMar w:top="1440" w:right="1440" w:bottom="1440" w:left="1440" '
            'w:header="720" w:footer="720" w:gutter="0"/>'
            '</w:sectPr>'
        )
    else:
        xml = (
            f'<w:sectPr {nsdecls("w")}>'
            '<w:pgSz w:w="12240" w:h="15840"/>'
            '<w:pgMar w:top="1440" w:right="1440" w:bottom="1440" w:left="1440" '
            'w:header="720" w:footer="720" w:gutter="0"/>'
            '</w:sectPr>'
        )
    sect_el = parse_xml(xml)
    for ref_el in hdr_ftr_refs or []:
        sect_el.insert(0, deepcopy(ref_el))
    return sect_el


def _insert_section_break_after(
    el: OxmlElement,
    landscape_prev_section: bool,
    hdr_ftr_refs: List[OxmlElement] | None = None,
) -> None:
    """Inserta un párrafo de salto de sección inmediatamente después del elemento dado."""
    p = parse_xml(f'<w:p {nsdecls("w")}><w:pPr/></w:p>')
    p_pr = p.find(qn("w:pPr"))
    p_pr.append(_make_sect_pr_xml(landscape_prev_section, hdr_ftr_refs))
    el.addnext(p)


def _insert_section_break_before(
    el: OxmlElement,
    landscape_prev_section: bool,
    hdr_ftr_refs: List[OxmlElement] | None = None,
) -> None:
    """Inserta un párrafo de salto de sección inmediatamente antes del elemento dado."""
    p = parse_xml(f'<w:p {nsdecls("w")}><w:pPr/></w:p>')
    p_pr = p.find(qn("w:pPr"))
    p_pr.append(_make_sect_pr_xml(landscape_prev_section, hdr_ftr_refs))
    el.addprevious(p)


def _has_visible_content_after(el: OxmlElement) -> bool:
    """Retorna True si existen párrafos con texto/imágenes o tablas después de `el`."""
    nxt = el.getnext()
    while nxt is not None:
        if nxt.tag == qn("w:tbl"):
            return True
        if nxt.tag == qn("w:p"):
            txt = "".join(t_el.text or "" for t_el in nxt.findall(f".//{qn('w:t')}")).strip()
            if txt or nxt.findall(f".//{qn('w:drawing')}"):
                return True
        nxt = nxt.getnext()
    return False


def apply_landscape_sections_for_wide_tables(doc: docx.Document) -> int:
    """Envuelve las tablas anchas (incluyendo su etiqueta 'Tabla N', título y nota) en secciones horizontales."""
    body = doc.element.body
    base_sect_pr = body.find(qn("w:sectPr"))
    hdr_ftr_refs: List[OxmlElement] = []
    if base_sect_pr is not None:
        hdr_ftr_refs = [
            deepcopy(child)
            for child in base_sect_pr
            if child.tag in (qn("w:headerReference"), qn("w:footerReference"))
        ]
    wide_tables = [t for t in doc.tables if _is_wide_table(t)]
    count = 0
    last_section_is_landscape = False

    for tbl in wide_tables:
        tbl_el = tbl._tbl
        start_el = tbl_el
        prev = tbl_el.getprevious()
        # Caminar hacia atrás saltando posibles marcadores de bookmark e incluyendo título + 'Tabla N'
        steps = 0
        while prev is not None and steps < 6:
            steps += 1
            if prev.tag != qn("w:p"):
                prev = prev.getprevious()
                continue
            p_txt = "".join(t_el.text or "" for t_el in prev.findall(f".//{qn('w:t')}")).strip()
            if re.match(r"^Tabla \d+$", p_txt):
                start_el = prev
                # Si inmediatamente antes hay un encabezado de Anexo (ej. 'Anexo E: ...'), incluirlo
                prev_h = prev.getprevious()
                while prev_h is not None and prev_h.tag != qn("w:p"):
                    prev_h = prev_h.getprevious()
                if prev_h is not None and prev_h.tag == qn("w:p"):
                    h_txt = "".join(t_el.text or "" for t_el in prev_h.findall(f".//{qn('w:t')}")).strip()
                    if h_txt.startswith("Anexo "):
                        start_el = prev_h
                break
            if len(p_txt) < 220 and not p_txt.endswith("."):
                start_el = prev
                prev = prev.getprevious()
                continue
            break

        end_el = tbl_el
        nxt = tbl_el.getnext()
        while nxt is not None and nxt.tag != qn("w:p"):
            nxt = nxt.getnext()
        if nxt is not None and nxt.tag == qn("w:p"):
            nxt_txt = "".join(t_el.text or "" for t_el in nxt.findall(f".//{qn('w:t')}")).strip()
            if nxt_txt.startswith("Nota.") or nxt_txt.startswith("Nota"):
                end_el = nxt
                # Ajustar Nota de tablas horizontales para evitar desbordar 2 líneas a página extra
                nota_p = docx.text.paragraph.Paragraph(end_el, doc)
                nota_p.paragraph_format.line_spacing = 1.05
                nota_p.paragraph_format.space_before = Pt(3)
                nota_p.paragraph_format.space_after = Pt(4)
                for run in nota_p.runs:
                    run.font.size = Pt(10.5)

        _insert_section_break_before(
            start_el, landscape_prev_section=False, hdr_ftr_refs=hdr_ftr_refs
        )
        if _has_visible_content_after(end_el):
            _insert_section_break_after(
                end_el, landscape_prev_section=True, hdr_ftr_refs=hdr_ftr_refs
            )
            last_section_is_landscape = False
        else:
            last_section_is_landscape = True
        count += 1

    # Configurar la orientación de la sección final según corresponda
    sect_pr = body.find(qn("w:sectPr"))
    if sect_pr is not None:
        pg_sz = sect_pr.find(qn("w:pgSz"))
        if pg_sz is not None:
            if last_section_is_landscape:
                pg_sz.set(qn("w:w"), "15840")
                pg_sz.set(qn("w:h"), "12240")
                pg_sz.set(qn("w:orient"), "landscape")
            else:
                pg_sz.set(qn("w:w"), "12240")
                pg_sz.set(qn("w:h"), "15840")
                if qn("w:orient") in pg_sz.attrib:
                    del pg_sz.attrib[qn("w:orient")]
    return count


def apply_apa7_table_format(table: docx.table.Table, landscape: bool) -> None:
    """Aplica formato APA 7ma completo: anchos proporcionales, sin cortes de palabras y bordes negros."""
    total_w = LANDSCAPE_CONTENT_DXA if landscape else PORTRAIT_CONTENT_DXA
    col_widths = _compute_column_widths_dxa(table, total_w)

    tbl_pr = table._tbl.tblPr
    tbl_w = tbl_pr.find(qn("w:tblW"))
    if tbl_w is None:
        tbl_w = OxmlElement("w:tblW")
        tbl_pr.append(tbl_w)
    tbl_w.set(qn("w:w"), str(total_w))
    tbl_w.set(qn("w:type"), "dxa")

    tbl_layout = tbl_pr.find(qn("w:tblLayout"))
    if tbl_layout is None:
        tbl_layout = OxmlElement("w:tblLayout")
        tbl_pr.append(tbl_layout)
    tbl_layout.set(qn("w:type"), "fixed")

    # Reescribir tblGrid con los anchos exactos
    tbl_grid = table._tbl.find(qn("w:tblGrid"))
    if tbl_grid is not None:
        table._tbl.remove(tbl_grid)
    new_grid = OxmlElement("w:tblGrid")
    for cw in col_widths:
        gc = OxmlElement("w:gridCol")
        gc.set(qn("w:w"), str(cw))
        new_grid.append(gc)
    tbl_pr.addnext(new_grid)

    tbl_borders = tbl_pr.find(qn("w:tblBorders"))
    if tbl_borders is None:
        tbl_borders = OxmlElement("w:tblBorders")
        tbl_pr.append(tbl_borders)

    _set_border_element(tbl_borders, "top", "single", sz="10", color="000000")
    _set_border_element(tbl_borders, "bottom", "single", sz="10", color="000000")
    _set_border_element(tbl_borders, "left", "none")
    _set_border_element(tbl_borders, "right", "none")
    _set_border_element(tbl_borders, "insideH", "none")
    _set_border_element(tbl_borders, "insideV", "none")

    font_pt = 9.0 if len(table.columns) >= 8 else (9.5 if len(table.columns) >= 6 else 10.0)
    num_rows = len(table.rows)
    keep_table_together = num_rows <= 7
    compact_landscape = landscape and num_rows >= 10
    if compact_landscape:
        font_pt = 8.5
    top_bot_dxa = "30" if compact_landscape else ("48" if landscape else "65")
    cell_space_pt = Pt(0.5) if compact_landscape else Pt(1.5)
    cell_line_spacing = 1.0 if compact_landscape else 1.05
    for row_idx, row in enumerate(table.rows):
        is_header = row_idx == 0
        is_last = row_idx == num_rows - 1

        tr_pr = row._tr.get_or_add_trPr()
        if tr_pr.find(qn("w:cantSplit")) is None:
            tr_pr.append(OxmlElement("w:cantSplit"))
        if is_header and tr_pr.find(qn("w:tblHeader")) is None:
            tr_pr.append(OxmlElement("w:tblHeader"))

        for col_idx, cell in enumerate(row.cells):
            tc_pr = cell._tc.get_or_add_tcPr()
            tc_w = tc_pr.find(qn("w:tcW"))
            if tc_w is None:
                tc_w = OxmlElement("w:tcW")
                tc_pr.insert(0, tc_w)
            tc_w.set(qn("w:w"), str(col_widths[col_idx]))
            tc_w.set(qn("w:type"), "dxa")

            tc_borders = tc_pr.find(qn("w:tcBorders"))
            if tc_borders is None:
                tc_borders = OxmlElement("w:tcBorders")
                tc_pr.append(tc_borders)

            if is_header:
                _set_border_element(tc_borders, "top", "single", sz="10", color="000000")
                _set_border_element(tc_borders, "bottom", "single", sz="8", color="000000")
            elif is_last:
                _set_border_element(tc_borders, "top", "none")
                _set_border_element(tc_borders, "bottom", "single", sz="10", color="000000")
            else:
                _set_border_element(tc_borders, "top", "none")
                _set_border_element(tc_borders, "bottom", "none")

            _set_border_element(tc_borders, "left", "none")
            _set_border_element(tc_borders, "right", "none")

            tc_mar = tc_pr.find(qn("w:tcMar"))
            if tc_mar is None:
                tc_mar = OxmlElement("w:tcMar")
                tc_pr.append(tc_mar)
            for side, dxa in (("top", top_bot_dxa), ("bottom", top_bot_dxa), ("left", "72"), ("right", "72")):
                m_el = tc_mar.find(qn(f"w:{side}"))
                if m_el is None:
                    m_el = OxmlElement(f"w:{side}")
                    tc_mar.append(m_el)
                m_el.set(qn("w:w"), dxa)
                m_el.set(qn("w:type"), "dxa")

            for p in cell.paragraphs:
                p.paragraph_format.first_line_indent = Inches(0)
                p.paragraph_format.space_before = cell_space_pt
                p.paragraph_format.space_after = cell_space_pt
                p.paragraph_format.line_spacing = cell_line_spacing
                if keep_table_together and not is_last:
                    p.paragraph_format.keep_with_next = True
                for run in p.runs:
                    run.font.name = SERIF_FONT
                    run.font.size = Pt(font_pt)
                    run.font.color.rgb = RGBColor(0, 0, 0)
                    if is_header:
                        run.bold = True


def postprocess_apa_typography(docx_out: Path) -> None:
    print("[3/4] Aplicando tipografía unificada APA 7, secciones horizontales y tablas...")
    doc = docx.Document(str(docx_out))

    for sec in doc.sections:
        sec.top_margin = Inches(1.0)
        sec.bottom_margin = Inches(1.0)
        sec.left_margin = Inches(1.0)
        sec.right_margin = Inches(1.0)

    for table in doc.tables:
        apply_apa7_table_format(table, landscape=_is_wide_table(table))

    landscape_count = apply_landscape_sections_for_wide_tables(doc)

    cover_split_prefixes = (
        "Caso de Estudio:",
        "Estudiante:",
        "Asesor Metodológico y Temático:",
    )

    for p in doc.paragraphs:
        txt = p.text.strip()
        sname = p.style.name or ""

        if sname in ("Title", "Subtitle", "Author", "Date"):
            p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.first_line_indent = Inches(0)
            p.paragraph_format.line_spacing = 1.15
            p_pr = p._p.get_or_add_pPr()
            cs_el = p_pr.find(qn("w:contextualSpacing"))
            if cs_el is None:
                cs_el = OxmlElement("w:contextualSpacing")
                p_pr.append(cs_el)
            cs_el.set(qn("w:val"), "0")

            if sname in ("Subtitle", "Author"):
                for prefix in cover_split_prefixes:
                    if txt.startswith(prefix) and len(txt) > len(prefix):
                        rest = txt[len(prefix):].strip()
                        p.clear()
                        r1 = p.add_run(prefix)
                        r1.bold = True
                        r1.add_break()
                        r2 = p.add_run(rest)
                        r2.bold = True
                        break

            if sname == "Title":
                p.paragraph_format.space_before = Pt(20)
                p.paragraph_format.space_after = Pt(26)
            elif sname == "Subtitle":
                p.paragraph_format.space_before = Pt(0)
                p.paragraph_format.space_after = Pt(52)
            elif sname == "Author":
                p.paragraph_format.space_before = Pt(0)
                p.paragraph_format.space_after = Pt(48)
            elif sname == "Date":
                p.paragraph_format.space_before = Pt(0)
                p.paragraph_format.space_after = Pt(0)

        if sname.startswith("Heading"):
            p.paragraph_format.keep_with_next = True
            p.paragraph_format.first_line_indent = Inches(0)
            if p.style.name == "Heading 1":
                p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
                upper_t = txt.upper()
                if upper_t in ("RESUMEN", "ÍNDICE DE FIGURAS", "CAPÍTULO 1: INTRODUCCIÓN", "REFERENCIAS", "ANEXOS"):
                    p.paragraph_format.page_break_before = True

        if (txt.startswith("Figura ") or txt.startswith("**Figura ")) and len(txt) < 40:
            p.paragraph_format.first_line_indent = Inches(0)
            p.paragraph_format.keep_with_next = True
            p.paragraph_format.space_before = Pt(14)
            p.paragraph_format.space_after = Pt(2)
            p.paragraph_format.line_spacing = 1.0

        if p.runs and p.runs[0].italic and 10 < len(txt) < 160 and not txt.startswith("Nota"):
            p.paragraph_format.first_line_indent = Inches(0)
            p.paragraph_format.keep_with_next = True
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(6)
            p.paragraph_format.line_spacing = 1.0

        if len(p._p.xpath(".//w:drawing")) > 0:
            p.paragraph_format.first_line_indent = Inches(0)
            p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.keep_with_next = True
            p.paragraph_format.space_before = Pt(4)
            p.paragraph_format.space_after = Pt(4)
            p.paragraph_format.line_spacing = 1.0

        if txt.startswith("Nota.") or txt.startswith("*Nota"):
            p.paragraph_format.first_line_indent = Inches(0)
            p.paragraph_format.space_before = Pt(4)
            p.paragraph_format.space_after = Pt(14)
            p.paragraph_format.line_spacing = 1.15

        if (txt.startswith("Tabla ") or txt.startswith("**Tabla ")) and len(txt) < 40:
            p.paragraph_format.first_line_indent = Inches(0)
            p.paragraph_format.keep_with_next = True
            p.paragraph_format.space_before = Pt(16)
            p.paragraph_format.space_after = Pt(2)
            p.paragraph_format.line_spacing = 1.0

    # Page break antes de 'Tabla de contenidos' para separar la portada
    w_ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
    for sdt in doc.element.body.xpath(".//w:sdt"):
        for p_el in sdt.xpath(".//w:p", namespaces=w_ns):
            if "".join(p_el.itertext()).strip() == "Tabla de contenidos":
                p_pr = p_el.find(qn("w:pPr"))
                if p_pr is None:
                    p_pr = OxmlElement("w:pPr")
                    p_el.insert(0, p_pr)
                if p_pr.find(qn("w:pageBreakBefore")) is None:
                    p_pr.append(OxmlElement("w:pageBreakBefore"))
                break

    unify_typography(doc)
    doc.save(str(docx_out))
    print(f"  -> Guardado {docx_out} ({len(doc.tables)} tablas APA 7, {landscape_count} en horizontal)")


def export_to_pdf(docx_out: Path) -> Path:
    cmd = [
        "libreoffice",
        "-env:UserInstallation=file:///tmp/lo_test",
        "--headless",
        "--convert-to",
        "pdf",
        str(docx_out),
        "--outdir",
        str(ENTREGABLES_DIR),
    ]
    subprocess.run(cmd, check=True, capture_output=True, text=True)
    return docx_out.with_suffix(".pdf")


def _extract_pdf_pages(pdf_path: Path) -> List[str]:
    res = subprocess.run(["pdftotext", str(pdf_path), "-"], capture_output=True, text=True, check=True)
    pages = res.stdout.split("\f")
    if pages and not pages[-1].strip():
        pages = pages[:-1]
    return pages


def _find_page_for_marker(pages: List[str], marker: str, min_page: int) -> int | None:
    norm_marker = re.sub(r"\s+", " ", marker).strip()
    for idx in range(min_page - 1, len(pages)):
        norm_page = re.sub(r"\s+", " ", pages[idx])
        if norm_marker in norm_page:
            return idx + 1
    return None


def _find_caption_page(pages: List[str], marker: str, min_page: int) -> int | None:
    """Busca el título independiente (en línea propia) de una Figura o Tabla."""
    pat = re.compile(rf"(?m)^\s*{re.escape(marker)}\s*$")
    for idx in range(min_page - 1, len(pages)):
        if pat.search(pages[idx]):
            return idx + 1
    return _find_page_for_marker(pages, marker, min_page)


def sync_index_page_numbers(docx_out: Path, pdf_path: Path) -> None:
    """Sincroniza números de página reales en Tabla de Contenidos, Índice de Figuras e Índice de Tablas."""
    print("[4/4] Sincronizando números de página reales en los índices...")
    for _pass in range(3):
        pages = _extract_pdf_pages(pdf_path)
        doc = docx.Document(str(docx_out))

        # Determinar la página exacta donde inicia CAPÍTULO 1 (cuerpo principal)
        cap1_page = 1
        for i, ptxt in enumerate(pages, start=1):
            if re.search(r"(?m)^\s*CAPÍTULO 1:", ptxt):
                cap1_page = i
                break

        resumen_page = 2
        for i, ptxt in enumerate(pages, start=1):
            if re.search(r"(?m)^\s*RESUMEN\s*$", ptxt):
                resumen_page = i
                break

        current_section = ""
        updated_fig = 0
        updated_tab = 0
        toc_entries: List[Tuple[int, str, int]] = []

        for p in doc.paragraphs:
            txt = p.text.strip()
            sname = p.style.name or ""
            if sname in ("Heading 1", "Heading 2", "Heading 3") and txt:
                lvl = int(sname.split()[-1])
                search_start = resumen_page if lvl == 1 and txt.upper() in ("RESUMEN", "ABSTRACT", "ÍNDICE DE FIGURAS", "ÍNDICE DE TABLAS") else max(resumen_page, cap1_page if txt.startswith("CAPÍTULO") or txt[0].isdigit() or txt.upper() in ("REFERENCIAS", "ANEXOS") or txt.startswith("Anexo") else resumen_page)
                pg = _find_page_for_marker(pages, txt, min_page=search_start)
                if pg is None:
                    pg = _find_page_for_marker(pages, txt[:32], min_page=search_start)
                if pg is not None:
                    toc_entries.append((lvl, txt, pg))

            if sname == "Heading 1":
                current_section = txt.upper()
                continue

            if current_section == "ÍNDICE DE FIGURAS" and txt.startswith("Figura "):
                label = txt.split("\t")[0].strip()
                m = re.match(r"^(Figura \d+)\.", label)
                if m:
                    pg = _find_caption_page(pages, m.group(1), min_page=cap1_page)
                    if pg is not None:
                        _rewrite_index_paragraph(doc, p, label, pg)
                        updated_fig += 1

            elif current_section == "ÍNDICE DE TABLAS" and txt.startswith("Tabla "):
                label = txt.split("\t")[0].strip()
                m = re.match(r"^(Tabla \d+)\.", label)
                if m:
                    pg = _find_caption_page(pages, m.group(1), min_page=cap1_page)
                    if pg is not None:
                        _rewrite_index_paragraph(doc, p, label, pg)
                        updated_tab += 1

        updated_toc = _populate_native_toc_sdt(doc, toc_entries)
        unify_typography(doc)
        doc.save(str(docx_out))
        export_to_pdf(docx_out)
        print(
            f"  -> Pasada {_pass + 1}: {updated_toc} entradas ToC, "
            f"{updated_fig} figuras, {updated_tab} tablas sincronizadas."
        )


def _rewrite_index_paragraph(
    doc: docx.Document,
    p: docx.text.paragraph.Paragraph,
    label: str,
    page_num: int,
) -> None:
    """Reescribe una línea de índice sin viñetas y con tabulador derecho con relleno de puntos."""
    p.style = doc.styles["Normal"]
    p_pr = p._p.get_or_add_pPr()
    num_pr = p_pr.find(qn("w:numPr"))
    if num_pr is not None:
        p_pr.remove(num_pr)

    p.paragraph_format.first_line_indent = Inches(0)
    p.paragraph_format.left_indent = Inches(0)
    p.paragraph_format.space_before = Pt(2)
    p.paragraph_format.space_after = Pt(2)
    p.paragraph_format.line_spacing = 1.15
    p.paragraph_format.tab_stops.clear_all()
    p.paragraph_format.tab_stops.add_tab_stop(
        Inches(6.5), WD_ALIGN_PARAGRAPH.RIGHT, WD_TAB_LEADER.DOTS
    )

    m = re.match(r"^((?:Figura|Tabla) \d+\.)\s*(.+)$", label)
    p.clear()
    if m:
        r1 = p.add_run(m.group(1) + " ")
        r1.bold = True
        r1.font.name = SERIF_FONT
        r1.font.size = Pt(11)
        r2 = p.add_run(m.group(2).strip())
        r2.italic = True
        r2.font.name = SERIF_FONT
        r2.font.size = Pt(11)
    else:
        r1 = p.add_run(label)
        r1.font.name = SERIF_FONT
        r1.font.size = Pt(11)

    r_tab = p.add_run(f"\t{page_num}")
    r_tab.font.name = SERIF_FONT
    r_tab.font.size = Pt(11)


def _populate_native_toc_sdt(
    doc: docx.Document,
    toc_entries: List[Tuple[int, str, int]],
) -> int:
    """Puebla el contenedor <w:sdt> de la Tabla de Contenidos con entradas reales y números de página."""
    if not toc_entries:
        return 0
    w_ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
    sdts = doc.element.body.xpath(".//w:sdt")
    if not sdts:
        return 0
    sdt = sdts[0]
    sdt_content = sdt.find(qn("w:sdtContent"))
    if sdt_content is None:
        return 0

    # Conservar o crear el primer párrafo ('Tabla de contenidos') y reconstruir los párrafos de entradas
    children = list(sdt_content)
    heading_p = None
    for ch in children:
        if ch.tag == qn("w:p") and "tabla de contenidos" in "".join(ch.itertext()).strip().lower():
            heading_p = ch
            break
    for ch in children:
        if ch is not heading_p:
            sdt_content.remove(ch)

    if heading_p is None:
        heading_p = parse_xml(
            f'<w:p {nsdecls("w")}>'
            '<w:pPr><w:pStyle w:val="TOCHeading"/><w:pageBreakBefore/><w:jc w:val="center"/></w:pPr>'
            '<w:r><w:rPr><w:b/><w:sz w:val="26"/><w:szCs w:val="26"/></w:rPr>'
            '<w:t>Tabla de contenidos</w:t></w:r>'
            '</w:p>'
        )
        sdt_content.append(heading_p)
    else:
        p_pr = heading_p.find(qn("w:pPr"))
        if p_pr is None:
            p_pr = OxmlElement("w:pPr")
            heading_p.insert(0, p_pr)
        if p_pr.find(qn("w:pageBreakBefore")) is None:
            p_pr.append(OxmlElement("w:pageBreakBefore"))
        jc = p_pr.find(qn("w:jc"))
        if jc is None:
            jc = OxmlElement("w:jc")
            p_pr.append(jc)
        jc.set(qn("w:val"), "center")

    indent_map = {1: 0, 2: 360, 3: 720}
    for idx, (lvl, title, pg) in enumerate(toc_entries):
        left_dxa = indent_map.get(lvl, 0)
        bold_flag = "<w:b/>" if lvl == 1 else ""
        p_xml = (
            f'<w:p {nsdecls("w")}>'
            '<w:pPr>'
            f'<w:pStyle w:val="TOC{lvl}"/>'
            f'<w:ind w:left="{left_dxa}" w:firstLine="0"/>'
            '<w:spacing w:before="30" w:after="30" w:line="264" w:lineRule="auto"/>'
            '<w:tabs><w:tab w:val="right" w:leader="dot" w:pos="9360"/></w:tabs>'
            '</w:pPr>'
        )
        if idx == 0:
            p_xml += (
                '<w:r><w:fldChar w:fldCharType="begin"/></w:r>'
                '<w:r><w:instrText xml:space="preserve">TOC \\o "1-3" \\h \\z \\u</w:instrText></w:r>'
                '<w:r><w:fldChar w:fldCharType="separate"/></w:r>'
            )
        safe_title = (
            title.replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
        )
        p_xml += (
            f'<w:r><w:rPr>{bold_flag}<w:sz w:val="22"/><w:szCs w:val="22"/></w:rPr>'
            f'<w:t xml:space="preserve">{safe_title}</w:t></w:r>'
            f'<w:r><w:rPr>{bold_flag}<w:sz w:val="22"/><w:szCs w:val="22"/></w:rPr>'
            f'<w:tab/><w:t>{pg}</w:t></w:r>'
        )
        if idx == len(toc_entries) - 1:
            p_xml += '<w:r><w:fldChar w:fldCharType="end"/></w:r>'
        p_xml += "</w:p>"
        sdt_content.append(parse_xml(p_xml))

    return len(toc_entries)


def build_target(stem: str, with_pdf: bool = False) -> None:
    doc_md = ENTREGABLES_DIR / f"{stem}.md"
    docx_out = ENTREGABLES_DIR / f"{stem}.docx"
    if not doc_md.is_file():
        raise FileNotFoundError(f"No se encontró el archivo fuente: {doc_md}")
    print(f"\n=== COMPILANDO {stem} (APA 7MA EDICIÓN) ===")
    compile_with_pandoc(doc_md, docx_out)
    run_table_indent_fix(docx_out)
    postprocess_apa_typography(docx_out)
    if with_pdf:
        pdf_path = export_to_pdf(docx_out)
        sync_index_page_numbers(docx_out, pdf_path)
        print(f"  -> PDF final generado: {pdf_path}")


def main() -> None:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    with_pdf = "--with-pdf" in sys.argv[1:]
    arg = args[0] if args else "3"
    if arg == "all":
        for stem in TARGETS.values():
            build_target(stem, with_pdf=with_pdf)
    elif arg in TARGETS:
        build_target(TARGETS[arg], with_pdf=with_pdf)
    else:
        print("Uso: python3 scripts/build_apa_deliverable.py [1|2|3|all] [--with-pdf]")
        sys.exit(1)
    print("\n=== PROCESO COMPLETADO EXITOSAMENTE ===")


if __name__ == "__main__":
    main()
