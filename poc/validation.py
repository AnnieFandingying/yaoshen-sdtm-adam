"""SAS log triage and key-aligned numeric CSV comparison."""

from __future__ import annotations

import csv
import io
import re
from typing import Any


def inspect_sas_log(text: str) -> dict[str, Any]:
    findings = []
    patterns = [
        ("ERROR", r"^ERROR:", "error"),
        ("WARNING", r"^WARNING:", "warning"),
        ("uninitialized", r"uninitialized", "warning"),
        ("invalid data", r"Invalid data", "error"),
        ("division by zero", r"Division by zero", "error"),
        ("remerge", r"remerg(?:e|ed)", "review"),
        ("no observations", r"No observations|has 0 observations", "error"),
    ]
    for line_no, line in enumerate(text.splitlines(), 1):
        for title, pattern, severity in patterns:
            if re.search(pattern, line, re.I):
                findings.append({"line": line_no, "severity": severity, "title": title, "text": line[:500]})
                break
    return {"findings": findings, "error_count": sum(f["severity"] == "error" for f in findings), "warning_count": sum(f["severity"] == "warning" for f in findings), "passed": not any(f["severity"] == "error" for f in findings), "note": "日志无 ERROR 只说明未发现指定运行错误，不能证明统计逻辑正确。"}


def _read_csv(text: str) -> tuple[list[str], list[dict[str, str]]]:
    reader = csv.DictReader(io.StringIO(text.lstrip("\ufeff")))
    if not reader.fieldnames:
        raise ValueError("CSV 缺少标题行")
    return list(reader.fieldnames), list(reader)


def compare_csv(reference: str, candidate: str, key_columns: list[str], numeric_columns: list[str], tolerance: float = 1e-8) -> dict[str, Any]:
    if tolerance < 0:
        raise ValueError("容差不能为负数")
    ref_cols, ref_rows = _read_csv(reference)
    cand_cols, cand_rows = _read_csv(candidate)
    for key in key_columns:
        if key not in ref_cols or key not in cand_cols:
            raise ValueError(f"主键列不存在：{key}")
    for col in numeric_columns:
        if col not in ref_cols or col not in cand_cols:
            raise ValueError(f"数值列不存在：{col}")
    if not key_columns:
        raise ValueError("至少指定一个主键列")

    def indexed(rows: list[dict[str, str]], side: str) -> dict[tuple[str, ...], dict[str, str]]:
        result = {}
        for row in rows:
            key = tuple((row.get(col) or "").strip() for col in key_columns)
            if key in result:
                raise ValueError(f"{side} 文件主键重复：{key}")
            result[key] = row
        return result

    ref = indexed(ref_rows, "参考")
    cand = indexed(cand_rows, "候选")
    differences = []
    for key in sorted(ref.keys() | cand.keys()):
        if key not in ref:
            differences.append({"key": list(key), "column": "<row>", "reference": None, "candidate": cand[key], "type": "candidate_only"})
            continue
        if key not in cand:
            differences.append({"key": list(key), "column": "<row>", "reference": ref[key], "candidate": None, "type": "reference_only"})
            continue
        for col in numeric_columns:
            left, right = ref[key].get(col, ""), cand[key].get(col, "")
            try:
                a, b = float(left), float(right)
            except (TypeError, ValueError):
                if left != right:
                    differences.append({"key": list(key), "column": col, "reference": left, "candidate": right, "type": "non_numeric_or_missing"})
            else:
                if abs(a - b) > tolerance:
                    differences.append({"key": list(key), "column": col, "reference": a, "candidate": b, "absolute_difference": abs(a - b), "type": "numeric_difference"})
    return {"reference_rows": len(ref), "candidate_rows": len(cand), "key_columns": key_columns, "numeric_columns": numeric_columns, "tolerance": tolerance, "difference_count": len(differences), "differences": differences[:1000], "truncated": len(differences) > 1000, "passed": not differences, "note": "仅比较明确指定主键和数值列；统计等价性与临床解释仍需人工审阅。"}

