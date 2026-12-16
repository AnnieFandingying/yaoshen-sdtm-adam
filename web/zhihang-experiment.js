/* Adds the SDTM→ADaM experiment to the existing Zhihang navigation entries. */
const zhStages = [
  {title: '资料与来源', page: 'sources', status: '上传并解析材料'},
  {title: '规则审阅', page: 'rules', status: '确认 SAP 规则'},
  {title: '程序复核', page: 'code', status: '确认映射并生成候选'},
  {title: '中心验证', page: 'validation', status: '复算与敏感性条件'}
];
const zhRoleLabels = {
  sdtm_define: 'SDTM define.xml',
  adam_define: 'ADaM define.xml',
  screened_rules: 'SAP / 经审评筛选的规则材料',
  report_methods: '报告方法材料',
  applicant_sas: '申请人 ADaM 衍生 SAS 源码',
  main_analysis_sas: '主要结果分析 SAS 源码',
  table_shell: 'TFL 表壳 / 结果格式要求'
};
const zhState = {
  files: [],
  result: null,
  agentReview: null,
  agentTask: 'baseline',
  agentModelTask: 'rule_candidates',
  agentUseModel: false,
  agentModelSourceIndexes: new Set(),
  agentBusy: false,
  agentError: '',
  endpointTrace: null,
  endpointTraceBusy: false,
  endpointTraceError: '',
  traceDataset: '',
  traceVariable: '',
  lineageDataset: null,
  lineageSearch: '',
  lineageKind: 'all',
  lineagePage: 0,
  historicalLineage: null,
  historicalLineageLoading: false,
  historicalLineageError: '',
  lineageShowHistorical: false,
  modelHealth: null,
  modelAudit: null,
  modelAuditLoading: false,
  modelAuditError: '',
  selectedLineageEdge: null,
  selectedLineageNode: null,
  selectedLineageUnresolved: null,
  materialChanges: [],
  revalidationSelections: {},
  analysisTask: 'baseline',
  analysisProgramMode: 'existing_adam',
  analysisMapping: {population_value:'Y', treatment_emergent_value:'Y'},
  analysisRuleIds: new Set(),
  analysisRuleQuery: '',
  analysisRuleOpenTopics: new Set(),
  analysisScopeConfirmed: false,
  confirmedRules: new Set(),
  selectedRuleIds: new Set(),
  mappings: [],
  primary: null,
  sensitivity: null,
  sensitivityReadiness: null,
  sensitivityReadinessLoading: false,
  sensitivityReadinessError: '',
  studySensitivity: null,
  studySensitivityError: '',
  studySensitivityBusy: false,
  studySensitivityQuote: '',
  studySensitivityRuleId: '',
  studySensitivityRules: {},
  studySensitivityQuotes: {},
  sensitivityDemo: null,
  sensitivityDemoLoading: false,
  sensitivityDemoError: '',
  syntheticDataFile: null,
  syntheticDataAttested: false,
  syntheticDataError: '',
  busy: false,
  attested: false,
  error: '',
  query: '',
  page: 0,
  pageSize: 35,
  mappingQuery: '',
  mappingPage: 0,
  mappingPageSize: 100,
  resultTabs: {rules: 'rules', compare: 'program'},
  downloads: {}
};

function zhEsc(value) {
  return String(value ?? '').replace(/[&<>"']/g, char => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[char]));
}

function zhSetSlotFiles(slot, input) {
  const roles = {
    sdtm: 'sdtm_define',
    adam: 'adam_define',
    rules: 'screened_rules',
    sas: 'applicant_sas',
    mainSas: 'main_analysis_sas',
    tfl: 'table_shell'
  };
  const incomingFiles = [...input.files];
  if (!incomingFiles.length) return;
  const existingFiles = zhState.files.filter(item => item.slot === slot);
  const existingKeys = new Set(existingFiles.map(item => zhFileKey(item.file)));
  const addedFiles = incomingFiles.filter(file => {
    const key = zhFileKey(file);
    if (existingKeys.has(key)) return false;
    existingKeys.add(key);
    return true;
  });
  addedFiles.forEach(file => zhState.files.push({file, slot, role: roles[slot]}));
  zhInvalidateAnalysis();
  if (!addedFiles.length && incomingFiles.length) {
    zhState.error = '这些文件已在本轮材料列表中，没有重复添加。';
  }
  zhRenderSources();
}

function zhFileKey(file) {
  return [file.name, file.size, file.lastModified].join('|');
}

function zhRenderSources() {
  zhRefreshEntry();
}

function zhInvalidateAnalysis() {
  zhState.result = null;
  zhState.agentReview = null;
  zhState.agentModelSourceIndexes.clear();
  zhState.agentModelTask = 'rule_candidates';
  zhState.agentUseModel = false;
  zhState.agentBusy = false;
  zhState.agentError = '';
  zhState.confirmedRules.clear();
  zhState.selectedRuleIds.clear();
  zhState.mappings = [];
  zhState.primary = null;
  zhState.sensitivity = null;
  zhState.sensitivityReadiness = null;
  zhState.sensitivityReadinessLoading = false;
  zhState.sensitivityReadinessError = '';
  zhState.studySensitivity = null;
  zhState.studySensitivityError = '';
  zhState.studySensitivityQuote = '';
  zhState.sensitivityDemo = null;
  zhState.sensitivityDemoError = '';
  zhState.endpointTrace = null;
  zhState.endpointTraceError = '';
  zhState.lineageShowHistorical = false;
  zhState.analysisTask = 'baseline';
  zhState.analysisProgramMode = 'existing_adam';
  zhState.analysisMapping = {population_value:'Y',treatment_emergent_value:'Y'};
  zhState.analysisRuleIds.clear();
  zhState.analysisRuleQuery='';
  zhState.analysisRuleOpenTopics.clear();
  zhState.analysisScopeConfirmed = false;
  zhState.materialChanges = [];
  zhState.revalidationSelections = {};
  zhState.error = '';
  zhState.page = 0;
}

function zhRemoveFile(index) {
  zhState.files.splice(index, 1);
  zhInvalidateAnalysis();
  zhRenderSources();
}

function zhChangeEntry(page) {
  if (!['sources','rules','lineage','compare','code','validation'].includes(page)) return;
  nav(page);
}

function zhWorkflowRail(activePage) {
  const activeStage = activePage === 'sources' || activePage === 'lineage' ? 0
    : activePage === 'rules' || activePage === 'compare' ? 1
    : activePage === 'code' ? 2 : 3;
  const statuses = [
    zhState.result ? '已解析 · 来源待核 ' + zhState.result.lineage.unresolved.length : '等待上传',
    zhState.result ? zhState.result.rules.length + ' 条规则候选' : '等待资料解析',
    zhState.primary ? zhState.primary.status : '待确认映射',
    zhState.sensitivity ? zhState.sensitivity.status : '等待中心复算'
  ];
  return `<section class="zh-exp-rail"><div class="zh-rail-heading"><b>SDTM→ADaM 审评流程</b><span>沿用当前智航工作台入口分步完成</span></div><div class="zh-rail-grid">${zhStages.map((stage,index)=>`<button class="zh-rail-step ${activeStage===index?'active':''} ${index<activeStage?'past':''}" onclick="zhChangeEntry('${stage.page}')"><span class="zh-rail-number">${index+1}</span><span class="zh-rail-text"><b>${zhEsc(stage.title)}</b><small>${zhEsc(statuses[index])}</small></span>${index<zhStages.length-1?'<i aria-hidden="true">→</i>':''}</button>`).join('')}</div></section>`;
}

function zhStatus(kind, text) {
  return `<span class="zh-exp-status ${kind}">${zhEsc(text)}</span>`;
}

function zhInvalidateSyntheticResult() {
  zhState.sensitivityDemo = null;
  zhState.sensitivityDemoError = '';
}

function zhSavedFilesTable() {
  if (!zhState.files.length) return `<div class="zh-exp-empty">尚未选择材料。可以先上传目前已有的 define.xml，再逐步补充 SAP 和申请人 SAS。17 份 .txt 格式 SAS 文件可放在 SAS 源码栏。</div>`;
  return `<div class="zh-exp-table-wrap"><table class="zh-exp-table"><thead><tr><th>文件</th><th>材料用途</th><th>大小</th><th></th></tr></thead><tbody>${zhState.files.map((item,index)=>`<tr><td>${zhEsc(item.file.name)}</td><td>${zhEsc(zhRoleLabels[item.role])}</td><td>${Math.ceil(item.file.size/1024)} KB</td><td><button class="zh-exp-link-button" onclick="zhRemoveFile(${index})">移除</button></td></tr>`).join('')}</tbody></table></div>`;
}

function zhUploadPanel() {
  const counts = Object.fromEntries(['sdtm','adam','rules','sas','mainSas','tfl'].map(slot => [slot, zhState.files.filter(item => item.slot === slot).length]));
  const hasDefine = counts.sdtm + counts.adam > 0;
  const missing = zhMissingMaterials();
  return `<section class="zh-exp-card"><div class="zh-exp-card-head"><div><h2>在本次研究资料入口添加材料</h2><p>可以分阶段上传。先有 SDTM 或 ADaM define.xml 中任意一类即可解析已有材料，之后可补充另一类、SAP 或 SAS。</p></div>${zhState.result?zhStatus('ok','已解析'):zhStatus(hasDefine?'warn':'neutral',hasDefine?'可进行资料解析':'等待 define.xml')}</div><div class="zh-exp-slot-help"><b>材料齐备程度</b><span>只有 SDTM：可看源数据定义，暂不能形成到 ADaM 的完整来源关系。</span><span>只有 ADaM：可看目标数据定义和待核来源。</span><span>两类都有：可检查 define.xml 明示的 SDTM→ADaM 来源关系。</span><span>SAP 和申请人源码用于规则、衍生核对；主要分析程序与 TFL 表壳可单独补充，用于评估敏感性分析准备情况。</span></div><div class="zh-slot-grid"><label class="zh-slot"><b>① SDTM define.xml <span>已加 ${counts.sdtm} 份</span></b><small>SDTM 源数据域和变量说明。当前没有时可先用 ADaM 开始部分解析。</small><input type="file" multiple accept=".xml" onchange="zhSetSlotFiles('sdtm',this)"></label><label class="zh-slot"><b>② ADaM define.xml <span>已加 ${counts.adam} 份</span></b><small>ADaM 分析数据集和变量来源。当前没有时可先用 SDTM 开始部分解析。</small><input type="file" multiple accept=".xml" onchange="zhSetSlotFiles('adam',this)"></label><label class="zh-slot"><b>③ SAP / 规则材料 <span>已加 ${counts.rules} 份</span></b><small>经审评筛选的 SAP、方案或规则摘录，支持 PDF、DOCX、TXT 或 MD。</small><input type="file" multiple accept=".pdf,.docx,.txt,.md" onchange="zhSetSlotFiles('rules',this)"></label><label class="zh-slot"><b>④ 申请人 SAS 源码 <span>已加 ${counts.sas} 份</span></b><small>SAS 或以 TXT 保存的程序。选择 TXT 后系统按源码处理。</small><input type="file" multiple accept=".sas,.txt" onchange="zhSetSlotFiles('sas',this)"></label><label class="zh-slot"><b>⑤ 主要结果分析 SAS <span>已加 ${counts.mainSas} 份</span></b><small>敏感性分析需要以已审阅的主要结果程序为基准。只上传程序源码，不上传患者记录。</small><input type="file" multiple accept=".sas,.txt" onchange="zhSetSlotFiles('mainSas',this)"></label><label class="zh-slot"><b>⑥ TFL / 表壳说明 <span>已加 ${counts.tfl} 份</span></b><small>可上传获批的 DOCX、PDF、TXT 或 MD 表格要求/表壳。当前不接收含患者结果的 Excel 或真实 TFL 数据文件。</small><input type="file" multiple accept=".docx,.pdf,.txt,.md" onchange="zhSetSlotFiles('tfl',this)"></label></div>${zhSavedFilesTable()}<label class="zh-exp-attest"><input type="checkbox" ${zhState.attested?'checked':''} onchange="zhState.attested=this.checked;zhState.error='';zhRenderSources()"><span>我确认所选材料仅含元数据、SAP/规则文字和 SAS 源码，不含真实受试者记录或临床结果数据。</span></label><div class="zh-exp-actions"><button class="btn primary" onclick="zhAnalyze()" ${!hasDefine||!zhState.attested||zhState.busy?'disabled':''}>${zhState.busy?'正在解析…':'解析目前已上传材料'}</button><span class="zh-exp-hint">${hasDefine?`可以开始解析。${missing.length?'后续待补：'+zhEsc(missing.join('、')):'当前阶段材料齐全。'}`:'先上传 SDTM 或 ADaM define.xml 任意一种即可开始。'}</span></div>${zhState.error?`<div class="zh-exp-error">${zhEsc(zhState.error)}</div>`:''}</section>`;
}

function zhMissingMaterials() {
  return [
    !zhState.files.some(item => item.role === 'sdtm_define') && 'SDTM define.xml（补齐后才能核对 SDTM→ADaM 来源）',
    !zhState.files.some(item => item.role === 'adam_define') && 'ADaM define.xml（补齐后才能核对 SDTM→ADaM 来源）',
    !zhState.files.some(item => item.role === 'screened_rules') && 'SAP / 经审评筛选的规则材料（规则依据待补）',
    !zhState.files.some(item => item.role === 'applicant_sas') && '申请人 SAS 源码（程序解读待补）'
  ].filter(Boolean);
}

function zhSourcesExperiment() {
  return `${zhWorkflowRail('sources')}${zhUploadPanel()}${zhState.result?zhSummaryCards()+zhMetadataDetails()+zhStageGuide('sources'):zhStageGuide('sources')}`;
}

function zhMetadataDetails() {
  const groups = [
    ['SDTM define.xml 文件', zhState.result.metadata.sdtm],
    ['ADaM define.xml 文件', zhState.result.metadata.adam]
  ];
  return groups.map(([title, files]) => `<section class="zh-exp-card"><div class="zh-exp-card-head"><div><h2>${zhEsc(title)}</h2><p>查看每个文件解析到的数据集、变量数量和版本标识。</p></div>${zhStatus(files.length?'ok':'warn',files.length?`${files.length} 份已解析`:'未提供或未解析')}</div>${files.length?`<div class="zh-exp-table-wrap"><table class="zh-exp-table"><thead><tr><th>文件</th><th>数据集数</th><th>变量数</th><th>版本 / 文件指纹</th></tr></thead><tbody>${files.map(file=>`<tr><td>${zhEsc(file.filename)}</td><td>${Number(file.dataset_count).toLocaleString()}</td><td>${Number(file.variable_count).toLocaleString()}</td><td>${zhEsc(file.material_version)}</td></tr>`).join('')}</tbody></table></div>`:`<div class="zh-exp-empty">目前没有该类型的 define.xml。若本任务需要核对 SDTM→ADaM 来源关系，请补充后重新解析。</div>`}</section>`).join('');
}

function zhSummaryCards() {
  const result = zhState.result;
  const sdtm = result.metadata.sdtm.reduce((sum,row)=>sum+row.dataset_count,0);
  const adam = result.metadata.adam.reduce((sum,row)=>sum+row.dataset_count,0);
  const stats = [
    ['SDTM 数据集',sdtm,'本次上传的 SDTM define.xml 中识别到的数据集数量。为 0 表示未提供或未解析到 SDTM 定义。'],
    ['ADaM 数据集',adam,'本次上传的 ADaM define.xml 中识别到的数据集数量。为 0 表示未提供或未解析到 ADaM 定义。'],
    ['明确来源关系',result.lineage.edges.length,'define.xml 中能明确定位的来源变量到目标变量的关系数量。'],
    ['待核来源',result.lineage.unresolved.length,'define.xml 没写清楚或存在歧义的目标变量数量，需要结合 SAP 和 SAS 查看。'],
    ['SAP 规则候选',result.rules.length,'系统从材料中找出的规则原文候选数量。'],
    ['SAS 程序步骤',result.applicant_program.steps.length,'从已上传 SAS 源码拆出的处理步骤数量。'],
    ['风险提示',result.applicant_program.risks.length,'静态扫描命中的可疑代码线索数量。提'],
    ['外部依赖',result.applicant_program.dependencies.length,'本次上传源码引用但未能在材料中解析其定义的宏或程序依赖数量。']
  ];
  return `<section class="zh-exp-metrics">${stats.map(([label,value,meaning])=>`<article title="${zhEsc(meaning)}"><span>${zhEsc(label)}</span><b>${Number(value).toLocaleString()}</b><small>${zhEsc(meaning)}</small></article>`).join('')}</section><section class="zh-exp-card zh-exp-reading"><h2>这些数字怎么读</h2><p>它们是材料解析和静态检查的工作量/状态指标，不是统计结论，也没有统一的“越多越好”标准。先确认材料是否齐全，再查看待核项、规则出处和代码位置。</p></section>${result.blockers.length?`<section class="zh-exp-card zh-exp-blockers"><h2>当前阻断或待补条件</h2><ul>${result.blockers.map(item=>`<li>${zhEsc(item)}</li>`).join('')}</ul></section>`:''}${result.notes.length?`<details class="zh-exp-card zh-exp-notes"><summary>材料解析说明（${result.notes.length} 项）</summary><ul>${result.notes.map(item=>`<li>${zhEsc(item)}</li>`).join('')}</ul></details>`:''}`;
}

function zhStageGuide(stage) {
  const guides = {
    sources: {
      title: '第 1 步｜资料解析',
      goal: '把可用 define.xml、SAP 规则文字和申请人 SAS 放进同一研究任务，生成可追溯的材料清单。',
      inspect: '看两类 define.xml 是否都已提供、数据集数量是否合理、来源关系和待核来源数量；再看 SAP 候选及 SAS 步骤是否为 0。',
      done: 'define.xml 中至少一种已解析。若要检查 SDTM→ADaM 来源，SDTM 和 ADaM 两类都需有。缺 SAP 或 SAS 时先补材料，再重新解析。',
      next: '先去“规则审阅”核对 SAP 原文，再去“衍生关系”看变量来源。'
    },
    rules: {
      title: '第 2 步｜规则确认',
      goal: '确定本研究真正采用的规则口径，不能仅凭自动提取的候选文字下结论。',
      inspect: '每条候选看来源文件、页码/段落和原文。只确认已在获批材料中核实且适用于当前研究的规则。',
      done: '关键规则有原文出处并由审阅人员逐条确认。矛盾、缺少依据或无法判断的规则保持未确认。',
      next: '去“程序解读与比对”查看代码位置和待核线索，再从“衍生关系”选择有依据的映射。'
    },
    lineage: {
      title: '第 1 步｜核对变量来源',
      goal: '检查 ADaM 目标变量是否能沿 define.xml 的明确说明追溯到来源变量。',
      inspect: '“明确关系”表示文件写明的来源。“待核来源”表示文件信息不足或有歧义，不自动视为程序错误。',
      done: '重点目标变量的来源已由专家核对；多版本同名变量已确认适用版本。',
      next: '规则核对完成后，在“代码工作台”加入少量代表性变量映射。'
    },
    compare: {
      title: '第 2 步｜程序解读与规则比对',
      goal: '把申请人 SAS 的处理步骤与 SAP 规则候选对应起来，找出需要进一步核实的位置。',
      inspect: '看程序步骤及行号、风险提示的代码片段与复核建议、未提供的外部宏。每个提示都要回看源码上下文。',
      done: '对重要提示已有处理意见；缺失宏或源码片段不足时，明确保留待补，不判定已符合。',
      next: '完成规则和代表性映射确认后，进入“代码工作台”生成有限范围的复核候选。'
    },
    code: {
      title: '第 3 步｜复核程序编制',
      goal: '将已确认的规则和来源映射写入有范围限制的 SAS 候选程序。',
      inspect: '看映射的 SDTM 来源、ADaM 目标、表达式和关联规则；生成后看未完成项、静态提示、快照编号和代码哈希。',
      done: '每条映射均经人工核实并有依据。转换或统计口径映射关联已确认规则；define.xml 明示且直接传递的来源映射可依据来源说明确认。候选程序的待补项已处理或明确记录。',
      next: '下载 SAS 候选后，在获批的中心 SAS 环境审阅和执行，保存环境信息与 Log。'
    },
    validation: {
      title: '第 4 步｜中心验证与结果处置',
      goal: '在获批 SAS 环境独立执行复核程序，将结果与申请人结果按确认的口径比较。',
      inspect: '页面上的材料数、规则数和代码提示只说明静态检查情况。真正验证还需要 SAS Log、执行环境、参考结果和差异处置记录。',
      done: '中心完成执行，专家核对规则/样本/分母/数值，差异有证据和处置意见。当前本地 PoC 不执行 SAS，所以不能在页面上标成统计验证通过。',
      next: '保存本轮报告和证据；若发现通用问题，走医院已有的模块维护和回归审批流程。'
    }
  }[stage];
  if (!guides) return '';
  return `<section class="zh-exp-card zh-exp-guide"><div class="zh-exp-card-head"><div><h2>${zhEsc(guides.title)}</h2><p>${zhEsc(guides.goal)}</p></div></div><div class="zh-exp-step-help"><article><b>这一步看什么</b><span>${zhEsc(guides.inspect)}</span></article><article><b>何时算完成</b><span>${zhEsc(guides.done)}</span></article><article><b>下一步</b><span>${zhEsc(guides.next)}</span></article></div></section>`;
}

function zhRecordCsv(filename, columns, rows) {
  zhState.downloads[filename] = {columns,rows};
  return filename;
}

function zhCsvCell(value) {
  return `"${String(value ?? '').replace(/"/g,'""')}"`;
}

function zhDownloadCsv(filename) {
  const data = zhState.downloads[filename];
  if (!data) return;
  const lines = [data.columns.map(zhCsvCell).join(',')];
  data.rows.forEach(row=>lines.push(data.columns.map(key=>zhCsvCell(row[key])).join(',')));
  zhDownloadText(filename,'\ufeff'+lines.join('\r\n'),'text/csv;charset=utf-8');
}

function zhDownloadText(filename, text, type='text/plain;charset=utf-8') {
  const anchor = document.createElement('a');
  anchor.href = URL.createObjectURL(new Blob([text],{type}));
  anchor.download = filename;
  anchor.click();
  setTimeout(()=>URL.revokeObjectURL(anchor.href),1000);
}

function zhGetTablePage(rows) {
  const needle = zhState.query.trim().toLowerCase();
  const filtered = needle ? rows.filter(row=>Object.values(row).some(value=>String(value??'').toLowerCase().includes(needle))) : rows;
  const pageCount = Math.max(1,Math.ceil(filtered.length/zhState.pageSize));
  zhState.page = Math.min(zhState.page,pageCount-1);
  const start = zhState.page*zhState.pageSize;
  const shown = filtered.slice(start,start+zhState.pageSize);
  return {filtered,pageCount,start,shown};
}

function zhTable(columns, rows, filename, downloadColumns=columns.map(item=>item.key)) {
  zhRecordCsv(filename,downloadColumns,rows);
  const {filtered,pageCount,start,shown} = zhGetTablePage(rows);
  const header = columns.map(column=>`<th>${zhEsc(column.label)}</th>`).join('');
  const body = shown.map(row=>`<tr>${columns.map(column=>`<td>${column.render?column.render(row):zhEsc(row[column.key])}</td>`).join('')}</tr>`).join('');
  return `<div class="zh-exp-table-controls"><input id="zh-exp-search" value="${zhEsc(zhState.query)}" placeholder="搜索当前表格" oninput="zhSetQuery(this.value)"><button class="btn small" onclick="zhDownloadCsv('${zhEsc(filename)}')">下载 CSV</button></div>${shown.length?`<div class="zh-exp-table-wrap"><table class="zh-exp-table"><thead><tr>${header}</tr></thead><tbody>${body}</tbody></table></div><div class="zh-exp-pager"><span>${start+1}–${Math.min(start+shown.length,filtered.length)} / ${filtered.length}</span><button class="btn small" onclick="zhPage(-1)" ${zhState.page===0?'disabled':''}>上一页</button><span>${zhState.page+1} / ${pageCount}</span><button class="btn small" onclick="zhPage(1)" ${zhState.page>=pageCount-1?'disabled':''}>下一页</button></div>`:'<div class="zh-exp-empty">没有匹配项。</div>'}`;
}

function zhSetQuery(value) {
  zhState.query = value;
  zhState.page = 0;
  zhRefreshEntry();
  const search = document.getElementById('zh-exp-search');
  if (search) {search.focus();search.setSelectionRange(value.length,value.length);}
}

function zhPage(delta) {
  zhState.page = Math.max(0,zhState.page+delta);
  zhRefreshEntry();
}

function zhRefreshEntry() {
  render();
  if (typeof toggleNav === 'function') toggleNav(false);
}

function zhReadFile(file) {
  return new Promise((resolve,reject)=>{
    const reader = new FileReader();
    reader.onload = ()=>resolve({filename:file.name,content_base64:String(reader.result).split(',')[1]});
    reader.onerror = ()=>reject(new Error(`读取文件失败：${file.name}`));
    reader.readAsDataURL(file);
  });
}

async function zhPayload() {
  const documents = await Promise.all(zhState.files.map(async item=>({...await zhReadFile(item.file),role:item.role})));
  return {documents,no_clinical_data_attested:true};
}

async function zhRequest(url,payload) {
  let response;
  try {
    response = await fetch(url,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});
  } catch (error) {
    throw new Error(`无法连接本地工作台后端（${error.message||'网络连接失败'}）。请确认后端服务正在运行，并从 http://127.0.0.1:8766/ 打开工作台。不要直接双击打开 HTML 文件，也不要使用已停止服务的旧端口。`);
  }
  let data;
  try {
    data = await response.json();
  } catch {
    throw new Error(`后端已响应，但返回内容无法读取为 JSON（HTTP ${response.status}）。请刷新工作台后重试，并查看服务端错误记录。`);
  }
  if (!response.ok) throw new Error(data.error||`请求失败（HTTP ${response.status}）`);
  return data;
}

async function zhAnalyze() {
  const hasDefine = zhState.files.some(item => item.role === 'sdtm_define' || item.role === 'adam_define');
  if (!hasDefine) {zhState.error='请至少上传 SDTM 或 ADaM define.xml 中的一种，再开始资料解析。';zhRefreshEntry();return;}
  if (!zhState.attested) {zhState.error='请确认材料不含受试者记录或临床结果。';zhRefreshEntry();return;}
  zhState.busy=true;zhState.error='';zhRefreshEntry();
  try {
    const payload = await zhPayload();
    const requestBytes = new TextEncoder().encode(JSON.stringify(payload)).byteLength;
    if (requestBytes > 20 * 1024 * 1024) throw new Error('全部材料编码后超过 20 MiB 请求上限。请减少不相关材料或分次开展研究任务。');
    const priorSnapshot=zhReadPriorSnapshot();
    const previousMappings = priorSnapshot?.mappings || zhState.mappings.map(row=>({...row,materials:zhPriorDefineMaterialNames()}));
    const previousPrograms = priorSnapshot?.programs || (zhState.primary ? [{...zhState.primary,confirmed_rule_ids:[...zhState.confirmedRules]}] : []);
    const previousSensitivity = priorSnapshot?.sensitivity_programs || (zhState.sensitivity ? [{...zhState.sensitivity}] : []);
    zhState.result=await zhRequest('/api/sdtm/analyze-enhanced',payload);
    zhState.materialChanges=await zhCheckMaterialChanges(payload,zhState.result,previousMappings,previousPrograms,previousSensitivity);
    zhState.agentReview=null;zhState.agentError='';zhState.agentModelSourceIndexes.clear();zhState.agentUseModel=false;
    zhState.confirmedRules.clear();zhState.selectedRuleIds.clear();zhState.mappings=[];zhState.primary=null;zhState.sensitivity=null;zhState.studySensitivity=null;zhState.studySensitivityError='';zhState.endpointTrace=null;zhState.endpointTraceError='';zhState.page=0;zhState.query='';zhState.mappingQuery='';zhState.mappingPage=0;
    toast(`解析完成：${zhState.result.lineage.edges.length} 条明确来源关系，${zhState.result.lineage.unresolved.length} 个待核关系`);
  } catch(error) {zhState.error=error.message;}
  finally {zhState.busy=false;zhRefreshEntry();}
}

function zhSnapshotStorageKey() {
  let profile = {};
  try { profile = typeof pinfo === 'function' ? pinfo() : {}; } catch (_) {}
  const projectKey = profile.acceptanceNumber || profile.studyName || profile.name || 'temporary-study';
  return `zhihang-material-snapshot:${projectKey}`;
}

function zhReadPriorSnapshot() {
  try {
    const value = sessionStorage.getItem(zhSnapshotStorageKey());
    return value ? JSON.parse(value) : null;
  } catch (_) {
    return null;
  }
}

function zhPriorDefineMaterialNames() {
  const prior = zhReadPriorSnapshot();
  return (prior?.materials || []).filter(item=>['sdtm_define','adam_define'].includes(item.role)).map(item=>item.filename);
}

function zhPersistCurrentSnapshot() {
  if (!zhState.result) return;
  const materials=zhState.result.materials.map(item=>({filename:item.filename,role:item.role,sha256:item.sha256}));
  const rules=zhState.result.rules.map(rule=>({...rule,confirmed:zhState.confirmedRules.has(rule.id)}));
  const mappings=zhState.mappings.map(row=>({...row,materials:zhPriorDefineMaterialNames()}));
  const programs=zhState.primary?[{...zhState.primary,confirmed_rule_ids:[...zhState.confirmedRules]}]:[];
  const sensitivityPrograms=zhState.sensitivity?[{...zhState.sensitivity}]:[];
  try {
    sessionStorage.setItem(zhSnapshotStorageKey(),JSON.stringify({materials,rules,mappings,programs,sensitivity_programs:sensitivityPrograms}));
  } catch (_) {}
}

async function zhCheckMaterialChanges(payload, analysis, previousMappings, previousPrograms, previousSensitivity) {
  const prior = zhReadPriorSnapshot();
  const priorItems = new Map((prior?.materials || []).map(item=>[`${item.role}|${item.filename}`,item]));
  const changed = analysis.materials.filter(item=>{
    const old=priorItems.get(`${item.role}|${item.filename}`);
    return old && old.sha256 && item.sha256 && old.sha256!==item.sha256;
  });
  const findings=[];
  for (const item of changed) {
    try {
      const response=await zhRequest('/api/sdtm/material-change',{
        ...payload,
        material_id:item.filename,
        material_role:item.role,
        old_sha256:priorItems.get(`${item.role}|${item.filename}`).sha256,
        new_sha256:item.sha256,
        prior_rules:prior.rules||[],
        mappings:previousMappings,
        programs:previousPrograms,
        sensitivity_programs:previousSensitivity
      });
      findings.push(response);
    } catch (error) {
      findings.push({material_id:item.filename,error:error.message});
    }
  }
  const currentMaterials=analysis.materials.map(item=>({filename:item.filename,role:item.role,sha256:item.sha256}));
  try {
    sessionStorage.setItem(zhSnapshotStorageKey(),JSON.stringify({materials:currentMaterials,rules:analysis.rules||[],mappings:previousMappings,programs:previousPrograms,sensitivity_programs:previousSensitivity}));
  } catch (_) {}
  return findings;
}

async function zhMarkMaterialItemsRevalidated(materialId, category) {
  const selectionKey=`${materialId}|${category}`;
  const itemIds=zhState.revalidationSelections[selectionKey]||[];
  if (!itemIds.length) return toast('请先选择已完成复核的项目');
  try {
    const checklist=await zhRequest('/api/sdtm/material-change/revalidated',{
      material_id:materialId,
      item_category:category,
      item_ids:itemIds
    });
    const change=zhState.materialChanges.find(item=>item.material_id===materialId);
    if(change) change.revalidation_checklist=checklist;
    zhState.revalidationSelections[selectionKey]=[];
    zhRefreshEntry();
  } catch(error) {
    zhState.error=error.message;
    zhRefreshEntry();
  }
}

function zhToggleRevalidationItem(materialId, category, itemId, checked) {
  const key=`${materialId}|${category}`;
  const selected=new Set(zhState.revalidationSelections[key]||[]);
  if(checked) selected.add(itemId);
  else selected.delete(itemId);
  zhState.revalidationSelections[key]=[...selected];
}

function zhExperimentBanner(entry) {
  const stage = entry==='sources'||entry==='lineage'?0:entry==='rules'||entry==='compare'?1:entry==='code'?2:3;
  const status = [zhState.result?'材料已解析':'等待材料',zhState.result?`${zhState.result.rules.length} 条规则候选`:'等待解析',zhState.primary?.status||'待人工映射',zhState.sensitivity?.status||'待中心验证'];
  return `<section class="zh-exp-rail"><div class="zh-rail-heading"><b>本研究 SDTM→ADaM 审评流程</b><span>直接使用智航原有入口逐步处理</span></div><div class="zh-rail-grid">${zhStages.map((step,index)=>`<button class="zh-rail-step ${stage===index?'active':''}" onclick="zhGo('${step.page}')"><span class="zh-rail-number">${index+1}</span><span class="zh-rail-text"><b>${zhEsc(step.title)}</b><small>${zhEsc(status[index])}</small></span>${index<3?'<i>→</i>':''}</button>`).join('')}</div></section>`;
}

function zhGo(page) {
  state.page=page;
  toggleNav(false);
  render();
  window.scrollTo({top:0,behavior:'instant'});
}

function zhOverviewPanel() {
  const result = zhState.result;
  return `${zhExperimentBanner('overview')}<section class="zh-exp-card zh-overview-panel"><div class="zh-exp-card-head"><div><h2>SDTM→ADaM 单项研究实验</h2><p>按资料解析、规则与程序核验、候选程序编制、中心验证四阶段推进。每次结果由本轮上传材料生成。</p></div><button class="btn primary" onclick="zhGo('sources')">${result?'继续查看本轮结果':'开始本轮分析'} →</button></div>${result?zhSummaryCards():`<div class="zh-exp-empty">先上传本研究的 SDTM/ADaM define.xml、SAP 和申请人 SAS。解析完成前不显示研究数据或分析结果。</div>`}</section>${result?zhStageGuide('sources'):''}`;
}

function zhSourcesPanel() {
  const changes=zhState.materialChanges||[];
  const changePanel=changes.length?`<section class="zh-exp-card"><div class="zh-exp-card-head"><div><h2>材料版本变化影响</h2><p>本浏览器会话检测到已有材料哈希发生变化。逐项复核并勾选完成项后，提交复核状态。</p></div>${zhStatus('warn',`${changes.length} 份材料变化`)}</div>${changes.map(change=>`<article class="zh-change-card"><b>${zhEsc(change.material_id||'材料')} · ${zhEsc(change.change_record?.material_role||'角色未识别')}</b>${change.error?`<span>${zhEsc(change.error)}</span>`:`<span>${zhEsc(change.change_record?.change_summary?.recommendation||'请根据影响清单重新核验。')}</span><small>待复核 ${Number(change.revalidation_checklist?.total_items||0)} 项</small>${(change.revalidation_checklist?.checklist||[]).map(group=>{const category={'变量映射':'mappings','确认规则':'rules','生成程序':'programs','敏感性程序':'sensitivity_programs'}[group.category]||'';return `<div class="zh-revalidation-group"><b>${zhEsc(group.category)} · ${zhEsc(group.action)}</b>${(group.items||[]).map(item=>`<label><input type="checkbox" onchange="zhToggleRevalidationItem('${zhEsc(change.material_id)}','${category}','${zhEsc(item)}',this.checked)"><span>${zhEsc(item)}</span></label>`).join('')}<button class="btn small" onclick="zhMarkMaterialItemsRevalidated('${zhEsc(change.material_id)}','${category}')" ${category?'':'disabled'}>提交已复核项</button></div>`}).join('')||'<span>当前没有待复核项。</span>'}`}</article>`).join('')}</section>`:'';
  return `${zhWorkflowBanner('sources')}${zhUploadPanel()}${zhState.result?zhSummaryCards()+zhMetadataDetails()+changePanel+zhStageGuide('sources'):zhStageGuide('sources')}`;
}

const zhAgentTasks = {
  baseline: '基线描述',
  teae: 'TEAE 安全性',
  continuous: '连续型疗效',
  binary: '二分类疗效',
  km: 'KM 生存分析'
};

function zhAgentSetTask(task) {
  zhState.agentTask = task;
  zhState.agentReview = null;
  zhState.agentError = '';
  zhRefreshEntry();
}

function zhAgentToggleModelSource(index, checked) {
  if (checked) zhState.agentModelSourceIndexes.add(index);
  else zhState.agentModelSourceIndexes.delete(index);
  zhRefreshEntry();
}

function zhAgentSetModelTask(task) {
  zhState.agentModelTask = task;
  zhState.agentModelSourceIndexes.clear();
  zhState.agentReview = null;
  zhState.agentError = '';
  zhRefreshEntry();
}

function zhLoadModelAudit() {
  if (zhState.modelAuditLoading || zhState.modelAudit) return;
  zhState.modelAuditLoading = true;
  zhState.modelAuditError = '';
  Promise.all([
    fetch('/api/health').then(async response => {
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.error || `健康检查失败（HTTP ${response.status}）`);
      return payload;
    }),
    fetch('/api/ai/manifests').then(async response => {
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.error || `调用记录读取失败（HTTP ${response.status}）`);
      return payload;
    })
  ]).then(([health, manifests]) => {
    zhState.modelHealth = health;
    zhState.modelAudit = manifests.manifests || [];
  }).catch(error => {
    zhState.modelAuditError = error.message;
  }).finally(() => {
    zhState.modelAuditLoading = false;
    zhRefreshEntry();
  });
}

function zhModelConnectionPanel() {
  const health = zhState.modelHealth;
  const testMaterialNames = new Set(['define_sdtm.xml','define_adam_from_sdtm.xml','sap_excerpt.txt','applicant_baseline.sas']);
  const manifests = (zhState.modelAudit || []).filter(item => !(item.selected_files || []).some(file => testMaterialNames.has(file.filename)));
  const recent = manifests.slice(0, 8);
  const successfulCall = manifests.find(item => item.success && Number(item.provider_status_code) === 200);
  const status = !health
    ? '正在检查后端模型服务'
    : health.llm_configured
      ? successfulCall
        ? `已接入并有成功调用记录 · ${health.llm_model || '模型名未提供'}`
        : `已配置，尚无成功调用记录 · ${health.llm_model || '模型名未提供'}`
      : '未配置模型密钥或模型名称';
  const recentRows = recent.map(item => {
    const taskLabel = {
      rule_extraction:'规则候选提取',
      sas_explanation:'SAS 程序解释',
      rule_comparison:'规则与程序对照'
    }[item.task_type] || item.task_type;
    const files = (item.selected_files || []).map(file => file.filename).join('、') || '材料名未记录';
    return `<tr><td>${zhEsc(taskLabel)}</td><td>${zhEsc(files)}</td><td>${item.success?zhStatus('ok',`HTTP ${item.provider_status_code||'成功'}`):zhStatus('warn','请求失败')}</td><td>${Number(item.candidate_count||0).toLocaleString()}</td><td>${Number(item.source_quote_match_count||0).toLocaleString()}</td><td><a href="/api/ai/manifest/${encodeURIComponent(item.invocation_id)}" target="_blank" rel="noopener">${zhEsc(item.invocation_id)}</a></td></tr>`;
  }).join('');
  return `<section class="zh-exp-card"><div class="zh-exp-card-head"><div><h2>后端模型服务与调用记录</h2><p>密钥由本机后端读取。此处的 HTTP 成功记录可证明模型服务实际返回过结果；“已配置”本身只说明参数齐全。</p></div>${zhStatus(health?.llm_configured?(successfulCall?'ok':'warn'):'warn',status)}</div>${zhState.modelAuditError?`<div class="zh-exp-error">${zhEsc(zhState.modelAuditError)}</div>`:''}${recent.length?`<div class="zh-exp-table-wrap"><table class="zh-exp-table"><thead><tr><th>任务</th><th>实际发送材料</th><th>服务状态</th><th>候选数</th><th>引文匹配数</th><th>调用编号</th></tr></thead><tbody>${recentRows}</tbody></table></div>`:`<div class="zh-exp-empty">${zhState.modelAuditLoading?'正在读取调用记录…':'还没有后端模型调用记录。启用模型、选择材料并运行任务后，真实调用会记录在此。'}</div>`}<div class="zh-exp-downloads"><a href="/experiment-results/真实材料AI调用记录_20261208.json" download>下载本轮真实材料 AI 调用记录</a></div>${zhState.modelAuditError?`<button class="btn small" onclick="zhState.modelAudit=null;zhLoadModelAudit()">重新读取</button>`:''}</section>`;
}

async function zhRunAgentReview() {
  if (!zhState.result) {
    zhState.agentError = '请先解析本轮资料，再运行 Agent。';
    zhRefreshEntry();
    return;
  }
  if (!zhState.attested) {
    zhState.agentError = '请先确认本轮材料不含受试者记录或临床结果数据。';
    zhRefreshEntry();
    return;
  }
  const useModel = zhState.agentUseModel;
  const selectedIndexes = [...zhState.agentModelSourceIndexes].sort((left, right) => left - right);
  if (useModel && !selectedIndexes.length) {
    const taskRequirements = {
      rule_candidates: '请选择至少一份 SAP / 规则材料。',
      sas_explanation: '请选择至少一份 SAS 源码。',
      rule_code_comparison: '请选择至少一份 SAP / 规则材料和至少一份 SAS 源码。'
    };
    zhState.agentError = `尚未发送模型请求。${taskRequirements[zhState.agentModelTask] || '请按当前模型任务选择获准发送的材料。'}`;
    zhRefreshEntry();
    return;
  }
  zhState.agentBusy = true;
  zhState.agentError = '';
  zhRefreshEntry();
  try {
    const payload = await zhPayload();
    payload.task = zhState.agentTask;
    payload.use_model = useModel;
    payload.model_source_indices = selectedIndexes;
    payload.model_task = zhState.agentModelTask;
    payload.model_use_confirmed = useModel;
    zhState.agentReview = await zhRequest('/api/agent-review', payload);
  } catch (error) {
    zhState.agentError = error.message;
  } finally {
    zhState.agentBusy = false;
    zhRefreshEntry();
  }
}

function zhAgentResultsPanel() {
  const result = zhState.agentReview;
  if (!result) return '';
  const rules = result.rules || [];
  const mappings = result.mapping_suggestions || [];
  const risks = result.sas_risks || [];
  const trace = result.tool_trace || [];
  const statusText = result.status === 'blocked' ? '有待补条件' : '待审阅员核对';
  const requestWasAttempted = Boolean(result.model_request_attempted || result.model_invocation_id);
  const modelStatusLabel = {
    not_requested:'未调用模型',
    succeeded:'模型已返回候选，仍待人工复核',
    selection_required:'材料未选全，未调用模型',
    invalid_selection:'材料选择不适用，未调用模型',
    failed:requestWasAttempted?'模型服务请求失败，未采纳模型结果':'未向模型服务发送材料'
  }[result.model_status] || '模型状态未知';
  const modelTaskLabel = {rule_candidates:'规则候选提取',sas_explanation:'SAS 程序解释',rule_code_comparison:'规则与程序对照'}[result.model_task] || '';
  return `<section class="zh-exp-card zh-agent-results"><div class="zh-exp-card-head"><div><h3>Agent 输出 · ${zhEsc(result.task_name || zhAgentTasks[result.task])}</h3><p>${zhEsc(result.mode || '')}</p></div>${zhStatus(result.status==='blocked'?'warn':'neutral',statusText)}</div>${result.method?`<div class="zh-method-card"><b>模块内检查方法 ${zhEsc(result.method.method_id)} · v${zhEsc(result.method.version)}</b><ul>${(result.method.checklist||[]).map(item=>`<li>${zhEsc(item)}</li>`).join('')}</ul><small>该清单用于辅助查漏，不能替代本研究 SAP 规则确认。</small></div>`:''}${result.analysis?.privacy?`<div class="zh-exp-notice">${zhEsc(result.analysis.privacy)}</div>`:''}${result.model_status&&result.model_status!=='not_requested'?`<div class="zh-exp-notice"><b>${zhEsc(modelTaskLabel)} · ${zhEsc(modelStatusLabel)}</b>${result.model_request_id?`<span> · 服务请求编号 ${zhEsc(result.model_request_id)}</span>`:''}${result.model_errors?.length?`<p>${result.model_errors.map(zhEsc).join('；')}</p>`:''}</div>`:''}${result.model_invocation_id?`<div class="zh-lineage-evidence"><b>模型调用记录</b><span>调用编号 ${zhEsc(result.model_invocation_id)}</span><a href="/api/ai/manifest/${encodeURIComponent(result.model_invocation_id)}" target="_blank" rel="noopener">查看服务端记录</a></div>`:''}${result.blockers?.length?`<div class="zh-exp-blockers"><b>待补条件</b><ul>${result.blockers.map(item=>`<li>${zhEsc(item)}</li>`).join('')}</ul></div>`:'<div class="zh-exp-notice">工具链未发现阻断项。规则、映射与统计口径仍需审阅员确认。</div>'}<div class="zh-agent-result-grid"><article><b>规则候选 ${rules.length}</b><span>逐条回看来源和原文，不自动写入已确认规则。</span></article><article><b>字段映射候选 ${mappings.length}</b><span>由变量名称和标签辅助匹配，需核对数据集与字段含义。</span></article><article><b>程序风险提示 ${risks.length}</b><span>静态扫描线索，不等同于已发现错误。</span></article></div>${result.model_explanations?.length?`<details open><summary>SAS 程序解释候选 ${result.model_explanations.length}</summary><div class="zh-exp-table-wrap"><table class="zh-exp-table"><thead><tr><th>文件</th><th>引文</th><th>说明</th><th>待核问题</th><th>状态</th></tr></thead><tbody>${result.model_explanations.map(item=>`<tr><td>${zhEsc(item.source)}</td><td>${zhEsc(item.quote)}</td><td>${zhEsc(item.interpretation)}</td><td>${zhEsc(item.question)}</td><td>${zhEsc(item.status)}</td></tr>`).join('')}</tbody></table></div></details>`:''}${result.model_comparisons?.length?`<details open><summary>规则与代码对照候选 ${result.model_comparisons.length}</summary><div class="zh-exp-table-wrap"><table class="zh-exp-table"><thead><tr><th>规则来源与引文</th><th>SAS 来源与引文</th><th>候选判断</th><th>待核问题</th><th>证据状态</th></tr></thead><tbody>${result.model_comparisons.map(item=>`<tr><td>${zhEsc(item.rule_source)}<br>${zhEsc(item.rule_quote)}</td><td>${zhEsc(item.sas_source)}<br>${zhEsc(item.sas_quote)}</td><td>${zhEsc(item.candidate_assessment)}</td><td>${zhEsc(item.question)}</td><td>${zhEsc(item.status)}</td></tr>`).join('')}</tbody></table></div></details>`:''}<details><summary>查看规则证据候选</summary>${rules.length?`<div class="zh-exp-table-wrap"><table class="zh-exp-table"><thead><tr><th>规则</th><th>来源</th><th>证据</th><th>状态</th></tr></thead><tbody>${rules.map(rule=>`<tr><td>${zhEsc(rule.name)}</td><td>${zhEsc(rule.source || '未定位')}</td><td>${zhEsc(rule.evidence)}</td><td>${zhEsc(rule.status || '待人工确认')}${rule.evidence_verified===false?' · 引文未匹配原文':''}</td></tr>`).join('')}</tbody></table></div>`:'<div class="zh-exp-empty">没有提取到规则候选，请检查 SAP / 规则材料。</div>'}</details><details><summary>查看字段映射候选</summary>${mappings.length?`<div class="zh-exp-table-wrap"><table class="zh-exp-table"><thead><tr><th>用途</th><th>候选变量</th><th>数据集</th><th>标签</th><th>状态</th></tr></thead><tbody>${mappings.map(item=>`<tr><td>${zhEsc(item.role)}</td><td>${zhEsc(item.candidate || '未找到')}</td><td>${zhEsc(item.dataset || '')}</td><td>${zhEsc(item.label || '')}</td><td>${zhEsc(item.status)}</td></tr>`).join('')}</tbody></table></div>`:'<div class="zh-exp-empty">没有字段映射建议。请检查 ADaM define.xml 和所选分析任务。</div>'}</details><details><summary>Agent 调用步骤 ${trace.length}</summary><div class="zh-exp-trace">${trace.map(item=>`<article><b>${zhEsc(item.tool)}</b><small>${zhEsc(item.status)} · ${zhEsc(item.summary)}</small></article>`).join('')}</div></details>${result.next_questions?.length?`<details><summary>交给审阅员确认的问题</summary><ul>${result.next_questions.map(item=>`<li>${zhEsc(item)}</li>`).join('')}</ul></details>`:''}<p class="zh-exp-hint">Agent 不批准规则、不生成或执行 SAS。模型候选与自动映射不会自动加入本页已确认规则或复核程序。</p></section>`;
}

function zhAgentReviewPanel() {
  if (!zhState.modelAudit && !zhState.modelAuditLoading && !zhState.modelAuditError) zhLoadModelAudit();
  const modelTasks = {
    rule_candidates: {label:'规则候选提取',roles:['screened_rules','report_methods']},
    sas_explanation: {label:'SAS 程序解释',roles:['applicant_sas','main_analysis_sas']},
    rule_code_comparison: {label:'规则与程序对照',roles:['screened_rules','report_methods','applicant_sas','main_analysis_sas']}
  };
  const selectedModelTask = modelTasks[zhState.agentModelTask] || modelTasks.rule_candidates;
  const allowedMaterials = zhState.files.map((item,index)=>({item,index})).filter(({item})=>selectedModelTask.roles.includes(item.role));
  const selectedMaterials = allowedMaterials.filter(({index})=>zhState.agentModelSourceIndexes.has(index));
  const selectedRoles = new Set(selectedMaterials.map(({item})=>item.role));
  const missingModelRoles = zhState.agentModelTask === 'rule_code_comparison'
    ? [
        !(['screened_rules','report_methods'].some(role=>selectedRoles.has(role))?'SAP / 规则材料':''),
        !(['applicant_sas','main_analysis_sas'].some(role=>selectedRoles.has(role))?'SAS 源码':'')
      ].filter(Boolean)
    : selectedMaterials.length ? [] : [zhState.agentModelTask === 'sas_explanation'?'SAS 源码':'SAP / 规则材料'];
  const modelSelectionSummary = missingModelRoles.length
    ? `尚未发送模型请求。还需选择${missingModelRoles.join('和')}。`
    : `已选 ${selectedMaterials.length} 份材料，满足当前模型任务的材料类型要求。`;
  const taskOptions = Object.entries(zhAgentTasks).map(([value,label])=>`<option value="${value}" ${zhState.agentTask===value?'selected':''}>${zhEsc(label)}</option>`).join('');
  const modelTaskOptions = Object.entries(modelTasks).map(([value,task])=>`<option value="${value}" ${zhState.agentModelTask===value?'selected':''}>${zhEsc(task.label)}</option>`).join('');
  const modelMaterialOptions = allowedMaterials.length
    ? allowedMaterials.map(({item,index})=>`<label class="zh-agent-file"><input type="checkbox" ${zhState.agentModelSourceIndexes.has(index)?'checked':''} onchange="zhAgentToggleModelSource(${index},this.checked)"><span>${zhEsc(item.file.name)}</span></label>`).join('')
    : `<div class="zh-exp-empty">${zhState.agentModelTask==='sas_explanation'?'请先上传并标记申请人 SAS 源码。':zhState.agentModelTask==='rule_code_comparison'?'请先上传并标记 SAP / 规则材料和申请人 SAS 源码。':'请先上传并标记 SAP / 经审评筛选的规则材料。'}</div>`;
  return `${zhModelConnectionPanel()}<section class="zh-exp-card zh-agent-panel"><div class="zh-exp-card-head"><div><h2>可选 Agent 辅助审阅</h2><p>在当前智航流程中复用已上传资料，整理规则证据、字段候选和程序风险。</p></div>${zhState.agentReview?zhStatus(zhState.agentReview.status==='blocked'?'warn':'neutral',zhState.agentReview.status==='blocked'?'有待补条件':'已运行，待复核'):zhStatus('neutral','尚未运行')}</div><div class="zh-exp-notice">Agent 的本地工具链按基线、TEAE、连续疗效、二分类疗效或 KM 任务运行。模型辅助可单独选择规则候选提取、SAS 程序解释或规则与程序对照。</div><div class="zh-agent-controls"><label>复核任务<select onchange="zhAgentSetTask(this.value)">${taskOptions}</select></label><label class="zh-agent-model"><input type="checkbox" ${zhState.agentUseModel?'checked':''} onchange="zhState.agentUseModel=this.checked;zhAgentReviewPanelRefresh()"><span>可选启用大模型辅助。勾选表示我已获准将下方所选材料发送至模型服务。</span></label></div>${zhState.agentUseModel?`<div class="zh-agent-model-task"><label>模型辅助任务<select onchange="zhAgentSetModelTask(this.value)">${modelTaskOptions}</select></label><div class="zh-agent-file-list"><b>选择允许发送的材料 · ${zhEsc(selectedModelTask.label)}</b>${modelMaterialOptions}</div><p class="zh-exp-hint">${zhEsc(modelSelectionSummary)}</p>${zhState.agentModelTask==='sas_explanation'?'<p class="zh-exp-hint">SAS 程序解释建议一次选择一份源码，便于准确引用并缩短等待；多份源码请分别运行。</p>':''}</div>`:''}<div class="zh-exp-actions"><button class="btn primary" onclick="zhRunAgentReview()" ${!zhState.result||!zhState.attested||zhState.agentBusy||zhState.busy?'disabled':''}>${zhState.agentBusy?'Agent 正在整理…':'运行 Agent 工具链'}</button><span class="zh-exp-hint">模型关闭时只运行本地工具；模型开启后只发送上方选中的规则或源码。服务响应超时默认 90 秒，超时不会自动重复发送。</span></div>${zhState.agentError?`<div class="zh-exp-error">${zhEsc(zhState.agentError)}</div>`:''}</section>${zhAgentResultsPanel()}`;
}

function zhAgentReviewPanelRefresh() {
  zhRefreshEntry();
}

function zhTraceDatasetChanged(value) {
  zhState.traceDataset = value;
  zhState.traceVariable = '';
  zhState.endpointTrace = null;
  zhState.endpointTraceError = '';
  zhRefreshEntry();
}

function zhTraceVariableChanged(value) {
  const hadPreviousResult = Boolean(zhState.endpointTrace || zhState.endpointTraceError);
  zhState.traceVariable = value;
  zhState.endpointTrace = null;
  zhState.endpointTraceError = '';

  if (hadPreviousResult) {
    zhRefreshEntry();
    return;
  }

  const hasTarget = Boolean(zhState.result && zhState.traceDataset && value.trim());
  const button = document.getElementById('zh-trace-run-button');
  if (button) button.disabled = !hasTarget || zhState.endpointTraceBusy;

  const status = document.getElementById('zh-trace-status');
  if (!status) return;
  const statusText = hasTarget
    ? '已选目标，待追溯'
    : zhState.traceDataset ? '已选数据集，待填变量' : '待选择目标';
  const statusKind = hasTarget ? 'ok' : zhState.traceDataset ? 'warn' : 'neutral';
  status.className = `zh-exp-status ${statusKind}`;
  status.textContent = statusText;
}

async function zhRunEndpointTrace() {
  if (!zhState.result || !zhState.traceDataset || !zhState.traceVariable.trim()) {
    zhState.endpointTraceError = '请选择 ADaM 数据集并填写目标变量。';
    zhRefreshEntry();
    return;
  }
  zhState.endpointTraceBusy = true;
  zhState.endpointTraceError = '';
  zhRefreshEntry();
  try {
    const payload = await zhPayload();
    payload.endpoint_specs = [{dataset: zhState.traceDataset, variable: zhState.traceVariable.trim()}];
    zhState.endpointTrace = await zhRequest('/api/sdtm/trace', payload);
  } catch (error) {
    zhState.endpointTraceError = error.message;
  } finally {
    zhState.endpointTraceBusy = false;
    zhRefreshEntry();
  }
}

function zhTracePanel() {
  const nodes = zhState.result.lineage.nodes || [];
  const datasets = [...new Set(nodes.filter(node=>node.kind==='ADaM').map(node=>node.dataset))].sort();
  const trace = zhState.endpointTrace?.traces?.[0]?.trace;
  const traceStatusLabels = {consistent:'一致候选',divergent:'差异线索',partial:'部分有依据',insufficient_evidence:'证据不足'};
  const traceStatus = traceStatusLabels[trace?.consistency?.overall_status] || '待核';
  const hasTarget = Boolean(zhState.traceDataset && zhState.traceVariable.trim());
  const statusText = trace ? '追溯候选' : hasTarget ? '已选目标，待追溯' : zhState.traceDataset ? '已选数据集，待填变量' : '待选择目标';
  const statusKind = trace ? 'warn' : hasTarget ? 'ok' : zhState.traceDataset ? 'warn' : 'neutral';
  return `<section class="zh-exp-card"><div class="zh-exp-card-head"><div><h2>主要指标变量追溯</h2><p>选择 ADaM 目标变量，查看 define.xml 明示来源和申请人程序中的可能衍生步骤。</p></div><span id="zh-trace-status" class="zh-exp-status ${statusKind}">${zhEsc(statusText)}</span></div><div class="zh-agent-controls"><label>ADaM 数据集<select onchange="zhTraceDatasetChanged(this.value)"><option value="">选择数据集</option>${datasets.map(dataset=>`<option value="${zhEsc(dataset)}" ${zhState.traceDataset===dataset?'selected':''}>${zhEsc(dataset)}</option>`).join('')}</select></label><label>目标变量<input value="${zhEsc(zhState.traceVariable)}" placeholder="例如 AVAL 或 AVALC" oninput="zhTraceVariableChanged(this.value)"></label></div><div class="zh-exp-actions"><button id="zh-trace-run-button" class="btn primary" onclick="zhRunEndpointTrace()" ${!zhState.result||!zhState.traceDataset||!zhState.traceVariable.trim()||zhState.endpointTraceBusy?'disabled':''}>${zhState.endpointTraceBusy?'正在追溯…':'追溯变量来源'}</button></div>${zhState.endpointTraceError?`<div class="zh-exp-error">${zhEsc(zhState.endpointTraceError)}</div>`:''}${trace?`<div class="zh-trace-summary"><b>${zhEsc(trace.target||'目标')}</b><span>define.xml/代码一致性候选：${zhEsc(traceStatus)}</span><span>追溯节点：${Number(trace.total_nodes||0)}</span><span>可能 SDTM 来源：${zhEsc((trace.sdtm_sources||[]).join('、')||'未定位')}</span></div><details><summary>查看追溯链和依据</summary><pre>${zhEsc(JSON.stringify(trace,null,2))}</pre></details><p class="zh-exp-hint">变量名匹配和程序步骤推断属于候选线索；宏未展开或材料缺项时，结果需人工核对。</p>`:''}</section>`;
}

function zhLineageGraph(graph = zhState.result.lineage) {
  const nodesById = new Map((graph.nodes||[]).map(node=>[node.id,node]));
  const datasets = [...new Set((graph.edges||[]).map(edge=>nodesById.get(edge.to)?.dataset).filter(Boolean))].sort();
  const selectedDataset = zhState.lineageDataset === null ? '' : zhState.lineageDataset;
  const query = zhState.lineageSearch.trim().toLowerCase();
  const filtered = (graph.edges||[]).filter(edge=>{
    const source=nodesById.get(edge.from), target=nodesById.get(edge.to);
    if (selectedDataset && target?.dataset!==selectedDataset) return false;
    if (zhState.lineageKind==='sdtm_adam' && !(source?.kind==='SDTM' && target?.kind==='ADaM')) return false;
    if (zhState.lineageKind==='adam_adam' && !(source?.kind==='ADaM' && target?.kind==='ADaM')) return false;
    const terms=[source?.label,source?.label_text,source?.material_version,target?.label,target?.label_text,target?.material_version,edge.evidence,edge.source_file];
    return !query || terms.some(value=>String(value||'').toLowerCase().includes(query));
  });
  const datasetIdentity=node=>`${node.kind}@${node.material_id||'unknown'}.${node.dataset}`;
  const datasetNodeById=new Map();
  const flowsByDatasetPair=new Map();
  filtered.forEach(edge=>{
    const source=nodesById.get(edge.from), target=nodesById.get(edge.to);
    if(!source?.dataset||!target?.dataset) return;
    const sourceId=datasetIdentity(source),targetId=datasetIdentity(target);
    datasetNodeById.set(sourceId,source);
    datasetNodeById.set(targetId,target);
    const key=`${sourceId}→${targetId}`;
    if(!flowsByDatasetPair.has(key)) flowsByDatasetPair.set(key,{key,sourceId,targetId,edges:[]});
    flowsByDatasetPair.get(key).edges.push(edge);
  });
  const flows=[...flowsByDatasetPair.values()].sort((left,right)=>
    left.sourceId.localeCompare(right.sourceId)||left.targetId.localeCompare(right.targetId)
  );
  const sourceTotals=new Map(), targetTotals=new Map();
  flows.forEach(flow=>{
    flow.value=flow.edges.length;
    sourceTotals.set(flow.sourceId,(sourceTotals.get(flow.sourceId)||0)+flow.value);
    targetTotals.set(flow.targetId,(targetTotals.get(flow.targetId)||0)+flow.value);
  });
  const sourceIds=[...sourceTotals.keys()].sort();
  const targetIds=[...targetTotals.keys()].sort();
  const identityCounts=new Map();
  (graph.nodes||[]).forEach(node=>{
    const group=`${node.kind}|${node.dataset}`;
    if(!identityCounts.has(group)) identityCounts.set(group,new Set());
    identityCounts.get(group).add(datasetIdentity(node));
  });
  const datasetLabel=id=>{
    const node=datasetNodeById.get(id);
    const identityGroup=`${node?.kind}|${node?.dataset}`;
    if((identityCounts.get(identityGroup)?.size||0)<2) return node?.dataset||id;
    const version=node?.material_version||node?.source_file?.split(/[\\/]/).pop()||node?.material_id?.slice(0,8)||'版本未标记';
    return `${node?.dataset||id} · ${version}`;
  };
  const relationUnit=6;
  const nodeGap=18;
  const sourceX=410,targetX=770,nodeWidth=12;
  const placeNodes=(ids,totals)=>{
    const positions=new Map();
    let y=34;
    ids.forEach(id=>{
      positions.set(id,y);
      y+=totals.get(id)*relationUnit+nodeGap;
    });
    return {positions,height:Math.max(0,y-34-nodeGap)};
  };
  const sourceLayout=placeNodes(sourceIds,sourceTotals);
  const targetLayout=placeNodes(targetIds,targetTotals);
  const sourceY=sourceLayout.positions,targetY=targetLayout.positions;
  const height=Math.max(150,Math.max(sourceLayout.height,targetLayout.height)+70);
  const sourceOffsets=new Map(sourceIds.map(id=>[id,0]));
  const targetOffsets=new Map(targetIds.map(id=>[id,0]));
  const paths=flows.map((flow,index)=>{
    flow.index=index;
    const bandHeight=flow.value*relationUnit;
    const sourceTop=sourceY.get(flow.sourceId)+sourceOffsets.get(flow.sourceId);
    const targetTop=targetY.get(flow.targetId)+targetOffsets.get(flow.targetId);
    sourceOffsets.set(flow.sourceId,sourceOffsets.get(flow.sourceId)+bandHeight);
    targetOffsets.set(flow.targetId,targetOffsets.get(flow.targetId)+bandHeight);
    const middle=(sourceX+nodeWidth+targetX)/2;
    const active=zhState.selectedLineageEdge===String(flow.index);
    const sourceName=datasetLabel(flow.sourceId),targetName=datasetLabel(flow.targetId);
    const sourceKind=datasetNodeById.get(flow.sourceId)?.kind==='SDTM'?'source-sdtm':'source-adam';
    return `<path d="M ${sourceX+nodeWidth} ${sourceTop} C ${middle} ${sourceTop}, ${middle} ${targetTop}, ${targetX} ${targetTop} L ${targetX} ${targetTop+bandHeight} C ${middle} ${targetTop+bandHeight}, ${middle} ${sourceTop+bandHeight}, ${sourceX+nodeWidth} ${sourceTop+bandHeight} Z" class="zh-lineage-edge ${sourceKind} ${active?'selected':''}" tabindex="0" role="button" aria-label="${zhEsc(sourceName)} 到 ${zhEsc(targetName)}，${flow.value} 条 define.xml 明示变量关系，点击查看明细" onclick="zhState.selectedLineageEdge='${flow.index}';zhState.selectedLineageUnresolved=null;zhState.selectedLineageNode=null;zhRefreshEntry()" onkeydown="if(event.key==='Enter'||event.key===' '){event.preventDefault();zhState.selectedLineageEdge='${flow.index}';zhState.selectedLineageUnresolved=null;zhState.selectedLineageNode=null;zhRefreshEntry()}"><title>${zhEsc(sourceName)} → ${zhEsc(targetName)} · ${flow.value} 条明确变量来源关系</title></path>`;
  }).join('');
  const drawNodes=(ids,x,positions,totals,side)=>ids.map(id=>{
    const y=positions.get(id), value=totals.get(id), nodeHeight=value*relationUnit;
    const isSelected=flows.some(flow=>zhState.selectedLineageEdge===String(flow.index)&&(side==='source'?flow.sourceId===id:flow.targetId===id));
    const labelX=side==='source'?x-9:x+nodeWidth+9;
    const anchor=side==='source'?'end':'start';
    const label=datasetLabel(id);
    return `<g class="zh-lineage-node ${isSelected?'selected':''}"><rect x="${x}" y="${y}" width="${nodeWidth}" height="${nodeHeight}" rx="2"></rect><text x="${labelX}" y="${y+nodeHeight/2+4}" text-anchor="${anchor}">${zhEsc(label)} · ${value}</text><title>${zhEsc(label)} · ${value} 条明确变量来源关系</title></g>`;
  }).join('');
  const selected=flows.find(flow=>String(flow.index)===zhState.selectedLineageEdge);
  const unresolved=(graph.unresolved||[]).map((item,index)=>({...item,index}));
  const selectedUnresolved=Number.isInteger(zhState.selectedLineageUnresolved)?unresolved.find(item=>item.index===zhState.selectedLineageUnresolved):null;
  const selectedRows=selected?selected.edges.map(edge=>({
    source:nodesById.get(edge.from),target:nodesById.get(edge.to),edge
  })):[];
  const details=selectedUnresolved
    ? `<div class="zh-lineage-evidence unresolved"><b>待核：${zhEsc(selectedUnresolved.target)}</b><span>${zhEsc(selectedUnresolved.status)}</span><small>材料 ${zhEsc(selectedUnresolved.source_file||'未记录')} · define.xml 原文说明：${zhEsc(selectedUnresolved.origin_text||'未提供')}</small></div>`
    : selected?`<div class="zh-lineage-evidence"><b>${zhEsc(datasetLabel(selected.sourceId))} → ${zhEsc(datasetLabel(selected.targetId))}</b><span>流量为 ${selected.value} 条 define.xml 明示的变量来源关系。每条明确变量关系计为 1 个关系单位，不代表受试者人数、记录数或临床结果。</span><div class="zh-exp-table-wrap"><table class="zh-exp-table"><thead><tr><th>来源变量</th><th>目标变量</th><th>define.xml 依据</th><th>材料</th></tr></thead><tbody>${selectedRows.map(({source,target,edge})=>`<tr><td>${zhEsc(source?.label||edge.from)}</td><td>${zhEsc(target?.label||edge.to)}</td><td>${zhEsc(edge.evidence||'define.xml 明示来源')}</td><td>${zhEsc(edge.source_file||'未记录')}</td></tr>`).join('')}</tbody></table></div></div>`
    :'<p class="zh-exp-hint">点击数据集之间的流带查看字段级关系和 define.xml 依据。流带宽度按明确变量来源关系条数计量。</p>';
  return `<div class="zh-lineage-controls"><label>ADaM 目标数据集<select onchange="zhState.lineageDataset=this.value;zhState.lineagePage=0;zhState.selectedLineageEdge=null;zhState.selectedLineageNode=null;zhState.selectedLineageUnresolved=null;zhRefreshEntry()"><option value="" ${selectedDataset===''?'selected':''}>全部数据集</option>${datasets.map(dataset=>`<option value="${zhEsc(dataset)}" ${selectedDataset===dataset?'selected':''}>${zhEsc(dataset)}</option>`).join('')}</select></label><label>关系类型<select onchange="zhState.lineageKind=this.value;zhState.lineagePage=0;zhState.selectedLineageEdge=null;zhState.selectedLineageNode=null;zhRefreshEntry()"><option value="all" ${zhState.lineageKind==='all'?'selected':''}>全部关系</option><option value="sdtm_adam" ${zhState.lineageKind==='sdtm_adam'?'selected':''}>SDTM → ADaM</option><option value="adam_adam" ${zhState.lineageKind==='adam_adam'?'selected':''}>ADaM 内部来源</option></select></label><label>搜索变量或依据<input value="${zhEsc(zhState.lineageSearch)}" placeholder="数据集、变量、标签、材料版本" oninput="zhSetLineageSearch(this.value)"></label><span>筛选后 ${filtered.length} 条明确变量关系，聚合成 ${flows.length} 条数据集流向</span></div><div class="zh-exp-hint"><b>桑基图计量单位</b> 每条 define.xml 明示的变量来源关系计为 1。流带宽度与来源数据集到目标数据集的明确字段关系条数成正比，不表示受试者人数、记录数或临床结果。</div><div class="zh-lineage-viewport"><svg class="zh-lineage-svg" viewBox="0 0 1200 ${height}" role="img" aria-label="define.xml 数据集来源桑基图，流带宽度表示明确变量来源关系条数"><text x="${sourceX}" y="16" class="zh-lineage-heading" text-anchor="end">来源数据集 · 关系总数</text><text x="${targetX+nodeWidth}" y="16" class="zh-lineage-heading">目标 ADaM 数据集 · 关系总数</text>${paths}${drawNodes(sourceIds,sourceX,sourceY,sourceTotals,'source')}${drawNodes(targetIds,targetX,targetY,targetTotals,'target')}</svg></div>${details}`;
}

function zhSetLineageSearch(value) {
  zhState.lineageSearch=value;
  zhState.lineagePage=0;
  zhState.selectedLineageEdge=null;
  zhState.selectedLineageNode=null;
  zhState.selectedLineageUnresolved=null;
  zhRefreshEntry();
  const input=document.querySelector('.zh-lineage-controls input');
  if(input){input.focus();input.setSelectionRange(value.length,value.length);}
}

function zhSetLineagePage(delta) {
  zhState.lineagePage=Math.max(0,zhState.lineagePage+delta);
  zhState.selectedLineageEdge=null;
  zhState.selectedLineageNode=null;
  zhRefreshEntry();
}

function zhSelectUnresolvedLineage(index) {
  zhState.selectedLineageUnresolved=index;
  zhState.selectedLineageEdge=null;
  zhState.selectedLineageNode=null;
  zhRefreshEntry();
}

function zhRulesPanel() {
  if (!zhState.result) return `${zhExperimentBanner('rules')}<section class="zh-exp-card"><div class="zh-exp-empty">先到“资料与证据”上传至少一种 define.xml 并解析。缺少 SAP 时仍可查看材料定义，但规则核验会待补。</div><button class="btn primary" onclick="zhGo('sources')">打开资料与证据</button></section>`;
  const rules = zhState.result.rules;
  const risks = zhState.result.applicant_program.risks;
  const dependencies = zhState.result.applicant_program.dependencies;
  const selectedCount = zhState.selectedRuleIds.size;
  const ruleColumns = [
    {key:'select',label:'选择',render:row=>`<label><input type="checkbox" aria-label="选择规则 ${zhEsc(row.id)}" ${zhState.selectedRuleIds.has(row.id)?'checked':''} onchange="zhToggleRuleSelection(${zhEsc(JSON.stringify(row.id))},this.checked)"> 选择</label>`},
    {key:'confirm',label:'人工确认',render:row=>`<label><input type="checkbox" aria-label="确认规则 ${zhEsc(row.id)}" ${zhState.confirmedRules.has(row.id)?'checked':''} onchange="zhSetRule(${zhEsc(JSON.stringify(row.id))},this.checked)"> 已核对</label>`},
    {key:'name',label:'规则主题'},
    {key:'source',label:'来源文件'},
    {key:'location',label:'位置'},
    {key:'text',label:'原文候选'},
    {key:'id',label:'规则编号'}
  ];
  zhRecordCsv('SAP规则候选.csv',['id','name','source','location','text','status'],rules);
  const traceCard = `<section class="zh-exp-card"><div class="zh-exp-card-head"><div><h2>本地流程工具轨迹</h2><p>查看资料解析、风险扫描和规则关联的固定步骤。工具完成不代表规则已经批准。</p></div><span class="zh-exp-status warn">${zhState.confirmedRules.size} 条已人工确认</span></div><div class="zh-exp-trace">${zhState.result.tool_trace.map(item => `<article><b>${item.order}. ${zhEsc(item.tool)}</b><small>${zhEsc(item.status)} · ${zhEsc(item.result)}</small></article>`).join('')}</div></section>`;
  const ruleCard = rules.length
    ? `<section class="zh-exp-card"><div class="zh-exp-card-head"><div><h2>SAP 规则候选与人工确认</h2><p>先读来源位置和原文，再决定是否适用于本研究。批量操作只作用于你选择的规则。</p></div><button class="btn small" onclick="zhDownloadCsv('SAP规则候选.csv')">下载规则 CSV</button></div><div class="zh-exp-actions"><button class="btn small" onclick="zhSelectCurrentRulePage()">全选当前页</button><button class="btn small" onclick="zhClearRuleSelection()" ${selectedCount ? '' : 'disabled'}>清空选择</button><button class="btn primary" onclick="zhConfirmSelectedRules()" ${selectedCount ? '' : 'disabled'}>将选中规则标记为已核对</button><span class="zh-exp-hint">已选 ${selectedCount} 条。全选只选择当前搜索结果的本页规则，不会自动确认。</span></div>${zhExperimentTable(ruleColumns,rules,'SAP规则候选.csv')}</section>`
    : `<section class="zh-exp-card"><div class="zh-exp-empty">本轮没有提取到规则候选。请补充经审评筛选的 SAP / 规则材料。</div></section>`;
  const riskCard = `<section class="zh-exp-card"><div class="zh-exp-card-head"><div><h2>程序风险与外部依赖概况</h2><p>以下是待核查线索，不直接代表程序错误。</p></div></div>${zhRulesSummary(risks,dependencies)}</section>`;

  return `${zhStageGuide('rules')}${zhAgentReviewPanel()}${traceCard}${ruleCard}${riskCard}`;
}

function zhRulesSummary(risks,dependencies) {
  const titles=Object.entries(risks.reduce((acc,row)=>(acc[row.title]=(acc[row.title]||0)+1,acc),{}));
  return `<div class="zh-exp-step-help">${titles.map(([title,count])=>`<article><b>${count} 条 · ${zhEsc(title)}</b><span>可在“程序解读与比对”的风险提示中按文件、行号查看。</span></article>`).join('')}<article><b>${dependencies.length} 项外部程序依赖</b><span>宏定义不在本次上传材料中时，其内部逻辑不能据名称推断。</span></article></div><div class="zh-exp-actions"><button class="btn" onclick="zhGo('compare')">查看程序解读、规则对照和代码位置 →</button></div>`;
}

function zhLoadHistoricalLineage() {
  if (zhState.historicalLineageLoading || zhState.historicalLineage) return;
  zhState.historicalLineageLoading = true;
  zhState.historicalLineageError = '';
  fetch('/api/experiment/lineage')
    .then(async response => {
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.error || `读取失败（HTTP ${response.status}）`);
      return payload;
    })
    .then(payload => {
      zhState.historicalLineage = payload;
    })
    .catch(error => {
      zhState.historicalLineageError = error.message;
    })
    .finally(() => {
      zhState.historicalLineageLoading = false;
      zhRefreshEntry();
    });
}

function zhCompletedLineagePanel() {
  const snapshot = zhState.historicalLineage;
  const graph = snapshot.lineage;
  const edges = graph.edges || [];
  const unresolved = graph.unresolved || [];
  const nodes = new Map((graph.nodes || []).map(node => [node.id, node]));
  const rows = [
    ...edges.map(row => ({
      ...row,
      from: nodes.get(row.from)?.label || row.from,
      to: nodes.get(row.to)?.label || row.to,
      kind: '明确关系'
    })),
    ...unresolved.map((row, index) => ({
      from: '',
      to: nodes.get(row.target)?.label || row.target,
      evidence: row.origin_text || '',
      source_file: row.source_file,
      status: row.status,
      kind: '待核',
      unresolved_index: index
    }))
  ];
  const summary = snapshot.summary || {};
  zhRecordCsv('20261127实验来源关系与待核项.csv', ['kind','from','to','evidence','source_file','status'], rows);
  const viewToggle = zhState.result
    ? `<button class="btn small" onclick="zhState.lineageShowHistorical=false;zhState.lineagePage=0;zhRefreshEntry()">返回本轮上传结果</button>`
    : '';
  const unresolvedBreakdown = [
    ['Derived', summary.unresolved_derived],
    ['Assigned', summary.unresolved_assigned],
    ['SUPP 自定义字段', summary.unresolved_predecessor],
    ['无来源说明', summary.unresolved_no_origin]
  ].filter(([,count]) => Number(count) > 0);
  const currentUploadNotice=zhState.files.length
    ? `<div class="zh-exp-notice">当前已选择 ${zhState.files.length} 份本轮材料，但尚未解析。此处仍是 20261127 归档快照，不代表本轮材料已完成解析。</div>`
    : '';
  return `${zhWorkflowBanner('lineage')}<section class="zh-exp-card"><div class="zh-exp-card-head"><div><h2>已完成实验结果 · 20261127</h2><p>来源为 20261127 实验目录内的两份 define.xml 静态解析结果，与本轮上传状态分开展示。</p></div><div class="actions">${viewToggle}${zhStatus('neutral','历史实验快照')}</div></div>${currentUploadNotice}<div class="zh-exp-notice">这组结果扫描了 ${Number(summary.documents||0).toLocaleString()} 份材料。926 条关系表示 define.xml 明示的变量来源，407 个待核项表示当前材料不能直接确定来源，不等于发现 407 个错误。</div><div class="zh-exp-metrics"><article><span>明确来源关系</span><b>${Number(summary.lineage_edges||edges.length).toLocaleString()}</b><small>其中 SDTM → ADaM ${Number(summary.sdtm_edges||0).toLocaleString()} 条，ADaM 内部来源 ${Number(summary.adam_edges||0).toLocaleString()} 条。</small></article><article><span>待核目标变量</span><b>${Number(summary.lineage_unresolved||unresolved.length).toLocaleString()}</b><small>${unresolvedBreakdown.map(([label,count])=>`${label} ${Number(count).toLocaleString()}`).join(' · ')}</small></article></div><div class="zh-exp-notice">流带宽度按 define.xml 明示的变量来源关系数计量。可按 ADaM 数据集、关系类型或变量筛选；不表示人数或临床记录量。</div>${zhLineageGraph(graph)}<h3 style="margin:18px 0 8px">来源关系清单与待核项</h3>${zhExperimentTable([{key:'kind',label:'状态',render:row=>zhStatus(row.kind==='明确关系'?'ok':'warn',row.kind)},{key:'from',label:'来源变量'},{key:'to',label:'目标变量',render:row=>row.kind==='待核'?`<button class="zh-exp-link-button" onclick="zhSelectUnresolvedLineage(${row.unresolved_index})">${zhEsc(row.to)}</button>`:zhEsc(row.to)},{key:'evidence',label:'define.xml 说明'},{key:'source_file',label:'材料'},{key:'status',label:'处理状态'}],rows,'20261127实验来源关系与待核项.csv')}</section>`;
}

function zhLineagePanel() {
  if (zhState.lineageShowHistorical) {
    if (!zhState.historicalLineage && !zhState.historicalLineageLoading && !zhState.historicalLineageError) {
      zhLoadHistoricalLineage();
    }
    if (zhState.historicalLineage) return zhCompletedLineagePanel();
    if (zhState.historicalLineageLoading) return `${zhWorkflowBanner('lineage')}<section class="zh-exp-card"><div class="zh-exp-empty">正在读取已完成实验的来源关系和待核项目…</div></section>`;
    return `${zhWorkflowBanner('lineage')}<section class="zh-exp-card"><div class="zh-exp-empty">${zhState.historicalLineageError?'读取已完成实验结果失败：'+zhEsc(zhState.historicalLineageError):'目前没有本轮上传结果。'}</div>${zhState.historicalLineageError?`<button class="btn" onclick="zhState.historicalLineageError='';zhLoadHistoricalLineage()">重新读取</button>`:''}<button class="btn primary" onclick="zhGo('sources')">上传并解析新材料</button></section>`;
  }
  if (!zhState.result) {
    return `${zhWorkflowBanner('lineage')}<section class="zh-exp-card"><div class="zh-exp-card-head"><div><h2>尚无本轮来源关系</h2><p>上传 define.xml 并完成解析后，这里才会生成来源图和待核表。</p></div></div><div class="zh-exp-empty">当前工作区没有已解析材料，因此不显示任何研究数据或演示数据。请先登记并解析本轮实际材料。</div><div class="zh-exp-actions"><button class="btn primary" onclick="zhGo('sources')">上传并解析实际材料</button><button class="btn" onclick="zhState.lineageShowHistorical=true;zhState.lineagePage=0;zhRefreshEntry()">查看已完成的真实实验归档 · 20261127</button></div></section>`;
  }
  const edges=zhState.result.lineage.edges;
  const unresolved=zhState.result.lineage.unresolved;
  const rows=[...edges.map(row=>({...row,kind:'明确关系'})),...unresolved.map((row,index)=>({from:'',to:row.target,evidence:row.origin_text||'',source_file:row.source_file,status:row.status,kind:'待核',unresolved_index:index}))];
  zhRecordCsv('本轮来源关系候选.csv',['kind','from','to','evidence','source_file','status'],rows);
  return `${zhStageGuide('lineage')}<section class="zh-exp-card"><div class="zh-exp-card-head"><div><h2>本轮 define.xml 来源关系</h2><p>${edges.length.toLocaleString()} 条明确关系；${unresolved.length.toLocaleString()} 项待核。流带宽度表示明确变量来源关系条数，不表示样本量或临床结果。</p></div><div class="actions"><button class="btn small" onclick="zhState.lineageShowHistorical=true;zhState.lineagePage=0;zhRefreshEntry()">查看已完成实验结果 · 20261127</button>${zhStatus(unresolved.length?'warn':'ok',unresolved.length?`${unresolved.length} 项待核`:'来源已定位')}</div></div><div class="zh-exp-notice">筛选数据集和关系类型，或搜索变量后点击流带查看证据。待核关系不会被猜测连线，点击待核项可单独查看原文与原因。</div>${zhTracePanel()}${zhLineageGraph()}<h3 style="margin:18px 0 8px">来源关系清单与待核项</h3>${zhExperimentTable([{key:'kind',label:'状态',render:row=>zhStatus(row.kind==='明确关系'?'ok':'warn',row.kind)},{key:'from',label:'来源变量'},{key:'to',label:'目标变量',render:row=>row.kind==='待核'?`<button class="zh-exp-link-button" onclick="zhSelectUnresolvedLineage(${row.unresolved_index})">${zhEsc(row.to)}</button>`:zhEsc(row.to)},{key:'evidence',label:'define.xml 说明'},{key:'source_file',label:'材料'},{key:'status',label:'处理状态'}],rows,'本轮来源关系候选.csv')}</section><section class="zh-exp-card"><div class="zh-exp-card-head"><div><h2>下一步</h2><p>先确认相关 SAP 规则，再在代码工作台加入有依据的代表性映射。</p></div><button class="btn primary" onclick="zhGo('rules')">去规则审阅 →</button></div></section>`;
}

function zhComparePanel() {
  if (!zhState.result) return `${zhWorkflowBanner('compare')}<section class="zh-exp-card"><div class="zh-exp-empty">先上传 define.xml 并解析。上传 SAS 后才能查看代码步骤和风险线索，上传 SAP 后才能形成规则与程序位置的候选关联。</div><button class="btn primary" onclick="zhGo('sources')">去补充材料 →</button></section>`;
  const program=zhState.result.applicant_program;
  const comparisons=zhState.result.enhanced_rule_comparisons||[];
  const risks=zhState.result.enhanced_risks||program.risks;
  const rows=zhState.resultTabs.compare==='risks'?risks:zhState.resultTabs.compare==='dependencies'?program.dependencies:zhState.resultTabs.compare==='rules'?comparisons:program.steps;
  const columns=zhState.resultTabs.compare==='risks'?[{key:'title',label:'提示'},{key:'risk_type',label:'风险类别'},{key:'severity',label:'优先级'},{key:'file',label:'程序'},{key:'line',label:'行号'},{key:'variable',label:'变量'},{key:'code_context',label:'代码片段'},{key:'detail',label:'复核建议'}]
    :zhState.resultTabs.compare==='dependencies'?[{key:'file',label:'程序'},{key:'line',label:'行号'},{key:'reference',label:'宏 / 外部依赖'},{key:'status',label:'状态'}]
    :zhState.resultTabs.compare==='rules'?[{key:'review_label',label:'静态比对候选'},{key:'rule_id',label:'规则编号'},{key:'rule_source',label:'依据文件'},{key:'rule_text',label:'规则原文候选'},{key:'code_locations',label:'可能相关代码',render:row=>zhEsc((row.code_locations||[]).join('；')||'未定位')},{key:'assessment',label:'判断依据',render:row=>zhEsc(row.assessment?.consistency||row.assessment?.evidence_basis||row.method_note||'需人工核查')}] 
    :[{key:'file',label:'程序'},{key:'kind',label:'步骤'},{key:'line_start',label:'行号',render:row=>`L${row.line_start}–L${row.line_end}`},{key:'reads',label:'读取变量',render:row=>zhEsc((row.reads||[]).join(', '))},{key:'writes',label:'生成变量',render:row=>zhEsc((row.writes||[]).join(', '))},{key:'source',label:'源码',render:row=>`<details><summary>查看源码</summary><pre>${zhEsc(row.source)}</pre></details>`}];
  const filename=zhState.resultTabs.compare==='risks'?'九类风险候选.csv':zhState.resultTabs.compare==='dependencies'?'宏与外部依赖.csv':zhState.resultTabs.compare==='rules'?'SAP三分类比对候选.csv':'申请人程序步骤.csv';
  const comparisonSummary=zhState.result.comparison_summary;
  return `${zhStageGuide('compare')}<section class="zh-exp-card"><div class="zh-exp-card-head"><div><h2>申请人 SAS 程序解读与规则核验线索</h2><p>工具按静态特征建立关联候选。比对与风险输出均需审阅员回看原文和代码上下文后确认。</p></div>${zhStatus('warn','候选提示，不是审评结论')}</div>${zhState.result.enhanced_risk_summary?`<div class="zh-exp-notice">增强扫描对已上传申请人源码命中 ${zhState.result.enhanced_risk_summary.total} 条风险线索。误报和漏报均需通过完整代码及运行信息核实。</div>`:''}${comparisonSummary?`<div class="zh-agent-result-grid"><article><b>一致候选 ${comparisonSummary.consistent}</b><span>存在同类别静态特征，不代表统计口径已确认一致。</span></article><article><b>差异线索 ${comparisonSummary.divergent}</b><span>扫描器未找到相应实现或发现类别不一致，需查完整程序和宏。</span></article><article><b>证据不足 ${comparisonSummary.insufficient}</b><span>材料或代码线索不足，暂不能判断。</span></article></div>`:''}<div class="zh-exp-tabs">${[['program','程序步骤'],['rules','SAP三分类候选'],['risks','九类风险线索'],['dependencies','外部依赖']].map(([id,label])=>`<button class="${zhState.resultTabs.compare===id?'active':''}" onclick="zhState.resultTabs.compare='${id}';zhState.query='';zhState.page=0;zhGo('compare')">${label}</button>`).join('')}</div>${rows.length?zhExperimentTable(columns,rows,filename):`<div class="zh-exp-empty">当前分类没有记录。${zhState.resultTabs.compare==='rules'?'确认已上传 SAP 规则材料，并在原文中核实目标章节。':''}</div>`}</section>`;
}

function zhExperimentTable(columns, rows, filename, downloadColumns) {
  return zhTable(columns, rows, filename, downloadColumns);
}

function zhSetRule(ruleId, confirmed) {
  if (confirmed) {
    zhState.confirmedRules.add(ruleId);
  } else {
    zhState.confirmedRules.delete(ruleId);
    zhState.selectedRuleIds.delete(ruleId);
    zhState.analysisRuleIds.delete(ruleId);
    zhState.mappings.forEach(mapping => {
      if (mapping.rule_ids.includes(ruleId)) {
        mapping.rule_ids = mapping.rule_ids.filter(id => id !== ruleId);
        mapping.confirmed = false;
      }
    });
  }
  zhState.primary = null;
  zhState.sensitivity = null;
  zhInvalidateSyntheticResult();
  zhPersistCurrentSnapshot();
  zhRefreshEntry();
}

function zhToggleRuleSelection(ruleId, selected) {
  if (selected) zhState.selectedRuleIds.add(ruleId);
  else zhState.selectedRuleIds.delete(ruleId);
  zhRefreshEntry();
}

function zhSelectCurrentRulePage() {
  const rows = zhState.result?.rules || [];
  const {shown} = zhGetTablePage(rows);
  shown.forEach(rule => zhState.selectedRuleIds.add(rule.id));
  zhRefreshEntry();
}

function zhClearRuleSelection() {
  zhState.selectedRuleIds.clear();
  zhRefreshEntry();
}

function zhConfirmSelectedRules() {
  const currentRuleIds = new Set((zhState.result?.rules || []).map(rule => rule.id));
  const selectedIds = [...zhState.selectedRuleIds].filter(id => currentRuleIds.has(id));
  if (!selectedIds.length) {
    toast('请先选择要批量确认的规则');
    return;
  }

  const newIds = selectedIds.filter(id => !zhState.confirmedRules.has(id));
  if (!newIds.length) {
    toast('所选规则已经全部确认');
    return;
  }

  const accepted = window.confirm(`将把选中的 ${newIds.length} 条规则标记为“已核对”。请确认你已经逐条查看其原文出处，并确认适用于本研究。`);
  if (!accepted) return;

  newIds.forEach(id => zhState.confirmedRules.add(id));
  zhState.selectedRuleIds.clear();
  zhState.primary = null;
  zhState.sensitivity = null;
  zhInvalidateSyntheticResult();
  zhPersistCurrentSnapshot();
  zhRefreshEntry();
  toast(`已批量确认 ${newIds.length} 条规则`);
}

function zhAddMapping(edgeIndex) {
  const edge = zhState.result?.lineage.edges[edgeIndex];
  if (!edge) return;
  const sourceParts = edge.from.split('.');
  const targetParts = edge.to.split('.');
  const mapping = {
    source_dataset: sourceParts[sourceParts.length - 2],
    source_variable: sourceParts[sourceParts.length - 1],
    target_dataset: targetParts[targetParts.length - 2],
    target_variable: targetParts[targetParts.length - 1],
    expression: sourceParts[sourceParts.length - 1],
    rule_ids: [],
    confirmed: false
  };
  const duplicate = zhState.mappings.some(row => row.source_dataset === mapping.source_dataset && row.source_variable === mapping.source_variable && row.target_dataset === mapping.target_dataset && row.target_variable === mapping.target_variable);
  if (duplicate) {
    toast('这条变量关系已经加入代码工作台');
    return;
  }
  zhState.mappings.push(mapping);
  zhState.primary = null;
  zhState.sensitivity = null;
  zhInvalidateSyntheticResult();
  zhPersistCurrentSnapshot();
  zhGo('code');
}

function zhUpdateMapping(index, field, value) {
  const mapping = zhState.mappings[index];
  if (!mapping) return;
  if (field === 'rule_id') mapping.rule_ids = value ? [value] : [];
  else mapping[field] = value;
  mapping.confirmed = false;
  zhState.primary = null;
  zhState.sensitivity = null;
  zhInvalidateSyntheticResult();
  zhPersistCurrentSnapshot();
  zhRefreshEntry();
}

function zhGetExplicitMappingEdge(mapping) {
  const nodes = new Map((zhState.result?.lineage.nodes || []).map(node => [node.id, node]));
  return (zhState.result?.lineage.edges || []).find(edge => {
    const source = nodes.get(edge.from);
    const target = nodes.get(edge.to);
    return source?.kind === 'SDTM'
      && target?.kind === 'ADaM'
      && String(source.dataset || '').toUpperCase() === String(mapping.source_dataset || '').toUpperCase()
      && String(source.variable || '').toUpperCase() === String(mapping.source_variable || '').toUpperCase()
      && String(target.dataset || '').toUpperCase() === String(mapping.target_dataset || '').toUpperCase()
      && String(target.variable || '').toUpperCase() === String(mapping.target_variable || '').toUpperCase();
  }) || null;
}

function zhCanConfirmDirectOriginMapping(mapping) {
  const expression = String(mapping.expression || '').trim();
  return expression.toUpperCase() === String(mapping.source_variable || '').toUpperCase()
    && Boolean(zhGetExplicitMappingEdge(mapping));
}

function zhConfirmMapping(index, checked) {
  const mapping = zhState.mappings[index];
  if (!mapping) return;
  const selectedRule = mapping.rule_ids[0];
  const hasConfirmedRule = selectedRule && zhState.confirmedRules.has(selectedRule);
  const hasDirectOriginEvidence = zhCanConfirmDirectOriginMapping(mapping);
  if (checked && !hasConfirmedRule && !hasDirectOriginEvidence) {
    mapping.confirmed = false;
    toast('请关联已确认规则；若是直接照搬变量，需有 define.xml 明示来源且表达式与来源变量一致');
    zhRefreshEntry();
    return;
  }
  mapping.confirmed = checked;
  zhState.primary = null;
  zhState.sensitivity = null;
  zhInvalidateSyntheticResult();
  zhPersistCurrentSnapshot();
  zhRefreshEntry();
}

function zhRemoveMapping(index) {
  zhState.mappings.splice(index, 1);
  zhState.primary = null;
  zhState.sensitivity = null;
  zhInvalidateSyntheticResult();
  zhPersistCurrentSnapshot();
  zhRefreshEntry();
}

const zhAnalysisTaskLabels = {
  baseline: '基线人口学描述',
  teae: 'TEAE 发生率',
  continuous: '连续型疗效',
  binary: '二分类疗效',
  km: '单终点 KM'
};
const zhAnalysisFieldLabels = {
  population_flag: '分析集标志',
  treatment: '治疗组',
  subject: '受试者编号',
  age: '年龄',
  sex: '性别',
  treatment_emergent: 'TEAE 标志',
  soc: 'SOC',
  pt: 'PT',
  change: '变化值',
  baseline: '基线值',
  response: '应答变量',
  time: '分析时间',
  event: '事件标志'
};
const zhAnalysisTaskFields = {
  baseline: ['population_flag','treatment','subject','age','sex'],
  teae: ['population_flag','treatment','subject','treatment_emergent','soc','pt'],
  continuous: ['population_flag','treatment','subject','change','baseline'],
  binary: ['population_flag','treatment','subject','response'],
  km: ['population_flag','treatment','subject','time','event']
};
const zhAnalysisRequiredRuleTopics = {
  baseline: ['分析集','人口学变量定义'],
  teae: ['分析集','安全性与不良事件'],
  continuous: ['分析集','基线与访视','主要疗效与应答','缺失日期与缺失值'],
  binary: ['分析集','主要疗效与应答','缺失日期与缺失值'],
  km: ['分析集','生存终点与删失','缺失日期与缺失值']
};

function zhSetAnalysisTask(task) {
  zhState.analysisTask=task;
  zhState.error='';
  zhState.analysisMapping={population_value:'Y',treatment_emergent_value:'Y'};
  zhState.analysisDataset='';
  zhState.analysisRuleIds=new Set();
  zhState.analysisRuleQuery='';
  zhState.analysisRuleOpenTopics.clear();
  zhState.analysisScopeConfirmed=false;
  zhState.primary=null;
  zhState.sensitivity=null;
  zhInvalidateSyntheticResult();
  zhRefreshEntry();
}

function zhSetAnalysisProgramMode(mode) {
  if (!['existing_adam','mapped_derivation'].includes(mode)) return;
  zhState.analysisProgramMode=mode;
  zhState.error='';
  zhState.primary=null;
  zhState.sensitivity=null;
  zhInvalidateSyntheticResult();
  zhRefreshEntry();
}

function zhSetAnalysisDataset(field,value) {
  zhState.analysisMapping[field]=value;
  zhState.error='';
  zhState.primary=null;
  zhState.sensitivity=null;
  zhInvalidateSyntheticResult();
  zhRefreshEntry();
}

function zhSetAnalysisField(field,value) {
  zhState.analysisMapping[field]=value;
  zhState.error='';
  zhState.primary=null;
  zhState.sensitivity=null;
  zhInvalidateSyntheticResult();
  zhRefreshEntry();
}

function zhIsSuggestedAnalysisVariable(field, item) {
  const variable = String(item.variable || '').toUpperCase();
  const label = String(item.label || '').toLowerCase();
  switch (field) {
    case 'population_flag': {
      if (/reason|exclusion|disqual|剔除|排除|原因|未入组/.test(label)) return false;
      return /^(?:FAS|SAF|SAFS|SCR|ITT|PP|PPROT|EFF|RESEV|IRCEV|ANL\d*)FL$/.test(variable)
        || /analysis set|analysis population|safety set|full analysis|population flag|人群标志|人群标帜|分析集|安全集/.test(label);
    }
    case 'treatment':
      return /^(?:TRT(?:\d+[PAN]?|AN|A|P)?|ARM(?:CD)?|ACTARM|TREATMENT|TREATMENTGROUP)$/.test(variable)
        || /planned treatment|actual treatment|treatment arm|treatment group|randomi[sz]ed group|计划治疗|实际治疗|治疗组|治疗方案|随机治疗|组别/.test(label);
    case 'subject':
      return /^(?:USUBJID|SUBJID|SUBJECTID|SUBJECT|SUBJECTNO|SUBJNO|SUBJNUM)$/.test(variable)
        || /unique subject|subject identifier|subject number|受试者编号|受试者标识/.test(label);
    case 'age':
      return variable === 'AGE' || (/\bage\b|年龄/.test(label) && !/group|category|组|分类|类别|等级|分层/.test(label));
    case 'sex':
      return /^(?:SEX|SEXCD|GENDER)$/.test(variable) || /\bsex\b|\bgender\b|性别/.test(label);
    case 'treatment_emergent':
      return /^(?:TEAE|TRTEM).*?(?:FL|FLAG)$/.test(variable)
        || /treatment.emergent|teae|治疗期不良事件/.test(label);
    case 'soc':
      return /^(?:SOC|AESOC)$/.test(variable) || /system organ class|系统器官分类/.test(label);
    case 'pt':
      return /^(?:PT|AEPT)$/.test(variable) || /preferred term|首选术语/.test(label);
    case 'change':
      return /^(?:CHG|PCHG)$/.test(variable) || /change from baseline|变化值|较基线变化/.test(label);
    case 'baseline':
      return /^(?:BASE|BASELINE)$/.test(variable) || /baseline|基线值/.test(label);
    case 'response':
      return /^(?:AVALC|RESP|RESPONSE|RSPFL)$/.test(variable) || /response|responder|应答|缓解/.test(label);
    case 'time':
      return /^(?:AVAL|AVALD|ADT|ADTM|TIME)$/.test(variable) || /time to event|analysis time|duration|生存时间|分析时间/.test(label);
    case 'event':
      return /^(?:CNSR|EVENT|EVNTFL|DTHFL)$/.test(variable) || /event indicator|censor|事件标志|删失/.test(label);
    default:
      return false;
  }
}

function zhToggleAnalysisRule(ruleId,checked) {
  if (checked) zhState.analysisRuleIds.add(ruleId);
  else zhState.analysisRuleIds.delete(ruleId);
  zhState.error='';
  zhState.primary=null;
  zhState.sensitivity=null;
  zhInvalidateSyntheticResult();
  zhRefreshEntry();
}

function zhAnalysisMissingRuleTopics() {
  const selectedTopics = new Set((zhState.result?.rules || [])
    .filter(rule => zhState.analysisRuleIds.has(rule.id) && zhState.confirmedRules.has(rule.id))
    .map(rule => rule.name));
  return (zhAnalysisRequiredRuleTopics[zhState.analysisTask] || [])
    .filter(topic => !selectedTopics.has(topic));
}

function zhFilterAnalysisRules(query) {
  const normalized = String(query || '').trim().toLocaleLowerCase();
  let visible = 0;
  document.querySelectorAll('[data-analysis-rule-group]').forEach(group => {
    let groupVisible = 0;
    group.querySelectorAll('[data-analysis-rule-item]').forEach(item => {
      const matches = !normalized || (item.dataset.search || '').includes(normalized);
      item.hidden = !matches;
      if (matches) {
        visible += 1;
        groupVisible += 1;
      }
    });
    const noMatches = group.querySelector('[data-analysis-rule-filter-empty]');
    if (noMatches) noMatches.hidden = !normalized || groupVisible > 0;
    if (normalized && groupVisible) group.open = true;
  });
  const count = document.getElementById('zh-analysis-rule-search-count');
  if (count) count.textContent = normalized ? `显示 ${visible} 条候选` : `共 ${visible} 条已确认候选`;
  const empty = document.getElementById('zh-analysis-rule-no-match');
  if (empty) empty.hidden = !normalized || visible > 0;
}

function zhSetAnalysisRuleGroup(topic, isOpen) {
  if (isOpen) zhState.analysisRuleOpenTopics.add(topic);
  else zhState.analysisRuleOpenTopics.delete(topic);
}

function zhAnalysisFieldRequirements(task, mapping) {
  if (task==='teae') {
    return [
      {dataset:mapping.safety_dataset,fields:['population_flag','treatment','subject']},
      {dataset:mapping.event_dataset,fields:['treatment_emergent','soc','pt']}
    ];
  }
  const fields={
    baseline:['population_flag','treatment','subject','age','sex'],
    continuous:['population_flag','treatment','subject','change','baseline'],
    binary:['population_flag','treatment','subject','response'],
    km:['population_flag','treatment','subject','time','event']
  }[task]||[];
  return [{dataset:mapping.dataset,fields}];
}

function zhAnalysisFieldsExist(targetVariables) {
  const requirements=zhAnalysisFieldRequirements(zhState.analysisTask,zhState.analysisMapping);
  return requirements.every(group=>group.dataset && group.fields.every(field=>
    targetVariables.some(item=>item.dataset.toUpperCase()===String(group.dataset).toUpperCase()
      && item.variable.toUpperCase()===String(zhState.analysisMapping[field]||'').toUpperCase())
  ));
}

function zhAnalysisFieldsMapped() {
  const produced=new Set(zhState.mappings.filter(row=>row.confirmed)
    .map(row=>`${row.target_dataset.toUpperCase()}.${row.target_variable.toUpperCase()}`));
  const requirements=zhAnalysisFieldRequirements(zhState.analysisTask,zhState.analysisMapping);
  return requirements.every(group=>group.dataset && group.fields.every(field=>
    produced.has(`${String(group.dataset).toUpperCase()}.${String(zhState.analysisMapping[field]||'').toUpperCase()}`)
  ));
}

function zhAnalysisConfigPanel(targetVariables) {
  const datasets=[...new Set(targetVariables.map(item=>item.dataset))].sort();
  const selectedDataset=zhState.analysisMapping.dataset||zhState.analysisDataset||datasets.find(name=>name.toUpperCase()==='ADSL')||datasets[0]||'';
  const safetyDataset=zhState.analysisMapping.safety_dataset||datasets.find(name=>name.toUpperCase()==='ADSL')||datasets[0]||'';
  const eventDataset=zhState.analysisMapping.event_dataset||datasets.find(name=>name.toUpperCase()==='ADAE')||datasets.find(name=>name!==safetyDataset)||'';
  const task=zhState.analysisTask;
  const targetFor=(dataset)=>targetVariables.filter(item=>item.dataset===dataset);
  const fieldSelect=(field,dataset)=>{
    const variables=[...new Map(targetFor(dataset).map(item=>[item.variable,item])).values()].sort((left,right)=>left.variable.localeCompare(right.variable));
    const suggested=variables.filter(item=>zhIsSuggestedAnalysisVariable(field,item));
    const suggestedNames=new Set(suggested.map(item=>item.variable));
    const remaining=variables.filter(item=>!suggestedNames.has(item.variable));
    const selected=zhState.analysisMapping[field]||'';
    const option=item=>`<option value="${zhEsc(item.variable)}" ${selected===item.variable?'selected':''}>${zhEsc(item.variable)}${item.label?` · ${zhEsc(item.label)}`:''}</option>`;
    const groups=`${suggested.length?`<optgroup label="建议候选 · 按名称/标签匹配">${suggested.map(option).join('')}</optgroup>`:''}${remaining.length?`<optgroup label="其他 ADaM 变量">${remaining.map(option).join('')}</optgroup>`:''}`;
    const selectedLooksUnusual=selected&&!suggestedNames.has(selected);
    return `<label>${zhEsc(zhAnalysisFieldLabels[field])}<select onchange="zhSetAnalysisField('${field}',this.value)"><option value="">选择变量</option>${groups}</select>${selectedLooksUnusual?'<small class="zh-exp-hint">当前字段未匹配常见名称/标签候选，请对照 SAP 确认。</small>':''}</label>`;
  };
  const datasetSelect=(field,label)=>`<label>${zhEsc(label)}<select onchange="zhSetAnalysisDataset('${field}',this.value)"><option value="">选择数据集</option>${datasets.map(dataset=>`<option value="${zhEsc(dataset)}" ${zhState.analysisMapping[field]===dataset?'selected':''}>${zhEsc(dataset)}</option>`).join('')}</select></label>`;
  let fields='';
  if (task==='teae') {
    fields=`<div class="zh-analysis-task-grid">${datasetSelect('safety_dataset','安全人群数据集')}${datasetSelect('event_dataset','AE 事件数据集')}${['population_flag','treatment','subject'].map(field=>fieldSelect(field,zhState.analysisMapping.safety_dataset||safetyDataset)).join('')}${['treatment_emergent','soc','pt'].map(field=>fieldSelect(field,zhState.analysisMapping.event_dataset||eventDataset)).join('')}<label>安全集取值<input value="${zhEsc(zhState.analysisMapping.population_value||'Y')}" onchange="zhSetAnalysisField('population_value',this.value)"></label><label>TEAE 标记取值<input value="${zhEsc(zhState.analysisMapping.treatment_emergent_value||'Y')}" onchange="zhSetAnalysisField('treatment_emergent_value',this.value)"></label></div>`;
  } else {
    fields=`<div class="zh-analysis-task-grid">${datasetSelect('dataset','分析 ADaM 数据集')}${zhAnalysisTaskFields[task].map(field=>fieldSelect(field,zhState.analysisMapping.dataset||selectedDataset)).join('')}<label>分析集标志取值<input value="${zhEsc(zhState.analysisMapping.population_value||'Y')}" onchange="zhSetAnalysisField('population_value',this.value)"></label>${task==='km'?'<label>事件值说明<input value="1=事件，0=删失" disabled></label>':''}</div>`;
  }
  const requiredTopics=zhAnalysisRequiredRuleTopics[task] || [];
  const normalizedRuleQuery=zhState.analysisRuleQuery.trim().toLocaleLowerCase();
  const missingTopics=zhAnalysisMissingRuleTopics();
  let visibleRuleCount=0;
  const topicGroups=requiredTopics.map((topic,index)=>{
    const rules=(zhState.result?.rules || []).filter(rule=>rule.name===topic && zhState.confirmedRules.has(rule.id));
    const selectedCount=rules.filter(rule=>zhState.analysisRuleIds.has(rule.id)).length;
    const open=zhState.analysisRuleOpenTopics.has(topic) || missingTopics.includes(topic) || (!zhState.analysisRuleOpenTopics.size && index===0);
    const matchingRules=rules.filter(rule=>{
      const searchText=[rule.id,rule.source,rule.location,rule.text].join(' ').toLocaleLowerCase();
      return !normalizedRuleQuery || searchText.includes(normalizedRuleQuery);
    });
    visibleRuleCount+=matchingRules.length;
    const candidates=rules.map(rule=>{
      const searchText=[rule.id,rule.source,rule.location,rule.text].join(' ').toLocaleLowerCase();
      const matches=!normalizedRuleQuery || searchText.includes(normalizedRuleQuery);
      return `<label class="zh-analysis-rule-item" data-analysis-rule-item data-search="${zhEsc(searchText)}" ${matches?'':'hidden'}><input type="checkbox" ${zhState.analysisRuleIds.has(rule.id)?'checked':''} onchange="zhToggleAnalysisRule('${zhEsc(rule.id)}',this.checked)"><span class="zh-analysis-rule-evidence"><b>${zhEsc(rule.id)}</b><small>来源：${zhEsc(rule.source||'未记录')} · ${zhEsc(rule.location||'位置未记录')}</small><span>原文：${zhEsc(rule.text||'未保存原文')}</span></span></label>`;
    }).join('');
    const empty=!rules.length
      ? `<div class="zh-analysis-rule-missing">当前没有已确认的“${zhEsc(topic)}”规则。请回到“规则审阅”，查看原文和出处后再确认适用的候选。</div>`
      : `<div class="zh-analysis-rule-missing" data-analysis-rule-filter-empty ${normalizedRuleQuery&&matchingRules.length===0?'':'hidden'}>当前搜索词没有匹配到“${zhEsc(topic)}”规则。清空上方搜索框即可查看这 ${rules.length} 条可选规则。</div>`;
    return `<details class="zh-analysis-rule-group" data-analysis-rule-group ${open?'open':''} ontoggle="zhSetAnalysisRuleGroup('${zhEsc(topic)}',this.open)"><summary><b>${zhEsc(topic)}</b><span>${selectedCount} 条已选 · ${rules.length} 条可选 · ${open?'点击收起':'点击查看'}</span></summary><div class="zh-analysis-rule-options">${candidates}${empty}</div></details>`;
  }).join('');
  const scopeRequired=['continuous','binary','km'].includes(task);
  const programModeSelect=`<label class="zh-analysis-task-select">候选程序如何读取数据<select onchange="zhSetAnalysisProgramMode(this.value)"><option value="existing_adam" ${zhState.analysisProgramMode==='existing_adam'?'selected':''}>使用已有 ADaM 数据做分析</option><option value="mapped_derivation" ${zhState.analysisProgramMode==='mapped_derivation'?'selected':''}>按已确认映射生成 ADaM 字段，再附加分析</option></select></label>${zhState.analysisProgramMode==='existing_adam'?'<div class="zh-analysis-mode-note"><b>当前方式只编写读取已有 ADaM 的分析候选。</b>它不会重建 ADSL 或生成 FASFL/SAFFL。请确认获批 SAS 环境中已有与本次 define.xml 对应的 ADaM 数据集；SDTM→ADaM 来源映射可另外核查。</div>':'<div class="zh-analysis-mode-note"><b>当前方式要求本次确认映射能生成所有所选分析字段。</b>若字段是由多域规则派生、而非 define.xml 直接来源，需有可审查的衍生逻辑。' + (task==='baseline'?'当前示例的 FASFL/SAFFL 不在直接映射关系中，建议改用“已有 ADaM 数据做分析”。':'') + '</div>'}`;
  const datasetSelectionHint = task === 'teae'
    ? (!zhState.analysisMapping.safety_dataset || !zhState.analysisMapping.event_dataset
      ? '<div class="zh-analysis-mode-note">请在“安全人群数据集”和“AE 事件数据集”中分别明确选择数据集。字段候选暂按 ADSL/ADAE 展示，未选择前不能生成程序。</div>'
      : '')
    : (!zhState.analysisMapping.dataset
      ? '<div class="zh-analysis-mode-note">请先在“分析 ADaM 数据集”下拉框中明确选择 ADSL。上方字段候选暂按 ADSL 展示，未明确选择数据集前不能生成程序。</div>'
      : '');
  return `<section class="zh-exp-card zh-analysis-config"><div class="zh-exp-card-head"><div><h3>分析任务与 ADaM 字段映射</h3><p>选择要复核的统计任务，并将 SAP 规定对应到已有 ADaM 字段。</p></div></div>${programModeSelect}<label class="zh-analysis-task-select">分析任务<select onchange="zhSetAnalysisTask(this.value)">${Object.entries(zhAnalysisTaskLabels).map(([value,label])=>`<option value="${value}" ${task===value?'selected':''}>${zhEsc(label)}</option>`).join('')}</select></label><p class="zh-exp-hint">下拉框列出当前所选 ADaM 数据集中的变量，因此变量全集可能相同；“建议候选”只按变量名和标签提示，不代表 SAP 已确认。分析集原因字段和年龄分组字段不会作为分析集标志或连续年龄建议。</p>${datasetSelectionHint}${fields}${task==='baseline'?'<div class="zh-exp-hint">本演示先使用 FASFL=Y，生成 ADSL 年龄和性别的描述候选。SAP 要求人口学汇总基于 FAS 和 SS。若两个人群不一致，需分别复核 FASFL 和 SAFFL；只有确认 SAP 规定的“一致”条件成立，才可不重复输出 SS。当前模板每次仅处理一个分析集，只覆盖年龄和性别，不覆盖完整人口学表。</div>':''}<div class="zh-analysis-rules"><div class="zh-analysis-rules-head"><div><b>本次分析要采用的规则</b><small>先在“规则审阅”查看来源和原文并标记“已核对”，再在这里选择本次任务采用的规则。</small></div><span id="zh-analysis-rule-search-count">${normalizedRuleQuery?`显示 ${visibleRuleCount} 条候选`:`本任务主题共 ${visibleRuleCount} 条已确认候选`}</span></div><input class="zh-analysis-rule-search" type="search" value="${zhEsc(zhState.analysisRuleQuery)}" placeholder="搜索规则编号、文件名或原文" oninput="zhState.analysisRuleQuery=this.value;zhFilterAnalysisRules(this.value)"><div class="zh-analysis-rule-groups">${topicGroups}</div><div id="zh-analysis-rule-no-match" class="zh-analysis-rule-missing" ${!normalizedRuleQuery||visibleRuleCount?'hidden':''}>没有匹配的已确认规则。可以缩短关键词，或检查该主题是否已在“规则审阅”确认。</div>${missingTopics.length?`<div class="zh-analysis-rule-warning">尚缺少本任务需要的主题：${missingTopics.map(zhEsc).join('、')}。只勾选原文支持且适用于本研究。</div>`:'<div class="zh-analysis-rule-ready">已覆盖当前任务所需主题。请再次确认所选规则符合本次分析口径。</div>'}</div>${scopeRequired?`<label class="zh-exp-attest"><input type="checkbox" ${zhState.analysisScopeConfirmed?'checked':''} onchange="zhState.analysisScopeConfirmed=this.checked;zhState.primary=null;zhState.sensitivity=null;zhInvalidateSyntheticResult();zhRefreshEntry()"><span>我确认源记录已按 SAP 的目标参数/访视筛选，并且每位受试者符合本任务所需记录粒度。</span></label>`:''}<div class="zh-exp-notice">TEAE 模板从安全人群数据集独立计算 N，并区分事件人数 n、事件数 e 和百分比。连续、二分类和 KM 仅提供有限分析候选，模型、缺失处理、分层、CI 等仍需按 SAP 核对。</div></section>`;
}

async function zhGeneratePrimary() {
  const mappings = zhState.mappings.filter(row => row.confirmed).map(row => ({
    source_dataset: row.source_dataset,
    source_variable: row.source_variable,
    target_dataset: row.target_dataset,
    target_variable: row.target_variable,
    expression: row.expression,
    rule_ids: row.rule_ids
  }));
  if (!zhState.confirmedRules.size || zhAnalysisMissingRuleTopics().length) {
    zhState.error = '请先确认全局规则，并选择覆盖本任务所需主题的已确认规则。';
    zhRefreshEntry();
    return;
  }
  if (zhState.analysisProgramMode==='mapped_derivation' && (!mappings.length || zhState.mappings.some(row=>!row.confirmed))) {
    zhState.error = '衍生模式需要至少一条已加入并逐条确认的来源映射。';
    zhRefreshEntry();
    return;
  }
  if (zhState.analysisProgramMode==='existing_adam') {
    const variables=zhState.result.lineage.nodes.filter(node=>node.kind==='ADaM').map(node=>({dataset:node.dataset,variable:node.variable,label:node.label_text||''}));
    if (!zhAnalysisFieldsExist(variables)) {
      zhState.error = '请先选择 ADaM 数据集，并将本任务需要的全部字段映射到该数据集中的变量。';
      zhRefreshEntry();
      return;
    }
  } else if (!zhAnalysisFieldsMapped()) {
    zhState.error = '当前确认映射尚未生成分析所需的全部 ADaM 字段。';
    zhRefreshEntry();
    return;
  }
  zhState.busy = true;
  zhState.error = '';
  zhInvalidateSyntheticResult();
  zhRefreshEntry();
  try {
    const documents = await zhPayload();
    const endpoint=zhState.analysisProgramMode==='existing_adam'
      ? '/api/sdtm/generate-analysis'
      : '/api/sdtm/generate';
    zhState.primary = await zhRequest(endpoint, {
      ...documents,
      confirmed_rule_ids: [...zhState.confirmedRules],
      mappings,
      analysis_task: zhState.analysisTask,
      analysis_rule_ids: [...zhState.analysisRuleIds],
      analysis_mapping: zhState.analysisMapping,
      analysis_scope_confirmed: zhState.analysisScopeConfirmed
    });
    zhState.sensitivity = null;
    zhPersistCurrentSnapshot();
    toast('SAS 候选程序已生成，尚未执行或验证');
  } catch (error) {
    zhState.error = error.message;
  } finally {
    zhState.busy = false;
    zhRefreshEntry();
  }
}

async function zhTrySensitivity() {
  const ruleId = prompt('输入已确认的敏感性分析规则编号');
  if (!ruleId) return;
  const rule = zhState.result?.rules.find(item => item.id === ruleId && zhState.confirmedRules.has(item.id));
  if (!rule) {
    zhState.error = '该规则不在本轮已确认规则中。';
    zhRefreshEntry();
    return;
  }
  const targetVariable = prompt('输入主要结果程序中的目标变量名');
  const adjustmentEvidenceQuote = prompt('粘贴 SAP / 规则材料中的调整依据原文');
  const adjustedExpression = prompt('输入调整后的表达式');
  const changeReason = prompt('说明调整原因');
  if (![targetVariable, adjustmentEvidenceQuote, adjustedExpression, changeReason].every(Boolean)) return;
  zhState.busy = true;
  zhState.error = '';
  zhRefreshEntry();
  try {
    const documents = await zhPayload();
    zhState.sensitivity = await zhRequest('/api/sdtm/sensitivity', {
      ...documents,
      confirmed_rule_ids: [...zhState.confirmedRules],
      analysis_task: zhState.analysisTask,
      analysis_rule_ids: [...zhState.analysisRuleIds],
      analysis_mapping: zhState.analysisMapping,
      analysis_scope_confirmed: zhState.analysisScopeConfirmed,
      mappings: zhState.mappings.filter(row => row.confirmed).map(row => ({
        source_dataset: row.source_dataset,
        source_variable: row.source_variable,
        target_dataset: row.target_dataset,
        target_variable: row.target_variable,
        expression: row.expression,
        rule_ids: row.rule_ids
      })),
      base_program_sha256: zhState.primary?.program_sha256,
      analysis_task: zhState.analysisTask,
      analysis_rule_ids: [...zhState.analysisRuleIds],
      analysis_mapping: zhState.analysisMapping,
      analysis_scope_confirmed: zhState.analysisScopeConfirmed,
      adjustment_rule_id: ruleId,
      adjustment_evidence_quote: adjustmentEvidenceQuote,
      target_variable: targetVariable,
      adjusted_expression: adjustedExpression,
      change_reason: changeReason
    });
    toast('敏感性程序候选已生成，尚未执行或验证');
  } catch (error) {
    zhState.error = error.message;
  } finally {
    zhState.busy = false;
    zhRefreshEntry();
  }
}

async function zhLoadSensitivityReadiness() {
  if (!zhState.result || zhState.sensitivityReadinessLoading || zhState.sensitivityReadiness) return;
  zhState.sensitivityReadinessLoading = true;
  zhState.sensitivityReadinessError = '';
  zhRefreshEntry();
  try {
    const payload = await zhPayload();
    zhState.sensitivityReadiness = await zhRequest('/api/sdtm/sensitivity-readiness', payload);
  } catch (error) {
    zhState.sensitivityReadinessError = error.message;
  } finally {
    zhState.sensitivityReadinessLoading = false;
    zhRefreshEntry();
  }
}

function zhSensitivityReadinessView() {
  const readiness = zhState.sensitivityReadiness;
  if (zhState.sensitivityReadinessLoading) {
    return '<div class="zh-exp-empty">正在检查本轮 SAP、ADaM 定义、主要结果程序和表壳材料…</div>';
  }
  if (zhState.sensitivityReadinessError) {
    return `<div class="zh-exp-error">敏感性分析准备检查失败：${zhEsc(zhState.sensitivityReadinessError)}</div><button class="btn small" onclick="zhState.sensitivityReadiness=null;zhState.sensitivityReadinessError='';zhLoadSensitivityReadiness()">重新检查前置材料</button>`;
  }
  if (!readiness) {
    return '<div class="zh-exp-empty">尚未检查本轮敏感性分析前置材料。</div>';
  }
  const checkRows = readiness.checks.map(check => `<article><b>${zhEsc(check.title)}</b><span>${zhEsc(check.detail)}</span>${zhStatus(check.ready?'ok':'warn',check.ready?'材料已找到，仍需人工确认':'未满足 / 待补')}</article>`).join('');
  const variants = (readiness.sensitivity_variants||[]).map((variant,index) => `<li><b>方案 ${index+1}：</b>${zhEsc(variant.assessment)}，${zhEsc(variant.population)}。输出 ${zhEsc(variant.outputs)}。</li>`).join('');
  return `<div class="zh-exp-check-grid">${checkRows}</div>${variants?`<h3>SAP 条款识别出的三项方案（仍需审评员确认）</h3><ol class="zh-exp-checklist">${variants}</ol>`:''}<div class="zh-exp-notice"><b>${zhEsc(readiness.program_generator_status||'')}</b><br>${zhEsc(readiness.note)} 表格壳不是程序生成的必需材料，但缺少表壳时不能确认最终展示格式。</div><button class="btn small" onclick="zhState.sensitivityReadiness=null;zhState.sensitivityReadinessError='';zhLoadSensitivityReadiness()">重新检查前置材料</button>`;
}

function zhStudySensitivityRuleCandidates() {
  return (zhState.result?.rules||[]).filter(rule => rule.name==='敏感性分析' && zhState.confirmedRules.has(rule.id));
}

function zhSetStudySensitivityRule(ruleId) {
  zhState.studySensitivityRuleId=ruleId;
  const rule=(zhState.result?.rules||[]).find(item=>item.id===ruleId);
  zhState.studySensitivityQuote=rule?.text||'';
  zhRefreshEntry();
}

function zhSetStudySensitivityVariantRule(variantId,ruleId) {
  zhState.studySensitivityRules[variantId]=ruleId;
  const rule=(zhState.result?.rules||[]).find(item=>item.id===ruleId);
  zhState.studySensitivityQuotes[variantId]=rule?.text||'';
  zhRefreshEntry();
}

async function zhRawFileSha256(file) {
  if (!window.crypto?.subtle) throw new Error('当前浏览器不支持文件指纹计算，请使用最新版 Chrome 或 Safari。');
  const digest=await crypto.subtle.digest('SHA-256',await file.arrayBuffer());
  return [...new Uint8Array(digest)].map(byte=>byte.toString(16).padStart(2,'0')).join('');
}

async function zhGenerateStudySensitivity() {
  const variantIds=['lugano_fas','cheson_ircev','lugano_ircev'];
  const variantRuleIds={},variantEvidenceQuotes={};
  for (const id of variantIds) {
    variantRuleIds[id]=document.getElementById(`zh-study-sens-rule-${id}`)?.value||zhState.studySensitivityRules[id]||'';
    variantEvidenceQuotes[id]=document.getElementById(`zh-study-sens-quote-${id}`)?.value?.trim()||zhState.studySensitivityQuotes[id]||'';
    if (!variantRuleIds[id]||!variantEvidenceQuotes[id]) {
      zhState.studySensitivityError=`方案 ${id} 缺少已确认规则或 SAP 原文引文。`;
      zhRefreshEntry();return;
    }
  }
  const mainProgram=zhState.files.filter(item=>item.role==='main_analysis_sas');
  const cohortValue=document.getElementById('zh-study-sens-cohort')?.value?.trim()||'';
  if (mainProgram.length!==1) {zhState.studySensitivityError='请在“主要结果分析 SAS”材料栏恰好保留一份主分析程序。';zhRefreshEntry();return;}
  if (variantIds.some(id=>!zhState.confirmedRules.has(variantRuleIds[id]))) {zhState.studySensitivityError='三项方案都必须关联规则审阅中已确认的敏感性分析规则。';zhRefreshEntry();return;}
  if (!cohortValue) {zhState.studySensitivityError='请填写并确认 ADSL.COHORT 中对应 Cohort 1 的实际取值。';zhRefreshEntry();return;}
  const checked=id=>Boolean(document.getElementById(id)?.checked);
  const primaryReviewed=checked('zh-study-sens-primary-confirm');
  const common={
    study_id:document.getElementById('zh-study-sens-study')?.value?.trim()||'',
    subject_variable:'USUBJID',cohort_variable:'COHORT',population_flag_value:'Y',
    assessor_variable:'RSEVAL',assessor_value:document.getElementById('zh-study-sens-assessor')?.value?.trim()||'',
    assessor_id_variable:'RSEVALID',assessor_id_value:document.getElementById('zh-study-sens-assessor-id')?.value?.trim()||'',
    response_yes_value:document.getElementById('zh-study-sens-response')?.value?.trim()||'',
    derived_type_variable:'DTYPE',derived_type_value:document.getElementById('zh-study-sens-derived')?.value?.trim()||'',
    cohort_value:cohortValue,
    sap_confirmed:checked('zh-study-sens-sap-confirm'),
    population_confirmed:checked('zh-study-sens-pop-confirm'),
    response_confirmed:checked('zh-study-sens-response-confirm'),
    assessor_confirmed:checked('zh-study-sens-assessor-confirm'),
    cohort_confirmed:checked('zh-study-sens-cohort-confirm')
  };
  let tumor_reduction=null;
  if (checked('zh-study-sens-tumor-confirm')) {
    tumor_reduction={
      confirmed:true,dataset:'ADTR',parameter_variable:'PARAMCD',
      parameter_value:document.getElementById('zh-study-sens-tumor-param')?.value?.trim()||'',
      percent_change_variable:document.getElementById('zh-study-sens-tumor-change')?.value?.trim()||'PCHG',
      visit_variable:document.getElementById('zh-study-sens-tumor-visit')?.value?.trim()||'AVISIT',
      date_variable:document.getElementById('zh-study-sens-tumor-date')?.value?.trim()||'ADT',
      assessor_variable:document.getElementById('zh-study-sens-tumor-assessor-var')?.value?.trim()||'TREVAL',
      assessor_value:document.getElementById('zh-study-sens-tumor-assessor')?.value?.trim()||'',
      assessor_id_variable:document.getElementById('zh-study-sens-tumor-assessor-id-var')?.value?.trim()||'TREVALID',
      assessor_id_value:document.getElementById('zh-study-sens-tumor-assessor-id')?.value?.trim()||'',
      target_group_variable:document.getElementById('zh-study-sens-target-var')?.value?.trim()||'TRGRPID',
      target_group_value:document.getElementById('zh-study-sens-target')?.value?.trim()||'',
      window_end_variable:document.getElementById('zh-study-sens-window-end')?.value?.trim()||''
    };
  }
  zhState.studySensitivityBusy=true;zhState.studySensitivityError='';zhState.studySensitivity=null;zhRefreshEntry();
  try {
    const docs=await zhPayload();
    zhState.studySensitivity=await zhRequest('/api/sdtm/generate-study-sensitivity',{
      ...docs,confirmed_rule_ids:[...zhState.confirmedRules],
      variant_rule_ids:variantRuleIds,variant_evidence_quotes:variantEvidenceQuotes,
      primary_program_reviewed:primaryReviewed,
      base_program_sha256:await zhRawFileSha256(mainProgram[0].file),common,tumor_reduction
    });
    toast('三方案 SAS 候选已生成。请查看待补项，所有程序均未运行。');
  } catch(error) {zhState.studySensitivityError=error.message;}
  finally {zhState.studySensitivityBusy=false;zhRefreshEntry();}
}

function zhStudySensitivityView() {
  const readiness=zhState.sensitivityReadiness;
  const ruleCandidates=zhStudySensitivityRuleCandidates();
  const variantRuleSpecs=[
    {id:'lugano_fas',title:'方案 1 · IRC Lugano 2014 / FAS',criterion:'lugano 2014',population:'fas'},
    {id:'cheson_ircev',title:'方案 2 · IRC Cheson 2007 / IRC 疗效可评价集',criterion:'cheson 2007',population:'evaluable'},
    {id:'lugano_ircev',title:'方案 3 · IRC Lugano 2014 / IRC 疗效可评价集',criterion:'lugano 2014',population:'evaluable'}
  ];
  const project={};try{Object.assign(project,typeof pinfo==='function'?pinfo():{});}catch(_){}
  const studyDefault=project.acceptanceNumber||project.studyName||project.name||'';
  const variantEvidence=variantRuleSpecs.map(spec=>{
    const storedId=zhState.studySensitivityRules[spec.id];
    const matched=ruleCandidates.find(rule=>{
      const text=String(rule.text||'').toLowerCase();
      return text.includes(spec.criterion)&&text.includes(spec.population);
    });
    const locatedRule=ruleCandidates.find(rule=>/5\.2\.8\.2|includes:/i.test(String(rule.text||''))&&/PDF 物理第 29 页/.test(String(rule.location||'')));
    const selectedId=storedId||matched?.id||locatedRule?.id||ruleCandidates[0]?.id||'';
    const selectedRule=ruleCandidates.find(rule=>rule.id===selectedId)||ruleCandidates[0];
    const evidence=readiness?.variant_evidence_candidates?.[spec.id];
    const quote=zhState.studySensitivityQuotes[spec.id]??evidence?.quote??selectedRule?.text??'';
    const options=ruleCandidates.map(rule=>`<option value="${zhEsc(rule.id)}" ${rule.id===selectedId?'selected':''}>${zhEsc(rule.location||rule.source||rule.id)} · ${zhEsc(rule.text||rule.id).slice(0,180)}</option>`).join('');
    return `<article class="zh-study-sens-evidence"><b>${zhEsc(spec.title)}</b><label class="zh-study-sens-field"><span>关联已确认 SAP 规则</span><select id="zh-study-sens-rule-${spec.id}" onchange="zhSetStudySensitivityVariantRule('${spec.id}',this.value)">${options}</select></label><label class="zh-study-sens-field"><span>该方案的 SAP 原文引文</span><textarea id="zh-study-sens-quote-${spec.id}" rows="3" oninput="zhState.studySensitivityQuotes['${spec.id}']=this.value">${zhEsc(quote)}</textarea></label><small>系统从已上传 SAP 定位的建议位置：${zhEsc(evidence?`${evidence.source} · ${evidence.location}`:'未能自动定位，请按 SAP 原文填写')}。生成前仍需人工核实。</small></article>`;
  }).join('');
  const files=zhState.files.filter(item=>item.role==='main_analysis_sas');
  const readinessBlocked=readiness&&!readiness.can_generate_study_program;
  const generated=zhState.studySensitivity;
  const tumorFields=(dataset)=>new Set((zhState.result?.metadata?.adam||[]).flatMap(file=>file.datasets||[]).filter(row=>String(row.name||'').toUpperCase()===dataset).flatMap(row=>row.variables||[]).map(name=>String(name).toUpperCase()));
  const adtrFields=tumorFields('ADTR');
  const adslFields=tumorFields('ADSL');
  const sourceTumorDefaults={
    parameter:'',change:adtrFields.has('PCHG')?'PCHG':'',
    visit:adtrFields.has('AVISIT')?'AVISIT':'',date:adtrFields.has('ADT')?'ADT':'',
    evaluator:adtrFields.has('TREVAL')?'TREVAL':'',evaluatorId:adtrFields.has('TREVALID')?'TREVALID':'',
    group:adtrFields.has('TRGRPID')?'TRGRPID':'',window:adslFields.has('ANLENDDT')?'ANLENDDT':''
  };
  const resultCards=generated?(generated.programs||[]).map((item,index)=>`<article class="zh-exp-card zh-study-sens-result"><div class="zh-exp-card-head"><div><h3>方案 ${index+1} · ${zhEsc(item.title)}</h3><p>程序 SHA-256 ${zhEsc(item.program_sha256)}</p></div>${zhStatus(item.blockers?.length?'warn':'ok',item.status)}</div><p><b>SAP 预期输出</b> ${zhEsc((item.outputs||[]).join('、'))}</p><p><b>与其他方案的主要差别</b> ${zhEsc(item.diff_summary?.join('；')||'')}</p><div class="zh-exp-notice">${zhEsc(item.execution)} ${zhEsc(item.validation)}</div>${item.blockers?.length?`<ul class="zh-exp-checklist">${item.blockers.map(v=>`<li>${zhEsc(v)}</li>`).join('')}</ul>`:''}<details><summary>查看 SAS 候选源码</summary><pre>${zhEsc(item.program)}</pre></details><button class="btn small" onclick="zhDownloadText('${zhEsc(item.id)}_sensitivity_candidate.sas',zhState.studySensitivity.programs[${index}].program)">下载该方案 SAS</button></article>`).join(''):'';
  return `${readinessBlocked?`<div class="zh-exp-notice">前置材料尚不满足程序生成条件，请先处理上方标记为必需的项目。</div>`:''}
    <section class="zh-exp-card zh-study-sens-config"><div class="zh-exp-card-head"><div><h3>真实研究三方案 SAS 候选生成</h3><p>使用本轮已登记 SAP、ADaM define.xml 和一份主要结果 SAS。系统生成三份独立 ORR/BOR 复核程序，不读取患者级数据。</p></div>${zhStatus(files.length===1?'ok':'warn',files.length===1?files[0].file.name:'需恰好一份主要结果 SAS')}</div>
    <div class="zh-exp-notice">程序会绑定主分析 SAS 文件指纹，但不会自动改写该文件。候选程序按确认的 SAP 和 ADaM 派生记录独立汇总，运行前仍须与主程序比较并由统计人员审阅。</div>
    ${ruleCandidates.length?`<div class="zh-study-sens-evidence-grid">${variantEvidence}</div><small>每个方案分别绑定一条已确认规则和原文引文。引文必须能在它所关联的已上传 SAP 文件中定位。</small>`:`<div class="zh-exp-notice">尚无已确认的敏感性分析规则。请先在“规则审阅”核实 SAP 5.2.8.2，再返回中心验证。</div><button class="btn small" onclick="zhGo('rules')">前往规则审阅 →</button>`}
    <div class="zh-study-sens-grid"><label class="zh-study-sens-field"><b>研究编号/名称</b><input id="zh-study-sens-study" value="${zhEsc(studyDefault)}" placeholder="填写研究编号"></label><label class="zh-study-sens-field"><b>Cohort 1 在 ADSL.COHORT 中的实际值</b><input id="zh-study-sens-cohort" value="EZH2突变R/R FL患者" placeholder="按 ADSL 源码及实际值核实"><small>申请人 ADSL 源码把该队列编码为 COHORTN=1，供核对的候选值。生成前仍须对照本轮材料确认。</small></label><label class="zh-study-sens-field"><b>IRC 评估者字段值 · ADRS.RSEVAL</b><input id="zh-study-sens-assessor" value="独立评估者"></label><label class="zh-study-sens-field"><b>IRC 评估者标识值 · ADRS.RSEVALID</b><input id="zh-study-sens-assessor-id" value="肿瘤学家"></label><label class="zh-study-sens-field"><b>ORR 应答值 · ADRS.AVALC</b><input id="zh-study-sens-response" value="是"></label><label class="zh-study-sens-field"><b>派生记录值 · ADRS.DTYPE</b><input id="zh-study-sens-derived" value="派生"></label></div>
    <div class="zh-study-sens-confirmations"><b>生成前逐项确认</b><label><input id="zh-study-sens-primary-confirm" type="checkbox"> 我确认主要结果 SAS 是本研究当前版本，且已与 SAP 对照。</label><label><input id="zh-study-sens-sap-confirm" type="checkbox"> 我已确认所选引文准确表达三种敏感性分析方案。</label><label><input id="zh-study-sens-pop-confirm" type="checkbox"> 我已核实 FASFL/IRCEVFL 的定义及标志取值 Y，并确认与 SAP 分析集一致。</label><label><input id="zh-study-sens-response-confirm" type="checkbox"> 我已核实 ADRS 的 BESTOR/ORR 参数、CR/PR/SD/PD/NE 编码、应答值及缺失记录处理。</label><label><input id="zh-study-sens-assessor-confirm" type="checkbox"> 我已核实 RSEVAL、RSEVALID、DTYPE 取值对应 IRC 派生记录。</label><label><input id="zh-study-sens-cohort-confirm" type="checkbox"> 我已核实上方 COHORT 值确为 SAP 所指 Cohort 1。</label></div>
    <details class="zh-study-sens-advanced"><summary>可选补齐方案 1 的靶病灶缩小输出</summary><p>SAP 要求 Lugano/FAS 方案额外汇总靶病灶最大及逐访视百分比缩小。必须指定经过确认的 ADTR 参数和记录，并确认分析窗口终止日期。靶病灶 SPD 参数不从字段名猜测。若无法确认，系统仍生成三套 ORR/BOR 程序，但方案 1 会标为部分完成。</p><div class="zh-study-sens-grid"><label class="zh-study-sens-field"><b>ADTR 参数编码</b><input id="zh-study-sens-tumor-param" value="${zhEsc(sourceTumorDefaults.parameter)}" placeholder="从 define.xml、参数目录和 ADTR 源码确认后填写"></label><label class="zh-study-sens-field"><b>变化百分比字段</b><input id="zh-study-sens-tumor-change" value="${zhEsc(sourceTumorDefaults.change)}"></label><label class="zh-study-sens-field"><b>分析访视字段</b><input id="zh-study-sens-tumor-visit" value="${zhEsc(sourceTumorDefaults.visit)}"></label><label class="zh-study-sens-field"><b>分析日期字段</b><input id="zh-study-sens-tumor-date" value="${zhEsc(sourceTumorDefaults.date)}"></label><label class="zh-study-sens-field"><b>肿瘤评估者字段</b><input id="zh-study-sens-tumor-assessor-var" value="${zhEsc(sourceTumorDefaults.evaluator)}"></label><label class="zh-study-sens-field"><b>IRC 评估者值</b><input id="zh-study-sens-tumor-assessor" value="独立评估者"></label><label class="zh-study-sens-field"><b>评估者标识字段</b><input id="zh-study-sens-tumor-assessor-id-var" value="${zhEsc(sourceTumorDefaults.evaluatorId)}"></label><label class="zh-study-sens-field"><b>评估者标识值</b><input id="zh-study-sens-tumor-assessor-id" value="肿瘤学家"></label><label class="zh-study-sens-field"><b>靶病灶分组字段</b><input id="zh-study-sens-target-var" value="${zhEsc(sourceTumorDefaults.group)}"></label><label class="zh-study-sens-field"><b>靶病灶分组取值</b><input id="zh-study-sens-target" placeholder="按 ADTR 实际编码确认"></label><label class="zh-study-sens-field"><b>分析窗口终止日期字段（ADSL）</b><input id="zh-study-sens-window-end" value="${zhEsc(sourceTumorDefaults.window)}" placeholder="须覆盖进展/死亡/撤回/新疗法/截止"></label></div><label class="zh-study-sens-attest"><input id="zh-study-sens-tumor-confirm" type="checkbox"> 我已确认上述 ADTR 字段编码及窗口日期代表 SAP 定义的靶病灶百分比变化，并覆盖所有停止条件。</label></details>
    <div class="zh-exp-actions"><button class="btn primary" onclick="zhGenerateStudySensitivity()" ${!readiness?.can_generate_study_program||ruleCandidates.length===0||files.length!==1||zhState.studySensitivityBusy?'disabled':''}>${zhState.studySensitivityBusy?'正在生成三套候选…':'生成三方案 SAS 候选'}</button><span class="zh-exp-hint">表壳缺少时仍可生成源码，但不能确认最终表格展示格式。生成不等于运行或验证。</span></div>${zhState.studySensitivityError?`<div class="zh-exp-error">${zhEsc(zhState.studySensitivityError)}</div>`:''}</section>
    ${generated?`<section class="zh-exp-card"><div class="zh-exp-card-head"><div><h3>三方案生成结果</h3><p>快照 ${zhEsc(generated.snapshot_id)} · 基准 SAS ${zhEsc(generated.base_program_sha256)}</p></div>${zhStatus(generated.status==='candidate_programs_generated'?'ok':'warn',generated.status)}</div><div class="zh-exp-notice">${zhEsc(generated.primary_program_relationship)} ${zhEsc(generated.execution)} ${zhEsc(generated.validation)}</div><p>${zhEsc(generated.note)}</p><div class="zh-study-sens-results">${resultCards}</div></section>`:''}`;
}

function zhCodePanel() {
  if (!zhState.result) return `${zhWorkflowBanner('code')}<section class="zh-exp-card"><div class="zh-exp-empty">请先解析资料、核实规则，再确认代表性来源映射。</div><button class="btn primary" onclick="zhGo('sources')">返回资料与证据</button></section>`;
  const edges=zhState.result.lineage.edges.map((edge,index)=>({...edge,index})).filter(edge=>edge.from.startsWith('SDTM@')&&edge.to.startsWith('ADaM@'));
  const needle=zhState.mappingQuery.trim().toLowerCase();
  const filteredEdges=needle?edges.filter(edge=>[edge.from,edge.to,edge.evidence,edge.source_file].some(value=>String(value||'').toLowerCase().includes(needle))):edges;
  const pageCount=Math.max(1,Math.ceil(filteredEdges.length/zhState.mappingPageSize));
  zhState.mappingPage=Math.min(zhState.mappingPage,pageCount-1);
  const pageStart=zhState.mappingPage*zhState.mappingPageSize;
  const visibleEdges=filteredEdges.slice(pageStart,pageStart+zhState.mappingPageSize);
  const targetVariables=zhState.result.lineage.nodes.filter(node=>node.kind==='ADaM').map(node=>({dataset:node.dataset,variable:node.variable,label:node.label_text||''}));
  zhRecordCsv('SDTM到ADaM明确来源.csv',['from','to','evidence','source_file'],edges);
  const rows=zhState.analysisProgramMode==='mapped_derivation'?zhState.mappings.map((row,index)=>`<div class="zh-exp-mapping"><label>SDTM 数据集<input value="${zhEsc(row.source_dataset)}" onchange="zhUpdateMapping(${index},'source_dataset',this.value)"></label><label>SDTM 变量<input value="${zhEsc(row.source_variable)}" onchange="zhUpdateMapping(${index},'source_variable',this.value)"></label><label>ADaM 数据集<input value="${zhEsc(row.target_dataset)}" onchange="zhUpdateMapping(${index},'target_dataset',this.value)"></label><label>ADaM 变量<input value="${zhEsc(row.target_variable)}" onchange="zhUpdateMapping(${index},'target_variable',this.value)"></label><label>表达式<input value="${zhEsc(row.expression)}" onchange="zhUpdateMapping(${index},'expression',this.value)"></label><label>关联已确认规则（转换/统计口径映射需要）<select onchange="zhUpdateMapping(${index},'rule_id',this.value)"><option value="">${zhCanConfirmDirectOriginMapping(row)?'直接来源映射可不关联规则':'选择规则'}</option>${[...zhState.confirmedRules].map(id=>{const rule=zhState.result.rules.find(item=>item.id===id);return `<option value="${zhEsc(id)}" ${row.rule_ids[0]===id?'selected':''}>${zhEsc(id)} · ${zhEsc(rule?.name||'')}</option>`}).join('')}</select>${zhCanConfirmDirectOriginMapping(row)?'<small class="zh-exp-hint">define.xml 明示了这条来源关系，且表达式为直接照搬，可依据来源说明核实。</small>':''}</label><div class="zh-exp-mapping-control"><label><input type="checkbox" ${row.confirmed?'checked':''} onchange="zhConfirmMapping(${index},this.checked)"> 我已核实这条映射</label><button class="zh-exp-link-button" onclick="zhRemoveMapping(${index})">移除</button></div></div>`).join(''):'';
  const primary=zhState.primary;
  return `${zhStageGuide('code')}<section class="zh-exp-card"><div class="zh-exp-card-head"><div><h2>复核 SAS 候选生成</h2><p>${zhState.analysisProgramMode==='existing_adam'?'当前方式直接读取已有 ADaM 数据，只生成统计分析候选。define.xml 来源映射可单独查看，不必先加入本次程序。':'当前方式先从明确来源关系加入并确认映射，再生成目标 ADaM 字段与分析候选。派生字段必须有可核实的规则依据。'}</p></div>${zhStatus('warn','候选程序不等于验证通过')}</div>${zhState.confirmedRules.size?`<span class="zh-exp-hint">已确认规则：${[...zhState.confirmedRules].map(zhEsc).join('、')}</span>`:`<div class="zh-exp-notice">还没有确认规则。请先在规则审阅中核对出处并确认。</div>`}${edges.length?`<div class="zh-exp-table-controls"><input value="${zhEsc(zhState.mappingQuery)}" placeholder="按 SDTM/ADaM 数据集、变量或来源说明搜索" oninput="zhState.mappingQuery=this.value;zhState.mappingPage=0;zhRefreshEntry()"><span class="zh-exp-hint">${filteredEdges.length.toLocaleString()} / ${edges.length.toLocaleString()} 条明确关系</span><button class="btn small" onclick="zhDownloadCsv('SDTM到ADaM明确来源.csv')">下载全部关系 CSV</button></div>${visibleEdges.length?`<div class="zh-exp-table-wrap"><table class="zh-exp-table"><thead><tr><th>操作</th><th>SDTM 来源</th><th>ADaM 目标</th><th>来源说明</th></tr></thead><tbody>${visibleEdges.map(edge=>`<tr><td>${zhState.analysisProgramMode==='mapped_derivation'?`<button class="btn small" onclick="zhAddMapping(${edge.index})">加入复核映射</button>`:'<span class="zh-exp-hint">仅查看来源</span>'}</td><td>${zhEsc(edge.from.split('.').slice(-2).join('.'))}</td><td>${zhEsc(edge.to.split('.').slice(-2).join('.'))}</td><td>${zhEsc(edge.evidence)}</td></tr>`).join('')}</tbody></table></div><div class="zh-exp-pager"><span>${pageStart+1}–${Math.min(pageStart+visibleEdges.length,filteredEdges.length)} / ${filteredEdges.length}</span><button class="btn small" onclick="zhState.mappingPage=Math.max(0,zhState.mappingPage-1);zhRefreshEntry()" ${zhState.mappingPage===0?'disabled':''}>上一页</button><span>${zhState.mappingPage+1} / ${pageCount}</span><button class="btn small" onclick="zhState.mappingPage=Math.min(${pageCount-1},zhState.mappingPage+1);zhRefreshEntry()" ${zhState.mappingPage>=pageCount-1?'disabled':''}>下一页</button></div>`:`<div class="zh-exp-empty">当前搜索没有匹配的明确关系。可以换变量名或回到“衍生关系”检查待核来源。</div>`}`:`<div class="zh-exp-notice">当前没有可直接加入的 SDTM→ADaM 明确来源关系。请上传并解析两类 define.xml；缺少来源说明时保留待核，不通过同名变量猜测。</div>`}${zhState.analysisProgramMode==='mapped_derivation'?(rows||'<div class="zh-exp-empty">尚未选取映射。请选取有依据的关系并逐条核实。</div>'):''}${zhAnalysisConfigPanel(targetVariables)}<div class="zh-exp-actions"><button class="btn primary" onclick="zhGeneratePrimary()" ${(zhState.analysisProgramMode==='existing_adam'?(!zhAnalysisFieldsExist(targetVariables)||!zhState.confirmedRules.size||zhAnalysisMissingRuleTopics().length):(!zhState.mappings.length||zhState.mappings.some(row=>!row.confirmed)||!zhAnalysisFieldsMapped()||!zhState.confirmedRules.size||zhAnalysisMissingRuleTopics().length))||zhState.busy?'disabled':''}>${zhState.busy?'正在生成…':zhState.analysisProgramMode==='existing_adam'?'生成分析 SAS 候选':'生成衍生与分析 SAS 候选'}</button><span class="zh-exp-hint">${zhState.analysisProgramMode==='existing_adam'?'该模式直接读取已有 ADaM，不要求加入 SDTM 来源映射；程序仍需独立审查并在获批 SAS 环境执行。':'该模式要求确认映射覆盖全部分析字段；程序仍需独立审查并在获批 SAS 环境执行。'}</span></div>${zhState.error?`<div class="zh-exp-error">${zhEsc(zhState.error)}</div>`:''}</section>${primary?`<section class="zh-exp-card"><div class="zh-exp-card-head"><div><h2>本次候选程序</h2><p>快照 ${zhEsc(primary.snapshot_id)} · SHA-256 ${zhEsc(primary.program_sha256)} · 分析 ${zhEsc(zhAnalysisTaskLabels[primary.analysis_task]||'未选')}</p></div>${zhStatus('warn',primary.status)}</div><div class="zh-exp-notice">${zhEsc(primary.execution)} ${zhEsc(primary.completion_claim)}</div>${primary.scope_note?`<div class="zh-analysis-mode-note">${zhEsc(primary.scope_note)}</div>`:''}${primary.structural_issues.length?`<ul class="zh-exp-checklist">${primary.structural_issues.map(item=>`<li>${zhEsc(item)}</li>`).join('')}</ul>`:''}${primary.static_issues.length?`<ul class="zh-exp-checklist">${primary.static_issues.map(item=>`<li><b>${zhEsc(item.title)}</b>：${zhEsc(item.detail)}</li>`).join('')}</ul>`:''}<details><summary>查看 SAS 候选源码</summary><pre>${zhEsc(primary.program)}</pre></details><button class="btn small" onclick="zhDownloadText('review_sdtm_to_adam.sas',zhState.primary.program)">下载 SAS 候选</button></section>`:''}`;
}

function zhValidationPanel() {
  if (!zhState.result) return `${zhWorkflowBanner('validation')}<section class="zh-exp-card"><div class="zh-exp-empty">上传并解析本研究材料后，这里显示本轮交付状态。真实 SAS 运行和数值复核在中心获批环境进行。</div></section>`;
  const candidate=zhState.primary;
  const primaryBlockers=candidate?[...(candidate.structural_issues||[]),...(candidate.static_issues||[])]:[];
  const sensitivityRuleText=(zhState.result.rules||[]).map(rule=>`${rule.name||''} ${rule.text||''}`).join(' ');
  const hasStudySpecificVariants=Boolean(zhState.sensitivityReadiness?.sensitivity_variants?.length)
    || (/lugano\s*2014/i.test(sensitivityRuleText)&&/sensitivity analysis|敏感性分析/i.test(sensitivityRuleText));
  const sensitivity=hasStudySpecificVariants
    ? `${zhSensitivityReadinessView()}${zhStudySensitivityView()}`
    : !candidate
      ? '<div class="zh-exp-notice">尚未生成主要结果程序候选。敏感性分析需要基于已确认的主要结果程序。</div>'
      : primaryBlockers.length
        ? `<div class="zh-exp-notice">当前候选程序仍有 ${primaryBlockers.length} 项待补或待核问题。先处理这些问题，并由独立审阅人员确认主要结果程序；当前不能据此形成敏感性程序。</div><ul class="zh-exp-checklist">${primaryBlockers.slice(0,12).map(item=>`<li>${zhEsc(item.title||item)}</li>`).join('')}</ul>`
        : `<div class="zh-exp-notice">主要程序候选的静态阻断项为 0，但这不代表程序已执行或结果正确。敏感性分析需要有明确调整规则，并基于已生成的连续、二分类或 KM 疗效候选程序。</div>${['continuous','binary','km'].includes(zhState.analysisTask)?`<button class="btn" onclick="zhTrySensitivity()" ${zhState.busy?'disabled':''}>${zhState.sensitivity?'重新生成敏感性候选':'生成敏感性 SAS 候选'}</button>`:'<div class="zh-exp-hint">当前任务为基线或 TEAE，不能从该任务生成主要疗效敏感性程序。</div>'}${zhState.sensitivity?`<details><summary>查看敏感性 SAS 候选 · SHA-256 ${zhEsc(zhState.sensitivity.program_sha256)}</summary><pre>${zhEsc(zhState.sensitivity.program)}</pre></details><button class="btn small" onclick="zhDownloadText('review_sensitivity.sas',zhState.sensitivity.program)">下载敏感性 SAS 候选</button><div class="zh-exp-hint">${zhEsc(zhState.sensitivity.execution||'尚未执行或验证')}</div>`:''}`;
  const validationItems=[
    ['资料与规则','检查材料版本、原文出处、规则和映射确认状态。页面报告候选或待核数量，不作自动签核。','页面可查看'],
    ['程序与环境','下载候选程序，在获批 SAS 环境审阅并执行。记录 SAS 版本、宏依赖、Log 和代码哈希。','本 PoC 未执行'],
    ['独立结果复核','由独立程序或参考结果按确认主键比对样本集合、人数、分母、统计量和展示值。','本 PoC 无临床数据，未复算'],
    ['专家差异处置','针对差异记录根因、依据、影响、修改或接受理由及复算结果。','需中心完成']
  ];
  return `${zhStageGuide('validation')}<section class="zh-exp-card"><div class="zh-exp-card-head"><div><h2>本轮验证状态</h2><p>资料解析只表示静态处理完成，不能据此认定统计结果通过验证。</p></div>${zhStatus('warn','SAS 未在本机执行')}</div>${zhSummaryCards()}<div class="zh-exp-check-grid">${validationItems.map(([title,detail,status])=>`<article><b>${zhEsc(title)}</b><span>${zhEsc(detail)}</span>${zhStatus('warn',status)}</article>`).join('')}</div><div class="zh-exp-card-head" style="margin-top:18px"><div><h2>敏感性分析准备情况</h2><p>先确认主要结果程序、敏感性规则、分析字段和分析人群，再生成对应的程序候选。</p></div></div>${sensitivity}</section><section class="zh-exp-card"><div class="zh-exp-card-head"><div><h2>本项目技术报告与操作文件</h2><p>包含真实材料边界、模型调用记录、工作流、结果解释和逐步操作说明。</p></div></div><div class="zh-exp-downloads"><a href="/experiment-results/真实材料AI接入技术报告_20261208.pdf" download>技术报告 PDF</a><a href="/experiment-results/真实材料AI接入技术报告_20261208.docx" download>技术报告 Word</a><a href="/experiment-results/真实材料AI接入技术报告_20261208.html" target="_blank" rel="noopener">在线阅读技术报告</a><a href="/experiment-results/真实材料系统流程与使用指南_20261208.pdf" download>使用指南 PDF</a><a href="/experiment-results/真实材料系统流程与使用指南_20261208.docx" download>使用指南 Word</a><a href="/experiment-results/真实材料系统流程与使用指南_20261208.html" target="_blank" rel="noopener">在线阅读使用指南</a><a href="/experiment-results/真实材料AI审阅流程_20261208.svg" download>下载系统流程图</a><a href="/experiment-results/真实材料AI调用记录_20261208.json" download>下载模型调用审计记录</a><a href="/experiment-results/20261127统计审评实验报告.pdf" download>20261127 实验报告 PDF</a><a href="/experiment-results/20261127统计审评实验报告.docx" download>20261127 实验报告 Word</a></div></section>`;
}

function zhWorkflowBanner(page) {
  const names=[['sources','1 材料与来源'],['rules','2 规则审阅'],['compare','3 程序解读'],['code','4 代码工作台'],['validation','5 中心验证']];
  const current=names.findIndex(item=>item[0]===page);
  const status=[zhState.result?'已解析':'待资料',zhState.agentReview?`Agent 已运行 · ${zhState.agentReview.rules?.length||0} 条候选待核`:zhState.result?`${zhState.result.rules.length} 条规则候选`:'待解析',zhState.result?`${zhState.result.applicant_program.steps.length} 个步骤`:'待源码',zhState.primary?`${zhState.primary.static_issues.length+zhState.primary.structural_issues.length} 项待核`:`已确认 ${zhState.mappings.filter(row=>row.confirmed).length} 条映射`,zhState.primary?'待中心运行':'待生成候选'];
  return `<section class="zh-exp-rail"><div class="zh-rail-heading"><b>本研究 SDTM→ADaM 流程</b><span>流程状态嵌入智航原有工作入口</span></div><div class="zh-rail-grid">${names.map(([id,label],i)=>`<button class="zh-rail-step ${i===current?'active':''} ${zhState.result&&i<3?'past':''}" onclick="nav('${id}')"><span class="zh-rail-number">${i+1}</span><span class="zh-rail-text"><b>${label.slice(2)}</b><small>${zhEsc(status[i])}</small></span>${i<names.length-1?'<i>→</i>':''}</button>`).join('')}</div></section>`;
}

function zhWrapOriginalEntry(name, wrapper) {
  const original = window[name];
  if (typeof original !== 'function') return;
  window[name] = wrapper(original);
}

function zhInstallOriginalEntries() {
  zhWrapOriginalEntry('overviewView', original => function(){
    if (!hasProjectWorkspace()) {
      return `${header('PROJECT INTAKE','从本研究资料开始','先确认项目身份，或进入临时工作区直接分析本轮材料。')}<section class="zh-exp-card"><div class="zh-exp-empty">工作区尚未登记本研究资料。系统不会预载演示项目、规则、程序或结果。</div><div class="zh-exp-actions"><button class="btn primary" onclick="startIntakeReview()">核对项目身份</button><button class="btn" onclick="enterPocDraftWorkspace();nav('sources')">先进入临时分析并上传资料</button></div></section>`;
    }
    if (hasPocDraftWorkspace()) {
      return `${header('LOCAL POC','临时研究工作区','研究身份待确认。上传资料并确认研究范围后，系统才会展示本轮分析内容。')}<section class="zh-exp-card"><div class="zh-exp-empty">当前还没有确认的研究资料。可以先进入资料页上传 define.xml、SAP 和 SAS 源码。</div><button class="btn primary" onclick="nav('sources')">进入资料上传 →</button></section>${zhState.result?zhSummaryCards():''}`;
    }
    return `${confirmedIntakeProfile()}${zhWorkflowBanner('sources')}${zhOverviewPanel()}${zhState.result?zhSummaryCards():''}`;
  });
  zhWrapOriginalEntry('sourcesView', () => function(){
    const materialsTabs = typeof materialsRuleTabs === 'function' ? materialsRuleTabs() : '';
    return `${materialsTabs}${zhWorkflowBanner('sources')}${zhUploadPanel()}${zhState.result?zhSummaryCards()+zhMetadataDetails()+zhStageGuide('sources'):zhStageGuide('sources')}`;
  });
  zhWrapOriginalEntry('rulesView', () => function(){
    const materialsTabs = typeof materialsRuleTabs === 'function' ? materialsRuleTabs() : '';
    return `${materialsTabs}${zhWorkflowBanner('rules')}`+(zhState.result?zhRulesPanel():`${zhStageGuide('rules')}<section class="zh-exp-card"><div class="zh-exp-empty">本研究规则尚未解析。请先上传 SAP 或经审评筛选的规则材料并解析。</div><button class="btn small" onclick="nav('sources')">打开资料上传 →</button></section>`);
  });
  zhWrapOriginalEntry('lineageView', () => function(){
    const materialsTabs = typeof materialsRuleTabs === 'function' ? materialsRuleTabs() : '';
    return `${materialsTabs}${zhLineagePanel()}`;
  });
  zhWrapOriginalEntry('compareView', () => function(){
    return zhWorkflowBanner('compare')+(zhState.result?zhComparePanel():`${zhStageGuide('compare')}<section class="zh-exp-card"><div class="zh-exp-empty">上传并解析 SAP 和申请人 SAS 源码后，这里显示代码步骤、风险线索及规则对照候选。</div><button class="btn small" onclick="nav('sources')">打开资料上传 →</button></section>`);
  });
  zhWrapOriginalEntry('codeView', () => function(){
    return zhWorkflowBanner('code')+(zhState.result?zhCodePanel():`${zhStageGuide('code')}<section class="zh-exp-card"><div class="zh-exp-empty">代码候选需在材料解析、规则确认和变量映射复核后生成。</div><button class="btn small" onclick="nav('sources')">上传本研究材料 →</button></section>`);
  });
  zhWrapOriginalEntry('validationView', () => function(){
    if (zhState.result && !zhState.sensitivityReadiness && !zhState.sensitivityReadinessLoading && !zhState.sensitivityReadinessError) {
      setTimeout(() => zhLoadSensitivityReadiness(), 0);
    }
    return zhWorkflowBanner('validation')+(zhState.result?zhValidationPanel():`${zhStageGuide('validation')}<section class="zh-exp-card"><div class="zh-exp-empty">先在“资料与证据”上传本研究所需的 define.xml、SAP/规则材料和申请人 SAS 源码并完成解析，再按顺序确认规则、审阅程序和生成主要结果候选。本工作台不接收受试者级数据。</div><button class="btn small" onclick="nav('sources')">打开资料上传 →</button></section>`);
  });
  zhWrapOriginalEntry('estimandView', () => function(){
    const materialsTabs = typeof materialsRuleTabs === 'function' ? materialsRuleTabs() : '';
    return `${materialsTabs}${zhWorkflowBanner('rules')}<section class="zh-exp-card"><div class="zh-exp-card-head"><div><h2>估计目标核对</h2><p>按本研究方案与 SAP 确认治疗条件、目标人群、终点、伴发事件处理和汇总方式。</p></div>${zhStatus('neutral',zhState.result?'等待人工核对':'等待资料')}</div><div class="zh-exp-empty">页面不会预填任何研究的估计目标。请先上传本研究方案和 SAP，再结合原文逐项确认。</div><button class="btn small" onclick="nav('sources')">上传本研究资料 →</button></section>`;
  });
  zhWrapOriginalEntry('feedbackView', original => function(){
    const currentFeedback=reviewData.feedback.filter(item=>item.project?.id===pinfo().id);
    if (!currentFeedback.length && !zhState.primary) {
      return `${zhWorkflowBanner('validation')}<section class="zh-exp-card"><div class="zh-exp-card-head"><div><h2>结项与反馈</h2><p>反馈应关联本轮实际形成的候选程序和复核结果。</p></div>${zhStatus('neutral','尚无结项记录')}</div><div class="zh-exp-empty">本轮还没有候选程序或结项反馈。完成材料解析与程序复核后，可在这里记录处理情况和待办事项。</div><button class="btn small" onclick="nav('sources')">继续本轮复核 →</button></section>`;
    }
    return original();
  });
  zhWrapOriginalEntry('precedentsView', original => function(){
    if (!hasConfirmedIntake()) {
      return `${header('REFERENCE METHODS','参考规则经验','按项目适用范围查看已审核的方法和历史记录。')}<section class="zh-exp-card"><div class="zh-exp-empty">请先登记并确认当前项目基本信息，再按品种和适应症查找可参考的方法记录。</div><button class="btn small" onclick="nav('overview')">登记项目 →</button></section>`;
    }
    return original();
  });
}

function zhFindPageTitleEnd(html) {
  const start = html.indexOf('<div class="page-title"');
  if (start < 0) return -1;
  const tags = /<div\b[^>]*>|<\/div>/g;
  tags.lastIndex = start;
  let depth = 0;
  let match;
  while ((match = tags.exec(html))) {
    depth += match[0].startsWith('</') ? -1 : 1;
    if (depth === 0) return tags.lastIndex;
  }
  return -1;
}

zhInstallOriginalEntries();

searchAll = function(query) {
  const term = String(query || '').trim().toLowerCase();
  if (!term) return;
  if (!zhState.result) {
    openModal('搜索本研究材料', '<div class="zh-exp-empty">当前还没有解析结果。请先上传并解析本研究材料，再搜索规则、变量或程序步骤。</div>', '<button class="btn primary" onclick="closeModal();nav(\'sources\')">上传本研究材料 →</button>');
    return;
  }
  const matches = [];
  for (const rule of zhState.result.rules || []) {
    if ([rule.id, rule.name, rule.source, rule.text, rule.evidence].some(value => String(value || '').toLowerCase().includes(term))) {
      matches.push({kind:'规则候选', title:rule.name || rule.id, detail:`${rule.source || '来源未记录'} · ${rule.location || '位置待核'}`});
    }
  }
  for (const node of zhState.result.lineage?.nodes || []) {
    if ([node.dataset, node.variable, node.label, node.label_text].some(value => String(value || '').toLowerCase().includes(term))) {
      matches.push({kind:'变量', title:node.label || `${node.dataset}.${node.variable}`, detail:`${node.kind} · ${node.source_file || '材料未记录'}`});
    }
  }
  for (const step of zhState.result.applicant_program?.steps || []) {
    if ([step.file, step.kind, step.summary, step.code].some(value => String(value || '').toLowerCase().includes(term))) {
      matches.push({kind:'SAS 程序步骤', title:`${step.file || '程序'} · 第 ${step.line || '?'} 行`, detail:step.summary || step.code || '静态步骤候选'});
    }
  }
  const content = matches.length
    ? matches.slice(0, 40).map(item => `<article class="zh-lineage-evidence"><b>${zhEsc(item.kind)} · ${zhEsc(item.title)}</b><span>${zhEsc(item.detail)}</span></article>`).join('')
    : '<div class="zh-exp-empty">当前已解析材料中没有匹配内容。</div>';
  openModal('本研究材料搜索结果', `<p class="small muted">“${zhEsc(query)}” · ${matches.length} 条候选，最多显示 40 条。</p>${content}`);
};

const zhPreviousOpenFeedback=openFeedback;
openFeedback=function(){
  if(!hasConfirmedIntake()){
    toast('请先确认项目身份，再登记结项反馈。');
    nav('overview');
    return;
  }
  if(!zhState.primary){
    toast('本轮尚无 SAS 候选程序，请完成材料解析和程序复核后再登记反馈。');
    nav('code');
    return;
  }
  const taskLabel=zhAnalysisTaskLabels[zhState.primary.analysis_task]||'本轮';
  deliveryPrograms.splice(0,deliveryPrograms.length,{
    id:'CURRENT-REVIEW-CANDIDATE',
    group:'primary',
    task:'primary',
    file:'review_sdtm_to_adam.sas',
    purpose:`${taskLabel}复核候选`,
    input:'本轮确认的规则与字段映射',
    output:'本轮 SAS 复核候选',
    type:'primary'
  });
  return zhPreviousOpenFeedback();
};

const zhOriginalRender = render;
render = function(){
  const projectLabel=document.getElementById('zh-project-label');
  if(projectLabel) projectLabel.textContent=typeof hasConfirmedIntake==='function'&&hasConfirmedIntake()?(pinfo().acceptanceNumber||pinfo().studyName||'当前研究'):'统计审评工作台';
  return zhOriginalRender();
};
render();
