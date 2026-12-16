"""AI调用可追溯性管理模块

符合《SDTM到ADaM规则与程序核验方案》第8.2节要求：
每次模型调用绑定一份发布清单，固定分析规格版本、原文解析与分块版本、
检索索引、提示词、模型运行配置、程序组件版本和验证集版本。
清单随产物归档，报告复现时按原清单执行。
"""

from __future__ import annotations

import hashlib
import json
import os
from datetime import datetime
from pathlib import Path
from typing import Any, Optional


def _ensure_dir(path: Path) -> None:
    """确保目录存在"""
    path.mkdir(parents=True, exist_ok=True)


class ModelInvocationManifest:
    """模型调用清单

    记录单次LLM调用的完整上下文，用于审计和复现。
    """

    def __init__(
        self,
        invocation_id: str,
        task_type: str,
        model_config: dict[str, Any],
        input_materials: list[dict[str, Any]],
        prompt_config: dict[str, Any],
    ):
        self.invocation_id = invocation_id
        self.timestamp = datetime.now().isoformat()

        # 任务类型
        self.task_type = task_type  # 'rule_extraction' | 'sas_parsing' | 'code_generation' | 'rule_comparison'

        # 模型配置
        self.model_name = model_config.get("model_name", "")
        self.model_version = model_config.get("model_version", "")
        self.temperature = model_config.get("temperature", 0.0)
        self.max_tokens = model_config.get("max_tokens", 4096)
        self.top_p = model_config.get("top_p", 1.0)

        # 输入材料（带SHA256指纹）
        self.input_materials = input_materials

        # 提示词配置
        self.prompt_template_version = prompt_config.get("template_version", "")
        self.prompt_variables = prompt_config.get("variables", {})
        raw_prompt = prompt_config.get("full_prompt", "")
        self.full_prompt = ""
        self.prompt_preview = str(prompt_config.get("preview", "[提示词正文未保存]"))[:240]
        self.full_prompt_sha256 = str(
            prompt_config.get("full_prompt_sha256")
            or hashlib.sha256(str(raw_prompt).encode("utf-8")).hexdigest()
        )

        # 检索配置（如果使用RAG）
        self.retrieval_config = prompt_config.get("retrieval_config")

        # 程序组件版本（如果生成代码）
        self.component_versions = prompt_config.get("component_versions", {})

        # 验证集版本
        self.validation_set_version = prompt_config.get("validation_set_version")

        # 输出（调用后填充）
        self.output: Optional[Any] = None
        self.output_sha256: Optional[str] = None
        self.output_format: Optional[str] = None  # 'structured_json' | 'sas_code' | 'text'

        # 执行结果
        self.success: bool = False
        self.error_message: Optional[str] = None
        self.execution_time_ms: Optional[float] = None
        self.provider_request_id: Optional[str] = None
        self.provider_status_code: Optional[int] = None

        # 审核记录
        self.human_reviewed: bool = False
        self.reviewer: Optional[str] = None
        self.review_decision: Optional[str] = None  # 'approved' | 'rejected' | 'modified'
        self.review_notes: Optional[str] = None

    def set_output(
        self,
        output: Any,
        output_format: str,
        success: bool = True,
        error: Optional[str] = None,
        provider_request_id: str = "",
        provider_status_code: Optional[int] = None,
    ) -> None:
        """设置调用输出"""
        self.output = output
        self.output_format = output_format
        self.success = success
        self.error_message = error
        self.provider_request_id = provider_request_id or None
        self.provider_status_code = provider_status_code

        if output is not None:
            output_str = json.dumps(output, ensure_ascii=False, sort_keys=True) if isinstance(output, (dict, list)) else str(output)
            self.output_sha256 = hashlib.sha256(output_str.encode("utf-8")).hexdigest()

    def set_review(self, reviewer: str, decision: str, notes: Optional[str] = None) -> None:
        """记录人工审核结果"""
        self.human_reviewed = True
        self.reviewer = reviewer
        self.review_decision = decision
        self.review_notes = notes

    def to_dict(self) -> dict[str, Any]:
        """转换为字典用于序列化"""
        return {
            "invocation_id": self.invocation_id,
            "timestamp": self.timestamp,
            "task_type": self.task_type,
            "model": {
                "name": self.model_name,
                "version": self.model_version,
                "temperature": self.temperature,
                "max_tokens": self.max_tokens,
                "top_p": self.top_p,
            },
            "input_materials": self.input_materials,
            "prompt": {
                "template_version": self.prompt_template_version,
                "variables": self.prompt_variables,
                "full_prompt_sha256": self.full_prompt_sha256,
                "full_prompt_preview": self.prompt_preview,
            },
            "retrieval_config": self.retrieval_config,
            "component_versions": self.component_versions,
            "validation_set_version": self.validation_set_version,
            "output": {
                "format": self.output_format,
                "sha256": self.output_sha256,
                "result": self.output,
                "preview": str(self.output)[:500] + "..." if self.output and len(str(self.output)) > 500 else str(self.output),
            },
            "execution": {
                "success": self.success,
                "error_message": self.error_message,
                "execution_time_ms": self.execution_time_ms,
                "provider_request_id": self.provider_request_id,
                "provider_status_code": self.provider_status_code,
            },
            "review": {
                "reviewed": self.human_reviewed,
                "reviewer": self.reviewer,
                "decision": self.review_decision,
                "notes": self.review_notes,
            },
        }

    def to_json(self, indent: int = 2) -> str:
        """转换为JSON字符串"""
        return json.dumps(self.to_dict(), ensure_ascii=False, indent=indent)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ModelInvocationManifest:
        """从字典加载"""
        model_config = {
            "model_name": data["model"]["name"],
            "model_version": data["model"]["version"],
            "temperature": data["model"]["temperature"],
            "max_tokens": data["model"]["max_tokens"],
            "top_p": data["model"]["top_p"],
        }

        prompt_config = {
            "template_version": data["prompt"]["template_version"],
            "variables": data["prompt"]["variables"],
            "full_prompt": "",  # 完整提示词不保存在清单中
            "full_prompt_sha256": data["prompt"].get("full_prompt_sha256", ""),
            "preview": data["prompt"].get("full_prompt_preview", "[提示词正文未保存]"),
            "retrieval_config": data.get("retrieval_config"),
            "component_versions": data.get("component_versions", {}),
            "validation_set_version": data.get("validation_set_version"),
        }

        manifest = cls(
            invocation_id=data["invocation_id"],
            task_type=data["task_type"],
            model_config=model_config,
            input_materials=data["input_materials"],
            prompt_config=prompt_config,
        )

        manifest.timestamp = data["timestamp"]
        manifest.full_prompt_sha256 = data["prompt"]["full_prompt_sha256"]
        manifest.output_format = data["output"].get("format")
        manifest.output = data["output"].get("result")
        manifest.output_sha256 = data["output"].get("sha256")
        manifest.success = data["execution"]["success"]
        manifest.error_message = data["execution"].get("error_message")
        manifest.execution_time_ms = data["execution"].get("execution_time_ms")
        manifest.provider_request_id = data["execution"].get("provider_request_id")
        manifest.provider_status_code = data["execution"].get("provider_status_code")
        manifest.human_reviewed = data["review"]["reviewed"]
        manifest.reviewer = data["review"].get("reviewer")
        manifest.review_decision = data["review"].get("decision")
        manifest.review_notes = data["review"].get("notes")

        return manifest


class AITraceabilityManager:
    """AI调用可追溯性管理器

    负责记录、归档和检索AI模型调用清单，确保所有AI辅助的决策都可追溯和复现。
    """

    def __init__(self, manifest_dir: Optional[str] = None):
        """初始化管理器

        Args:
            manifest_dir: 清单归档目录，默认为 knowledge_db/manifests/
        """
        if manifest_dir is None:
            # 默认路径：项目根目录下的 knowledge_db/manifests/
            project_root = Path(__file__).parent.parent
            manifest_dir = project_root / "knowledge_db" / "manifests"

        self.manifest_dir = Path(manifest_dir)
        _ensure_dir(self.manifest_dir)

        # 活动清单缓存（invocation_id -> manifest）
        self._active_manifests: dict[str, ModelInvocationManifest] = {}

    def create_invocation(
        self,
        task_type: str,
        model_config: dict[str, Any],
        input_materials: list[dict[str, Any]],
        prompt_config: dict[str, Any],
    ) -> str:
        """创建新的调用清单

        Args:
            task_type: 任务类型
            model_config: 模型配置
            input_materials: 输入材料列表
            prompt_config: 提示词配置

        Returns:
            invocation_id: 调用ID
        """
        # 生成调用ID
        invocation_id = self._generate_invocation_id(task_type)

        # 创建清单
        manifest = ModelInvocationManifest(
            invocation_id=invocation_id,
            task_type=task_type,
            model_config=model_config,
            input_materials=input_materials,
            prompt_config=prompt_config,
        )

        # 缓存
        self._active_manifests[invocation_id] = manifest

        return invocation_id

    def record_output(
        self,
        invocation_id: str,
        output: Any,
        output_format: str,
        success: bool = True,
        error: Optional[str] = None,
        execution_time_ms: Optional[float] = None,
        provider_request_id: str = "",
        provider_status_code: Optional[int] = None,
    ) -> None:
        """记录调用输出

        Args:
            invocation_id: 调用ID
            output: 输出内容
            output_format: 输出格式
            success: 是否成功
            error: 错误信息
            execution_time_ms: 执行时间（毫秒）
        """
        if invocation_id not in self._active_manifests:
            raise ValueError(f"调用ID不存在：{invocation_id}")

        manifest = self._active_manifests[invocation_id]
        manifest.set_output(output, output_format, success, error)
        manifest.execution_time_ms = execution_time_ms
        manifest.provider_request_id = provider_request_id or None
        manifest.provider_status_code = provider_status_code

        # 自动归档
        self._archive_manifest(manifest)

    def record_review(
        self,
        invocation_id: str,
        reviewer: str,
        decision: str,
        notes: Optional[str] = None,
    ) -> None:
        """记录人工审核结果

        Args:
            invocation_id: 调用ID
            reviewer: 审核人
            decision: 审核决策（'approved' | 'rejected' | 'modified'）
            notes: 审核备注
        """
        manifest = self._load_manifest(invocation_id)
        manifest.set_review(reviewer, decision, notes)
        self._archive_manifest(manifest)

    def get_manifest(self, invocation_id: str) -> ModelInvocationManifest:
        """获取调用清单

        Args:
            invocation_id: 调用ID

        Returns:
            清单对象
        """
        # 先查缓存
        if invocation_id in self._active_manifests:
            return self._active_manifests[invocation_id]

        # 再查归档
        return self._load_manifest(invocation_id)

    def list_manifests(
        self,
        task_type: Optional[str] = None,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        """列出调用清单

        Args:
            task_type: 过滤任务类型
            start_date: 起始日期（ISO格式）
            end_date: 结束日期（ISO格式）
            limit: 返回数量限制

        Returns:
            清单摘要列表
        """
        manifest_data = []
        for manifest_file in self.manifest_dir.glob("*.json"):
            try:
                with open(manifest_file, "r", encoding="utf-8") as f:
                    data = json.load(f)

                # 过滤
                if task_type and data.get("task_type") != task_type:
                    continue

                timestamp = data.get("timestamp", "")
                if start_date and timestamp < start_date:
                    continue
                if end_date and timestamp > end_date:
                    continue
                manifest_data.append(data)
            except Exception:
                continue

        manifests = []
        for data in sorted(
            manifest_data,
            key=lambda item: item.get("timestamp", ""),
            reverse=True,
        )[:limit]:
            try:
                timestamp = data.get("timestamp", "")
                output_result = data.get("output", {}).get("result") or {}
                if not isinstance(output_result, dict):
                    output_result = {}
                selected_files = [
                    {
                        "filename": material.get("filename", ""),
                        "role": material.get("role", ""),
                    }
                    for material in data.get("input_materials", [])
                ]
                manifests.append({
                    "invocation_id": data["invocation_id"],
                    "timestamp": timestamp,
                    "task_type": data["task_type"],
                    "model": data["model"]["name"],
                    "success": data["execution"]["success"],
                    "provider_status_code": data["execution"].get("provider_status_code"),
                    "provider_request_id": data["execution"].get("provider_request_id"),
                    "error_message": data["execution"].get("error_message"),
                    "execution_time_ms": data["execution"].get("execution_time_ms"),
                    "selected_files": selected_files,
                    "candidate_count": output_result.get("candidate_count", 0),
                    "source_quote_match_count": output_result.get("source_quote_match_count", 0),
                    "reviewed": data["review"]["reviewed"],
                })
            except Exception:
                continue

        return manifests

    def reproduce_invocation(self, invocation_id: str) -> dict[str, Any]:
        """尝试复现调用

        注意：这只返回复现所需的配置，实际复现需要调用方执行。

        Args:
            invocation_id: 调用ID

        Returns:
            复现配置
        """
        manifest = self.get_manifest(invocation_id)

        return {
            "task_type": manifest.task_type,
            "model_config": {
                "model_name": manifest.model_name,
                "model_version": manifest.model_version,
                "temperature": manifest.temperature,
                "max_tokens": manifest.max_tokens,
                "top_p": manifest.top_p,
            },
            "input_materials": manifest.input_materials,
            "prompt_config": {
                "template_version": manifest.prompt_template_version,
                "variables": manifest.prompt_variables,
                # 注意：完整提示词需要根据template_version和variables重新生成
            },
            "component_versions": manifest.component_versions,
            "expected_output_sha256": manifest.output_sha256,
        }

    def _generate_invocation_id(self, task_type: str) -> str:
        """生成调用ID"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        random_suffix = hashlib.sha256(str(datetime.now().timestamp()).encode()).hexdigest()[:8]
        return f"{task_type}_{timestamp}_{random_suffix}"

    def _archive_manifest(self, manifest: ModelInvocationManifest) -> None:
        """归档清单到文件"""
        manifest_path = self.manifest_dir / f"{manifest.invocation_id}.json"

        with open(manifest_path, "w", encoding="utf-8") as f:
            f.write(manifest.to_json())

    def _load_manifest(self, invocation_id: str) -> ModelInvocationManifest:
        """从文件加载清单"""
        manifest_path = self.manifest_dir / f"{invocation_id}.json"

        if not manifest_path.exists():
            raise ValueError(f"清单文件不存在：{invocation_id}")

        with open(manifest_path, "r", encoding="utf-8") as f:
            data = json.load(f)

        return ModelInvocationManifest.from_dict(data)


# 全局单例
_tracer: Optional[AITraceabilityManager] = None


def get_tracer() -> AITraceabilityManager:
    """获取全局追溯管理器"""
    global _tracer
    if _tracer is None:
        _tracer = AITraceabilityManager()
    return _tracer


def trace_llm_call(task_type: str, model_config: dict, input_materials: list, prompt_config: dict):
    """装饰器：追踪LLM调用

    使用示例：
        @trace_llm_call("code_generation", model_config, materials, prompt_config)
        def generate_sas_code(...):
            # 调用LLM
            result = llm.complete(...)
            return result
    """
    def decorator(func):
        def wrapper(*args, **kwargs):
            tracer = get_tracer()

            # 创建调用记录
            invocation_id = tracer.create_invocation(
                task_type=task_type,
                model_config=model_config,
                input_materials=input_materials,
                prompt_config=prompt_config,
            )

            # 执行函数
            start_time = datetime.now()
            try:
                result = func(*args, **kwargs)
                execution_time = (datetime.now() - start_time).total_seconds() * 1000

                # 记录输出
                tracer.record_output(
                    invocation_id=invocation_id,
                    output=result,
                    output_format="auto",
                    success=True,
                    execution_time_ms=execution_time,
                )

                # 在结果中附加invocation_id
                if isinstance(result, dict):
                    result["_invocation_id"] = invocation_id

                return result

            except Exception as e:
                execution_time = (datetime.now() - start_time).total_seconds() * 1000
                tracer.record_output(
                    invocation_id=invocation_id,
                    output=None,
                    output_format="error",
                    success=False,
                    error=str(e),
                    execution_time_ms=execution_time,
                )
                raise

        return wrapper
    return decorator
