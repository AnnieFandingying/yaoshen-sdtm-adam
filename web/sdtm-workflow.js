/* Four-stage SDTM -> ADaM workflow from the supplied process diagram. */
state.sdtmFiles = [];
state.sdtmAnalysis = null;
state.sdtmStage = 1;
state.sdtmNoClinicalConfirmed = false;
state.sdtmConfirmedRules = new Set();
state.sdtmMappings = [];
state.sdtmPrimary = null;
state.sdtmSensitivity = null;
state.sdtmGraphFilter = '';
state.sdtmSelectedNode = null;

pages.unshift(['sdtm-flow', 'SDTM→ADaM 流程']);

const sdtmRoleLabels = {
  sdtm_define: 'SDTM define.xml',
  adam_define: 'ADaM define.xml',
  screened_rules: '经审评筛选的规则摘录',
  applicant_sas: '申请人 SAS 源码',
  report_methods: '报告中的方法说明摘录',
  main_analysis_sas: '主要结果分析 SAS 源码'
};
const sdtmRoleAllowed = {
  xml: ['sdtm_define', 'adam_define'],
  sas: ['applicant_sas', 'main_analysis_sas'],
  docx: ['screened_rules', 'report_methods'],
  pdf: ['screened_rules', 'report_methods'],
  txt: ['screened_rules', 'report_methods', 'applicant_sas', 'main_analysis_sas'],
  md: ['screened_rules', 'report_methods']
};

function sdtmGuessRole(file) {
  const name = file.name.toLowerCase();
  const ext = name.split('.').pop();
  if (ext === 'xml') return name.includes('adam') ? 'adam_define' : name.includes('sdtm') ? 'sdtm_define' : 'sdtm_define';
  if (ext === 'sas') return 'applicant_sas';
  return 'screened_rules';
}

function sdtmOnFiles(input) {
  state.sdtmFiles = [...input.files].map(file => ({file, role: sdtmGuessRole(file)}));
  state.sdtmAnalysis = null;
  state.sdtmConfirmedRules.clear();
  state.sdtmMappings = [];
  state.sdtmPrimary = null;
  state.sdtmSensitivity = null;
  state.sdtmNoClinicalConfirmed = false;
  render();
}

function sdtmSetRole(index, role) {
  if (state.sdtmFiles[index] && state.sdtmFiles[index].role !== role) {
    state.sdtmFiles[index].role = role;
    state.sdtmAnalysis = null;
    state.sdtmConfirmedRules.clear();
    state.sdtmMappings = [];
    state.sdtmPrimary = null;
    state.sdtmSensitivity = null;
    render();
  }
}

function sdtmChangeStage(stage) {
  state.sdtmStage = stage;
  render();
  document.getElementById('sdtm-stage-detail')?.scrollIntoView({behavior: 'smooth', block: 'start'});
}

function sdtmSetGraphFilter(value) {
  state.sdtmGraphFilter = value;
  render();
}

function sdtmSetNode(index) {
  state.sdtmSelectedNode = Number(index);
  render();
}

function sdtmSetRule(id, checked) {
  checked ? state.sdtmConfirmedRules.add(id) : state.sdtmConfirmedRules.delete(id);
  state.sdtmPrimary = null;
  state.sdtmSensitivity = null;
  render();
}

function sdtmNewMapping() {
  const nodes = state.sdtmAnalysis?.lineage?.nodes || [];
  const source = nodes.find(node => node.kind === 'SDTM');
  const target = nodes.find(node => node.kind === 'ADaM');
  state.sdtmMappings.push({
    source_dataset: source?.dataset || '', source_variable: '',
    target_dataset: target?.dataset || '', target_variable: '',
    expression: '', rule_ids: [], confirmed: false
  });
  state.sdtmPrimary = null;
  state.sdtmSensitivity = null;
  render();
}

function sdtmUpdateMapping(index, key, value) {
  if (!state.sdtmMappings[index]) return;
  state.sdtmMappings[index][key] = value;
  if (key === 'rule_id') state.sdtmMappings[index].rule_ids = value ? [value] : [];
  state.sdtmMappings[index].confirmed = false;
  state.sdtmPrimary = null;
  state.sdtmSensitivity = null;
  render();
}

function sdtmToggleMapping(index, checked) {
  if (state.sdtmMappings[index]) {
    state.sdtmMappings[index].confirmed = checked;
    state.sdtmPrimary = null;
    state.sdtmSensitivity = null;
  }
  render();
}

function sdtmRemoveMapping(index) {
  state.sdtmMappings.splice(index, 1);
  state.sdtmPrimary = null;
  state.sdtmSensitivity = null;
  render();
}

async function sdtmUploadPayload() {
  if (!state.sdtmNoClinicalConfirmed) throw new Error('请先确认材料中不含临床数据记录');
  return Promise.all(state.sdtmFiles.map(({file, role}) => new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve({filename: file.name, role, content_base64: String(reader.result).split(',')[1]});
    reader.onerror = reject;
    reader.readAsDataURL(file);
  })));
}

async function sdtmAnalyze() {
  try {
    const documents = await sdtmUploadPayload();
    state.sdtmAnalysis = await api('/api/sdtm/analyze', {documents, no_clinical_data_attested: true});
    state.sdtmConfirmedRules.clear();
    state.sdtmPrimary = null;
    state.sdtmSensitivity = null;
    const edges = state.sdtmAnalysis.lineage.edges || [];
    state.sdtmMappings = edges.map(edge => {
      const from = edge.from.split('.');
      const to = edge.to.split('.');
      return {source_dataset: from[1], source_variable: from[2], target_dataset: to[1], target_variable: to[2], expression: from[2], rule_ids: [], confirmed: false};
    });
    if (!state.sdtmMappings.length) sdtmNewMapping();
    state.sdtmStage = 1;
    render();
    toast('阶段一、二候选结果已形成；规则关系仍需人工确认');
  } catch (error) { toast(error.message); }
}

async function sdtmGeneratePrimary() {
  try {
    if (!state.sdtmMappings.length || state.sdtmMappings.some(row => !row.confirmed)) throw new Error('请逐条确认数据映射');
    const documents = await sdtmUploadPayload();
    state.sdtmPrimary = await api('/api/sdtm/generate', {
      documents,
      no_clinical_data_attested: true,
      confirmed_rule_ids: [...state.sdtmConfirmedRules],
      mappings: state.sdtmMappings.map(({confirmed, ...row}) => row)
    });
    state.sdtmSensitivity = null;
    state.sdtmStage = 3;
    render();
  } catch (error) { toast(error.message); }
}

async function sdtmGenerateSensitivity() {
  try {
    if (!state.sdtmPrimary) throw new Error('请先形成主要结果复核程序');
    const target = document.getElementById('sdtm-sens-target')?.value || '';
    const ruleId = document.getElementById('sdtm-sens-rule')?.value || '';
    const rule = state.sdtmAnalysis.rules.find(item => item.id === ruleId);
    const documents = await sdtmUploadPayload();
    state.sdtmSensitivity = await api('/api/sdtm/sensitivity', {
      documents,
      no_clinical_data_attested: true,
      confirmed_rule_ids: [...state.sdtmConfirmedRules],
      mappings: state.sdtmMappings.map(({confirmed, ...row}) => row),
      base_program_sha256: state.sdtmPrimary.program_sha256,
      adjustment_rule_id: ruleId,
      adjustment_evidence_quote: document.getElementById('sdtm-sens-quote')?.value || rule?.text || '',
      target_variable: target,
      adjusted_expression: document.getElementById('sdtm-sens-expression')?.value || '',
      change_reason: document.getElementById('sdtm-sens-reason')?.value || ''
    });
    state.sdtmStage = 4;
    render();
  } catch (error) { toast(error.message); }
}

function sdtmDownload(code, filename) {
  if (!code) return;
  const link = document.createElement('a');
  link.href = URL.createObjectURL(new Blob([code], {type: 'text/plain;charset=utf-8'}));
  link.download = filename;
  link.click();
  URL.revokeObjectURL(link.href);
}

const sdtmLaneData = [
  [
    ['用户提供的材料', 'define.xml（SDTM / ADaM）与已筛选的规则文字', '阶段一：资料解析'],
    ['解析 define.xml', '读取源数据域、目标变量及已有来源说明', '按文件角色区分 SDTM 与 ADaM'],
    ['整理变量关系和规则出处', '保留原文、文件名、变量位置；缺少来源时标待核', '不按同名变量猜来源'],
    ['数据关系动态桑基图', '按元数据展示源变量到目标变量的明确关系', '线宽不表示临床人数或结果'],
  ],
  [
    ['申请人程序与 SAP', '经审评筛选的规则摘录、申请人 SAS 源码', '阶段二：规则与程序核验'],
    ['解读申请人 SAS 程序', '梳理读取、筛选、合并、排序、赋值和统计步骤', '定位代码行及宏依赖'],
    ['比对规则并确认口径', '逐项并列原文与可能相关代码', '规则采用由审评员确认'],
    ['程序解读与 SAP 比对', '展示一致候选、差异线索和依据不足项', '静态关联不自动判对错'],
  ],
  [
    ['已确认的规则与变量映射', '沿用前两阶段材料，不重复上传', '阶段三：复核程序编制'],
    ['从 SDTM 编写 SAS 程序', '按确认的映射生成源到目标变量候选代码', '缺失规则或连接键时保留待补'],
    ['静态复查生成源码', '核对规则引用、变量引用、硬赋值和外部宏', '不执行 SAS、不验证统计数值'],
    ['复核衍生和分析程序', '下载候选源码及静态检查记录', '未完成部分明确标出'],
  ],
  [
    ['主要结果分析程序', '沿用阶段三生成的程序及其规则版本', '阶段四：敏感性程序'],
    ['定位估计目标相关逻辑', '从已有规则和程序中定位可调整属性', '不自行设定属性或调整值'],
    ['编写敏感性分析 SAS', '仅依据已确认规则生成一个明确改动版本', '引文需能在规则原文中找到'],
    ['敏感性分析程序', '保留基准程序哈希、调整依据及改动项', '无充分依据时维持待核'],
  ]
];

function sdtmStatus(stage) {
  const result = state.sdtmAnalysis;
  if (stage === 1) return result?.metadata?.variable_count ? '已解析候选' : '待解析';
  if (stage === 2) return result?.rule_comparisons?.length ? `${result.rule_comparisons.length} 条待复核` : '待规则与源码';
  if (stage === 3) return state.sdtmPrimary?.status || '待规则与映射确认';
  return state.sdtmSensitivity?.status || '待主要程序及明确依据';
}

function sdtmBoard() {
  const headers = ['材料与上一阶段产物', '系统处理', '审评员确认 / 静态检查', '阶段产出'];
  return `<div class="sdtm-board-wrap"><div class="sdtm-board-head"><div></div><div>${esc(headers[0])}</div><div></div><div>${esc(headers[1])}</div><div></div><div>${esc(headers[2])}</div><div></div><div>${esc(headers[3])}</div></div>` +
    sdtmLaneData.map((lane, index) => `<div class="sdtm-lane ${state.sdtmStage === index + 1 ? 'selected' : ''}">
      <button class="sdtm-lane-label" onclick="sdtmChangeStage(${index + 1})"><b>阶段 ${index + 1}</b><span>${esc(lane[0][2])}</span><small>${esc(sdtmStatus(index + 1))}</small></button>
      ${lane.map((card, cardIndex) => `<button class="sdtm-flow-card tone-${cardIndex}" onclick="sdtmChangeStage(${index + 1})"><b>${esc(card[0])}</b><span>${esc(card[1])}</span><small>${esc(card[2])}</small></button>`).join('<span class="sdtm-arrow" aria-hidden="true">→</span>')}
    </div>`).join('') +
    `<div class="sdtm-flow-legend"><span>→ 本阶段处理顺序</span><span>⇢ 上阶段形成的材料继续传递</span><span>绿色关系线只代表元数据来源</span></div></div>`;
}

function sdtmMaterialUploader() {
  const files = state.sdtmFiles;
  return `<section class="panel"><div class="card-head"><div><h2>一次归集本次允许使用的材料</h2><p class="small">按用途标记材料，阶段产物会在后续步骤自动沿用，无需重复上传。</p></div></div>
    <div class="field"><label for="sdtm-files">选择 define.xml、筛选后的规则/方法摘录及 SAS 源码</label><input id="sdtm-files" type="file" multiple accept=".xml,.sas,.docx,.pdf,.txt,.md" onchange="sdtmOnFiles(this)"></div>
    ${files.length ? `<div class="table-wrap"><table class="sdtm-material-table"><thead><tr><th>文件</th><th>用途</th><th>大小</th></tr></thead><tbody>${files.map((item,index) => {
      const ext = item.file.name.split('.').pop().toLowerCase();
      const digest=state.sdtmAnalysis?.materials?.find(material=>material.filename===item.file.name)?.sha256||'';
      return `<tr><td>${esc(item.file.name)}${digest?`<small class="sdtm-source">SHA-256 ${esc(digest.slice(0,16))}…</small>`:''}</td><td><select onchange="sdtmSetRole(${index},this.value)">${(sdtmRoleAllowed[ext] || []).map(role => `<option value="${role}" ${item.role===role?'selected':''}>${esc(sdtmRoleLabels[role])}</option>`).join('')}</select></td><td>${Math.ceil(item.file.size/1024)} KB</td></tr>`;
    }).join('')}</tbody></table></div>` : `<p class="empty">尚未选择材料。define.xml 是数据字典，不是临床数据；请只上传已筛选的规则文字和 SAS 源码。</p>`}
    <label class="check sdtm-attest"><input type="checkbox" ${state.sdtmNoClinicalConfirmed?'checked':''} onchange="state.sdtmNoClinicalConfirmed=this.checked"><span>我确认上述材料仅含元数据、经审评筛选的规则/方法文字及 SAS 源码，不含受试者数据、结果 CSV 或内嵌临床记录。文件只在本机 PoC 内存中解析，不调用外部模型。</span></label>
    <div class="actions"><button class="btn primary" onclick="sdtmAnalyze()" ${files.length?'':'disabled'}>解析资料并形成阶段一、二候选</button></div>
    <p class="small">该确认是资料使用边界提示；原型不能仅凭文件后缀保证文件内容不含临床记录。</p>
  </section>`;
}

function sdtmGraph() {
  const graph = state.sdtmAnalysis?.lineage;
  if (!graph) return '<div class="empty">先解析 define.xml，再展示变量来源关系。</div>';
  const filter = state.sdtmGraphFilter.trim().toLowerCase();
  const nodes = graph.nodes || [];
  const edges = (graph.edges || []).filter(edge => {
    const from = nodes.find(node => node.id === edge.from);
    const to = nodes.find(node => node.id === edge.to);
    const haystack = `${edge.from} ${edge.to} ${edge.evidence} ${from?.label_text||''} ${to?.label_text||''}`.toLowerCase();
    return !filter || haystack.includes(filter);
  });
  const h = Math.max(100, edges.length * 76 + 20);
  const graphSvg = edges.length ? `<div class="sdtm-svg-wrap"><svg class="sdtm-lineage-svg" viewBox="0 0 1000 ${h}" role="img" aria-label="define.xml 明示的元数据来源关系">
    ${edges.map((edge,index) => {
      const from = nodes.find(node => node.id === edge.from) || {label:edge.from};
      const to = nodes.find(node => node.id === edge.to) || {label:edge.to};
      const y = 36 + index*76;
      return `<path d="M 390 ${y+12} C 450 ${y+12}, 510 ${y+12}, 570 ${y+12}" class="sdtm-edge"/><rect x="20" y="${y-8}" width="370" height="42" rx="6" class="sdtm-node-source" data-node-index="${nodes.indexOf(from)}"/><text x="34" y="${y+18}">${esc(from.label)}</text><rect x="570" y="${y-8}" width="405" height="42" rx="6" class="sdtm-node-target" data-node-index="${nodes.indexOf(to)}"/><text x="584" y="${y+18}">${esc(to.label)}</text><text x="416" y="${y+7}" class="sdtm-edge-label">define.xml 明示</text>`;
    }).join('')}
  </svg></div>` : '<div class="empty">没有找到可定位的明确来源连线。目标变量仍列在下方“待核来源”中；不会按变量同名自动连线。</div>';
  const selected = nodes[state.sdtmSelectedNode];
  return `<p class="small">${esc(graph.note)}</p><div class="form-row"><div class="field"><label for="sdtm-graph-filter">按数据集、变量或标签筛选</label><input id="sdtm-graph-filter" value="${esc(state.sdtmGraphFilter)}" onchange="sdtmSetGraphFilter(this.value)" placeholder="例如 DM、USUBJID"></div></div>${graphSvg}
    ${selected?`<div class="sdtm-node-detail"><b>${esc(selected.id)}</b><span>${esc(selected.label_text||'无标签说明')}</span><small>${esc(selected.source_file||'')} · ${esc(selected.origin_text||'未记录来源说明')}</small></div>`:''}
    ${graph.unresolved?.length?`<details class="sdtm-unresolved"><summary>待核来源变量（${graph.unresolved.length}）</summary><div class="table-wrap"><table><thead><tr><th>目标变量</th><th>define.xml 来源说明</th><th>状态</th></tr></thead><tbody>${graph.unresolved.slice(0,200).map(row=>`<tr><td><code>${esc(row.target)}</code></td><td>${esc(row.origin_text||'未提供')}</td><td>${esc(row.status)}</td></tr>`).join('')}</tbody></table></div></details>`:''}`;
}

function sdtmStage1() {
  const result=state.sdtmAnalysis;
  return `<div class="grid two"><div>${sdtmMaterialUploader()}</div><section class="panel"><h2>阶段一形成什么</h2><p>系统读取 SDTM / ADaM define.xml 中的数据集、变量、标签、类型和明确写出的来源说明。来源说不清的字段进入“待核”，不自动补关系。</p>
    ${result?`<div class="sdtm-counts">${(result.metadata.sdtm||[]).map(x=>`<div><b>SDTM</b><span>${esc(x.filename)}</span><small>${esc(x.material_version)} · ${x.dataset_count} 个数据集 · ${x.variable_count} 个变量</small></div>`).join('')}${(result.metadata.adam||[]).map(x=>`<div><b>ADaM</b><span>${esc(x.filename)}</span><small>${esc(x.material_version)} · ${x.dataset_count} 个数据集 · ${x.variable_count} 个变量</small></div>`).join('')}</div><div class="notice">共解析 ${result.metadata.variable_count} 个元数据变量。${result.lineage.edges.length} 条明确来源关系，${result.lineage.unresolved.length} 个目标变量待核。文件哈希用于区分上传版本；define.xml 内部版本标识按原文保留。</div>`:'<div class="empty">解析后显示元数据文件角色、数据集和变量数量。</div>'}</section></div>
    <section class="panel" style="margin-top:16px"><div class="card-head"><div><h2>数据关系动态桑基图</h2><p class="small">线条仅表示 define.xml 中明示的来源关系，不表示人数、记录数或结果大小。</p></div></div>${sdtmGraph()}</section>`;
}

function sdtmStage2() {
  const result=state.sdtmAnalysis;
  if(!result) return `<section class="panel"><h2>阶段二尚未开始</h2><p>先在阶段一归集材料并解析。本阶段会复用同一批 SAS 源码和规则摘录。</p><button class="btn" onclick="sdtmChangeStage(1)">返回材料解析</button></section>`;
  const program=result.applicant_program;
  const rules=result.rules||[];
  return `${result.blockers.length?`<div class="notice"><b>当前缺项：</b><ul>${result.blockers.map(x=>`<li>${esc(x)}</li>`).join('')}</ul></div>`:''}
    ${result.tool_trace?.length?`<section class="panel sdtm-agent-trace"><div class="card-head"><div><h2>Agent 本次调用了哪些工具</h2><p class="small">这是按固定顺序运行的本地工具链；不调用大模型，也不自动批准规则。</p></div><span class="status warn">需要审评员确认</span></div><ol>${result.tool_trace.map(item=>`<li><b>${esc(item.tool)}</b><span class="status ${item.status==='已完成'?'ok':'warn'}">${esc(item.status)}</span><small>${esc(item.result)}</small></li>`).join('')}</ol></section>`:''}
    <div class="grid two"><section class="panel"><h2>经筛选的规则与方法原文</h2><p class="small">以下文字来自你标记为“经审评筛选”的材料。勾选仅表示本次任务采用前已核实，不是系统批准。</p>
      ${rules.length?`<div class="sdtm-rule-list">${rules.map(rule=>`<label class="sdtm-rule"><input type="checkbox" ${state.sdtmConfirmedRules.has(rule.id)?'checked':''} onchange="sdtmSetRule('${rule.id}',this.checked)"><span><b>${esc(rule.name)}</b><small>${esc(rule.source)} · ${esc(rule.location)} · ${esc(rule.id)}${rule.source_sha256?` · SHA-256 ${esc(rule.source_sha256.slice(0,12))}…`:''}</small><em>${esc(rule.text)}</em></span></label>`).join('')}</div>`:'<div class="empty">没有筛选规则摘录。请回到阶段一，为现有文字材料选择正确用途。</div>'}</section>
      <section class="panel"><h2>申请人程序解读</h2><p class="small">按源码中的步骤与行号说明读取、筛选、合并、赋值、统计及外部依赖。静态解析无法看到宏内部或动态运行路径。</p>
      ${program.steps.length?`<div class="sdtm-step-list">${program.steps.map(step=>`<details class="sdtm-code-step"><summary><b>${esc(step.kind)}</b><span>${esc(step.file)} · L${step.line_start}–L${step.line_end}</span></summary><div class="small">读取：${esc(step.reads.join(', ')||'未识别')}　产生：${esc(step.writes.join(', ')||'未识别')}</div><pre>${esc(step.source)}</pre></details>`).join('')}</div>`:'<div class="empty">没有可解析的申请人 SAS 源码。</div>'}</section></div>
    <section class="panel" style="margin-top:16px"><h2>规则与代码逐项对照</h2><p class="small">“找到可能相关代码”只是定位线索；系统不会自动给出一致或错误结论。</p>
      ${result.rule_comparisons.length?`<div class="table-wrap"><table><thead><tr><th>规则原文与出处</th><th>可能相关代码位置</th><th>状态</th></tr></thead><tbody>${result.rule_comparisons.map(item=>`<tr><td>${esc(item.rule_text)}<small class="sdtm-source">${esc(item.rule_source)} · ${esc(item.rule_location)} · ${esc(item.rule_id)}</small></td><td>${item.code_locations.map(x=>`<code>${esc(x)}</code>`).join('<br>')||'未定位'}</td><td>${esc(item.status)}</td></tr>`).join('')}</tbody></table></div>`:'<div class="empty">缺少规则或申请人 SAS 源码。</div>'}</section>
    <div class="grid two" style="margin-top:16px"><section class="panel"><h2>常量赋值与硬赋值风险线索</h2>${program.risks.length?`<div class="table-wrap"><table><thead><tr><th>代码位置</th><th>变量 / 条件</th><th>提示</th></tr></thead><tbody>${program.risks.map(r=>`<tr><td>${esc(r.file)} L${r.line}</td><td><code>${esc(r.variable)}</code><br>${esc(r.condition)}</td><td>${esc(r.detail)}</td></tr>`).join('')}</tbody></table></div>`:'<p class="small">未发现内置静态模式命中的常量赋值；这不代表程序没有风险。</p>'}</section><section class="panel"><h2>宏与外部依赖</h2>${program.dependencies.length?`<ul>${program.dependencies.map(d=>`<li><code>${esc(d.file)} L${d.line}</code> · ${esc(d.reference)} · ${esc(d.status)}</li>`).join('')}</ul>`:'<p class="small">静态文本中未发现宏依赖；动态或间接依赖仍需人工检查。</p>'}</section></div>
    <div class="sdtm-stage-actions"><button class="btn primary" onclick="sdtmChangeStage(3)" ${state.sdtmConfirmedRules.size?'':'disabled'}>已核对规则，继续维护映射</button><span class="small">未勾选规则不会进入生成程序依据。</span></div>`;
}

function sdtmMappingEditor() {
  const nodes=state.sdtmAnalysis?.lineage?.nodes||[];
  const srcDatasets=[...new Set(nodes.filter(n=>n.kind==='SDTM').map(n=>n.dataset))];
  const targetDatasets=[...new Set(nodes.filter(n=>n.kind==='ADaM').map(n=>n.dataset))];
  const srcVars=nodes.filter(n=>n.kind==='SDTM');
  const targetVars=nodes.filter(n=>n.kind==='ADaM');
  const confirmed=[...(state.sdtmConfirmedRules||[])];
  return `<datalist id="sdtm-source-vars">${srcVars.map(n=>`<option value="${esc(n.dataset+'.'+n.variable)}">${esc(n.label_text)}</option>`).join('')}</datalist><datalist id="sdtm-target-vars">${targetVars.map(n=>`<option value="${esc(n.dataset+'.'+n.variable)}">${esc(n.label_text)}</option>`).join('')}</datalist>
    ${state.sdtmMappings.length?state.sdtmMappings.map((row,index)=>`<div class="sdtm-mapping-row"><div class="field"><label>SDTM 来源数据集</label><input value="${esc(row.source_dataset)}" list="sdtm-source-datasets" onchange="sdtmUpdateMapping(${index},'source_dataset',this.value)"></div><div class="field"><label>来源变量</label><input value="${esc(row.source_variable)}" list="sdtm-source-vars" onchange="sdtmUpdateMapping(${index},'source_variable',this.value.includes('.')?this.value.split('.').pop():this.value)"></div><span class="sdtm-map-arrow">→</span><div class="field"><label>ADaM 目标数据集</label><input value="${esc(row.target_dataset)}" list="sdtm-target-datasets" onchange="sdtmUpdateMapping(${index},'target_dataset',this.value)"></div><div class="field"><label>目标变量</label><input value="${esc(row.target_variable)}" list="sdtm-target-vars" onchange="sdtmUpdateMapping(${index},'target_variable',this.value.includes('.')?this.value.split('.').pop():this.value)"></div><div class="field"><label>衍生表达式（空白表示直接映射）</label><input value="${esc(row.expression)}" placeholder="如 AGE 或按已确认规则写明的表达式" onchange="sdtmUpdateMapping(${index},'expression',this.value)"></div><div class="field"><label>关联已确认规则</label><select onchange="sdtmUpdateMapping(${index},'rule_id',this.value)"><option value="">选择规则</option>${confirmed.map(id=>{const rule=state.sdtmAnalysis.rules.find(r=>r.id===id);return `<option value="${id}" ${row.rule_ids?.[0]===id?'selected':''}>${esc(id)} · ${esc(rule?.name||'')}</option>`}).join('')}</select></div><div class="sdtm-map-controls"><label class="check"><input type="checkbox" ${row.confirmed?'checked':''} onchange="sdtmToggleMapping(${index},this.checked)"><span>我已核对来源、目标和规则依据</span></label><button class="btn small" onclick="sdtmRemoveMapping(${index})">移除此行</button></div></div>`).join(''):'<div class="empty">请新增至少一条映射；来源字段必须存在于 SDTM define.xml。</div>'}
    <datalist id="sdtm-source-datasets">${srcDatasets.map(x=>`<option value="${esc(x)}"></option>`).join('')}</datalist><datalist id="sdtm-target-datasets">${targetDatasets.map(x=>`<option value="${esc(x)}"></option>`).join('')}</datalist>
    <button class="btn" onclick="sdtmNewMapping()">＋ 新增变量映射</button>`;
}

function sdtmStage3() {
  if(!state.sdtmAnalysis) return `<section class="panel"><h2>阶段三尚未开始</h2><p>需先完成资料解析、规则定位和人工确认。</p><button class="btn" onclick="sdtmChangeStage(1)">返回阶段一</button></section>`;
  const result=state.sdtmPrimary;
  return `<div class="notice"><b>生成范围：</b>只根据 define.xml 中可验证的来源、已确认规则和审评员确认的变量映射形成 SAS 候选源码。多域合并的连接键、记录粒度或统计方法不明确时，代码会标成未完成。</div>
    <section class="panel"><h2>确认 SDTM 来源变量到 ADaM 目标变量</h2><p class="small">自动列出的关系只来自 define.xml 明示来源；人工补充的映射也要选择规则依据并逐项确认。define.xml 未提供时，可填写经核实的目标名称，但系统会保留未验证提示。</p>
    ${sdtmMappingEditor()}<div class="sdtm-stage-actions"><button class="btn primary" onclick="sdtmGeneratePrimary()" ${state.sdtmMappings.some(m=>!m.confirmed)?'disabled':''}>生成复核衍生 SAS 并静态检查</button><span class="small">至少确认一条规则和一条映射；不会运行 SAS。</span></div></section>
    ${result?`<section class="panel" style="margin-top:16px"><div class="card-head"><div><h2>交付 1：复核衍生和分析程序</h2><p class="small">${esc(result.status)} · 快照 ${esc(result.snapshot_id)} · 程序 SHA-256 ${esc(result.program_sha256)}</p></div><button class="btn" onclick="sdtmDownload(state.sdtmPrimary.program,'review_sdtm_to_adam.sas')">下载 SAS</button></div><div class="notice">${esc(result.execution)} ${esc(result.completion_claim)}</div>${result.structural_issues.length?`<ul class="sdtm-issues">${result.structural_issues.map(x=>`<li>${esc(x)}</li>`).join('')}</ul>`:''}${result.static_issues.length?`<h3>静态检查提示</h3><ul>${result.static_issues.map(x=>`<li><b>${esc(x.title)}</b>：${esc(x.detail)}</li>`).join('')}</ul>`:'<p class="small">未发现当前静态检查规则命中的问题，不等于统计验证通过。</p>'}<details><summary>查看候选 SAS 源码</summary><pre>${esc(result.program)}</pre></details></section>`:''}`;
}

function sdtmStage4() {
  const result=state.sdtmSensitivity;
  if(!state.sdtmPrimary) return `<section class="panel"><h2>阶段四尚未开始</h2><p>敏感性程序必须基于已生成的主要结果程序，不能脱离基准程序另起一套。</p><button class="btn" onclick="sdtmChangeStage(3)">返回阶段三</button></section>`;
  if(state.sdtmPrimary.static_issues?.length || state.sdtmPrimary.structural_issues?.length) return `<section class="panel"><h2>阶段四等待主要分析程序</h2><div class="notice"><b>当前不能生成敏感性程序。</b>阶段三已形成 SDTM→ADaM 变量衍生候选，但统计分析步骤仍标为待补。敏感性分析必须以完整的主要结果分析程序为基础；需要先有明确的 SAP 方法和完成的主要分析程序，系统不会把变量替换伪装成敏感性分析。</div><p class="small">阶段三状态：${esc(state.sdtmPrimary.status)}。静态提示 ${state.sdtmPrimary.static_issues.length} 项；未完成逻辑 ${state.sdtmPrimary.structural_issues.length} 项。</p><button class="btn" onclick="sdtmChangeStage(3)">查看阶段三程序与待补项</button></section>`;
  const targets=[...new Set(state.sdtmMappings.map(row=>row.target_variable).filter(Boolean))];
  const ruleIds=[...state.sdtmConfirmedRules];
  const selected=state.sdtmAnalysis.rules.find(rule=>rule.id===ruleIds[0]);
  return `<div class="notice"><b>只有材料明确支持的调整才生成代码。</b>本方案没有预设敏感性分析属性和调整值。请从已确认规则中引用原文，说明要调整的已生成变量和调整表达式；依据不足时本阶段保持待核。</div>
    <section class="panel"><h2>沿主要结果程序确定一个调整版本</h2><p class="small">基准程序 SHA-256：<code>${esc(state.sdtmPrimary.program_sha256)}</code>。材料或映射变化后需重新生成基准程序。</p>
      <div class="form-row"><div class="field"><label for="sdtm-sens-target">要调整的目标变量</label><select id="sdtm-sens-target"><option value="">请选择已生成变量</option>${targets.map(v=>`<option value="${esc(v)}">${esc(v)}</option>`).join('')}</select></div><div class="field"><label for="sdtm-sens-rule">调整依据（已确认规则）</label><select id="sdtm-sens-rule">${ruleIds.map(id=>{const r=state.sdtmAnalysis.rules.find(x=>x.id===id);return `<option value="${id}">${esc(id)} · ${esc(r?.name||'')}</option>`}).join('')}</select></div></div>
      <div class="field"><label for="sdtm-sens-quote">规则原文引文（必须能在所选材料中找到）</label><textarea id="sdtm-sens-quote">${esc(selected?.text||'')}</textarea></div>
      <div class="form-row"><div class="field"><label for="sdtm-sens-expression">调整后的 SAS 表达式</label><input id="sdtm-sens-expression" placeholder="依据原文填写；没有明确改法时不要生成"></div><div class="field"><label for="sdtm-sens-reason">调整目的与影响说明</label><input id="sdtm-sens-reason" placeholder="说明为何调整以及它影响主要结果中的哪一步"></div></div>
      <button class="btn primary" onclick="sdtmGenerateSensitivity()">生成敏感性分析 SAS</button><p class="small">系统将核对引文是否逐字存在，并只改动选定目标变量对应的程序行；SAS 不会在 PoC 中执行。</p>
    </section>
    ${result?`<section class="panel" style="margin-top:16px"><div class="card-head"><div><h2>交付 3：敏感性分析程序</h2><p class="small">${esc(result.status)} · 基于 ${esc(result.base_program_sha256)}</p></div><button class="btn" onclick="sdtmDownload(state.sdtmSensitivity.program,'sensitivity_review.sas')">下载 SAS</button></div><p>依据：${esc(result.adjustment_rule.source)} · ${esc(result.adjustment_rule.location)} · ${esc(result.adjustment_rule.quote)}</p><details open><summary>查看候选 SAS 源码</summary><pre>${esc(result.program)}</pre></details></section>`:''}`;
}

function sdtmFlowPage() {
  const stageNames=['资料解析','规则与程序核验','复核程序编制','敏感性程序'];
  const detail=[sdtmStage1,sdtmStage2,sdtmStage3,sdtmStage4][state.sdtmStage-1]();
  const result=state.sdtmAnalysis;
  const deliverables=structuredClone(result?.deliverables||[
    {id:1,name:'复核衍生和分析程序',status:'阶段三形成',detail:'按确认规则生成源码并记录静态检查。'},
    {id:2,name:'数据关系动态桑基图',status:'阶段一形成',detail:'关系来自 define.xml 明示元数据。'},
    {id:3,name:'敏感性分析程序',status:'阶段四形成',detail:'需主要程序和明确调整依据。'},
    {id:4,name:'申请人程序解读与 SAP 比对',status:'阶段二形成',detail:'展示程序步骤、行号、对照线索和待核项。'}
  ]);
  if(state.sdtmPrimary) deliverables.find(item=>item.id===1).status=state.sdtmPrimary.status;
  if(state.sdtmPrimary?.static_issues?.length) deliverables.find(item=>item.id===3).status='等待完整主要分析程序';
  if(state.sdtmSensitivity) deliverables.find(item=>item.id===3).status=state.sdtmSensitivity.status;
  if(state.sdtmAnalysis?.rule_comparisons?.length) deliverables.find(item=>item.id===4).status='静态解读与比对候选已形成';
  const done=[!!result,!!result?.rule_comparisons?.length,!!state.sdtmPrimary,!!state.sdtmSensitivity];
  return head('SDTM → ADaM 规则与程序核验','按图示四阶段推进：资料解析 → 规则与程序核验 → 复核程序编制 → 敏感性程序。每阶段先形成可查看产物，再传递到下一阶段。')+
    `<div class="sdtm-boundary"><b>本地概念验证边界：</b>仅处理 define.xml、经审评筛选的规则/方法文字和 SAS 源码；不上传临床数据、不连接中心数据、不调用外部模型、不执行 SAS。所有代码和比对均是候选材料，规则和差异由审评人员确认。</div>
     <div class="sdtm-boundary"><b>正式流程入口：</b>先登记并核实受理号、药品、适应症、研究名称和设计要素。当前 PoC 未接入受理材料或登记库，这项身份确认需在院内现有系统完成，不把未核实信息用于后续程序。</div>
     ${sdtmBoard()}
     <div class="sdtm-stage-tabs">${stageNames.map((name,index)=>`<button class="${state.sdtmStage===index+1?'active':''}" onclick="sdtmChangeStage(${index+1})"><span>${index+1}</span>${esc(name)}<small>${done[index]?'已有候选':'未完成'}</small></button>`).join('')}</div>
     <section id="sdtm-stage-detail" class="sdtm-stage-detail"><div class="sdtm-stage-title"><div><span>当前阶段 ${state.sdtmStage} / 4</span><h2>${stageNames[state.sdtmStage-1]}</h2></div><span class="status ${done[state.sdtmStage-1]?'ok':'warn'}">${esc(sdtmStatus(state.sdtmStage))}</span></div>${detail}</section>
     <section class="sdtm-deliverables"><h2>四项交付按阶段形成</h2><div class="sdtm-deliverable-grid">${deliverables.map(item=>`<article><b>${item.id}. ${esc(item.name)}</b><span>${esc(item.status)}</span><small>${esc(item.detail)}</small></article>`).join('')}</div></section>
     <p class="footnote">四阶段流转参考《SDTM到ADaM衍生审查需求与设计》。define.xml 的来源关系和 SAS 文本依赖分开记录；静态源码检查不代表实际 SAS 执行或统计结果验证。</p>`;
}

const priorSdtmRender=render;
render=function(){
  if(state.page!=='sdtm-flow') return priorSdtmRender();
  nav();
  document.getElementById('app').innerHTML=sdtmFlowPage();
  document.querySelectorAll('.sdtm-lineage-svg [data-node-index]').forEach(node=>node.addEventListener('click',()=>sdtmSetNode(node.dataset.nodeIndex)));
};

state.page='sdtm-flow';
render();
