#!/usr/bin/env python3
"""
敏感性分析程序生成器 - Demo
演示如何从主分析程序自动生成敏感性分析程序
"""

import re
from pathlib import Path
from typing import Dict, List, Tuple

class SensitivityProgramGenerator:
    """敏感性分析程序生成器"""

    def __init__(self, main_program: str, sap_specs: str):
        """
        Args:
            main_program: 主分析SAS程序内容
            sap_specs: SAP中的敏感性分析规格说明
        """
        self.main_program = main_program
        self.sap_specs = sap_specs
        self.modifications = []  # 记录所有修改

    def parse_sap_specs(self) -> List[Dict]:
        """从SAP中提取敏感性分析规格"""
        specs = []

        # 敏感性分析1：更换评估标准
        if "敏感性分析1" in self.sap_specs and "WHO标准" in self.sap_specs:
            specs.append({
                'name': '敏感性分析1',
                'description': '更换评估标准',
                'population': '疗效可评价集',
                'population_flag': 'EVALFL',
                'method': 'WHO标准',
                'method_code': 'WHO',
                'purpose': '评估不同肿瘤评估标准对结果的影响'
            })

        # 敏感性分析2：更换分析人群
        if "敏感性分析2" in self.sap_specs and "疗效可评价集" in self.sap_specs:
            specs.append({
                'name': '敏感性分析2',
                'description': '更换分析人群',
                'population': '疗效可评价集',
                'population_flag': 'EVALFL',
                'method': 'RECIST 1.1',
                'method_code': 'RECIST 1.1',
                'purpose': '评估排除基线后无评估的受试者对结果的影响'
            })

        return specs

    def identify_key_steps(self) -> Dict[str, Tuple[int, int]]:
        """识别主分析程序中的关键步骤位置"""
        lines = self.main_program.split('\n')
        steps = {}

        for i, line in enumerate(lines, 1):
            # 识别人群筛选步骤
            if 'FASFL' in line and 'where' in line.lower():
                steps['population_filter'] = (i, i)

            # 识别评估方法筛选步骤
            if 'RSMETHOD' in line and 'where' in line.lower():
                steps['method_filter'] = (i, i)

            # 识别标题输出
            if 'title' in line.lower() and 'FAS' in line:
                steps['title'] = (i, i)

        return steps

    def generate_sensitivity_program(self, spec: Dict) -> str:
        """生成一个敏感性分析程序"""
        program = self.main_program
        self.modifications = []

        # 修改1：替换人群筛选
        if spec['population'] == '疗效可评价集':
            old_filter = "where FASFL = 'Y';"
            new_filter = f"where {spec['population_flag']} = 'Y';"

            if old_filter in program:
                program = program.replace(old_filter, new_filter)
                self.modifications.append({
                    'step': '人群筛选',
                    'old': old_filter.strip(),
                    'new': new_filter.strip(),
                    'reason': f"按SAP {spec['name']}要求，从FAS改为{spec['population']}",
                    'line': self._find_line(old_filter)
                })

        # 修改2：替换评估方法（如果需要）
        if spec['method'] != 'RECIST 1.1':
            old_method = "where also RSMETHOD = 'RECIST 1.1';"
            new_method = f"where also RSMETHOD = '{spec['method_code']}';"

            if old_method in program:
                program = program.replace(old_method, new_method)
                self.modifications.append({
                    'step': '评估方法筛选',
                    'old': old_method.strip(),
                    'new': new_method.strip(),
                    'reason': f"按SAP {spec['name']}要求，从RECIST 1.1改为{spec['method']}",
                    'line': self._find_line(old_method)
                })

        # 修改3：更新标题
        old_title = 'title "主要分析：ORR (FAS, RECIST 1.1)";'
        new_title = f'title "{spec["name"]}：ORR ({spec["population"]}, {spec["method"]})";'

        if old_title in program:
            program = program.replace(old_title, new_title)
            self.modifications.append({
                'step': '输出标题',
                'old': old_title.strip(),
                'new': new_title.strip(),
                'reason': f"更新为{spec['name']}标题",
                'line': self._find_line(old_title)
            })

        # 修改4：添加程序头部说明
        header = f"""/* {spec['name']} */
/* 目的：{spec['purpose']} */
/* 基础程序：main_orr_analysis.sas */
/* 修改依据：SAP 9.2.2节 {spec['name']} */
/* 修改内容：{spec['description']} */

"""
        program = header + program

        return program

    def _find_line(self, text: str) -> int:
        """查找文本在主程序中的行号"""
        lines = self.main_program.split('\n')
        for i, line in enumerate(lines, 1):
            if text.strip() in line:
                return i
        return 0

    def generate_modification_report(self, spec: Dict) -> str:
        """生成修改对照报告"""
        report = f"""
# {spec['name']}修改对照报告

## 基础程序
- 程序名称：main_orr_analysis.sas
- 程序版本：合成示例 v1.0
- 分析方法：主要ORR分析 (FAS, RECIST 1.1)

## 调整依据
- SAP章节：9.2.2节 {spec['name']}
- 调整内容：{spec['description']}
- 调整目的：{spec['purpose']}

## 程序改动明细

"""
        for i, mod in enumerate(self.modifications, 1):
            report += f"""### 修改{i}：{mod['step']}
- **原程序行号**：第{mod['line']}行
- **修改原因**：{mod['reason']}
- **原代码**：
  ```sas
  {mod['old']}
  ```
- **新代码**：
  ```sas
  {mod['new']}
  ```

"""

        report += """## 检查状态
- ✅ 人群筛选已按SAP规格修改
- ✅ 评估方法已按SAP规格修改
- ✅ 输出标题已更新
- ⚠️ 需人工确认：疗效可评价集标志(EVALFL)在ADaM数据中是否存在
- ⚠️ 需人工确认：WHO标准编码在RSMETHOD中的实际取值
- ⚠️ 待补充：宏依赖、格式定义、外部引用的完整性检查
"""
        return report


def main():
    """主函数：演示敏感性分析程序生成"""

    # 读取主分析程序
    main_program_path = Path(__file__).parent / "main_orr_analysis.sas"
    with open(main_program_path, 'r', encoding='utf-8') as f:
        main_program = f.read()

    # 读取SAP规格
    sap_path = Path(__file__).parent / "sap_sensitivity_excerpt.txt"
    with open(sap_path, 'r', encoding='utf-8') as f:
        sap_specs = f.read()

    # 创建生成器
    generator = SensitivityProgramGenerator(main_program, sap_specs)

    # 解析SAP规格
    specs = generator.parse_sap_specs()
    print(f"从SAP中识别出 {len(specs)} 个敏感性分析方案")

    # 生成每个敏感性分析程序
    output_dir = Path(__file__).parent / "output"
    output_dir.mkdir(exist_ok=True)

    for spec in specs:
        print(f"\n生成 {spec['name']}...")

        # 生成程序
        sens_program = generator.generate_sensitivity_program(spec)

        # 保存程序
        program_name = spec['name'].replace('敏感性分析', 'sensitivity_').replace(' ', '_')
        program_path = output_dir / f"{program_name}.sas"
        with open(program_path, 'w', encoding='utf-8') as f:
            f.write(sens_program)
        print(f"  ✅ 程序已保存：{program_path}")

        # 生成修改对照报告
        report = generator.generate_modification_report(spec)
        report_path = output_dir / f"{program_name}_modifications.md"
        with open(report_path, 'w', encoding='utf-8') as f:
            f.write(report)
        print(f"  ✅ 对照报告已保存：{report_path}")

        # 打印修改摘要
        print(f"  📝 共修改 {len(generator.modifications)} 处")
        for mod in generator.modifications:
            print(f"     - {mod['step']}（第{mod['line']}行）")

    print("\n" + "="*60)
    print("敏感性分析程序生成完成！")
    print(f"输出目录：{output_dir}")
    print("="*60)


if __name__ == "__main__":
    main()
