from __future__ import annotations

import re
import zipfile
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Inches, Pt, RGBColor
from PIL import Image, ImageDraw, ImageFont
from pptx import Presentation
from pptx.dml.color import RGBColor as PptRGB
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.oxml.xmlchemy import OxmlElement as PptElement
from pptx.util import Inches as PptInches, Pt as PptPt


ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
OUT_STEM = "项目流程讲解与详细使用指南_20261214"
FLOW_STEM = "统计审评项目流程图_20261214"
PPT_STEM = "统计审评项目流程汇报_20261214"
GREEN = "176451"
INK = "233C36"
MUTED = "657A72"
PALE = "EFF6F2"
LINE = "CADBD3"
AMBER = "A66D1D"
CREAM = "FFF5E2"
BLUE = "3A657C"
BLUE_PALE = "EDF4F8"
WHITE = "FFFFFF"


MARKDOWN = r'''# 统计审评 AI PoC 项目流程讲解与详细使用指南

**版本日期：2026-12-14**  
**本地工作台：** `http://127.0.0.1:8766/`  
**适用对象：** 项目汇报、智航工作台演示、真实材料静态审阅和合成 ORR 敏感性分析演示

## 一、项目要解决什么问题

统计审评需要把研究方案和 SAP 中的统计规定、define.xml 中的数据字段说明、申请人 SAS 程序以及最终表格要求放在一起核对。资料分散时，审阅人员需要反复查规则原文、找字段、读程序、追问宏依赖，还要确认程序是否按规定处理分析人群、治疗组、访视、分母和缺失值。

本项目的 PoC 主要帮助审阅人员整理这些材料之间的证据关系，提出规则和字段映射候选，拆解 SAS 步骤并提示需要复核的位置。在明确规则和映射后，有限范围内可以生成 SAS 复核候选。实际统计结论仍由审评员确认，SAS 也需要在获批环境执行并独立核对。

一句话向老师说明：**系统把“研究文件规定什么、数据字段表示什么、程序实际写了什么、还缺什么证据”放到一条可回查的审阅流程中。**

## 二、先区分两种工作

### 真实研究材料审阅

真实材料用于检查真实研究的 SAP、SDTM/ADaM define.xml 和申请人 SAS 源码，形成来源关系、规则候选、程序步骤和风险提示。20261127 这批已记录材料包含两份 define.xml、SAP PDF 和 17 份 SAS TXT 源码。该实验是静态材料审阅，没有受试者数据、TFL、SAS Log 或 SAS 执行结果。

### 合成数据敏感性分析演示

合成演示用于展示平台怎样按一份明确的演示 SAP，对主要分析和三种 ORR 敏感性方案进行计算和对照。它必须在单独的临时工作区使用配套的 01–06 六份演示材料及 07 合成 CSV。所有受试者均为虚构。演示结果不能作为真实研究结论，演示 SAS 代码也没有在 SAS 中执行。

**两类材料必须分开工作区操作。**系统的演示接口会核对六份固定材料及 CSV 的内容指纹，把真实文件混入演示任务会被拒绝。合成文件也不能补成真实研究依据。

## 三、项目完整流程图

下图的上半部分是实际研究审阅流程，下半部分是独立的合成敏感性演示流程。实线表示工作台当前可形成的解析或候选，暖色步骤表示需要人工确认或在中心环境完成。虚线模型分支为可选功能。

![统计审评项目完整流程图](统计审评项目流程图_20261214.png)

可编辑流程图见 [PowerPoint 流程汇报](统计审评项目流程汇报_20261214.pptx)，矢量图见 [SVG](统计审评项目流程图_20261214.svg)，源文件见 [Mermaid 流程图](统计审评项目流程图_20261214.mmd)。

```mermaid
flowchart TB
  subgraph REAL[真实研究审阅：规则、来源和程序静态复核]
    A[登记真实研究资料<br/>SDTM/ADaM define、SAP、申请人 SAS] --> B[本机解析<br/>数据集/变量、规则候选、代码步骤]
    B --> C[查看证据关系<br/>来源关系图、待核变量、程序风险线索]
    C --> D[审评员确认<br/>规则、字段映射、分析范围和歧义]
    D --> E[生成有限范围 SAS 复核候选]
    E --> F[获批 SAS 环境执行<br/>保存环境与 Log]
    F --> G[独立核对输出<br/>样本、分母、统计量、TFL、差异处置]
    G --> H[归档证据、程序版本和人工决定]
    D -. 未确认/缺材料 .-> C
    M[可选：选定并获准发送的 SAP/SAS 片段<br/>模型提出阅读或对照候选] -.-> D
    C -. 需要时 .-> M
  end
  subgraph DEMO[独立合成演示：不与真实研究混用]
    S1[新建临时演示工作区<br/>上传 01–06 配套材料与 07 虚构 CSV] --> S2[解析并确认演示规则<br/>二分类疗效、ADSL/FASFL/RESP]
    S2 --> S3[生成主要分析 SAS 候选]
    S3 --> S4[中心验证在本机 Python<br/>计算主要分析和 3 种敏感性方案]
    S4 --> S5[查看 ORR 表和三份 SAS 候选<br/>SAS 未运行；结果仅属虚构数据]
  end
```

## 四、主流程每一步在做什么

| 步骤 | 页面位置 | 系统做什么 | 人员做什么 | 产出或状态 |
|---|---|---|---|---|
| 1. 登记资料 | 资料与来源 / 项目资料 | 接收文件并按材料用途区分 | 检查研究版本、文件角色和是否包含临床记录 | 材料清单和本轮输入 |
| 2. 解析材料 | 资料与来源 | 解析 define.xml、SAP/PDF文字和 SAS 源码 | 处理无法提取、角色不明或版本不一致的问题 | 数据集与变量、规则候选、代码步骤 |
| 3. 查看关系和风险 | 衍生关系、程序解读与比对 | 建立 define.xml 明示的来源关系，扫描代码线索 | 点击回查原文、代码行和来源说明 | 来源图、待核项、风险线索 |
| 4. 审阅规则 | 规则审阅 | 展示带来源的规则候选；Agent 可编排本地工具 | 判断规则是否适用于本研究，必要时标记冲突或待补 | 人工已核对的规则状态 |
| 5. 映射与编程 | 代码工作台 | 按已选分析任务检查字段并生成有限 SAS 候选 | 确认数据集、字段、规则和分析范围 | 程序快照、代码哈希、静态问题 |
| 6. 验证与处置 | 中心验证 | 显示当前检查状态；合成演示可用本机 Python 复算固定虚构 CSV | 真实研究由获批中心 SAS 环境执行并独立比对 | Log、比较结果、差异原因或演示结果 |
| 7. 归档 | 已验证程序、结项与反馈 | 提供记录或查看入口 | 记录人工处置和适用范围 | 可追溯的任务证据 |

## 五、逐步操作真实研究材料

### 5.1 打开工作台

1. 浏览器打开 `http://127.0.0.1:8766/`。不要双击 HTML 文件运行，因为那样不会连接本地后端。
2. 需要确认服务状态时访问 `http://127.0.0.1:8766/api/health`，应看到 `ok: true`。
3. 如果服务尚未启动，在终端运行：

```bash
cd "/Users/annie/Desktop/北大/全重课题AI辅助编程/统计审评PoC"
source .venv/bin/activate
python3 -m poc.server
```

保持终端窗口打开。项目统一使用 8766 端口。

### 5.2 上传 20261127 真实材料

1. 从“项目总览”进入本研究工作区。若身份信息未齐，可使用临时分析工作区，不要猜填研究编号或项目身份。
2. 打开“资料与规则 → 项目资料”或“资料与来源”。
3. 上传 `/Users/annie/Desktop/北大/全重课题AI辅助编程/20261127/sdtm define/define.xml`，用途选 **SDTM define.xml**。
4. 上传 `/Users/annie/Desktop/北大/全重课题AI辅助编程/20261127/adam define/define.xml`，用途选 **ADaM define.xml**。
5. 上传 `/Users/annie/Desktop/北大/全重课题AI辅助编程/20261127/sap/SAP_20261127.pdf`，用途选 **SAP / 规则材料**。
6. 上传 `20261127/sascode/` 中 17 份 `.txt` 程序，用途选 **申请人 SAS 源码**。TXT 扩展名可以保留，不必改成 SAS。
7. 检查文件名和角色，确认材料没有受试者级记录或临床结果，再勾选材料声明。
8. 点击 **解析目前已上传材料**。

当前资料集没有真实受试者数据、真实 TFL 或 SAS Log。上传常规材料声明只针对元数据、规则文本和源码。不要将患者级数据、真实结果表或认证信息上传到当前 PoC。

### 5.3 查看解析结果和来源关系

- 在“资料与来源”查看本轮文件、解析状态、数据集/变量、规则候选及代码步骤概要。
- 在“衍生关系”查看 define.xml 明确记载的变量来源关系，点击节点或连线看证据；用搜索、过滤或分页查目标变量。
- 查看“待核关系”时，回到 define.xml 原文及 SAS 衍生程序查证。**待核表示当前材料不足以直接连线，不等于已发现错误。**
- 20261127 报告快照记录 926 条明确来源关系、407 个待核目标变量、708 个 SAS 步骤、261 条静态提示和 113 项宏/外部依赖线索。这些都是解析/扫描量，不是缺陷数或准确率。不同解析版本中的 SAP 规则候选数量有差异，汇报时以指定的报告和快照为准，不要拼接不同版本数字。

### 5.4 审阅规则并选择是否用 Agent/大模型

1. 进入 **规则审阅**，查看规则来源、文件页码/段落和原文。
2. 只把已回看原文并确认适用于本研究的规则标记为“已核对”。“全选当前页”只是选择本页，仍须点击标记核对的操作，也不能代替逐条判断。
3. 如需 Agent，选择一个复核任务后点击“运行 Agent 工具链”。Agent 会编排本地解析、字段提示、风险扫描和阻断检查。Agent 产生候选，不批准规则、不执行 SAS。
4. 大模型默认可关闭。打开“可选启用大模型辅助”后，选择模型任务和获准发送的具体材料，再点击运行。
   - 规则候选提取：选择 SAP/规则文件，帮助定位规则原文。
   - SAS 程序解释：选择申请人 SAS 源码，帮助阅读步骤并提出问题。
   - 规则与程序对照：同时选 SAP/规则文件及 SAS，形成对照候选。
5. 查看模型状态、服务商请求编号、调用清单及引文匹配。引文匹配仅表明文字能在选中文件中找到，不代表解释正确；未匹配候选回到原文核查。

模型只会接收操作者明确选择的文件/片段。不要选择患者级数据或临床结果。模型开关打开不等于已经调用，须在结果或调用记录中看到成功状态才算完成真实请求。

### 5.5 查看申请人程序与风险线索

进入 **程序解读与比对**，按程序步骤、SAP 对照候选、风险提示、外部依赖等视图查看。每条线索应带文件、行号或上下文。硬赋值、连续比较、宏未展开、记录重复等提示都要结合完整代码与 SAP 判断。扫描提示不是“已经发现错误”，也不是必须逐条签核的结论。

### 5.6 生成有限 SAS 候选

1. 进入 **代码工作台**。
2. 如果分析现成 ADaM，选择“使用已有 ADaM 数据做分析”；如果核查 SDTM→ADaM 衍生，则选映射衍生模式，并加入有明确依据的关系。
3. 选择任务：基线、TEAE、连续疗效、二分类疗效或单终点 KM。
4. 对照 SAP 和 define.xml 选择数据集、字段、分析集取值和已经确认的规则。
5. 连续、二分类和 KM 任务需要声明源记录已经按照 SAP 限定到目标参数/访视及所需记录粒度。
6. 点击生成候选，检查快照、代码 SHA-256、静态提示、结构问题和源码，再决定是否下载给独立程序员审阅。

候选不是完整程序的保证。若有 TODO、映射不唯一、规则缺项或外部宏未提供，应按页面提示保留阻断，不要把占位代码当成已验证程序。PoC 不执行 SAS。

### 5.7 中心验证和真实研究敏感性分析的状态

真实研究的“中心验证”前置检查显示文件/字段是否找到，并列出 SAP 方案候选。状态“材料已找到，仍需人工确认”不是程序已生成；“获批数据环境中的执行与独立复核”未满足表示需要中心环境工作。

20261127 实验目录没有主要 ORR 分析 SAS、TFL/表壳、受试者级 ADaM 数据和运行 Log，所以该次真实材料实验只完成材料和代码的静态审阅。SAP 规定的三种 ORR 敏感性组合可以被识别为候选，但**当前 PoC 未实现对这项真实研究的完整变体生成、SAS 执行或数值复算**。若后来补齐了真实文件，应由负责人核实版本后另行纳入真实任务；界面显示“已找到”仍需要人工核验其是否与同一 SAP/数据版本对应。

## 六、逐步操作合成 ORR 敏感性演示

### 6.1 准备文件并隔离任务

合成包目录为 `examples/synthetic_orR_workflow/`。请在一个新的临时演示工作区使用，且不要与真实研究材料混合。SAP 演示材料是 TXT，不需要转成 PDF；在“SAP / 规则材料”入口选择 `03_synthetic_sap.txt`。当前页面接受 PDF、DOCX、TXT、MD 等规则材料。若文件选择窗口只显示 PDF，请确认选择的是 SAP/规则材料栏且打开的是最新版 8766 工作台。

上传前六份常规材料：

| 文件 | 上传用途 |
|---|---|
| `01_sdtm_define.xml` | SDTM define.xml |
| `02_adam_define.xml` | ADaM define.xml |
| `03_synthetic_sap.txt` | SAP / 规则材料 |
| `04_synthetic_applicant_derivation.sas` | 申请人 SAS 源码 |
| `05_synthetic_primary_orr.sas` | 主要结果分析 SAS |
| `06_synthetic_tfl_shell.txt` | TFL / 表壳说明 |

然后在同一资料页单独上传 `07_synthetic_adam_orr.csv`，勾选虚构数据声明。CSV 文件必须原样使用，不能用 Excel 重新保存；系统校验指定文件名及 SHA-256。合成 CSV 不进入普通材料解析或模型请求。

### 6.2 在工作台中完成演示

1. 点击 **解析目前已上传材料**，确认材料角色正确。
2. 进入 **规则审阅**，回看原文并确认“分析集”“主要疗效与应答”“缺失日期与缺失值”“敏感性分析”候选。
3. 进入 **程序解读与比对** 和 **衍生关系**，展示申请人 SAS 风险线索及 define.xml 来源关系。合成申请人源码含人为设计的风险示例，只是静态审阅用，不应运行。
4. 进入 **代码工作台**，保持“使用已有 ADaM 数据做分析”，分析任务选“二分类疗效”。映射选择 `ADSL`、`FASFL`、`TRTA`、`USUBJID`、`RESP`，分析集取值为 `Y`。
5. 在“本次分析要采用的规则”中，选择已确认的分析集、主要疗效与应答、缺失值处理规则。勾选分析范围确认框，点击生成主分析 SAS 候选。
6. 进入 **中心验证**，在“本轮合成数据敏感性分析”卡片点击 **使用本轮合成数据计算敏感性分析**。
7. 结果表会显示主要分析及三个敏感性方案。展开每个 SAS 候选可查看或下载代码。

当前上传和勾选状态保存在浏览器页面内存中。完成流程前不要刷新或关闭标签页；刷新后需重新上传、解析并确认。

### 6.3 演示结果和讲解例子

合成 CSV 有 8 名虚构 FAS 受试者，其中 6 名进入演示设定的 IRC 疗效可评价集。CR/PR 计为应答；NE/缺失留在分母，按非应答处理。演示置信区间为双侧 95% Clopper–Pearson 精确区间。

| 分析 | 标准/人群 | 应答/分母 | ORR | 95% 精确 CI |
|---|---|---:|---:|---:|
| 主要分析 | Cheson 2007 / FAS | 3/8 | 37.5% | 8.5%–75.5% |
| 敏感性 1 | Lugano 2014 / FAS | 4/8 | 50.0% | 15.7%–84.3% |
| 敏感性 2 | Cheson 2007 / IRC 疗效可评价集 | 3/6 | 50.0% | 11.8%–88.2% |
| 敏感性 3 | Lugano 2014 / IRC 疗效可评价集 | 4/6 | 66.7% | 22.3%–95.7% |

可对老师这样讲：**主要分析按 Cheson 2007 和 FAS 计算为 3/8，即 37.5%。敏感性分析 1 保持 FAS 人群、改用 Lugano 2014，结果为 4/8，即 50.0%。这展示了改变评估标准后结果如何变化。它是虚构数据的本机 Python 演示，不是实际研究结果，也不是 SAS 运行结果。**

页面显示的三份 SAS 是候选程序，来自当前演示确认的主分析快照和固定方案。它们尚未由 SAS 编译或执行，也没有经过独立 SAS 复核；代码中的数据目录需在真实 SAS 执行前由授权人员按实际环境配置。

## 七、AI、Agent 和本地工具分别做什么

| 能力 | 作用 | 输入范围 | 审阅要求 |
|---|---|---|---|
| 本地解析/静态扫描 | 解析 XML、PDF/文档文本和 SAS 结构，搜索变量来源、规则片段、代码风险 | 本轮用户上传资料 | 结果需回到原材料核对 |
| Agent | 按复核任务组织本地工具，汇总证据、映射建议和待确认事项 | 本轮已解析资料 | 不自行定规则，不批准、不执行 SAS |
| 可选大模型 | 辅助提取规则候选、解释 SAS、对照规则和程序 | 操作者明确选择且获准发送的文件/片段 | 看 HTTP 状态、调用编号及原文引文；候选由人审核 |
| SAS | 在获批环境执行程序 | 授权 ADaM 数据及相应程序/宏 | 当前本机 PoC 不连接或执行 SAS |

普通解析不会自动触发大模型。模型开关要勾选、材料要明确选择、运行 Agent 后才会发起请求。API Key 由本机后端读取项目根目录 `.env`，不应写入网页或 PPT。模型被配置只代表参数存在，实际调用成功要看调用记录中的成功状态和服务请求编号。

## 八、需求文档与当前交付的对应关系

| 需求交付 | 工作台入口 | 当前情况 |
|---|---|---|
| 复核 SAS 生成 | 代码工作台 | 可生成有限任务候选；复杂衍生、宏依赖及完整统计范围仍需人工和外部环境处理 |
| define.xml 来源关系图 | 衍生关系 | 已有交互式关系图和待核清单；连线仅表示元数据来源，不表示人数或记录流量 |
| 敏感性 SAS 编制 | 中心验证/候选程序区 | 固定合成 ORR 演示可显示三份候选；真实研究三方案的专用生成器尚未实现 |
| 申请人程序解释及 SAP 对照 | 程序解读与比对、Agent | 有静态步骤、风险与 AI 候选；仍需专家确认，非自动符合性判定 |
| AI 可选和调用可追溯 | 规则审阅中的 Agent 与调用记录 | 能通过明确授权的调用产生可查记录；每次调用结果需独立解释 |
| SAS 运行与数值验证 | 中心获批环境 | 不在当前本机 PoC 完成；需要机构环境、SAS、数据、Log 和独立复核 |

## 九、给老师演示时建议的顺序和截图

1. **系统目标和资料页。** 介绍它把 SAP、define.xml 和 SAS 的证据放在同一工作流，截材料用途与解析按钮。
2. **解析结果。** 截本轮数据集/变量和计数，并说明数量是解析量，不是错误量。
3. **衍生关系。** 截关系图、待核关系和点击一条连线后的原文依据。
4. **规则和 Agent。** 截一条规则原文/位置和 Agent 轨迹；若讲模型，截任务、已选文件、请求成功状态或调用编号。
5. **程序比对。** 截一条 SAS 代码位置与关联规则候选，说明扫描风险需人工判读。
6. **代码工作台。** 截分析任务、字段映射、规则选择及生成的候选程序/哈希。
7. **合成敏感性结果。** 在单独演示工作区截结果表，再展开一个 SAS 候选。口头标注“虚构数据、本地 Python 计算、非 SAS 运行”。
8. **中心验证状态。** 如果展示实际研究任务，截出缺项和“未执行 SAS”状态，不要把准备检查说成完成验证。

## 十、常见问题

| 现象 | 常见原因与处理 |
|---|---|
| 页面没有敏感性结果 | 当前查看的是实际研究预检页，或演示卡片缺主分析候选/合成 CSV/规则确认。按合成演示独立工作区步骤检查。 |
| 出现“材料已找到，仍需人工确认” | 只代表文件或字段候选存在；需人工核对版本、编码和规则。它不是结果已计算。 |
| 分析 SAS 按钮灰色 | 任务仍选基线，字段/数据集未选，所需规则未选或分析范围确认未勾选。合成演示应选二分类疗效。 |
| 规则组显示“人口学变量定义” | 当前任务还在基线人口学描述；切换任务到二分类疗效后规则主题会刷新。 |
| 上传 CSV 报指纹错误 | 需用演示目录的原始 `07_synthetic_adam_orr.csv`，不要另存或编辑。 |
| SAP 文件选择只显示 PDF | 合成 SAP 必须是原始 `03_synthetic_sap.txt`。确认选中的是 SAP/规则材料栏并打开 8766 最新页面；不要把 TXT 转 PDF以图规避演示包校验。真实研究上传原始 SAP PDF。 |
| 刷新后材料消失 | 文件和确认状态保存在本页内存中；重新上传并走完本轮流程。 |
| AI 显示已配置但没有模型结果 | 配置状态不代表调用。检查模型开关、模型任务、材料选择和运行操作，再看调用状态/编号。 |

## 十一、汇报结论

本项目已形成可交互的统计审评 PoC，能够组织研究材料、展示 define.xml 来源关系、提出规则和字段候选、解释部分 SAS 程序线索，并在确认条件后生成有限 SAS 候选。通过独立的虚构数据工作区，还可以演示主要 ORR 与三种敏感性方案的本机计算和结果对照。

实际研究的统计口径和最终结论仍由专业人员确认；真实敏感性分析程序生成、SAS 执行、Log 检查及与 TFL 的独立数值核对尚需在获批中心环境完成。合成演示能证明页面操作和计算示例可展示，不能代替这部分实际研究验收。
'''


def set_cell_fill(cell, fill: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    shade = OxmlElement("w:shd")
    shade.set(qn("w:fill"), fill)
    tc_pr.append(shade)


def set_run_font(run, name="Arial", size=10, color=INK, bold=None):
    run.font.name = name
    run.font.size = Pt(size)
    run.font.color.rgb = RGBColor.from_string(color)
    if bold is not None:
        run.bold = bold
    rpr = run._element.get_or_add_rPr()
    fonts = rpr.find(qn("w:rFonts"))
    if fonts is None:
        fonts = OxmlElement("w:rFonts")
        rpr.append(fonts)
    fonts.set(qn("w:eastAsia"), "PingFang SC")


def add_inline(paragraph, source: str):
    pattern = re.compile(r"(\*\*.*?\*\*|`[^`]+`|\[[^\]]+\]\([^)]+\))")
    cursor = 0
    for match in pattern.finditer(source):
        if match.start() > cursor:
            paragraph.add_run(source[cursor:match.start()])
        token = match.group(0)
        if token.startswith("**"):
            run = paragraph.add_run(token[2:-2])
            run.bold = True
        elif token.startswith("`"):
            run = paragraph.add_run(token[1:-1])
            run.font.name = "Menlo"
            run.font.size = Pt(9)
            run.font.color.rgb = RGBColor.from_string(GREEN)
        else:
            label = token[1:token.index("](")]
            target = token[token.index("](") + 2:-1]
            run = paragraph.add_run(label)
            run.font.color.rgb = RGBColor.from_string(GREEN)
            run.underline = True
        cursor = match.end()
    if cursor < len(source):
        paragraph.add_run(source[cursor:])
    for run in paragraph.runs:
        set_run_font(run, size=10.2, color=INK, bold=run.bold)


def make_docx(markdown_path: Path, diagram_path: Path, out_path: Path):
    doc = Document()
    section = doc.sections[0]
    section.page_width, section.page_height = Cm(21), Cm(29.7)
    section.top_margin = Cm(1.7)
    section.bottom_margin = Cm(1.65)
    section.left_margin = Cm(1.8)
    section.right_margin = Cm(1.8)
    styles = doc.styles
    for style_name, size, color in [
        ("Normal", 10.2, INK), ("Title", 26, GREEN),
        ("Heading 1", 17, GREEN), ("Heading 2", 13.5, GREEN),
        ("Heading 3", 11.5, BLUE),
    ]:
        style = styles[style_name]
        style.font.name = "Arial"
        style.font.size = Pt(size)
        style.font.color.rgb = RGBColor.from_string(color)
        style._element.rPr.rFonts.set(qn("w:eastAsia"), "PingFang SC")
    styles["Normal"].paragraph_format.line_spacing = 1.35
    styles["Normal"].paragraph_format.space_after = Pt(6)
    header = section.header.paragraphs[0]
    header.text = "统计审评 AI PoC  |  项目流程讲解与详细使用指南"
    header.style = styles["Caption"]
    for run in header.runs:
        set_run_font(run, size=8, color=MUTED)
    footer = section.footer.paragraphs[0]
    footer.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    run = footer.add_run("版本 2026-12-14  ·  ")
    set_run_font(run, size=8, color=MUTED)
    fld = OxmlElement("w:fldSimple")
    fld.set(qn("w:instr"), "PAGE")
    footer._p.append(fld)

    lines = markdown_path.read_text(encoding="utf-8").splitlines()
    i = 0
    first_h1 = True
    while i < len(lines):
        line = lines[i]
        if line.startswith("```mermaid"):
            while i < len(lines) and not lines[i].startswith("```"):
                i += 1
            i += 1
            continue
        if line.startswith("# "):
            title = line[2:].strip()
            if first_h1:
                p = doc.add_paragraph(style="Title")
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                add_inline(p, title)
                first_h1 = False
            else:
                p = doc.add_paragraph(style="Heading 1")
                add_inline(p, title)
            i += 1
            continue
        if line.startswith("## "):
            title = line[3:].strip()
            p = doc.add_paragraph(style="Heading 1")
            add_inline(p, title)
            if title == "三、项目完整流程图":
                p = doc.add_paragraph()
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                p.add_run().add_picture(str(diagram_path), width=Cm(17.1))
                cap = doc.add_paragraph("图 1. 真实研究审阅与合成演示分开的完整流程")
                cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
                cap.style = styles["Caption"]
                i += 1
                while i < len(lines) and not lines[i].startswith("## "):
                    if lines[i].startswith("```"):
                        i += 1
                        while i < len(lines) and not lines[i].startswith("```"):
                            i += 1
                    i += 1
                continue
            i += 1
            continue
        if line.startswith("### "):
            p = doc.add_paragraph(style="Heading 2")
            add_inline(p, line[4:].strip())
            i += 1
            continue
        if line.startswith("#### "):
            p = doc.add_paragraph(style="Heading 3")
            add_inline(p, line[5:].strip())
            i += 1
            continue
        if line.startswith("|"):
            table_lines = []
            while i < len(lines) and lines[i].startswith("|"):
                table_lines.append(lines[i])
                i += 1
            rows = []
            for row in table_lines:
                cells = [c.strip() for c in row.strip().strip("|").split("|")]
                if all(re.fullmatch(r"[-: ]+", cell or "-") for cell in cells):
                    continue
                rows.append(cells)
            if rows:
                cols = max(map(len, rows))
                table = doc.add_table(rows=0, cols=cols)
                table.style = "Table Grid"
                table.autofit = True
                for row_idx, row in enumerate(rows):
                    cells = table.add_row().cells
                    for col_idx in range(cols):
                        cell = cells[col_idx]
                        cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
                        cell.text = ""
                        p = cell.paragraphs[0]
                        value = row[col_idx] if col_idx < len(row) else ""
                        add_inline(p, value)
                        for run in p.runs:
                            set_run_font(run, size=8.2, color=WHITE if row_idx == 0 else INK, bold=row_idx == 0)
                        if row_idx == 0:
                            set_cell_fill(cell, GREEN)
                        elif row_idx % 2 == 0:
                            set_cell_fill(cell, "F4F8F6")
                doc.add_paragraph()
            continue
        if line.startswith("```bash") or line.startswith("```"):
            language = line[3:].strip()
            code_lines = []
            i += 1
            while i < len(lines) and not lines[i].startswith("```"):
                code_lines.append(lines[i])
                i += 1
            p = doc.add_paragraph()
            p.paragraph_format.left_indent = Cm(.35)
            p.paragraph_format.right_indent = Cm(.35)
            p.paragraph_format.space_before = Pt(4)
            p.paragraph_format.space_after = Pt(8)
            run = p.add_run("\n".join(code_lines))
            run.font.name = "Menlo"
            run.font.size = Pt(8.5)
            run.font.color.rgb = RGBColor.from_string(INK)
            pPr = p._p.get_or_add_pPr()
            shd = OxmlElement("w:shd")
            shd.set(qn("w:fill"), "F1F5F3")
            pPr.append(shd)
            i += 1
            continue
        if line.startswith("- ") or re.match(r"\d+\. ", line):
            numbered = bool(re.match(r"\d+\. ", line))
            content = re.sub(r"^\d+\. |^- ", "", line)
            p = doc.add_paragraph(style="List Number" if numbered else "List Bullet")
            add_inline(p, content)
            i += 1
            continue
        if line.startswith("> "):
            p = doc.add_paragraph()
            p.paragraph_format.left_indent = Cm(.45)
            p.paragraph_format.right_indent = Cm(.35)
            add_inline(p, line[2:])
            for run in p.runs:
                run.italic = True
                run.font.color.rgb = RGBColor.from_string(BLUE)
            i += 1
            continue
        if not line.strip():
            i += 1
            continue
        p = doc.add_paragraph()
        add_inline(p, line)
        i += 1

    doc.core_properties.title = "统计审评 AI PoC 项目流程讲解与详细使用指南"
    doc.core_properties.subject = "统计审评工作台项目流程、真实材料审阅与合成演示操作"
    doc.core_properties.author = "统计审评 PoC 项目组"
    doc.save(out_path)


def font(size: int):
    paths = [
        "/System/Library/Fonts/PingFang.ttc",
        "/System/Library/Fonts/Hiragino Sans GB.ttc",
        "/System/Library/Fonts/STHeiti Medium.ttc",
        "/Library/Fonts/Arial Unicode.ttf",
    ]
    for path in paths:
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def draw_flow_png(out_path: Path):
    width, height = 1920, 1180
    image = Image.new("RGB", (width, height), "#FFFFFF")
    draw = ImageDraw.Draw(image)
    title_font, sub_font = font(42), font(24)
    card_title, body_font, note_font = font(25), font(20), font(18)
    draw.text((72, 42), "统计审评 AI PoC 项目完整流程", font=title_font, fill=f"#{INK}")
    draw.text((74, 102), "真实研究审阅与合成敏感性分析演示分开运行，所有统计口径由人员确认", font=sub_font, fill=f"#{MUTED}")
    draw.line((72, 152, width - 72, 152), fill=f"#{LINE}", width=3)

    def rounded(x, y, w, h, fill, outline, radius=18, line_width=3):
        draw.rounded_rectangle((x, y, x + w, y + h), radius, fill=fill, outline=outline, width=line_width)

    def card(x, y, w, h, heading, body, kind="green"):
        if kind == "amber":
            bg, stroke, heading_color = f"#{CREAM}", f"#{AMBER}", f"#{AMBER}"
        elif kind == "blue":
            bg, stroke, heading_color = f"#{BLUE_PALE}", f"#{BLUE}", f"#{BLUE}"
        else:
            bg, stroke, heading_color = f"#{PALE}", f"#{GREEN}", f"#{GREEN}"
        rounded(x, y, w, h, bg, stroke)
        draw.text((x + 20, y + 18), heading, font=card_title, fill=heading_color)
        lines = body.split("\n")
        for idx, item in enumerate(lines):
            draw.text((x + 20, y + 58 + idx * 30), item, font=body_font, fill=f"#{INK}")

    def arrow(x1, y1, x2, y2, color=f"#{GREEN}", dashed=False):
        draw.line((x1, y1, x2, y2), fill=color, width=4)
        import math
        angle = math.atan2(y2 - y1, x2 - x1)
        size = 14
        left = (x2 - size * math.cos(angle - .55), y2 - size * math.sin(angle - .55))
        right = (x2 - size * math.cos(angle + .55), y2 - size * math.sin(angle + .55))
        draw.polygon([(x2, y2), left, right], fill=color)

    draw.text((74, 178), "A  真实研究材料审阅路径", font=card_title, fill=f"#{GREEN}")
    x_positions = [70, 380, 690, 1000, 1310, 1620]
    headings = ["1 材料登记", "2 本机解析", "3 证据与风险", "4 人工确认", "5 生成候选", "6 中心验证"]
    bodies = [
        "define.xml / SAP\n申请人 SAS / TFL",
        "数据集变量\n规则与 SAS 步骤",
        "来源图 / 待核项\n程序风险线索",
        "规则 / 字段映射\n口径与范围",
        "有限 SAS 复核\n代码版本与哈希",
        "获批 SAS 执行\nLog / 结果比对",
    ]
    for idx, x in enumerate(x_positions):
        card(x, 225, 250, 165, headings[idx], bodies[idx], "amber" if idx in (3, 5) else "green")
        if idx < len(x_positions) - 1:
            arrow(x + 255, 308, x_positions[idx + 1] - 8, 308)
    card(515, 420, 840, 115, "可选 Agent / 大模型辅助", "本地工具整理证据；经授权后模型只接收选定的 SAP/SAS 片段，输出仍需人工核验", "blue")
    arrow(815, 420, 815, 397, color=f"#{BLUE}", dashed=True)
    arrow(1045, 420, 1045, 397, color=f"#{BLUE}", dashed=True)
    draw.text((74, 565), "真实研究中心执行与最终结果核对需医院批准环境；当前本机 PoC 不接收患者数据、不执行 SAS。", font=note_font, fill=f"#{AMBER}")

    draw.line((72, 615, width - 72, 615), fill=f"#{LINE}", width=2)
    draw.text((74, 640), "B  独立的合成 ORR 敏感性分析演示路径", font=card_title, fill=f"#{BLUE}")
    demo_x = [105, 560, 1015, 1470]
    demo_head = ["1 上传演示包", "2 确认规则与映射", "3 本机 Python 计算", "4 查看结果与代码"]
    demo_body = [
        "配套 01–06 材料\n加固定 07 虚构 CSV",
        "binary / ADSL\nFASFL、TRTA、RESP",
        "主要 ORR +\n三种方案对照",
        "ORR 表格 / CI\n三份 SAS 候选",
    ]
    for idx, x in enumerate(demo_x):
        card(x, 695, 350, 160, demo_head[idx], demo_body[idx], "blue")
        if idx < len(demo_x) - 1:
            arrow(x + 355, 775, demo_x[idx + 1] - 8, 775, color=f"#{BLUE}")
    rounded(205, 910, 1510, 175, f"#{CREAM}", f"#{AMBER}")
    draw.text((235, 935), "演示边界", font=card_title, fill=f"#{AMBER}")
    draw.text((235, 985), "仅虚构数据；必须在独立临时工作区使用，不能混入真实研究材料。", font=body_font, fill=f"#{INK}")
    draw.text((235, 1025), "中心验证结果由本机 Python 计算；三份 SAS 只是候选，未在 SAS 编译、执行或独立验证。", font=body_font, fill=f"#{INK}")
    image.save(out_path, dpi=(180, 180))


def create_svg(out_path: Path):
    import html

    svg = ['''<svg xmlns="http://www.w3.org/2000/svg" width="1920" height="1180" viewBox="0 0 1920 1180" role="img" aria-label="统计审评 AI PoC 项目完整流程图">
<title>统计审评 AI PoC 项目完整流程图</title>
<defs>
  <marker id="arrow-green" markerWidth="12" markerHeight="12" refX="10" refY="6" orient="auto"><path d="M1 1 L10 6 L1 11 Z" fill="#176451"/></marker>
  <marker id="arrow-blue" markerWidth="12" markerHeight="12" refX="10" refY="6" orient="auto"><path d="M1 1 L10 6 L1 11 Z" fill="#3A657C"/></marker>
</defs>
<rect width="1920" height="1180" fill="#FFFFFF"/>
<g font-family="PingFang SC,Microsoft YaHei,Arial,sans-serif">''']

    def rect(x, y, w, h, fill, stroke, radius=18, sw=3):
        svg.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{radius}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"/>')

    def txt(x, y, value, size, color, weight=400):
        svg.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" fill="{color}">{html.escape(value)}</text>')

    def path(d, color, marker, dash=False, width=4):
        dash_attr = ' stroke-dasharray="10 8"' if dash else ""
        svg.append(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{width}" marker-end="url(#{marker})"{dash_attr}/>')

    def card(x, y, w, h, heading, lines, kind="green"):
        if kind == "amber":
            bg, stroke, title = "#FFF5E2", "#A66D1D", "#A66D1D"
        elif kind == "blue":
            bg, stroke, title = "#EDF4F8", "#3A657C", "#3A657C"
        else:
            bg, stroke, title = "#EFF6F2", "#176451", "#176451"
        rect(x, y, w, h, bg, stroke)
        txt(x + 20, y + 42, heading, 26, title, 600)
        for index, line in enumerate(lines):
            txt(x + 20, y + 82 + index * 30, line, 20, "#233C36")

    txt(72, 90, "统计审评 AI PoC 项目完整流程", 42, "#233C36", 700)
    txt(74, 130, "真实研究审阅与合成敏感性分析演示分开运行，所有统计口径由人员确认", 24, "#657A72")
    svg.append('<line x1="72" y1="152" x2="1848" y2="152" stroke="#CADBD3" stroke-width="3"/>')
    txt(74, 210, "A 真实研究材料审阅路径", 25, "#176451", 600)
    xs = [70, 380, 690, 1000, 1310, 1620]
    heads = ["1 材料登记", "2 本机解析", "3 证据与风险", "4 人工确认", "5 生成候选", "6 中心验证"]
    bodies = [
        ["define.xml / SAP", "申请人 SAS / TFL"],
        ["数据集变量", "规则与 SAS 步骤"],
        ["来源图 / 待核项", "程序风险线索"],
        ["规则 / 字段映射", "口径与范围"],
        ["有限 SAS 复核", "代码版本与哈希"],
        ["获批 SAS 执行", "Log / 结果比对"],
    ]
    for index, x in enumerate(xs):
        card(x, 225, 250, 165, heads[index], bodies[index], "amber" if index in (3, 5) else "green")
        if index < len(xs) - 1:
            path(f"M{x + 255} 308 H{xs[index + 1] - 8}", "#176451", "arrow-green")
    card(515, 420, 840, 115, "可选 Agent / 大模型辅助", ["本地工具整理证据；经授权后模型只接收选定的 SAP/SAS 片段，输出仍需人工核验"], "blue")
    path("M815 420 V397", "#3A657C", "arrow-blue", dash=True)
    path("M1045 420 V397", "#3A657C", "arrow-blue", dash=True)
    txt(74, 580, "真实研究中心执行与最终结果核对需医院批准环境；当前本机 PoC 不接收患者数据、不执行 SAS。", 18, "#A66D1D")
    svg.append('<line x1="72" y1="615" x2="1848" y2="615" stroke="#CADBD3" stroke-width="2"/>')
    txt(74, 675, "B 独立的合成 ORR 敏感性分析演示路径", 25, "#3A657C", 600)
    demo_x = [105, 560, 1015, 1470]
    demo_head = ["1 上传演示包", "2 确认规则与映射", "3 本机 Python 计算", "4 查看结果与代码"]
    demo_body = [
        ["配套 01–06 材料", "加固定 07 虚构 CSV"],
        ["binary / ADSL", "FASFL、TRTA、RESP"],
        ["主要 ORR +", "三种方案对照"],
        ["ORR 表格 / CI", "三份 SAS 候选"],
    ]
    for index, x in enumerate(demo_x):
        card(x, 695, 350, 160, demo_head[index], demo_body[index], "blue")
        if index < 3:
            path(f"M{x + 355} 775 H{demo_x[index + 1] - 8}", "#3A657C", "arrow-blue")
    rect(205, 910, 1510, 175, "#FFF5E2", "#A66D1D")
    txt(235, 955, "演示边界", 26, "#A66D1D", 600)
    txt(235, 1005, "仅虚构数据；必须在独立临时工作区使用，不能混入真实研究材料。", 20, "#233C36")
    txt(235, 1045, "中心验证结果由本机 Python 计算；三份 SAS 只是候选，未在 SAS 编译、执行或独立验证。", 20, "#233C36")
    svg.extend(["</g>", "</svg>"])
    out_path.write_text("\n".join(svg), encoding="utf-8")


def add_shape(slide, x, y, w, h, text, fill=PALE, stroke=GREEN, font_size=13, color=INK, bold=False, shape_type=MSO_SHAPE.ROUNDED_RECTANGLE):
    shape = slide.shapes.add_shape(shape_type, PptInches(x), PptInches(y), PptInches(w), PptInches(h))
    shape.fill.solid()
    shape.fill.fore_color.rgb = PptRGB.from_string(fill)
    shape.line.color.rgb = PptRGB.from_string(stroke)
    shape.line.width = PptPt(1.3)
    shape.text_frame.clear()
    shape.text_frame.word_wrap = True
    shape.text_frame.vertical_anchor = MSO_ANCHOR.MIDDLE
    shape.text_frame.margin_left = PptInches(.12)
    shape.text_frame.margin_right = PptInches(.12)
    shape.text_frame.margin_top = PptInches(.06)
    shape.text_frame.margin_bottom = PptInches(.06)
    for i, line in enumerate(text.split("\n")):
        p = shape.text_frame.paragraphs[0] if i == 0 else shape.text_frame.add_paragraph()
        p.text = line
        p.alignment = PP_ALIGN.CENTER
        p.space_after = PptPt(0)
        for run in p.runs:
            run.font.name = "PingFang SC"
            run.font.size = PptPt(font_size if i else font_size + .5)
            run.font.bold = bold or i == 0
            run.font.color.rgb = PptRGB.from_string(color if i == 0 else INK)
            rpr = run._r.get_or_add_rPr()
            ea = PptElement("a:ea")
            ea.set("typeface", "PingFang SC")
            rpr.append(ea)
    return shape


def add_text(slide, x, y, w, h, text, size=16, color=INK, bold=False, align=PP_ALIGN.LEFT):
    shape = slide.shapes.add_textbox(PptInches(x), PptInches(y), PptInches(w), PptInches(h))
    tf = shape.text_frame
    tf.clear()
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    for idx, line in enumerate(text.split("\n")):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.text = line
        p.alignment = align
        p.space_after = PptPt(4)
        for run in p.runs:
            run.font.name = "PingFang SC"
            run.font.size = PptPt(size)
            run.font.bold = bold
            run.font.color.rgb = PptRGB.from_string(color)
            ea = PptElement("a:ea")
            ea.set("typeface", "PingFang SC")
            run._r.get_or_add_rPr().append(ea)
    return shape


def connector(slide, x1, y1, x2, y2, color=GREEN, dashed=False):
    line = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, PptInches(x1), PptInches(y1), PptInches(x2), PptInches(y2))
    line.line.color.rgb = PptRGB.from_string(color)
    line.line.width = PptPt(1.8)
    if dashed:
        from pptx.enum.dml import MSO_LINE_DASH_STYLE
        line.line.dash_style = MSO_LINE_DASH_STYLE.DASH
    ln = line._element.spPr.find("{http://schemas.openxmlformats.org/drawingml/2006/main}ln")
    head = PptElement("a:tailEnd")
    head.set("type", "triangle")
    head.set("w", "sm")
    head.set("len", "sm")
    ln.append(head)
    return line


def slide_base(prs, title, subtitle):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    bg = slide.background.fill
    bg.solid()
    bg.fore_color.rgb = PptRGB.from_string(WHITE)
    add_text(slide, .55, .25, 12.2, .45, title, 25, GREEN, True)
    add_text(slide, .58, .82, 12.1, .38, subtitle, 11, MUTED)
    rule = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, PptInches(.58), PptInches(1.27), PptInches(12.15), PptInches(.015))
    rule.fill.solid(); rule.fill.fore_color.rgb = PptRGB.from_string(LINE)
    rule.line.fill.background()
    return slide


def make_pptx(out_path: Path, flow_png: Path):
    prs = Presentation()
    prs.slide_width = PptInches(13.333)
    prs.slide_height = PptInches(7.5)
    prs.core_properties.title = "统计审评 AI PoC 项目流程汇报"
    prs.core_properties.subject = "项目目标、工作流程、真实材料使用与合成敏感性演示"
    prs.core_properties.author = "统计审评 PoC 项目组"

    # Slide 1: project purpose
    slide = slide_base(prs, "统计审评 AI PoC 项目流程讲解", "汇报重点：材料如何串联、Agent/AI 在哪里辅助、哪些结果已形成、哪些仍需中心验证")
    add_shape(slide, .75, 1.65, 3.75, 1.35, "研究规定\n方案 / SAP / 终点 / 分母", PALE, GREEN, 16, bold=True)
    add_shape(slide, 4.8, 1.65, 3.75, 1.35, "数据定义\ndefine.xml / ADaM 字段 / 来源", BLUE_PALE, BLUE, 16, bold=True)
    add_shape(slide, 8.85, 1.65, 3.75, 1.35, "申请人实现\n SAS 步骤 / 宏依赖 / TFL", CREAM, AMBER, 16, bold=True)
    for x in (4.52, 8.57):
        connector(slide, x, 2.32, x + .25, 2.32, color=MUTED)
    add_shape(slide, 1.1, 3.55, 11.1, 1.25, "智航工作台把三类证据放在同一审阅线上\n显示可追溯的规则候选、变量关系、程序步骤、风险和待确认问题", "F5F8F6", GREEN, 17, bold=True)
    add_text(slide, 1.15, 5.25, 11, .95, "目标不是让模型代替审评员，而是减少来回找材料的工作，让判断依据、程序版本和未决问题更容易复查。\n统计口径由人员确认；真实 SAS 执行和最终数值核对需要获批计算环境。", 17, INK)
    add_text(slide, .75, 6.75, 11.9, .28, "本地 PoC 地址  http://127.0.0.1:8766/", 10, MUTED)

    # Slide 2: editable overview flow diagram
    slide = slide_base(prs, "完整流程：真实研究审阅与合成演示分开", "上方为真实研究材料审阅；下方为独立虚构数据演示。两条任务不可混合")
    add_text(slide, .65, 1.43, 12, .3, "A 真实研究：资料 → 规则/程序核对 → 候选 → 中心验证", 15, GREEN, True)
    xs = [.6, 2.72, 4.84, 6.96, 9.08, 11.2]
    heads = ["1 材料登记", "2 本机解析", "3 证据与风险", "4 人工确认", "5 生成候选", "6 中心验证"]
    bodies = ["define / SAP\n申请人 SAS", "字段、规则\n程序步骤", "来源图、待核\n代码线索", "规则、映射\n分析范围", "有限 SAS\n快照与哈希", "SAS / Log\n结果复核"]
    for i, x in enumerate(xs):
        kind = "amber" if i in (3, 5) else "green"
        add_shape(slide, x, 1.86, 1.55, 1.12, heads[i] + "\n" + bodies[i], CREAM if kind == "amber" else PALE, AMBER if kind == "amber" else GREEN, 10.5, bold=True)
        if i < len(xs) - 1:
            connector(slide, x + 1.57, 2.42, xs[i + 1] - .05, 2.42, color=GREEN)
    add_shape(slide, 4.2, 3.18, 4.95, .7, "可选 Agent / 大模型\n只处理获准材料；结果须回查原文", BLUE_PALE, BLUE, 11.5, bold=True)
    connector(slide, 5.35, 3.18, 5.35, 3.02, color=BLUE, dashed=True)
    connector(slide, 7.95, 3.18, 7.95, 3.02, color=BLUE, dashed=True)
    add_text(slide, .75, 3.96, 11.8, .32, "真实中心执行需医院获批的 SAS 环境、授权数据、宏/配置、Log 和独立复核。当前本机 PoC 不执行 SAS。", 10.5, AMBER)
    add_text(slide, .65, 4.45, 12, .3, "B 合成演示：仅在独立临时工作区使用固定演示材料和虚构 CSV", 15, BLUE, True)
    demo_x = [.9, 4.0, 7.1, 10.2]
    demo = [
        "上传 01–06\n+ 07 虚构 CSV",
        "确认规则和映射\nbinary / ADSL / FASFL",
        "本机 Python\n主要 ORR + 3 方案",
        "看结果表和代码\n候选 SAS 未运行",
    ]
    for i, x in enumerate(demo_x):
        add_shape(slide, x, 4.9, 2.2, 1.0, demo[i], BLUE_PALE, BLUE, 11.5, bold=True)
        if i < 3:
            connector(slide, x + 2.22, 5.4, demo_x[i + 1] - .07, 5.4, color=BLUE)
    add_shape(slide, 1.2, 6.15, 10.9, .62, "结果是虚构数据的本地 Python 计算，不是实际研究结果，也不是 SAS 执行结果。请勿与真实材料混用。", CREAM, AMBER, 11, bold=True)

    # Slide 3: screen-by-screen instructions
    slide = slide_base(prs, "工作台怎么操作：按页面顺序走", "左侧入口在原智航工作台中组织为资料、规则、程序、中心验证")
    items = [
        ("1 资料与来源", "上传 define.xml、SAP、申请人 SAS；\n核对角色、确认无患者记录后解析。", "截图：材料清单、角色、解析按钮"),
        ("2 规则审阅", "回看原文和页码并确认适用口径；\n选任务、材料并运行才会调用模型。", "截图：规则原文、Agent/模型状态"),
        ("3 衍生关系/程序解读", "看来源图、待核项和 SAS 行号；\n检查步骤、风险及外部依赖。", "截图：关系图、证据定位、代码线索"),
        ("4 代码工作台", "选择分析方式、任务、数据集/字段；\n选已核规则并确认范围后生成候选。", "截图：字段映射、规则、代码哈希"),
        ("5 中心验证", "真实研究看执行待办；合成演示\n上传 CSV 后看 ORR 表和三份候选。", "截图：真实待办或合成结果表"),
    ]
    y = 1.55
    for title, body, shot in items:
        add_shape(slide, .75, y, 2.3, .76, title, PALE, GREEN, 13, bold=True)
        add_shape(slide, 3.3, y, 6.25, .76, body, "F7F9F8", LINE, 10.5)
        add_shape(slide, 9.8, y, 2.75, .76, shot, CREAM, AMBER, 10)
        y += 1.04
    add_text(slide, .8, 6.85, 11.8, .25, "浏览器刷新会清空本轮文件选择与确认状态；演示时保持同一标签页。", 10, MUTED)

    # Slide 4: AI and evidence handling
    slide = slide_base(prs, "Agent 与大模型：辅助阅读，不替代审评", "普通解析在本地完成。模型只有在操作者明确选择并提交时才会收到材料")
    add_shape(slide, .8, 1.6, 3.65, 1.25, "本地工具\nXML / PDF / SAS 解析\n风险扫描、变量提示", PALE, GREEN, 13, bold=True)
    add_shape(slide, 4.85, 1.6, 3.65, 1.25, "业务编排 Agent\n按任务调用工具\n汇总证据、缺项和待确认问题", BLUE_PALE, BLUE, 13, bold=True)
    add_shape(slide, 8.9, 1.6, 3.65, 1.25, "可选大模型\n规则提取 / SAS 解释\n规则与程序对照", CREAM, AMBER, 13, bold=True)
    connector(slide, 4.47, 2.22, 4.78, 2.22, GREEN)
    connector(slide, 8.52, 2.22, 8.82, 2.22, BLUE, dashed=True)
    add_text(slide, .95, 3.25, 11.4, .35, "实际调用的操作顺序", 16, GREEN, True)
    ops = ["选择复核任务", "勾选启用模型", "选获准材料", "运行 Agent", "看状态/编号/引文", "人工回查并处置"]
    for i, item in enumerate(ops):
        x = .8 + i * 2.02
        add_shape(slide, x, 3.8, 1.65, .73, item, PALE, GREEN, 11, bold=True)
        if i < len(ops) - 1:
            connector(slide, x + 1.67, 4.17, x + 1.95, 4.17, MUTED)
    add_shape(slide, 1.0, 5.0, 11.3, 1.0, "证据要求：看 HTTP 成功状态和服务请求编号；检查材料清单与引文匹配；未匹配引文或模型判断不能直接作为规则结论。", "F7F9F8", LINE, 13, bold=True)
    add_text(slide, 1.0, 6.35, 11.3, .55, "不发送患者级数据、真实 TFL 或 SAS Log。API Key 仅放服务端 `.env`，不放浏览器代码或汇报材料。", 12, AMBER, True)

    # Slide 5: sensitivity demo results
    slide = slide_base(prs, "敏感性分析演示：比较标准/人群变化的影响", "中心验证里的“合成数据敏感性分析”结果表；只用于展示工作流和结果解释")
    add_text(slide, .75, 1.45, 11.9, .55, "固定虚构数据：8 人 FAS，其中 6 人属于演示的 IRC 疗效可评价集；CR/PR 为应答，NE/缺失留在分母。", 12, INK)
    table_data = [
        ["分析", "标准 / 人群", "应答/分母", "ORR", "95% 精确 CI"],
        ["主要分析", "Cheson 2007 / FAS", "3 / 8", "37.5%", "8.5%–75.5%"],
        ["敏感性 1", "Lugano 2014 / FAS", "4 / 8", "50.0%", "15.7%–84.3%"],
        ["敏感性 2", "Cheson 2007 / IRC 可评价集", "3 / 6", "50.0%", "11.8%–88.2%"],
        ["敏感性 3", "Lugano 2014 / IRC 可评价集", "4 / 6", "66.7%", "22.3%–95.7%"],
    ]
    rows, cols = len(table_data), len(table_data[0])
    table = slide.shapes.add_table(rows, cols, PptInches(.75), PptInches(2.15), PptInches(11.85), PptInches(2.55)).table
    widths = [2.0, 4.1, 1.8, 1.5, 2.45]
    for col, w in enumerate(widths):
        table.columns[col].width = PptInches(w)
    for r in range(rows):
        for c in range(cols):
            cell = table.cell(r, c)
            cell.text = table_data[r][c]
            cell.fill.solid()
            cell.fill.fore_color.rgb = PptRGB.from_string(GREEN if r == 0 else ("F4F8F6" if r % 2 == 0 else WHITE))
            cell.margin_left = PptInches(.08)
            cell.margin_right = PptInches(.08)
            cell.margin_top = PptInches(.06)
            cell.margin_bottom = PptInches(.04)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            for p in cell.text_frame.paragraphs:
                p.alignment = PP_ALIGN.CENTER if c > 1 else PP_ALIGN.LEFT
                for run in p.runs:
                    run.font.name = "PingFang SC"
                    run.font.size = PptPt(11.5 if r else 11)
                    run.font.bold = r == 0 or c == 3
                    run.font.color.rgb = PptRGB.from_string(WHITE if r == 0 else INK)
    add_shape(slide, .9, 5.05, 11.55, .83, "示例讲法：主要分析 3/8 = 37.5%；敏感性 1 改用 Lugano 2014 后为 4/8 = 50.0%，增加 12.5 个百分点。", PALE, GREEN, 12.5, bold=True)
    add_shape(slide, .9, 6.05, 11.55, .75, "边界：Python 本机计算，虚构 CSV；SAS 候选未编译、运行或独立验证。不能称为真实研究结论或 SAS 复算结果。", CREAM, AMBER, 11.5, bold=True)

    prs.save(out_path)


def main():
    DOCS.mkdir(exist_ok=True)
    markdown_path = DOCS / f"{OUT_STEM}.md"
    docx_path = DOCS / f"{OUT_STEM}.docx"
    flow_png = DOCS / f"{FLOW_STEM}.png"
    flow_svg = DOCS / f"{FLOW_STEM}.svg"
    flow_mmd = DOCS / f"{FLOW_STEM}.mmd"
    pptx_path = DOCS / f"{PPT_STEM}.pptx"
    markdown_path.write_text(MARKDOWN, encoding="utf-8")
    draw_flow_png(flow_png)
    create_svg(flow_svg)
    flow_mmd.write_text(MARKDOWN.split("```mermaid\n", 1)[1].split("\n```", 1)[0] + "\n", encoding="utf-8")
    make_docx(markdown_path, flow_png, docx_path)
    make_pptx(pptx_path, flow_png)
    package = DOCS / f"{OUT_STEM}.zip"
    with zipfile.ZipFile(package, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in (markdown_path, docx_path, flow_png, flow_svg, flow_mmd, pptx_path):
            archive.write(path, arcname=path.name)
    print("Created:")
    for path in (markdown_path, docx_path, flow_png, flow_svg, flow_mmd, pptx_path, package):
        print(path)


if __name__ == "__main__":
    main()
