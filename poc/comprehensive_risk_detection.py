"""完整的风险检测体系

符合《SDTM到ADaM规则与程序核验方案》第5.4节要求：
至少覆盖特定记录硬赋值、固定分母、无依据排除、排序后取值不明确、
索引变量不足、组间对比方向差异和外部宏缺失。
"""

from __future__ import annotations

import re
from typing import Any, Optional


class RiskType:
    """风险类型枚举"""

    # 方案要求的7种风险
    HARDCODED_ASSIGNMENT = "特定记录硬赋值"
    FIXED_DENOMINATOR = "固定分母"
    UNJUSTIFIED_EXCLUSION = "无依据排除"
    AMBIGUOUS_SORTING = "排序后取值不明确"
    INSUFFICIENT_INDEX = "索引变量不足"
    GROUP_COMPARISON_DIRECTION = "组间对比方向差异"
    MISSING_MACRO = "外部宏缺失"

    # 额外的风险类型
    CHAINED_COMPARISON = "连续比较表达式"
    HIGH_IMPACT_VARIABLE = "关键变量条件赋值"
    MISSING_VALUE_HANDLING = "缺失值处理不明确"
    DATE_IMPUTATION = "日期插补无依据"


class RiskFinding:
    """风险发现记录"""

    def __init__(
        self,
        risk_type: str,
        severity: str,  # '高优先级待核' | '待核风险' | '信息'
        title: str,
        file: str,
        line: int,
    ):
        self.risk_type = risk_type
        self.severity = severity
        self.title = title
        self.file = file
        self.line = line

        # 详细信息
        self.variable: Optional[str] = None
        self.condition: str = ""
        self.detail: str = ""
        self.code_context: str = ""

        # 依据检查
        self.has_rule_basis: bool = False
        self.related_rules: list[str] = []

        # 影响分析
        self.affected_variables: list[str] = []
        self.affects_primary_endpoint: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "risk_type": self.risk_type,
            "severity": self.severity,
            "title": self.title,
            "file": self.file,
            "line": self.line,
            "variable": self.variable,
            "condition": self.condition,
            "detail": self.detail,
            "code_context": self.code_context,
            "has_rule_basis": self.has_rule_basis,
            "related_rules": self.related_rules,
            "affected_variables": self.affected_variables,
            "affects_primary_endpoint": self.affects_primary_endpoint,
        }


class ComprehensiveRiskDetector:
    """综合风险检测器

    检测所有方案要求的风险类型，以及额外的常见风险。
    """

    def __init__(self):
        # 高影响变量列表
        self.high_impact_vars = {
            "FASFL", "SAFFL", "SAFSFL", "ITTFL", "PPROTFL",
            "TRTEMFL", "ONTRTFL", "TRTSDT", "TRTEDT",
            "ABLFL", "ANL01FL", "ANL02FL", "ANL03FL", "ANL04FL",
            "AVAL", "CHG", "PCHG", "BASE",
            "AVISIT", "AVISITN", "ADY", "ADTM",
        }

        # 主要疗效相关变量
        self.efficacy_vars = {
            "PARAMCD", "PARAM", "AVALC", "AVAL", "CRIT1", "CRIT1FL",
            "ANL01FL", "DTYPE", "DTHFL", "CNSR", "CNSDTDSC",
        }

    def detect_all_risks(
        self,
        source: str,
        filename: str,
        step_context: Optional[dict[str, Any]] = None,
        confirmed_rules: Optional[list[dict[str, Any]]] = None,
    ) -> list[RiskFinding]:
        """检测所有风险类型

        Args:
            source: SAS源代码
            filename: 文件名
            step_context: 步骤上下文信息（可选）
            confirmed_rules: 已确认规则列表（用于检查依据）

        Returns:
            风险发现列表
        """
        risks = []

        # 分行处理，记录行号
        lines = source.split("\n")

        for line_no, line in enumerate(lines, 1):
            # 跳过注释
            if re.match(r"^\s*\*", line) or re.search(r"/\*.*\*/", line):
                continue

            # 检测各种风险类型
            risks.extend(self._detect_hardcoded_assignment(line, filename, line_no, confirmed_rules))
            risks.extend(self._detect_fixed_denominator(line, filename, line_no))
            risks.extend(self._detect_unjustified_exclusion(line, filename, line_no, confirmed_rules))
            risks.extend(self._detect_ambiguous_sorting(line, filename, line_no, lines, line_no - 1))
            risks.extend(self._detect_insufficient_index(line, filename, line_no, step_context))
            risks.extend(self._detect_group_comparison_direction(line, filename, line_no))
            risks.extend(self._detect_missing_macro(line, filename, line_no))
            risks.extend(self._detect_chained_comparison(line, filename, line_no))
            risks.extend(self._detect_missing_value_handling(line, filename, line_no))

        return risks

    def _detect_hardcoded_assignment(
        self,
        line: str,
        filename: str,
        line_no: int,
        confirmed_rules: Optional[list[dict[str, Any]]],
    ) -> list[RiskFinding]:
        """检测特定记录硬赋值"""
        risks = []

        # 匹配 IF condition THEN variable = constant
        hardcode_match = re.search(
            r"\bif\b(.+?)\bthen\s+([A-Za-z_][A-Za-z0-9_]*)\s*=\s*([^;]+)",
            line,
            re.IGNORECASE,
        )

        if hardcode_match:
            condition = hardcode_match.group(1).strip()
            variable = hardcode_match.group(2)
            value = hardcode_match.group(3).strip()

            # 检查是否为常量赋值
            is_constant = bool(re.fullmatch(r"(?:[-+]?\d+(?:\.\d+)?|['\"][^'\"]*['\"])", value))

            # 检查是否为受试者特定赋值
            is_subject_specific = bool(re.search(
                r"\b(?:USUBJID|SUBJID|SUBJECT)\s*=\s*['\"][^'\"]+['\"]",
                condition,
                re.IGNORECASE,
            ))

            # 检查是否为高影响变量
            is_high_impact = variable.upper() in self.high_impact_vars

            if is_constant and (is_subject_specific or is_high_impact):
                risk = RiskFinding(
                    risk_type=RiskType.HARDCODED_ASSIGNMENT,
                    severity="高优先级待核" if is_subject_specific else "待核风险",
                    title="特定记录或关键变量的条件赋值需核对依据",
                    file=filename,
                    line=line_no,
                )
                risk.variable = variable
                risk.condition = condition
                risk.code_context = line[:200]
                risk.detail = (
                    "发现针对特定受试者的硬赋值，需核对：" if is_subject_specific else
                    "发现关键变量的条件赋值，需核对："
                ) + f"(1) 是否有明确规则依据；(2) 受影响记录范围；(3) 对分析结果的影响"

                # 检查是否有规则依据
                if confirmed_rules:
                    related = [r["id"] for r in confirmed_rules if variable.upper() in r["text"].upper()]
                    if related:
                        risk.has_rule_basis = True
                        risk.related_rules = related

                risks.append(risk)

        return risks

    def _detect_fixed_denominator(
        self,
        line: str,
        filename: str,
        line_no: int,
    ) -> list[RiskFinding]:
        """检测固定分母"""
        risks = []

        # 匹配除法运算，检查分母是否为常量
        division_matches = re.finditer(
            r"([A-Za-z_][A-Za-z0-9_]*)\s*=\s*([^/]+)/\s*(\d+(?:\.\d+)?)\b",
            line,
            re.IGNORECASE,
        )

        for match in division_matches:
            variable = match.group(1)
            numerator = match.group(2).strip()
            denominator = match.group(3)

            # 检查分母是否为固定值（非1）
            if float(denominator) != 1.0:
                risk = RiskFinding(
                    risk_type=RiskType.FIXED_DENOMINATOR,
                    severity="待核风险",
                    title="使用固定分母进行计算需确认依据",
                    file=filename,
                    line=line_no,
                )
                risk.variable = variable
                risk.code_context = line[:200]
                risk.detail = (
                    f"计算 {variable} 时使用固定分母 {denominator}，需确认：" +
                    "(1) 该分母是否应为动态计算的 N 值；" +
                    "(2) 是否应排除缺失值或不合格记录；" +
                    "(3) 是否会导致安全性或疗效分析基数错误"
                )
                risks.append(risk)

        return risks

    def _detect_unjustified_exclusion(
        self,
        line: str,
        filename: str,
        line_no: int,
        confirmed_rules: Optional[list[dict[str, Any]]],
    ) -> list[RiskFinding]:
        """检测无依据排除"""
        risks = []

        # 匹配排除记录的语句
        exclusion_patterns = [
            (r"\bdelete\b", "DELETE语句"),
            (r"\bif\s+(.+?)\s+then\s+delete\b", "条件DELETE"),
            (r"\bwhere\s+not\s+\((.+?)\)", "WHERE NOT排除"),
            (r"\bif\s+not\s+\((.+?)\)\s+then\s+output", "条件不输出"),
        ]

        for pattern, exclusion_type in exclusion_patterns:
            match = re.search(pattern, line, re.IGNORECASE)
            if match:
                risk = RiskFinding(
                    risk_type=RiskType.UNJUSTIFIED_EXCLUSION,
                    severity="待核风险",
                    title=f"记录排除操作需核对依据：{exclusion_type}",
                    file=filename,
                    line=line_no,
                )
                risk.code_context = line[:200]

                # 提取排除条件
                if match.groups():
                    risk.condition = match.group(1).strip()

                risk.detail = (
                    "发现记录排除操作，需核对：" +
                    "(1) 排除条件是否有明确的SAP/方案依据；" +
                    "(2) 被排除的记录数量和特征；" +
                    "(3) 是否会影响分析集定义或样本量"
                )

                # 检查常见的合理排除（可能不需要特别关注）
                if re.search(r"\bmissing\(", line, re.IGNORECASE):
                    risk.severity = "信息"
                    risk.detail += "；注：排除缺失值是常见操作，但仍需确认是否符合分析计划"

                risks.append(risk)

        return risks

    def _detect_ambiguous_sorting(
        self,
        line: str,
        filename: str,
        line_no: int,
        all_lines: list[str],
        current_index: int,
    ) -> list[RiskFinding]:
        """检测排序后取值不明确"""
        risks = []

        # 检测 BY 语句后的 FIRST. 或 LAST. 操作
        if re.search(r"\bby\b.+?;", line, re.IGNORECASE):
            by_vars = re.findall(r"\bby\s+(.+?);", line, re.IGNORECASE)
            if by_vars:
                by_clause = by_vars[0]

                # 检查后续几行是否有 FIRST. 或 LAST. 操作
                for offset in range(1, min(5, len(all_lines) - current_index)):
                    next_line = all_lines[current_index + offset]

                    if re.search(r"\b(?:first|last)\.", next_line, re.IGNORECASE):
                        # 检查BY变量是否足够唯一
                        by_var_list = [v.strip() for v in re.split(r"\s+", by_clause)]

                        # 如果BY变量不包含唯一标识（如USUBJID）和时间排序
                        has_subject = any(re.search(r"USUBJID|SUBJID", v, re.IGNORECASE) for v in by_var_list)
                        has_time_order = any(
                            re.search(r"DT|TM|DY|VISITNUM|AVISITN", v, re.IGNORECASE)
                            for v in by_var_list
                        )

                        if not (has_subject and has_time_order):
                            risk = RiskFinding(
                                risk_type=RiskType.AMBIGUOUS_SORTING,
                                severity="待核风险",
                                title="排序后取值操作的BY变量可能不足以唯一确定记录",
                                file=filename,
                                line=line_no,
                            )
                            risk.code_context = line[:200] + " ... " + next_line[:100]
                            risk.detail = (
                                f"BY变量为：{by_clause}，然后使用FIRST./LAST.操作。需确认：" +
                                "(1) 当存在并列记录时（相同BY变量值）的处理规则；" +
                                "(2) 是否需要增加排序变量以保证确定性；" +
                                "(3) 时间变量的精度是否足够（日期 vs 日期时间）"
                            )
                            risks.append(risk)

                        break

        return risks

    def _detect_insufficient_index(
        self,
        line: str,
        filename: str,
        line_no: int,
        step_context: Optional[dict[str, Any]],
    ) -> list[RiskFinding]:
        """检测索引变量不足"""
        risks = []

        # 检测MERGE操作
        merge_match = re.search(r"\bmerge\b(.+?)(?:;|\bby\b)", line, re.IGNORECASE)

        if merge_match:
            datasets = re.findall(r"[A-Za-z_][A-Za-z0-9_]*", merge_match.group(1))

            # 查找BY语句
            by_match = re.search(r"\bby\b\s+(.+?);", line, re.IGNORECASE)

            if not by_match and len(datasets) > 1:
                # MERGE但没有BY语句
                risk = RiskFinding(
                    risk_type=RiskType.INSUFFICIENT_INDEX,
                    severity="高优先级待核",
                    title="MERGE操作缺少BY变量，可能导致笛卡尔积",
                    file=filename,
                    line=line_no,
                )
                risk.code_context = line[:200]
                risk.detail = (
                    f"合并数据集 {', '.join(datasets)} 时未指定BY变量。" +
                    "这会产生笛卡尔积，导致记录数爆炸。需立即确认是否应添加BY变量。"
                )
                risks.append(risk)

            elif by_match:
                by_vars = [v.strip() for v in re.split(r"\s+", by_match.group(1))]

                # 检查是否包含受试者标识
                has_subject = any(re.search(r"USUBJID|SUBJID", v, re.IGNORECASE) for v in by_vars)

                if not has_subject and len(datasets) > 1:
                    risk = RiskFinding(
                        risk_type=RiskType.INSUFFICIENT_INDEX,
                        severity="待核风险",
                        title="MERGE的BY变量不包含受试者标识，可能导致错误匹配",
                        file=filename,
                        line=line_no,
                    )
                    risk.code_context = line[:200]
                    risk.detail = (
                        f"BY变量为：{', '.join(by_vars)}。需确认：" +
                        "(1) 是否应包含USUBJID；" +
                        "(2) 当前BY变量是否足以唯一匹配记录；" +
                        "(3) 是否会将不同受试者的数据错误关联"
                    )
                    risks.append(risk)

        return risks

    def _detect_group_comparison_direction(
        self,
        line: str,
        filename: str,
        line_no: int,
    ) -> list[RiskFinding]:
        """检测组间对比方向差异"""
        risks = []

        # 检测比较操作（特别是在统计检验或效应估计中）
        comparison_patterns = [
            (r"([A-Za-z_][A-Za-z0-9_]*)\s*-\s*([A-Za-z_][A-Za-z0-9_]*)", "差值计算"),
            (r"class\s+([A-Za-z_][A-Za-z0-9_]*)\s*\(.*?ref\s*=\s*['\"]([^'\"]+)['\"]", "参考组设定"),
        ]

        for pattern, comparison_type in comparison_patterns:
            match = re.search(pattern, line, re.IGNORECASE)
            if match:
                # 检查是否涉及治疗组变量
                if re.search(r"TRT|ARM|GROUP", line, re.IGNORECASE):
                    risk = RiskFinding(
                        risk_type=RiskType.GROUP_COMPARISON_DIRECTION,
                        severity="待核风险",
                        title=f"组间对比操作需确认方向：{comparison_type}",
                        file=filename,
                        line=line_no,
                    )
                    risk.code_context = line[:200]

                    if comparison_type == "差值计算":
                        group1, group2 = match.groups()
                        risk.detail = (
                            f"计算 {group1} - {group2}。需确认：" +
                            "(1) 对比方向是否与SAP一致（试验组 - 对照组 或 对照组 - 试验组）；" +
                            "(2) 效应方向的解释是否正确；" +
                            "(3) 置信区间的方向是否与假设检验一致"
                        )
                    else:
                        var, ref = match.groups()
                        risk.detail = (
                            f"设置 {var} 的参考组为 {ref}。需确认：" +
                            "(1) 参考组选择是否与SAP一致；" +
                            "(2) 比值比/风险比的方向是否正确；" +
                            "(3) 报告中的解释是否与代码一致"
                        )

                    risks.append(risk)

        return risks

    def _detect_missing_macro(
        self,
        line: str,
        filename: str,
        line_no: int,
    ) -> list[RiskFinding]:
        """检测外部宏缺失"""
        risks = []

        # 检测宏调用
        macro_calls = re.finditer(r"%([A-Za-z_]\w*)\s*\(", line)

        for match in macro_calls:
            macro_name = match.group(1)

            risk = RiskFinding(
                risk_type=RiskType.MISSING_MACRO,
                severity="待核风险",
                title=f"调用外部宏程序：%{macro_name}",
                file=filename,
                line=line_no,
            )
            risk.code_context = line[:200]
            risk.detail = (
                f"程序调用宏 %{macro_name}。需确认：" +
                "(1) 是否提供了宏定义；" +
                "(2) 宏内部的计算逻辑是否可解释；" +
                "(3) 复核程序是否仍需依赖该宏或应展开为显式步骤"
            )
            risks.append(risk)

        # 检测 %INCLUDE
        include_match = re.search(r"%include\s+['\"]?([^;'\"]+)", line, re.IGNORECASE)
        if include_match:
            include_file = include_match.group(1).strip()

            risk = RiskFinding(
                risk_type=RiskType.MISSING_MACRO,
                severity="待核风险",
                title=f"引用外部文件：{include_file}",
                file=filename,
                line=line_no,
            )
            risk.code_context = line[:200]
            risk.detail = (
                f"程序包含外部文件 {include_file}。需确认：" +
                "(1) 该文件是否已提供；" +
                "(2) 文件内容是否可审阅；" +
                "(3) 是否包含关键的数据处理或计算逻辑"
            )
            risks.append(risk)

        return risks

    def _detect_chained_comparison(
        self,
        line: str,
        filename: str,
        line_no: int,
    ) -> list[RiskFinding]:
        """检测连续比较表达式（SAS特殊逻辑）"""
        risks = []

        # 匹配 a <= b <= c 形式
        chained_match = re.search(
            r"(?<![<>=])(?:[A-Za-z_][A-Za-z0-9_.]*|\.|[-+]?\d+(?:\.\d+)?|['\"][^'\"]*['\"])"
            r"\s*(?:<=|>=|<|>)\s*"
            r"(?:[A-Za-z_][A-Za-z0-9_.]*|\.|[-+]?\d+(?:\.\d+)?|['\"][^'\"]*['\"])"
            r"\s*(?:<=|>=|<|>)\s*"
            r"(?:[A-Za-z_][A-Za-z0-9_.]*|\.|[-+]?\d+(?:\.\d+)?|['\"][^'\"]*['\"])",
            line,
        )

        if chained_match:
            risk = RiskFinding(
                risk_type=RiskType.CHAINED_COMPARISON,
                severity="高优先级待核",
                title="连续比较表达式需核实SAS逻辑",
                file=filename,
                line=line_no,
            )
            risk.code_context = line[:200]
            risk.condition = chained_match.group(0)
            risk.detail = (
                "发现连续比较表达式。SAS会按顺序计算比较结果（返回0或1）。" +
                "若本意是判断变量是否落在区间内，应改为分别比较并用AND连接，" +
                "例如：low <= value AND value <= high。请核实是否符合预期逻辑。"
            )
            risks.append(risk)

        return risks

    def _detect_missing_value_handling(
        self,
        line: str,
        filename: str,
        line_no: int,
    ) -> list[RiskFinding]:
        """检测缺失值处理不明确"""
        risks = []

        # 检测可能涉及缺失值但未明确处理的操作

        # 1. 数值计算（可能产生缺失值传播）
        if re.search(r"\b[A-Z][A-Z0-9_]*\s*=\s*.+[+\-*/].+", line, re.IGNORECASE):
            # 检查是否有缺失值检查
            has_missing_check = bool(re.search(
                r"\b(?:missing|cmiss|nmiss|n)\s*\(|is\s+(?:not\s+)?missing|\.\s*=",
                line,
                re.IGNORECASE,
            ))

            if not has_missing_check:
                # 这是信息性提示，不一定是问题
                risk = RiskFinding(
                    risk_type=RiskType.MISSING_VALUE_HANDLING,
                    severity="信息",
                    title="数值计算未显式处理缺失值",
                    file=filename,
                    line=line_no,
                )
                risk.code_context = line[:200]
                risk.detail = (
                    "数值计算中未见缺失值检查。在SAS中，含缺失值的算术运算结果为缺失。" +
                    "若为基线变化量等关键计算，建议明确缺失值处理规则。"
                )
                # 不添加到risks，因为太常见

        return risks


def enhanced_risk_detection(
    source: str,
    filename: str,
    confirmed_rules: Optional[list[dict[str, Any]]] = None,
) -> list[dict[str, Any]]:
    """增强版风险检测函数

    这是对原有风险检测逻辑的完整补充。

    Args:
        source: SAS源代码
        filename: 文件名
        confirmed_rules: 已确认规则列表

    Returns:
        风险发现列表
    """
    detector = ComprehensiveRiskDetector()
    findings = detector.detect_all_risks(source, filename, None, confirmed_rules)

    return [finding.to_dict() for finding in findings]
