#!/usr/bin/env python3
"""Build the companion Word file that explains every formula in the report.

Input : docs/lab/GIAI_THICH_CONG_THUC.md  (single source of truth)
Output: docs/lab/GIAI_THICH_CONG_THUC.docx

The Markdown file is parsed with a deliberately small subset (headings,
paragraphs, bullet/numbered lists, pipe tables and $$ display equations) so the
two files never drift apart.  Equations are converted to real Word equations by
docx_math, exactly like the main report.

Run: python3 docs/lab/make_formula_notes_docx.py
"""
from __future__ import annotations

import os
import re

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

from docx_math import add_equation

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
SRC = os.path.join(ROOT, "docs", "lab", "GIAI_THICH_CONG_THUC.md")
OUT = os.path.join(ROOT, "docs", "lab", "GIAI_THICH_CONG_THUC.docx")

BLACK = RGBColor(0x00, 0x00, 0x00)
FONT = "Times New Roman"

_INLINE = re.compile(r"(\*\*.+?\*\*|`[^`]+`)")


def setup_styles(doc):
    normal = doc.styles["Normal"]
    normal.font.name = FONT
    normal.font.size = Pt(12)
    normal.font.color.rgb = BLACK
    normal.paragraph_format.line_spacing = 1.3
    normal.paragraph_format.space_after = Pt(6)
    for name, size in [("Heading 1", 16), ("Heading 2", 14), ("Heading 3", 12.5)]:
        style = doc.styles[name]
        style.font.name = FONT
        style.font.size = Pt(size)
        style.font.bold = True
        style.font.color.rgb = BLACK
        style.paragraph_format.space_before = Pt(12)
        style.paragraph_format.space_after = Pt(4)


def add_page_number_footer(section, prefix):
    p = section.footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run(prefix + "  ·  ")
    run.font.size = Pt(9)
    run.font.name = FONT
    run.font.color.rgb = BLACK
    fld_begin = OxmlElement("w:fldChar")
    fld_begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = "PAGE"
    fld_end = OxmlElement("w:fldChar")
    fld_end.set(qn("w:fldCharType"), "end")
    run2 = p.add_run()
    run2.font.size = Pt(9)
    run2.font.name = FONT
    run2.font.color.rgb = BLACK
    run2._r.append(fld_begin)
    run2._r.append(instr)
    run2._r.append(fld_end)


def add_rich_text(paragraph, text, size=12):
    """Render **bold** and `code` spans inside a line."""
    for part in _INLINE.split(text):
        if not part:
            continue
        if part.startswith("**") and part.endswith("**"):
            run = paragraph.add_run(part[2:-2])
            run.bold = True
        elif part.startswith("`") and part.endswith("`"):
            run = paragraph.add_run(part[1:-1])
            run.font.name = "Consolas"
            run.font.size = Pt(size - 2)
            run.font.color.rgb = BLACK
            continue
        else:
            run = paragraph.add_run(part)
        run.font.size = Pt(size)
        run.font.name = FONT
        run.font.color.rgb = BLACK


def add_table(doc, rows, font_size=10.5):
    header, body = rows[0], rows[1:]
    table = doc.add_table(rows=1, cols=len(header))
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, text in enumerate(header):
        cell = table.rows[0].cells[i]
        cell.text = ""
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = p.add_run(text)
        run.bold = True
        run.font.size = Pt(font_size)
        run.font.name = FONT
        run.font.color.rgb = BLACK
    for row in body:
        cells = table.add_row().cells
        for i, text in enumerate(row[: len(header)]):
            cells[i].text = ""
            p = cells[i].paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT if i == 0 else WD_ALIGN_PARAGRAPH.CENTER
            add_rich_text(p, text, size=font_size)
    doc.add_paragraph()


def split_row(line):
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


def parse(src):
    """Yield blocks: (kind, payload)."""
    lines = src.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        stripped = line.strip()
        if not stripped:
            i += 1
            continue
        if stripped.startswith("$$"):
            body = stripped[2:]
            i += 1
            if "$$" not in body:
                parts = [body]
                while i < len(lines):
                    nxt = lines[i].strip()
                    i += 1
                    if "$$" in nxt:
                        parts.append(nxt.split("$$")[0])
                        break
                    parts.append(nxt)
                body = " ".join(parts)
            else:
                body = body.split("$$")[0]
            yield ("formula", body.strip())
            continue
        if stripped.startswith("#"):
            level = len(stripped) - len(stripped.lstrip("#"))
            yield ("heading", (min(level, 3), stripped[level:].strip()))
            i += 1
            continue
        if set(stripped) <= {"-", " "} and len(stripped) >= 3:
            i += 1
            continue
        if stripped.startswith("|"):
            block = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                row = lines[i].strip()
                if not set(row) <= {"|", "-", ":", " "}:
                    block.append(split_row(row))
                i += 1
            yield ("table", block)
            continue
        if stripped.startswith("- "):
            block = []
            while i < len(lines) and lines[i].strip().startswith("- "):
                item = lines[i].strip()[2:]
                i += 1
                while i < len(lines) and lines[i].startswith("  ") and lines[i].strip() \
                        and not lines[i].strip().startswith("- "):
                    item += " " + lines[i].strip()
                    i += 1
                block.append(item)
            yield ("bullets", block)
            continue
        if re.match(r"^\d+\.\s", stripped):
            block = []
            while i < len(lines) and re.match(r"^\d+\.\s", lines[i].strip()):
                item = re.sub(r"^\d+\.\s", "", lines[i].strip())
                i += 1
                while i < len(lines) and lines[i].startswith("  ") and lines[i].strip() \
                        and not re.match(r"^\d+\.\s", lines[i].strip()):
                    item += " " + lines[i].strip()
                    i += 1
                block.append(item)
            yield ("numbers", block)
            continue
        block = []
        while i < len(lines) and lines[i].strip() and not lines[i].strip().startswith(
                ("#", "|", "- ", "$$")):
            block.append(lines[i].strip())
            i += 1
        yield ("text", " ".join(block))


def main():
    doc = Document()
    setup_styles(doc)
    section = doc.sections[0]
    section.page_height, section.page_width = Cm(29.7), Cm(21.0)
    section.top_margin = section.bottom_margin = Cm(2.0)
    section.left_margin, section.right_margin = Cm(3.0), Cm(2.0)
    add_page_number_footer(section, "Giải thích công thức · Đề tài 15")

    with open(SRC, encoding="utf-8") as fh:
        source = fh.read()

    for kind, payload in parse(source):
        if kind == "heading":
            level, text = payload
            if level == 1:
                c0 = doc.sections[0]
                p = doc.add_paragraph()
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                run = p.add_run("GIẢI THÍCH CÔNG THỨC & CÁCH ĐỌC KẾT QUẢ")
                run.bold = True
                run.font.size = Pt(18)
                run.font.name = FONT
                run.font.color.rgb = BLACK
                p2 = doc.add_paragraph()
                p2.alignment = WD_ALIGN_PARAGRAPH.CENTER
                run = p2.add_run("Tài liệu kèm theo báo cáo Đề tài 15 · AgriScan Lab · TH81118")
                run.italic = True
                run.font.size = Pt(11)
                run.font.name = FONT
                run.font.color.rgb = BLACK
                doc.add_paragraph()
            else:
                doc.add_heading(text, level=level)
        elif kind == "formula":
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.space_before = Pt(6)
            p.paragraph_format.space_after = Pt(6)
            p.paragraph_format.keep_together = True
            add_equation(p, payload, fallback=payload, size=12)
        elif kind == "table":
            add_table(doc, payload)
        elif kind == "bullets":
            for item in payload:
                p = doc.add_paragraph()
                p.paragraph_format.left_indent = Cm(0.6)
                p.paragraph_format.space_after = Pt(3)
                run = p.add_run("•  ")
                run.font.size = Pt(12)
                run.font.name = FONT
                run.font.color.rgb = BLACK
                add_rich_text(p, item)
        elif kind == "numbers":
            for index, item in enumerate(payload, 1):
                p = doc.add_paragraph()
                p.paragraph_format.left_indent = Cm(0.6)
                p.paragraph_format.space_after = Pt(3)
                run = p.add_run(f"{index}.  ")
                run.font.size = Pt(12)
                run.font.name = FONT
                run.font.color.rgb = BLACK
                add_rich_text(p, item)
        else:
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            add_rich_text(p, payload)

    doc.save(OUT)
    print("wrote", OUT, os.path.getsize(OUT), "bytes")


if __name__ == "__main__":
    main()
