#!/usr/bin/env python3
"""Generate the Word report for topic 15 from the actual lab results.

Run: python3 docs/lab/make_report_docx.py
Out: docs/lab/TieuLuan_DeTai15_AgriScanLab.docx
"""
from __future__ import annotations

import os
from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

from docx_math import add_equation

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
FIG = os.path.join(ROOT, "docs", "lab", "figures")
OUT = os.path.join(ROOT, "docs", "lab", "TieuLuan_DeTai15_AgriScanLab.docx")

GREEN = RGBColor(0x1F, 0x6B, 0x45)
DARK = RGBColor(0x17, 0x21, 0x1A)
MUTED = RGBColor(0x66, 0x73, 0x6A)


def set_cell_shading(cell, color: str):
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), color)
    tc_pr.append(shd)


def set_repeat_table_header(row):
    tr = row._tr
    tr_pr = tr.get_or_add_trPr()
    tbl_header = OxmlElement("w:tblHeader")
    tbl_header.set(qn("w:val"), "true")
    tr_pr.append(tbl_header)


def add_table(doc, headers, rows, widths=None, font_size=10):
    table = doc.add_table(rows=1, cols=len(headers))
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    hdr = table.rows[0]
    set_repeat_table_header(hdr)
    for i, text in enumerate(headers):
        cell = hdr.cells[i]
        cell.text = ""
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = p.add_run(str(text))
        run.bold = True
        run.font.size = Pt(font_size)
        run.font.name = "Times New Roman"
        set_cell_shading(cell, "D9EAD3")
    for row in rows:
        cells = table.add_row().cells
        for i, value in enumerate(row):
            cells[i].text = ""
            p = cells[i].paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT if i == 0 else WD_ALIGN_PARAGRAPH.CENTER
            run = p.add_run(str(value))
            run.font.size = Pt(font_size)
            run.font.name = "Times New Roman"
    if widths:
        for row in table.rows:
            for i, width in enumerate(widths):
                row.cells[i].width = Cm(width)
    doc.add_paragraph()
    return table


def add_caption(doc, text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run(text)
    run.italic = True
    run.font.size = Pt(10)
    run.font.name = "Times New Roman"
    run.font.color.rgb = MUTED


def add_figure(doc, filename, caption, width_cm=15.5):
    path = os.path.join(FIG, filename)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.add_run().add_picture(path, width=Cm(width_cm))
    add_caption(doc, caption)


def add_formula(doc, latex, note=None, fallback=None):
    """Insert a native Word equation (OMML) generated from a LaTeX string."""
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(2)
    p.paragraph_format.keep_together = True
    add_equation(p, latex, fallback=fallback, size=12)
    if note:
        p2 = doc.add_paragraph()
        p2.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r2 = p2.add_run(note)
        r2.font.size = Pt(9.5)
        r2.font.name = "Times New Roman"
        r2.font.color.rgb = MUTED
        r2.italic = True


def add_bullets(doc, items):
    for item in items:
        p = doc.add_paragraph(item, style="List Bullet")
        p.paragraph_format.space_after = Pt(2)


def add_numbered(doc, items):
    for item in items:
        p = doc.add_paragraph(item, style="List Number")
        p.paragraph_format.space_after = Pt(2)


def add_code(doc, lines):
    for line in lines:
        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.left_indent = Cm(0.5)
        p_pr = p._p.get_or_add_pPr()
        shd = OxmlElement("w:shd")
        shd.set(qn("w:val"), "clear")
        shd.set(qn("w:color"), "auto")
        shd.set(qn("w:fill"), "F2F2F2")
        p_pr.append(shd)
        run = p.add_run(line)
        run.font.name = "Consolas"
        run.font.size = Pt(9)


def add_toc(doc):
    p = doc.add_paragraph()
    run = p.add_run()
    fld_begin = OxmlElement("w:fldChar")
    fld_begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = 'TOC \\o "1-3" \\h \\z \\u'
    fld_sep = OxmlElement("w:fldChar")
    fld_sep.set(qn("w:fldCharType"), "separate")
    placeholder = OxmlElement("w:t")
    placeholder.text = "Nhấn chuột phải → Update Field để cập nhật mục lục."
    fld_end = OxmlElement("w:fldChar")
    fld_end.set(qn("w:fldCharType"), "end")
    for el in (fld_begin, instr, fld_sep, placeholder, fld_end):
        run._r.append(el)


def add_page_number_footer(section):
    footer = section.footer
    p = footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run()
    fld_begin = OxmlElement("w:fldChar")
    fld_begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = "PAGE"
    fld_sep = OxmlElement("w:fldChar")
    fld_sep.set(qn("w:fldCharType"), "separate")
    text = OxmlElement("w:t")
    text.text = "1"
    fld_end = OxmlElement("w:fldChar")
    fld_end.set(qn("w:fldCharType"), "end")
    for el in (fld_begin, instr, fld_sep, text, fld_end):
        run._r.append(el)


def add_header_text(section, text):
    header = section.header
    p = header.paragraphs[0]
    p.text = text
    p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    for run in p.runs:
        run.font.size = Pt(9)
        run.font.name = "Times New Roman"
        run.font.color.rgb = MUTED


def setup_styles(doc):
    styles = doc.styles
    normal = styles["Normal"]
    normal.font.name = "Times New Roman"
    normal.font.size = Pt(12)
    normal.font.color.rgb = DARK
    normal.paragraph_format.line_spacing = 1.3
    normal.paragraph_format.space_after = Pt(6)
    for name, size in [("Heading 1", 16), ("Heading 2", 14), ("Heading 3", 12.5)]:
        st = styles[name]
        st.font.name = "Times New Roman"
        st.font.size = Pt(size)
        st.font.bold = True
        st.font.color.rgb = GREEN
        st.paragraph_format.space_before = Pt(12)
        st.paragraph_format.space_after = Pt(4)


def main():
    doc = Document()
    section = doc.sections[0]
    section.page_height = Cm(29.7)
    section.page_width = Cm(21.0)
    section.top_margin = Cm(2.2)
    section.bottom_margin = Cm(2.2)
    section.left_margin = Cm(2.8)
    section.right_margin = Cm(2.2)
    setup_styles(doc)
    add_header_text(section, "AgriScan Lab · Đề tài 15 · Hệ thống thị giác máy tính")
    add_page_number_footer(section)

    doc.core_properties.title = "Nhận biết bệnh trên lá, kiểm chứng chéo giữa các vườn"
    doc.core_properties.author = "Lê Ngọc Tân — 1923050301"
    doc.core_properties.subject = "TH81118 — Hệ thống thị giác máy tính"

    # ── Title page ──────────────────────────────────────────────────────
    for _ in range(3):
        doc.add_paragraph()
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run("TRƯỜNG ĐẠI HỌC CÔNG NGHỆ ĐỒNG NAI")
    r.bold = True; r.font.size = Pt(14); r.font.name = "Times New Roman"

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run("KHOA CÔNG NGHỆ THÔNG TIN")
    r.bold = True; r.font.size = Pt(13); r.font.name = "Times New Roman"

    doc.add_paragraph()
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run("TIỂU LUẬN MÔN HỌC")
    r.bold = True; r.font.size = Pt(15); r.font.name = "Times New Roman"

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run("HỆ THỐNG THỊ GIÁC MÁY TÍNH — TH81118")
    r.bold = True; r.font.size = Pt(15); r.font.name = "Times New Roman"

    doc.add_paragraph()
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run("ĐỀ TÀI 15")
    r.bold = True; r.font.size = Pt(14); r.font.color.rgb = GREEN; r.font.name = "Times New Roman"

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run("Nhận biết bệnh trên lá, kiểm chứng chéo giữa các vườn:\nmô hình có học đặc điểm bệnh hay chỉ học chỗ chụp?")
    r.bold = True; r.font.size = Pt(18); r.font.name = "Times New Roman"

    for _ in range(3):
        doc.add_paragraph()

    info = [
        ("Học viên thực hiện", "Lê Ngọc Tân"),
        ("Mã số", "1923050301"),
        ("Giảng viên hướng dẫn", "TS. Võ Thị Tường Vi"),
        ("Thời gian", "Tháng 12/2026"),
    ]
    table = doc.add_table(rows=0, cols=2)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    for k, v in info:
        cells = table.add_row().cells
        cells[0].text = ""
        p = cells[0].paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        r = p.add_run(k + ":")
        r.bold = True; r.font.size = Pt(12); r.font.name = "Times New Roman"
        cells[1].text = ""
        p = cells[1].paragraphs[0]
        r = p.add_run(v)
        r.font.size = Pt(12); r.font.name = "Times New Roman"

    doc.add_page_break()

    # ── TOC ────────────────────────────────────────────────────────────
    doc.add_heading("Mục lục", level=1)
    add_toc(doc)
    doc.add_paragraph()
    p = doc.add_paragraph()
    r = p.add_run("Ghi chú: mở Word, chuột phải vào mục lục → Update Field → Update entire table.")
    r.italic = True; r.font.size = Pt(9.5); r.font.color.rgb = MUTED
    doc.add_page_break()

    # ── Abstract ──────────────────────────────────────────────────────
    doc.add_heading("Tóm tắt", level=1)
    doc.add_paragraph(
        "Đề tài đặt câu hỏi: khi một mô hình thị giác máy tính nhận diện bệnh trên lá đạt độ chính xác cao "
        "trên tập kiểm thử, mô hình thực sự học đặc điểm bệnh hay chỉ học màu sắc, ánh sáng và bối cảnh nơi chụp? "
        "Báo cáo xây dựng một pipeline thực nghiệm trên bộ ảnh lúa Rice Leaf Disease Images (5.932 ảnh, 4 lớp bệnh, "
        "29 nhóm chụp gốc), dùng hai baseline cổ điển: lược đồ màu HSV (521 chiều) và HOG (8.100 chiều), phân loại bằng "
        "logistic regression. Dữ liệu được chia theo hai cách: random 80/20 (dễ rò rỉ vì ảnh augment của cùng một ảnh gốc "
        "nằm ở cả hai phía) và grouped 80/20 theo nhóm chụp gốc (nhóm test chưa thấy). Ngoài miền, mô hình được kiểm tra "
        "trên 53 ảnh lúa Việt Nam (3 lớp bệnh)."
    )
    doc.add_paragraph(
        "Kết quả: HSV đạt 99,93% grouped và 100% random; HOG đạt 66,59% grouped và 94,10% random. Trên ảnh Việt Nam, "
        "HSV đạt 41,51% và HOG 28,30% — thấp hơn hoặc gần mức ngẫu nhiên 33,3%. Khoảng cách lớn giữa trong miền và "
        "ngoài miền cho thấy mô hình bị ảnh hưởng mạnh bởi điều kiện chụp; riêng HSV gần như học “chữ ký màu/nền” của "
        "bộ dữ liệu. Vì vậy, kết quả trong miền cao chưa đủ để kết luận mô hình học bệnh."
    )
    doc.add_paragraph(
        "Báo cáo bổ sung bốn thí nghiệm shortcut đo trực tiếp trên cùng split grouped: (1) chỉ dùng viền ngoài 15% khung "
        "ảnh — tức bỏ trung tâm, nơi vết bệnh nằm — vẫn đạt 99,93%; (2) lưới màu thô 4×4, 96 chiều, không chi tiết vết "
        "bệnh, vẫn đạt 78,92%; (3) 21/21 ảnh lá lúa khỏe mạnh ngoài miền bị mô hình gán vào một trong bốn lớp bệnh với "
        "confidence xấp xỉ 100%; (4) ECE nội miền của HOG là 0,328 và ngoài miền của HSV/HOG là 0,581/0,709, nghĩa là "
        "confidence không đáng tin. Cùng với chuỗi 94,10% → 66,59% (random → grouped) và 99,93% → 41,51% (trong → ngoài "
        "miền), bằng chứng định lượng nghiêng về giả thuyết mô hình học màu/nền của nơi chụp thay vì học vết bệnh."
    )
    doc.add_paragraph(
        "Báo cáo trình bày đầy đủ công thức của các bước: chuyển đổi HSV, lược đồ màu, các độ đo so sánh lược đồ, HOG, "
        "logistic/softmax, SVM, chia nhóm và leave-one-orchard-out, các metric đánh giá, khoảng tin cậy Wilson, "
        "định lý domain shift và Grad-CAM, kèm kết quả đo của từng thí nghiệm shortcut. Thí nghiệm che nền bằng mask lá, "
        "background randomization và Grad-CAM trên CNN vẫn là bước tiếp theo."
    )

    # Three sentences box
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run("Ba câu bắt buộc của đề tài")
    r.bold = True; r.font.size = Pt(12); r.font.name = "Times New Roman"

    box = doc.add_table(rows=3, cols=2)
    box.style = "Table Grid"
    box.alignment = WD_TABLE_ALIGNMENT.CENTER
    triples = [
        ("Đầu vào", "Ảnh màu một lá lúa chụp bằng điện thoại, kèm nhãn bệnh do chuyên gia xác nhận và mã nhóm chụp/vườn."),
        ("Đầu ra", "Một trong 4 lớp bệnh (bạc lá, đạo ôn, đốm nâu, vàng lùn) kèm top-k xác suất."),
        ("Đo đúng/sai", "Accuracy và macro-F1 trên nhóm chụp chưa thấy; khoảng cách so với random split và tập Việt Nam ngoài miền."),
    ]
    for i, (k, v) in enumerate(triples):
        c0, c1 = box.rows[i].cells
        set_cell_shading(c0, "E4F1E8")
        c0.text = ""
        p = c0.paragraphs[0]
        r = p.add_run(k); r.bold = True; r.font.size = Pt(11); r.font.name = "Times New Roman"
        c1.text = ""
        p = c1.paragraphs[0]
        r = p.add_run(v); r.font.size = Pt(11); r.font.name = "Times New Roman"
    doc.add_paragraph()

    # ── 1. Introduction ──────────────────────────────────────────────
    doc.add_heading("1. Mở đầu", level=1)
    doc.add_heading("1.1. Bối cảnh và động lực", level=2)
    doc.add_paragraph(
        "Bệnh trên lá là một trong những nguyên nhân chính làm giảm năng suất lúa. Ứng dụng điện thoại có thể giúp nông dân "
        "phát hiện sớm, nhưng phần lớn mô hình được huấn luyện trên ảnh chụp trong điều kiện có kiểm soát. Khi mang ra "
        "vườn thật, ánh sáng, nền đất, giống cây, khoảng cách chụp và thiết bị thay đổi. Mô hình có thể vẫn đạt accuracy cao "
        "trên tập test cùng miền nhưng giảm mạnh khi đổi vườn — hiện tượng domain shift."
    )
    doc.add_paragraph(
        "Câu hỏi của đề tài không chỉ là “mô hình đúng bao nhiêu phần trăm” mà là “mô hình đang dựa vào tín hiệu nào”. "
        "Nếu một mô hình chỉ cần nhìn màu nền hoặc vị trí chụp đã đoán đúng lớp, thì accuracy cao không chứng minh mô hình "
        "học được đặc điểm bệnh. Đây là bài toán shortcut learning và spurious correlation trong thị giác máy tính."
    )

    doc.add_heading("1.2. Câu hỏi nghiên cứu và giả thuyết", level=2)
    add_bullets(doc, [
        "RQ1: Accuracy/macro-F1 giảm bao nhiêu khi chuyển từ nhóm chụp đã thấy sang nhóm chụp chưa thấy?",
        "RQ2: Mô hình có thể đoán bệnh chỉ từ nền/màu sắc của nơi chụp không?",
        "RQ3: Mô hình cổ điển (HSV, HOG) khác nhau thế nào về mức độ phụ thuộc màu sắc và bối cảnh?",
    ])
    doc.add_paragraph("Các giả thuyết:")
    add_bullets(doc, [
        "H1: Accuracy grouped thấp hơn random split vì random split bị rò rỉ ảnh gần trùng.",
        "H2: Accuracy ngoài miền thấp hơn đáng kể so với trong miền.",
        "H3: HSV có khoảng cách trong/ngoài miền lớn hơn HOG vì HSV phụ thuộc màu/nền mạnh hơn.",
    ])

    doc.add_heading("1.3. Đóng góp", level=2)
    add_numbered(doc, [
        "Xây dựng pipeline thực nghiệm tái lập được cho bài toán bệnh lá: manifest, chia nhóm chụp, huấn luyện, đánh giá.",
        "So sánh baseline toàn cục (HSV histogram) và cục bộ (HOG) trên cùng protocol, có cả random và grouped split.",
        "Đo accuracy ngoài miền trên 53 ảnh lúa Việt Nam, cho thấy khoảng cách domain shift thực tế.",
        "Bốn probe shortcut đo trực tiếp (viền 15%, crop giữa, lưới màu 4×4, xáo trộn pixel) cùng calibration ECE, "
        "kiểm định McNemar và 21 ảnh khoẻ mạnh — chứng minh trực tiếp rằng biểu diễn màu đủ để dựng lại kết quả trong miền.",
        "Cài đặt bản Rust full-stack (Axum + SQLx + Dioxus/WASM) để demo và thu thập dữ liệu, không phụ thuộc Android.",
        "Trình bày đầy đủ công thức và tiêu chí đánh giá để trả lời câu hỏi “học bệnh hay học chỗ chụp”.",
    ])

    doc.add_heading("1.4. Phạm vi và cách gọi “vườn”", level=2)
    doc.add_paragraph(
        "Bộ dữ liệu công khai không kèm mã vườn. Vì vậy, báo cáo dùng “nhóm chụp gốc” (prefix trong tên file, ví dụ BLAST1, "
        "BROWNSPOT3) làm đơn vị xấp xỉ cho vườn/phiên chụp. Cách gọi chính xác là cross-field/cross-region; chỉ gọi "
        "cross-orchard khi có mã vườn thật do người thu thập gán. Đây là hạn chế được nêu rõ trong phần 7."
    )

    # ── 2. Theory ────────────────────────────────────────────────────
    doc.add_heading("2. Cơ sở lý thuyết thị giác máy tính", level=1)
    doc.add_paragraph(
        "Chương này trình bày các công thức được dùng trong báo cáo, bám theo Chương 2–5 của học phần: tạo ảnh và màu, "
        "biểu diễn toàn cục, đặc trưng cục bộ, phân loại và đánh giá."
    )

    doc.add_heading("2.1. Ảnh màu và không gian HSV", level=2)
    doc.add_paragraph(
        "Ảnh số là ma trận điểm ảnh. Với ảnh màu RGB, mỗi điểm ảnh có ba kênh [1], [2]. HSV tách thông tin màu (hue), độ bão hoà "
        "(saturation) và độ sáng (value), giúp giảm ảnh hưởng của cường độ sáng so với RGB."
    )
    add_formula(doc, r"V=\max(R,G,B),\quad \Delta=\max(R,G,B)-\min(R,G,B)",
                "V là độ sáng; Δ là khoảng biến thiên màu.")
    add_formula(doc, r"S=\frac{\Delta}{V}\ (V>0),\quad S=0\ (V=0)")
    add_formula(doc, r"H=60^\circ\cdot\left(\frac{G-B}{\Delta}\bmod 6\right)\quad \text{khi } \max=R")
    add_formula(doc, r"H=60^\circ\cdot\left(\frac{B-R}{\Delta}+2\right)\quad \text{khi } \max=G")
    add_formula(doc, r"H=60^\circ\cdot\left(\frac{R-G}{\Delta}+4\right)\quad \text{khi } \max=B")
    doc.add_paragraph(
        "OpenCV biểu diễn H trong [0,180), S và V trong [0,255]. Vì H là góc, đỏ nằm ở cả hai đầu thang; khi làm histogram "
        "cần gộp bin đầu/cuối hoặc dịch thang. Pixel xám (S thấp) không có hue ổn định và thường dồn vào bin 0 nếu không mask."
    )
    add_formula(doc, r"H_b=\frac{1}{N}\sum_{i=1}^{N}\mathbf{1}[h_i\in b],\quad \sum_b H_b=1",
                "Lược đồ màu đã chuẩn hoá: đếm tỉ lệ pixel rơi vào bin b; bỏ vị trí không gian.")
    doc.add_paragraph(
        "Hệ quả: histogram bất biến với dịch chuyển, xoay và thay đổi kích thước, nhưng cũng mất thông tin vị trí. Nếu nền "
        "chiếm phần lớn ảnh, histogram mô tả nền nhiều hơn mô tả vết bệnh. Đây là lý do HSV dễ trở thành shortcut."
    )

    doc.add_heading("2.2. So sánh hai lược đồ", level=2)
    doc.add_paragraph("Ba độ đo được dùng trong Chương 3:")
    add_formula(doc, r"\text{Intersection: } S(H,K)=\sum_b \min(H_b,K_b)",
                "Càng lớn càng giống; bằng 1 khi hai lược đồ trùng nhau.")
    add_formula(doc, r"\text{Chi-square: } \chi^2(H,K)=\sum_b \frac{(H_b-K_b)^2}{H_b+K_b}",
                "Càng nhỏ càng giống; nhạy với bin khác biệt mạnh.")
    add_formula(doc, r"\text{Bhattacharyya: } d_B(H,K)=\sqrt{1-\sum_b\sqrt{H_b\cdot K_b}}",
                "Càng nhỏ càng giống; là khoảng cách, không phải điểm số.")
    doc.add_paragraph(
        "Cả ba độ đo chỉ so từng bin, không nhìn vị trí. Vì vậy chúng phù hợp để mô tả màu tổng thể nhưng không đủ để "
        "phân biệt hai ảnh có cùng bảng màu nhưng bố cục bệnh khác nhau."
    )

    doc.add_heading("2.3. Đặc trưng cục bộ HOG", level=2)
    doc.add_paragraph(
        "HOG (Histogram of Oriented Gradients) mô tả phân bố hướng gradient trong các ô. Với ảnh xám I, gradient theo hai trục:"
    )
    add_formula(doc, r"g_x=I(x+1,y)-I(x-1,y),\quad g_y=I(x,y+1)-I(x,y-1)")
    add_formula(doc, r"m=\sqrt{g_x^2+g_y^2},\quad \theta=\mathrm{atan2}(g_y,g_x)\bmod \pi",
                "Dùng gradient không dấu trong [0, π).")
    add_formula(doc, r"h_c[b]=\sum_{p\in c} m_p\cdot\mathbf{1}[\theta_p\in b]",
                "Mỗi ô 8×8 điểm ảnh có histogram 9 hướng, cộng có trọng số theo độ lớn gradient.")
    add_formula(doc, r"v_{\text{block}}=\frac{v}{\sqrt{\|v\|^2+\varepsilon}},\quad \mathrm{clip}(v,0,0.2)",
                "Chuẩn hoá block 2×2 ô để giảm ảnh hưởng tương phản cục bộ.")
    doc.add_paragraph(
        "Cấu hình trong báo cáo: ảnh 128×128, ô 8×8, block 2×2, stride 1 ô, 9 hướng. Số chiều: 15×15 block × 4 ô × 9 bin "
        "= 8.100. HOG bền hơn với thay đổi sáng cục bộ và mô tả hình dạng/kết cấu vết bệnh, nhưng vẫn có thể học kết cấu nền."
    )

    doc.add_heading("2.4. Phân loại: logistic regression và SVM", level=2)
    doc.add_paragraph(
        "Với K lớp, logistic regression tính logit rồi softmax:"
    )
    add_formula(doc, r"z=Wx+b,\quad p_k=\frac{\exp(z_k)}{\sum_j \exp(z_j)}")
    add_formula(doc, r"L=-\sum_k y_k\log p_k",
                "Cross-entropy; y là one-hot. Dự đoán là argmax_k p_k.")
    doc.add_paragraph(
        "Trong cài đặt Rust, mỗi lớp có một vector trọng số (one-vs-rest), huấn luyện bằng SGD với loss log-loss, "
        "alpha = 10⁻⁴, max_iter = 2000. Ưu điểm: inference rất nhẹ (một phép nhân ma trận), dễ port sang Rust, không cần "
        "ONNX runtime."
    )
    doc.add_paragraph("SVM nhị phân giải bài toán:")
    add_formula(doc, r"\min_{w,b}\ \frac{1}{2}\|w\|^2+C\sum_i \max\left(0,1-y_i(w^\top x_i+b)\right)",
                "Hinge loss; C đánh đổi margin và lỗi huấn luyện.")
    add_formula(doc, r"\max_{\alpha}\ \sum_i \alpha_i-\frac{1}{2}\sum_{i,j}\alpha_i\alpha_j y_i y_j K(x_i,x_j)")
    add_formula(doc, r"\text{s.t.}\quad 0\le \alpha_i\le C,\quad \sum_i \alpha_i y_i=0")
    add_formula(doc, r"\text{RBF:}\quad K(x,z)=\exp\left(-\gamma\|x-z\|^2\right)",
                "γ lớn → biên cong, dễ overfit; γ nhỏ → biên mượt.")
    doc.add_paragraph(
        "SVM RBF là baseline mạnh nhưng nặng hơn logistic khi triển khai vì phải lưu support vector và tính kernel. Báo cáo "
        "dùng logistic cho bản Rust để giữ inference nhẹ; SVM được nhắc như mốc so sánh lý thuyết và đã dùng trong pilot."
    )

    doc.add_heading("2.5. Chia dữ liệu theo vườn và metric", level=2)
    doc.add_paragraph(
        "Random split dễ rò rỉ vì ảnh augment của cùng một ảnh gốc có thể nằm ở cả train và test. Grouped split giữ toàn bộ "
        "nhóm chụp về một phía:"
    )
    add_formula(doc, r"D=\{(x_i,y_i,g_i)\},\quad \text{Train}_g=\{i:g_i\ne g\},\quad \text{Test}_g=\{i:g_i=g\}")
    add_formula(doc, r"\mathrm{Acc}_g=\frac{1}{|\text{Test}_g|}\sum_{i\in\text{Test}_g}\mathbf{1}[\hat{y}(x_i)=y_i]")
    add_formula(doc, r"\mathrm{Acc}_{\text{LOGO}}=\frac{\sum_g |\text{Test}_g|\cdot \mathrm{Acc}_g}{N}",
                "Leave-one-orchard-out: mỗi vườn lần lượt làm test; báo cáo trung bình có trọng số.")
    doc.add_paragraph("Các metric phân loại:")
    add_formula(doc, r"P_k=\frac{TP_k}{TP_k+FP_k},\quad R_k=\frac{TP_k}{TP_k+FN_k}")
    add_formula(doc, r"F1_k=\frac{2P_kR_k}{P_k+R_k},\quad \text{Macro-F1}=\frac{1}{K}\sum_k F1_k")
    add_formula(doc, r"\text{Balanced acc}=\frac{1}{K}\sum_k R_k",
                "Trung bình recall các lớp; phù hợp khi lớp mất cân bằng.")
    doc.add_paragraph(
        "Confusion matrix C[i,j] đếm số mẫu lớp i bị dự đoán thành lớp j. Với test nhỏ, báo cáo thêm khoảng tin cậy Wilson [24]:"
    )
    add_formula(doc, r"\mathrm{CI}_{\text{Wilson}}=\frac{p+\frac{z^2}{2n}\pm z\sqrt{\frac{p(1-p)}{n}+\frac{z^2}{4n^2}}}{1+\frac{z^2}{n}}",
                "z = 1,96 cho 95%; p = accuracy; n = số mẫu test.")
    doc.add_paragraph("So sánh hai mô hình trên cùng test set bằng McNemar [23]:")
    add_formula(doc, r"\chi^2=\frac{(b-c)^2}{b+c}",
                "b: model 1 đúng/model 2 sai; c: ngược lại. Dùng continuity correction khi mẫu nhỏ.")
    doc.add_paragraph("Calibration: ECE đo mức lệch giữa confidence và accuracy [21]:")
    add_formula(doc, r"\mathrm{ECE}=\sum_{m=1}^{M}\frac{|B_m|}{N}\left|\mathrm{acc}(B_m)-\mathrm{conf}(B_m)\right|",
                "Chia confidence thành M bin; confidence cao nhưng accuracy thấp → ECE lớn.")

    doc.add_heading("2.6. Domain shift và shortcut learning", level=2)
    doc.add_paragraph(
        "Domain shift xảy ra khi phân phối P(x,y) ở nguồn và đích khác nhau. Một chặn lý thuyết quen thuộc:"
    )
    add_formula(doc, r"\varepsilon_T(h)\le \varepsilon_S(h)+\frac{1}{2}d_{\mathcal{H}}(D_S,D_T)+\lambda",
                "ε: lỗi; d_H: khoảng cách phân phối giữa hai miền; λ: lỗi của bộ phân loại lý tưởng trên cả hai miền.")
    doc.add_paragraph(
        "Shortcut learning là khi mô hình dùng đặc trưng tương quan với nhãn trong train nhưng không nhân quả, ví dụ màu nền, "
        "ánh sáng, vị trí chụp [16], [17]. Domain shift được lý thuyết hoá bởi khoảng cách phân phối nguồn–đích [18]. Để kiểm tra, ta so sánh:"
    )
    add_formula(doc, r"A_B=\frac{1}{|D_B|}\sum_p \mathbf{1}[f(x^B_p)=y],\quad A_F=\frac{1}{|D_F|}\sum_p \mathbf{1}[f(x^F_p)=y]",
                "x^B: chỉ nền; x^F: chỉ lá. Nếu A_B ≫ 1/K, nền có tín hiệu dự đoán.")
    doc.add_paragraph(
        "Grad-CAM cho biết vùng ảnh đóng góp vào quyết định [8]. Với feature map A^k và lớp c:"
    )
    add_formula(doc, r"\alpha_k^c=\frac{1}{Z}\sum_{i,j}\frac{\partial y^c}{\partial A_{i,j}^k},\quad L^c=\mathrm{ReLU}\left(\sum_k \alpha_k^c A^k\right)")
    add_formula(doc, r"r_{\text{in}}=\frac{\sum_{p\in M_{\text{leaf}}} L_p^c}{\sum_p L_p^c}",
                "r_in thấp → mô hình nhìn ra ngoài lá; r_in cao → tập trung trong lá.")

    doc.add_heading("2.7. Kết nối với nội dung môn học", level=2)
    add_table(doc,
              ["Chương", "Nội dung dùng trong báo cáo"],
              [
                  ["Chương 2 — Tạo ảnh", "Ánh sáng, màu, RGB/HSV, chuẩn hoá màu, ảnh hưởng của thiết bị chụp."],
                  ["Chương 3 — Biểu diễn toàn cục", "Lược đồ màu, chuẩn hoá, intersection/chi-square/Bhattacharyya."],
                  ["Chương 4 — Đặc trưng cục bộ", "Gradient, HOG, block normalization, bất biến với ánh sáng cục bộ."],
                  ["Chương 5 — Phân loại", "Logistic/softmax, SVM, cross-entropy, confusion matrix, precision/recall/F1."],
                  ["Đánh giá", "Grouped split, leave-one-orchard-out, domain shift, calibration, shortcut learning."],
              ],
              widths=[5.2, 11.2], font_size=10)

    # ── 3. Data ─────────────────────────────────────────────────────
    doc.add_heading("3. Dữ liệu và bài toán", level=1)
    doc.add_heading("3.1. Bộ dữ liệu trong miền", level=2)
    doc.add_paragraph(
        "Nguồn: Rice Leaf Disease Images (Sethy et al., 2020), 5.932 ảnh lát cắt 300×300 từ ảnh đồng lúa, 4 lớp bệnh: "
        "bacterial blight, blast, brown spot, tungro. Ảnh đã được augment thành nhiều bản từ 29 ảnh gốc; prefix tên file "
        "được dùng làm group_id. Đây là bộ dữ liệu thực địa nhưng không có mã vườn."
    )
    add_table(doc,
              ["Lớp", "Số ảnh", "Số nhóm chụp"],
              [
                  ["Bacterial blight (bạc lá)", "1.584", "6"],
                  ["Blast (đạo ôn)", "1.440", "9"],
                  ["Brown spot (đốm nâu)", "1.600", "9"],
                  ["Tungro (vàng lùn)", "1.308", "5"],
                  ["Tổng", "5.932", "29"],
              ],
              widths=[7.0, 3.5, 3.5], font_size=10)
    add_caption(doc, "Bảng 1. Phân bố lớp và nhóm chụp của bộ dữ liệu trong miền.")

    doc.add_heading("3.2. Tập ngoài miền Việt Nam", level=2)
    doc.add_paragraph(
        "Bộ ảnh lúa Việt Nam thu thập từ web (Kaggle dsvn_dl) gồm 74 ảnh, 70 ảnh unique, chia 4 thư mục: 01 đốm nâu, "
        "02 đạo ôn, 03 bạc lá, 04 lá khỏe. Báo cáo dùng 53 ảnh bệnh (01/02/03) để đo accuracy vì model chưa có lớp khỏe; "
        "21 ảnh thư mục 04 dùng cho thí nghiệm ảnh khỏe ở mục 5.5. Tập này nhỏ, "
        "nhãn web có thể nhiễu, chỉ dùng như case study ngoài miền, không dùng để kết luận thống kê mạnh."
    )
    add_table(doc,
              ["Thư mục", "Nhãn dùng", "Số ảnh"],
              [
                  ["01", "Brown spot", "13"],
                  ["02", "Blast", "20"],
                  ["03", "Bacterial blight", "20"],
                  ["04", "Healthy (thí nghiệm ảnh khỏe, mục 5.5)", "21"],
                  ["Tổng dùng test accuracy", "—", "53"],
              ],
              widths=[3.5, 6.0, 3.5], font_size=10)
    add_caption(doc, "Bảng 2. Tập ngoài miền Việt Nam.")

    doc.add_heading("3.3. Quy ước nhãn", level=2)
    add_table(doc,
              ["Slug", "Tên hiển thị", "Tác nhân"],
              [
                  ["bacterial_blight", "Bệnh bạc lá", "Xanthomonas oryzae pv. oryzae"],
                  ["blast", "Bệnh đạo ôn", "Magnaporthe oryzae"],
                  ["brown_spot", "Bệnh đốm nâu", "Bipolaris oryzae"],
                  ["tungro", "Bệnh vàng lùn", "Rice tungro bacilliform virus"],
              ],
              widths=[4.5, 5.0, 7.0], font_size=10)
    add_caption(doc, "Bảng 3. Quy ước nhãn dùng trong pipeline.")

    doc.add_heading("3.4. Protocol chia dữ liệu", level=2)
    doc.add_paragraph(
        "Hai cách chia được dùng để làm rõ vai trò của rò rỉ dữ liệu:"
    )
    add_bullets(doc, [
        "Random 80/20: chia ngẫu nhiên theo ảnh, stratified theo lớp. Cách này dễ đưa các bản augment gần trùng của cùng ảnh gốc vào cả train và test.",
        "Grouped 80/20: chia theo group_id (prefix ảnh gốc), seed 0; test gồm 6 nhóm chưa thấy: BACTERAILBLIGHT5, BLAST6, BLAST8, BROWNSPOT6, TUNGRO2, TUNGRO4.",
        "Tập test grouped: 1.338 ảnh, đủ 4 lớp (264 bạc lá, 320 đạo ôn, 200 đốm nâu, 554 vàng lùn).",
        "Ngoài miền: 53 ảnh Việt Nam, không tham gia train.",
    ])
    add_caption(doc, "Bảng 4. Tóm tắt split và số mẫu.")
    add_table(doc,
              ["Split", "Train", "Test", "Ghi chú"],
              [
                  ["Random 80/20", "4.745", "1.187", "Chỉ để so sánh leakage"],
                  ["Grouped 80/20", "4.594", "1.338", "Kết quả chính trong miền"],
                  ["External VN", "—", "53", "Ngoài miền, 3 lớp bệnh"],
              ],
              widths=[4.5, 3.0, 3.0, 6.0], font_size=10)

    # ── 4. Method ───────────────────────────────────────────────────
    doc.add_heading("4. Phương pháp thực nghiệm", level=1)
    doc.add_heading("4.1. Pipeline tổng thể", level=2)
    doc.add_paragraph(
        "Ảnh được giải mã BGR, resize về 128×128 bằng INTER_AREA, trích đặc trưng HSV hoặc HOG, chuẩn hoá z-score, "
        "đưa vào logistic regression, xuất top-k 4 lớp. Bản Rust phục vụ API, UI và inference trong cùng một binary."
    )
    add_figure(doc, "pipeline.png", "Hình 1. Pipeline thực nghiệm từ ảnh lá đến top-k chẩn đoán.")

    doc.add_heading("4.2. Baseline HSV", level=2)
    add_bullets(doc, [
        "Chuyển BGR → HSV bằng OpenCV.",
        "Lược đồ 3 chiều 8×8×8 trên H, S, V; chuẩn hoá L1.",
        "Thêm 9 color moments: mean, std, skewness cho B, G, R.",
        "Vector 521 chiều: 512 bin + 9 moment.",
        "Phân loại logistic one-vs-rest; chuẩn hoá StandardScaler trước khi huấn luyện.",
    ])
    doc.add_paragraph(
        "HSV là baseline toàn cục theo Chương 3. Nó rất nhạy với màu sắc và ánh sáng, nên cũng là công cụ tốt để phát hiện "
        "shortcut màu/nền."
    )

    doc.add_heading("4.3. Baseline HOG", level=2)
    add_bullets(doc, [
        "Ảnh xám 128×128; Sobel 3×3; gradient không dấu 0..π.",
        "Ô 8×8, 9 bin; block 2×2, stride 1 ô; L2-Hys, clip 0.2.",
        "Vector 8.100 chiều.",
        "Logistic one-vs-rest; StandardScaler(with_mean=False).",
    ])
    doc.add_paragraph(
        "HOG là baseline cục bộ theo Chương 4. Nó mô tả hình dạng/kết cấu vết bệnh, ít phụ thuộc màu hơn HSV, nhưng vẫn có "
        "thể học kết cấu nền."
    )

    doc.add_heading("4.4. Huấn luyện và triển khai", level=2)
    add_table(doc,
              ["Thành phần", "Giá trị"],
              [
                  ["Classifier", "SGDClassifier(loss='log_loss', alpha=1e-4, max_iter=2000, tol=1e-4, random_state=42)"],
                  ["Scaler HSV", "StandardScaler(with_mean=True)"],
                  ["Scaler HOG", "StandardScaler(with_mean=False)"],
                  ["Input size", "128×128"],
                  ["Classes", "bacterial_blight, blast, brown_spot, tungro"],
                  ["Confidence", "softmax(logits) × 100"],
                  ["Top-k", "4 lớp"],
              ],
              widths=[4.5, 12.0], font_size=10)
    add_caption(doc, "Bảng 5. Cấu hình huấn luyện và inference.")
    doc.add_paragraph(
        "Bản Rust dùng Axum + SQLx + Dioxus/WASM. Model được export thành JSON (scaler mean/scale, coef, intercept, classes, "
        "metadata), không cần Python runtime. API chính: /api/lab/health, /models, /stats, /captures, /predict, /export.csv. "
        "UI có 6 tab: Tổng quan, Thu thập, Dự đoán, So sánh, Dữ liệu, Mô hình."
    )
    add_figure(doc, "ui_rust.png", "Hình 2. Giao diện AgriScan Lab bản Rust/WASM.", width_cm=15.0)

    doc.add_heading("4.5. Thí nghiệm shortcut (phương pháp)", level=2)
    doc.add_paragraph(
        "Để trả lời “học bệnh hay học chỗ chụp”, bốn thí nghiệm probe được chạy trực tiếp trên chính split grouped 80/20 "
        "(cùng seed 0, cùng bộ test 1.338 ảnh, cùng huấn luyện logistic SGD), chỉ thay biểu diễn đầu vào. Vì vậy mọi khác "
        "biệt kết quả so với baseline là do tín hiệu bị loại bỏ khỏi biểu diễn, không phải do chia dữ liệu khác. Script: "
        "research/scripts/experiment_shortcut.py, kết quả: research/outputs/metrics/shortcut_experiments.json. "
        "Bốn probe và một kiểm tra bất biến:"
    )
    add_table(doc,
              ["Probe", "Cách tạo", "Tín hiệu còn lại"],
              [
                  ["full", "Baseline HSV 521 chiều", "Toàn bộ ảnh"],
                  ["hist_only", "Bỏ 9 moment màu, giữ 512 bin histogram", "Chỉ phân bố màu"],
                  ["border15", "Cắt bỏ vùng giữa, chỉ giữ vành ngoài 15% mỗi chiều (đã tính theo cạnh ngắn)",
                   "Vùng viền: nền, khung ảnh, góc lá — không có vết bệnh"],
                  ["center50", "Cắt vùng giữa 50% theo cạnh ngắn", "Vết bệnh ở giữa, bỏ khung/nền"],
                  ["grid4", "Ảnh 128×128 chia 4×4 ô, mỗi ô lấy mean/std của H,S,V (96 chiều)",
                   "Bố cục màu thô; không còn chi tiết vết bệnh"],
                  ["shuffle", "Xáo trộn vị trí pixel rồi trích xuất lại HSV", "Cùng phân bố màu, khác hoàn toàn bố cục"],
              ],
              widths=[2.4, 7.2, 6.4], font_size=9.5)
    add_caption(doc, "Bảng 6. Thiết kế bốn probe shortcut; kết quả đo ở mục 5.4.")
    doc.add_paragraph(
        "Ngoài ra còn đo: (a) ảnh khỏe mạnh ngoài miền — 21 ảnh thư mục 04 bị loại khỏi test accuracy nay được đưa vào "
        "mô hình 4 lớp để xem mô hình phản ứng thế nào với lá không bệnh; (b) calibration bằng ECE 15 bin trên cả test "
        "trong miền lẫn ngoài miền; (c) kiểm định McNemar giữa HSV và HOG; (d) độ chính xác theo từng nhóm chụp trong test; "
        "(e) bản đồ đóng góp (attribution) của từng pixel màu cho lớp dự đoán — vì logistic tuyến tính trên histogram "
        "màu nên đóng góp tính được đúng nghĩa, không cần xấp xỉ. Các probe che lá bằng mask (foreground-only "
        "đúng nghĩa) chưa chạy vì bộ dữ liệu không kèm mask phân đoạn; bốn probe trên thay cho các đo đó bằng thao tác cắt "
        "vùng và phá cấu trúc không gian. Background randomization và Grad-CAM trên CNN vẫn là bước tiếp theo (mục 6.4)."
    )
    add_bullets(doc, [
        "Background randomization: ghép lá lên nền ngẫu nhiên; nếu OOD cải thiện, mô hình bớt phụ thuộc nền.",
        "Che lá bằng mask (background-only / foreground-only đúng nghĩa) khi có mask phân đoạn.",
        "Color normalization: gray-world/CLAHE trước khi huấn luyện; nếu gap trong/ngoài miền giảm, ánh sáng/màu là shortcut.",
        "Group-level color classifier: phân loại lớp từ mean HSV của nhóm chụp; nếu cao, màu nhóm chụp đã đủ đoán lớp.",
        "Grad-CAM trên CNN: đo tỉ lệ năng lượng trong mask lá (r_in); nếu thấp, mô hình nhìn ra nền.",
    ])

    doc.add_heading("4.6. Tái lập", level=2)
    add_code(doc, [
        "cd /home/ngoctan/Downloads/AgriScanLab",
        "python3 research/scripts/build_manifest.py --data-dir \".research_data/benh_lua/Rice Leaf Disease Images\" \\",
        "  --source rice_leaf --crop rice --out research/data/manifests/rice_leaf.csv",
        "python3 research/scripts/make_splits.py --manifest research/data/manifests/rice_leaf.csv \\",
        "  --out-dir research/data/splits --group-key group_id",
        "python3 research/scripts/export_rust_models.py",
        "python3 research/scripts/evaluate_holdout.py",
        "python3 research/scripts/experiment_shortcut.py",
        "./scripts/rust-up.sh",
        "./scripts/rust-smoke.sh",
    ])

    # ── 5. Results ──────────────────────────────────────────────────
    doc.add_heading("5. Kết quả", level=1)
    doc.add_heading("5.1. Kết quả trong miền và random split", level=2)
    add_table(doc,
              ["Model", "Split", "n test", "Accuracy", "Macro-F1", "Balanced acc"],
              [
                  ["HSV + logistic", "Grouped 80/20", "1.338", "99,93%", "99,93%", "99,95%"],
                  ["HSV + logistic", "Random 80/20", "1.187", "100,00%", "100,00%", "100,00%"],
                  ["HOG + logistic", "Grouped 80/20", "1.338", "66,59%", "66,34%", "78,44%"],
                  ["HOG + logistic", "Random 80/20", "1.187", "94,10%", "94,13%", "94,16%"],
              ],
              widths=[4.2, 4.0, 2.5, 2.7, 2.5, 2.5], font_size=9.5)
    add_caption(doc, "Bảng 7. Accuracy trong miền; grouped là kết quả chính, random chỉ để so sánh leakage.")
    add_figure(doc, "accuracy_bar.png", "Hình 3. So sánh accuracy grouped, random và ngoài miền.", width_cm=15.0)

    doc.add_heading("5.2. HOG theo từng lớp", level=2)
    add_table(doc,
              ["Lớp", "Precision", "Recall", "F1", "Support"],
              [
                  ["Bacterial blight", "0,659", "0,981", "0,788", "264"],
                  ["Blast", "0,741", "0,975", "0,842", "320"],
                  ["Brown spot", "0,488", "0,945", "0,644", "200"],
                  ["Tungro", "0,956", "0,236", "0,379", "554"],
              ],
              widths=[5.0, 3.0, 3.0, 3.0, 3.0], font_size=10)
    add_caption(doc, "Bảng 8. HOG grouped 80/20: Tungro bị bỏ sót nhiều (recall 23,6%).")
    add_figure(doc, "confusion_hog_grouped.png", "Hình 4. Confusion matrix HOG grouped 80/20.", width_cm=11.5)

    doc.add_heading("5.3. Kết quả ngoài miền Việt Nam", level=2)
    add_table(doc,
              ["Model", "n", "Accuracy", "Macro-F1", "Balanced acc", "95% CI (Wilson)"],
              [
                  ["HSV + logistic", "53", "41,51%", "30,15%", "39,36%", "29,3–54,9%"],
                  ["HOG + logistic", "53", "28,30%", "23,07%", "26,79%", "18,0–41,6%"],
              ],
              widths=[4.2, 1.8, 2.8, 2.8, 3.0, 4.0], font_size=9.5)
    add_caption(doc, "Bảng 9. Accuracy ngoài miền trên 53 ảnh lúa Việt Nam (3 lớp bệnh).")
    add_figure(doc, "vn_recall.png", "Hình 5. Recall từng lớp ngoài miền: HSV và HOG.", width_cm=13.5)

    doc.add_heading("5.4. Bốn probe shortcut: mô hình có cần vết bệnh không?", level=2)
    doc.add_paragraph(
        "Mục 4.5 mô tả thiết kế; bảng dưới là kết quả đo trên cùng test 1.338 ảnh grouped. Cùng split, cùng huấn luyện, "
        "chỉ đổi biểu diễn — nên mọi sai khác đều do tín hiệu bị loại khỏi đầu vào."
    )
    add_table(doc,
              ["Probe", "Chiều", "Accuracy", "Macro-F1", "95% CI (Wilson)", "So với full"],
              [
                  ["full (baseline)", "521", "99,93%", "99,93%", "99,6–100,0%", "—"],
                  ["hist_only", "512", "99,93%", "99,93%", "99,6–100,0%", "−0,00 đ" ],
                  ["border15 (chỉ viền, bỏ vết bệnh)", "521", "99,93%", "99,93%", "99,6–100,0%", "−0,00 đ"],
                  ["center50 (chỉ giữa, bỏ khung)", "521", "99,63%", "99,64%", "99,1–99,8%", "−0,30 đ"],
                  ["grid4 (lưới màu 4×4)", "96", "78,92%", "77,11%", "76,7–81,0%", "−21,01 đ"],
                  ["shuffle (xáo trộn pixel)", "521", "99,93% (suy ra)", "—", "khác biệt max |Δhist| = 0,00", "trùng khớp"],
              ],
              widths=[5.4, 1.4, 2.3, 2.0, 3.3, 2.2], font_size=9.5)
    add_caption(doc, "Bảng 10. Kết quả bốn probe shortcut trên split grouped 80/20 (n = 1.338).")
    add_figure(doc, "probe_accuracy.png", "Hình 6. Accuracy grouped của từng probe; đường đứt nét là HOG ngoài miền (28,3%).", width_cm=15.5)
    doc.add_paragraph(
        "Diễn giải: border15 bỏ hết vùng giữa (chứa vết bệnh) mà vẫn 99,93% — bằng chứng trực tiếp nhất rằng biểu diễn "
        "HSV không cần đọc được vết bệnh để đoán lớp. center50 ngược lại, giữ vết bệnh mà bỏ khung vẫn 99,63%: cả hai "
        "phía bức ảnh đều đủ đoán vì chúng cùng mang màu của nhóm chụp. grid4 xấu đến mức không còn nhận ra vết bệnh nhưng "
        "vẫn 78,92% — cao hơn HOG dùng toàn bộ đường biên (66,59%): bố cục màu thô đã thắng hình dạng. Shuffle dùng 238 ảnh, "
        "histogram trước/sau xáo trộn trùng tuyệt đối (khác biệt tối đa 0,00), xác nhận tính bất biến theo định lý ở mục 2.1 — "
        "vì không đọc vị trí nên accuracy của HSV không thể đại diện cho hình dạng vết bệnh."
    )
    add_figure(doc, "attribution.png",
               "Hình 7. Bản đồ đóng góp của từng pixel màu tới lớp dự đoán (phải so với ảnh gốc bên trái). "
               "Sóng góp rải đều toàn khung, kể cả viền và nền — không dồn vào vết bệnh ở giữa lá.",
               width_cm=15.5)

    doc.add_heading("5.5. Ảnh khỏe mạnh, calibration và kiểm định", level=2)
    doc.add_paragraph(
        "a) Ảnh khỏe mạnh ngoài miền: 21 ảnh lá lúa khoẻ (thư mục 04, không có trong train) được đẩy qua mô hình 4 lớp. "
        "Mô hình không có lớp “khỏe”, nên câu hỏi là nó phản hồi ra sao — nếu trả lời “khỏe” ở lớp gần nhất với high "
        "confidence thì chưa đáng lo; nếu chẩn đoán một bệnh bất kỳ với confidence ≈ 100% thì đó là hành vi sai an toàn "
        "một bệnh viện thực sự không chấp nhận được."
    )
    add_table(doc,
              ["Model", "Ảnh bị gán bệnh", "Trung bình confidence", "Thấp nhất", "Phân bố dự đoán"],
              [
                  ["HSV + logistic", "21/21 (100%)", "99,996%", "99,91%", "đốm nâu 7, đạo ôn 6, bạc lá 5, vàng lùn 3"],
                  ["HOG + logistic", "21/21 (100%)", "95,79%", "55,38%", "đạo ôn 10, vàng lùn 5, bạc lá 5, đốm nâu 1"],
              ],
              widths=[3.4, 3.6, 3.6, 2.4, 5.0], font_size=9.5)
    add_caption(doc, "Bảng 11. 21/21 ảnh lá khoẻ bị hai mô hình gán vào một trong bốn lớp bệnh.")
    doc.add_paragraph(
        "b) Calibration (ECE 15 bin, mục 2.5): confidence trung bình so với accuracy thực tế."
    )
    add_table(doc,
              ["Bộ test", "Model", "Accuracy", "Confidence TB", "ECE", "Khoảng cách"],
              [
                  ["Grouped 80/20", "HSV", "99,93%", "99,95%", "0,001", "≈ 0 (nhưng accuracy là shortcut)"],
                  ["Grouped 80/20", "HOG", "66,59%", "99,20%", "0,328", "+32,6 điểm — tự tin sai"],
                  ["Ngoài miền 53 ảnh", "HSV", "41,51%", "99,65%", "0,581", "+58,1 điểm"],
                  ["Ngoài miền 53 ảnh", "HOG", "28,30%", "97,79%", "0,709", "+69,5 điểm"],
              ],
              widths=[3.8, 1.8, 2.4, 2.8, 1.8, 5.0], font_size=9.5)
    add_caption(doc, "Bảng 12. ECE: confidence ≈ 100% nhưng accuracy ngoài miền chỉ 28–42%.")
    doc.add_paragraph(
        "ECE = 0,001 của HSV trong miền không phải tin tốt — nó chỉ nói mô hình tự tin và đúng trên cùng phân phối đó. "
        "Ra ngoài miền, cùng mô hình vẫn tự tin ~100% trong khi đúng 41,51% (ECE 0,581). Đây là lý do app không được phép "
        "hiện “99% chắc chắn” cho người dùng cuối."
    )
    doc.add_paragraph("c) Kiểm định McNemar (mục 2.5) và độ chính xác theo từng nhóm chụp trong test:")
    add_table(doc,
              ["So sánh", "n01 (A đúng, B sai)", "n10 (B đúng, A sai)", "χ² (correction)", "p (exact)"],
              [
                  ["HSV vs HOG, grouped", "446", "0", "444,0", "1,1 × 10⁻¹³⁴"],
                  ["HSV vs HOG, ngoài miền", "17", "10", "1,33", "0,248 (khác biệt không ý nghĩa)"],
              ],
              widths=[4.6, 3.4, 3.4, 2.6, 3.0], font_size=9.5)
    add_caption(doc, "Bảng 13. McNemar: HSV thắng HOG áp đảo trong miền, nhưng ngoài miền không còn ý nghĩa thống kê.")
    add_table(doc,
              ["Nhóm chụp test", "n", "HSV", "HOG"],
              [
                  ["BACTERAILBLIGHT5", "264", "100,0%", "98,1%"],
                  ["BLAST6", "160", "100,0%", "100,0%"],
                  ["BLAST8", "160", "100,0%", "95,0%"],
                  ["BROWNSPOT6", "200", "100,0%", "94,5%"],
                  ["TUNGRO2", "277", "100,0%", "20,6%"],
                  ["TUNGRO4", "277", "99,6%", "26,7%"],
              ],
              widths=[5.5, 2.0, 3.5, 3.5], font_size=9.5)
    add_caption(doc, "Bảng 14. Accuracy theo từng nhóm chụp chưa thấy: HSV đều ~100%, HOG sụp ở nhóm Tungro.")

    doc.add_heading("5.6. Kiểm chứng Rust và Python", level=2)
    doc.add_paragraph(
        "Model JSON được kiểm tra parity với Python trên 200 ảnh: top-1 khớp 200/200 cho cả HSV và HOG. "
        "Trên 53 ảnh Việt Nam, Rust API cho cùng accuracy với Python: HSV 22/53, HOG 15/53. "
        "Sai khác còn lại là do bộ giải mã JPEG của Rust khác OpenCV ở mức pixel, làm confidence HSV lệch nhỏ trên 5/200 ảnh; "
        "top-1 không đổi."
    )

    doc.add_heading("5.7. Diễn giải kết quả", level=2)
    doc.add_paragraph(
        "HSV đạt gần tuyệt đối trên cả grouped split. Điều này không chứng minh mô hình hiểu bệnh: lược đồ màu 8×8×8 gần như "
        "là “dấu vân tay” của màu lá, ánh sáng và nền đất trong từng nhóm chụp. Khi các nhóm chụp khác nhau nhưng cùng lớp, "
        "HSV vẫn có thể dựa vào màu đặc trưng của lớp/nhóm. Vì vậy 99,93% là kết quả đáng ngờ, không phải thành tích."
    )
    doc.add_paragraph(
        "HOG grouped 66,59% thấp hơn nhiều so với random 94,10%. Chênh lệch này là bằng chứng của rò rỉ do augment: random "
        "split đưa các bản gần trùng của cùng ảnh gốc vào cả train/test, làm accuracy bị thổi phồng. HOG cũng cho thấy "
        "Tungro là lớp khó nhất (recall 23,6%), có thể do triệu chứng vàng lùn giống với thay đổi màu do ánh sáng/dinh dưỡng."
    )
    doc.add_paragraph(
        "Ngoài miền, HSV còn 41,51% và HOG còn 28,30% — HOG thấp hơn mức ngẫu nhiên 33,3%. Khoảng cách này cho thấy mô hình "
        "không chuyển được sang ảnh Việt Nam. Đây là điểm mấu chốt của đề tài: accuracy trong miền không đại diện cho năng lực "
        "thực địa. Hơn nữa, mô hình vẫn tự tin ~99,7% trong khi đúng 41,5% (ECE 0,581) — tức độ tin cậy tự báo cáo không "
        "phụ thuộc vào việc mô hình có đúng hay không."
    )
    doc.add_paragraph(
        "Bốn probe shortcut củng cố diễn giải: chỉ viền ảnh (không có vết bệnh) vẫn 99,93%; lưới màu 4×4 96 chiều vẫn 78,92% "
        "và 21/21 ảnh khỏe mạnh bị gán bệnh với confidence ~100%. Đây không còn là suy luận gián tiếp — biểu diễn màu đơn thuần "
        "đã đủ để dựng lại phần lớn kết quả trong miền, nên accuracy HSV không đo được khả năng phát hiện bệnh."
    )

    # ── 6. Discussion ───────────────────────────────────────────────
    doc.add_heading("6. Thảo luận: như vậy đã ok chưa?", level=1)
    doc.add_heading("6.1. Đánh giá theo từng mức", level=2)
    add_table(doc,
              ["Mức", "Hiện tại", "Đánh giá"],
              [
                  ["Demo app", "Rust API + WASM UI + inference chạy; capture/predict/CSV OK", "OK"],
                  ["Baseline trong miền", "HSV 99,93%; HOG 66,59% grouped", "OK để làm baseline, nhưng HSV bị shortcut"],
                  ["Ngoài miền", "HSV 41,51%; HOG 28,30% trên 53 ảnh VN", "Chưa OK"],
                  ["Chứng cứ shortcut", "4 probe đo được (viền 99,93%, lưới màu 78,92%, 21/21 ảnh khỏe bị gán bệnh)", "Đã có bằng chứng trực tiếp"],
                  ["Đề tài 15 hoàn chỉnh", "Chưa có vườn thật, lớp healthy, CNN/Grad-CAM, che nền theo mask", "Chưa đạt"],
                  ["Triển khai thực tế", "Chưa đủ tin cậy", "Không nên"],
              ],
              widths=[4.0, 9.0, 4.0], font_size=9.5)
    add_caption(doc, "Bảng 15. Mức độ hoàn thành so với yêu cầu đề tài 15.")

    doc.add_heading("6.2. Mô hình học bệnh hay học chỗ chụp?", level=2)
    doc.add_paragraph(
        "Bằng chứng hiện có nghiêng về giả thuyết “học chỗ chụp/màu nền”, nhưng chưa đủ để kết luận nhân quả:"
    )
    add_bullets(doc, [
        "HSV gần 100% ngay cả khi chia theo nhóm chụp; lược đồ màu không mô tả hình dạng vết bệnh.",
        "Chỉ viền ngoài 15% khung ảnh (bỏ trung tâm nơi vết bệnh) vẫn đạt 99,93% — chứng cứ trực tiếp.",
        "Lưới màu 4×4 96 chiều, không chi tiết vết bệnh, vẫn đạt 78,92% — cao hơn HOG dùng toàn bộ đường biên (66,59%).",
        "21/21 ảnh lá khỏe mạnh bị gán vào một trong bốn lớp bệnh, confidence 95,8–100% — mô hình không hề biết “khỏe”.",
        "Random split HOG 94,10% giảm còn 66,59% khi grouped — accuracy cao một phần nhờ ảnh gần trùng.",
        "Ngoài miền giảm còn 41,51% (HSV) và 28,30% (HOG) — domain shift rất mạnh; ngoài miền HSV–HOG không khác ý nghĩa thống kê (McNemar p = 0,248).",
        "Pilot trước đó: mean HSV của nhóm chụp phân loại lớp bằng leave-one-group-out đạt 100%; khoảng cách màu trong lớp nhỏ hơn giữa lớp rất nhiều.",
        "Chưa có che nền bằng mask phân đoạn (background-only đúng nghĩa), background randomization và Grad-CAM trên CNN — nên chưa thể kết luận nhân quả tuyệt đối.",
    ])
    doc.add_paragraph(
        "Kết luận trung thực: với dữ liệu hiện tại, mô hình có khả năng cao đang dùng màu sắc/bối cảnh chụp làm tín hiệu tắt. "
        "Để chứng minh mô hình học đặc điểm bệnh, cần thêm thí nghiệm che nền, thay nền, Grad-CAM và dữ liệu nhiều vườn thật."
    )

    doc.add_heading("6.3. Cách trả lời hội đồng", level=2)
    qa = [
        ("Vì sao HSV 99,9% mà ra vườn chỉ 41%?",
         "Vì HSV học màu/nền. Grouped split vẫn giữ màu đặc trưng của nhóm; ảnh Việt Nam đổi ánh sáng, nền, thiết bị nên phân phối màu đổi. Đây là domain shift và shortcut, không phải mô hình hiểu bệnh. Bằng chứng: chỉ cắt lấy viền 15% khung ảnh, bỏ hẳn vết bệnh, vẫn được 99,93%."),
        ("Em có chứng cứ nào trực tiếp cho thấy mô hình học màu chứ không học bệnh không?",
         "Có ba cách đo trực tiếp: (1) bỏ trung tâm ảnh, chỉ giữ viền — vẫn 99,93%; (2) đại diện hóa thành lưới màu 4×4 96 chiều, không còn chi tiết vết bệnh — vẫn 78,92%, thắng HOG 66,59%; (3) xáo trộn vị trí pixel, histogram HSV trùng tuyệt đối nên kết quả giữ nguyên — mô hình không đọc bố cục. Cộng thêm 21/21 ảnh lá khoẻ bị gán bệnh với confidence ~100%."),
        ("Vì sao HOG thấp hơn HSV?",
         "HOG bỏ thông tin màu, chỉ giữ gradient/kết cấu. Trên bộ này, màu là tín hiệu rất mạnh nên HSV thắng; HOG trung thực hơn nhưng vẫn nhầm Tungro vì triệu chứng vàng lùn giống thay đổi màu do ánh sáng."),
        ("Sao confidence 99% mà sai nhiều thế? ECE nói gì?",
         "ECE đo khoảng cách giữa confidence trung bình và accuracy thực tế. Trong miền ECE(HOG) = 0,328; ngoài miền HSV/HOG = 0,581/0,709 — mô hình tự tin ~99% nhưng đúng chỉ 28–42%. Vì vậy app không hiện “chắc chắn %” cho người dùng cuối."),
        ("Đã chứng minh mô hình học bệnh hay chỗ chụp chưa?",
         "Bằng chứng nay đã trực tiếp (probe viền, lưới màu, ảnh khoẻ) và nghiêng mạnh về “học chỗ chụp”. Nhưng đây là tương quan, chưa phải nhân quả tuyệt đối: chưa che nền bằng mask phân đoạn, chưa randomize nền, chưa Grad-CAM. Cần các thí nghiệm đó để đóng hồ sơ."),
        ("21 ảnh khoẻ bị gán bệnh — mô hình có “ảo” không?",
         "Không có lớp khoẻ nên mô hình buộc phải chọn 1 trong 4 bệnh. Nhưng điểm đáng lo là confidence 99,9% thay vì phân bố đều/rời rạc — mô hình không hề biết khái niệm “khỏe”, đó là lý do phải bổ sung lớp này trước khi tin tưởng."),
        ("Sao không dùng LLM trong app làm mô hình chính?",
         "LLM zero-shot không có ground truth, không tái lập, confidence không calibrated. Nó phù hợp làm demo sản phẩm, không phù hợp làm thực nghiệm khoa học."),
        ("Đóng góp chính là gì?",
         "Pipeline đánh giá trung thực (grouped split + external), baseline HSV/HOG, bản Rust nhẹ, bốn probe shortcut đo được, và bằng chứng định lượng rằng accuracy trong miền có thể bị thổi phồng bởi màu/nền."),
    ]
    for q, a in qa:
        p = doc.add_paragraph()
        r = p.add_run("Hỏi: " + q)
        r.bold = True; r.font.size = Pt(11); r.font.name = "Times New Roman"
        p = doc.add_paragraph()
        r = p.add_run("Đáp: " + a)
        r.font.size = Pt(11); r.font.name = "Times New Roman"

    doc.add_heading("6.4. Việc cần làm để đạt yêu cầu đề tài", level=2)
    add_numbered(doc, [
        "Thu ảnh 2–3 vườn thật, mỗi vườn 3 bệnh + khỏe, 50–100 ảnh/lớp; gán mã vườn/cây/lá.",
        "Chia leave-one-orchard-out; báo cáo accuracy từng vườn, không chỉ trung bình.",
        "Bổ sung lớp healthy (Paddy Doctor Normal hoặc ảnh vườn) và train lại 5 lớp.",
        "Làm background-only/foreground-only, background randomization, color normalization.",
        "Huấn luyện CNN MobileNetV3 (linear probe → fine-tune) và Grad-CAM; so với HOG.",
        "Báo cáo calibration (ECE), McNemar, khoảng tin cậy; viết Limitations rõ.",
    ])

    # ── 7. Limitations ──────────────────────────────────────────────
    doc.add_heading("7. Hạn chế", level=1)
    add_bullets(doc, [
        "Không có mã vườn thật trong bộ công khai; group_id chỉ là proxy theo prefix ảnh gốc. Vì vậy chưa thể gọi đúng nghĩa cross-orchard.",
        "Tập ngoài miền Việt Nam chỉ 53 ảnh bệnh, nhãn web có thể nhiễu; khoảng tin cậy rộng, không đủ mạnh để kết luận thống kê.",
        "Model chưa có lớp healthy; 21 ảnh khoẻ dùng ở mục 5.5 chỉ để đo hành vi (mọi dự đoán đều bị xem là “sai” vì mô hình không có lớp này), chưa phải đánh giá lớp healthy thực thụ.",
        "Bốn probe che vùng bằng cắt ảnh thay cho mask phân đoạn; chưa có background-only/foreground-only đúng nghĩa, chưa có background randomization và Grad-CAM trên CNN.",
        "Bộ dữ liệu trong miền đã augment mạnh; random split bị rò rỉ, grouped split chỉ giảm một phần.",
        "Bản Rust dùng logistic; chưa có CNN.",
        "Bộ giải mã JPEG của Rust khác OpenCV ở mức pixel; top-1 giữ nguyên nhưng confidence HSV lệch nhỏ.",
        "App lab là công cụ thu thập/demo, chưa phải sản phẩm chẩn đoán đã kiểm định.",
    ])

    # ── 8. Conclusion ───────────────────────────────────────────────
    doc.add_heading("8. Kết luận", level=1)
    doc.add_paragraph(
        "Đề tài đã xây dựng được một pipeline thị giác máy tính đầy đủ cho bài toán bệnh lá: từ biểu diễn màu/hình dạng, "
        "phân loại, chia nhóm theo nơi chụp, đến đánh giá trong miền và ngoài miền. Kết quả định lượng cho thấy một mô hình "
        "có thể đạt accuracy rất cao trên tập cùng miền nhưng giảm mạnh khi đổi vùng chụp. Với HSV, accuracy gần 100% là "
        "dấu hiệu của shortcut màu/nền; HOG trung thực hơn nhưng vẫn chỉ 66,59% grouped và 28,30% ngoài miền."
    )
    doc.add_paragraph(
        "Trả lời ngắn cho câu hỏi đề tài: bằng chứng hiện tại — nay đã đo trực tiếp thay vì chỉ suy luận — cho thấy mô hình "
        "học đặc điểm nơi chụp nhiều hơn học đặc điểm bệnh. Chỉ viền ảnh không vết bệnh vẫn cho 99,93%; lưới màu thô 4×4 "
        "đạt 78,92% và thắng HOG; 21/21 ảnh lá khoẻ bị chẩn đoán bệnh với confidence ~100%; ngoài miền accuracy rơi còn "
        "28–42% trong khi confidence vẫn ~99%. Để chuyển từ bằng chứng thành kết luận nhân quả, cần che nền bằng mask, "
        "randomize nền, Grad-CAM trên CNN và dữ liệu nhiều vườn thật. Vì vậy kết quả hiện tại là baseline tốt với bằng "
        "chứng shortcut định lượng, chưa phải kết luận cuối cùng và chưa đủ để triển khai thật."
    )
    doc.add_paragraph(
        "Hướng phát triển: mở rộng bộ dữ liệu vườn thật, thêm healthy, huấn luyện CNN nhẹ, áp dụng domain adaptation/background "
        "randomization, hiệu chuẩn confidence và tích hợp vào AgriScan Lab để thu thập dữ liệu liên tục."
    )

    # ── 9. References ───────────────────────────────────────────────
    doc.add_heading("9. Tài liệu tham khảo", level=1)
    refs = [
        "Szeliski, R. (2022). Computer Vision: Algorithms and Applications (2nd ed.). Springer.",
        "Forsyth, D. A., & Ponce, J. (2012). Computer Vision: A Modern Approach (2nd ed.). Pearson.",
        "Dalal, N., & Triggs, B. (2005). Histograms of Oriented Gradients for Human Detection. CVPR.",
        "Lowe, D. G. (2004). Distinctive Image Features from Scale-Invariant Keypoints. IJCV.",
        "Cortes, C., & Vapnik, V. (1995). Support-Vector Networks. Machine Learning.",
        "He, K., Zhang, X., Ren, S., & Sun, J. (2016). Deep Residual Learning for Image Recognition. CVPR.",
        "Howard, A. et al. (2019). Searching for MobileNetV3. ICCV.",
        "Selvaraju, R. R. et al. (2017). Grad-CAM: Visual Explanations from Deep Networks via Gradient-based Localization. ICCV.",
        "Mohanty, S. P., Hughes, D. P., & Salathé, M. (2016). Using Deep Learning for Image-Based Plant Disease Detection. Frontiers in Plant Science.",
        "Ferentinos, K. P. (2018). Deep learning models for plant disease detection and diagnosis. Computers and Electronics in Agriculture.",
        "Singh, D. et al. (2020). PlantDoc: A Dataset for Visual Plant Disease Detection. CoDS-COMAD.",
        "Sethy, P. K. et al. (2020). Deep feature based rice leaf disease identification using support vector machine. Computers and Electronics in Agriculture.",
        "Moupojou, E. et al. (2023). FieldPlant: A Dataset of Field Plant Images for Plant Disease Detection and Classification With Deep Learning. IEEE Access.",
        "Shibuya, S. et al. (2022). Validation of Prerequisites for Correct Performance Evaluation of Image-based Plant Disease Diagnosis using Reliable 221K Images Collected from Actual Fields. AAAI AIAFS Workshop.",
        "Xu, M. et al. (2024). Plant disease recognition datasets in the age of deep learning: challenges and opportunities. Frontiers in Plant Science.",
        "Geirhos, R. et al. (2020). Shortcut learning in deep neural networks. Nature Machine Intelligence.",
        "Xiao, K. et al. (2021). Noise or Signal: The Role of Image Backgrounds in Object Recognition. ICLR.",
        "Ben-David, S. et al. (2010). A Theory of Learning from Different Domains. Machine Learning.",
        "Azegami, T. et al. (2026). HeRDA: Healthy-Reference Domain Adaptation for Plant Disease Diagnosis. arXiv:2612.01158.",
        "Nalwanga, R. et al. (2026). Multi-Crop Leaf Disease Recognition: A Unified Benchmark and Cross-Region Study. arXiv:2610.04456.",
        "Guo, C. et al. (2017). On Calibration of Modern Neural Networks. ICML.",
        "Efron, B., & Tibshirani, R. J. (1993). An Introduction to the Bootstrap. Chapman & Hall.",
        "McNemar, Q. (1947). Note on the sampling error of the difference between correlated proportions or percentages. Psychometrika.",
        "Wilson, E. B. (1927). Probable inference, the law of succession, and statistical inference. JASA.",
    ]
    for i, ref in enumerate(refs, 1):
        p = doc.add_paragraph()
        p.paragraph_format.left_indent = Cm(0.75)
        p.paragraph_format.first_line_indent = Cm(-0.75)
        r = p.add_run(f"[{i}] " + ref)
        r.font.size = Pt(10.5); r.font.name = "Times New Roman"

    # ── Appendix ────────────────────────────────────────────────────
    doc.add_page_break()
    doc.add_heading("Phụ lục A — Lệnh chạy và API", level=1)
    add_code(doc, [
        "# Rust Lab UI",
        "./scripts/rust-up.sh",
        "# http://localhost:8890/lab/",
        "",
        "# Test",
        "./scripts/rust-smoke.sh",
        "",
        "# API chính",
        "GET  /api/lab/health",
        "GET  /api/lab/models",
        "GET  /api/lab/stats",
        "GET  /api/lab/captures",
        "POST /api/lab/captures",
        "POST /api/lab/predict",
        "GET  /api/lab/export.csv",
        "DELETE /api/lab/captures/{id}",
    ])

    doc.add_heading("Phụ lục B — Kết quả JSON", level=1)
    doc.add_paragraph(
        "Kết quả đầy đủ: research/outputs/metrics/holdout_eval.json; model: rust_lab/models/*.json; "
        "parity: research/data/parity/."
    )
    add_code(doc, [
        "hsv grouped : acc=0.9993  macroF1=0.9993  balAcc=0.9995  n=1338",
        "hsv random  : acc=1.0000  macroF1=1.0000  balAcc=1.0000  n=1187",
        "hog grouped : acc=0.6659  macroF1=0.6634  balAcc=0.7844  n=1338",
        "hog random  : acc=0.9410  macroF1=0.9413  balAcc=0.9416  n=1187",
        "hsv VN      : acc=0.4151  macroF1=0.3015  balAcc=0.3936  n=53",
        "hog VN      : acc=0.2830  macroF1=0.2307  balAcc=0.2679  n=53",
    ])

    doc.add_heading("Phụ lục C — Mẫu ảnh", level=1)
    add_figure(doc, "samples_rice.jpg", "Hình C.1. Mẫu ảnh bốn lớp bệnh trong bộ Rice Leaf Disease Images.", width_cm=15.0)
    add_figure(doc, "samples_vn.jpg", "Hình C.2. Mẫu ảnh lúa Việt Nam dùng làm tập ngoài miền.", width_cm=15.0)

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    doc.save(OUT)
    print("wrote", OUT, os.path.getsize(OUT), "bytes")


if __name__ == "__main__":
    main()
