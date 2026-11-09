(() => {
  'use strict';
  let D = window.DemoData;
  const paths = {
    shield:'<path d="M12 3 3 7v6c0 5 9 9 9 9s9-4 9-9V7z"/><path d="m8 12 3 3 5-6"/>',
    home:'<path d="m3 10 9-7 9 7v10H3z"/><path d="M9 20v-7h6v7"/>',
    scan:'<path d="M8 3H3v5m13-5h5v5M3 16v5h5m13-5v5h-5M7 8h10M7 12h10M7 16h6"/>',
    folder:'<path d="M3 6h7l2 3h9v11H3z"/><path d="M3 6V4h7l2 2h7v3"/>',
    library:'<path d="M4 4h6v16H4zM14 4h6v16h-6zM4 8h6m4 0h6M4 16h6m4 0h6"/>',
    chat:'<path d="M21 15a3 3 0 0 1-3 3H8l-5 4V6a3 3 0 0 1 3-3h12a3 3 0 0 1 3 3z"/><path d="M7 8h10M7 12h7"/>',
    ai:'<path d="m12 3 2.5 6.5L21 12l-6.5 2.5L12 21l-2.5-6.5L3 12l6.5-2.5zM20 2v4m-2-2h4"/>',
    file:'<path d="M5 3h9l5 5v13H5zM14 3v6h5M8 13h8M8 17h5"/>',
    upload:'<path d="M12 16V3m-5 5 5-5 5 5M4 15v6h16v-6"/>',
    right:'<path d="m9 5 7 7-7 7"/>', down:'<path d="m5 9 7 7 7-7"/>',
    up:'<path d="m5 15 7-7 7 7"/>', back:'<path d="m14 5-7 7 7 7"/>',
    check:'<path d="m5 12 4 4L20 5"/>', checkCircle:'<circle cx="12" cy="12" r="9"/><path d="m8 12 3 3 5-6"/>',
    clock:'<circle cx="12" cy="12" r="9"/><path d="M12 7v6l4 2"/>',
    alert:'<path d="m12 3 10 18H2zM12 9v5m0 3h.01"/>',
    search:'<circle cx="10" cy="10" r="6"/><path d="m15 15 6 6"/>',
    plus:'<path d="M12 4v16M4 12h16"/>', close:'<path d="m6 6 12 12M6 18 18 6"/>',
    rule:'<path d="M4 4h16v16H4zM8 8h8M8 12h8M8 16h5"/>',
    eye:'<path d="M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/>',
    pin:'<circle cx="12" cy="10" r="3"/><path d="M19 10c0 6-7 12-7 12S5 16 5 10a7 7 0 1 1 14 0"/>',
    copy:'<path d="M8 8h13v13H8zM16 8V3H3v13h5"/>',
    send:'<path d="m3 3 19 9-19 9 4-9zM7 12h15"/>',
    info:'<circle cx="12" cy="12" r="9"/><path d="M12 11v6m0-10h.01"/>',
    refresh:'<path d="M20 8a9 9 0 1 0 1 7M20 3v6h-6"/>',
    zoom:'<circle cx="10" cy="10" r="6"/><path d="M7 10h6m-3-3v6m5 2 6 6"/>',
    print:'<path d="M6 8V3h12v5M6 17H3V9h18v8h-3M6 14h12v7H6z"/>',
    seal:'<circle cx="12" cy="9" r="6"/><path d="m8 14-3 7 7-3 7 3-3-7M10 9l2 2 3-4"/>',
    bolt:'<path d="m13 2-9 12h7l-1 8 10-13h-7z"/>'
  };
  const icon = (name, cls='') => `<svg aria-hidden="true" viewBox="0 0 24 24" class="${cls}">${paths[name] || paths.file}</svg>`;
  const e = text => String(text ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const read = (key, fallback) => { try { return JSON.parse(localStorage.getItem('cm-demo-'+key)) ?? fallback; } catch { return fallback; } };
  const store = (key, value) => { try { localStorage.setItem('cm-demo-'+key, JSON.stringify(value)); } catch { /* Demo works without storage. */ } };
  const initialRules = () => D.rules.map(r => ({id:r[0],name:r[1],category:r[2],level:r[3],keywords:r[4],description:r[5],risk:r[6],enabled:true}));
  const storedRules = read('rules', null);
  const state = {
    page:'home', history:[], selected:false, order:[1,2,3,4], running:false, progress:0,
    resultTab:'risks', riskFilter:'ALL', expanded:new Set(['ip']), comparisonExpanded:new Set(),
    contractFilter:'ALL', contractSearch:'', libraryTab:'risk', librarySearch:'',
    rules:Array.isArray(storedRules) && storedRules.length <= 30 && storedRules.every(r => r && typeof r.name === 'string') ? storedRules : initialRules(),
    messages:[], typing:false, lastDraft:null, overlay:null, viewer:null
  };
  let reviewTimer, chatTimer, toastTimer, previousFocus;
  const levelLabel = l => ({HIGH:'高风险',MEDIUM:'中风险',LOW:'低风险'}[l] || l);
  const statusLabel = s => ({MATCH:'一致',PARTIAL_MATCH:'部分匹配',MISSING:'缺失',DEVIATION:'存在差异'}[s] || s);
  const pill = (text, cls='info') => `<span class="pill ${cls}">${e(text)}</span>`;
  const note = (text, warn=false) => `<div class="note-box ${warn?'warn':''}">${icon('info')}<span>${text}</span></div>`;
  const button = (text, action, iconName='', cls='', attrs='') => `<button class="btn ${cls}" data-action="${action}" ${attrs}>${iconName?icon(iconName):''}${text}</button>`;
  const heading = (title, text, eyebrow='CONTRACT INTELLIGENCE') => `<div class="page-heading"><span class="eyebrow">${eyebrow}</span><h1>${title}</h1><p>${text}</p></div>`;
  const sectionHeading = (title, extra='') => `<div class="section-heading"><h2>${title}</h2>${extra}</div>`;
  const fileIcon = () => `<div class="file-icon">${icon('file')}</div>`;
  const pageImage = n => `contracts/a${D.sampleOrder?.[n-1] || n}.jpg`;
  const imageTitles = ['项目与合作主体','各方责任与研究任务','经费分配与投入','知识产权与签署信息'];
  function header() {
    return `<header class="topbar"><div class="brand"><div class="brand-mark">${icon('shield')}</div><div><div class="brand-name">ContractMind</div><div class="brand-sub">SMART CONTRACT REVIEW</div></div></div><button class="demo-badge" data-action="about" aria-label="服务器与账号"><span class="dot"></span>设置</button></header>`;
  }
  function nav() {
    const active = state.page === 'result' ? 'audit' : state.page;
    return `<nav class="bottom-nav" aria-label="主导航">${[['home','总览','home'],['audit','审核','scan'],['contracts','合同','folder'],['libraries','规则库','library'],['chat','AI助手','chat']].map(([p,t,i]) => `<button class="nav-item ${active===p?'active':''}" data-action="nav" data-page="${p}" ${active===p?'aria-current="page"':''}><span class="nav-icon">${icon(i)}</span><span>${t}</span></button>`).join('')}</nav>`;
  }
  function home() {
    return heading('智能工作台','每一份合同，都值得被认真审阅。','YOUR CONTRACT COPILOT') +
      `<section class="hero"><div class="hero-label">${icon('ai')}AI 语义理解 × 企业规则协同</div><h2>让合同风险，清晰可见</h2><p>从原文证据到修改建议，构建可解释的审核闭环。</p>${button('开始合同审核','nav','scan','white','data-page="audit"')}<div class="hero-foot"><span>${icon('shield')}证据可追溯</span><span>·</span><span>${icon('eye')}签章辅助定位</span><span>·</span><span>${icon('chat')}多轮问答</span></div></section>
      <div class="metrics">${[['folder','合同总览','4','份','当前工作空间'],['checkCircle','已完成审核','3','份','已归档报告'],['clock','待审核合同','1','份','等待发起审核'],['alert','高风险项','3','项','优先关注核心问题']].map(([i,t,v,u,n],x)=>`<div class="metric ${x===3?'hot':''}"><div class="metric-top">${icon(i)}${t}</div><div class="metric-value"><strong>${v}</strong><small>${u}</small></div><div class="metric-note">${n}</div></div>`).join('')}</div>
      ${sectionHeading('最近审核',`<button class="text-btn" data-action="nav" data-page="contracts">全部合同${icon('right')}</button>`)}
      ${contractCard(D.contracts[0])}
      ${sectionHeading('风险等级分布')}
      <div class="card"><div class="between"><div><h3>科研合作协议</h3><p class="muted" style="font-size:12px">8项风险 · 按优先级逐项处理</p></div><span class="report-score">8<small> 项</small></span></div><div style="display:flex;height:9px;border-radius:6px;overflow:hidden;margin:15px 0"><span style="width:37.5%;background:#b42332"></span><span style="width:50%;background:#d6a34a"></span><span style="width:12.5%;background:#4b9878"></span></div><div class="between" style="font-size:12px"><span class="red">高风险 3</span><span style="color:var(--orange)">中风险 4</span><span class="green">低风险 1</span></div></div>
      ${sectionHeading('五重能力，协同审核')}<div class="card"><div class="capabilities">${[['ai','大模型'],['rule','规则引擎'],['library','标准条款'],['scan','OCR'],['eye','视觉检查']].map(([i,t])=>`<div>${icon(i)}${t}</div>`).join('')}</div><p class="note">从原文、关键要素到风险证据，协同辅助合同审核。</p></div>`;
  }
  function contractCard(c) {
    const severity = c.score >= 70 ? 'HIGH' : c.score >= 40 ? 'MEDIUM' : 'LOW';
    return `<article class="card contract-card"><div class="flex">${fileIcon()}<div class="grow"><h3>${e(c.name)}</h3><div class="contract-meta">${e(c.type)}<span>·</span>${c.serverId?'服务器合同':c.id==='a'?'4页图片':'合成条目'}</div></div>${pill(c.status,c.score===null?'outline':'info')}</div><div class="card-bottom"><span>${c.risks ? `<strong class="${severity==='HIGH'?'red':'blue'}">${c.risks}项风险</strong> · ${levelLabel(severity)}` : '等待发起审核'}</span><button class="text-btn" data-action="contract" data-id="${c.id}">${c.score===null?'查看合同':'查看报告'}${icon('right')}</button></div></article>`;
  }
  function stepper() {
    const index = state.running ? 2 : state.selected ? 1 : 0;
    return `<div class="stepper">${['选择合同','确认页序','智能审核'].map((t,i)=>`${i?'<span class="step-line"></span>':''}<div class="step ${index>=i?'active':''}"><i>${index>i?'✓':i+1}</i>${t}</div>`).join('')}</div>`;
  }
  function audit() { return '<p>正在加载审核页面…</p>'; }
  function score() {
    return `<div class="card"><div class="result-hero"><div class="score-ring"><div><strong>82</strong><small>风险评分 / 100</small></div></div><div class="score-info"><div class="flex gap8"><h3>建议优先修订</h3>${pill('高风险','HIGH')}</div><p>科研项目合作协议</p><small class="muted">4页 · 5方主体 · 8项风险</small></div></div><div class="risk-distribution"><div><strong class="red">3</strong>高风险</div><div><strong style="color:var(--orange)">4</strong>中风险</div><div><strong class="green">1</strong>低风险</div></div></div>`;
  }
  function riskCard(r, index) {
    const opened = state.expanded.has(r.id);
    return `<article class="risk-card ${opened?'open':''}"><button class="risk-toggle" data-action="expandRisk" data-id="${r.id}" aria-expanded="${opened}"><span class="risk-index">${String(index+1).padStart(2,'0')}</span><span class="grow"><h3>${e(r.name)}</h3><span class="flex gap8">${pill(levelLabel(r.level),r.level)}<small class="muted">${e(r.clause)} · 第${r.page}页</small></span></span>${icon('down','chevron')}</button>${opened?`<div class="risk-body"><div class="evidence"><small>合同原文 · ${e(r.clause)}</small>“${e(r.quote)}”</div><h4>风险原因</h4><p>${e(r.reason)}</p><h4>潜在影响</h4><p>${e(r.impact)}</p><div class="suggestion"><strong>修改建议</strong>${e(r.suggestion)}</div><div class="actions">${button('定位原文','preview','pin','ghost small',`data-page="${r.page}" data-risk="${r.id}"`)}${button('询问助手','askRisk','chat','secondary small',`data-id="${r.id}"`)}</div></div>`:''}</article>`;
  }
  function comparisons() {
    return `<div class="status-summary">企业标准条款比对：1项差异 · 3项部分匹配 · 2项缺失。<br>具体条款应以企业现行制度为准。</div><div class="stack mt">${D.standards.map(s=>`<article class="card comparison"><div class="between"><h3>${e(s.name)}</h3>${pill(statusLabel(s.status),s.status)}</div><p>${e(s.difference)}</p><button class="text-btn" data-action="expandComparison" data-id="${s.id}">${state.comparisonExpanded.has(s.id)?'收起详情':'查看标准与原文'}${icon('down')}</button>${state.comparisonExpanded.has(s.id)?`<div class="comparison-detail"><h4 class="mt">企业标准条款</h4><p>${e(s.text)}</p><div class="evidence"><small>原合同约定</small>${e(s.original)}</div><button class="text-btn" data-action="preview" data-page="${s.page}">${icon('pin')}查看相关原件</button></div>`:''}</article>`).join('')}</div>`;
  }
  function visual() {
    return note('仅定位原件中的可见印章、签名和待核验信息，不进行签章真实性鉴定。') +
      `<div class="card mt"><div class="between"><h3>第4页 · 签署区域</h3>${pill('辅助检查','outline')}</div><div class="visual-photo"><img src="${pageImage(4)}" alt="第4页合同签署区域预览"><span class="visual-tag">${icon('pin')}可见印章与签名 · 样本定位</span></div>${[['seal','可见印章','原件中可见红色印章，需人工核验。'],['file','可见签名','原件中可见手写签名及日期信息。'],['alert','五方签署完整性','需结合完整材料逐方复核，不能仅凭这4页判定。']].map(([i,t,d])=>`<div class="visual-find"><div class="file-icon">${icon(i)}</div><div class="grow"><strong>${t}</strong><p>${d}</p></div></div>`).join('')}${button('高亮定位到原件','preview','pin','block secondary','data-page="4" data-risk="seal"')}</div>`;
  }
  function result() {
    const riskList = D.risks.filter(r=>state.riskFilter==='ALL'||r.level===state.riskFilter);
    let content = '';
    if (state.resultTab === 'risks') content = `<div class="card ai-summary"><h3>${icon('ai')}AI 综合审核意见</h3><p>${e(D.summary)}</p></div><div class="filter-row" aria-label="风险等级筛选">${[['ALL','全部 8'],['HIGH','高风险 3'],['MEDIUM','中风险 4'],['LOW','低风险 1']].map(([v,t])=>`<button class="filter-chip ${state.riskFilter===v?'active':''}" data-action="riskFilter" data-value="${v}">${t}</button>`).join('')}</div><div class="stack">${riskList.map(r=>riskCard(r,D.risks.indexOf(r))).join('')}</div>`;
    if (state.resultTab === 'elements') content = `<div class="card" style="padding:0 16px">${D.elements.map(([k,v,p])=>`<div class="element"><span class="element-label">${e(k)}</span><p>${e(v)}</p><button class="text-btn" data-action="preview" data-page="${p}">P${p}${icon('pin')}</button></div>`).join('')}</div>`;
    if (state.resultTab === 'standards') content = comparisons();
    if (state.resultTab === 'visual') content = visual();
    return `<div class="page-heading between"><div><span class="eyebrow">EXPLAINABLE REVIEW</span><h1>审核详情</h1><p>从风险结论，回到原文依据。</p></div><button class="icon-btn" aria-label="查看审核报告" data-action="report">${icon('file')}</button></div>${score()}<div class="actions">${button('查看原件','preview','eye','ghost small','data-page="1"')}${button('审核报告','report','file','secondary small')}</div><div class="scroll-tabs" role="tablist" aria-label="审核结果">${[['risks','风险分析'],['elements','关键要素'],['standards','标准比对'],['visual','视觉审核']].map(([v,t])=>`<button role="tab" aria-selected="${state.resultTab===v}" class="${state.resultTab===v?'active':''}" data-action="resultTab" data-tab="${v}">${t}</button>`).join('')}</div><section role="tabpanel">${content}</section><p class="note">依据 a1～a4 图片预设展示。评分、风险与修改建议均为样本数据，最终结论需人工复核。</p>`;
  }
  function filteredContracts() {
    return D.contracts.filter(c=>(state.contractFilter==='ALL'||c.status===state.contractFilter) && (c.name+c.type).includes(state.contractSearch));
  }
  function contractItems() { const rows = filteredContracts(); return rows.length ? rows.map(contractCard).join('') : `<div class="empty">${icon('search')}<h3>没有匹配的样本合同</h3><p>换一个关键词或筛选条件试试。</p></div>`; }
  function contracts() {
    return heading('合同管理','从发起审核到风险处理，统一归档。','YOUR CONTRACTS')+
      `<div class="searchbox">${icon('search')}<label class="sr-only" for="contract-search">搜索合同</label><input id="contract-search" type="search" placeholder="搜索合同名称或类型" value="${e(state.contractSearch)}"></div><div class="filter-row">${[['ALL','全部 4'],['已审核','已审核 3'],['待审核','待审核 1']].map(([v,t])=>`<button class="filter-chip ${state.contractFilter===v?'active':''}" data-action="contractFilter" data-value="${v}">${t}</button>`).join('')}</div><div class="stack" id="contract-items">${contractItems()}</div><div class="mt">${button('发起新的合同审核','nav','plus','block','data-page="audit"')}</div><p class="note">科研合作协议为提供的脱敏图片样本；其余为合成展示条目。</p>`;
  }
  function libraryItems() {
    if (state.libraryTab==='risk') {
      const rows = state.rules.filter(r=>(r.name+r.category+r.keywords).includes(state.librarySearch));
      return rows.length ? rows.map(r=>`<article class="card rule-card"><div class="between"><span class="rule-category">${e(r.category)} · ${e(r.id.toUpperCase())}</span><button class="switch" role="switch" aria-label="启用${e(r.name)}" aria-checked="${r.enabled}" data-action="toggleRule" data-id="${e(r.id)}"></button></div><h3>${e(r.name)}</h3><p>${e(r.description)}</p><div class="between">${pill(levelLabel(r.level),r.level)}<button class="text-btn" data-action="ruleDetail" data-id="${e(r.id)}">规则详情${icon('right')}</button></div></article>`).join('') : `<div class="empty">没有匹配的规则</div>`;
    }
    const rows = D.standards.filter(s=>(s.name+s.category+s.text).includes(state.librarySearch));
    return rows.length ? rows.map(s=>`<button class="card rule-card" data-action="standardDetail" data-id="${s.id}"><div class="rule-category">${e(s.category)} · 合作协议</div><div class="between"><h3>${e(s.name)}</h3>${icon('right')}</div><p>${e(s.text)}</p>${pill('企业条款','outline')}</button>`).join('') : `<div class="empty">没有匹配的标准条款</div>`;
  }
  function libraries() {
    return heading('企业规则与标准','让经验沉淀为标准，让审核有据可依。','RULES & STANDARDS')+
      `<div class="library-tabs" role="tablist" aria-label="规则库类型"><button role="tab" aria-selected="${state.libraryTab==='risk'}" class="${state.libraryTab==='risk'?'active':''}" data-action="libraryTab" data-tab="risk">风险规则库</button><button role="tab" aria-selected="${state.libraryTab==='standard'}" class="${state.libraryTab==='standard'?'active':''}" data-action="libraryTab" data-tab="standard">标准条款库</button></div><div class="between"><small class="muted" id="library-count">${state.libraryTab==='risk'?state.rules.length:D.standards.length}条规则配置</small>${state.libraryTab==='risk'?`<button class="text-btn" data-action="addRule">${icon('plus')}新增规则</button>`:pill('企业规范','outline')}</div><div class="searchbox">${icon('search')}<label class="sr-only" for="library-search">搜索规则或条款</label><input id="library-search" type="search" placeholder="搜索名称、关键词或分类" value="${e(state.librarySearch)}"></div><div class="stack" id="library-items">${libraryItems()}</div><p class="note">未连接服务器时，配置保存在本机，不会提交至服务器；现有报告保持不变。</p>`;
  }
  function citation(page, label, risk='') { return {page,label,risk}; }
  function chatMessages() {
    return state.messages.map(m=>`<article class="chat-message ${m.role}"><div class="speaker">${m.role==='user'?'你':icon('ai')+'合同助手 '+''}</div><div class="chat-bubble">${e(m.content)}</div>${(m.citations||[]).map(c=>`<button class="chat-citation" data-action="preview" data-page="${c.page}" data-risk="${c.risk||''}">${icon('pin')}${e(c.label)}</button>`).join('')}${m.revision?`<div class="revision"><strong>合同原条款</strong><div class="revision-original">${e(m.revision.original)}</div><strong class="green">建议替换条款</strong><div class="revision-suggested">${e(m.revision.suggested)}</div><p>${e(m.revision.reason)}</p>${button('复制建议条款','copyDraft','copy','ghost small',`data-message="${m.id}"`)}<p class="note">建议稿未覆盖合同，采用前需各方确认。</p></div>`:''}</article>`).join('');
  }
  function chat() {
    return `<div class="page-heading between"><div><span class="eyebrow">YOUR CONTRACT COPILOT</span><h1>AI 合同助手</h1><p>围绕原文提问，在对话中完善条款。</p></div><button class="icon-btn" data-action="newChat" aria-label="新建对话">${icon('plus')}</button></div><div class="chat-scope">${icon('file')}<div class="grow"><h3>科研项目合作协议</h3><small>当前合同 · 4页脱敏图片</small></div></div>${state.messages.length ? chatMessages() : `<div class="chat-welcome"><div class="ai-orb">${icon('ai')}</div><h2>从原文出发，进一步询问</h2><p>问清合同细节，理解风险原因，<br>或直接生成条款修改建议。</p></div>${['这份合同有哪些主要风险？','项目经费如何分配？','知识产权条款应该如何修改？','将知识产权条款改为五方共同所有'].map(q=>`<button class="quick-question" data-action="quickChat" data-question="${e(q)}">${e(q)}${icon('right')}</button>`).join('')}`}${state.typing?`<div class="chat-message"><div class="speaker">合同助手</div><div class="chat-bubble typing"><i></i><i></i><i></i><span style="margin-left:6px">正在整理相关内容</span></div></div>`:''}`;
  }
  function composer() {
    return `<div class="chat-composer"><form id="chat-form"><label class="sr-only" for="chat-input">合同助手问题</label><textarea id="chat-input" rows="1" maxlength="1000" placeholder="询问合同，或描述想修改的条款…"></textarea><button class="btn" type="submit" aria-label="发送问题" ${state.typing?'disabled':''}>${icon('send')}</button></form><small>建议稿不会覆盖原合同</small></div>`;
  }
  function render() {
    const pages={home,audit,contracts,libraries,chat,result};
    const connected=window.MobileConnected;
    const pageContent=connected?.renderPage(state.page);
    document.getElementById('app').innerHTML = (connected?.header() || header())+`<main id="main" class="${state.page==='chat'?'chat-page':''}">${pageContent ?? pages[state.page]()}</main>`+(state.page==='chat'?(connected?.composer() ?? composer()):'')+nav();
  }
  function navigate(page) {
    if (!['home','audit','contracts','libraries','chat','result'].includes(page)) return;
    if (state.page !== page) { state.history.push(state.page); state.page=page; }
    render(); window.scrollTo(0,0);
  }
  function toast(text) {
    clearTimeout(toastTimer);
    document.getElementById('toast').innerHTML=`<div class="toast">${e(text)}</div>`;
    toastTimer=setTimeout(()=>{document.getElementById('toast').innerHTML='';},2600);
  }
  function closeOverlay() {
    state.overlay=null; state.viewer=null;
    document.getElementById('overlay').innerHTML='';
    document.body.style.overflow='';
    if (previousFocus?.isConnected) previousFocus.focus({preventScroll:true});
  }
  function sheet(title, content, cls='') {
    previousFocus=document.activeElement;
    state.overlay=title;
    document.body.style.overflow='hidden';
    document.getElementById('overlay').innerHTML=`<div class="overlay-backdrop"><section class="sheet ${cls}" role="dialog" aria-modal="true" aria-labelledby="sheet-title"><div class="sheet-handle"></div><header class="sheet-header"><h2 id="sheet-title">${e(title)}</h2><button class="icon-btn plain" aria-label="关闭弹窗" data-action="close">${icon('close')}</button></header><div class="sheet-content">${content}</div></section></div>`;
    document.querySelector('.sheet-header button')?.focus({preventScroll:true});
  }
  function viewer(page=1, risk='') {
    const n=Math.min(4,Math.max(1,Number(page)||1));
    const finding=D.risks.find(r=>r.id===risk);
    previousFocus=state.viewer ? previousFocus : document.activeElement;
    state.viewer={page:n,risk,zoom:state.viewer?.zoom||false}; state.overlay='viewer'; document.body.style.overflow='hidden';
    document.getElementById('overlay').innerHTML=`<div class="overlay-backdrop"><section class="sheet viewer-sheet" role="dialog" aria-modal="true" aria-labelledby="sheet-title"><header class="sheet-header"><button class="icon-btn plain" data-action="close" aria-label="关闭合同原件">${icon('back')}</button><div class="grow"><h2 id="sheet-title">合同原件</h2><small class="muted">a${D.sampleOrder?.[n-1] || n}.jpg · ${imageTitles[(D.sampleOrder?.[n-1] || n)-1]}</small></div><button class="icon-btn plain" data-action="zoom" aria-label="${state.viewer.zoom?'缩小':'放大'}原件">${icon('zoom')}</button></header><div class="viewer-body ${state.viewer.zoom?'zoomed':''}"><div class="document-page"><img src="${pageImage(n)}" alt="科研项目合作协议第${n}页脱敏原件">${finding&&finding.page===n?`<div class="document-highlight" style="left:${finding.box[0]}%;top:${finding.box[1]}%;width:${finding.box[2]}%;height:${finding.box[3]}%"><span>${e(finding.name)} · 示意定位</span></div>`:''}</div></div><div class="viewer-caption">${finding&&finding.page===n?e(finding.quote):'原件为项目提供的脱敏图片，按本次确认的顺序显示。'}</div><footer class="viewer-footer"><button class="icon-btn small" data-action="viewerPage" data-delta="-1" aria-label="上一页" ${n===1?'disabled':''}>${icon('back')}</button><span>第 <strong>${n}</strong> / 4 页</span><button class="icon-btn small" data-action="viewerPage" data-delta="1" aria-label="下一页" ${n===4?'disabled':''}>${icon('right')}</button></footer></section></div>`;
  }
  function report() {
    sheet('审核报告',`<div class="report-paper"><div class="report-header">CONTRACTMIND · REVIEW REPORT</div><h2>科研项目合作协议<br>智能审核报告</h2><p class="muted">科研合作协议 · 4页图片</p><div class="flex wrap">${pill('风险评分 82','HIGH')}${pill('8项风险','outline')}</div><h3>综合审核意见</h3><p>${e(D.summary)}</p><h3>关键要素</h3>${D.elements.map(([k,v])=>`<p><strong>${e(k)}：</strong>${e(v)}</p>`).join('')}<h3>风险与修改建议</h3>${D.risks.map((r,i)=>`<div class="report-risk"><strong>${i+1}. ${e(r.name)}（${levelLabel(r.level)}）</strong><p>依据：第${r.page}页，${e(r.clause)}。原文：${e(r.quote)}</p><p>原因：${e(r.reason)}</p><p>建议：${e(r.suggestion)}</p></div>`).join('')}<p class="report-disclaimer">本报告使用应用内置参考资料，未发起本次模型审核，仅用于说明审核思路，不构成法律意见。签章辅助定位不涉及真伪鉴定。</p></div><div class="actions report-actions">${button('保存为PDF / 打印','print','print','block')}</div><p class="note report-actions">在安卓系统打印界面中选择“另存为PDF”；文件保存由系统完成。</p>`);
  }
  function about() { window.MobileConnected?.handleClick({dataset:{action:'settings'}}); }
  function startReview() {
    if (state.order.join(',')!=='1,2,3,4') { toast('请先将页序恢复为 a1 → a4'); return; }
    if (state.running) return;
    state.running=true;state.progress=0;render();
    let tick=0; const steps=[13,29,47,66,84,100];
    clearInterval(reviewTimer);
    reviewTimer=setInterval(()=>{
      state.progress=steps[tick++];
      if (state.progress===100) {
        clearInterval(reviewTimer);state.running=false;state.resultTab='risks';state.riskFilter='ALL';state.expanded=new Set(['ip']);
        store('reviewed',true);navigate('result');toast('审核流程已完成，可查看报告');
      } else if (state.page==='audit') render();
    },850);
  }
  function ruleDetail(id) {
    const r=state.rules.find(r=>r.id===id);if(!r)return;
    sheet('风险规则详情',`<div class="flex wrap">${pill(e(r.category),'outline')}${pill(levelLabel(r.level),r.level)}${pill(r.enabled?'已启用':'已停用',r.enabled?'info':'outline')}</div><h3>${e(r.name)}</h3><p>${e(r.description)}</p><h3>匹配关键词</h3><div class="evidence">${e(r.keywords)}</div><h3>处理建议</h3><p>${e(D.risks.find(x=>x.id===r.risk)?.suggestion||'结合具体合同、企业制度与原文证据人工复核。')}</p>${r.risk?button('查看相关风险','showMatched','pin','block',`data-risk="${r.risk}"`):note('这是一条规则能力示例，科研合作协议未列出该项风险。')}<p class="note">开关仅调整本机展示，不重新运行分析。</p>`);
  }
  function addRule() {
    sheet('新增风险规则',`<form id="rule-form"><label for="rule-name">规则名称</label><input id="rule-name" maxlength="80" required placeholder="例如：成果交付清单待明确"><label for="rule-level">风险等级</label><select id="rule-level"><option value="HIGH">高风险</option><option value="MEDIUM" selected>中风险</option><option value="LOW">低风险</option></select><label for="rule-description">规则说明</label><textarea id="rule-description" maxlength="500" required placeholder="描述需要关注的合同约定"></textarea><p class="note">仅保存在手机本机，不写入服务器或改变现有审核结果。</p><p class="field-error" id="rule-error" role="alert"></p><button type="submit" class="btn block">保存规则</button></form>`);
  }
  function answer(question) {
    const cites=(...rows)=>rows;
    const ip=D.risks[0];
    const wantsDraft=/(将|改为|改成|直接|补充|再|共同所有)/.test(question);
    if (/(知识产权|成果归属|共同所有|许可|上一版|这版|保留其他|再加)/.test(question) && wantsDraft) {
      let suggested='合作前各方已拥有的知识产权仍归原权利人所有。本项目合作形成的新增科研成果及相应知识产权由五方共同享有，具体权利行使、费用承担及转化收益分配由五方书面确认。对外许可、转让应经五方书面同意。';
      let reason='以“五方共同所有”的修改方案为基础，区分已有权利与新增成果，并明确需共同确认的事项。';
      if (state.lastDraft && /(再|这版|上一版|保留其他)/.test(question)) {
        suggested=state.lastDraft.replace('对外许可、转让应经五方书面同意。','未经其他各方书面同意，任何一方不得单独对外许可或转让合作成果及相应知识产权。');
        reason='在上一版草稿上补充对外许可与转让的书面同意要求，保留共同所有及既有权利安排。';
      }
      state.lastDraft=suggested;
      return {content:'已展示知识产权条款的建议稿。原协议采用“由五方另行约定”的表述，以下为五方共同所有的修改建议。\n\n这是一份供各方协商确认的建议稿，原合同尚未修改。', citations:cites(citation(4,'第四条 · 知识产权','ip')), revision:{original:ip.quote,suggested,reason}};
    }
    if (/(责任上限|违约|20%|25%)/.test(question)) return {content:'当前四页样本未明确统一合同总金额，也未见独立的违约责任条款，不能把建议冒充为对原条款的替换。\n\n如果要新增责任上限，应先确认计算基数是项目经费总额，还是各方实际承担的经费份额，再协商责任范围与例外。\n\n当前合同可进一步查看“将知识产权条款改为五方共同所有”的完整改写流程。', citations:cites(citation(3,'第三条 · 经费使用','fund'))};
    if (/(经费|资金|分配|比例|投入)/.test(question)) return {content:'合同第三条约定，财政下达经费由五方使用：\n\n甲方：40%\n乙方一：10%\n乙方二：15%\n乙方三：15%\n乙方四：20%\n合计：100%。\n\n甲方与乙方四另有不低于财政资助经费1:1的自筹安排。配套经费的基数、到位时间、凭证与核验程序仍建议书面细化。当前样本未明确统一合同总金额。', citations:cites(citation(3,'第三条 · 经费使用','fund'))};
    if (/(知识产权|成果|专利)/.test(question)) return {content:'原合同第四条将科研成果和知识产权留待“五方另行约定”。\n\n建议分四项完善：\n1. 既有知识产权仍归原权利人。\n2. 明确新增成果的归属和使用权。\n3. 约定申请、维护费用及转化收益分配。\n4. 明确对外许可、转让的共同确认程序。\n\n可以继续输入：“将知识产权条款改为五方共同所有”，查看完整建议稿。', citations:cites(citation(4,'第四条 · 原文依据','ip'))};
    if (/(争议|诉讼|仲裁|法院)/.test(question)) return {content:'第五条写明：“本协议未尽事宜，由五方友好协商解决。”\n\n已有协商安排，但协商不成后的仲裁或诉讼路径待明确。建议各方结合合作背景书面确定解决方式及适当的机构或管辖安排，不擅自指定具体机构。', citations:cites(citation(4,'第五条 · 其他说明','dispute'))};
    if (/(数据|病例|保密|隐私)/.test(question)) return {content:'第二条涉及临床研究病例收集与统计分析，说明合作包含研究数据使用。\n\n当前四页样本未见专门的数据保护条款，建议明确数据清单、合法使用依据、访问范围、去标识化及退出后的数据处置。\n\n这是缺失提示，不代表已经发生数据泄露，也不替代合规审查。', citations:cites(citation(2,'第二条 · 病例与数据','data'))};
    if (/(印章|签名|签章|盖章|真伪)/.test(question)) return {content:'第4页可见红色印章、手写签名及日期信息。\n\n样本可以高亮相关区域，但不能判定印章或签名真实性。协议要求五方代表签字，完整性需要结合全部签署材料逐方核验，不能仅凭当前四页认定全部已签或全部缺失。', citations:cites(citation(4,'第4页 · 签署区域','seal'))};
    if (/(主体|甲方|乙方|谁|签署日期|期限|生效)/.test(question)) return {content:'协议由甲方（名称已脱敏）和四家合作单位共同订立。第二条分配了五方研究、病例收集、数据分析和平台研发任务。\n\n第五条约定：经五方代表签字后生效，项目完成后自行失效。“项目完成”的验收标准需要进一步明确。\n\n第4页仅展示部分手写签署日期，本样本不据此推断五方统一签署日期。', citations:cites(citation(1,'第1页 · 合作主体'),citation(4,'第五条 · 生效条件','term'))};
    if (/(风险|问题|建议|修改|注意)/.test(question)) return {content:'当前参考报告列出8项风险：3项高风险、4项中风险、1项低风险。\n\n优先关注：\n1. 知识产权由五方另行约定，权利范围未细化。\n2. 临床研究数据的使用与保护安排不足。\n3. 配套经费的计算基数和到位节点待明确。\n\n另需完善争议路径、完成标准、验收与退出机制，并人工复核签署材料。\n\n可以继续问“项目经费如何分配”或“知识产权条款应该如何修改”。', citations:cites(citation(4,'第四条 · 知识产权','ip'),citation(3,'第三条 · 经费安排','fund'))};
    return {content:'当前对话围绕科研项目合作协议展开。\n\n可以询问：合作主体、经费分配、知识产权、数据保护、争议解决、履行期限或印章签名；也可体验知识产权条款的改写与继续修改。\n\n对于样本未提供的信息，样本不会猜测具体事实。', citations:[]};
  }
  function sendChat(question) {
    const q=String(question||'').trim().slice(0,1000);
    if (!q||state.typing) return;
    const drafted=document.getElementById('chat-input')?.value||'';
    state.messages.push({id:Date.now(),role:'user',content:q});
    state.typing=true;render();scrollChat();
    clearTimeout(chatTimer);
    chatTimer=setTimeout(()=>{
      const inputValue=document.getElementById('chat-input')?.value||'';
      const reply=answer(q);
      state.messages.push({id:Date.now()+1,role:'assistant',...reply});
      state.typing=false;
      if (state.page==='chat') {
        render();
        const input=document.getElementById('chat-input');
        if(input && inputValue && inputValue!==drafted) input.value=inputValue;
        scrollChat();
      }
    },850);
  }
  function scrollChat() { setTimeout(()=>window.scrollTo({top:document.documentElement.scrollHeight,behavior:matchMedia('(prefers-reduced-motion: reduce)').matches?'auto':'smooth'}),30); }
  async function copy(text) {
    if (navigator.userAgent.includes('ContractMindDemo/')) {
      location.href='contractmind://copy?text='+encodeURIComponent(text);
      return;
    }
    let copied=false;
    try { if (navigator.clipboard?.writeText) { await navigator.clipboard.writeText(text); copied=true; } } catch { /* Fall back to the selection API. */ }
    try {
      if (!copied) {
        const input=document.createElement('textarea');input.value=text;input.style.position='fixed';input.style.left='-10000px';document.body.appendChild(input);input.select();
        const ok=document.execCommand('copy');input.remove();if(!ok)throw new Error('Clipboard unavailable');
      }
      toast('建议条款已复制');
    } catch { toast('当前环境不支持复制，请长按建议文字选择复制'); }
  }
  function back() {
    if (state.overlay) {closeOverlay();return true;}
    const focused=document.activeElement;
    if (focused && ['INPUT','TEXTAREA'].includes(focused.tagName)) {focused.blur();return true;}
    const previous=state.history.pop();
    if (previous) {state.page=previous;render();window.scrollTo(0,0);return true;}
    if (state.page!=='home'){state.page='home';render();window.scrollTo(0,0);return true;}
    return false;
  }
  document.addEventListener('click',event=>{
    if(event.target.classList?.contains('overlay-backdrop')){closeOverlay();return;}
    const el=event.target.closest('[data-action]');if(!el||el.disabled)return;
    const a=el.dataset.action, id=el.dataset.id;
    if(window.MobileConnected?.handleClick(el,event)) return;
    if(a==='nav')navigate(el.dataset.page);
    if(a==='about')about();
    if(a==='close')closeOverlay();
    if(a==='selectSample'){state.selected=true;state.order=[1,2,3,4];render();}
    if(a==='restoreOrder'){state.order=[1,2,3,4];render();toast('已恢复 a1 → a2 → a3 → a4');}
    if(a==='movePage'){const i=Number(el.dataset.index),j=i+Number(el.dataset.direction);if(j>=0&&j<4){[state.order[i],state.order[j]]=[state.order[j],state.order[i]];render();}}
    if(a==='startReview')startReview();
    if(a==='preview')viewer(el.dataset.page,el.dataset.risk);
    if(a==='viewerPage'&&state.viewer)viewer(state.viewer.page+Number(el.dataset.delta),state.viewer.risk);
    if(a==='zoom'&&state.viewer){state.viewer.zoom=!state.viewer.zoom;viewer(state.viewer.page,state.viewer.risk);}
    if(a==='contract'){
      if(id==='a'){state.resultTab='risks';navigate('result');}
      else{const c=D.contracts.find(c=>c.id===id);sheet(c.name,`<div class="flex wrap">${pill(c.type,'outline')}${pill(c.status)}</div><p>这是用于展示合同分类、状态和筛选交互的合成条目。完整的证据与审核流程使用科研合作协议 a1～a4 样本。</p>${button('查看科研合作协议','openMainSample','file','block') }`);}
    }
    if(a==='openMainSample'){closeOverlay();navigate('result');}
    if(a==='resultTab'){state.resultTab=el.dataset.tab;render();}
    if(a==='riskFilter'){state.riskFilter=el.dataset.value;render();}
    if(a==='expandRisk'){state.expanded.has(id)?state.expanded.delete(id):state.expanded.add(id);render();requestAnimationFrame(()=>document.querySelector(`[data-action="expandRisk"][data-id="${id}"]`)?.scrollIntoView({block:'nearest',behavior:'smooth'}));}
    if(a==='expandComparison'){state.comparisonExpanded.has(id)?state.comparisonExpanded.delete(id):state.comparisonExpanded.add(id);render();}
    if(a==='contractFilter'){state.contractFilter=el.dataset.value;render();}
    if(a==='libraryTab'){state.libraryTab=el.dataset.tab;state.librarySearch='';render();}
    if(a==='toggleRule'){const r=state.rules.find(r=>r.id===id);if(r){r.enabled=!r.enabled;store('rules',state.rules);el.setAttribute('aria-checked',String(r.enabled));toast('仅更新本机样本配置');}}
    if(a==='ruleDetail')ruleDetail(id);
    if(a==='standardDetail'){const s=D.standards.find(s=>s.id===id);sheet('企业标准条款',`${pill(e(s.category),'outline')}<h3>${e(s.name)}</h3><div class="evidence">${e(s.text)}</div><h3>样本比对</h3><p>${e(s.difference)}</p>${button('查看标准条款比对','openComparison','library','block')}`);}
    if(a==='openComparison'){closeOverlay();state.resultTab='standards';navigate('result');}
    if(a==='showMatched'){closeOverlay();state.resultTab='risks';state.riskFilter='ALL';state.expanded=new Set([el.dataset.risk]);navigate('result');setTimeout(()=>document.querySelector(`[data-action="expandRisk"][data-id="${el.dataset.risk}"]`)?.scrollIntoView({block:'center'}),30);}
    if(a==='addRule'){if(state.rules.length>=30)toast('样本版本最多保存30条规则');else addRule();}
    if(a==='report')report();
    if(a==='print'){if(navigator.userAgent.includes('ContractMindDemo/'))location.href='contractmind://print';else window.print();}
    if(a==='askRisk'){const r=D.risks.find(r=>r.id===id);navigate('chat');sendChat(`解释${r.name}，并给出修改建议`);}
    if(a==='quickChat')sendChat(el.dataset.question);
    if(a==='newChat'){if(state.typing){toast('请等待当前回复完成');return;}state.messages=[];state.lastDraft=null;render();toast('已新建对话');}
    if(a==='copyDraft'){const m=state.messages.find(m=>m.id===Number(el.dataset.message));if(m?.revision)copy(m.revision.suggested);}
    if(a==='confirmReset')sheet('重置样本',`<p>清除本机新增规则与对话状态，恢复默认样本数据。不会修改正式项目或原始合同文件。</p>${button('确认重置','reset','refresh','block')}`);
    if(a==='reset'){clearInterval(reviewTimer);clearTimeout(chatTimer);state.running=false;state.typing=false;state.selected=false;state.order=[1,2,3,4];state.rules=initialRules();state.messages=[];state.lastDraft=null;state.history=[];state.librarySearch='';store('rules',state.rules);store('reviewed',false);closeOverlay();state.page='home';render();window.scrollTo(0,0);toast('样本状态已重置');}
  });
  document.addEventListener('input',event=>{
    if(event.target.id==='contract-search'){state.contractSearch=event.target.value;document.getElementById('contract-items').innerHTML=contractItems();}
    if(event.target.id==='library-search'){state.librarySearch=event.target.value;document.getElementById('library-items').innerHTML=libraryItems();}
  });
  document.addEventListener('submit',event=>{
    if(event.target.id==='chat-form'){event.preventDefault();sendChat(document.getElementById('chat-input').value);}
    if(event.target.id==='rule-form'){
      event.preventDefault();
      const name=document.getElementById('rule-name').value.trim(),description=document.getElementById('rule-description').value.trim();
      if(!name||!description){document.getElementById('rule-error').textContent='请填写规则名称和说明。';return;}
      state.rules.unshift({id:'user-'+Date.now(),name,description,category:'自定义规则',level:document.getElementById('rule-level').value,keywords:'自定义配置',enabled:true,risk:null});
      store('rules',state.rules);closeOverlay();render();toast('规则已保存到本机');
    }
  });
  document.addEventListener('keydown',event=>{
    if(event.key==='Escape'&&state.overlay){event.preventDefault();closeOverlay();return;}
    if(event.key==='Tab'&&state.overlay){
      const focusable=[...document.querySelectorAll('.sheet button:not(:disabled),.sheet input,.sheet textarea,.sheet select')];
      const first=focusable[0],last=focusable[focusable.length-1];
      if(event.shiftKey&&document.activeElement===first){event.preventDefault();last?.focus();}
      else if(!event.shiftKey&&document.activeElement===last){event.preventDefault();first?.focus();}
    }
    if(event.target.id==='chat-input'&&event.key==='Enter'&&(event.ctrlKey||event.metaKey)){event.preventDefault();sendChat(event.target.value);}
  });
  window.ContractMindDemo={back,copied:()=>toast('建议条款已复制')};
  window.ContractMindUi={state,e,icon,pill,note,button,heading,sectionHeading,fileIcon,render,navigate,sheet,closeOverlay,toast,contractCard,riskCard,getData:()=>D,setData:value=>{D=value;}};
  render();
})();
