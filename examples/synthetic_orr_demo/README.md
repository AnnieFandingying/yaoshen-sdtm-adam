# 合成 ORR 敏感性分析演示

这是一个独立、可运行的教学演示，用 8 条完全虚构的响应记录展示“改变分析人群或评估标准后，重新计算 ORR”的过程。它不连接智航工作台，不使用真实研究数据，不调用大模型，也不运行 SAS。

## 运行

从 `统计审评PoC` 项目目录执行：

```bash
.venv/bin/python examples/synthetic_orr_demo/run_synthetic_orr_sensitivity.py
```

运行后打开 `examples/synthetic_orr_demo/output/synthetic_orr_sensitivity_report.html` 查看结果，也可以查看同目录的 CSV 和 Markdown 报告。

## 演示假设

- FAS 有 8 名虚构受试者，其中 6 名属于演示用 IRC 疗效可评价集。
- CR 或 PR 记为应答。NE 和缺失在本演示中不算应答，FAS 分母仍包括相应受试者。
- 主要分析固定为 IRC / Cheson 2007 / FAS。
- 三项敏感性分析按研究 SAP 的文字组合调整标准和/或人群。
- 使用二项分布反演计算双侧 95% Clopper–Pearson 精确区间。

这些假设只为演示编程逻辑。疗效可评价集定义、缺失处理、BOR 选择及实际字段口径必须按真实研究的完整方案与 SAP 确认。

## 与工作台的关系

智航工作台目前只显示 SAP 识别出的方案候选和材料准备状态，没有接入三方案程序生成，也不执行 SAS。这个独立演示让你看到计算结果如何随分析人群和评估标准改变。不要把 `synthetic_subject_bor.csv` 上传到工作台，也不要把演示结果作为真实研究结论。
