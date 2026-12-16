#!/usr/bin/env python3
"""
AI增强的敏感性分析规格提取
演示如何用大模型从SAP中提取复杂的多方案组合
"""

import json
from pathlib import Path
from typing import List, Dict

# 模拟LLM调用（实际项目中替换为你们的AI接口）
def call_llm(prompt: str, model: str = "gpt-4") -> str:
    """
    调用大模型
    实际项目中替换为：
    from poc.llm import review_with_model
    return review_with_model(prompt, task="extract_sensitivity_specs")
    """
    # 这里返回模拟结果，实际应调用真实API
    return """[
  {
    "name": "敏感性分析1",
    "description": "更换评估标准",
    "population": {
      "name": "疗效可评价集",
      "flag_variable": "EVALFL",
      "definition": "接受至少一次研究药物治疗、基线有可测量病灶、基线后至少有一次肿瘤评估"
    },
    "evaluation_method": {
      "name": "WHO标准",
      "code_in_rsmethod": "WHO",
      "differs_from_primary": true
    },
    "purpose": "评估不同肿瘤评估标准对结果的影响",
    "sap_reference": "9.2.2节 敏感性分析1",
    "expected_impact": "如果ORR差异<10%且置信区间重叠，支持主要分析结论稳健性"
  },
  {
    "name": "敏感性分析2",
    "description": "更换分析人群",
    "population": {
      "name": "疗效可评价集",
      "flag_variable": "EVALFL",
      "definition": "接受至少一次研究药物治疗、基线有可测量病灶、基线后至少有一次肿瘤评估"
    },
    "evaluation_method": {
      "name": "RECIST 1.1",
      "code_in_rsmethod": "RECIST 1.1",
      "differs_from_primary": false
    },
    "purpose": "评估排除基线后无评估的受试者对结果的影响",
    "sap_reference": "9.2.2节 敏感性分析2",
    "expected_impact": "如果ORR差异<10%且置信区间重叠，支持主要分析结论稳健性"
  }
]"""


def extract_sensitivity_specs_with_ai(sap_text: str) -> List[Dict]:
    """
    用AI从SAP中提取敏感性分析规格

    优势：
    1. 能处理各种格式（表格、段落、列表）
    2. 能提取隐含信息（如"排除基线后无评估"→需要EVALFL）
    3. 能识别多方案组合（同时改人群+标准）
    4. 能提取SAP章节引用和预期影响
    """

    prompt = f"""你是临床试验统计分析专家。请从以下SAP片段中提取**所有敏感性分析方案**的完整规格。

SAP内容：
{sap_text}

请提取每个敏感性分析方案的以下信息：
1. 方案名称（如"敏感性分析1"）
2. 调整描述（更换什么）
3. 分析人群：
   - 人群名称（如"疗效可评价集"）
   - ADaM数据集中的标志变量名（如EVALFL）
   - 人群定义（纳入标准）
4. 评估方法：
   - 方法名称（如"WHO标准"）
   - 在RSMETHOD变量中的编码
   - 是否不同于主要分析
5. 调整目的
6. SAP章节引用
7. 预期影响判断标准

以JSON数组格式返回，每个方案一个对象。

注意：
- 如果SAP中有"IRC按Cheson 2007评估，使用IRC疗效可评价集"，这是**同时改变评估标准和分析人群**
- 标志变量名需要推断（FAS→FASFL，疗效可评价集→EVALFL）
- 评估方法编码要符合CDISC标准
"""

    response = call_llm(prompt)
    specs = json.loads(response)

    # 验证提取结果
    for spec in specs:
        if not spec.get('name') or not spec.get('population') or not spec.get('evaluation_method'):
            raise ValueError(f"AI提取的规格不完整：{spec}")

        # 检查是否是复杂组合（同时改人群+标准）
        pop_differs = spec['population'].get('flag_variable') != 'FASFL'
        method_differs = spec['evaluation_method'].get('differs_from_primary', False)
        spec['is_complex_combination'] = pop_differs and method_differs

    return specs


def compare_with_rule_based_extraction(sap_text: str):
    """对比基于规则和AI的提取结果"""

    print("="*60)
    print("对比：基于规则 vs AI增强")
    print("="*60)

    # 方法1：基于规则（当前Demo的方法）
    print("\n方法1：基于规则提取")
    print("-" * 60)
    rule_based_specs = []
    if "敏感性分析1" in sap_text and "WHO标准" in sap_text:
        rule_based_specs.append({
            'name': '敏感性分析1',
            'population_flag': 'EVALFL',  # 硬编码
            'method_code': 'WHO',  # 硬编码
        })
    print(f"识别到 {len(rule_based_specs)} 个方案")
    print("❌ 局限：只能识别固定格式，标志变量名是猜的")

    # 方法2：AI增强
    print("\n方法2：AI增强提取")
    print("-" * 60)
    ai_specs = extract_sensitivity_specs_with_ai(sap_text)
    print(f"识别到 {len(ai_specs)} 个方案")

    for spec in ai_specs:
        print(f"\n方案：{spec['name']}")
        print(f"  - 人群：{spec['population']['name']} ({spec['population']['flag_variable']})")
        print(f"  - 标准：{spec['evaluation_method']['name']} ({spec['evaluation_method']['code_in_rsmethod']})")
        print(f"  - 目的：{spec['purpose']}")
        print(f"  - 复杂组合：{'是' if spec['is_complex_combination'] else '否'}")
        print(f"  - SAP引用：{spec['sap_reference']}")

    print("\n✅ 优势：")
    print("  1. 完整提取所有参数（不是猜测）")
    print("  2. 提取人群定义和预期影响")
    print("  3. 识别复杂组合（同时改人群+标准）")
    print("  4. 提取SAP章节引用（便于追溯）")


def integrate_with_existing_system():
    """演示如何集成到现有系统"""

    print("\n" + "="*60)
    print("集成方案：修改 poc/sdtm_review.py")
    print("="*60)

    code_example = '''
# 在 generate_sensitivity_program() 函数中
# 第1079行之前加入AI增强提取

from .ai_sensitivity import extract_sensitivity_specs_with_ai

def generate_sensitivity_program(documents, payload):
    analysis = analyze_sdtm_review(documents)
    rule_material = "\\n".join(...)

    # 🆕 用AI提取敏感性分析规格
    try:
        ai_specs = extract_sensitivity_specs_with_ai(rule_material)

        # 检查是否是复杂组合
        has_complex = any(s['is_complex_combination'] for s in ai_specs)

        if has_complex:
            # 返回结构化规格，不再直接阻断
            return {
                "status": "detected_complex_combinations",
                "sensitivity_specs": ai_specs,
                "message": "检测到多方案组合，需逐方案生成程序",
                "next_step": "调用 generate_multi_scenario_programs()"
            }
    except Exception as e:
        # AI提取失败时，回退到原有逻辑
        if "lugano 2014" in normalized_rule_material and ...:
            raise ValueError("本研究 SAP 定义了多个敏感性分析组合...")

    # 原有单变量替换逻辑...
'''

    print(code_example)

    print("\n关键改进：")
    print("  1. 不再直接阻断，而是返回结构化规格")
    print("  2. 区分简单替换 vs 复杂组合")
    print("  3. 为复杂组合提供专门的生成入口")
    print("  4. AI失败时回退到原有逻辑（向后兼容）")


def main():
    """主函数"""

    # 读取SAP片段
    sap_path = Path(__file__).parent / "sap_sensitivity_excerpt.txt"
    with open(sap_path, 'r', encoding='utf-8') as f:
        sap_text = f.read()

    # 对比两种提取方法
    compare_with_rule_based_extraction(sap_text)

    # 展示集成方案
    integrate_with_existing_system()

    print("\n" + "="*60)
    print("下一步：实际接入LLM")
    print("="*60)
    print("1. 替换 call_llm() 为你们项目的 review_with_model()")
    print("2. 在 poc/sdtm_review.py 中集成上述代码")
    print("3. 用20261127真实材料测试")
    print("4. 验证提取的标志变量名（EVALFL、IRCEVFL）是否在define.xml中存在")


if __name__ == "__main__":
    main()
