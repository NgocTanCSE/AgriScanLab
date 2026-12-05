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


def add_formula(doc, text, note=None):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_pr = p._p.get_or_add_pPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), "F4F8F2")
    p_pr.append(shd)
    run = p.add_run(text)
    run.font.name = "Cambria Math"
    run.font.size = Pt(12)
    run.italic = True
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
        "Báo cáo trình bày đầy đủ công thức của các bước: chuyển đổi HSV, lược đồ màu, các độ đo so sánh lược đồ, HOG, "
        "logistic/softmax, SVM, chia nhóm và leave-one-orchard-out, các metric đánh giá, khoảng tin cậy Wilson, "
        "định lý domain shift và Grad-CAM. Đây là bản thảo kỹ thuật để trả lời các câu hỏi về công thức và thực nghiệm; "
        "các thí nghiệm background-only/Grad-CAM và dữ liệu vườn thật được nêu là bước tiếp theo."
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
        "Ảnh số là ma trận điểm ảnh. Với ảnh màu RGB, mỗi điểm ảnh có ba kênh. HSV tách thông tin màu (hue), độ bão hoà "
        "(saturation) và độ sáng (value), giúp giảm ảnh hưởng của cường độ sáng so với RGB."
    )
    add_formula(doc, "V = max(R, G, B),   Δ = max(R, G, B) − min(R, G, B)",
                "V là độ sáng; Δ là khoảng biến thiên màu.")
    add_formula(doc, "S = Δ / V   (V > 0),   S = 0   (V = 0)")
    add_formula(doc, "H = 60° · ((G − B)/Δ mod 6)   nếu max = R")
    add_formula(doc, "H = 60° · ((B − R)/Δ + 2)   nếu max = G")
    add_formula(doc, "H = 60° · ((R − G)/Δ + 4)   nếu max = B")
    doc.add_paragraph(
        "OpenCV biểu diễn H trong [0,180), S và V trong [0,255]. Vì H là góc, đỏ nằm ở cả hai đầu thang; khi làm histogram "
        "cần gộp bin đầu/cuối hoặc dịch thang. Pixel xám (S thấp) không có hue ổn định và thường dồn vào bin 0 nếu không mask."
    )
    add_formula(doc, "H_b = (1/N) · Σ_i 1[h_i ∈ b],   Σ_b H_b = 1",
                "Lược đồ màu đã chuẩn hoá: đếm tỉ lệ pixel rơi vào bin b; bỏ vị trí không gian.")
    doc.add_paragraph(
        "Hệ quả: histogram bất biến với dịch chuyển, xoay và thay đổi kích thước, nhưng cũng mất thông tin vị trí. Nếu nền "
        "chiếm phần lớn ảnh, histogram mô tả nền nhiều hơn mô tả vết bệnh. Đây là lý do HSV dễ trở thành shortcut."
    )

    doc.add_heading("2.2. So sánh hai lược đồ", level=2)
    doc.add_paragraph("Ba độ đo được dùng trong Chương 3:")
    add_formula(doc, "Intersection:   S(H, K) = Σ_b min(H_b, K_b)",
                "Càng lớn càng giống; bằng 1 khi hai lược đồ trùng nhau.")
    add_formula(doc, "Chi-square:   χ²(H, K) = Σ_b (H_b − K_b)² / (H_b + K_b)",
                "Càng nhỏ càng giống; nhạy với bin khác biệt mạnh.")
    add_formula(doc, "Bhattacharyya:   d_B(H, K) = sqrt(1 − Σ_b sqrt(H_b · K_b))",
                "Càng nhỏ càng giống; là khoảng cách, không phải điểm số.")
    doc.add_paragraph(
        "Cả ba độ đo chỉ so từng bin, không nhìn vị trí. Vì vậy chúng phù hợp để mô tả màu tổng thể nhưng không đủ để "
        "phân biệt hai ảnh có cùng bảng màu nhưng bố cục bệnh khác nhau."
    )

    doc.add_heading("2.3. Đặc trưng cục bộ HOG", level=2)
    doc.add_paragraph(
        "HOG (Histogram of Oriented Gradients) mô tả phân bố hướng gradient trong các ô. Với ảnh xám I, gradient theo hai trục:"
    )
    add_formula(doc, "g_x = I(x+1, y) − I(x−1, y),   g_y = I(x, y+1) − I(x, y−1)")
    add_formula(doc, "m = sqrt(g_x² + g_y²),   θ = atan2(g_y, g_x) mod π",
                "Dùng gradient không dấu trong [0, π).")
    add_formula(doc, "h_c[b] = Σ_{p ∈ cell c} m_p · 1[θ_p ∈ bin b]",
                "Mỗi ô 8×8 điểm ảnh có histogram 9 hướng, cộng có trọng số theo độ lớn gradient.")
    add_formula(doc, "v_block = v / sqrt(||v||² + ε),   clip(v, 0, 0.2),   chuẩn hoá lại",
                "Chuẩn hoá block 2×2 ô để giảm ảnh hưởng tương phản cục bộ.")
    doc.add_paragraph(
        "Cấu hình trong báo cáo: ảnh 128×128, ô 8×8, block 2×2, stride 1 ô, 9 hướng. Số chiều: 15×15 block × 4 ô × 9 bin "
        "= 8.100. HOG bền hơn với thay đổi sáng cục bộ và mô tả hình dạng/kết cấu vết bệnh, nhưng vẫn có thể học kết cấu nền."
    )

    doc.add_heading("2.4. Phân loại: logistic regression và SVM", level=2)
    doc.add_paragraph(
        "Với K lớp, logistic regression tính logit rồi softmax:"
    )
    add_formula(doc, "z = W x + b,   p_k = exp(z_k) / Σ_j exp(z_j)")
    add_formula(doc, "L = − Σ_k y_k log p_k",
                "Cross-entropy; y là one-hot. Dự đoán là argmax_k p_k.")
    doc.add_paragraph(
        "Trong cài đặt Rust, mỗi lớp có một vector trọng số (one-vs-rest), huấn luyện bằng SGD với loss log-loss, "
        "alpha = 10⁻⁴, max_iter = 2000. Ưu điểm: inference rất nhẹ (một phép nhân ma trận), dễ port sang Rust, không cần "
        "ONNX runtime."
    )
    doc.add_paragraph("SVM nhị phân giải bài toán:")
    add_formula(doc, "min_{w,b}  ½ ||w||² + C Σ_i max(0, 1 − y_i(wᵀx_i + b))",
                "Hinge loss; C đánh đổi margin và lỗi huấn luyện.")
    add_formula(doc, "max_α  Σ_i α_i − ½ Σ_{i,j} α_i α_j y_i y_j K(x_i, x_j)")
    add_formula(doc, "s.t.  0 ≤ α_i ≤ C,   Σ_i α_i y_i = 0")
    add_formula(doc, "RBF:  K(x, z) = exp(−γ ||x − z||²)",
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
    add_formula(doc, "D = {(x_i, y_i, g_i)},   Train_g = {i : g_i ≠ g},   Test_g = {i : g_i = g}")
    add_formula(doc, "Acc_g = (1/|Test_g|) Σ_{i∈Test_g} 1[ŷ(x_i) = y_i]")
    add_formula(doc, "Acc_LOGO = Σ_g |Test_g| · Acc_g / N",
                "Leave-one-orchard-out: mỗi vườn lần lượt làm test; báo cáo trung bình có trọng số.")
    doc.add_paragraph("Các metric phân loại:")
    add_formula(doc, "P_k = TP_k / (TP_k + FP_k),   R_k = TP_k / (TP_k + FN_k)")
    add_formula(doc, "F1_k = 2 P_k R_k / (P_k + R_k),   Macro-F1 = (1/K) Σ_k F1_k")
    add_formula(doc, "Balanced acc = (1/K) Σ_k R_k",
                "Trung bình recall các lớp; phù hợp khi lớp mất cân bằng.")
    doc.add_paragraph(
        "Confusion matrix C[i,j] đếm số mẫu lớp i bị dự đoán thành lớp j. Với test nhỏ, báo cáo thêm khoảng tin cậy Wilson:"
    )
    add_formula(doc, "CI_Wilson = (p + z²/2n ± z sqrt(p(1−p)/n + z²/4n²)) / (1 + z²/n)",
                "z = 1.96 cho 95%; p = accuracy; n = số mẫu test.")
    doc.add_paragraph("So sánh hai mô hình trên cùng test set bằng McNemar:")
    add_formula(doc, "χ² = (b − c)² / (b + c)",
                "b: model 1 đúng/model 2 sai; c: ngược lại. Dùng continuity correction khi mẫu nhỏ.")
    doc.add_paragraph("Calibration: ECE đo mức lệch giữa confidence và accuracy:")
    add_formula(doc, "ECE = Σ_m (|B_m|/N) · |acc(B_m) − conf(B_m)|",
                "Chia confidence thành M bin; confidence cao nhưng accuracy thấp → ECE lớn.")

    doc.add_heading("2.6. Domain shift và shortcut learning", level=2)
    doc.add_paragraph(
        "Domain shift xảy ra khi phân phối P(x,y) ở nguồn và đích khác nhau. Một chặn lý thuyết quen thuộc:"
    )
    add_formula(doc, "ε_T(h) ≤ ε_S(h) + ½ d_H(D_S, D_T) + λ",
                "ε: lỗi; d_H: khoảng cách phân phối giữa hai miền; λ: lỗi của bộ phân loại lý tưởng trên cả hai miền.")
    doc.add_paragraph(
        "Shortcut learning là khi mô hình dùng đặc trưng tương quan với nhãn trong train nhưng không nhân quả, ví dụ màu nền, "
        "ánh sáng, vị trí chụp. Để kiểm tra, ta so sánh:"
    )
    add_formula(doc, "A_B = (1/|D_B|) Σ 1[f(x^B) = y],   A_F = (1/|D_F|) Σ 1[f(x^F) = y]",
                "x^B: chỉ nền; x^F: chỉ lá. Nếu A_B ≫ 1/K, nền có tín hiệu dự đoán.")
    doc.add_paragraph(
        "Grad-CAM cho biết vùng ảnh đóng góp vào quyết định. Với feature map A^k và lớp c:"
    )
    add_formula(doc, "α_k^c = (1/Z) Σ_{i,j} ∂y^c / ∂A_{i,j}^k,   L^c = ReLU(Σ_k α_k^c A^k)")
    add_formula(doc, "r_in = Σ_{p∈M_leaf} L^c_p / Σ_p L^c_p",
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
        "02 đạo ôn, 03 bạc lá, 04 lá khỏe. Báo cáo chỉ dùng 53 ảnh bệnh (01/02/03) vì model chưa có lớp khỏe. Tập này nhỏ, "
        "nhãn web có thể nhiễu, chỉ dùng như case study ngoài miền, không dùng để kết luận thống kê mạnh."
    )
    add_table(doc,
              ["Thư mục", "Nhãn dùng", "Số ảnh"],
              [
                  ["01", "Brown spot", "13"],
                  ["02", "Blast", "20"],
                  ["03", "Bacterial blight", "20"],
                  ["04", "Healthy (loại khỏi test)", "21"],
                  ["Tổng dùng test", "—", "53"],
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

    doc.add_heading("4.5. Đánh giá shortcut (thiết kế)", level=2)
    doc.add_paragraph(
        "Để trả lời “học bệnh hay học chỗ chụp”, ngoài grouped split cần các thí nghiệm sau. Trong bản này, một phần đã có "
        "kết quả pilot; phần background-only/Grad-CAM chính thức là bước tiếp theo."
    )
    add_bullets(doc, [
        "Background-only: che lá, chỉ giữ nền; huấn luyện và đánh giá. Nếu accuracy ≫ 1/K, nền có tín hiệu dự đoán.",
        "Foreground-only: che nền, chỉ giữ lá; so với full image.",
        "Color normalization: gray-world/CLAHE trước khi huấn luyện; nếu gap giảm, ánh sáng/màu là shortcut.",
        "Background randomization: ghép lá lên nền ngẫu nhiên; nếu OOD tăng, mô hình bớt phụ thuộc nền.",
        "Grad-CAM: đo tỉ lệ năng lượng trong mask lá (r_in); nếu thấp, mô hình nhìn ra nền.",
        "Group-level color classifier: phân loại lớp từ mean HSV của nhóm chụp; nếu cao, màu nhóm chụp đã đủ đoán lớp.",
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
    add_caption(doc, "Bảng 6. Accuracy trong miền; grouped là kết quả chính, random chỉ để so sánh leakage.")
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
    add_caption(doc, "Bảng 7. HOG grouped 80/20: Tungro bị bỏ sót nhiều (recall 23,6%).")
    add_figure(doc, "confusion_hog_grouped.png", "Hình 4. Confusion matrix HOG grouped 80/20.", width_cm=11.5)

    doc.add_heading("5.3. Kết quả ngoài miền Việt Nam", level=2)
    add_table(doc,
              ["Model", "n", "Accuracy", "Macro-F1", "Balanced acc", "95% CI (Wilson)"],
              [
                  ["HSV + logistic", "53", "41,51%", "30,15%", "39,36%", "29,3–54,9%"],
                  ["HOG + logistic", "53", "28,30%", "23,07%", "26,79%", "18,0–41,6%"],
              ],
              widths=[4.2, 1.8, 2.8, 2.8, 3.0, 4.0], font_size=9.5)
    add_caption(doc, "Bảng 8. Accuracy ngoài miền trên 53 ảnh lúa Việt Nam (3 lớp bệnh).")
    add_figure(doc, "vn_recall.png", "Hình 5. Recall từng lớp ngoài miền: HSV và HOG.", width_cm=13.5)

    doc.add_heading("5.4. Kiểm chứng Rust và Python", level=2)
    doc.add_paragraph(
        "Model JSON được kiểm tra parity với Python trên 200 ảnh: top-1 khớp 200/200 cho cả HSV và HOG. "
        "Trên 53 ảnh Việt Nam, Rust API cho cùng accuracy với Python: HSV 22/53, HOG 15/53. "
        "Sai khác còn lại là do bộ giải mã JPEG của Rust khác OpenCV ở mức pixel, làm confidence HSV lệch nhỏ trên 5/200 ảnh; "
        "top-1 không đổi."
    )

    doc.add_heading("5.5. Diễn giải kết quả", level=2)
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
        "thực địa."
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
                  ["Đề tài 15 hoàn chỉnh", "Chưa có vườn thật, healthy, CNN, background-only/Grad-CAM", "Chưa đạt"],
                  ["Triển khai thực tế", "Chưa đủ tin cậy", "Không nên"],
              ],
              widths=[4.0, 9.0, 4.0], font_size=9.5)
    add_caption(doc, "Bảng 9. Mức độ hoàn thành so với yêu cầu đề tài 15.")

    doc.add_heading("6.2. Mô hình học bệnh hay học chỗ chụp?", level=2)
    doc.add_paragraph(
        "Bằng chứng hiện có nghiêng về giả thuyết “học chỗ chụp/màu nền”, nhưng chưa đủ để kết luận nhân quả:"
    )
    add_bullets(doc, [
        "HSV gần 100% ngay cả khi chia theo nhóm chụp; lược đồ màu không mô tả hình dạng vết bệnh.",
        "Random split HOG 94,10% giảm còn 66,59% khi grouped — accuracy cao một phần nhờ ảnh gần trùng.",
        "Ngoài miền giảm còn 41,51% (HSV) và 28,30% (HOG) — domain shift rất mạnh.",
        "Pilot trước đó: mean HSV của nhóm chụp phân loại lớp bằng leave-one-group-out đạt 100%; khoảng cách màu trong lớp nhỏ hơn giữa lớp rất nhiều.",
        "Chưa có background-only/foreground-only chính thức và Grad-CAM trên CNN, nên chưa thể tách tuyệt đối “bệnh” khỏi “nền”.",
    ])
    doc.add_paragraph(
        "Kết luận trung thực: với dữ liệu hiện tại, mô hình có khả năng cao đang dùng màu sắc/bối cảnh chụp làm tín hiệu tắt. "
        "Để chứng minh mô hình học đặc điểm bệnh, cần thêm thí nghiệm che nền, thay nền, Grad-CAM và dữ liệu nhiều vườn thật."
    )

    doc.add_heading("6.3. Cách trả lời hội đồng", level=2)
    qa = [
        ("Vì sao HSV 99,9% mà ra vườn chỉ 41%?",
         "Vì HSV học màu/nền. Grouped split vẫn giữ màu đặc trưng của nhóm; ảnh Việt Nam đổi ánh sáng, nền, thiết bị nên phân phối màu đổi. Đây là domain shift và shortcut, không phải mô hình hiểu bệnh."),
        ("Vì sao HOG thấp hơn HSV?",
         "HOG bỏ thông tin màu, chỉ giữ gradient/kết cấu. Trên bộ này, màu là tín hiệu rất mạnh nên HSV thắng; HOG trung thực hơn nhưng vẫn nhầm Tungro vì triệu chứng vàng lùn giống thay đổi màu do ánh sáng."),
        ("Đã chứng minh mô hình học bệnh hay chỗ chụp chưa?",
         "Đã có bằng chứng gián tiếp: grouped giảm, ngoài miền giảm, HSV gần như học màu. Chưa đủ kết luận nhân quả; cần background-only, background randomization và Grad-CAM."),
        ("Sao không dùng LLM trong app làm mô hình chính?",
         "LLM zero-shot không có ground truth, không tái lập, confidence không calibrated. Nó phù hợp làm demo sản phẩm, không phù hợp làm thực nghiệm khoa học."),
        ("Đóng góp chính là gì?",
         "Pipeline đánh giá trung thực (grouped split + external), baseline HSV/HOG, bản Rust nhẹ, và bằng chứng định lượng rằng accuracy trong miền có thể bị thổi phồng bởi màu/nền."),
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
        "Model chưa có lớp healthy; ảnh khỏe bị loại khỏi test ngoài miền.",
        "Bộ dữ liệu trong miền đã augment mạnh; random split bị rò rỉ, grouped split chỉ giảm một phần.",
        "Bản Rust dùng logistic; chưa có CNN, chưa có Grad-CAM/background-only chính thức.",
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
        "Trả lời ngắn cho câu hỏi đề tài: bằng chứng hiện tại cho thấy mô hình có xu hướng học đặc điểm nơi chụp nhiều hơn "
        "học đặc điểm bệnh. Để khẳng định, cần dữ liệu nhiều vườn thật, lớp healthy, thí nghiệm che/thay nền và Grad-CAM. "
        "Vì vậy kết quả hiện tại là baseline tốt và là bằng chứng sơ bộ, chưa phải kết luận cuối cùng."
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
