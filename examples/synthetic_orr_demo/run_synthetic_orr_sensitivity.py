#!/usr/bin/env python3
"""Calculate a small, fully synthetic ORR example for teaching purposes.

This script is independent of the Zhihang web UI and contains no clinical data.
It calculates the primary analysis and the three analysis combinations stated
in the supplied study SAP using a tiny invented response table.
"""

from __future__ import annotations

import csv
import html
import math
from pathlib import Path


ROOT = Path(__file__).resolve().parent
INPUT_FILE = ROOT / "synthetic_subject_bor.csv"
OUTPUT_DIR = ROOT / "output"
ALPHA = 0.05
RESPONDERS = {"CR", "PR"}

ANALYSES = [
    {
        "key": "primary",
        "label": "主要分析",
        "population": "FAS",
        "population_column": "fas_flag",
        "criteria": "Cheson 2007",
        "response_column": "cheson2007_bor",
    },
    {
        "key": "sensitivity_1",
        "label": "敏感性分析 1",
        "population": "FAS",
        "population_column": "fas_flag",
        "criteria": "Lugano 2014",
        "response_column": "lugano2014_bor",
    },
    {
        "key": "sensitivity_2",
        "label": "敏感性分析 2",
        "population": "IRC 疗效可评价集",
        "population_column": "irc_efficacy_evaluable_flag",
        "criteria": "Cheson 2007",
        "response_column": "cheson2007_bor",
    },
    {
        "key": "sensitivity_3",
        "label": "敏感性分析 3",
        "population": "IRC 疗效可评价集",
        "population_column": "irc_efficacy_evaluable_flag",
        "criteria": "Lugano 2014",
        "response_column": "lugano2014_bor",
    },
]


def binomial_upper_tail(n: int, k: int, probability: float) -> float:
    """Return P(X >= k) for X ~ Binomial(n, probability)."""
    return sum(
        math.comb(n, value)
        * probability**value
        * (1 - probability) ** (n - value)
        for value in range(k, n + 1)
    )


def binomial_lower_tail(n: int, k: int, probability: float) -> float:
    """Return P(X <= k) for X ~ Binomial(n, probability)."""
    return sum(
        math.comb(n, value)
        * probability**value
        * (1 - probability) ** (n - value)
        for value in range(0, k + 1)
    )


def bisect_monotone(function, target: float, increasing: bool) -> float:
    low, high = 0.0, 1.0
    for _ in range(100):
        middle = (low + high) / 2
        value = function(middle)
        if (value < target) == increasing:
            low = middle
        else:
            high = middle
    return (low + high) / 2


def clopper_pearson_interval(responders: int, denominator: int) -> tuple[float, float]:
    """Two-sided exact Clopper-Pearson interval, computed by binomial inversion."""
    if denominator <= 0:
        raise ValueError("ORR 分母必须大于 0")
    if not 0 <= responders <= denominator:
        raise ValueError("应答人数必须处于 0 与分母之间")

    tail_probability = ALPHA / 2
    lower = (
        0.0
        if responders == 0
        else bisect_monotone(
            lambda probability: binomial_upper_tail(denominator, responders, probability),
            tail_probability,
            increasing=True,
        )
    )
    upper = (
        1.0
        if responders == denominator
        else bisect_monotone(
            lambda probability: binomial_lower_tail(denominator, responders, probability),
            tail_probability,
            increasing=False,
        )
    )
    return lower, upper


def read_subjects() -> list[dict[str, str]]:
    with INPUT_FILE.open(encoding="utf-8-sig", newline="") as source:
        subjects = list(csv.DictReader(source))
    if not subjects:
        raise ValueError("合成数据文件没有记录")
    subject_ids = [row["synthetic_subject_id"] for row in subjects]
    if len(subject_ids) != len(set(subject_ids)):
        raise ValueError("合成受试者编号重复")
    return subjects


def calculate(subjects: list[dict[str, str]]) -> list[dict[str, object]]:
    results: list[dict[str, object]] = []
    primary_result: dict[str, object] | None = None

    for analysis in ANALYSES:
        included = [
            row for row in subjects if row[analysis["population_column"]] == "Y"
        ]
        denominator = len(included)
        responses = [row[analysis["response_column"]].upper() for row in included]
        responder_count = sum(response in RESPONDERS for response in responses)
        lower, upper = clopper_pearson_interval(responder_count, denominator)
        result: dict[str, object] = {
            "analysis": analysis["label"],
            "population": analysis["population"],
            "criteria": analysis["criteria"],
            "responders": responder_count,
            "denominator": denominator,
            "orr_percent": responder_count / denominator * 100,
            "ci_lower_percent": lower * 100,
            "ci_upper_percent": upper * 100,
            "cr": responses.count("CR"),
            "pr": responses.count("PR"),
            "sd": responses.count("SD"),
            "pd": responses.count("PD"),
            "ne": responses.count("NE"),
            "missing": responses.count("MISSING"),
        }
        if primary_result is not None:
            result["difference_from_primary_pp"] = (
                float(result["orr_percent"]) - float(primary_result["orr_percent"])
            )
            result["ci_overlaps_primary"] = (
                float(result["ci_lower_percent"]) <= float(primary_result["ci_upper_percent"])
                and float(primary_result["ci_lower_percent"]) <= float(result["ci_upper_percent"])
            )
        else:
            result["difference_from_primary_pp"] = 0.0
            result["ci_overlaps_primary"] = True
            primary_result = result
        results.append(result)
    return results


def write_csv(results: list[dict[str, object]]) -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    fields = list(results[0].keys())
    with (OUTPUT_DIR / "synthetic_orr_sensitivity_results.csv").open(
        "w", encoding="utf-8-sig", newline=""
    ) as destination:
        writer = csv.DictWriter(destination, fieldnames=fields)
        writer.writeheader()
        writer.writerows(results)


def write_markdown(results: list[dict[str, object]]) -> None:
    lines = [
        "# 合成 ORR 敏感性分析演示结果",
        "",
        "> 本结果由虚构的 8 条合成记录计算，仅用于说明改变评估标准或分析人群后如何重新计算。它不是医院研究结果、不是平台的 SAS 执行结果，也不能用于临床或监管决策。",
        "",
        "## 计算结果",
        "",
        "| 分析 | 评估标准 | 分析人群 | 应答数 / 分母 | ORR | 双侧 95% Clopper–Pearson CI | 与主要分析相差 | CI 是否重叠 |",
        "| --- | --- | --- | ---: | ---: | ---: | ---: | --- |",
    ]
    for result in results:
        interval = f"{result['ci_lower_percent']:.1f}%–{result['ci_upper_percent']:.1f}%"
        difference = f"{result['difference_from_primary_pp']:+.1f} 个百分点"
        overlap = "是" if result["ci_overlaps_primary"] else "否"
        lines.append(
            f"| {result['analysis']} | {result['criteria']} | {result['population']} | "
            f"{result['responders']} / {result['denominator']} | {result['orr_percent']:.1f}% | "
            f"{interval} | {difference} | {overlap} |"
        )
    lines.extend(
        [
            "",
            "## 结果如何得到",
            "",
            "- 本例虚构 8 名 FAS 受试者，其中 6 名被标记为 IRC 疗效可评价集。该标记仅为演示假设。",
            "- CR 或 PR 计为应答。NE 和无评估记录在本示例中不计为应答，但按 FAS 口径仍留在 FAS 分母内。真实规则须以获批 SAP 确认为准。",
            "- 主要分析固定为 IRC / Cheson 2007 / FAS。三项敏感性分析分别按 SAP 组合更换评估标准、人群或两者。其余示例计数方法保持一致。",
            "- 置信区间由本脚本按二项分布反演计算双侧 95% Clopper–Pearson 精确区间。",
            "- “差异”和“CI 重叠”只作描述。真实 SAP 若没有规定判定阈值，不能把这些列解释成通过/不通过。",
            "",
            "## 可复现方法",
            "",
            "运行 `python3 examples/synthetic_orr_demo/run_synthetic_orr_sensitivity.py`，结果会写入本目录的 `output/`。脚本只使用 Python 标准库，不调用大模型，也不运行 SAS。",
        ]
    )
    (OUTPUT_DIR / "synthetic_orr_sensitivity_report.md").write_text(
        "\n".join(lines) + "\n", encoding="utf-8"
    )


def write_html(results: list[dict[str, object]]) -> None:
    rows = []
    for result in results:
        interval = f"{result['ci_lower_percent']:.1f}%–{result['ci_upper_percent']:.1f}%"
        difference = f"{result['difference_from_primary_pp']:+.1f} 个百分点"
        overlap = "是" if result["ci_overlaps_primary"] else "否"
        rows.append(
            "<tr>"
            f"<th>{html.escape(str(result['analysis']))}</th>"
            f"<td>{html.escape(str(result['criteria']))}</td>"
            f"<td>{html.escape(str(result['population']))}</td>"
            f"<td>{result['responders']} / {result['denominator']}</td>"
            f"<td><strong>{result['orr_percent']:.1f}%</strong></td>"
            f"<td>{interval}</td><td>{difference}</td><td>{overlap}</td>"
            "</tr>"
        )
    page = f"""<!doctype html>
<html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>合成 ORR 敏感性分析演示</title>
<style>
body{{font-family:Arial,"PingFang SC",sans-serif;background:#f4f6f2;color:#26372b;margin:0;padding:36px}}
main{{max-width:1100px;margin:auto;background:white;padding:32px;border-radius:14px;box-shadow:0 8px 28px #1d3a2412}}
h1{{margin-top:0;color:#294d35}}.notice{{background:#fff7e8;border-left:5px solid #c1a25e;padding:14px 18px;line-height:1.7}}
table{{width:100%;border-collapse:collapse;margin:24px 0}}th,td{{padding:13px 11px;border-bottom:1px solid #e2e9e1;text-align:left}}
thead th{{background:#eef4eb;color:#36563d}}.steps{{line-height:1.9}}.muted{{color:#667469}}
@media(max-width:750px){{body{{padding:12px}}main{{padding:18px;overflow:auto}}table{{min-width:850px}}}}
</style><main>
<h1>合成 ORR 敏感性分析演示</h1>
<p class="notice"><b>仅供演示：</b>结果由 8 条完全虚构的合成记录计算，不是医院研究结果，不是智航平台的 SAS 执行结果，也不能用于临床或监管决策。</p>
<p>主要分析固定为 IRC / Cheson 2007 / FAS。敏感性分析按 SAP 组合改变评估标准和/或分析人群，再重新计算 ORR 与精确 95% 置信区间。</p>
<table><thead><tr><th>分析</th><th>评估标准</th><th>分析人群</th><th>应答数 / 分母</th><th>ORR</th><th>双侧 95% 精确 CI</th><th>与主要分析相差</th><th>CI 重叠</th></tr></thead>
<tbody>{''.join(rows)}</tbody></table>
<h2>本例的计算假设</h2><ol class="steps">
<li>虚构 8 名 FAS 受试者，其中 6 名被标记为 IRC 疗效可评价集。</li>
<li>CR 或 PR 算作应答。NE 和无评估在本例中不计为应答。FAS 分母仍包括 8 人。</li>
<li>三种方案分别改变 SAP 指定的人群和评估标准，重新计算应答人数、分母、ORR 和区间。</li>
<li>与主分析的百分比差值和区间重叠仅作描述，不代表统计学上的通过/失败。</li>
</ol>
<p class="muted">生成时间由本地脚本运行确定。计算使用 Python 标准库，不调用大模型，不运行 SAS。</p>
</main></html>"""
    (OUTPUT_DIR / "synthetic_orr_sensitivity_report.html").write_text(page, encoding="utf-8")


def main() -> None:
    results = calculate(read_subjects())
    assert [(row["responders"], row["denominator"]) for row in results] == [
        (3, 8),
        (4, 8),
        (3, 6),
        (4, 6),
    ]
    assert abs(results[0]["orr_percent"] - 37.5) < 1e-9
    assert abs(results[1]["orr_percent"] - 50.0) < 1e-9
    assert abs(results[2]["orr_percent"] - 50.0) < 1e-9
    assert abs(results[3]["orr_percent"] - (4 / 6 * 100)) < 1e-9
    write_csv(results)
    write_markdown(results)
    write_html(results)
    print("合成敏感性分析计算完成。")
    print("分析                      应答数/分母     ORR       95% 精确 CI")
    for result in results:
        interval = f"{result['ci_lower_percent']:.1f}%–{result['ci_upper_percent']:.1f}%"
        print(
            f"{result['analysis']:<24} {result['responders']}/{result['denominator']:<12} "
            f"{result['orr_percent']:>5.1f}%    {interval}"
        )
    print(f"结果目录：{OUTPUT_DIR}")


if __name__ == "__main__":
    main()
