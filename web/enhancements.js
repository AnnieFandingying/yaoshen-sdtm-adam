// Evidence display and task-specific generation gates for the local prototype.
if (!pages.some(([id]) => id === 'agent')) pages.splice(1, 0, ['agent', '审评 Agent']);
state.agent = state.agent || null;
state.agentTask = state.agentTask || 'baseline';
state.agentMapping = state.agentMapping || {};
state.agentModelSourceIndexes = state.agentModelSourceIndexes || [];

sources = function () {
  const a = state.analysis;
  const risks = a?.sas_risks || [];
  return head('资料与规则', '导入 define.xml、SAP / Protocol、申请人 SAS 与结果表。当前只在本机服务内存处理。') +
    `<div class="grid two">
      <section class="panel"><h2>选择资料</h2>
        <div class="field"><label for="files">研究文件（最多每份 12 MiB）</label><input id="files" type="file" multiple accept=".xml,.sas,.csv,.docx,.pdf,.txt,.md,.json,.log"></div>
        <div class="filelist">${state.files.map(f => `<span class="filetag">${esc(f.name)} · ${Math.ceil(f.size / 1024)} KB</span>`).join('') || '<span class="small">尚未选择文件</span>'}</div>
        <button class="btn primary" onclick="analyze()" ${state.files.length ? '' : 'disabled'}>解析资料并提出规则候选</button>
        <button class="btn" onclick="go('agent')" ${state.files.length ? '' : 'disabled'}>运行审评 Agent</button>
        <div class="spacer"></div>
        <p class="small">如需模型辅助，请在“审评 Agent”页逐份授权发送的方案/SAP 文本。</p>
      </section>
      <section class="panel"><h2>规则提取结果</h2>
        ${a ? `<p class="small">${esc(a.privacy)}</p><p>define.xml 变量：<b>${a.define.variable_count}</b> 个</p>
          <div class="table-wrap"><table><thead><tr><th>资料</th><th>类型与长度</th><th>解析摘录</th></tr></thead><tbody>${a.documents.map(d => `<tr><td>${esc(d.filename)}</td><td>${esc(d.kind)} · ${d.characters} 字符</td><td><details><summary>查看</summary><pre>${esc(d.preview)}</pre></details></td></tr>`).join('')}</tbody></table></div>
          <div class="table-wrap"><table><thead><tr><th>规则候选</th><th>证据</th><th>状态</th></tr></thead><tbody>${a.rules.map(r => `<tr><td>${esc(r.name)}</td><td>${esc(r.evidence)}</td><td>${esc(r.status)}</td></tr>`).join('')}</tbody></table></div>
          <h3>申请人程序风险提示</h3>${risks.length ? `<div class="table-wrap"><table><thead><tr><th>扫描提示</th><th>建议复核</th></tr></thead><tbody>${risks.map(r => `<tr><td>${esc(r.title)}</td><td>${esc(r.detail)}</td></tr>`).join('')}</tbody></table></div>` : '<p class="small">未发现内置模式命中的提示；这不代表程序无风险。</p>'}` : '<div class="empty">解析后显示变量、证据和候选规则。</div>'}
      </section>
    </div>`;
};

async function analyze() {
  try {
    const documents = await Promise.all(state.files.map(file => new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => resolve({ filename: file.name, content_base64: String(reader.result).split(',')[1] });
      reader.onerror = reject;
      reader.readAsDataURL(file);
    })));
    state.analysis = await api('/api/analyze', { documents });
    render();
  } catch (error) { toast(error.message); }
}

function agent() {
  const result = state.agent;
  const taskOptions = Object.entries({ baseline: '基线', teae: 'TEAE', continuous: '连续疗效', binary: '二分类疗效', km: 'KM 生存分析' })
    .map(([value, label]) => `<option value="${value}" ${state.agentTask === value ? 'selected' : ''}>${label}</option>`).join('');
  return head('审评 Agent', '编排本地工具检查资料、规则证据和变量映射；结果是审阅候选，不是统计结论。') +
    `<div class="notice"><b>Agent 做什么：</b>按任务计划调用资料解析、规则证据检索、define.xml 映射建议、SAS 风险扫描和依赖分析工具；根据工具结果判断是否缺少证据或映射。Agent 的输出必须由审阅员确认。</div>
      <section class="panel"><div class="form-row"><div class="field"><label for="agentTask">复核任务</label><select id="agentTask" onchange="selectReviewTask(this.value)">${taskOptions}</select></div><div class="field"><label>输入资料</label><span>${state.files.length ? `${state.files.length} 个已选文件` : '尚未选择文件'}</span></div></div>
      <label class="check"><input type="checkbox" id="agentUseModel"><span>可选：调用已配置的大模型提出附加规则候选。只有下方明确勾选的 TXT/MD/DOCX/PDF 才会发送；请只勾选获准的方案/SAP，不要勾选含患者资料或 TFL 的文件。</span></label>
      <details style="margin:12px 0"><summary>选择允许发送给模型的文档</summary><div class="filelist">${state.files.map((file, index) => {
        const kind = file.name.split('.').pop().toLowerCase();
        const eligible = ['txt', 'md', 'docx', 'pdf'].includes(kind);
        const checked = state.agentModelSourceIndexes.includes(index);
        return `<label class="check filetag"><input type="checkbox" ${checked ? 'checked' : ''} ${eligible ? '' : 'disabled'} onchange="toggleAgentModelSource(${index},this.checked)"><span>${esc(file.name)}${eligible ? '' : '（不会发送）'}</span></label>`;
      }).join('') || '<span class="small">请先在“资料与规则”选择文件</span>'}</div></details><div class="spacer"></div>
      <button class="btn primary" onclick="runReviewAgent()" ${state.files.length ? '' : 'disabled'}>运行 Agent 工具链</button>
      ${result ? `<span class="status ${result.status === 'blocked' ? 'bad' : 'warn'}">${result.status === 'blocked' ? '存在阻断项' : '待人工审阅'}</span>` : ''}</section>
      ${result ? `<div class="grid two" style="margin-top:16px"><section class="panel"><h2>Agent 判断</h2><p>${esc(result.agent)} · ${esc(result.task_name)}</p><p class="small">${esc(result.mode)}</p>${result.blockers.length ? `<div class="notice"><b>阻断项</b><ul>${result.blockers.map(x => `<li>${esc(x)}</li>`).join('')}</ul></div>` : '<div class="notice">工具链未发现当前阻断项，仍需人工核对规则和映射。</div>'}<h3>交给审阅员确认</h3><ul>${result.next_questions.map(x => `<li>${esc(x)}</li>`).join('')}</ul><button class="btn" onclick="openAgentRules()">查看规则并人工确认</button> <button class="btn" onclick="useAgentMapping()">将映射候选带入代码工作台</button></section>
      <section class="panel"><h2>Agent 工具调用轨迹</h2><div class="table-wrap"><table><thead><tr><th>工具</th><th>状态</th><th>结果</th></tr></thead><tbody>${result.tool_trace.map(t => `<tr><td><code>${esc(t.tool)}</code></td><td>${esc(t.status)}</td><td>${esc(t.summary)}</td></tr>`).join('')}</tbody></table></div></section></div>
      <div class="grid two" style="margin-top:16px"><section class="panel"><h2>规则证据候选</h2><div class="table-wrap"><table><thead><tr><th>规则</th><th>来源与摘录</th><th>状态</th></tr></thead><tbody>${result.rules.map(r => `<tr><td>${esc(r.name)}</td><td>${esc(r.source || '未定位来源')}<br>${esc(r.evidence)}${r.question ? `<br><span class="small">待确认：${esc(r.question)}</span>` : ''}</td><td>${esc(r.status)}</td></tr>`).join('')}</tbody></table></div></section>
      <section class="panel"><h2>变量映射候选</h2><div class="table-wrap"><table><thead><tr><th>用途</th><th>建议字段</th><th>数据集 / 标签</th><th>状态</th></tr></thead><tbody>${result.mapping_suggestions.map(m => `<tr><td>${esc(m.role)}</td><td><code>${esc(m.candidate || '未找到')}</code></td><td>${esc(m.dataset || '')} ${esc(m.label)}</td><td>${esc(m.status)}</td></tr>`).join('')}</tbody></table></div></section></div>
      <section class="panel" style="margin-top:16px"><h2>程序风险与依赖</h2><p>${result.sas_risks.length ? result.sas_risks.map(r => esc(r.title)).join('；') : '未发现内置模式命中的风险提示，或未提供申请人 SAS。'}</p><p class="small">${esc(result.lineage.note)}</p><ul>${result.guardrails.map(x => `<li>${esc(x)}</li>`).join('')}</ul></section>` : `<section class="panel" style="margin-top:16px"><h2>执行计划</h2><ol>${['提取规则证据','读取 ADaM 定义并提出变量映射','扫描申请人 SAS 风险','构造候选数据依赖','检查阻断条件并交给审阅员'].map(x => `<li>${x}</li>`).join('')}</ol><p class="small">请先在“资料与规则”选择 Protocol / SAP、define.xml 和申请人 SAS，再运行工具链。</p></section>`}`;
}

async function runReviewAgent() {
  if (!state.files.length) return toast('请先选择研究资料');
  try {
    const documents = await Promise.all(state.files.map(file => new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => resolve({ filename: file.name, content_base64: String(reader.result).split(',')[1] });
      reader.onerror = reject;
      reader.readAsDataURL(file);
    })));
    state.agentTask = document.getElementById('agentTask')?.value || state.agentTask;
    const useModel = document.getElementById('agentUseModel')?.checked || false;
    if (useModel && !state.agentModelSourceIndexes.length) return toast('请明确勾选获准发送给模型的方案/SAP 文本文件，或关闭模型选项');
    state.agent = await api('/api/agent-review', { documents, task: state.agentTask, use_model: useModel, model_source_indices: state.agentModelSourceIndexes });
    render();
  } catch (error) { toast(error.message); }
}

function toggleAgentModelSource(index, checked) {
  const selected = new Set(state.agentModelSourceIndexes);
  checked ? selected.add(index) : selected.delete(index);
  state.agentModelSourceIndexes = [...selected].sort((a, b) => a - b);
}

function selectReviewTask(task) {
  if (state.agentTask === task) return;
  state.agentTask = task;
  state.agent = null;
  state.agentMapping = {};
  state.agentDataset = '';
  state.sas = '';
  render();
}

function useAgentMapping() {
  if (!state.agent) return;
  state.agentMapping = Object.fromEntries(state.agent.mapping_suggestions.filter(item => item.candidate).map(item => [item.role, item.candidate]));
  state.agentDataset = state.agent.mapping_suggestions.find(item => item.candidate)?.dataset || '';
  state.agentTask = state.agent.task;
  state.sas = '';
  go('code');
  toast('已填入候选映射；请先核对数据集、变量和统计口径');
}

function openAgentRules() {
  if (!state.agent) return;
  state.analysis = state.agent.analysis;
  state.approved.clear();
  go('review');
}

review = function () {
  const rules = state.analysis?.rules || [];
  return head('规则审阅', '候选规则必须由审阅员根据 SAP 原文确认；缺少证据时不能进入生成流程。') +
    `<div class="panel"><div class="notice">确认表示本 PoC 记录为已确认，不构成正式统计审评决定。候选规则均须人工核对文件版本和适用口径。</div>
      ${rules.length ? `<div class="table-wrap"><table><thead><tr><th>分析规则</th><th>已定位文本</th><th>人工决定</th></tr></thead><tbody>${rules.map(r => `<tr><td>${esc(r.name)}</td><td>${esc(r.evidence)}${r.source ? `<br><span class="small">${esc(r.source)}</span>` : ''}</td><td><button class="btn ${state.approved.has(r.id) ? 'primary' : ''}" onclick="toggleRule('${r.id}')">${state.approved.has(r.id) ? '已确认' : '确认规则'}</button></td></tr>`).join('')}</tbody></table></div>` : '<div class="empty">请先在“资料与规则”导入 SAP / Protocol 材料。</div>'}
      <p class="small">生成接口会逐任务校验必需规则集合；正式项目还须记录文件版本和证据页码。</p></div>`;
};

toggleRule = function (id) {
  const rule = state.analysis?.rules.find(item => item.id === id);
  if (rule && (rule.evidence_verified === false || rule.evidence?.includes('未在已导入文本中定位'))) {
    toast('未定位到原文证据，请补充资料并核对后再确认');
    return;
  }
  state.approved.has(id) ? state.approved.delete(id) : state.approved.add(id);
  render();
};

code = function () {
  const vars = state.analysis?.define?.variables || [];
  const names = [...new Set(vars.map(item => item.dataset).filter(Boolean))];
  const mapping = { population_flag: state.agentTask === 'teae' ? 'SAFFL' : 'FASFL', population_value: 'Y', treatment: 'TRTAN', subject: 'USUBJID', age: 'AGE', sex: 'SEX', treatment_emergent: 'TRTEMFL', soc: 'AESOC', pt: 'AEDECOD', change: 'CHG', baseline: 'BASE', response: 'RESP', time: 'AVAL', event: 'EVENT' };
  Object.assign(mapping, state.agentMapping || {});
  const defaultDataset = { baseline: 'ADSL', teae: 'ADAE', km: 'ADTTE' }[state.agentTask];
  const selectedDataset = state.agentDataset || defaultDataset || names[0] || 'ADSL';
  return head('代码工作台', '先补充 SAS 数据集和变量映射；仅从受约束模板生成候选程序。') +
    `<div class="split"><section class="panel"><h2>程序规格</h2>
      <div class="form-row"><div class="field"><label for="task">分析模块</label><select id="task" onchange="taskChanged()">${Object.entries({ baseline: '基线描述', teae: 'TEAE 候选汇总', continuous: '连续终点 ANCOVA', binary: '二分类终点比较', km: '单终点 KM' }).map(([value, label]) => `<option value="${value}" ${state.agentTask === value ? 'selected' : ''}>${label}</option>`).join('')}</select></div><div class="field"><label for="dataset">ADaM 数据集</label><input id="dataset" value="${esc(selectedDataset)}" placeholder="如 ADQS"></div></div>
      <div class="form-row">${Object.entries(mapping).map(([key, value]) => `<div class="field"><label for="m_${key}">${esc(key)} 变量</label><input id="m_${key}" value="${esc(value)}"></div>`).join('')}</div>
      <div id="scopeBlock" class="notice" hidden><label class="check"><input type="checkbox" id="scopeConfirmed"><span>源数据已按 SAP 限定到目标参数/访视，目标分析中每位受试者仅有一条记录；生成程序会检查重复受试者。</span></label></div>
      <label class="check"><input type="checkbox" id="confirmed" ${state.approved.size ? 'checked' : ''}><span>我已在规则审阅页核对本程序所需统计口径和证据。</span></label><div class="spacer"></div><button class="btn primary" onclick="generate()">生成 SAS 候选程序</button>
    </section><section class="panel"><h2>生成结果</h2>${state.sas ? `<pre>${esc(state.sas)}</pre><button class="btn" onclick="downloadSas()">下载 .sas</button>` : '<div class="empty">程序将在此显示。生成结果不代表已验证。</div>'}</section></div>`;
};

function taskChanged() {
  const task = document.getElementById('task').value;
  if (state.agentTask !== task) {
    selectReviewTask(task);
    return;
  }
  document.getElementById('scopeBlock').hidden = !['continuous', 'binary', 'km'].includes(task);
}

generate = async function () {
  if (!document.getElementById('confirmed').checked) return toast('请确认已核对本程序所需规则');
  const task = document.getElementById('task').value;
  if (['continuous', 'binary', 'km'].includes(task) && !document.getElementById('scopeConfirmed').checked) return toast('请确认源数据参数、访视和受试者记录范围');
  const mapping = {};
  document.querySelectorAll('[id^="m_"]').forEach(input => { mapping[input.id.slice(2)] = input.value.trim(); });
  try {
    const result = await api('/api/generate', {
      task,
      dataset: document.getElementById('dataset').value.trim(),
      mapping,
      confirmed_rule_ids: [...state.approved],
      analysis_scope_confirmed: document.getElementById('scopeConfirmed')?.checked || false
    });
    state.sas = result.sas;
    render();
  } catch (error) { toast(error.message); }
};

// The base HTML renders before this enhancement script is loaded. Override its
// page dispatcher so the added Agent page is reachable while keeping the
// existing file-selection handler active.
render = function () {
  nav();
  const app = document.getElementById('app');
  app.innerHTML = ({ overview, sources, agent, review, lineage, code, validation }[state.page] || overview)();
  if (state.page === 'sources') {
    document.getElementById('files')?.addEventListener('change', event => {
      state.files = [...event.target.files];
      state.analysis = null;
      state.agent = null;
      state.agentMapping = {};
      state.agentDataset = '';
      state.agentModelSourceIndexes = [];
      state.approved.clear();
      state.sas = '';
      state.logResult = null;
      state.compareResult = null;
      render();
    });
  }
  if (state.page === 'code') {
    const task = document.getElementById('task');
    if (task) {
      task.value = state.agentTask;
      taskChanged();
    }
  }
};

render();
