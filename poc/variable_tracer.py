"""目标变量追溯模块

符合《SDTM到ADaM规则与程序核验方案》第5.2节要求：
从主要疗效指标计算位置向前追溯所需的分析变量和衍生步骤，
核对其来源是否与define.xml和已筛选规则一致。
"""

from __future__ import annotations

from typing import Any, Optional


class VariableTraceNode:
    """变量追溯节点"""

    def __init__(
        self,
        variable: str,
        dataset: str,
        node_type: str,  # 'target' | 'intermediate' | 'source'
        level: int = 0,
    ):
        self.variable = variable
        self.dataset = dataset
        self.node_type = node_type
        self.level = level  # 追溯层级，0为目标变量

        # 来源信息
        self.derived_from: list[VariableTraceNode] = []  # 直接来源变量
        self.derivation_step: Optional[dict[str, Any]] = None  # 衍生步骤
        self.derivation_rule: Optional[str] = None  # 关联的规则

        # define.xml中的定义
        self.define_origin: Optional[str] = None
        self.define_comment: Optional[str] = None

        # 一致性检查
        self.consistency_with_define: str = "unknown"  # 'consistent' | 'divergent' | 'missing' | 'unknown'
        self.consistency_note: str = ""

    def __repr__(self) -> str:
        return f"{self.dataset}.{self.variable} ({self.node_type}, L{self.level})"

    def to_dict(self) -> dict[str, Any]:
        return {
            "variable": self.variable,
            "dataset": self.dataset,
            "node_type": self.node_type,
            "level": self.level,
            "derived_from": [f"{n.dataset}.{n.variable}" for n in self.derived_from],
            "derivation_step": self.derivation_step.get("id") if self.derivation_step else None,
            "derivation_rule": self.derivation_rule,
            "define_origin": self.define_origin,
            "consistency_with_define": self.consistency_with_define,
            "consistency_note": self.consistency_note,
        }


class VariableTracer:
    """变量追溯器

    从目标变量向上追溯到SDTM源变量，构建完整的衍生链。
    """

    def __init__(self):
        self.trace_cache: dict[str, VariableTraceNode] = {}

    def trace_variable(
        self,
        target_variable: str,
        target_dataset: str,
        steps: list[dict[str, Any]],
        lineage: dict[str, Any],
        rules: Optional[list[dict[str, Any]]] = None,
    ) -> dict[str, Any]:
        """从目标变量向上追溯到源变量

        Args:
            target_variable: 目标变量名
            target_dataset: 目标数据集名
            steps: 程序步骤列表
            lineage: 变量血缘关系（来自_lineage()）
            rules: 规则列表（可选，用于关联规则）

        Returns:
            追溯结果，包含：
            - trace_chain: 追溯链
            - sdtm_sources: 最终SDTM源变量
            - consistency: 与define.xml的一致性
            - visualization: 可视化数据
        """
        self.trace_cache = {}

        # 创建目标节点
        target_node = VariableTraceNode(
            variable=target_variable,
            dataset=target_dataset,
            node_type="target",
            level=0,
        )

        # 递归追溯
        self._trace_recursive(target_node, steps, lineage, rules, level=0, max_level=10)

        # 收集所有节点
        all_nodes = self._collect_all_nodes(target_node)

        # 识别SDTM源变量
        sdtm_sources = [
            node for node in all_nodes
            if node.node_type == "source" or not node.derived_from
        ]

        # 检查一致性
        consistency_summary = self._check_consistency(all_nodes, lineage)

        # 构建追溯链（按层级组织）
        trace_chain = self._build_trace_chain(target_node)

        # 生成可视化数据
        visualization = self._generate_visualization(target_node)

        return {
            "target": f"{target_dataset}.{target_variable}",
            "trace_chain": trace_chain,
            "sdtm_sources": [f"{n.dataset}.{n.variable}" for n in sdtm_sources],
            "total_nodes": len(all_nodes),
            "max_depth": max(n.level for n in all_nodes) if all_nodes else 0,
            "consistency": consistency_summary,
            "visualization": visualization,
        }

    def _trace_recursive(
        self,
        node: VariableTraceNode,
        steps: list[dict[str, Any]],
        lineage: dict[str, Any],
        rules: Optional[list[dict[str, Any]]],
        level: int,
        max_level: int,
    ) -> None:
        """递归追溯变量来源"""
        if level >= max_level:
            return

        node_key = f"{node.dataset}.{node.variable}"

        # 防止循环引用
        if node_key in self.trace_cache:
            return

        self.trace_cache[node_key] = node

        # 1. 在define.xml血缘关系中查找来源
        define_sources = self._find_in_lineage(node_key, lineage)

        if define_sources:
            node.define_origin = f"来自define.xml: {', '.join(define_sources)}"
            for source_key in define_sources:
                parts = source_key.split(".")
                if len(parts) >= 2:
                    source_dataset = parts[-2]
                    source_variable = parts[-1]

                    source_node = VariableTraceNode(
                        variable=source_variable,
                        dataset=source_dataset,
                        node_type="source" if self._is_sdtm_dataset(source_dataset) else "intermediate",
                        level=level + 1,
                    )

                    node.derived_from.append(source_node)

                    # 递归追溯
                    if source_node.node_type == "intermediate":
                        self._trace_recursive(source_node, steps, lineage, rules, level + 1, max_level)

        # 2. 在程序步骤中查找衍生逻辑
        derivation_steps = self._find_derivation_in_steps(node, steps)

        if derivation_steps:
            # 取最相关的一个步骤
            node.derivation_step = derivation_steps[0]

            # 从步骤中提取源变量
            code_sources = self._extract_sources_from_step(
                derivation_steps[0], node.variable
            )

            for source_var in code_sources:
                # 检查是否已经从define.xml找到
                if any(n.variable == source_var for n in node.derived_from):
                    continue

                # 推断数据集（简化实现，实际应该更复杂）
                source_dataset = self._infer_dataset(source_var, derivation_steps[0])

                source_node = VariableTraceNode(
                    variable=source_var,
                    dataset=source_dataset,
                    node_type="source" if self._is_sdtm_dataset(source_dataset) else "intermediate",
                    level=level + 1,
                )

                node.derived_from.append(source_node)

                # 递归追溯
                if source_node.node_type == "intermediate":
                    self._trace_recursive(source_node, steps, lineage, rules, level + 1, max_level)

        # 3. 关联规则
        if rules:
            related_rule = self._find_related_rule(node, rules)
            if related_rule:
                node.derivation_rule = related_rule["id"]

        # 4. 检查一致性
        if define_sources and derivation_steps:
            # 两者都有，检查是否一致
            code_sources_set = set(code_sources) if derivation_steps else set()
            define_sources_vars = {src.split(".")[-1] for src in define_sources}

            if code_sources_set == define_sources_vars:
                node.consistency_with_define = "consistent"
                node.consistency_note = "代码实现与define.xml来源一致"
            else:
                node.consistency_with_define = "divergent"
                only_in_define = define_sources_vars - code_sources_set
                only_in_code = code_sources_set - define_sources_vars
                note_parts = []
                if only_in_define:
                    note_parts.append(f"define.xml中有但代码未用: {', '.join(only_in_define)}")
                if only_in_code:
                    note_parts.append(f"代码中用但define.xml未说明: {', '.join(only_in_code)}")
                node.consistency_note = "; ".join(note_parts)
        elif define_sources:
            node.consistency_with_define = "missing"
            node.consistency_note = "define.xml有来源说明，但未在代码中找到对应衍生逻辑"
        elif derivation_steps:
            node.consistency_with_define = "missing"
            node.consistency_note = "代码中有衍生逻辑，但define.xml未说明来源"

    def _find_in_lineage(
        self,
        node_key: str,
        lineage: dict[str, Any],
    ) -> list[str]:
        """在血缘关系中查找来源"""
        sources = []

        for edge in lineage.get("edges", []):
            # 节点 ID 可带材料版本前缀，但变量名必须按完整数据集.变量匹配。
            target = str(edge.get("to", ""))
            if target == node_key or target.endswith("." + node_key):
                sources.append(edge["from"])

        return sources

    def _find_derivation_in_steps(
        self,
        node: VariableTraceNode,
        steps: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        """在程序步骤中查找变量衍生逻辑"""
        derivation_steps = []

        for step in steps:
            # 检查步骤是否写入目标数据集
            if node.dataset.upper() not in [ds.upper() for ds in step.get("writes", [])]:
                continue

            # 检查步骤中是否有对目标变量的赋值
            source = step.get("source", "")

            # 查找赋值语句
            import re
            assignment_pattern = rf"\b{re.escape(node.variable)}\s*="
            if re.search(assignment_pattern, source, re.IGNORECASE):
                derivation_steps.append(step)

        return derivation_steps

    def _extract_sources_from_step(
        self,
        step: dict[str, Any],
        target_variable: str,
    ) -> list[str]:
        """只从当前目标变量的赋值语句中提取源变量"""
        import re

        # 读取的数据集
        read_datasets = step.get("reads", [])

        # 从源码中提取变量引用（简化实现）
        source = step.get("source", "")

        # 提取赋值语句右侧的变量
        variables = set()

        # 一个 DATA 步骤可能同时赋值 AVAL 和 AVALC，不能混用两者的来源。
        assignment_pattern = rf"\b{re.escape(target_variable)}\s*=\s*([^;]+)"
        for match in re.finditer(assignment_pattern, source, re.IGNORECASE):
            rhs = match.group(1)
            # 从右侧提取变量名（排除函数名、关键字等）
            rhs_vars = re.findall(r"\b([A-Z][A-Z0-9_]{1,31})\b", rhs)
            variables.update(rhs_vars)

        return list(variables)[:10]  # 限制数量

    def _infer_dataset(
        self,
        variable: str,
        step: dict[str, Any],
    ) -> str:
        """推断变量所属数据集"""
        # 简化实现：从步骤读取的数据集中推断
        reads = step.get("reads", [])
        if reads:
            return reads[0]  # 返回第一个读取的数据集
        return "UNKNOWN"

    def _is_sdtm_dataset(self, dataset: str) -> bool:
        """判断是否为SDTM数据集"""
        # 常见SDTM域
        sdtm_domains = {
            "DM", "AE", "CM", "EX", "LB", "VS", "EG", "MH", "DS", "SV",
            "PE", "QS", "SC", "SE", "SU", "TA", "TD", "TE", "TI", "TS", "TV",
        }
        return dataset.upper() in sdtm_domains

    def _find_related_rule(
        self,
        node: VariableTraceNode,
        rules: list[dict[str, Any]],
    ) -> Optional[dict[str, Any]]:
        """查找与变量相关的规则"""
        for rule in rules:
            if node.variable.upper() in rule["text"].upper():
                return rule
        return None

    def _collect_all_nodes(
        self,
        root: VariableTraceNode,
        visited: Optional[set] = None,
    ) -> list[VariableTraceNode]:
        """收集所有节点（深度优先遍历）"""
        if visited is None:
            visited = set()

        nodes = []
        node_key = f"{root.dataset}.{root.variable}"

        if node_key in visited:
            return nodes

        visited.add(node_key)
        nodes.append(root)

        for child in root.derived_from:
            nodes.extend(self._collect_all_nodes(child, visited))

        return nodes

    def _check_consistency(
        self,
        nodes: list[VariableTraceNode],
        lineage: dict[str, Any],
    ) -> dict[str, Any]:
        """检查整体一致性"""
        total = len(nodes)
        consistent = sum(1 for n in nodes if n.consistency_with_define == "consistent")
        divergent = sum(1 for n in nodes if n.consistency_with_define == "divergent")
        missing = sum(1 for n in nodes if n.consistency_with_define == "missing")
        unknown = total - consistent - divergent - missing

        if total == 0 or unknown == total:
            overall_status = "insufficient_evidence"
        elif divergent > 0:
            overall_status = "divergent"
        elif missing > 0 or unknown > 0:
            overall_status = "partial"
        else:
            overall_status = "consistent"

        return {
            "total_variables": total,
            "consistent_count": consistent,
            "divergent_count": divergent,
            "missing_count": missing,
            "unknown_count": unknown,
            "overall_status": overall_status,
            "summary": f"{consistent}/{total}个变量有一致依据，{divergent}个存在差异，{missing}个缺少对照依据，{unknown}个尚无可判断证据",
        }

    def _build_trace_chain(
        self,
        root: VariableTraceNode,
    ) -> list[dict[str, Any]]:
        """构建追溯链（按层级组织）"""
        levels: dict[int, list[VariableTraceNode]] = {}

        def collect_by_level(node: VariableTraceNode, visited: set):
            key = f"{node.dataset}.{node.variable}"
            if key in visited:
                return
            visited.add(key)

            if node.level not in levels:
                levels[node.level] = []
            levels[node.level].append(node)

            for child in node.derived_from:
                collect_by_level(child, visited)

        collect_by_level(root, set())

        # 按层级组织
        chain = []
        for level in sorted(levels.keys()):
            chain.append({
                "level": level,
                "level_name": "目标变量" if level == 0 else
                             f"中间变量 L{level}" if level < max(levels.keys()) else
                             "SDTM源变量",
                "variables": [node.to_dict() for node in levels[level]],
            })

        return chain

    def _generate_visualization(
        self,
        root: VariableTraceNode,
    ) -> dict[str, Any]:
        """生成可视化数据（节点和边）"""
        nodes = []
        edges = []
        visited = set()

        def traverse(node: VariableTraceNode):
            key = f"{node.dataset}.{node.variable}"
            if key in visited:
                return
            visited.add(key)

            # 添加节点
            nodes.append({
                "id": key,
                "label": f"{node.dataset}.{node.variable}",
                "type": node.node_type,
                "level": node.level,
                "consistency": node.consistency_with_define,
            })

            # 添加边
            for child in node.derived_from:
                child_key = f"{child.dataset}.{child.variable}"
                edges.append({
                    "from": child_key,
                    "to": key,
                    "label": "衍生",
                })
                traverse(child)

        traverse(root)

        return {
            "nodes": nodes,
            "edges": edges,
        }


def trace_primary_endpoint(
    endpoint_variable: str,
    endpoint_dataset: str,
    steps: list[dict[str, Any]],
    lineage: dict[str, Any],
    rules: Optional[list[dict[str, Any]]] = None,
) -> dict[str, Any]:
    """追溯主要疗效指标变量

    这是一个便捷函数，用于追溯主要疗效指标。

    Args:
        endpoint_variable: 主要疗效指标变量名
        endpoint_dataset: 数据集名
        steps: 程序步骤列表
        lineage: 变量血缘关系
        rules: 规则列表

    Returns:
        追溯结果
    """
    tracer = VariableTracer()
    return tracer.trace_variable(
        target_variable=endpoint_variable,
        target_dataset=endpoint_dataset,
        steps=steps,
        lineage=lineage,
        rules=rules,
    )
