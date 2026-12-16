"""A bounded tool-orchestration agent for review preparation.

The agent plans and invokes local deterministic tools, then returns evidence,
mapping suggestions, blockers, and a human-review handoff. It never approves
rules, generates or executes SAS, or mutates a reusable knowledge base.
"""

from __future__ import annotations

import re
import time
from typing import Any, Callable

from .documents import metadata_lineage, parse_define_xml, parse_sas_risks, propose_rules
from .generation import TASKS
from .llm import (
    ModelServiceError,
    RULE_DOCUMENT_KINDS,
    SAS_DOCUMENT_KINDS,
    model_prompt_metadata,
    review_with_model,
    safe_model_config,
)
from .sdtm_review import _validate_documents
from .ai_traceability import get_tracer


TASK_RULES = {
    "baseline": {"analysis_population", "baseline"},
    "teae": {"analysis_population", "treatment", "safety"},
    "continuous": {"analysis_population", "efficacy", "missing"},
    "binary": {"analysis_population", "efficacy"},
    "km": {"analysis_population", "km"},
}

TASK_METHODS = {
    "baseline": {
        "method_id": "baseline_review",
        "version": "0.1.0",
        "checklist": ["分析集与治疗组有原文依据", "基线变量/访视规则已确认", "检查受试者唯一性、缺失和分类水平"],
    },
    "teae": {
        "method_id": "teae_incidence_review",
        "version": "0.1.0",
        "checklist": ["安全人群分母来自独立人群数据", "发生人数 n 与事件次数 e 分开", "检查去重键、零事件和 N=0"],
    },
    "continuous": {
        "method_id": "continuous_endpoint_review",
        "version": "0.1.0",
        "checklist": ["终点/访视及一人一行范围已确认", "基线、分析集、模型和缺失规则有依据", "核对效应方向与置信区间定义"],
    },
    "binary": {
        "method_id": "binary_endpoint_review",
        "version": "0.1.0",
        "checklist": ["应答定义与阈值有依据", "缺失计数规则与分析集已确认", "核对比较方向、零格和区间方法"],
    },
    "km": {
        "method_id": "single_endpoint_km_review",
        "version": "0.1.0",
        "checklist": ["终点和时间单位已确认", "事件/删失编码有原文依据", "核对删失规则、风险人数和未达中位数"],
    },
}

TASK_FIELDS = {
    "baseline": ["population_flag", "treatment", "subject", "age", "sex"],
    "teae": ["population_flag", "treatment", "subject", "treatment_emergent", "soc", "pt"],
    "continuous": ["population_flag", "treatment", "subject", "change", "baseline"],
    "binary": ["population_flag", "treatment", "subject", "response"],
    "km": ["population_flag", "treatment", "subject", "time", "event"],
}

MODEL_MANIFEST_TASKS = {
    "rule_candidates": "rule_extraction",
    "sas_explanation": "sas_explanation",
    "rule_code_comparison": "rule_comparison",
}

ALIASES = {
    "population_flag": {"FASFL": ("FAS", "全分析集"), "SAFFL": ("safety", "安全集"), "ITTFL": ("ITT", "意向治疗"), "EFFFL": ("efficacy", "疗效集")},
    "treatment": {"TRTAN": ("planned treatment", "随机治疗"), "TRT01AN": ("actual treatment", "实际治疗"), "TRT01PN": ("planned treatment", "随机治疗"), "TRTA": ("actual treatment", "实际治疗"), "ACTARM": ("actual treatment", "实际治疗"), "ARM": ("planned treatment", "随机治疗")},
    "subject": {"USUBJID": ("unique subject", "受试者编号"), "SUBJID": ("subject identifier", "受试者编号")},
    "age": {"AGE": ("age", "年龄")},
    "sex": {"SEX": ("sex", "性别")},
    "treatment_emergent": {"TRTEMFL": ("treatment emergent", "治疗期间")},
    "soc": {"AESOC": ("system organ class", "系统器官分类"), "AEBODSYS": ("body system", "系统器官分类")},
    "pt": {"AEDECOD": ("preferred term", "首选术语")},
    "change": {"CHG": ("change from baseline", "较基线变化")},
    "baseline": {"BASE": ("baseline value", "基线值")},
    "response": {"RESP": ("response", "应答"), "AVALC": ("response", "应答"), "RESPFL": ("response flag", "应答标志"), "CRIT1FL": ("criterion response", "应答")},
    "time": {"AVAL": ("analysis time", "分析时间")},
    "event": {"EVENT": ("event indicator", "事件标志")},
}

# These fields have a different meaning from the fixed templates' inputs.
# In particular, CNSR=0 commonly means an event, while our EVENT=0 is censored.
EXCLUDED_FIELDS = {"event": {"CNSR"}, "time": {"ADT", "AVALD"}, "change": {"PCHG", "AVAL"}}


class ReviewAgent:
    """Runs a fixed, inspectable plan and makes evidence-based branch decisions."""

    def __init__(self) -> None:
        self.trace: list[dict[str, Any]] = []

    def _invoke(self, tool: str, fn: Callable[..., Any], *args: Any, **kwargs: Any) -> Any:
        result = fn(*args, **kwargs)
        if tool == "extract_rule_evidence":
            summary = f"{sum(r['source'] != '' for r in result)} 条规则找到文件来源；{sum('未在已导入文本' in r['evidence'] for r in result)} 条缺少直接证据"
        elif tool == "inspect_define_xml":
            summary = f"{result['variable_count']} 个变量，{len(result['datasets'])} 个数据集"
        elif tool == "scan_applicant_sas":
            summary = f"发现 {len(result)} 条静态复核提示"
        else:
            summary = f"{len(result.get('nodes', []))} 个节点，{len(result.get('edges', []))} 条候选边"
        self.trace.append({"tool": tool, "status": "completed", "summary": summary})
        return result

    @staticmethod
    def _mapping_suggestions(define: dict[str, Any], task: str) -> list[dict[str, Any]]:
        suggestions = []
        variables = define.get("variables", [])
        datasets = sorted({v.get("dataset", "") for v in variables})
        preferred = {"baseline": "ADSL", "teae": "ADAE", "km": "ADTTE"}.get(task)
        if preferred in datasets:
            selected_dataset = preferred
        else:
            scores = {dataset: sum(any(v.get("dataset") == dataset and v.get("variable", "").upper() in ALIASES[role] for v in variables) for role in TASK_FIELDS[task]) for dataset in datasets}
            best_score = max(scores.values(), default=0)
            best_datasets = [dataset for dataset, score in scores.items() if score == best_score]
            selected_dataset = best_datasets[0] if len(best_datasets) == 1 else None
        # Every template reads a single input dataset; do not silently combine
        # a population flag from ADSL with outcomes from another dataset.
        variables = [v for v in variables if v.get("dataset") == selected_dataset]
        for role in TASK_FIELDS[task]:
            aliases = ALIASES.get(role, {})
            matches = []
            for variable in variables:
                name = variable.get("variable", "").upper()
                label = variable.get("label", "").lower()
                if name in EXCLUDED_FIELDS.get(role, set()):
                    continue
                if name in aliases:
                    matches.append((3, variable))
                    continue
                if any(term.lower() in label for terms in aliases.values() for term in terms):
                    matches.append((1, variable))
            matches.sort(key=lambda item: (-item[0], item[1].get("dataset", ""), item[1].get("variable", "")))
            top_matches = [item[1] for item in matches if item[0] == matches[0][0]] if matches else []
            best = top_matches[0] if len(top_matches) == 1 else None
            suggestions.append({
                "role": role,
                "candidate": best.get("variable") if best else None,
                "dataset": best.get("dataset") if best else None,
                "label": best.get("label", "") if best else "",
                "alternatives": [item[1].get("dataset", "") + "." + item[1].get("variable", "") for item in (matches[1:4] if best else matches[:4])],
                "confidence": "候选" if best else "未找到",
                "status": "待审阅员核对" if best else ("阻断：多个同等候选，须人工选择" if top_matches else "阻断：缺少映射或数据集不唯一"),
            })
        return suggestions

    @staticmethod
    def _verify_model_candidates(documents: list[dict[str, Any]], candidates: list[dict[str, Any]]) -> list[dict[str, Any]]:
        if not isinstance(candidates, list) or any(not isinstance(item, dict) for item in candidates):
            raise ValueError("模型候选必须是对象列表；未采纳结果")
        by_name = {doc.get("filename", ""): doc.get("text", "") for doc in documents}
        verified = []
        for index, candidate in enumerate(candidates):
            source = str(candidate.get("source") or "")
            evidence = re.sub(r"\s+", " ", str(candidate.get("evidence") or "")).strip()
            source_text = re.sub(r"\s+", " ", by_name.get(source, "")).strip()
            exact = bool(evidence and source_text and evidence.casefold() in source_text.casefold())
            verified.append({
                "id": "model_candidate_" + str(index + 1),
                "name": str(candidate.get("name", "模型提出的规则候选"))[:160],
                "status": "待人工确认",
                "evidence": evidence if exact else "模型提供的引文未能在所列原文件中精确匹配；请人工定位，不能据此确认。",
                "source": source if source in by_name else "模型未引用已上传文件",
                "question": str(candidate.get("question", ""))[:500],
                "evidence_verified": exact,
            })
        return verified

    @staticmethod
    def _verify_model_explanations(documents: list[dict[str, Any]], explanations: list[dict[str, Any]]) -> list[dict[str, Any]]:
        if not isinstance(explanations, list) or any(not isinstance(item, dict) for item in explanations):
            raise ValueError("模型解释结果不是对象列表；未采纳")
        by_name = {doc.get("filename", ""): doc.get("text", "") for doc in documents}
        verified = []
        for item in explanations:
            source = str(item.get("source") or "")
            quote = re.sub(r"\s+", " ", str(item.get("quote") or "")).strip()
            source_text = re.sub(r"\s+", " ", by_name.get(source, "")).strip()
            exact = bool(quote and source_text and quote.casefold() in source_text.casefold())
            verified.append({
                "source": source if source in by_name else "未定位文件",
                "quote": quote if exact else "模型引文未能在所选源码中精确匹配",
                "operation": str(item.get("operation", ""))[:160],
                "interpretation": str(item.get("interpretation", ""))[:500],
                "question": str(item.get("question", ""))[:500],
                "evidence_verified": exact,
                "status": "待人工核对" if exact else "引文未核实",
            })
        return verified

    @staticmethod
    def _verify_model_comparisons(documents: list[dict[str, Any]], comparisons: list[dict[str, Any]]) -> list[dict[str, Any]]:
        if not isinstance(comparisons, list) or any(not isinstance(item, dict) for item in comparisons):
            raise ValueError("模型比对结果不是对象列表；未采纳")
        by_name = {doc.get("filename", ""): doc for doc in documents}
        verified = []
        allowed_assessments = {"possible_match", "possible_difference", "insufficient_evidence"}
        for item in comparisons:
            rule_source = str(item.get("rule_source") or "")
            sas_source = str(item.get("sas_source") or "")
            rule_quote = re.sub(r"\s+", " ", str(item.get("rule_quote") or "")).strip()
            sas_quote = re.sub(r"\s+", " ", str(item.get("sas_quote") or "")).strip()
            rule_text = re.sub(r"\s+", " ", by_name.get(rule_source, {}).get("text", "")).strip()
            sas_text = re.sub(r"\s+", " ", by_name.get(sas_source, {}).get("text", "")).strip()
            rule_verified = bool(rule_quote and rule_text and rule_quote.casefold() in rule_text.casefold())
            sas_verified = bool(sas_quote and sas_text and sas_quote.casefold() in sas_text.casefold())
            assessment = str(item.get("candidate_assessment", "insufficient_evidence"))
            if assessment not in allowed_assessments:
                assessment = "insufficient_evidence"
            verified.append({
                "rule_source": rule_source if rule_source in by_name else "未定位规则文件",
                "rule_quote": rule_quote if rule_verified else "规则引文未能在所选原文中精确匹配",
                "sas_source": sas_source if sas_source in by_name else "未定位 SAS 文件",
                "sas_quote": sas_quote if sas_verified else "代码引文未能在所选源码中精确匹配",
                "candidate_assessment": assessment if rule_verified and sas_verified else "insufficient_evidence",
                "question": str(item.get("question", ""))[:500],
                "evidence_verified": rule_verified and sas_verified,
                "status": "待人工核对" if rule_verified and sas_verified else "证据未核实",
            })
        return verified

    def run(
        self,
        documents: list[dict[str, Any]],
        task: str,
        use_model: bool = False,
        model_source_indices: list[int] | None = None,
        model_task: str = "rule_candidates",
    ) -> dict[str, Any]:
        if task not in TASKS:
            raise ValueError("未知 Agent 复核任务")
        documents, role_notes = _validate_documents(documents)
        self.trace = []
        plan = ["提取规则证据", "读取 ADaM 定义并提出变量映射", "扫描申请人 SAS 风险", "构造候选数据依赖", "检查阻断条件并交给审阅员"]
        method = TASK_METHODS[task]
        self.trace.append({
            "tool": "apply_task_method",
            "status": "completed",
            "summary": f"应用 {method['method_id']}@{method['version']} 检查清单；未确定的口径交由审阅员确认",
        })
        rule_documents = [
            doc for doc in documents
            if doc.get("role") in {"screened_rules", "report_methods"}
        ]
        rules = self._invoke("extract_rule_evidence", propose_rules, rule_documents)
        for rule in rules:
            rule["evidence_verified"] = bool(rule["source"])
        model_candidates: list[dict[str, Any]] = []
        model_errors: list[str] = []
        model_request_attempted = False
        model_invocation_id: str | None = None
        model_status = "not_requested"
        model_request_id = ""
        model_prompt_sha256 = ""
        model_explanations: list[dict[str, Any]] = []
        model_comparisons: list[dict[str, Any]] = []
        if use_model:
            selected_indices = model_source_indices or []
            rule_roles = {"screened_rules", "report_methods"}
            sas_roles = {"applicant_sas", "main_analysis_sas"}
            allowed_roles = {
                "rule_candidates": {"screened_rules", "report_methods"},
                "sas_explanation": {"applicant_sas", "main_analysis_sas"},
                "rule_code_comparison": {"screened_rules", "report_methods", "applicant_sas", "main_analysis_sas"},
            }
            if model_task not in allowed_roles:
                raise ValueError("未知的大模型辅助任务")
            eligible = {
                index
                for index, doc in enumerate(documents)
                if doc.get("role") in allowed_roles[model_task]
                and (
                    (doc.get("role") in rule_roles and doc.get("kind") in RULE_DOCUMENT_KINDS)
                    or (doc.get("role") in sas_roles and doc.get("kind") in SAS_DOCUMENT_KINDS)
                )
            }
            if not isinstance(selected_indices, list) or any(type(index) is not int or index not in eligible for index in selected_indices):
                model_errors.append("所选文件不适用于当前模型任务；本次未向模型服务发送材料。")
                model_status = "invalid_selection"
                self.trace.append({"tool": "optional_model_rule_review", "status": "skipped", "summary": model_errors[-1]})
            elif not selected_indices:
                model_errors.append("尚未选择允许发送的材料；本次未向模型服务发送材料。")
                model_status = "selection_required"
                self.trace.append({"tool": "optional_model_rule_review", "status": "skipped", "summary": model_errors[-1]})
            else:
                selected_documents = [documents[index] for index in selected_indices]
                selected_roles = {document.get("role") for document in selected_documents}
                if model_task == "rule_code_comparison" and not ({"screened_rules", "report_methods"} & selected_roles and {"applicant_sas", "main_analysis_sas"} & selected_roles):
                    missing_types = []
                    if not ({"screened_rules", "report_methods"} & selected_roles):
                        missing_types.append("SAP / 规则材料")
                    if not ({"applicant_sas", "main_analysis_sas"} & selected_roles):
                        missing_types.append("SAS 源码")
                    model_errors.append(
                        "规则与程序对照未选齐所需材料，缺少 " + "、".join(missing_types)
                        + "；本次未向模型服务发送材料。"
                    )
                    model_status = "selection_required"
                    self.trace.append({"tool": "optional_model_rule_review", "status": "skipped", "summary": model_errors[-1]})
                    selected_documents = []
                if not selected_documents:
                    selected_indices = []
                else:
                    model_documents = [{**document, "text": document.get("text", "")[:20_000]} for document in selected_documents]
                    prompt_metadata = model_prompt_metadata(model_documents, task=model_task)
                    model_prompt_sha256 = prompt_metadata["full_prompt_sha256"]
                    selected_file_hashes = {
                        item["filename"]: item["text_sha256"]
                        for item in prompt_metadata["selected_files"]
                    }
                    tracer = get_tracer()
                    model_config = safe_model_config()
                    model_invocation_id = tracer.create_invocation(
                        task_type=MODEL_MANIFEST_TASKS[model_task],
                        model_config=model_config,
                        input_materials=[
                            {
                                "filename": document.get("filename", ""),
                                "sha256": document.get("sha256") or selected_file_hashes.get(document.get("filename", ""), ""),
                                "role": document.get("role", ""),
                                "characters": len(document.get("text", "")),
                            }
                            for document in selected_documents
                        ],
                        prompt_config={
                            "template_version": f"review-{model_task}-v1",
                            "variables": {
                                "selected_file_count": len(selected_documents),
                                "selected_files": prompt_metadata["selected_files"],
                                "prompt_characters": prompt_metadata["prompt_characters"],
                            },
                            "full_prompt_sha256": model_prompt_sha256,
                            "preview": prompt_metadata["preview"],
                            "component_versions": {"agent": "role-filtered-tool-orchestrator"},
                        },
                    )
                    started = time.perf_counter()
                    try:
                        model_request_attempted = True
                        model_result = review_with_model(model_documents, task=model_task)
                        model_request_id = str(model_result.get("request_id") or "")
                        if model_task == "rule_candidates":
                            model_candidates = self._verify_model_candidates(model_documents, model_result.get("candidates", []))
                            rules.extend(model_candidates)
                            model_output = model_candidates
                            verified_count = sum(item["evidence_verified"] for item in model_candidates)
                        elif model_task == "sas_explanation":
                            model_explanations = self._verify_model_explanations(model_documents, model_result.get("explanations", []))
                            model_output = model_explanations
                            verified_count = sum(item["evidence_verified"] for item in model_explanations)
                        else:
                            model_comparisons = self._verify_model_comparisons(model_documents, model_result.get("comparisons", []))
                            model_output = model_comparisons
                            verified_count = sum(item["evidence_verified"] for item in model_comparisons)
                        elapsed_ms = (time.perf_counter() - started) * 1000
                        model_status = "succeeded"
                        tracer.record_output(
                            model_invocation_id,
                            {
                                "task": model_task,
                                "provider_model": model_result.get("model", model_config["model_name"]),
                                "candidate_count": len(model_output),
                                "source_quote_match_count": verified_count,
                                "candidates": model_output,
                            },
                            output_format="verified_review_candidates",
                            success=True,
                            execution_time_ms=elapsed_ms,
                            provider_request_id=model_request_id,
                            provider_status_code=model_result.get("provider_status_code"),
                        )
                        self.trace.append({"tool": "optional_model_rule_review", "status": "completed", "summary": f"模型请求成功，任务 {model_task}，只发送 {len(model_documents)} 份显式选择的材料；返回 {len(model_output)} 条候选，其中 {verified_count} 条引文经原文核对"})
                    except Exception as exc:
                        safe_error = str(exc)[:240]
                        model_errors.append(safe_error)
                        model_status = "failed"
                        model_request_id = getattr(exc, "request_id", "") or ""
                        tracer.record_output(
                            model_invocation_id,
                            {"task": model_task, "status": "request_failed"},
                            output_format="request_status",
                            success=False,
                            error=safe_error,
                            execution_time_ms=(time.perf_counter() - started) * 1000,
                            provider_request_id=model_request_id,
                            provider_status_code=getattr(exc, "status_code", None),
                        )
                        self.trace.append({"tool": "optional_model_rule_review", "status": "failed", "summary": f"模型请求失败：{safe_error}"})
        else:
            self.trace.append({"tool": "optional_model_rule_review", "status": "skipped", "summary": "离线模式；未向外部服务发送资料"})
        define_doc = next((
            doc for doc in documents
            if doc.get("role") == "adam_define"
            and doc.get("kind") == "xml"
            and "ItemGroupDef" in doc.get("text", "")
        ), None)
        if define_doc:
            try:
                define = self._invoke("inspect_define_xml", parse_define_xml, define_doc["text"])
            except Exception as exc:
                define = {"datasets": [], "variables": [], "variable_count": 0}
                self.trace.append({"tool": "inspect_define_xml", "status": "failed", "summary": str(exc)[:240]})
        else:
            define = {"datasets": [], "variables": [], "variable_count": 0}
            self.trace.append({"tool": "inspect_define_xml", "status": "skipped", "summary": "没有上传包含 ItemGroupDef 的 XML"})

        sas_text = "\n".join(
            doc.get("text", "") for doc in documents
            if doc.get("role") in {"applicant_sas", "main_analysis_sas"}
        )
        risks = self._invoke("scan_applicant_sas", parse_sas_risks, sas_text) if sas_text else []
        if not sas_text:
            self.trace.append({"tool": "scan_applicant_sas", "status": "skipped", "summary": "没有上传申请人 SAS 程序"})

        lineage = self._invoke("trace_candidate_dependencies", metadata_lineage, define, sas_text) if define_doc and sas_text else {"nodes": [], "edges": [], "note": "需要同时提供 define.xml 和申请人 SAS 才能构造候选依赖。"}
        if not define_doc or not sas_text:
            self.trace.append({"tool": "trace_candidate_dependencies", "status": "skipped", "summary": "缺少 define.xml 或申请人 SAS"})

        suggestions = self._mapping_suggestions(define, task)
        self.trace.append({"tool": "suggest_variable_mapping", "status": "completed", "summary": f"为 {len(suggestions)} 个必需字段给出候选"})
        rule_by_id = {rule["id"]: rule for rule in rules}
        missing_rules = [
            rule_by_id[rid] for rid in sorted(TASK_RULES[task])
            if rid in rule_by_id and "未在已导入文本" in rule_by_id[rid]["evidence"]
        ]
        missing_rules.extend(
            {"id": rid, "name": rid, "evidence": "未生成对应规则候选", "source": ""}
            for rid in sorted(TASK_RULES[task]) if rid not in rule_by_id
        )
        missing_mappings = [item for item in suggestions if not item["candidate"]]
        blockers = list(role_notes)
        if not define_doc:
            blockers.append("缺少 ADaM define.xml，无法核对变量映射。")
        elif not define["variable_count"]:
            blockers.append("ADaM define.xml 解析失败或未找到变量，需补充可解析的定义。")
        if missing_rules:
            blockers.append("任务所需规则缺少可定位的原文证据：" + "、".join(item["name"] for item in missing_rules))
        if missing_mappings:
            blockers.append("以下必需字段缺少唯一映射候选：" + "、".join(item["role"] for item in missing_mappings))
        if not sas_text:
            blockers.append("未提供申请人 SAS；程序解读和代码风险检查尚未完成。")
        status = "blocked" if blockers else "ready_for_human_review"
        self.trace.append({"tool": "evaluate_readiness", "status": "completed", "summary": "发现阻断项" if blockers else "证据与字段候选齐备，仍须人工核对"})
        return {
            "agent": "统计审评编排 Agent",
            "mode": "本地规则约束的工具编排；仅勾选时调用外部模型提出附加候选",
            "task": task,
            "task_name": TASKS[task],
            "method": method,
            "status": status,
            "human_review_required": True,
            "sas_generation_allowed": False,
            "blockers": blockers,
            "next_questions": ["请核对每条规则的 SAP 原文、版本和页码。", "请确认建议的数据集/变量与 define.xml 和申请人程序一致；映射只来自单一数据集。", "请确认该映射及目标参数/访视适用于当前分析。"] + (["KM 模板要求 EVENT=1 为事件、0 为删失；CNSR 不能直接代入，请先按已确认定义衍生事件标志。"] if task == "km" else []),
            "plan": plan,
            "tool_trace": self.trace,
            "rules": rules,
            "mapping_suggestions": suggestions,
            "model_candidates": model_candidates,
            "model_explanations": model_explanations,
            "model_comparisons": model_comparisons,
            "model_invocation_id": model_invocation_id,
            "model_task": model_task if use_model else None,
            "model_status": model_status,
            "model_request_attempted": model_request_attempted,
            "model_errors": model_errors,
            "model_request_id": model_request_id,
            "model_prompt_sha256": model_prompt_sha256,
            "sas_risks": risks,
            "lineage": lineage,
            "analysis": {"documents": [{"filename": d["filename"], "kind": d["kind"], "characters": len(d["text"]), "preview": d["text"][:3000]} for d in documents], "define": define, "rules": rules, "sas_risks": risks, "lineage": lineage, "privacy": ("只向外部模型发送了明确选择的材料，其他材料未发送。" if model_request_attempted and model_status == "succeeded" else "已尝试连接模型服务，但没有得到可采纳结果。" if model_request_attempted else ("未向外部模型发送材料。" + (" " + "；".join(model_errors) if model_errors else ""))) if use_model else "工具链仅在本地运行；未调用外部模型或执行 SAS。"},
            "guardrails": ["Agent 不批准统计规则。", "Agent 不生成或执行 SAS。", "Agent 不把反馈自动写入知识库。", "只有审阅员确认规则后，现有生成接口才允许生成候选程序。"],
        }


def run_review_agent(
    documents: list[dict[str, Any]],
    task: str,
    use_model: bool = False,
    model_source_indices: list[int] | None = None,
    model_task: str = "rule_candidates",
) -> dict[str, Any]:
    return ReviewAgent().run(
        documents,
        task,
        use_model=use_model,
        model_source_indices=model_source_indices,
        model_task=model_task,
    )

