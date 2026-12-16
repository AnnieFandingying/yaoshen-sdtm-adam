"""集成新功能模块到现有SDTM审查流程

本文件展示如何将新增的5个功能模块集成到现有的sdtm_review.py中。
"""

from typing import Any

# 导入新模块
from .impact_analysis import get_impact_analyzer, ImpactAnalyzer
from .enhanced_comparison import enhance_rule_comparison
from .variable_tracer import trace_primary_endpoint, VariableTracer
from .comprehensive_risk_detection import enhanced_risk_detection


# ============================================================================
# 集成示例1：在analyze_sdtm_review()中增强规则比对
# ============================================================================

def analyze_sdtm_review_enhanced(documents: list[dict[str, Any]]) -> dict[str, Any]:
    """增强版的SDTM审查分析函数

    在原有功能基础上，增加：
    1. 详细的SAP比对（三种结果区分）
    2. AI调用可追溯性记录
    3. 材料变化检测
    """
    from .sdtm_review import analyze_sdtm_review as original_analyze

    result = original_analyze(documents)

    # 增强1：使用详细的规则比对
    rules = result.get("rules", [])
    steps = result.get("applicant_program", {}).get("steps", [])

    if rules and steps:
        enhanced_comparisons = enhance_rule_comparison(rules, steps)
        for comparison in enhanced_comparisons:
            comparison["review_label"] = {
                "consistent": "一致候选",
                "divergent": "差异线索",
                "insufficient_evidence": "证据不足",
            }.get(comparison.get("comparison_result"), "待核")
            comparison["method_note"] = "规则关键词与静态代码特征关联结果，须回看完整源码和规则原文后人工确认。"
        result["enhanced_rule_comparisons"] = enhanced_comparisons

        # 统计比对结果
        comparison_summary = {
            "total": len(enhanced_comparisons),
            "consistent": sum(1 for c in enhanced_comparisons if c["comparison_result"] == "consistent"),
            "divergent": sum(1 for c in enhanced_comparisons if c["comparison_result"] == "divergent"),
            "insufficient": sum(1 for c in enhanced_comparisons if c["comparison_result"] == "insufficient_evidence"),
        }
        result["comparison_summary"] = comparison_summary

    # Scan the submitted SAS source, not only the generated candidate program.
    # Every hit remains an advisory review cue until a reviewer confirms impact.
    enhanced_risks = []
    for document in documents:
        if document.get("role") not in {"applicant_sas", "main_analysis_sas"}:
            continue
        enhanced_risks.extend(
            enhanced_risk_detection(
                source=document.get("text", ""),
                filename=document.get("filename", "未命名 SAS 源码"),
                confirmed_rules=[rule for rule in rules if rule.get("confirmed")],
            )
        )
    result["enhanced_risks"] = enhanced_risks
    result["enhanced_risk_summary"] = {
        "total": len(enhanced_risks),
        "by_type": {
            risk_type: sum(1 for finding in enhanced_risks if finding.get("risk_type") == risk_type)
            for risk_type in sorted({finding.get("risk_type", "未分类") for finding in enhanced_risks})
        },
        "note": "静态扫描候选，不能单独认定为程序错误。",
    }

    # 增强2：检测材料变化
    analyzer = get_impact_analyzer()

    # 检查每个材料是否有历史变化记录
    change_alerts = []
    for material in documents:
        material_id = material.get("filename", "")
        checklist = analyzer.get_revalidation_checklist(material_id)
        if checklist.get("has_changes"):
            change_alerts.append(checklist)

    if change_alerts:
        result["material_change_alerts"] = change_alerts
        result["blockers"].append(
            f"检测到{len(change_alerts)}份材料有历史变化记录，请查看重新核验清单"
        )

    return result


# ============================================================================
# 集成示例2：在generate_sdtm_program()中增加追溯和追踪
# ============================================================================

def generate_sdtm_program_enhanced(
    documents: list[dict[str, Any]],
    payload: dict[str, Any],
    enable_ai_tracing: bool = True,
) -> dict[str, Any]:
    """Generate a deterministic candidate and attach static review evidence.

    This path never calls a model. The legacy flag remains accepted so older
    clients do not break, but its value does not create a model-call manifest.
    """
    del enable_ai_tracing
    from .sdtm_review import generate_sdtm_program as original_generate
    from .sdtm_review import analyze_sdtm_review

    analysis = analyze_sdtm_review(documents)
    result = original_generate(documents, payload)
    enhanced_risks = enhanced_risk_detection(
        source=result["program"],
        filename="generated_program.sas",
        confirmed_rules=payload.get("confirmed_rule_ids", []),
    )
    result["enhanced_risks"] = enhanced_risks
    result["enhanced_risk_summary"] = {
        "total": len(enhanced_risks),
        "by_severity": {
            "高优先级待核": sum(1 for risk in enhanced_risks if risk["severity"] == "高优先级待核"),
            "待核风险": sum(1 for risk in enhanced_risks if risk["severity"] == "待核风险"),
            "信息": sum(1 for risk in enhanced_risks if risk["severity"] == "信息"),
        },
        "source": "generated_program.sas",
        "note": "生成程序的静态扫描候选；不是模型调用或 SAS 执行验证。",
    }

    traces = []
    tracer_obj = VariableTracer()
    for var_spec in payload.get("primary_endpoint_variables", []):
        traces.append(tracer_obj.trace_variable(
            target_variable=var_spec["variable"],
            target_dataset=var_spec["dataset"],
            steps=analysis["applicant_program"]["steps"],
            lineage=analysis["lineage"],
            rules=analysis["rules"],
        ))
    if traces:
        result["variable_traces"] = traces

    result["model_invoked"] = False
    result["generation_trace"] = {
        "engine": "deterministic_sas_template",
        "program_sha256": result["program_sha256"],
        "materials": [
            {"filename": doc.get("filename", ""), "sha256": doc.get("sha256", "")}
            for doc in documents
        ],
    }
    return result


# ============================================================================
# 集成示例3：材料更新时触发影响分析
# ============================================================================

def handle_material_update(
    material_id: str,
    material_role: str,
    old_sha256: str,
    new_sha256: str,
    current_project_state: dict[str, Any],
) -> dict[str, Any]:
    """处理材料更新，自动进行影响分析

    Args:
        material_id: 材料标识
        material_role: 材料角色
        old_sha256: 旧版本哈希
        new_sha256: 新版本哈希
        current_project_state: 当前项目状态（规则、映射、程序等）

    Returns:
        影响分析结果和重新核验清单
    """
    analyzer = get_impact_analyzer()

    # 执行影响分析
    change_record = analyzer.analyze_material_change(
        material_id=material_id,
        material_role=material_role,
        old_sha256=old_sha256,
        new_sha256=new_sha256,
        analysis_context={
            "rules": current_project_state.get("rules", []),
            "mappings": current_project_state.get("mappings", []),
            "programs": current_project_state.get("programs", []),
            "lineage": current_project_state.get("lineage", {}),
            "sensitivity_programs": current_project_state.get("sensitivity_programs", []),
        },
    )

    # 获取重新核验清单
    checklist = analyzer.get_revalidation_checklist(material_id)

    return {
        "change_record": change_record.to_dict(),
        "revalidation_checklist": checklist,
        "requires_immediate_action": bool(checklist.get("has_pending", checklist.get("total_items", 0) > 0)),
    }


# ============================================================================
# 集成示例4：追溯主要疗效指标
# ============================================================================

def trace_efficacy_endpoints(
    analysis_result: dict[str, Any],
    endpoint_specs: list[dict[str, str]],
) -> dict[str, Any]:
    """追溯所有主要疗效指标变量

    Args:
        analysis_result: analyze_sdtm_review()的结果
        endpoint_specs: 端点规格列表，每项包含 {"variable": "...", "dataset": "..."}

    Returns:
        所有端点的追溯结果
    """
    traces = []

    for spec in endpoint_specs:
        trace_result = trace_primary_endpoint(
            endpoint_variable=spec["variable"],
            endpoint_dataset=spec["dataset"],
            steps=analysis_result["applicant_program"]["steps"],
            lineage=analysis_result["lineage"],
            rules=analysis_result.get("rules"),
        )

        traces.append({
            "endpoint": f"{spec['dataset']}.{spec['variable']}",
            "trace": trace_result,
        })

    # 汇总一致性
    overall_consistency = {
        "total_endpoints": len(traces),
        "fully_consistent": sum(
            1 for t in traces
            if t["trace"]["consistency"]["overall_status"] == "consistent"
        ),
        "has_divergence": sum(
            1 for t in traces
            if t["trace"]["consistency"]["divergent_count"] > 0
        ),
    }

    return {
        "traces": traces,
        "overall_consistency": overall_consistency,
    }


# ============================================================================
# 完整的增强工作流示例
# ============================================================================

def complete_enhanced_workflow(documents: list[dict[str, Any]]) -> dict[str, Any]:
    """完整的增强审查工作流

    这个函数展示如何将所有新功能整合到一个完整的工作流中。
    """
    # 阶段一和阶段二：分析（增强版）
    print("执行增强的SDTM审查分析...")
    analysis = analyze_sdtm_review_enhanced(documents)

    # 检查材料变化警报
    if "material_change_alerts" in analysis:
        print(f"⚠️ 警告：检测到 {len(analysis['material_change_alerts'])} 份材料有历史变化")
        for alert in analysis["material_change_alerts"]:
            print(f"  - {alert['material_id']}: 需重新核验 {alert['total_items']} 项")

    # 检查增强的规则比对结果
    if "enhanced_rule_comparisons" in analysis:
        summary = analysis["comparison_summary"]
        print(f"\n规则比对结果：")
        print(f"  一致: {summary['consistent']}")
        print(f"  差异: {summary['divergent']}")
        print(f"  证据不足: {summary['insufficient']}")

    # 阶段三：生成程序（增强版）
    # 假设用户已确认规则和映射
    payload = {
        "confirmed_rule_ids": ["RULE-001", "RULE-002"],  # 示例
        "mappings": [],  # 示例
        "primary_endpoint_variables": [
            {"variable": "AVAL", "dataset": "ADTTE"},
        ],
    }

    print("\n生成增强的复核程序...")
    program_result = generate_sdtm_program_enhanced(
        documents=documents,
        payload=payload,
        enable_ai_tracing=True,
    )

    # 检查增强的风险
    if "enhanced_risks" in program_result:
        risk_summary = program_result["enhanced_risk_summary"]
        print(f"\n风险检测结果：")
        print(f"  高优先级: {risk_summary['by_severity']['高优先级待核']}")
        print(f"  待核: {risk_summary['by_severity']['待核风险']}")
        print(f"  信息: {risk_summary['by_severity']['信息']}")

    # 检查变量追溯
    if "variable_traces" in program_result:
        print(f"\n主要疗效指标追溯：")
        for trace in program_result["variable_traces"]:
            consistency = trace["consistency"]
            print(f"  {trace['target']}: {consistency['summary']}")

    # 返回完整结果
    return {
        "analysis": analysis,
        "program": program_result,
        "summary": {
            "rules_analyzed": len(analysis.get("rules", [])),
            "programs_generated": 1,
            "risks_identified": len(program_result.get("enhanced_risks", [])),
            "variables_traced": len(program_result.get("variable_traces", [])),
            "material_changes_detected": len(analysis.get("material_change_alerts", [])),
        },
    }


# ============================================================================
# 使用说明
# ============================================================================

"""
使用示例：

1. 基本使用（替换原有函数）：

   from poc.integration import analyze_sdtm_review_enhanced

   result = analyze_sdtm_review_enhanced(documents)

2. 启用AI追踪的程序生成：

   from poc.integration import generate_sdtm_program_enhanced

   program = generate_sdtm_program_enhanced(
       documents=docs,
       payload=payload,
       enable_ai_tracing=True,
   )

   # 获取追溯清单
   manifest_path = program["ai_traceability"]["manifest_path"]

3. 处理材料更新：

   from poc.integration import handle_material_update

   impact = handle_material_update(
       material_id="define_adam_v2.xml",
       material_role="adam_define",
       old_sha256="abc123...",
       new_sha256="def456...",
       current_project_state=current_state,
   )

   if impact["requires_immediate_action"]:
       print("需要重新核验！")
       print(impact["revalidation_checklist"])

4. 追溯主要疗效指标：

   from poc.integration import trace_efficacy_endpoints

   traces = trace_efficacy_endpoints(
       analysis_result=analysis,
       endpoint_specs=[
           {"variable": "AVAL", "dataset": "ADTTE"},
           {"variable": "AVALC", "dataset": "ADRS"},
       ],
   )

5. 完整工作流：

   from poc.integration import complete_enhanced_workflow

   result = complete_enhanced_workflow(documents)
"""
