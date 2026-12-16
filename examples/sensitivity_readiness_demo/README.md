# 敏感性分析前置检查合成材料

本目录材料仅用于演示智航工作台的资料上传、敏感性分析准备检查和候选方案显示。所有内容均为虚构示例，不代表医院真实研究的 SAP、数据定义或程序。目录中没有受试者记录，也没有统计结果。

## 网页上传对应关系

在“资料与证据”页面上传以下文件：

| 上传框 | 文件 |
| --- | --- |
| ② ADaM define.xml | `synthetic_adam_define.xml` |
| ③ SAP / 规则材料 | `synthetic_sap_sensitivity_rules.txt` |
| ⑤ 主要结果分析 SAS | `synthetic_primary_orr_analysis.sas` |
| ⑥ TFL / 表壳说明 | `synthetic_tfl_shell.txt` |

① SDTM define.xml、④ 申请人 SAS 源码可留空。若要同时演示 SDTM→ADaM 来源关系，可另加 `examples/synthetic/define_sdtm.xml` 和 `examples/synthetic/define_adam_from_sdtm.xml`，但不要与本目录定义混成一个研究版本。

上传后勾选页面的数据材料确认项，点击“解析目前已上传材料”，再进入“中心验证”点击“重新检查前置材料”。预期 SAP、ADaM 定义、主要 ORR 程序、TFL 和方案候选会显示已找到或待专家确认。中心执行仍显示未完成。

## 重要边界

- 当前页面只做材料存在性和字段名称前置检查，不会读取或执行受试者数据。
- 当前敏感性分析三变体生成器尚未接入工作台。这组材料不能让网页生成三份研究程序。
- `synthetic_primary_orr_analysis.sas` 是供前置检查和程序来源查看的示意源码。它带有待确认项，不能直接用于 SAS 分析。
- `synthetic_tfl_shell.txt` 是空白输出规格，不含任何患者结果。
- 不要将真实受试者级 ADaM 数据、真实结果表或实际临床 TFL 上传到本地 PoC。
