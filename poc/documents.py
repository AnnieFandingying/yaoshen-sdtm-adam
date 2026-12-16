"""Extract text and metadata from supported study documents."""

from __future__ import annotations

import base64
import csv
import hashlib
import io
import re
import zipfile
from pathlib import Path
from typing import Any
from xml.etree import ElementTree as ET


MAX_DOCUMENT_BYTES = 12 * 1024 * 1024


def _docx_text(data: bytes) -> str:
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        xml_data = archive.read("word/document.xml")
    root = ET.fromstring(xml_data)
    ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
    body = root.find("w:body", ns)
    lines: list[str] = []
    paragraph_no = 0
    table_no = 0
    if body is None:
        return ""
    for child in list(body):
        if child.tag == f"{{{ns['w']}}}p":
            text = "".join(node.text or "" for node in child.findall(".//w:t", ns)).strip()
            if text:
                paragraph_no += 1
                lines.append(f"[段落 {paragraph_no}] {text}")
        elif child.tag == f"{{{ns['w']}}}tbl":
            table_no += 1
            for row_no, row in enumerate(child.findall("w:tr", ns), 1):
                cells = []
                for cell in row.findall("w:tc", ns):
                    value = " ".join(
                        "".join(node.text or "" for node in para.findall(".//w:t", ns)).strip()
                        for para in cell.findall("w:p", ns)
                    ).strip()
                    cells.append(value)
                if any(cells):
                    lines.append(f"[表格 {table_no} 行 {row_no}] " + " | ".join(cells))
    return "\n".join(lines)


def _pdf_text(data: bytes) -> str:
    try:
        from pypdf import PdfReader
    except ImportError as exc:
        raise ValueError("解析 PDF 需要安装依赖：python -m pip install -r requirements.txt") from exc
    reader = PdfReader(io.BytesIO(data))
    return "\n".join(
        f"[PDF 第 {page_no} 页]\n{page.extract_text() or ''}"
        for page_no, page in enumerate(reader.pages, 1)
    )


def extract_document(filename: str, data: bytes) -> dict[str, Any]:
    if len(data) > MAX_DOCUMENT_BYTES:
        raise ValueError("单个文件不能超过 12 MiB")
    suffix = Path(filename).suffix.lower()
    if suffix == ".docx":
        text = _docx_text(data)
    elif suffix == ".pdf":
        text = _pdf_text(data)
    elif suffix == ".xml":
        text = data.decode("utf-8-sig")
    elif suffix == ".csv":
        decoded = data.decode("utf-8-sig")
        rows = list(csv.reader(io.StringIO(decoded)))
        text = "\n".join(" | ".join(row) for row in rows[:500])
    elif suffix in {".sas", ".txt", ".md", ".json", ".log"}:
        text = data.decode("utf-8-sig")
    else:
        raise ValueError("支持的格式：XML、SAS、CSV、DOCX、PDF、TXT、MD、JSON、LOG")
    # define.xml is structured metadata. Truncating it mid-document can make
    # XML parsing fail and hide variables or lineage declared near the end.
    # The byte-size limit above already bounds the maximum XML payload.
    if suffix != ".xml" and len(text) > 500_000:
        text = text[:500_000] + "\n[文本已截断：超过 500,000 字符]"
    return {"filename": Path(filename).name, "kind": suffix.lstrip("."), "text": text, "sha256": hashlib.sha256(data).hexdigest()}


def decode_upload(item: dict[str, str]) -> dict[str, Any]:
    filename = item.get("filename", "")
    encoded = item.get("content_base64", "")
    if not filename or len(encoded) > MAX_DOCUMENT_BYTES * 2:
        raise ValueError("上传文件名为空或文件过大")
    try:
        data = base64.b64decode(encoded, validate=True)
    except Exception as exc:
        raise ValueError("文件内容不是有效的 Base64") from exc
    document = extract_document(filename, data)
    if item.get("role"):
        document["role"] = item["role"]
    return document


def parse_define_xml(xml_text: str, role: str = "unknown", filename: str = "") -> dict[str, Any]:
    root = ET.fromstring(xml_text)
    datasets: list[dict[str, Any]] = []
    variables: list[dict[str, Any]] = []
    ns_uri = root.tag.split("}", 1)[0].lstrip("{") if root.tag.startswith("{") else ""
    ns = {"d": ns_uri} if ns_uri else {}
    tag = lambda name: "d:" + name if ns_uri else name
    by_local_name = lambda parent, name: [
        node for node in parent.iter() if node is not parent and node.tag.split("}")[-1] == name
    ]
    first_local_name = lambda parent, name: next(iter(by_local_name(parent, name)), None)
    item_defs = {el.get("OID"): el for el in root.findall(".//" + tag("ItemDef"), ns)}
    item_groups = root.findall(".//" + tag("ItemGroupDef"), ns)
    group_names = {el.get("OID", ""): el.get("Name", "") for el in item_groups}
    item_locations: dict[str, tuple[str, str]] = {}
    for group in item_groups:
        for item_ref in group.findall(".//" + tag("ItemRef"), ns):
            item_def = item_defs.get(item_ref.get("ItemOID"))
            if item_def is not None:
                item_locations[item_ref.get("ItemOID", "")] = (group.get("Name", ""), item_def.get("Name", ""))
    methods: dict[str, str] = {}
    for method in by_local_name(root, "MethodDef"):
        description = first_local_name(method, "TranslatedText")
        methods[method.get("OID", "")] = "".join(description.itertext()).strip() if description is not None else ""
    comments: dict[str, str] = {}
    for comment in by_local_name(root, "CommentDef"):
        description = first_local_name(comment, "TranslatedText")
        comments[comment.get("OID", "")] = "".join(description.itertext()).strip() if description is not None else ""
    for group in item_groups:
        refs = group.findall(".//" + tag("ItemRef"), ns)
        members = []
        for ref in refs:
            item = item_defs.get(ref.get("ItemOID"))
            if item is None:
                continue
            name = item.get("Name", "")
            desc = item.find(tag("Description") + "/" + tag("TranslatedText"), ns)
            origin_records = []
            for origin in by_local_name(item, "Origin"):
                origin_description = first_local_name(origin, "TranslatedText")
                group_oid = ""
                item_oid = ""
                for child in origin.iter():
                    local = child.tag.split("}")[-1]
                    if local in {"ItemGroupOID", "ItemGroupRef"}:
                        group_oid = child.get("ItemGroupOID", child.get("OID", child.text or group_oid))
                    elif local in {"ItemOID", "ItemRef"}:
                        item_oid = child.get("ItemOID", child.get("OID", child.text or item_oid))
                source_dataset, source_variable = item_locations.get(item_oid, (group_names.get(group_oid, ""), ""))
                origin_records.append({
                    "type": origin.get("Type", ""),
                    "description": "".join(origin_description.itertext()).strip() if origin_description is not None else "",
                    "method_oid": origin.get("MethodOID", ""),
                    "method": methods.get(origin.get("MethodOID", ""), ""),
                    "document_refs": [node.get("leafID", "") for node in by_local_name(origin, "DocumentRef")],
                    "source_group_oid": group_oid,
                    "source_item_oid": item_oid,
                    "source_dataset": source_dataset,
                    "source_variable": source_variable,
                })
            origin_text = " ".join(
                " ".join(part for part in [record["description"], record["method"]] if part)
                for record in origin_records
            ).strip()
            comment_oid = item.get("CommentOID", "")
            comment = comments.get(comment_oid, "")
            if comment:
                origin_text = " ".join(part for part in [origin_text, comment] if part)
            explicit_refs = []
            ref_pattern = re.compile(r"(?:(?:SDTM|ADaM)[.:])?([A-Za-z][A-Za-z0-9_]*)\.([A-Za-z][A-Za-z0-9_]*)")
            for match in ref_pattern.finditer(origin_text):
                explicit_refs.append({"dataset": match.group(1), "variable": match.group(2), "basis": match.group(0)})
            record = {
                "dataset": group.get("Name", ""),
                "variable": name,
                "label": ("".join(desc.itertext()).strip() if desc is not None else ""),
                "type": item.get("DataType", ""),
                "mandatory": ref.get("Mandatory", "No"),
                "origin_records": origin_records,
                "origin_text": origin_text,
                "explicit_source_refs": explicit_refs,
                "comment": comment,
                "define_role": role,
                "source_file": filename,
            }
            variables.append(record)
            members.append(name)
        datasets.append({"name": group.get("Name", ""), "label": group.get("Name", ""), "variables": members})
    meta_version = root.find(".//" + tag("MetaDataVersion"), ns)
    return {
        "datasets": datasets,
        "variables": variables,
        "variable_count": len(variables),
        "role": role,
        "filename": filename,
        "odm_format_version": root.get("Version", ""),
        "metadata_version": (meta_version.get("OID", "") or meta_version.get("Name", "")) if meta_version is not None else "",
    }


def _evidence(text: str, terms: tuple[str, ...]) -> str:
    normalized = re.sub(r"\s+", " ", text)
    for term in terms:
        match = re.search(re.escape(term), normalized, flags=re.IGNORECASE)
        if match:
            return normalized[max(0, match.start() - 90): min(len(normalized), match.end() + 180)]
    return "未在已导入文本中定位到直接证据"


def propose_rules(documents: list[dict[str, Any]]) -> list[dict[str, str]]:
    candidates = [
        ("analysis_population", "分析集与分析人群", ("分析集", "FAS", "ITT")),
        ("treatment", "治疗组定义", ("治疗组", "随机分组", "实际治疗")),
        ("baseline", "基线定义与访视窗口", ("基线", "baseline")),
        ("missing", "缺失值与缺失数据处理", ("缺失", "多重插补", "MAR")),
        ("safety", "TEAE 及安全性统计口径", ("TEAE", "治疗期间不良事件", "不良事件")),
        ("efficacy", "主要疗效终点与估计方法", ("主要疗效", "主要终点", "primary endpoint")),
        ("estimand", "估计目标与伴发事件策略", ("估计目标", "estimand", "伴发事件")),
        ("km", "生存终点与删失定义", ("Kaplan", "删失", "生存分析")),
    ]
    result = []
    rule_documents = [doc for doc in documents if doc.get("kind") not in {"csv", "log"}]
    for rid, name, terms in candidates:
        evidence = "未在已导入文本中定位到直接证据"
        source = ""
        for document in rule_documents:
            excerpt = _evidence(document.get("text", ""), terms)
            if excerpt != "未在已导入文本中定位到直接证据":
                evidence = excerpt
                source = document.get("filename", "")
                break
        result.append({"id": rid, "name": name, "status": "待人工确认", "evidence": evidence, "source": source})
    return result


def parse_sas_risks(sas_text: str) -> list[dict[str, str]]:
    checks = [
        (r"(?:^|\n)\s*%let\s+\w+\s*=\s*['\"]?\d", "疑似硬编码数值宏变量", "核对常量是否应来自 SAP 规则或受控映射。"),
        (r"(?:^|\n)\s*if\b[^;]{0,180}\bthen\s+\w+\s*=\s*['\"]?\d", "疑似硬赋值衍生", "核对赋值来源、适用记录和缺失值处理。"),
        (r"\b(first\.|last\.)\w+\s*=\s*1", "BY-group 标记赋值", "确认 BY 变量排序及首末记录口径。"),
        (r"\b(?:proc\s+sort|proc\s+sql|data\s+)\b", "数据选择或聚合逻辑需复核", "检查去重键、分母、记录级与受试者级统计口径。"),
        (r"%include\b|%\w+\s*\(", "发现宏或外部程序依赖", "核对宏定义、版本和运行环境；本 PoC 生成程序不依赖外部宏。"),
        (r"\bcall\s+symputx?\b|\bsymget\b", "发现宏变量动态传值", "核对宏变量作用域及空值行为。"),
    ]
    return [{"severity": "复核提示", "title": title, "detail": detail} for pattern, title, detail in checks if re.search(pattern, sas_text, re.I)]


def metadata_lineage(define: dict[str, Any], sas_text: str, outputs: list[str] | None = None) -> dict[str, Any]:
    datasets = {item["name"].upper(): item for item in define.get("datasets", []) if item.get("name")}
    mentioned = sorted(name for name in datasets if re.search(r"\b" + re.escape(name) + r"\b", sas_text, re.I))
    outputs = outputs or [name.upper() for name in re.findall(r"\b(?:out|data)\s*=\s*([a-zA-Z_][\w.]*)", sas_text, re.I)]
    nodes = [{"id": name, "label": name, "kind": "ADaM dataset", "variables": datasets[name]["variables"]} for name in mentioned]
    nodes += [{"id": name, "label": name, "kind": "program output", "variables": []} for name in outputs if name and name not in mentioned]
    edges = []
    for name in mentioned:
        edges.extend({"from": name, "to": output, "status": "程序文本候选依赖，待审阅"} for output in outputs if name != output)
    return {"nodes": nodes, "edges": edges, "note": "文本匹配仅生成候选依赖；SAS 宏展开与实际运行数据流需中心人工确认。"}

