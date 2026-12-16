"""增强的SAP比对模块

符合《SDTM到ADaM规则与程序核验方案》第5.3节要求：
与SAP描述逐项比对，区分"已有依据且一致""存在明确差异""现有材料不足以判断"三种情况。
"""

from __future__ import annotations

import re
from typing import Any


class ComparisonResult:
    """比对结果"""

    # 比对结果类型
    CONSISTENT = "consistent"  # 已有依据且一致
    DIVERGENT = "divergent"  # 存在明确差异
    INSUFFICIENT = "insufficient_evidence"  # 现有材料不足以判断

    def __init__(
        self,
        rule_id: str,
        rule_text: str,
        rule_source: str,
        code_locations: list[str],
    ):
        self.rule_id = rule_id
        self.rule_text = rule_text
        self.rule_source = rule_source
        self.code_locations = code_locations

        # 比对结果（需要通过分析填充）
        self.comparison_type: str = self.INSUFFICIENT  # 默认为证据不足

        # 详细比对信息
        self.sap_requirement: str = ""  # SAP中的要求
        self.code_implementation: str = ""  # 代码中的实现
        self.consistency_assessment: str = ""  # 一致性评估
        self.evidence_basis: str = ""  # 判断依据

        # 差异详情（如果是divergent）
        self.divergence_details: list[dict[str, str]] = []

        # 不足详情（如果是insufficient）
        self.missing_information: list[str] = []

    def set_consistent(
        self,
        sap_requirement: str,
        code_implementation: str,
        evidence: str,
    ) -> None:
        """设置为一致"""
        self.comparison_type = self.CONSISTENT
        self.sap_requirement = sap_requirement
        self.code_implementation = code_implementation
        self.consistency_assessment = "代码实现与SAP要求一致"
        self.evidence_basis = evidence

    def set_divergent(
        self,
        sap_requirement: str,
        code_implementation: str,
        divergences: list[dict[str, str]],
        evidence: str,
    ) -> None:
        """设置为存在差异"""
        self.comparison_type = self.DIVERGENT
        self.sap_requirement = sap_requirement
        self.code_implementation = code_implementation
        self.consistency_assessment = f"识别到{len(divergences)}处明确差异"
        self.divergence_details = divergences
        self.evidence_basis = evidence

    def set_insufficient(
        self,
        reason: str,
        missing_info: list[str],
    ) -> None:
        """设置为证据不足"""
        self.comparison_type = self.INSUFFICIENT
        self.consistency_assessment = reason
        self.missing_information = missing_info
        self.evidence_basis = "现有材料不足以判断一致性"

    def to_dict(self) -> dict[str, Any]:
        """转换为字典"""
        result = {
            "rule_id": self.rule_id,
            "rule_text": self.rule_text[:200] + "..." if len(self.rule_text) > 200 else self.rule_text,
            "rule_source": self.rule_source,
            "code_locations": self.code_locations,
            "comparison_result": self.comparison_type,
            "assessment": {
                "sap_requirement": self.sap_requirement,
                "code_implementation": self.code_implementation,
                "consistency": self.consistency_assessment,
                "evidence_basis": self.evidence_basis,
            },
        }

        if self.comparison_type == self.DIVERGENT:
            result["divergences"] = self.divergence_details
        elif self.comparison_type == self.INSUFFICIENT:
            result["missing_information"] = self.missing_information

        return result


class EnhancedRuleComparator:
    """增强的规则比对器

    在原有静态关联的基础上，增加详细的一致性判断逻辑。
    """

    def __init__(self):
        # 关键术语模式
        self.key_terms = {
            "分析集": [
                r"\b(?:FAS|Full Analysis Set|ITT|intention.to.treat)\b",
                r"全分析集",
                r"意向治疗",
            ],
            "基线": [
                r"\bbaseline\b",
                r"基线",
                r"首次给药前",
                r"筛选期",
            ],
            "缺失处理": [
                r"\b(?:missing|imputation|LOCF|last observation carried forward)\b",
                r"缺失",
                r"插补",
                r"末次观测值结转",
            ],
            "时间窗": [
                r"\b(?:visit window|time window|day \d+)\b",
                r"访视窗",
                r"时间窗",
                r"第\s*\d+\s*天",
            ],
            "统计方法": [
                r"\b(?:t.test|ANOVA|chi.square|Fisher|Wilcoxon|Kaplan.Meier|Cox|logistic)\b",
                r"t检验",
                r"方差分析",
                r"卡方检验",
                r"Fisher精确检验",
                r"Wilcoxon秩和检验",
                r"Kaplan.Meier",
                r"Cox回归",
                r"logistic回归",
            ],
        }

    def compare_rule_to_steps(
        self,
        rule: dict[str, Any],
        steps: list[dict[str, Any]],
        all_steps: list[dict[str, Any]],
    ) -> ComparisonResult:
        """比对规则与程序步骤，给出详细的一致性判断

        Args:
            rule: 规则对象
            steps: 匹配到的程序步骤
            all_steps: 所有程序步骤（用于上下文分析）

        Returns:
            详细的比对结果
        """
        result = ComparisonResult(
            rule_id=rule["id"],
            rule_text=rule["text"],
            rule_source=rule["source"],
            code_locations=[f"{s['file']} L{s['line_start']}-L{s['line_end']}" for s in steps],
        )

        # 如果没有匹配到代码
        if not steps:
            result.set_insufficient(
                reason="未在申请人程序中定位到对应代码",
                missing_info=["需要人工确认该规则是否应在程序中体现", "可能在未提供的宏程序或其他文件中"],
            )
            return result

        # 提取规则中的关键要求
        rule_requirements = self._extract_requirements(rule["text"])

        # 分析代码实现
        code_analysis = self._analyze_code_implementation(steps, all_steps)

        # 进行详细比对
        if not rule_requirements:
            # 规则文本过于简略，无法提取明确要求
            result.set_insufficient(
                reason="规则描述过于简略，无法提取明确的可验证要求",
                missing_info=["需要更详细的SAP条款", "建议结合报告或其他材料补充"],
            )
            return result

        if not code_analysis["identifiable_elements"]:
            # 代码实现无法识别关键要素
            result.set_insufficient(
                reason="程序代码复杂或依赖外部宏，无法明确识别实现方式",
                missing_info=["需要宏定义或完整上下文", "建议人工审阅代码"],
            )
            return result

        # 比对关键要素
        matches, divergences = self._compare_elements(
            rule_requirements,
            code_analysis["identifiable_elements"],
        )

        # 根据比对结果判断类型
        if divergences:
            # 有明确差异
            result.set_divergent(
                sap_requirement=self._format_requirements(rule_requirements),
                code_implementation=self._format_implementation(code_analysis["identifiable_elements"]),
                divergences=divergences,
                evidence=f"基于{len(steps)}个代码步骤的静态分析",
            )
        elif matches:
            # 一致
            result.set_consistent(
                sap_requirement=self._format_requirements(rule_requirements),
                code_implementation=self._format_implementation(code_analysis["identifiable_elements"]),
                evidence=f"基于{len(steps)}个代码步骤的静态分析，匹配{len(matches)}项关键要素",
            )
        else:
            # 无法判断
            result.set_insufficient(
                reason="规则与代码的关键要素无重叠，无法判断一致性",
                missing_info=["可能使用了不同术语表达相同概念", "需要人工对照确认"],
            )

        return result

    def _extract_requirements(self, rule_text: str) -> dict[str, list[str]]:
        """从规则文本中提取关键要求"""
        requirements = {}

        for category, patterns in self.key_terms.items():
            matches = []
            for pattern in patterns:
                found = re.findall(pattern, rule_text, re.IGNORECASE)
                if found:
                    matches.extend(found)

            if matches:
                requirements[category] = list(set(matches))

        # 提取数值条件
        numeric_conditions = re.findall(
            r"(?:[<>=]+\s*\d+(?:\.\d+)?|第\s*\d+\s*天|day\s+\d+)",
            rule_text,
            re.IGNORECASE,
        )
        if numeric_conditions:
            requirements["数值条件"] = numeric_conditions

        # 提取变量引用（可能的SAS变量名）
        variables = re.findall(r"\b[A-Z][A-Z0-9]{1,7}\b", rule_text)
        if variables:
            requirements["可能的变量"] = variables[:5]  # 只取前5个

        return requirements

    def _analyze_code_implementation(
        self,
        steps: list[dict[str, Any]],
        all_steps: list[dict[str, Any]],
    ) -> dict[str, Any]:
        """分析代码实现方式"""
        analysis = {
            "identifiable_elements": {},
            "has_macro_calls": False,
            "complexity": "simple",
        }

        # 合并所有步骤的源码
        combined_source = " ".join(step.get("source", "") for step in steps)

        # 识别统计方法
        stat_methods = []
        stat_patterns = [
            (r"\bPROC\s+TTEST\b", "t检验"),
            (r"\bPROC\s+ANOVA\b", "方差分析"),
            (r"\bPROC\s+FREQ.*CHISQ", "卡方检验"),
            (r"\bPROC\s+FREQ.*FISHER", "Fisher精确检验"),
            (r"\bPROC\s+NPAR1WAY", "非参数检验"),
            (r"\bPROC\s+LIFETEST\b", "Kaplan-Meier"),
            (r"\bPROC\s+PHREG\b", "Cox回归"),
            (r"\bPROC\s+LOGISTIC\b", "Logistic回归"),
        ]
        for pattern, method in stat_patterns:
            if re.search(pattern, combined_source, re.IGNORECASE):
                stat_methods.append(method)

        if stat_methods:
            analysis["identifiable_elements"]["统计方法"] = stat_methods

        # 识别分析集筛选
        if re.search(r"\b(?:FASFL|ITTFL|SAFFL)\s*=\s*['\"]Y['\"]", combined_source, re.IGNORECASE):
            analysis["identifiable_elements"]["分析集"] = ["通过标志变量筛选"]

        # 识别基线处理
        if re.search(r"\bABLFL\s*=\s*['\"]Y['\"]", combined_source, re.IGNORECASE):
            analysis["identifiable_elements"]["基线"] = ["使用基线标志变量"]
        elif re.search(r"\bAVISIT\s*=\s*['\"]Baseline['\"]", combined_source, re.IGNORECASE):
            analysis["identifiable_elements"]["基线"] = ["使用访视='Baseline'"]

        # 识别缺失处理
        if re.search(r"\b(?:LOCF|last observation carried forward)\b", combined_source, re.IGNORECASE):
            analysis["identifiable_elements"]["缺失处理"] = ["末次观测值结转(LOCF)"]
        elif re.search(r"\b(?:where|if)\s+\w+\s+is\s+not\s+missing", combined_source, re.IGNORECASE):
            analysis["identifiable_elements"]["缺失处理"] = ["排除缺失值"]

        # 检测宏调用
        if re.search(r"%\w+\s*\(", combined_source):
            analysis["has_macro_calls"] = True
            analysis["complexity"] = "complex"

        return analysis

    def _compare_elements(
        self,
        requirements: dict[str, list[str]],
        implementation: dict[str, list[str]],
    ) -> tuple[list[dict[str, str]], list[dict[str, str]]]:
        """比对要求与实现

        Returns:
            (匹配项列表, 差异项列表)
        """
        matches = []
        divergences = []

        # 检查每个要求类别
        for category in requirements:
            if category in implementation:
                # 该类别在代码中有实现
                matches.append({
                    "category": category,
                    "requirement": ", ".join(requirements[category][:3]),
                    "implementation": ", ".join(implementation[category][:3]),
                    "status": "匹配",
                })
            else:
                # 该类别在代码中未发现
                divergences.append({
                    "category": category,
                    "requirement": ", ".join(requirements[category][:3]),
                    "implementation": "未在代码中识别",
                    "severity": "待核",
                    "note": "可能使用了不同实现方式或在外部宏中",
                })

        # 检查代码中有但规则中未提及的
        for category in implementation:
            if category not in requirements:
                divergences.append({
                    "category": category,
                    "requirement": "规则中未提及",
                    "implementation": ", ".join(implementation[category][:3]),
                    "severity": "信息",
                    "note": "代码实现了额外的处理，需确认是否必要",
                })

        return matches, divergences

    def _format_requirements(self, requirements: dict[str, list[str]]) -> str:
        """格式化要求描述"""
        lines = []
        for category, items in requirements.items():
            lines.append(f"• {category}: {', '.join(items[:3])}")
        return "\n".join(lines) if lines else "无明确要求"

    def _format_implementation(self, implementation: dict[str, list[str]]) -> str:
        """格式化实现描述"""
        lines = []
        for category, items in implementation.items():
            lines.append(f"• {category}: {', '.join(items[:3])}")
        return "\n".join(lines) if lines else "无法识别实现方式"


def enhance_rule_comparison(
    rules: list[dict[str, Any]],
    steps: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """增强版规则比对函数

    这是对原 _match_rules_to_steps() 的增强版本，增加了详细的一致性判断。

    Args:
        rules: 规则列表
        steps: 程序步骤列表

    Returns:
        详细比对结果列表
    """
    comparator = EnhancedRuleComparator()
    results = []

    # 为每个规则找到匹配的步骤
    for rule in rules:
        quote = rule["text"]
        identifiers = {x.upper() for x in re.findall(r"\b[A-Za-z_][A-Za-z0-9_]{1,31}\b", quote)}

        # 查找匹配的步骤
        matched_steps = []
        for step in steps:
            searchable = (step["source"] + " " + " ".join(step["reads"] + step["writes"])).upper()
            if identifiers.intersection(set(re.findall(r"\b[A-Z_][A-Z0-9_]{1,31}\b", searchable))):
                matched_steps.append(step)

        # 进行详细比对
        comparison = comparator.compare_rule_to_steps(rule, matched_steps, steps)
        results.append(comparison.to_dict())

    return results
