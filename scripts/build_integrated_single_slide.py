"""Create a single editable PPT slide and a matching SVG preview."""
from pathlib import Path
from html import escape
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE, MSO_CONNECTOR
from pptx.enum.text import MSO_AUTO_SIZE
from pptx.enum.dml import MSO_LINE_DASH_STYLE
from pptx.oxml.xmlchemy import OxmlElement

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / 'docs'
OUT = DOCS / '统计审评Agent业务与方法改进一体化流程图'
W, H, PX = 26.0, 15.5, 100
GREEN, INK, MUTED, LIGHT = '176451', '183D38', '60776E', 'EFF6F2'
AMBER, CREAM, BORDER = 'A66D1D', 'FFF5E2', 'B7D2C6'
BLUE, BLUEBG = '3A657C', 'EDF4F8'
FONT = 'PingFang SC'
prs = Presentation()
prs.slide_width, prs.slide_height = Inches(W), Inches(H)
prs.core_properties.title = '统计审评 Agent 业务与模块方法持续改进一体化流程图'
s = prs.slides.add_slide(prs.slide_layouts[6])
svg = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W*PX:.0f}" height="{H*PX:.0f}" viewBox="0 0 {W*PX:.0f} {H*PX:.0f}">',
       '<defs><marker id="g" markerWidth="12" markerHeight="12" refX="10" refY="6" orient="auto"><path d="M2 2 L10 6 L2 10" fill="none" stroke="#176451" stroke-width="1.7"/></marker><marker id="a" markerWidth="12" markerHeight="12" refX="10" refY="6" orient="auto"><path d="M2 2 L10 6 L2 10" fill="none" stroke="#A66D1D" stroke-width="1.7"/></marker><marker id="b" markerWidth="12" markerHeight="12" refX="10" refY="6" orient="auto"><path d="M2 2 L10 6 L2 10" fill="none" stroke="#3A657C" stroke-width="1.7"/></marker></defs>',
       f'<rect x="0" y="0" width="{W*PX:.0f}" height="{H*PX:.0f}" fill="#FFFFFF"/>']

def rect(x,y,w,h,fill,stroke=BORDER):
    o=s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    o.adjustments[0]=.1
    o.fill.solid(); o.fill.fore_color.rgb=RGBColor.from_string(fill)
    o.line.color.rgb=RGBColor.from_string(stroke); o.line.width=Pt(1.1)
    svg.append(f'<rect x="{x*PX}" y="{y*PX}" width="{w*PX}" height="{h*PX}" rx="12" fill="#{fill}" stroke="#{stroke}" stroke-width="1.5"/>')

def text(x,y,w,h,value,size=18,color=INK,bold=False):
    shape=s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf=shape.text_frame; tf.clear(); tf.word_wrap=False; tf.auto_size=MSO_AUTO_SIZE.NONE
    tf.margin_left=tf.margin_right=tf.margin_top=tf.margin_bottom=0
    for i,line in enumerate(value.split('\n')):
        p=tf.paragraphs[0] if i==0 else tf.add_paragraph()
        p.text=line; p.space_before=Pt(0);p.space_after=Pt(0);p.line_spacing=Pt(size*1.2)
        for run in p.runs:
            run.font.name=FONT;run.font.size=Pt(size);run.font.bold=bold
            run.font.color.rgb=RGBColor.from_string(color)
            el=OxmlElement('a:ea');el.set('typeface',FONT);run._r.get_or_add_rPr().append(el)
        svg.append(f'<text x="{x*PX}" y="{y*PX+(i*size*1.2+size)*PX/72}" font-family="PingFang SC,Microsoft YaHei,sans-serif" font-size="{size*PX/72}" fill="#{color}" font-weight="{700 if bold else 400}">{escape(line)}</text>')
    return shape

def line(points,color=GREEN,dashed=False,arrow=True,width=1.5):
    for i,((x1,y1),(x2,y2)) in enumerate(zip(points,points[1:])):
        sh=s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
        sh.line.color.rgb=RGBColor.from_string(color);sh.line.width=Pt(width)
        if dashed:sh.line.dash_style=MSO_LINE_DASH_STYLE.DASH
        if arrow and i==len(points)-2:
            el=OxmlElement('a:tailEnd');el.set('type','triangle');el.set('w','sm');el.set('len','sm')
            sh._element.spPr.find('{http://schemas.openxmlformats.org/drawingml/2006/main}ln').append(el)
    pts=' '.join(f'{x*PX},{y*PX}' for x,y in points)
    marker={'176451':'g','A66D1D':'a','3A657C':'b'}[color]
    dash=' stroke-dasharray="9 7"' if dashed else ''
    end=f' marker-end="url(#{marker})"' if arrow else ''
    svg.append(f'<polyline points="{pts}" fill="none" stroke="#{color}" stroke-width="{width*PX/72}"{dash}{end}/>')

def box(x,y,w,title,body,h=1.05,kind='normal'):
    fill,stroke,title_color = (CREAM,'D5B577',AMBER) if kind=='human' else (BLUEBG,'B4CBD8',BLUE) if kind=='blue' else (LIGHT,BORDER,GREEN)
    rect(x,y,w,h,fill,stroke)
    text(x+.22,y+.10,w-.44,.31,title,18.3,title_color,True)
    text(x+.22,y+.52,w-.44,.40,body,15.4,INK)

text(.9,.28,24,.48,'统计审评 Agent：业务审评与模块方法持续改进一体化流程',27,INK,True)
text(.92,.92,24,.32,'左侧完成单项研究审评；右侧在原分析模块中维护可复用方法。研究规则和最终结论均由人员确认。',16,MUTED)
text(1.05,1.50,10,.35,'A  单项研究：材料 → 复核 → 归档',19,GREEN,True)
text(13.1,1.50,11,.35,'B  原模块维护：案例 → 验证 → 版本发布',19,BLUE,True)

x1,x2,w1,w2=1.1,13.2,10.0,8.65
ys=[2.05,3.47,4.89,6.31,7.73,9.15,10.57]
left=[
 ('1  登记并解析研究资料','Protocol、SAP、define.xml、申请人 SAS、TFL 与版本'),
 ('2  Agent 识别任务并使用模块内方法','按基线 / AE / LB / 疗效 / KM 选方法；可选模型协助规则与程序审阅'),
 ('3  Agent 调用工具并整理审阅候选','定位规则证据；建议字段映射；扫描 SAS 风险与依赖'),
 ('4  审阅员逐项确认规则与映射','人群、治疗组、访视、分母、缺失等；缺项或歧义阻断'),
 ('5  生成并执行 SAS 复核程序','仅用已确认口径；独立审查代码；在受控 SAS 环境执行'),
 ('6  检查 Log、比对结果并独立复核','核对方法、分母、人数、去重、数值和版本；定位差异'),
 ('7  归档研究证据与人工决定','保存规则、映射、程序、Log、结果、差异与处置')]
right=[
 ('B1  经授权收集反馈与差异案例','按医院规则去标识化；保留可复现证据'),
 ('B2  统计专家分类并分析根因','区分通用方法、研究特例、材料或工具问题'),
 ('B3  判断是否为可复用且可验证的方法','通用方法才进入模块变更；研究口径不跨研究套用'),
 ('B4  修改原模块清单、模板或工具约束','形成变更草案，写明范围、负责人及依赖'),
 ('B5  固定基准与边界案例回归测试','验证误报、漏报及既有任务是否退化'),
 ('B6  统计负责人 / QA / 系统负责人审批','审核验证证据、影响范围、发布和回滚'),
 ('B7  发布模块方法版本','后续同类任务显式选用；既往结论不变')]
for i,(title,body) in enumerate(left):box(x1,ys[i],w1,title,body,kind='human' if i in (3,5) else 'normal')
for i,(title,body) in enumerate(right):box(x2,ys[i],w2,title,body,kind='human' if i in (2,5) else 'blue')
for i in range(6):
    line([(x1+w1/2,ys[i]+1.05),(x1+w1/2,ys[i+1]-.04)])
    line([(x2+w2/2,ys[i]+1.05),(x2+w2/2,ys[i+1]-.04)],BLUE)
text(6.34,7.38,3.4,.22,'确认后',10.8,GREEN)
text(6.34,10.22,3.8,.22,'符合标准并签核',10.8,GREEN)

# Branches from the business review, using two distinct paths at the left edge.
line([(x1,ys[3]+.35),(.61,ys[3]+.35),(.61,ys[2]+.52),(x1-.04,ys[2]+.52)],AMBER)
text(.7,5.94,1.1,.25,'补证据',11,AMBER,True)
line([(x1,ys[5]+.73),(.27,ys[5]+.73),(.27,ys[3]+.76),(x1-.04,ys[3]+.76)],AMBER)
text(.36,8.03,1.0,.25,'差异返工',11,AMBER,True)

# Archived evidence is input to the governed improvement process.
line([(x1+w1,ys[6]+.53),(11.58,ys[6]+.53),(11.58,ys[0]+.53),(x2-.04,ys[0]+.53)],BLUE,dashed=True)
text(11.65,2.32,1.3,.24,'授权案例',11,BLUE,True)
# Approved method is used only by a later task, not silently applied to this one.
line([(x2,ys[6]+.52),(12.38,ys[6]+.52),(12.38,ys[1]+.52),(x1+w1+.04,ys[1]+.52)],BLUE,dashed=True)
text(11.64,3.71,1.4,.25,'后续任务',11,BLUE,True)

# Explicit failure and exception paths; these are outcomes, not another platform.
rect(22.25,4.89,3.05,1.05,CREAM,'D5B577')
text(22.42,5.02,2.7,.32,'否：研究特例',16,AMBER,True)
text(22.42,5.43,2.7,.30,'留研究档案，不改通用方法',12.1,INK)
line([(x2+w2,ys[2]+.53),(22.25,ys[2]+.53)],AMBER,dashed=True)
text(21.92,5.12,.3,.24,'否',11,AMBER,True)
text(17.75,5.94,3,.24,'是：形成变更草案',11,BLUE,True)

rect(22.25,8.54,3.05,1.18,CREAM,'D5B577')
text(22.42,8.66,2.7,.32,'未通过：暂不发布',15.6,AMBER,True)
text(22.42,9.07,2.7,.50,'保留现有版本；修订\n或记录拒绝原因',12.1,INK)
line([(x2+w2,ys[4]+.53),(22.04,ys[4]+.53),(22.04,8.84),(22.25,8.84)],AMBER,dashed=True)
line([(x2+w2,ys[5]+.53),(22.10,ys[5]+.53),(22.10,9.42),(22.25,9.42)],AMBER,dashed=True)
line([(25.30,9.13),(25.56,9.13),(25.56,6.83),(x2+w2+.05,6.83)],AMBER,dashed=True)
text(22.31,6.55,3.05,.26,'修订并重新验证',11.4,AMBER,True)

rect(1.1,12.05,24.2,1.45,'F7FAF8','D5E4DC')
text(1.35,12.22,23.5,.30,'贯穿全程：保存任务编号、材料及方法版本、已确认规则、映射、未决项、SAS 作业号、结果和人工处置；恢复时核对输入变化。',15.3,INK)
text(1.35,12.65,23.5,.36,'图例：绿色实线 = 本次审评   蓝色实线 = 模块维护步骤   蓝色虚线 = 授权案例 / 后续复用   橙色箭头 = 阻断、返工或不通过',14.4,MUTED)
text(1.1,13.70,24.2,.48,'现有原型：已配置 V4-Flash，Agent API 对合成 SAP 成功返回；V4-Pro 历史请求超时。浏览器逐步操作仍需 UAT。',13.4,MUTED)
text(1.1,14.35,24.2,.55,'范围待签署：原始 DOCX 将 SDTM→ADaM 与敏感性程序列为目标，Excel 对首期起点和敏感性范围另有规定。启动前需书面确认分阶段边界。',13.2,AMBER,True)
s.notes_slide.notes_text_frame.text = ('右侧 B 是原分析模块内的方法维护，不是新建 Skill 平台。研究归档后，只有获授权且可复用的案例才进入维护；研究特例留在研究档案。回归或审批不通过时不发布，修订后再验证。方法发布只供后续任务显式使用。蓝色和橙色箭头的含义见图例。')
svg.append('</svg>')
prs.save(str(OUT)+'.pptx')
Path(str(OUT)+'.svg').write_text('\n'.join(svg),encoding='utf-8')
print('Created', OUT.with_suffix('.pptx'))
