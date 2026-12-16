"""Export the V3.2 flow-aligned proposal without changing the PoC runtime.

First run build_review_presentation.py to create the shared SVG and editable PPT.
Run this script, then render_review_documents.cjs, then this script again to
embed the latest PNG in Word. HTML embeds the shared SVG and works offline.
"""
from __future__ import annotations

import base64
import html
import re
import shutil
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.section import WD_SECTION, WD_ORIENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor
from markdown_it import MarkdownIt

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
SOURCE = DOCS / "solution.md"
MAIN = "统计审评PoC流程总览"
PARSER = MarkdownIt("commonmark").enable("table")
GREEN, AMBER, INK = "#176451", "#a06c22", "#173d35"


def svg_start(title, subtitle):
    return [f'''<svg xmlns="http://www.w3.org/2000/svg" width="1600" height="1320" viewBox="0 0 1600 1320" role="img" aria-label="{html.escape(title)}">
<defs>
  <marker id="arrow" markerWidth="10" markerHeight="10" refX="8" refY="5" orient="auto"><path d="M0,1 L8,5 L0,9" fill="none" stroke="#638379" stroke-width="1.6"/></marker>
  <marker id="amber" markerWidth="10" markerHeight="10" refX="8" refY="5" orient="auto"><path d="M0,1 L8,5 L0,9" fill="none" stroke="#b48b42" stroke-width="1.6"/></marker>
</defs>
<rect width="1600" height="1320" fill="#fff"/>
<g font-family="PingFang SC, Microsoft YaHei, Arial, sans-serif" fill="{INK}">
<text x="65" y="72" font-size="43" font-weight="700">{html.escape(title)}</text>
<text x="65" y="119" font-size="25" fill="#5c726b">{html.escape(subtitle)}</text>
<line x1="65" y1="147" x2="1535" y2="147" stroke="#d6e4de" stroke-width="2"/>
''']


def text_lines(parts, x, y, lines, size=28, color=INK, step=41, weight="400"):
    for index, line in enumerate(lines):
        parts.append(f'<text x="{x}" y="{y + index * step}" font-size="{size}" font-weight="{weight}" fill="{color}">{html.escape(line)}</text>')


def box(parts, x, y, w, h, title, lines, decision=False, size=28):
    fill, stroke = ("#fff5e1", "#d4b478") if decision else ("#f0f7f4", "#a8c8bb")
    parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="15" fill="{fill}" stroke="{stroke}" stroke-width="2"/>')
    text_lines(parts, x+28, y+43, [title], 32, AMBER if decision else GREEN, weight="600")
    text_lines(parts, x+28, y+85, lines, size=size, step=39)


def arrow(parts, path, amber=False, dashed=False):
    dash = 'stroke-dasharray="9 8"' if dashed else ''
    parts.append(f'<path d="{path}" fill="none" stroke="{"#b48b42" if amber else "#638379"}" stroke-width="3" marker-end="url(#{"amber" if amber else "arrow"})" {dash}/>')


def panel(parts, x, y, w, h, title, lines):
    parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="16" fill="#f8faf9" stroke="#d4e0da" stroke-width="2"/>')
    text_lines(parts, x+25, y+46, [title], 30, GREEN, weight="600")
    text_lines(parts, x+25, y+99, lines, 26, step=42)


def create_diagrams():
    # Generated with editable PowerPoint using a single drawing source.
    if not (DOCS / f"{MAIN}.svg").exists():
        raise RuntimeError("Run scripts/build_review_presentation.py first")


CSS = """
:root{--green:#176451;--ink:#233c36;--muted:#657a72;--line:#d7e5de}
*{box-sizing:border-box}body{margin:0;background:#edf2ef;color:var(--ink);font-family:'PingFang SC','Microsoft YaHei',Arial,sans-serif;font-size:15px;line-height:1.85}
.toolbar{position:sticky;top:0;padding:12px 24px;background:#173d35;color:white;z-index:5;display:flex;justify-content:space-between;align-items:center}.toolbar button{background:white;color:#173d35;border:0;border-radius:5px;padding:8px 18px;cursor:pointer}
main{max-width:1000px;margin:28px auto;padding:64px 70px;background:white;box-shadow:0 8px 35px #163e3310}
h1{font-size:36px;line-height:1.5;margin:12px 0 24px;color:var(--green)}h2{font-size:24px;line-height:1.5;margin:38px 0 16px;padding-top:12px;border-top:2px solid var(--line);color:var(--green)}h3{font-size:18px;color:var(--green);margin:24px 0 12px}p{margin:10px 0 14px}li{padding-left:2px;margin:5px 0}ul,ol{padding-left:25px}
table{width:100%;border-collapse:collapse;font-size:13px;line-height:1.7;margin:20px 0;table-layout:fixed}th,td{border:1px solid var(--line);padding:10px 12px;vertical-align:top;overflow-wrap:anywhere}th{background:#eaf3ee;color:#176451;font-weight:650;text-align:left}tbody tr:nth-child(even){background:#fafcfb}
.two-columns th:first-child{width:22%}.three-columns th:first-child{width:23%}.three-columns th:not(:first-child){width:38.5%}
pre{white-space:pre-wrap;overflow-wrap:anywhere;padding:12px;background:#f1f5f3;border-radius:6px}code{font-family:Menlo,Consolas,monospace;background:#f1f5f3;padding:1px 4px;font-size:.9em;overflow-wrap:anywhere}strong{color:#204c3d}figure{margin:20px 0}figure img{display:block;width:100%;height:auto}figcaption{font-size:12px;color:var(--muted);line-height:1.6;margin-top:10px}.meta{color:var(--muted);font-size:14px}.badge{color:var(--green);letter-spacing:2px;font-size:13px}.scope{border-left:4px solid #bb8d39;background:#fff8e9;padding:14px 20px;margin:25px 0}.toc{display:flex;flex-wrap:wrap;gap:7px 15px;padding:15px 0 23px;border-bottom:1px solid var(--line)}.toc a{font-size:13px;color:var(--green);text-decoration:none}.diagram-chapter{margin-top:25px}
@media print{.two-columns{font-size:8.4pt!important;line-height:1.35!important}.two-columns td,.two-columns th{padding:3.5pt 6pt!important}}
@page{size:A4;margin:16mm 17mm 18mm}
@media print{body{background:white;font-size:10pt;line-height:1.6;-webkit-print-color-adjust:exact;print-color-adjust:exact}.toolbar,.toc{display:none}main{margin:0;padding:0;max-width:none;box-shadow:none}h1{font-size:26pt}h2{font-size:16pt;margin:17pt 0 9pt;break-after:avoid}h3{font-size:12pt;break-after:avoid}p{margin:5pt 0 8pt;orphans:3;widows:3}table{font-size:8.7pt;line-height:1.55;margin:12pt 0}th,td{padding:5.5pt 7pt}tr{break-inside:avoid}thead{display:table-header-group}li{margin:3pt 0}figure{margin:9pt 0;break-inside:avoid}figcaption{font-size:8pt}figure img{max-height:148mm;object-fit:contain}.diagram-chapter{break-before:page;margin:0}.diagram-chapter h2{margin-top:0}.diagram-chapter p{font-size:10pt;line-height:1.6}.badge{font-size:9pt}.meta{font-size:9pt}.scope{padding:10pt 13pt}.new-page{break-before:page}}
"""


def make_html(source):
    body = PARSER.render(source)
    def size_table(match):
        table = match.group(0)
        header = table.split('</thead>', 1)[0]
        count = len(re.findall(r'<th>', header))
        return table.replace('<table>', f'<table class="{"two-columns" if count == 2 else "three-columns"}">', 1)
    body = re.sub(r'<table>.*?</table>', size_table, body, flags=re.S)
    titles = ["统计审评 PoC 综合流程（含模块内 Skill 与任务恢复设计）"]
    diagrams = iter(zip([MAIN], titles))

    def replace_diagram(match):
        name, title = next(diagrams)
        encoded = base64.b64encode((DOCS/f"{name}.svg").read_bytes()).decode("ascii")
        return f'<figure><img alt="{title}" src="data:image/svg+xml;base64,{encoded}"><figcaption>{title}。为便于阅读，此图与 PPT 第 4 页使用相同绘图内容；详细分支见 Mermaid 源文件。</figcaption></figure>'

    body = re.sub(r'<pre><code class="language-mermaid">.*?</code></pre>', replace_diagram, body, flags=re.S)
    sections = re.split(r'(?=<h2>)', body)
    navigation = []
    wrapped = [sections[0]]
    for index, section in enumerate(sections[1:], 1):
        title = re.search(r'<h2>(.*?)</h2>', section).group(1)
        navigation.append(f'<a href="#s{index}">{title}</a>')
        class_name = "diagram-chapter" if "<figure>" in section else "chapter"
        wrapped.append(f'<section class="{class_name}" id="s{index}">{section}</section>')
    body = "\n".join(wrapped)
    title_end = body.index("</h1>")+5
    body = body[:title_end] + '<div class="toc">'+"".join(navigation)+"</div>"+body[title_end:]
    result = f'''<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>统计审评 AI PoC 方案 V3.2 流程适配版</title><style>{CSS}</style></head><body><div class="toolbar"><span>统计审评 AI PoC 方案 · V3.2 流程适配版</span><button onclick="window.print()">打印 / 保存 PDF</button></div><main><div class="badge">STATISTICAL REVIEW AI · POC PROPOSAL</div>{body}</main></body></html>'''
    (DOCS / "统计审评PoC方案.html").write_text(result, encoding="utf-8")


def set_font(style, name, size, color=None):
    style.font.name = name
    style.font.size = Pt(size)
    if color:
        style.font.color.rgb = RGBColor.from_string(color)
    fonts = style.element.get_or_add_rPr().find(qn("w:rFonts"))
    if fonts is None:
        fonts = OxmlElement("w:rFonts")
        style.element.get_or_add_rPr().append(fonts)
    fonts.set(qn("w:eastAsia"), "苹方-简")


def inline(paragraph, token):
    bold = italic = False
    for child in token.children or []:
        if child.type == "strong_open":
            bold = True
        elif child.type == "strong_close":
            bold = False
        elif child.type == "em_open":
            italic = True
        elif child.type == "em_close":
            italic = False
        elif child.type in ("text", "code_inline", "softbreak", "hardbreak"):
            run = paragraph.add_run("\n" if "break" in child.type else child.content)
            run.bold, run.italic = bold, italic
            if child.type == "code_inline":
                run.font.name = "Menlo"
                run.font.size = Pt(9)


def cell_shading(cell, fill):
    element = OxmlElement("w:shd")
    element.set(qn("w:fill"), fill)
    cell._tc.get_or_add_tcPr().append(element)


def make_docx(source):
    if not all((DOCS / f"{stem}.png").exists() for stem in (MAIN,)):
        print("SVG and HTML ready. Render overview PNGs, then rerun to export Word.")
        return
    document = Document()
    section = document.sections[0]
    section.page_width, section.page_height = Cm(21), Cm(29.7)
    section.top_margin, section.bottom_margin = Cm(1.8), Cm(1.8)
    section.left_margin, section.right_margin = Cm(1.8), Cm(1.8)
    section.header_distance, section.footer_distance = Cm(.8), Cm(.8)
    styles = document.styles
    set_font(styles["Normal"], "Arial", 10.5, "233C36")
    styles["Normal"].paragraph_format.line_spacing = 1.5
    styles["Normal"].paragraph_format.space_after = Pt(7)
    for style, size in [("Title", 26), ("Heading 1", 17), ("Heading 2", 13)]:
        set_font(styles[style], "Arial", size, "176451")
        styles[style].paragraph_format.space_before = Pt(15)
        styles[style].paragraph_format.space_after = Pt(9)
    set_font(styles["Caption"], "Arial", 8.5, "657A72")
    for style in ("List Bullet", "List Number"):
        set_font(styles[style], "Arial", 10.5, "233C36")
        styles[style].paragraph_format.line_spacing = 1.5
        styles[style].paragraph_format.space_after = Pt(5)
    header = section.header.paragraphs[0]
    header.text = "统计审评 AI PoC 方案  |  完整实施方案"
    header.style = styles["Caption"]
    footer = section.footer.paragraphs[0]
    footer.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    footer.add_run("方案设计 V3.2 流程适配版  ·  ")
    field = OxmlElement("w:fldSimple")
    field.set(qn("w:instr"), "PAGE")
    footer._p.append(field)
    footer.style = styles["Caption"]
    document.core_properties.title = "统计审评 AI PoC 方案 V3.2 流程适配版"
    document.core_properties.subject = "统计审评业务流程、模块内方法复用与验证治理"
    document.core_properties.author = "项目方案"

    tokens = PARSER.parse(source)
    i, figure_number = 0, 0
    list_stack = []
    chart_chapter = False
    while i < len(tokens):
        token = tokens[i]
        if token.type == "heading_open":
            content = tokens[i+1]
            title = content.content
            if token.tag == "h1":
                paragraph = document.add_paragraph(style="Title")
            else:
                is_chart = token.tag == "h2" and title == "3. 方法与流程"
                if is_chart:
                    document.add_page_break()
                chart_chapter = is_chart
                paragraph = document.add_paragraph(style="Heading 1" if token.tag == "h2" else "Heading 2")
            inline(paragraph, content)
            i += 3
            continue
        if token.type == "paragraph_open":
            style = list_stack[-1][0] if list_stack else None
            paragraph = document.add_paragraph(style=style)
            if list_stack and list_stack[-1][1] is not None:
                num_properties = paragraph._p.get_or_add_pPr().get_or_add_numPr()
                num_properties.get_or_add_ilvl().val = 0
                num_properties.get_or_add_numId().val = list_stack[-1][1]
            inline(paragraph, tokens[i+1])
            i += 3
            continue
        if token.type in ("ordered_list_open", "bullet_list_open"):
            if token.type == "ordered_list_open":
                numbering = document.part.numbering_part.element
                style_num = styles["List Number"].element.pPr.numPr.numId.val
                abstract_id = next(n for n in numbering.findall(qn('w:num')) if int(n.get(qn('w:numId'))) == style_num).find(qn('w:abstractNumId')).get(qn('w:val'))
                next_id = max(int(n.get(qn('w:numId'))) for n in numbering.findall(qn('w:num'))) + 1
                number = OxmlElement('w:num')
                number.set(qn('w:numId'), str(next_id))
                abstract = OxmlElement('w:abstractNumId')
                abstract.set(qn('w:val'), abstract_id)
                number.append(abstract)
                override = OxmlElement('w:lvlOverride')
                override.set(qn('w:ilvl'), '0')
                start = OxmlElement('w:startOverride')
                start.set(qn('w:val'), str(token.attrGet('start') or 1))
                override.append(start)
                number.append(override)
                numbering.append(number)
                list_stack.append(("List Number", next_id))
            else:
                list_stack.append(("List Bullet", None))
        elif token.type in ("ordered_list_close", "bullet_list_close"):
            list_stack.pop()
        elif token.type == "fence" and token.info == "workflow-figure":
            section = document.add_section(WD_SECTION.NEW_PAGE)
            section.orientation = WD_ORIENT.LANDSCAPE
            section.page_width, section.page_height = Cm(29.7), Cm(21)
            section.top_margin, section.bottom_margin = Cm(1.5), Cm(1.5)
            section.left_margin, section.right_margin = Cm(1.7), Cm(1.7)
            paragraph = document.add_paragraph()
            paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
            paragraph.paragraph_format.space_after = Pt(1)
            paragraph.add_run().add_picture(str(DOCS / "统计审评Agent业务与方法改进一体化流程图.png"), width=Cm(26.0))
            caption = document.add_paragraph("图 3-1  统计审评 Agent 业务与模块方法持续改进一体化流程图（目标设计）", style="Caption")
            caption.alignment = WD_ALIGN_PARAGRAPH.CENTER
            caption.paragraph_format.space_after = Pt(0)
            section = document.add_section(WD_SECTION.NEW_PAGE)
            section.orientation = WD_ORIENT.PORTRAIT
            section.page_width, section.page_height = Cm(21), Cm(29.7)
            section.top_margin, section.bottom_margin = Cm(1.8), Cm(1.8)
            section.left_margin, section.right_margin = Cm(1.8), Cm(1.8)
            figure_number += 1
        elif token.type == "fence":
            for code_line in token.content.rstrip().splitlines():
                paragraph = document.add_paragraph()
                paragraph.paragraph_format.line_spacing = 1.15
                paragraph.paragraph_format.space_after = Pt(2)
                paragraph.paragraph_format.keep_with_next = False
                run = paragraph.add_run(code_line)
                run.font.name = "Menlo"
                run.font.size = Pt(8)
        elif token.type == "table_open":
            rows, row, head = [], [], False
            j = i + 1
            while tokens[j].type != "table_close":
                cell_token = tokens[j]
                if cell_token.type == "tr_open":
                    row = []
                elif cell_token.type == "inline":
                    row.append(cell_token)
                elif cell_token.type == "tr_close":
                    rows.append(row)
                j += 1
            table = document.add_table(rows=0, cols=len(rows[0]))
            table.style = "Table Grid"
            table.autofit = False
            widths = {
                2: [4.3, 13.1],
                3: [3.8, 6.6, 7.0],
                4: [2.7, 4.2, 5.2, 5.3],
            }.get(len(rows[0]), [17.4 / len(rows[0])] * len(rows[0]))
            for col, width in zip(table.columns, widths):
                col.width = Cm(width)
            for ri, row in enumerate(rows):
                cells = table.add_row().cells
                properties = table.rows[-1]._tr.get_or_add_trPr()
                keep = OxmlElement("w:cantSplit")
                properties.append(keep)
                if ri == 0:
                    repeat = OxmlElement("w:tblHeader")
                    properties.append(repeat)
                for ci, (cell, content) in enumerate(zip(cells, row)):
                    cell.width = Cm(widths[ci])
                    paragraph = cell.paragraphs[0]
                    paragraph.paragraph_format.line_spacing = 1.35
                    paragraph.paragraph_format.space_after = Pt(4)
                    paragraph.paragraph_format.space_before = Pt(4)
                    inline(paragraph, content)
                    for run in paragraph.runs:
                        run.font.size = Pt(9)
                        if ri == 0:
                            run.bold = True
                            run.font.color.rgb = RGBColor.from_string("176451")
                    if ri == 0 or ri % 2 == 0:
                        cell_shading(cell, "EAF3EE" if ri == 0 else "FAFCFB")
            document.add_paragraph().paragraph_format.space_after = Pt(0)
            i = j
        i += 1
    document.save(DOCS / "统计审评PoC方案_一体化流程适配版.docx")
    print("V3.2 flow-aligned Word proposal exported with the existing PPT-matched diagram.")


if __name__ == "__main__":
    make_docx((DOCS / "统计审评PoC方案_一体化流程适配版.md").read_text(encoding="utf-8"))
