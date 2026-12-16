"""Dependency-light local HTTP server for the PoC workbench."""

from __future__ import annotations

import json
import mimetypes
import csv
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

from .agent import TASK_RULES as REQUIRED_RULES, run_review_agent
from .documents import decode_upload, metadata_lineage, parse_define_xml, parse_sas_risks, propose_rules
from .generation import TASKS, generate_sas
from .llm import configured, review_with_model, safe_model_config
from .sdtm_review import (
    _validate_documents,
    analyze_sdtm_review,
    assess_sensitivity_readiness,
    generate_existing_adam_analysis_program,
    generate_sdtm_program,
    generate_sensitivity_program,
)
from .study_sensitivity import generate_study_sensitivity_programs
from .validation import compare_csv, inspect_sas_log
from .sensitivity_demo import (
    SYNTHETIC_DOCUMENTS,
    decode_uploaded_synthetic_data,
    run_synthetic_sensitivity_demo,
)

# 导入增强功能模块
from .integration import (
    analyze_sdtm_review_enhanced,
    generate_sdtm_program_enhanced,
    handle_material_update,
    trace_efficacy_endpoints,
)
from .ai_traceability import get_tracer
from .impact_analysis import get_impact_analyzer


ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web"
MAX_REQUEST_BYTES = 20 * 1024 * 1024


def _completed_lineage_snapshot() -> dict:
    results_dir = WEB / "experiment-results"
    summary = json.loads((results_dir / "实验摘要.json").read_text(encoding="utf-8"))
    nodes: dict[str, dict] = {}
    edges = []
    unresolved = []

    def add_node(identifier: str, source_file: str) -> None:
        if not identifier or identifier in nodes:
            return
        kind_version, dataset, variable = identifier.split(".", 2)
        kind, material_version = kind_version.split("@", 1)
        nodes[identifier] = {
            "id": identifier,
            "kind": kind,
            "dataset": dataset,
            "variable": variable,
            "label": f"{dataset}.{variable}",
            "label_text": "",
            "material_version": material_version,
            "source_file": source_file,
            "type": "",
            "origin_text": "",
        }

    csv_path = results_dir / "来源关系候选.csv"
    with csv_path.open("r", encoding="utf-8-sig", newline="") as source:
        for row in csv.DictReader(source):
            if row["status"] == "define.xml 明示来源":
                add_node(row["from"], row["source_file"])
                add_node(row["to"], row["source_file"])
                source_version = row["from"].split("@", 1)[1].split(".", 1)[0]
                target_version = row["to"].split("@", 1)[1].split(".", 1)[0]
                edges.append({
                    "from": row["from"],
                    "to": row["to"],
                    "evidence": row["evidence"],
                    "source_file": row["source_file"],
                    "status": row["status"],
                    "source_material_version": source_version,
                    "target_material_version": target_version,
                })
            else:
                add_node(row["to"], row["source_file"])
                unresolved.append({
                    "target": row["to"],
                    "origin_text": row["evidence"],
                    "source_file": row["source_file"],
                    "status": row["status"],
                })

    return {
        "run_id": "20261127",
        "source": "20261127 实验结果 · define.xml 静态解析",
        "summary": summary,
        "lineage": {"nodes": list(nodes.values()), "edges": edges, "unresolved": unresolved},
    }


class Handler(BaseHTTPRequestHandler):
    server_version = "StatsReviewPoC/0.2"

    def log_message(self, fmt: str, *args: object) -> None:
        print("[http] " + fmt % args)

    def _json(self, status: int, payload: object) -> None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:
        path = urlparse(self.path).path
        # Keep one user-facing workbench and route legacy pages to Zhihang.
        if path in {"/index.html", "/enhanced", "/enhanced.html"}:
            self.send_response(302)
            self.send_header("Location", "/")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        if path == "/api/health":
            model_config = safe_model_config()
            return self._json(200, {
                "ok": True,
                "mode": "local PoC",
                "llm_configured": configured(),
                "llm_status": "configured_not_connection_tested" if configured() else "not_configured",
                "llm_model": model_config["model_name"],
                "llm_endpoint_host": model_config["endpoint_host"],
                "sas_execution": False,
                "enhanced_features": True,
            })
        if path == "/api/tasks":
            return self._json(200, {"tasks": TASKS})
        if path == "/api/experiment/lineage":
            try:
                return self._json(200, _completed_lineage_snapshot())
            except (OSError, KeyError, ValueError, json.JSONDecodeError) as error:
                return self._json(500, {"error": f"读取已完成实验来源关系失败：{error}"})

        # 新增的增强功能查询端点
        if path == "/api/ai/manifests":
            # 列出AI调用清单
            tracer = get_tracer()
            manifests = tracer.list_manifests(limit=50)
            return self._json(200, {"manifests": manifests})

        if path.startswith("/api/ai/manifest/"):
            # 获取特定AI调用清单
            invocation_id = path.split("/")[-1]
            try:
                tracer = get_tracer()
                manifest = tracer.get_manifest(invocation_id)
                return self._json(200, manifest.to_dict())
            except ValueError as e:
                return self._json(404, {"error": str(e)})

        if path.startswith("/api/impact/checklist/"):
            # 获取材料变化重新核验清单
            material_id = unquote(path.split("/")[-1])
            analyzer = get_impact_analyzer()
            checklist = analyzer.get_revalidation_checklist(material_id)
            return self._json(200, checklist)
        asset = "zhihang-workbench.html" if path == "/" else unquote(path).lstrip("/")
        target = (WEB / asset).resolve()
        if WEB.resolve() not in target.parents and target != WEB / "index.html":
            return self._json(404, {"error": "not found"})
        if not target.is_file():
            return self._json(404, {"error": "not found"})
        data = target.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", mimetypes.guess_type(str(target))[0] or "application/octet-stream")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def _body(self) -> dict:
        length = int(self.headers.get("Content-Length", "0"))
        if length <= 0 or length > MAX_REQUEST_BYTES:
            raise ValueError("请求体为空或超过 20 MiB")
        data = json.loads(self.rfile.read(length))
        if not isinstance(data, dict):
            raise ValueError("请求必须是 JSON 对象")
        return data

    def do_POST(self) -> None:
        try:
            body = self._body()
            path = urlparse(self.path).path
            if path == "/api/analyze":
                docs = [decode_upload(item) for item in body.get("documents", [])]
                define = {"datasets": [], "variables": [], "variable_count": 0}
                for document in docs:
                    if document["kind"] == "xml" and "ItemGroupDef" in document["text"]:
                        try:
                            define = parse_define_xml(document["text"])
                            break
                        except Exception:
                            continue
                sas = "\n".join(d["text"] for d in docs if d["kind"] == "sas")
                return self._json(200, {"documents": [{"filename": d["filename"], "kind": d["kind"], "characters": len(d["text"]), "preview": d["text"][:3000]} for d in docs], "define": define, "rules": propose_rules(docs), "sas_risks": parse_sas_risks(sas), "lineage": metadata_lineage(define, sas), "privacy": "文件只在服务内存中处理；没有调用外部模型或执行 SAS。"})
            if path == "/api/ai-review":
                if body.get("no_clinical_data_attested") is not True:
                    raise ValueError("请确认所选材料不含受试者记录或临床结果数据。")
                if body.get("model_use_confirmed") is not True:
                    raise ValueError("请明确确认已获准将选中的规则材料发送给模型服务。")
                model_source_indices = body.get("model_source_indices", [])
                if not isinstance(model_source_indices, list) or not model_source_indices or any(type(index) is not int for index in model_source_indices):
                    raise ValueError("请选择允许发送给模型的方案/SAP 文本文件")
                docs, _ = _validate_documents([decode_upload(item) for item in body.get("documents", [])])
                eligible = {
                    index for index, doc in enumerate(docs)
                    if doc.get("role") in {"screened_rules", "report_methods"}
                    and doc.get("kind") in {"txt", "md", "docx", "pdf"}
                }
                if any(index not in eligible for index in model_source_indices):
                    raise ValueError("模型只接受明确授权的 SAP / 规则材料，不接受 SAS、define.xml 或其他文件")
                return self._json(200, review_with_model([docs[index] for index in model_source_indices]))
            if path == "/api/agent-review":
                if body.get("no_clinical_data_attested") is not True:
                    raise ValueError("请确认所选材料仅含定义、规则文字和 SAS 源码，不含受试者记录或临床结果数据。")
                use_model = body.get("use_model", False)
                if not isinstance(use_model, bool):
                    raise ValueError("use_model 必须为布尔值 true 或 false")
                if use_model and body.get("model_use_confirmed") is not True:
                    raise ValueError("请明确确认已获准将选中的规则文字或 SAS 源码发送给模型服务。")
                model_source_indices = body.get("model_source_indices", [])
                if not isinstance(model_source_indices, list) or any(type(index) is not int for index in model_source_indices):
                    raise ValueError("model_source_indices 必须是文件序号列表")
                docs = [decode_upload(item) for item in body.get("documents", [])]
                return self._json(200, run_review_agent(
                    docs,
                    body.get("task", "baseline"),
                    use_model,
                    model_source_indices,
                    body.get("model_task", "rule_candidates"),
                ))
            if path == "/api/sdtm/sensitivity-demo":
                if body.get("no_clinical_data_attested") is not True:
                    raise ValueError("请确认常规材料仅含元数据、规则文字和 SAS 源码，不含真实受试者记录或临床结果。")
                if body.get("synthetic_data_attested") is not True:
                    raise ValueError("请确认所选数据是本项目提供的虚构演示数据。")

                docs = [decode_upload(item) for item in body.get("documents", [])]
                uploads_match = len(docs) == len(SYNTHETIC_DOCUMENTS) and all(
                    doc["filename"] in SYNTHETIC_DOCUMENTS
                    and doc.get("role") == SYNTHETIC_DOCUMENTS[doc["filename"]][0]
                    and doc.get("sha256") == SYNTHETIC_DOCUMENTS[doc["filename"]][1]
                    for doc in docs
                )
                if not uploads_match or {doc["filename"] for doc in docs} != set(SYNTHETIC_DOCUMENTS):
                    raise ValueError("请在本轮上传合成演示包中的 6 份配套材料，且不要混入真实研究材料。")

                analysis = analyze_sdtm_review(docs)
                rules_by_id = {rule["id"]: rule for rule in analysis["rules"]}
                confirmed_rule_ids = body.get("confirmed_rule_ids", [])
                analysis_rule_ids = body.get("analysis_rule_ids", [])
                if not isinstance(confirmed_rule_ids, list) or not isinstance(analysis_rule_ids, list):
                    raise ValueError("规则确认状态无效，请返回规则审阅和代码工作台重新检查。")
                if not set(confirmed_rule_ids).issubset(rules_by_id):
                    raise ValueError("确认的规则不属于当前上传的合成材料。")
                if not any(
                    rules_by_id[rule_id]["name"] == "敏感性分析"
                    for rule_id in confirmed_rule_ids
                ):
                    raise ValueError("请先在规则审阅中核对并确认 SAP 的敏感性分析规则。")

                generation_payload = {
                    "analysis_task": body.get("analysis_task"),
                    "analysis_mapping": body.get("analysis_mapping"),
                    "analysis_rule_ids": analysis_rule_ids,
                    "confirmed_rule_ids": confirmed_rule_ids,
                    "analysis_scope_confirmed": body.get("analysis_scope_confirmed"),
                }
                mapping = generation_payload["analysis_mapping"]
                expected_mapping = {
                    "dataset": "ADSL",
                    "population_flag": "FASFL",
                    "treatment": "TRTA",
                    "subject": "USUBJID",
                    "response": "RESP",
                    "population_value": "Y",
                }
                if not isinstance(mapping, dict) or any(
                    mapping.get(key) != value for key, value in expected_mapping.items()
                ):
                    raise ValueError("本合成 SAP 的主分析字段应为 ADSL、FASFL、TRTA、USUBJID 和 RESP。")
                if body.get("analysis_task") != "binary" or body.get("analysis_scope_confirmed") is not True:
                    raise ValueError("请先在代码工作台完成本演示的二分类主分析配置并确认分析范围。")

                candidate = generate_existing_adam_analysis_program(docs, generation_payload)
                if body.get("primary_program_sha256") != candidate["program_sha256"]:
                    raise ValueError("主分析候选程序与当前上传材料/规则选择不一致，请回到代码工作台重新生成。")
                if body.get("primary_snapshot_id") != candidate["snapshot_id"]:
                    raise ValueError("主分析程序快照已变化，请回到代码工作台重新生成后再继续。")

                uploaded_data = decode_uploaded_synthetic_data(body.get("synthetic_data", {}))
                result = run_synthetic_sensitivity_demo(
                    uploaded_data,
                    base_program_sha256=candidate["program_sha256"],
                    snapshot_id=candidate["snapshot_id"],
                )
                result["confirmed_sensitivity_rule_ids"] = [
                    rule_id for rule_id in confirmed_rule_ids
                    if rules_by_id[rule_id]["name"] == "敏感性分析"
                ]
                result["confirmed_analysis_rule_ids"] = analysis_rule_ids
                return self._json(200, result)
            if path in {"/api/sdtm/analyze", "/api/sdtm/generate", "/api/sdtm/sensitivity", "/api/sdtm/sensitivity-readiness",
                        "/api/sdtm/generate-study-sensitivity",
                        "/api/sdtm/analyze-enhanced", "/api/sdtm/generate-enhanced", "/api/sdtm/generate-analysis",
                        "/api/sdtm/trace", "/api/sdtm/material-change"}:
                if body.get("no_clinical_data_attested") is not True:
                    raise ValueError("请确认所选材料仅包含元数据、经审评筛选的规则文字和 SAS 源码，不含临床数据记录。")
                docs = [decode_upload(item) for item in body.get("documents", [])]

                # 原有端点
                if path == "/api/sdtm/analyze":
                    return self._json(200, analyze_sdtm_review(docs))
                if path == "/api/sdtm/generate":
                    return self._json(200, generate_sdtm_program(docs, body))
                if path == "/api/sdtm/generate-analysis":
                    return self._json(200, generate_existing_adam_analysis_program(docs, body))
                if path == "/api/sdtm/sensitivity":
                    return self._json(200, generate_sensitivity_program(docs, body))
                if path == "/api/sdtm/sensitivity-readiness":
                    return self._json(200, assess_sensitivity_readiness(docs))
                if path == "/api/sdtm/generate-study-sensitivity":
                    return self._json(200, generate_study_sensitivity_programs(docs, body))

                # 新增的增强功能端点
                if path == "/api/sdtm/analyze-enhanced":
                    result = analyze_sdtm_review_enhanced(docs)
                    return self._json(200, result)

                if path == "/api/sdtm/generate-enhanced":
                    enable_ai_tracing = body.get("enable_ai_tracing", True)
                    result = generate_sdtm_program_enhanced(docs, body, enable_ai_tracing)
                    return self._json(200, result)

                if path == "/api/sdtm/trace":
                    # 追溯主要疗效指标
                    analysis = analyze_sdtm_review(docs)
                    endpoint_specs = body.get("endpoint_specs", [])
                    if not endpoint_specs:
                        raise ValueError("请提供endpoint_specs参数，格式：[{'variable': 'AVAL', 'dataset': 'ADTTE'}]")
                    result = trace_efficacy_endpoints(analysis, endpoint_specs)
                    return self._json(200, result)

                if path == "/api/sdtm/material-change":
                    # 材料变化分析
                    material_id = body.get("material_id")
                    material_role = body.get("material_role")
                    old_sha256 = body.get("old_sha256")
                    new_sha256 = body.get("new_sha256")
                    if not all([material_id, material_role, old_sha256, new_sha256]):
                        raise ValueError("需要提供material_id, material_role, old_sha256, new_sha256")

                    # 获取当前项目状态
                    analysis = analyze_sdtm_review(docs)
                    current_state = {
                        "rules": body.get("prior_rules", analysis.get("rules", [])),
                        "mappings": body.get("mappings", []),
                        "programs": body.get("programs", []),
                        "lineage": analysis.get("lineage", {}),
                        "sensitivity_programs": body.get("sensitivity_programs", []),
                    }

                    result = handle_material_update(
                        material_id, material_role, old_sha256, new_sha256, current_state
                    )
                    return self._json(200, result)
            if path == "/api/sdtm/material-change/revalidated":
                material_id = str(body.get("material_id", ""))
                category = str(body.get("item_category", ""))
                item_ids = body.get("item_ids", [])
                if not material_id:
                    raise ValueError("需要提供 material_id")
                analyzer = get_impact_analyzer()
                analyzer.mark_items_revalidated(material_id, category, item_ids)
                return self._json(200, analyzer.get_revalidation_checklist(material_id))
            if path == "/api/generate":
                task = body.get("task", "")
                confirmed = set(body.get("confirmed_rule_ids", []))
                required = REQUIRED_RULES.get(task, set())
                if not required or not required.issubset(confirmed):
                    missing = sorted(required - confirmed)
                    return self._json(400, {"error": "该任务所需统计规则尚未逐项确认", "missing_rule_ids": missing})
                if task in {"continuous", "binary", "km"} and not body.get("analysis_scope_confirmed"):
                    return self._json(400, {"error": "请确认源数据已按 SAP 限定到目标参数/访视及每位受试者一条分析记录"})
                sas = generate_sas(task, body.get("dataset", ""), body.get("mapping", {}), True)
                return self._json(200, {"sas": sas, "status": "候选程序；未执行或验证", "task_name": TASKS[body["task"]]})
            if path == "/api/log-check":
                return self._json(200, inspect_sas_log(body.get("text", "")))
            if path == "/api/compare":
                return self._json(200, compare_csv(body.get("reference", ""), body.get("candidate", ""), body.get("key_columns", []), body.get("numeric_columns", []), float(body.get("tolerance", 1e-8))))
            return self._json(404, {"error": "not found"})
        except (ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
            return self._json(400, {"error": str(exc)})
        except Exception as exc:
            return self._json(500, {"error": f"处理失败：{type(exc).__name__}: {exc}"})


def main() -> None:
    port = 8766
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    print(f"统计审评 PoC: http://127.0.0.1:{port} (仅本机可访问，Ctrl-C 停止)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n正在关闭本地服务")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()

