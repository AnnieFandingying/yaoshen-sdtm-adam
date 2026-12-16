"""Build editable PowerPoint and matching SVG figures from the same drawing data.

No model calls, no clinical inputs. Run with the project .venv Python.
"""
from pathlib import Path
import html
import json
import re
import unicodedata

from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE, MSO_CONNECTOR
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR, MSO_AUTO_SIZE
from pptx.enum.dml import MSO_LINE_DASH_STYLE
from pptx.oxml.xmlchemy import OxmlElement

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / 'docs'
OUT = DOCS / 'ppt预览'
OUT.mkdir(exist_ok=True)
W, H, SCALE = 13.333333, 7.5, 120
C = dict(ink='183D38', green='176451', muted='61766F', line='CBDDD5',
         light='EFF6F2', amber='A77822', cream='FFF4DE', blue='EAF1F8',
         slate='456481', white='FFFFFF', red='9F4842', rose='FBEDEA')
FONT = 'PingFang SC'
prs = Presentation()
prs.slide_width, prs.slide_height = Inches(W), Inches(H)
prs.core_properties.title = '统计审评 AI PoC 完整方案与流程图 V3.2'
prs.core_properties.subject = '医院业务 Agent、模块内 Skill、任务恢复与受治理持续改进'
prs.core_properties.author = '项目方案'
records = []
layout_warnings = []


def color(name):
    return C.get(name, name)


def char_width(c):
    return 1 if unicodedata.east_asian_width(c) in ('W', 'F') else .56


def wrap(value, width, size):
    capacity = width * 72 / size * .96
    result = []
    for line in value.split('\n'):
        chunk, used = '', 0
        for ch in line:
            n = char_width(ch)
            if used + n > capacity and chunk:
                result.append(chunk.rstrip()); chunk, used = '', 0
            chunk += ch; used += n
        result.append(chunk.rstrip())
    return result


class Canvas:
    def __init__(self, title, subtitle='', section='方案设计', notes=''):
        self.slide = prs.slides.add_slide(prs.slide_layouts[6])
        self.items = []
        self.index = len(prs.slides)
        self.title = title
        self.rect(0, 0, W, H, 'white', 'white')
        self.rect(.45, .44, .06, .45, 'green', 'green')
        self.text(.68, .42, 12.0, .55, title, 27, 'ink', bold=True)
        self.text(.68, 1.05, 12.0, .45, subtitle, 13.2, 'muted')
        self.line([(.55, 7.05), (12.8, 7.05)], arrow=False, stroke='line', width=.8)
        self.text(.55, 7.16, 11.1, .2, f'统计审评 AI PoC · V3.2  |  {section}  |  目标设计；现状见第 20 页', 9.2, 'muted')
        self.text(12.12, 7.13, .65, .25, f'{self.index:02d}', 11, 'green', align='right')
        self.slide.notes_slide.notes_text_frame.text = notes or f'对应完整方案 docs/solution.md。{subtitle}'
        records.append(self)

    def rect(self, x, y, w, h, fill='light', stroke='line', rounded=False):
        sh = self.slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE if rounded else MSO_SHAPE.RECTANGLE,
                                          Inches(x), Inches(y), Inches(w), Inches(h))
        if rounded:
            sh.adjustments[0] = .12
        sh.fill.solid(); sh.fill.fore_color.rgb = RGBColor.from_string(color(fill))
        sh.line.color.rgb = RGBColor.from_string(color(stroke)); sh.line.width = Pt(.8)
        self.items.append(dict(kind='rect', x=x,y=y,w=w,h=h,fill=color(fill),stroke=color(stroke),r=rounded))
        return sh

    def text(self, x,y,w,h,value,size=17,fill='ink',bold=False,align='left'):
        lines = wrap(value,w,size)
        needed = len(lines)*size*1.22/72
        if needed > h + .055:
            layout_warnings.append(f'slide {self.index} text height {needed:.2f}>{h:.2f}: {value[:28]}')
        sh = self.slide.shapes.add_textbox(Inches(x),Inches(y),Inches(w),Inches(h))
        tf=sh.text_frame
        tf.clear(); tf.margin_left=tf.margin_right=tf.margin_top=tf.margin_bottom=0
        tf.word_wrap=False; tf.auto_size=MSO_AUTO_SIZE.NONE; tf.vertical_anchor=MSO_ANCHOR.TOP
        for i,line in enumerate(lines):
            p = tf.paragraphs[0] if i==0 else tf.add_paragraph()
            p.text=line; p.space_before=Pt(0);p.space_after=Pt(0);p.line_spacing=Pt(size*1.22)
            p.alignment={'left':PP_ALIGN.LEFT,'center':PP_ALIGN.CENTER,'right':PP_ALIGN.RIGHT}[align]
            for run in p.runs:
                run.font.name=FONT;run.font.size=Pt(size);run.font.bold=bold
                run.font.color.rgb=RGBColor.from_string(color(fill))
                props=run._r.get_or_add_rPr()
                ea=OxmlElement('a:ea');ea.set('typeface',FONT);props.append(ea)
        self.items.append(dict(kind='text',x=x,y=y,w=w,h=h,lines=lines,size=size,fill=color(fill),bold=bold,align=align))
        return sh

    def line(self, pts, arrow=True, stroke='green', dashed=False, width=1.5):
        for i, ((x1,y1),(x2,y2)) in enumerate(zip(pts,pts[1:])):
            sh=self.slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT,Inches(x1),Inches(y1),Inches(x2),Inches(y2))
            sh.line.color.rgb=RGBColor.from_string(color(stroke));sh.line.width=Pt(width)
            if dashed: sh.line.dash_style=MSO_LINE_DASH_STYLE.DASH
            if arrow and i==len(pts)-2:
                end=OxmlElement('a:tailEnd');end.set('type','triangle');end.set('w','sm');end.set('len','sm')
                sh._element.spPr.find('{http://schemas.openxmlformats.org/drawingml/2006/main}ln').append(end)
        self.items.append(dict(kind='line',pts=pts,arrow=arrow,stroke=color(stroke),dashed=dashed,width=width))

    def card(self,x,y,w,h,title,body='',kind='normal',size=16):
        fill,ink=('cream','amber') if kind=='human' else ('blue','slate') if kind=='tech' else ('light','green')
        self.rect(x,y,w,h,fill,'line',rounded=True)
        self.text(x+.18,y+.14,w-.36,.43,title,18,ink,bold=True)
        if body:self.text(x+.18,y+.72,w-.36,h-.85,body,size,'ink')

    def band(self,y,value,kind='green',size=17):
        self.rect(.55,y,12.25,.64,'cream' if kind=='amber' else 'light','line',rounded=True)
        self.text(.75,y+.15,11.85,.39,value,size,kind,bold=True)

    def table(self,headers,rows,widths,y=1.75,rowh=.76,size=15):
        x=.55
        for val,w in zip(headers,widths):
            self.rect(x,y,w,.53,'green','white')
            self.text(x+.12,y+.13,w-.24,.35,val,15,'white',True)
            x+=w
        for ri,row in enumerate(rows):
            x=.55
            for val,w in zip(row,widths):
                self.rect(x,y+.53+ri*rowh,w,rowh,'light' if ri%2==0 else 'white','line')
                self.text(x+.12,y+.65+ri*rowh,w-.24,rowh-.16,val,size,'ink',bold=False)
                x+=w

    def svg(self):
        v=[f'<svg xmlns="http://www.w3.org/2000/svg" width="1600" height="900" viewBox="0 0 1600 900" role="img" aria-label="{html.escape(self.title)}">']
        v.append('<defs><marker id="a" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M0 0L10 5L0 10z" fill="context-stroke"/></marker></defs>')
        for d in self.items:
            if d['kind']=='rect':
                v.append(f'<rect x="{d["x"]*SCALE}" y="{d["y"]*SCALE}" width="{d["w"]*SCALE}" height="{d["h"]*SCALE}" rx="{12 if d["r"] else 0}" fill="#{d["fill"]}" stroke="#{d["stroke"]}"/>')
            elif d['kind']=='text':
                anchor={'left':'start','center':'middle','right':'end'}[d['align']]
                x=d['x']+(0 if d['align']=='left' else d['w']/2 if d['align']=='center' else d['w'])
                for i,line in enumerate(d['lines']):
                    yy=d['y']*SCALE+(i*1.22+.93)*d['size']*SCALE/72
                    v.append(f'<text x="{x*SCALE}" y="{yy}" font-family="PingFang SC,Microsoft YaHei,Arial,sans-serif" font-size="{d["size"]*SCALE/72}" font-weight="{700 if d["bold"] else 400}" text-anchor="{anchor}" fill="#{d["fill"]}">{html.escape(line)}</text>')
            else:
                points=' '.join(f'{x*SCALE},{y*SCALE}' for x,y in d['pts'])
                v.append(f'<polyline points="{points}" fill="none" stroke="#{d["stroke"]}" stroke-width="{d["width"]*SCALE/72}" '+('stroke-dasharray="7 5" ' if d['dashed'] else '')+('marker-end="url(#a)" ' if d['arrow'] else '')+'/>')
        return '\n'.join(v+['</svg>'])


def build():
    s=Canvas('统计审评 AI PoC 完整方案','一项代表性研究；范围按原始需求与 Excel 的书面确认结果冻结','总览')
    s.text(.7,1.85,11.9,1.25,'把规则、数据定义、程序和结果\n对应起来，留下可复核的证据',33,'green',True)
    s.card(.7,3.55,3.85,2.18,'业务 Agent','编排工具、汇总候选\n遇到缺项与歧义则阻断',size=17)
    s.card(4.75,3.55,3.85,2.18,'模块内 Skill','复用已验证的检查方法\n规则参数来自本研究',size=17)
    s.card(8.8,3.55,3.85,2.18,'人工 + SAS 验证','专家确认口径与结论\n受控计算和独立复核',kind='human',size=17)
    s.text(.75,6.12,11.8,.6,'完整正文与验收矩阵配套｜流程图可编辑｜V3.2 · 2026-12-07',17,'muted')

    s=Canvas('01  要解决什么问题','目标不是自动作出审评结论，而是帮助审阅员更快找到依据、发现并解释差异。','问题与目标')
    s.table(['材料','回答的问题','需要关联的对象'],[
        ['Protocol / 研究方案','研究怎样设计？','终点、治疗安排、随访背景'],
        ['SAP / 统计分析计划','应当按什么口径分析？','人群、基线、访视、分母、缺失'],
        ['ADaM 定义 / define.xml','分析数据与字段是什么意思？','数据集、变量、编码与衍生说明'],
        ['申请人 SAS','实际上怎样计算？','筛选、去重、模型与宏依赖'],
        ['TFL / 表、图、列表','最终报告了什么？','表号、行列、统计量与脚注'],
    ],[3.45,4.0,4.8],rowh=.73)
    s.band(6.2,'每个复核任务绑定：规则依据 → 字段映射 → 程序步骤 → 结果单元格',size=16.5)

    s=Canvas('02  范围冲突与分阶段路线','原始 DOCX 与 Excel 对首期 SDTM 起点、敏感性分析和真实数据执行范围有冲突，须书面确认。','范围与依据')
    s.card(.55,1.82,4.0,3.93,'阶段 A · Excel 首期建议','ADaM 起点\n基线、AE、LB、VS / ECG\n简单连续 / 二分类疗效、一个 KM\nSAS 审查与 ADaM→TFL 溯源\n批准环境执行及结果比对',size=15.7)
    s.card(4.68,1.82,4.0,3.93,'阶段 B：原始 DOCX 目标','SDTM→ADaM 衍生复核\ndefine.xml 来源关系交互图\n基于完整主要程序的敏感性程序\n申请人程序过程与 SAP 逐项比对\n按批准范围验证并保留证据',kind='tech',size=15.7)
    s.card(8.81,1.82,3.97,3.93,'启动前由负责人确认','DOCX 将 SDTM 衍生与敏感性列为目标\nExcel 首期部分条款暂不纳入\n\n确认数据权限、宏版本、SAS 接入\n及第一阶段交付和工时',kind='human',size=15.5)
    s.band(6.1,'未签范围确认单前不把两份材料合并成一个默认口径；复杂模型与在线自学习不在当前 PoC。',size=15.5)

    s=Canvas('03  主流程：Skill 在原分析模块内使用','绿色：工具与业务步骤　金色：人工控制点　虚线：补充证据、返工或批准后的方法复用','主流程图',
             '对应正文 3.1–3.2。主图压缩相邻步骤。方法维护仅属于原模块的验证闭环；SAS 在受控环境执行。当前原型尚未实现全部目标能力。')
    xs=[.55,3.68,6.81,9.94]; ww=2.84
    top=[('1  登记与解析','文件版本 / 权限\n原文定位与证据索引','normal'),('2  Agent 工具编排','规则 / 映射 / SAS 风险\n使用模块内 Skill 版本','normal'),('3  人工确认口径','缺项、冲突与歧义阻断\n确认规则和映射快照','human'),('4  生成与程序审查','模板受约束生成 SAS\n独立审查后冻结版本','normal')]
    for x,(t,b,k) in zip(xs,top):s.card(x,1.85,ww,1.42,t,b,k,14.4)
    for i in range(3):s.line([(xs[i]+ww,2.56),(xs[i+1],2.56)])
    s.line([(7.95,1.85),(7.95,1.54),(5.1,1.54),(5.1,1.85)],stroke='amber',dashed=True)
    s.text(5.55,1.3,2.9,.25,'补证据 / 修订映射',11,'amber')
    bot=[('8  归档研究证据','规则、代码、结果与决定\n保留原版本和检查点','normal'),('7  独立统计复核','方法和数值符合标准\n人工签核或定位差异','human'),('6  Log 与结果核对','查主键、分母、容差\n生成差异与证据报告','normal'),('5  受控 SAS 执行','固定输入、宏和环境\n作业号、Log、汇总结果','tech')]
    for x,(t,b,k) in zip(xs,bot):s.card(x,4.0,ww,1.42,t,b,k,14.4)
    s.line([(11.36,3.27),(11.36,4.0)])
    for i in range(3,0,-1):s.line([(xs[i],4.71),(xs[i-1]+ww,4.71)])
    s.line([(5.1,4.0),(5.1,3.62),(8.23,3.62),(8.23,3.27)],stroke='amber',dashed=True)
    s.text(5.28,3.35,4.0,.25,'有差异：定位原因，重新确认及验证',11,'amber')
    s.line([(1.98,5.42),(1.98,5.92)])
    s.rect(.55,5.92,12.23,.78,'light','line',rounded=True)
    s.text(.74,6.04,11.9,.5,'原模块维护：授权案例 → 专家筛选通用方法 → 补清单 / 模板 / 案例 → 回归与审批 → 发布新版本',14.5,'green',True)
    s.line([(.55,6.3),(.29,6.3),(.29,1.57),(3.92,1.57),(3.92,1.85)],dashed=True,stroke='muted')
    s.slide.notes_slide.notes_text_frame.text += '\n研究特例仅归档；新方法版本只供后续任务显式使用，不追溯改变旧任务。'

    s=Canvas('04  Agent 做哪些事：受约束的工具调用与分支判断','任务由审阅员选择；Agent 提供候选和证据，不自行决定统计口径。','Agent 工具链')
    s.card(.55,1.8,2.65,1.35,'任务与方法版本','选择已支持的分析任务\n载入本模块检查契约',size=14.5)
    s.card(3.7,1.8,2.65,1.35,'规则证据','检索 SAP / Protocol\n保留原文、位置和缺项',size=14.5)
    s.card(6.85,1.8,2.65,1.35,'变量映射','解析 define.xml\n核对类型、编码与歧义',size=14.5)
    s.card(10,1.8,2.78,1.35,'程序风险与依赖','硬赋值 / 去重 / 分母\n宏未知部分明确标注',size=14.5)
    for a,b in [(3.2,3.7),(6.35,6.85),(9.5,10)]:s.line([(a,2.48),(b,2.48)])
    s.line([(11.39,3.15),(11.39,3.67),(6.66,3.67),(6.66,4.05)])
    s.card(4.45,4.05,4.42,1.55,'检查就绪状态与人工移交','证据齐备、映射明确、任务受支持\n形成候选包、阻断清单和工具轨迹',kind='human',size=15)
    s.card(.55,4.05,3.3,1.55,'缺项 / 不支持','等待补资料、人工解释\n保存状态，不填默认规则',kind='human',size=15)
    s.card(9.45,4.05,3.33,1.55,'逐项确认后','调用受约束生成器\n再由人审程序、在 SAS 执行',size=15)
    s.line([(4.45,4.85),(3.85,4.85)],stroke='amber');s.line([(8.87,4.85),(9.45,4.85)])
    s.band(6.13,'可选模型任务：规则候选提取、SAS 程序解释、规则与程序对照。仅发送所选材料，结果需做引文核验和人工复核。',size=14.7)

    s=Canvas('05  用版本化证据串起五类材料','确认快照 snapshot_id 绑定规则、映射、方法、模板、数据和代码版本。','证据模型')
    s.table(['记录','必须保留','如何使用'],[
        ['Document / 材料','研究、版本、哈希、页段位置','找到原始依据，检测输入变化'],
        ['ReviewRule / 规则','表述、引文、状态、确认者','只让已确认规则进入生成'],
        ['Mapping / 映射','数据集、字段、编码、语义','阻断多候选或不支持的转换'],
        ['Run / 执行','快照、代码、环境、作业号','复现结果，避免重复提交'],
        ['Finding / 差异','TFL 键、根因、证据、处置','解释差异，跟踪关闭与签核'],
    ],[3.05,4.55,4.65],rowh=.73,size=15.2)
    s.band(6.2,'示例：安全集规则 → ADSL 人群 / ADAE 事件 → SAS 分母计算 → TFL 某组某行',size=15.5)

    s=Canvas('06  基线与 AE：方法可复用，研究口径逐次确认','Skill 作为检查清单、工具约束、模板引用与回归案例，随分析模块维护。','分析模块')
    s.card(.55,1.85,5.98,3.93,'基线模块','输入：ADSL / 确认的 ADaM、SAP、表壳\n检查：人群、组别、基线、唯一性、缺失\n工具：字段核查、模板生成、结果对照\n人工：窗口、重复处理、分类顺序与精度\n输出：SAS、汇总表、Log 与差异\n方法资产：一人一行 / 基线一致性案例',size=16)
    s.card(6.8,1.85,5.98,3.93,'AE 模块','输入：人群来源 + ADAE、编码与事件规则\n检查：人数 n / 事件数 e / 独立分母 N\n工具：关联键、层级去重、频数与比例\n人工：安全集、实际组、窗口及严重程度\n输出：SOC/PT 等表、差异与证据\n方法资产：分母、零事件、层级计数案例',size=16)
    s.band(6.12,'重要边界：现有 TEAE 模板仅有有限频数候选，完整发生率与独立分母待建设。',kind='amber',size=15.6)

    s=Canvas('07  LB、VS / ECG：按参数目录逐项验证','沿用原安全性模块；优先适配可用且锁定版本的 SAS 宏。','分析模块')
    s.table(['模块','关键规则与方法资产','输出与人工控制'],[
        ['LB / 实验室','单位、正常范围、基线、最差值\nCTCAE 版本、Shift、可评价分母','描述、Shift、异常、趋势、Listing\n逐参数确认阈值与等级规则'],
        ['VS / 生命体征','参数、单位、基线、访视窗口\nCHG/BASE 一致、重复测量','各指标汇总、变化及异常\n确认每人每时点记录选取'],
        ['ECG / 心电图','QT/QTc 类型、校正法、时点\n绝对值、较基线变化及异常阈值','ECG/QTc 汇总与异常\n规则不明确则阻断'],
    ],[2.0,5.1,5.15],rowh=1.14,size=15.3)
    s.band(6.18,'一个参数通过不代表整模块通过；全部适用参数要有规则、参考结果与验证记录。',size=15.5)

    s=Canvas('08  简单疗效与 KM：只实现预先确认的统计方法','不自动推断 estimand，不用默认缺失策略替代 SAP。','分析模块')
    s.card(.55,1.85,4.0,3.95,'连续型疗效','AVAL / CHG / PCHG\n描述或指定简单比较\n适用时使用 ANCOVA\n\n检查终点、访视、模型样本\n确认协变量、缺失和 CI\n输出估计、CI 与指定检验',size=16)
    s.card(4.68,1.85,4.0,3.95,'二分类疗效','应答率、CI、简单比较\n\n检查应答编码与分母\n确认缺失是否算未应答\n核对风险差方向与 CI 方法\n检查零格、小样本与类别序\n输出比例、效应和差异',size=16)
    s.card(8.81,1.85,3.97,3.95,'单终点 KM','基于已有 ADTTE\nPROC LIFETEST\n\n检查时间单位和事件/删失码\n确认指定概率和风险时点\n输出曲线、中位时间及 CI\n不重新衍生 ADTTE / Cox',size=16)
    s.band(6.13,'CNSR 与 EVENT 不可直接改名互换；不支持的方法应阻断并转人工程序处理。',kind='amber',size=15.6)

    s=Canvas('09  贯穿案例：TEAE 的 8% 为什么会被算成 100%','合成示例：安全集 100 人，8 人发生 12 件 TEAE；并非真实研究数据。','案例解释')
    for x,num,lab in [(.6,'100','安全集分母 N'),(4.7,'8','至少一次事件人数 n'),(8.8,'12','事件次数 e')]:
        s.rect(x,1.72,3.95,1.35,'light','line',rounded=True)
        s.text(x+.2,1.9,3.55,.6,num,34,'green',True,align='center')
        s.text(x+.2,2.6,3.55,.3,lab,15,'muted',align='center')
    s.card(.6,3.45,5.9,1.65,'正确口径：8 / 100 = 8%','从已确认的人群来源计算分母；事件来源算人数和次数。',size=16)
    s.card(6.85,3.45,5.9,1.65,'错误候选：8 / 8 = 100%','若只从已有 TEAE 的人群取分母，会排除无事件的安全集成员。',kind='human',size=16)
    s.text(.75,5.5,11.85,.68,'Agent 定位规则和可疑代码 → 人确认映射 → SAS 独立复算 → 差异 92 个百分点 → 专家确认根因',18,'green',True)
    s.text(.75,6.43,11.85,.35,'可复用的是“独立核查分母”的方法；100 人、8 人和研究窗口保留在本研究档案。',14,'muted')

    s=Canvas('10  长任务靠状态与检查点恢复','等待专家、补材料或外部 SAS 时保存任务，不让模型持续运行。','任务状态图')
    xx=[.6,3.72,6.84,9.96]; ww=2.77
    for x,t,b in zip(xx,['已登记 / 已解析','待规则确认','可生成 / 程序复核','待 SAS / 执行中'],['材料版本与哈希','规则、映射与未决项','确认快照与代码版本','环境、作业号及幂等键']):
        s.card(x,1.9,ww,1.4,t,b,kind='human' if x==xx[1] else 'normal',size=14.4)
    for i in range(3):s.line([(xx[i]+ww,2.6),(xx[i+1],2.6)])
    s.card(9.96,4.2,ww,1.43,'待差异复核','Log、结果、问题与决定','human',14.4)
    s.card(6.84,4.2,ww,1.43,'已归档','签核证据与原版本快照',size=14.4)
    s.line([(11.35,3.3),(11.35,4.2)]);s.line([(9.96,4.91),(9.61,4.91)])
    s.card(.6,4.2,5.88,1.43,'异常：等待资料 / 执行失败 / 需返工','保存检查点；先查原作业，不盲目重提。\nSAP 或输入改变：受影响的确认与下游结果失效。','human',14.5)
    s.line([(9.96,4.04),(9.96,3.74),(5.1,3.74),(5.1,3.3)],stroke='amber',dashed=True)
    s.text(6.0,3.44,3.7,.3,'差异返工：重新确认并复算',12,'amber')
    s.band(6.15,'恢复依据是结构化检查点与版本；聊天历史不能替代研究规则、审批和运行证据。',size=15.5)

    s=Canvas('11  Skill 沉淀成什么：每个分析模块里的方法契约','首期用模块目录、版本控制和发布清单即可；不另建 Skill 平台。','模块内方法')
    s.table(['方法契约','AE 模块示例','使用时约束'],[
        ['身份与适用范围','ae_incidence_review@1.0.0（设计示例）','标明负责人、范围与排除条件'],
        ['输入契约','人群 / 组别 / 窗口 / 编码已确认','缺必需规则就阻断'],
        ['工具与步骤','查关联键 → 算分母 → 按层级计数','工具白名单，记录步骤证据'],
        ['模板与输出','锁定模板、TFL 键、统计量与容差','不填固定研究人数或字段名'],
        ['验证与发布','正常、重复、零事件、错误分母案例','独立回归、审批、版本固定'],
    ],[2.45,5.35,4.45],rowh=.73,size=14.6)
    s.band(6.2,'沉淀条件：能重复用、范围明确、有正反例、有人负责；并非因为对话轮数多。',size=15.5)

    s=Canvas('12  持续改进放在原有验证与模块维护闭环','本项目的“自进化”指经专家、回归和审批的离线更新，不是在线自学习。','反馈治理流程图')
    s.card(.6,1.9,3.55,1.4,'1  授权案例归档','差异、根因、复现资料\n先确认本研究问题',size=15)
    s.card(4.88,1.9,3.55,1.4,'2  专家判断是否通用','适用范围是否明确？\n能否独立验证并重复使用？','human',15)
    s.card(9.16,1.9,3.55,1.4,'研究特例','只保存研究规则与决定\n不改变通用方法','human',15)
    s.line([(4.15,2.6),(4.88,2.6)]);s.line([(8.43,2.6),(9.16,2.6)],stroke='amber')
    s.text(8.55,2.2,.55,.3,'否',12,'amber')
    s.card(4.88,4.1,3.55,1.55,'3  修改原模块方法','补清单、模板或风险案例\n加入独立回归验证',size=15)
    s.line([(6.65,3.3),(6.65,4.1)]);s.text(6.8,3.53,1.2,.3,'通用',12,'green')
    s.card(9.16,4.1,3.55,1.55,'4  QA 与版本审批','通过才发布；失败留旧版\n记录理由和回滚版本','human',15)
    s.line([(8.43,4.87),(9.16,4.87)])
    s.card(.6,4.1,3.55,1.55,'后续同类任务','显式使用批准的方法版本\n旧任务与结论不自动改变',size=15)
    s.line([(10.94,5.65),(10.94,6.02),(2.38,6.02),(2.38,5.65)],dashed=True)
    s.text(4.4,6.13,6.0,.4,'不即时改规则，不自动微调，不由模型自评发布',15,'muted')

    s=Canvas('13  三类保存内容，解决三种不同问题','它们可以关联同一个任务，但不能混成一份“长期聊天记忆”。','恢复与复用')
    s.card(.55,1.85,4.0,3.92,'任务状态 / 检查点','回答：这次做到哪一步？\n\n保存状态、未决项、版本\n程序、SAS 作业与结果位置\n\n作用：跨天、失败后可恢复\n例子：SAS 已提交，待查结果',kind='tech',size=16)
    s.card(4.68,1.85,4.0,3.92,'研究档案','回答：本研究为什么这样做？\n\n保存 SAP 口径、字段映射\n证据、审批与审阅结论\n\n作用：本研究一致与可追溯\n例子：安全集分母为 100',kind='human',size=16)
    s.card(8.81,1.85,3.97,3.92,'模块内 Skill','回答：同类任务怎么检查？\n\n保存方法步骤与工具约束\n模板引用、正反例及版本\n\n作用：复用已验证的方法\n例子：独立核查人群分母',size=16)
    s.band(6.12,'一个任务等待两天需要检查点；同一分母风险反复出现且可验证，才值得沉淀方法。',size=15.4)

    s=Canvas('14  四层验证：能运行只是其中一层','不能用全局容差掩盖口径问题；申请人结果也不自动等于参考真值。','验证设计')
    s.table(['验证层','检查内容','差异如何处理'],[
        ['1  规则 / 输入契约','来源、版本、映射、必需规则和权限','缺失、歧义或未支持任务先阻断'],
        ['2  程序 / 运行','独立代码审查、真实 SAS、Log、宏环境','查 ERROR/WARNING 与记录数变化'],
        ['3  集合 / 数值','主键、样本、人数、分母、估计及 CI','整数精确比对；浮点用预定容差'],
        ['4  统计口径','人群、终点、estimand、缺失与删失','专家核对 SAP，不能仅看数值相同'],
    ],[2.6,4.9,4.75],rowh=.95,size=15)
    s.band(6.25,'关闭差异需：根因 + 证据 + 影响 + 修改 / 接受理由 + 复算结果 + 独立确认。',size=15.4)

    s=Canvas('15  如何证明方案有效，而非只做演示','先建立独立参考答案和冻结的验收案例，再评价正确性、效率及方法复用。','PoC 评估设计')
    s.card(.55,1.85,4.0,3.98,'验证集','一项研究内锁定 TFL 任务\n正常案例 + 注入错误变体\n开发集与验收集分开\n\n覆盖分母、去重、访视\n缺失、单位、删失编码\n参考程序由独立人员核查',size=16)
    s.card(4.68,1.85,4.0,3.98,'对照流程','人工原流程 vs Agent 辅助\n任务难度相近、顺序平衡\n\n分别记录人工操作分钟\n外部 SAS 等待时间另计\n报告配对结果与失败案例\n小样本不夸大泛化能力',kind='tech',size=16)
    s.card(8.81,1.85,3.97,3.98,'评价新增能力','固定工具链作为技术基线\n按需比较加模型的收益\n比较加模块方法的收益\n\n记录适用、误报及复用次数\n方法发布前全量回归\n不以 Skill 数量为成绩',kind='human',size=16)
    s.band(6.13,'优先保证关键错误、来源与数据边界；效率提升不能以漏检和不可复现为代价。',size=15.5)

    s=Canvas('16  工时基线与新增能力成本分开核算','来源：原 Excel 模块表与角色表；新增成本为本方案初估，需扣除重叠工作。','人员与预算')
    s.card(.55,1.85,3.6,3.94,'原估算：1,600 h','基线 / AE：80 / 160\nLB / VS-ECG：180 / 100\n疗效 / KM：140 / 100\n溯源 / SAS 审查：150 / 190\nAI 工程化：290\n集成测试验收：210',size=16)
    s.card(4.35,1.85,4.0,3.94,'角色工时合计一致','统计专家：70 h\n统计 AI Developer：360 h\n高级 SAS：280 h\n产品经理：150 h\nAI / Agent 工程师：380 h\n平台工程师：360 h',kind='tech',size=16)
    s.card(8.55,1.85,4.23,3.94,'增量初估：96–152 h','恢复 / 幂等 / 失效：40–64\n方法契约 / 版本：24–40\n回归 / 发布 / QA：32–48\n\n如全部新增：1,696–1,752 h\n融入原工作包仍有实际成本\n生产级集成与设施另行估算',kind='human',size=16)
    s.band(6.13,'5 FTE × 40 h / 周：原范围约 8 周净工时；建议日历 10–14 周，增量另安排。',size=15.4)

    s=Canvas('17  分阶段落地：先闭环，再覆盖模块与工程化','建议排期；审批、宏与真实数据就绪决定实际日历时间。','实施计划')
    s.table(['建议周次','工作重点','里程碑 / 责任'],[
        ['W1–2','范围、TFL、数据权限、宏和参考集','业务负责人 / 专家：冻结范围及规则'],
        ['W3–4','基线或 AE 的合成最小闭环','统计 AI / SAS：完整可复现一次任务'],
        ['W5–8','安全性、疗效、KM、程序审查与溯源','各模块：清单、模板、案例同步交付'],
        ['W7–10','恢复、版本、SAS 接口、审计和发布','Agent / 平台：失败恢复演练通过'],
        ['W11–14','冻结版本、独立 UAT、回归与培训','专家 / QA：指标、限制及签核完整'],
    ],[1.8,5.05,5.4],rowh=.73,size=15)
    s.band(6.2,'增量需显式分配资源，可能另需 1–2 周缓冲；真实数据未批准则继续合成验证。',kind='amber',size=15.3)

    s=Canvas('18  现有原型怎么试跑，API Key 放哪里','密钥只由后端读取；配置存在、请求发出和模型成功返回是三种不同状态。','本地运行')
    s.card(.55,1.85,6.0,3.95,'本地闭环','1  运行 python -m poc.server 并打开智航工作台\n2  上传 examples/synthetic/ 合成材料\n3  运行本地 Agent；按任务选模型辅助模式\n4  仅勾选获准的合成规则文本或 SAS 源码\n5  查看候选、引文核验和服务端调用记录\n6  SAS 候选需独立审查后在受控环境执行\n\n本 PoC 不执行 SAS。',size=14.8)
    s.card(6.8,1.85,5.98,3.95,'可选模型配置','项目根目录：统计审评PoC/.env\n由 .env.example 复制后填写\n\nLLM_BASE_URL = 获批服务地址\nLLM_MODEL = 服务商模型名称\nLLM_API_KEY = 真实密钥\n\n仅后端读取；重启后逐份选择获批文本。',kind='human',size=15.2)
    s.band(6.13,'当前已切至 V4-Flash，/api/agent-review 合成 SAP 调用成功，5/5 引文匹配；Pro 历史请求超时。',kind='amber',size=15.0)

    s=Canvas('19  需求设计、代码原型与验收状态分别记录','本页反映当前 PoC 状态；接口和页面存在不代表统计业务已经验收。','现状与待建设')
    s.table(['能力','当前已具备','仍需建设与验收'],[
        ['Agent / AI','固定工具链；规则、SAS解释、规则-程序三类模型入口','真实服务成功响应、候选质量与调用状态验收'],
        ['来源关系图','define.xml 明示关系 SVG 交互图、过滤、证据和待核项','逐类验证来源解析、规模性能及用户验收'],
        ['SAS / 分析','有限基线、TEAE、疗效与 KM 候选','完整 AE/LB/VS/ECG、宏适配与独立验证'],
        ['执行 / 结果','外部 SAS 人工执行、Log/CSV 比对','作业接口、幂等、TFL 行列映射'],
        ['Skill / 恢复','固定代码/模板；本机材料变更提示','持久检查点、模块方法版本、回归审批发布'],
    ],[2.2,4.65,5.4],rowh=.73,size=15)
    s.band(6.2,'当前没有在线自学习；“自进化”是原分析模块中经专家、回归和审批的离线方法改进。',kind='amber',size=15.4)

    s=Canvas('20  验收与最终交付','下列为建议门槛，需评估前冻结；不是已经取得的验证结果。','验收与交付')
    s.card(.55,1.85,6.0,3.95,'PoC 验收重点','进入生成的规则：100% 来源可追溯\n候选召回 / 准确率：建议各 ≥90%\n关键预置错误：全部检出并报告误报\n必测程序/结果：逐项运行与独立复核\n人工时间：可比任务中位数目标减 ≥20%\n恢复、版本、权限：预设场景通过\n未关闭关键差异：0',size=16)
    s.card(6.8,1.85,5.98,3.95,'交付可复核的证据与设计','完整方案：Word / HTML / Markdown\n可编辑 PPT：本演示文稿与一体化流程图\n同源图件：SVG / Mermaid\n原型：代码、合成样例和运行说明\n需求实现与验收矩阵\n\n正式建设另交：冻结参考集、SAS/宏版本\n方法验证报告、审批与独立验收证据',kind='tech',size=15.5)
    s.band(6.13,'Skill 已融入目标业务模块；长任务恢复与持续改进都有具体设计、责任与验证方式。',size=15.4)


def main():
    build()
    for canvas in records:
        (OUT/f'slide-{canvas.index:02d}.svg').write_text(canvas.svg(),encoding='utf-8')
    names={4:'统计审评PoC流程总览',5:'业务Agent工具链',11:'业务任务状态恢复',13:'模块方法持续改进'}
    for idx,name in names.items():
        (DOCS/f'{name}.svg').write_text(records[idx-1].svg(),encoding='utf-8')
    # Compact main diagram and slide 4 share exactly the same drawing objects.
    path=DOCS/'统计审评PoC完整方案与流程图.pptx'
    prs.save(path)
    # Keep Mermaid and the source document consistent automatically.
    source=(DOCS/'solution.md').read_text(encoding='utf-8')
    mermaid=re.search(r'```mermaid\n(.*?)\n```',source,re.S).group(1)
    (DOCS/'医院业务Agent流程图.mmd').write_text(mermaid+'\n',encoding='utf-8')
    manifest={'version':'V3.2','slides':len(records),'editable':True,
              'figure_slides':names,'layout_warnings':layout_warnings,
              'textboxes':sum(d['kind']=='text' for r in records for d in r.items),
              'native_connectors':sum(len(d['pts'])-1 for r in records for d in r.items if d['kind']=='line')}
    (OUT/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(manifest,ensure_ascii=False,indent=2))
    print(path)

if __name__=='__main__':
    main()
