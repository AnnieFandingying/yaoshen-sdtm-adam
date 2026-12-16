#!/bin/bash
# 快速部署脚本

cd /Users/annie/Desktop/北大/全重课题AI辅助编程/统计审评PoC

# 1. 创建必需的目录和文件
mkdir -p knowledge_db/manifests
echo '[]' > knowledge_db/change_history.json

# 2. 测试新功能是否可导入
python3 -c "
from poc.ai_traceability import get_tracer
from poc.impact_analysis import get_impact_analyzer
from poc.enhanced_comparison import enhance_rule_comparison
from poc.variable_tracer import trace_primary_endpoint
from poc.comprehensive_risk_detection import enhanced_risk_detection
from poc.integration import analyze_sdtm_review_enhanced

print('✅ 所有新模块导入成功！')
"

echo "✅ 快速部署完成！"
echo "现在可以通过Python代码使用这些功能了"
