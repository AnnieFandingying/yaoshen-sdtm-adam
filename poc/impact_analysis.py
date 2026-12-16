"""材料变化影响分析模块

符合《SDTM到ADaM规则与程序核验方案》第8.3节要求：
材料、规则或源码版本更新后，通过关联记录定位受影响的变量关系、比对结果及生成程序。
保留旧版本和原确认记录，标明需要重新核验的范围。
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any, Optional


class MaterialChangeRecord:
    """材料变化记录"""

    def __init__(
        self,
        material_id: str,
        material_role: str,
        old_sha256: str,
        new_sha256: str,
        changed_at: Optional[str] = None,
    ):
        self.material_id = material_id
        self.material_role = material_role
        self.old_sha256 = old_sha256
        self.new_sha256 = new_sha256
        self.changed_at = changed_at or datetime.now().isoformat()

        # 受影响的项目（由ImpactAnalyzer填充）
        self.affected_mappings: list[str] = []
        self.affected_rules: list[str] = []
        self.affected_programs: list[str] = []
        self.affected_sensitivity_programs: list[str] = []
        self.revalidated_items: dict[str, list[str]] = {}

        # 变化摘要（由分析器填充）
        self.change_summary: Optional[dict[str, Any]] = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "material_id": self.material_id,
            "material_role": self.material_role,
            "old_sha256": self.old_sha256,
            "new_sha256": self.new_sha256,
            "changed_at": self.changed_at,
            "affected_mappings": self.affected_mappings,
            "affected_rules": self.affected_rules,
            "affected_programs": self.affected_programs,
            "affected_sensitivity_programs": self.affected_sensitivity_programs,
            "revalidated_items": self.revalidated_items,
            "change_summary": self.change_summary,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> MaterialChangeRecord:
        record = cls(
            material_id=data["material_id"],
            material_role=data["material_role"],
            old_sha256=data["old_sha256"],
            new_sha256=data["new_sha256"],
            changed_at=data.get("changed_at"),
        )
        record.affected_mappings = list(data.get("affected_mappings", []))
        record.affected_rules = list(data.get("affected_rules", []))
        record.affected_programs = list(data.get("affected_programs", []))
        record.affected_sensitivity_programs = list(data.get("affected_sensitivity_programs", []))
        record.revalidated_items = {key:list(values) for key,values in data.get("revalidated_items", {}).items()}
        record.change_summary = data.get("change_summary")
        return record


class ImpactAnalyzer:
    """材料变化影响分析器

    负责追踪材料版本变化，分析受影响的关联对象，并标记需要重新核验的范围。
    """

    def __init__(self, change_history_path: Optional[str] = None):
        """初始化分析器

        Args:
            change_history_path: 变化历史存储路径
        """
        if change_history_path is None:
            project_root = Path(__file__).parent.parent
            change_history_path = project_root / "knowledge_db" / "change_history.json"

        self.change_history_path = Path(change_history_path)
        self.change_history_path.parent.mkdir(parents=True, exist_ok=True)

        # 加载历史记录
        self.change_history: list[dict[str, Any]] = self._load_history()

    def analyze_material_change(
        self,
        material_id: str,
        material_role: str,
        old_sha256: str,
        new_sha256: str,
        analysis_context: dict[str, Any],
    ) -> MaterialChangeRecord:
        """分析材料变化的影响范围

        Args:
            material_id: 材料标识
            material_role: 材料角色（'sdtm_define' | 'adam_define' | 'screened_rules' | 'applicant_sas'）
            old_sha256: 旧版本SHA256
            new_sha256: 新版本SHA256
            analysis_context: 分析上下文，包含：
                - 'rules': 当前所有规则
                - 'mappings': 当前所有变量映射
                - 'programs': 当前所有生成程序
                - 'lineage': 变量血缘关系

        Returns:
            变化记录对象
        """
        for history_item in reversed(self.change_history):
            if (
                history_item.get("material_id") == material_id
                and history_item.get("material_role") == material_role
                and history_item.get("old_sha256") == old_sha256
                and history_item.get("new_sha256") == new_sha256
            ):
                return MaterialChangeRecord.from_dict(history_item)

        # 创建变化记录
        record = MaterialChangeRecord(
            material_id=material_id,
            material_role=material_role,
            old_sha256=old_sha256,
            new_sha256=new_sha256,
        )

        # 根据材料角色进行不同的影响分析
        if material_role in {"sdtm_define", "adam_define"}:
            self._analyze_define_change(record, analysis_context)
        elif material_role == "screened_rules":
            self._analyze_rules_change(record, analysis_context)
        elif material_role in {"applicant_sas", "main_analysis_sas"}:
            self._analyze_sas_change(record, analysis_context)

        # 保存到历史
        self.change_history.append(record.to_dict())
        self._save_history()

        return record

    def _analyze_define_change(
        self,
        record: MaterialChangeRecord,
        context: dict[str, Any],
    ) -> None:
        """分析define.xml变化的影响"""
        lineage = context.get("lineage", {})
        mappings = context.get("mappings", [])
        programs = context.get("programs", [])

        # 1. 识别受影响的变量血缘关系
        affected_edges = []
        for edge in lineage.get("edges", []):
            if (edge.get("source_file", "").endswith(record.material_id) or
                record.material_id in edge.get("source_material_version", "")):
                affected_edges.append(edge["from"] + " → " + edge["to"])

        # 2. 识别受影响的变量映射
        for mapping in mappings:
            # 检查映射是否依赖此define.xml
            mapping_materials = mapping.get("materials", [])
            if any(record.material_id in mat for mat in mapping_materials):
                mapping_id = f"{mapping.get('target_dataset')}.{mapping.get('target_variable')}"
                record.affected_mappings.append(mapping_id)

        # 3. 识别受影响的生成程序
        for program in programs:
            # 检查程序是否使用了受影响的映射
            program_materials = program.get("materials", [])
            if any(record.material_id in mat[0] if isinstance(mat, tuple) else record.material_id in mat
                   for mat in program_materials):
                program_id = program.get("program_sha256", "")[:16]
                record.affected_programs.append(program_id)

        # 4. 生成变化摘要
        record.change_summary = {
            "type": "define.xml更新",
            "affected_edges_count": len(affected_edges),
            "affected_edges_sample": affected_edges[:5],
            "affected_mappings_count": len(record.affected_mappings),
            "affected_programs_count": len(record.affected_programs),
            "recommendation": "请重新核验受影响的变量映射和生成程序，确保它们仍与更新后的define.xml一致。",
        }

    def _analyze_rules_change(
        self,
        record: MaterialChangeRecord,
        context: dict[str, Any],
    ) -> None:
        """分析规则文档变化的影响"""
        rules = context.get("rules", [])
        programs = context.get("programs", [])

        # 1. 识别受影响的规则
        for rule in rules:
            if rule.get("source_sha256") == record.old_sha256:
                record.affected_rules.append(rule["id"])

        # 2. 识别使用这些规则的程序
        for program in programs:
            confirmed_rules = program.get("confirmed_rule_ids", [])
            if any(rule_id in confirmed_rules for rule_id in record.affected_rules):
                program_id = program.get("program_sha256", "")[:16]
                record.affected_programs.append(program_id)

        # 3. 识别敏感性程序
        sensitivity_programs = context.get("sensitivity_programs", [])
        for sens_prog in sensitivity_programs:
            if sens_prog.get("adjustment_rule_id") in record.affected_rules:
                record.affected_sensitivity_programs.append(sens_prog.get("program_sha256", "")[:16])

        # 4. 生成变化摘要
        record.change_summary = {
            "type": "规则文档更新",
            "affected_rules_count": len(record.affected_rules),
            "affected_rules_sample": record.affected_rules[:5],
            "affected_programs_count": len(record.affected_programs),
            "affected_sensitivity_count": len(record.affected_sensitivity_programs),
            "recommendation": f"规则文档已更新，涉及{len(record.affected_rules)}条规则。"
                             f"请重新核验{len(record.affected_programs)}个程序和{len(record.affected_sensitivity_programs)}个敏感性程序。",
        }

    def _analyze_sas_change(
        self,
        record: MaterialChangeRecord,
        context: dict[str, Any],
    ) -> None:
        """分析申请人SAS程序变化的影响"""
        # 申请人程序变化主要影响程序解读与SAP比对结果
        record.change_summary = {
            "type": "申请人程序更新",
            "recommendation": "申请人程序已更新，需要重新进行程序解读与SAP比对（阶段二）。"
                             "如果已生成复核程序，建议重新核对与申请人程序的一致性。",
        }

    def compare_define_versions(
        self,
        old_content: dict[str, Any],
        new_content: dict[str, Any],
    ) -> dict[str, Any]:
        """比较define.xml的两个版本，识别具体变化

        Args:
            old_content: 旧版本解析结果
            new_content: 新版本解析结果

        Returns:
            变化详情
        """
        old_vars = {f"{v['dataset']}.{v['variable']}": v
                    for v in old_content.get("variables", [])}
        new_vars = {f"{v['dataset']}.{v['variable']}": v
                    for v in new_content.get("variables", [])}

        # 识别新增、删除、修改的变量
        added = set(new_vars.keys()) - set(old_vars.keys())
        removed = set(old_vars.keys()) - set(new_vars.keys())
        common = set(old_vars.keys()) & set(new_vars.keys())

        modified = []
        for var_key in common:
            old_var = old_vars[var_key]
            new_var = new_vars[var_key]

            changes = []
            if old_var.get("label") != new_var.get("label"):
                changes.append(f"标签: {old_var.get('label')} → {new_var.get('label')}")
            if old_var.get("type") != new_var.get("type"):
                changes.append(f"类型: {old_var.get('type')} → {new_var.get('type')}")
            if old_var.get("origin_text") != new_var.get("origin_text"):
                changes.append(f"来源说明变化")

            if changes:
                modified.append({
                    "variable": var_key,
                    "changes": changes,
                })

        return {
            "added_variables": list(added),
            "removed_variables": list(removed),
            "modified_variables": modified,
            "summary": f"新增{len(added)}个变量，删除{len(removed)}个变量，修改{len(modified)}个变量定义。",
        }

    def get_revalidation_checklist(
        self,
        material_id: str,
    ) -> dict[str, Any]:
        """获取特定材料变化后的重新核验清单

        Args:
            material_id: 材料标识

        Returns:
            重新核验清单
        """
        # 查找该材料的最近变化记录
        recent_changes = [
            change for change in self.change_history
            if change["material_id"] == material_id
        ]

        if not recent_changes:
            return {
                "material_id": material_id,
                "has_changes": False,
                "checklist": [],
            }

        latest_change = recent_changes[-1]

        checklist = []

        revalidated = latest_change.get("revalidated_items", {})

        # 根据受影响的项目生成清单
        pending_mappings = [item for item in latest_change["affected_mappings"] if item not in revalidated.get("mappings", [])]
        pending_rules = [item for item in latest_change["affected_rules"] if item not in revalidated.get("rules", [])]
        pending_programs = [item for item in latest_change["affected_programs"] if item not in revalidated.get("programs", [])]
        pending_sensitivity = [item for item in latest_change["affected_sensitivity_programs"] if item not in revalidated.get("sensitivity_programs", [])]

        if pending_mappings:
            checklist.append({
                "category": "变量映射",
                "action": "重新核验",
                "items": pending_mappings,
                "count": len(pending_mappings),
                "priority": "高",
            })

        if pending_rules:
            checklist.append({
                "category": "确认规则",
                "action": "重新核验",
                "items": pending_rules,
                "count": len(pending_rules),
                "priority": "高",
            })

        if pending_programs:
            checklist.append({
                "category": "生成程序",
                "action": "重新生成并核验",
                "items": pending_programs,
                "count": len(pending_programs),
                "priority": "高",
            })

        if pending_sensitivity:
            checklist.append({
                "category": "敏感性程序",
                "action": "重新生成",
                "items": pending_sensitivity,
                "count": len(pending_sensitivity),
                "priority": "中",
            })

        return {
            "material_id": material_id,
            "material_role": latest_change["material_role"],
            "changed_at": latest_change["changed_at"],
            "has_changes": True,
            "has_pending": bool(checklist),
            "change_summary": latest_change.get("change_summary", {}),
            "checklist": checklist,
            "total_items": sum(item["count"] for item in checklist),
        }

    def mark_items_revalidated(
        self,
        material_id: str,
        item_category: str,
        item_ids: list[str],
    ) -> None:
        """标记项目已重新核验

        Args:
            material_id: 材料标识
            item_category: 项目类别（'mappings' | 'rules' | 'programs' | 'sensitivity_programs'）
            item_ids: 已核验的项目ID列表
        """
        allowed_categories = {"mappings", "rules", "programs", "sensitivity_programs"}
        if item_category not in allowed_categories:
            raise ValueError("未知的重新核验项目类别")
        if not isinstance(item_ids, list) or any(not isinstance(item, str) for item in item_ids):
            raise ValueError("重新核验项目编号必须是字符串列表")
        latest = next((item for item in reversed(self.change_history) if item.get("material_id") == material_id), None)
        if latest is None:
            raise ValueError("找不到该材料的变化记录")
        affected_key = {
            "mappings": "affected_mappings",
            "rules": "affected_rules",
            "programs": "affected_programs",
            "sensitivity_programs": "affected_sensitivity_programs",
        }[item_category]
        affected = set(latest.get(affected_key, []))
        if not set(item_ids).issubset(affected):
            raise ValueError("提交的重新核验项目不属于该材料的影响清单")
        prior = set(latest.get("revalidated_items", {}).get(item_category, []))
        latest.setdefault("revalidated_items", {})[item_category] = sorted(prior | set(item_ids))
        self._save_history()

    def _load_history(self) -> list[dict[str, Any]]:
        """加载变化历史"""
        if not self.change_history_path.exists():
            return []

        try:
            with open(self.change_history_path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return []

    def _save_history(self) -> None:
        """保存变化历史"""
        with open(self.change_history_path, "w", encoding="utf-8") as f:
            json.dump(self.change_history, f, ensure_ascii=False, indent=2)


# 全局单例
_analyzer: Optional[ImpactAnalyzer] = None


def get_impact_analyzer() -> ImpactAnalyzer:
    """获取全局影响分析器"""
    global _analyzer
    if _analyzer is None:
        _analyzer = ImpactAnalyzer()
    return _analyzer
