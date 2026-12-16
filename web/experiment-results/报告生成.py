#!/usr/bin/env python3
"""Format the experiment Markdown report as a Word document and HTML preview."""

from __future__ import annotations

import html
import re
from pathlib import Path

from docx import Document
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

try:
    from markdown_it import MarkdownIt
except ImportError:
    MarkdownIt = None


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "实验结果"
SOURCE = OUT / "实验方案与结果.md"
DOCX_OUT = OUT / "20261127统计审评实验报告.docx"
HTML_OUT = OUT / "20261127统计审评实验报告.html"
FLOW_PNG = OUT / "统计审评实验流程图.png"

GREEN = "247458"
INK = "183C35"
MUTED = "61736E"
PALE = "E9F4EE"
PALE_BLUE = "EEF4F9"
GRID = "D4E1DA"


def shade_cell(cell, fill: str) -> None:
    shading = OxmlElement("w:shd")
    shading.set(qn("w:fill"), fill)
    cell._tc.get_or_add_tcPr().append(shading)


def set_cell_margins(cell, top=90, start=100, bottom=90, end=100) -> None:
    tc = cell._tc
    tc_pr = tc.get_or_add_tcPr()
    margins = tc_pr.first_child_found_in("w:tcMar")
    if margins is None:
        margins = OxmlElement("w:tcMar")
        tc_pr.append(margins)
    for side, value in (("top", top), ("start", start), ("bottom", bottom), ("end", end)):
        node = margins.find(qn(f"w:{side}"))
        if node is None:
            node = OxmlElement(f"w:{side}")
            margins.append(node)
        node.set(qn("w:w"), str(value))
        node.set(qn("w:type"), "dxa")


def set_repeat_table_header(row) -> None:
    tr_pr = row._tr.get_or_add_trPr()
    tbl_header = OxmlElement("w:tblHeader")
    tbl_header.set(qn("w:val"), "true")
    tr_pr.append(tbl_header)


def add_page_number(paragraph) -> None:
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = paragraph.add_run("第 ")
    run.font.name = "Microsoft YaHei"
    run.font.size = Pt(8)
    field = OxmlElement("w:fldSimple")
    field.set(qn("w:instr"), "PAGE")
    paragraph._p.append(field)
    paragraph.add_run(" 页")


def add_inline(paragraph, text: str, base_size=10.5) -> None:
    # Preserve bold and inline-code emphasis while keeping Markdown portable.
    pattern = re.compile(r"(\*\*.*?\*\*|`[^`]+`|<br\s*/?>)")
    cursor = 0
    for match in pattern.finditer(text):
        if match.start() > cursor:
            run = paragraph.add_run(text[cursor:match.start()])
            run.font.name = "Microsoft YaHei"
            run.font.size = Pt(base_size)
        token = match.group(0)
        if token.startswith("**"):
            run = paragraph.add_run(token[2:-2])
            run.bold = True
            run.font.color.rgb = RGBColor.from_string(INK)
        elif token.startswith("`"):
            run = paragraph.add_run(token[1:-1])
            run.font.name = "Consolas"
            run.font.size = Pt(max(8, base_size - 1))
            run.font.color.rgb = RGBColor.from_string(GREEN)
        else:
            run = paragraph.add_run("\n")
        if not token.startswith("<br"):
            run.font.size = Pt(base_size if token.startswith("**") else max(8, base_size - 1))
        cursor = match.end()
    if cursor < len(text):
        run = paragraph.add_run(text[cursor:])
        run.font.name = "Microsoft YaHei"
        run.font.size = Pt(base_size)


def parse_table_row(line: str) -> list[str]:
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


def add_markdown_table(document: Document, rows: list[str]) -> None:
    data = [parse_table_row(row) for row in rows]
    if len(data) > 1 and all(re.fullmatch(r":?-{3,}:?", cell.replace(" ", "")) for cell in data[1]):
        data.pop(1)
    if not data:
        return
    columns = max(len(row) for row in data)
    table = document.add_table(rows=len(data), cols=columns)
    table.style = "Table Grid"
    table.autofit = False
    page_width_cm = 17.0
    if columns == 2:
        widths = [page_width_cm * .25, page_width_cm * .75]
    elif columns == 3:
        widths = [page_width_cm * .23, page_width_cm * .49, page_width_cm * .28]
    elif columns == 4:
        widths = [page_width_cm * .08, page_width_cm * .28, page_width_cm * .22, page_width_cm * .42]
    else:
        widths = [page_width_cm / columns] * columns
    for row_idx, values in enumerate(data):
        row = table.rows[row_idx]
        if row_idx == 0:
            set_repeat_table_header(row)
        for col_idx in range(columns):
            cell = row.cells[col_idx]
            cell.width = Cm(widths[col_idx])
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.TOP
            set_cell_margins(cell)
            if row_idx == 0:
                shade_cell(cell, GREEN)
            elif row_idx % 2 == 0:
                shade_cell(cell, "F7FAF8")
            cell.text = ""
            p = cell.paragraphs[0]
            p.paragraph_format.space_after = Pt(1)
            p.paragraph_format.line_spacing = 1.12
            if col_idx < len(values):
                add_inline(p, values[col_idx], 8.3 if columns >= 4 else 9)
            for run in p.runs:
                if row_idx == 0:
                    run.bold = True
                    run.font.color.rgb = RGBColor(255, 255, 255)
                else:
                    run.font.color.rgb = RGBColor.from_string(INK)
    document.add_paragraph().paragraph_format.space_after = Pt(1)


def add_report_body(document: Document, lines: list[str]) -> None:
    i = 0
    in_code = False
    code_lines: list[str] = []
    skipping_mermaid = False
    while i < len(lines):
        raw = lines[i]
        line = raw.strip()
        i += 1
        if line.startswith("```"):
            language = line[3:].strip().lower()
            if not in_code:
                in_code = True
                skipping_mermaid = language == "mermaid"
                code_lines = []
            else:
                if not skipping_mermaid:
                    p = document.add_paragraph()
                    p.paragraph_format.left_indent = Cm(.35)
                    p.paragraph_format.right_indent = Cm(.2)
                    p.paragraph_format.space_before = Pt(4)
                    p.paragraph_format.space_after = Pt(8)
                    for idx, code_line in enumerate(code_lines):
                        if idx:
                            p.add_run().add_break()
                        run = p.add_run(code_line)
                        run.font.name = "Menlo"
                        run.font.size = Pt(8.2)
                        run.font.color.rgb = RGBColor.from_string(INK)
                    p_pr = p._p.get_or_add_pPr()
                    shd = OxmlElement("w:shd")
                    shd.set(qn("w:fill"), "F1F5F3")
                    p_pr.append(shd)
                in_code = False
                skipping_mermaid = False
                code_lines = []
            continue
        if in_code:
            if not skipping_mermaid:
                code_lines.append(raw.rstrip())
            continue
        if not line:
            continue
        if line.startswith("!["):
            match = re.match(r"!\[[^]]*\]\(([^)]+)\)", line)
            if match:
                image_path = (OUT / match.group(1)).resolve()
                if image_path.exists():
                    p = document.add_paragraph()
                    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                    p.paragraph_format.space_before = Pt(5)
                    p.paragraph_format.space_after = Pt(3)
                    p.add_run().add_picture(str(image_path), width=Cm(17.1))
                    caption = document.add_paragraph("图 1  20261127 统计审评实验流程与完成状态")
                    caption.alignment = WD_ALIGN_PARAGRAPH.CENTER
                    caption.paragraph_format.space_after = Pt(10)
                    for run in caption.runs:
                        run.font.name = "Microsoft YaHei"
                        run.font.size = Pt(8.5)
                        run.font.color.rgb = RGBColor.from_string(MUTED)
            continue
        if line.startswith("|"):
            table_lines = [raw]
            while i < len(lines) and lines[i].strip().startswith("|"):
                table_lines.append(lines[i])
                i += 1
            add_markdown_table(document, table_lines)
            continue
        if line.startswith("# "):
            continue
        if line.startswith("## "):
            p = document.add_paragraph(style="Heading 1")
            add_inline(p, line[3:], 15)
            continue
        if line.startswith("### "):
            p = document.add_paragraph(style="Heading 2")
            add_inline(p, line[4:], 12)
            continue
        if re.match(r"^\d+\.\s", line):
            p = document.add_paragraph(style="List Number")
            add_inline(p, re.sub(r"^\d+\.\s", "", line), 10)
            continue
        if line.startswith("- "):
            p = document.add_paragraph(style="List Bullet")
            add_inline(p, line[2:], 10)
            continue
        p = document.add_paragraph()
        p.paragraph_format.keep_together = True
        add_inline(p, line, 10.2)


def create_docx(markdown: str) -> None:
    document = Document()
    section = document.sections[0]
    section.page_width = Cm(21)
    section.page_height = Cm(29.7)
    section.top_margin = Cm(1.65)
    section.bottom_margin = Cm(1.65)
    section.left_margin = Cm(1.85)
    section.right_margin = Cm(1.85)
    section.header_distance = Cm(.75)
    section.footer_distance = Cm(.75)

    normal = document.styles["Normal"]
    normal.font.name = "Microsoft YaHei"
    normal.font.size = Pt(10.2)
    normal.font.color.rgb = RGBColor.from_string(INK)
    normal.paragraph_format.line_spacing = 1.32
    normal.paragraph_format.space_after = Pt(5)
    for name, size in (("Title", 24), ("Heading 1", 15), ("Heading 2", 11.5)):
        style = document.styles[name]
        style.font.name = "Microsoft YaHei"
        style.font.size = Pt(size)
        style.font.bold = True
        style.font.color.rgb = RGBColor.from_string(GREEN)
        style.paragraph_format.space_before = Pt(13 if name != "Title" else 0)
        style.paragraph_format.space_after = Pt(7)
        style.paragraph_format.keep_with_next = True

    # Ensure Chinese font selection is preserved in Word.
    for style_name in ("Normal", "Title", "Heading 1", "Heading 2", "List Bullet", "List Number"):
        style = document.styles[style_name]
        rpr = style.element.get_or_add_rPr()
        rfonts = rpr.find(qn("w:rFonts"))
        if rfonts is None:
            rfonts = OxmlElement("w:rFonts")
            rpr.append(rfonts)
        rfonts.set(qn("w:eastAsia"), "Microsoft YaHei")

    header = section.header.paragraphs[0]
    header.text = "20261127 统计审评 AI PoC 实验报告"
    header.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    for run in header.runs:
        run.font.name = "Microsoft YaHei"
        run.font.size = Pt(8)
        run.font.color.rgb = RGBColor.from_string(MUTED)
    add_page_number(section.footer.paragraphs[0])

    title = "20261127 统计审评实验方案与结果报告"
    title_p = document.add_paragraph(style="Title")
    title_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    title_p.add_run(title)
    subtitle = document.add_paragraph()
    subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER
    subtitle.paragraph_format.space_after = Pt(12)
    run = subtitle.add_run("SDTM→ADaM 衍生审查 · 单项研究静态验证")
    run.font.name = "Microsoft YaHei"
    run.font.size = Pt(11)
    run.font.color.rgb = RGBColor.from_string(MUTED)
    info = document.add_paragraph()
    info.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = info.add_run("报告日期：2026 年 12 月 8 日    |    范围：元数据与源码静态审阅")
    run.font.size = Pt(8.5)
    run.font.color.rgb = RGBColor.from_string(MUTED)
    divider = document.add_paragraph()
    divider.paragraph_format.space_after = Pt(10)
    ppr = divider._p.get_or_add_pPr()
    borders = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), "12")
    bottom.set(qn("w:space"), "1")
    bottom.set(qn("w:color"), GREEN)
    borders.append(bottom)
    ppr.append(borders)

    lines = markdown.splitlines()
    add_report_body(document, lines[1:])
    document.core_properties.title = title
    document.core_properties.subject = "SDTM 到 ADaM 衍生审查实验"
    document.core_properties.author = "统计审评 PoC"
    document.save(DOCX_OUT)


def create_html(markdown: str) -> None:
    if MarkdownIt:
        parser = MarkdownIt("commonmark", {"html": False}).enable("table")
        body = parser.render(markdown)
    else:
        body = "<pre>" + html.escape(markdown) + "</pre>"
    body = re.sub(
        r"<pre><code class=\"language-mermaid\">.*?</code></pre>",
        '<figure><img alt="统计审评实验流程图" src="统计审评实验流程图.png"><figcaption>图 1  20261127 统计审评实验流程与完成状态</figcaption></figure>',
        body,
        flags=re.S,
    )
    body = body.replace(
        'src="统计审评实验流程图.png"',
        'src="统计审评实验流程图.png"',
    )
    css = """
    body{margin:0;background:#f2f6f3;color:#183c35;font-family:'Microsoft YaHei','PingFang SC',sans-serif;line-height:1.75}
    main{max-width:1020px;margin:30px auto;background:#fff;padding:48px 58px;box-shadow:0 8px 28px #183c3512}
    h1,h2,h3{color:#247458;line-height:1.4}h1{font-size:30px}h2{font-size:21px;margin-top:34px;border-top:1px solid #d4e1da;padding-top:14px}h3{font-size:16px}
    p,li{font-size:14px}table{width:100%;border-collapse:collapse;font-size:12px;margin:18px 0}th,td{border:1px solid #d4e1da;padding:8px;vertical-align:top}th{background:#247458;color:white;text-align:left}tr:nth-child(even){background:#f7faf8}
    img{max-width:100%;height:auto;display:block;margin:20px auto}code,pre{background:#f1f5f3;overflow-wrap:anywhere}pre{padding:12px;white-space:pre-wrap}
    @media print{body{background:white}main{margin:0;box-shadow:none;padding:0}}
    """
    HTML_OUT.write_text(
        "<!doctype html><html lang='zh-CN'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'><title>20261127统计审评实验报告</title><style>" + css + "</style></head><body><main>" + body + "</main></body></html>",
        encoding="utf-8",
    )


def main() -> None:
    markdown = SOURCE.read_text(encoding="utf-8")
    if not FLOW_PNG.exists():
        raise FileNotFoundError(f"先生成流程图：{FLOW_PNG}")
    create_docx(markdown)
    create_html(markdown)
    print("Created", DOCX_OUT)
    print("Created", HTML_OUT)


if __name__ == "__main__":
    main()
