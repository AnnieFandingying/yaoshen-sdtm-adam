"""Uploaded, fixed-fixture ORR sensitivity demonstration for the local workbench.

The demo accepts only the companion synthetic CSV. It never reads a server-side
fixture, patient dataset, or model response.
"""

from __future__ import annotations

import base64
import csv
import hashlib
import io
import math
from typing import Any


SYNTHETIC_FILENAME = "07_synthetic_adam_orr.csv"
# Updated with the companion CSV in examples/synthetic_orR_workflow.
SYNTHETIC_SHA256 = "0f7c3365b98483acb6f88c773bed24826939d15da5fe2cf427dec39912dfe805"
SYNTHETIC_DOCUMENTS = {
    "01_sdtm_define.xml": ("sdtm_define", "f71ab96b070226f94ac744c2e9a726b7ffdf90f180538e06bc16051527718be3"),
    "02_adam_define.xml": ("adam_define", "377f39a786f4461defe8cf92c2a38c5d01be1718fbd843d867fa545f5ae3cecf"),
    "03_synthetic_sap.txt": ("screened_rules", "6a60672d38f599a4842afada30563068968ecddc51c6f2690c8665e91e9e6fcf"),
    "04_synthetic_applicant_derivation.sas": ("applicant_sas", "5c0d8df79c94c93f65b28d88d9607111f402c276b4c3c0c9df685004506d285b"),
    "05_synthetic_primary_orr.sas": ("main_analysis_sas", "770d71ea8ff0b08fc4551db1cbc6c8433b1f15718898403ee4d561bb166fae2d"),
    "06_synthetic_tfl_shell.txt": ("table_shell", "2349512dae50631456ea97ba7f51d98926411903f9bdc74d34910fac4e19b0a3"),
}
EXPECTED_COLUMNS = [
    "USUBJID", "FASFL", "IRCEVFL", "TRTAN", "TRTA", "RESP",
    "BOR07", "RESP14", "BOR14",
]
ALPHA = 0.05
RESPONDERS = {"CR", "PR"}

ANALYSES = [
    {
        "label": "主要分析",
        "population": "FAS",
        "population_column": "FASFL",
        "criteria": "Cheson 2007",
        "response_column": "BOR07",
        "program_name": "primary_orr",
    },
    {
        "label": "敏感性分析 1",
        "population": "FAS",
        "population_column": "FASFL",
        "criteria": "Lugano 2014",
        "response_column": "BOR14",
        "program_name": "sensitivity_1_lugano_fas",
    },
    {
        "label": "敏感性分析 2",
        "population": "IRC 疗效可评价集",
        "population_column": "IRCEVFL",
        "criteria": "Cheson 2007",
        "response_column": "BOR07",
        "program_name": "sensitivity_2_cheson_evaluable",
    },
    {
        "label": "敏感性分析 3",
        "population": "IRC 疗效可评价集",
        "population_column": "IRCEVFL",
        "criteria": "Lugano 2014",
        "response_column": "BOR14",
        "program_name": "sensitivity_3_lugano_evaluable",
    },
]


def decode_uploaded_synthetic_data(upload: dict[str, Any]) -> bytes:
    """Decode and verify the one synthetic file supplied with this demo."""
    if not isinstance(upload, dict) or upload.get("filename") != SYNTHETIC_FILENAME:
        raise ValueError(f"请上传配套合成文件 {SYNTHETIC_FILENAME}")
    encoded = upload.get("content_base64")
    if not isinstance(encoded, str) or not encoded or len(encoded) > 100_000:
        raise ValueError("合成 CSV 为空或文件过大")
    try:
        content = base64.b64decode(encoded, validate=True)
    except (ValueError, base64.binascii.Error) as error:
        raise ValueError("合成 CSV 内容不是有效的 Base64") from error
    actual_hash = hashlib.sha256(content).hexdigest()
    if actual_hash != SYNTHETIC_SHA256:
        raise ValueError("该入口只接受配套的原始合成 CSV。请不要用真实数据或修改/重新保存过的文件替代")
    return content


def _binomial_upper_tail(n: int, k: int, probability: float) -> float:
    return sum(
        math.comb(n, value)
        * probability**value
        * (1 - probability) ** (n - value)
        for value in range(k, n + 1)
    )


def _binomial_lower_tail(n: int, k: int, probability: float) -> float:
    return sum(
        math.comb(n, value)
        * probability**value
        * (1 - probability) ** (n - value)
        for value in range(0, k + 1)
    )


def _bisect_monotone(function, target: float, increasing: bool) -> float:
    low, high = 0.0, 1.0
    for _ in range(100):
        middle = (low + high) / 2
        value = function(middle)
        if (value < target) == increasing:
            low = middle
        else:
            high = middle
    return (low + high) / 2


def _clopper_pearson_interval(responders: int, denominator: int) -> tuple[float, float]:
    if denominator <= 0:
        raise ValueError("ORR 分母必须大于 0")
    if not 0 <= responders <= denominator:
        raise ValueError("应答人数必须处于 0 与分母之间")

    tail_probability = ALPHA / 2
    lower = (
        0.0
        if responders == 0
        else _bisect_monotone(
            lambda probability: _binomial_upper_tail(denominator, responders, probability),
            tail_probability,
            increasing=True,
        )
    )
    upper = (
        1.0
        if responders == denominator
        else _bisect_monotone(
            lambda probability: _binomial_lower_tail(denominator, responders, probability),
            tail_probability,
            increasing=False,
        )
    )
    return lower, upper


def _read_subjects(content: bytes) -> list[dict[str, str]]:
    try:
        text = content.decode("utf-8-sig")
        reader = csv.DictReader(io.StringIO(text, newline=""))
        if reader.fieldnames != EXPECTED_COLUMNS:
            raise ValueError("合成 CSV 的字段结构与演示材料不一致")
        subjects = list(reader)
    except (UnicodeDecodeError, csv.Error) as error:
        raise ValueError("无法读取合成 CSV") from error
    if len(subjects) != 8:
        raise ValueError("合成演示数据应为 8 行虚构记录")

    subject_ids = [row.get("USUBJID", "") for row in subjects]
    if len(subject_ids) != len(set(subject_ids)) or any(
        not subject_id.startswith("SYN-") for subject_id in subject_ids
    ):
        raise ValueError("合成演示记录必须使用唯一的 SYN- 编号")

    allowed_responses = {"CR", "PR", "SD", "PD", "NE", "MISSING"}
    for row in subjects:
        if row.get("FASFL") != "Y" or row.get("IRCEVFL") not in {"Y", "N"}:
            raise ValueError("合成数据的分析集标志不符合演示定义")
        if row.get("BOR07") not in allowed_responses or row.get("BOR14") not in allowed_responses:
            raise ValueError("合成数据的 BOR 分类不符合演示定义")
    return subjects


def _make_sas_program(analysis: dict[str, str], base_program_sha256: str, snapshot_id: str) -> str:
    """Create a reviewable synthetic-only SAS candidate for one SAP variant."""
    population_column = analysis["population_column"]
    population_name = "IRC efficacy evaluable set" if population_column == "IRCEVFL" else "FAS"
    program_name = analysis["program_name"]
    response_column = analysis["response_column"]
    return f'''/*
 * SYNTHETIC-ONLY teaching candidate. Not executed or SAS-validated.
 * Variant: {analysis["label"]} | IRC / {analysis["criteria"]} / {population_name}
 * Derived from primary candidate snapshot {snapshot_id}
 * Primary candidate SHA-256: {base_program_sha256}
 * SAP: CR or PR is response; NE/missing stays in denominator as non-response.
 * Confirm all rules, paths, input ADaM structure and output before use.
 */
options validvarname=v7;
%let adam_path = /CHANGE/TO/SYNTHETIC/ADAM/PATH;
libname adam "&adam_path";

data work.{program_name};
  set adam.adsl;
  if upcase(strip({population_column})) ne 'Y' then delete;
  if missing(USUBJID) or missing(TRTA) then delete;
  if upcase(strip({response_column})) in ('CR', 'PR') then _RESPONDER = 1;
  else _RESPONDER = 0;
run;
proc sort data=work.{program_name};
  by TRTA;
run;

proc sql;
  select count(distinct USUBJID) as DENOMINATOR,
         sum(_RESPONDER) as RESPONDERS,
         calculated RESPONDERS / calculated DENOMINATOR * 100 as ORR_PERCENT
  from work.{program_name};
quit;

proc freq data=work.{program_name};
  by TRTA;
  tables {response_column} / missing;
  tables _RESPONDER / binomial(level='1') alpha=0.05;
  exact binomial;
  title "{analysis["label"]}: IRC / {analysis["criteria"]} / {population_name}";
run;
title;
'''


def run_synthetic_sensitivity_demo(
    content: bytes,
    *,
    base_program_sha256: str,
    snapshot_id: str,
) -> dict[str, Any]:
    """Calculate the primary and three prespecified variants from uploaded rows."""
    if hashlib.sha256(content).hexdigest() != SYNTHETIC_SHA256:
        raise ValueError("上传文件不是本项目配套的原始合成 CSV")
    if not base_program_sha256 or not snapshot_id:
        raise ValueError("请先在代码工作台生成本轮主分析 SAS 候选")
    subjects = _read_subjects(content)

    results: list[dict[str, Any]] = []
    primary_result = None
    for analysis in ANALYSES:
        included = [row for row in subjects if row[analysis["population_column"]] == "Y"]
        responses = [row[analysis["response_column"]].upper() for row in included]
        denominator = len(included)
        responder_count = sum(response in RESPONDERS for response in responses)
        lower, upper = _clopper_pearson_interval(responder_count, denominator)
        result = {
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
                result["orr_percent"] - primary_result["orr_percent"]
            )
            result["ci_overlaps_primary"] = (
                result["ci_lower_percent"] <= primary_result["ci_upper_percent"]
                and primary_result["ci_lower_percent"] <= result["ci_upper_percent"]
            )
        else:
            result["difference_from_primary_pp"] = 0.0
            result["ci_overlaps_primary"] = True
            primary_result = result
        results.append(result)

    sensitivity_programs = []
    for analysis in ANALYSES[1:]:
        program = _make_sas_program(analysis, base_program_sha256, snapshot_id)
        sensitivity_programs.append({
            "analysis": analysis["label"],
            "program": program,
            "program_sha256": hashlib.sha256(program.encode("utf-8")).hexdigest(),
        })

    return {
        "synthetic_only": True,
        "title": "合成 ORR 敏感性分析演示",
        "record_count": len(subjects),
        "fas_count": sum(row["FASFL"] == "Y" for row in subjects),
        "evaluable_count": sum(row["IRCEVFL"] == "Y" for row in subjects),
        "input_filename": SYNTHETIC_FILENAME,
        "input_sha256": SYNTHETIC_SHA256,
        "base_program_sha256": base_program_sha256,
        "snapshot_id": snapshot_id,
        "method": "CR 或 PR 计为应答；NE/缺失保留在分母且不计为应答；双侧 95% Clopper–Pearson 精确区间。",
        "engine": "本地 Python 对已上传的固定合成 CSV 计算；未运行 SAS，也未调用大模型。",
        "note": (
            "下列记录和数值完全虚构。三项敏感性分析分别改变评估标准、分析人群或两者。"
            "结果只用于演示，不属于真实研究或临床/监管结论。"
        ),
        "analyses": results,
        "sensitivity_programs": sensitivity_programs,
    }
