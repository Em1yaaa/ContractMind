(() => {
  const U=window.ContractMindUi, A=window.ContractMindApi, S=U.state;
  const {e,icon,pill,note,button,heading,sectionHeading}=U;
  const fixture=JSON.parse(JSON.stringify(window.DemoData));
  const C={files:[],selection:'sample',fast:false,progress:0,clock:0,started:0,timer:null,
    task:null,uploading:false,error:'',stats:null,contracts:[],rules:[],standards:[],
    active:null,sampleChosen:false,resultMode:'sample',tab:'risks',riskFilter:'ALL',expanded:new Set(),
    messages:[],session:null,typing:false,chatLoaded:null,images:new Map(),page:1,library:'risk',
    loading:false,selectionVersion:0};
  const collator=new Intl.Collator('zh-CN',{numeric:true,sensitivity:'base'});
  const labels={HIGH:'高风险',MEDIUM:'中风险',LOW:'低风险',COMPLETED:'已审核',UPLOADED:'待审核',FAILED:'审核失败',PARSING:'审核中',ANALYZING:'审核中',PARSED:'审核中',COOPERATION:'合作协议',PURCHASE:'采购合同',SALES:'销售合同',NDA:'保密协议',TECH_SERVICE:'技术服务',OTHER:'其他合同',MISSING:'缺失',PARTIAL_MATCH:'部分匹配',DEVIATION:'存在差异',MATCH:'一致'};
  const fmt=s=>String(s||'').replaceAll('离线演示','参考结果').replaceAll('演示','参考');
  const formatTime=s=>String(Math.floor(s/60)).padStart(2,'0')+':'+String(Math.floor(s%60)).padStart(2,'0');
  const modelName=()=>A.provider==='qwen'?'千问 3.8':A.provider==='mock'?'Mock':'本地大模型';
  const sampleStatus=()=>'';
  function busyError(error){C.error=error.message||'请求失败';U.toast(C.error);U.render();if(error.status===401)settings('登录已失效，请重新登录。');}
  function header(){return `<header class="topbar"><div class="brand"><div class="brand-mark">${icon('shield')}</div><div><div class="brand-name">ContractMind</div><div class="brand-sub">SMART CONTRACT REVIEW</div></div></div><button class="demo-badge model-badge" data-action="models" aria-label="选择审核模型">${icon('ai')}${modelName()}${icon('down')}</button><button class="icon-btn small plain" data-action="settings" aria-label="服务器与账号">${icon('rule')}</button></header>`;}
  function settings(message='') {
    U.sheet('服务器与账号',`${message?note(e(message)):''}<form id="server-login-form"><label for="server-url">服务器地址</label><input id="server-url" type="url" required value="${e(A.server)}" ${A.user?'readonly':''} autocapitalize="off" spellcheck="false"><p class="note">使用校园网服务器地址及端口；手机需要能访问该地址。</p>${A.user?`<div class="status-summary">已登录：${e(A.user.display_name||A.user.username)} · ${A.user.role==='ADMIN'?'管理员':'审核员'}</div><div class="actions">${button('刷新数据','refreshServer','refresh','secondary')}${button('退出登录','logout','','ghost')}</div>`:`<label for="server-username">账号</label><input id="server-username" autocomplete="username" required maxlength="80" placeholder="现有系统账号"><label for="server-password">密码</label><input id="server-password" type="password" autocomplete="current-password" required maxlength="200"><button class="btn block mt" id="login-button" type="submit">连接并登录</button>`}<div class="field-error" id="server-error" role="alert"></div>${A.user?'':'<p class="note">账号密码仅用于本次登录，访问令牌不会写入安装包或持久化保存。</p>'}</form><h3>参考资料</h3><p>未连接服务器时，可以浏览应用内置的参考资料。相关报告和问答来自随包内容，不是本次模型调用产生的结果。自行上传的文件需要连接服务器进行审核。</p>${button('查看科研合作协议','chooseSample','file','ghost block')}<p class="note">连接服务器后可查看真实任务与模型返回；本机参考资料仅用于说明审核流程。</p>`);
  }
  function models(){U.sheet('审核模型',`<p>所选模型用于接下来发起的真实审核与合同问答，已提交任务保留原模型。</p>${[['local','本地大模型','自托管 Qwen 服务'],['qwen','千问 3.8','云端 Qwen 服务']].map(([id,title,sub])=>{
    const profile=A.profiles.find(p=>p.id===id),disabled=A.user&&profile&&!profile.configured;
    return `<button class="sample-choose" data-action="setModel" data-provider="${id}" ${disabled?'disabled':''}><span class="file-icon">${icon('ai')}</span><span class="grow"><strong>${title}</strong><small>${e(profile?.model||sub)}</small></span>${A.provider===id?icon('checkCircle'):icon('right')}</button>`;
  }).join('')}<p class="note">API密钥由服务器管理。</p>`);}
  function picker(){return '<input id="user-contract-files" class="sr-only" type="file" accept=".pdf,.docx,.jpg,.jpeg,.png,application/pdf,image/jpeg,image/png" multiple aria-label="上传合同文件">';}
  function uploader() {
    const stages=['解析合同与文字识别','合同分类与要素抽取','风险识别与企业标准比对','综合意见与报告生成'];
    if(C.fast||C.uploading||C.task) {
      const p=C.fast?C.progress:(C.task?.progress||0);
      const index=Math.min(3,Math.floor(p/25));
      const failed=C.task?.status==='FAILED';
      return heading('合同智能审核','从合同原文到可解释的风险结论。','AI CONTRACT REVIEW')+
        `<div class="card review-progress ${C.fast?'fast-forward':''}"><div class="between"><span class="pill info">${C.fast?'流程回放':modelName()}</span>${C.fast?sampleStatus():pill('服务器任务','outline')}</div><div class="scanner"><img src="contracts/a1.jpg" alt="合同解析示意"></div><h2 class="progress-title">${failed?'审核未完成':C.uploading?'正在上传合同':'正在审核合同'}</h2><p class="muted" style="text-align:center;font-size:12px">${C.fast?'加速呈现完整审核过程':e(fmt(C.task?.stage_description||'文件上传后将使用所选模型审核'))}</p>${C.fast?`<div class="fast-clock"><span>流程时间</span><strong>${formatTime(C.clock)}</strong></div><div class="speed-trails"><i></i><i></i><i></i></div>`:''}<div class="progress-track"><div class="progress-fill" style="width:${p}%"></div></div><div class="between muted" style="font-size:12px"><span>${C.fast?'四页科研合作协议':'以服务器提交进度为准'}</span><span>${p}%</span></div><div class="mt">${stages.map((t,i)=>`<div class="progress-item ${i<index?'done':i===index?'running':''}">${icon(i<index?'checkCircle':i===index?'refresh':'clock',i===index?'spin':'')}${t}<small>${i<index?'已完成':i===index?'处理中':'等待'}</small></div>`).join('')}</div>${failed?note(e(fmt(C.task.error_message||'请重试或检查模型服务。')),true):''}</div>${C.error?`<p class="field-error" role="alert">${e(C.error)}</p>`:''}${failed?button('返回文件选择','backToSelection','back','ghost block mt'):''}`;
    }
    const selected=S.selected;
    let contents=heading('合同智能审核','上传文档或合同照片，开始智能审核。','AI CONTRACT REVIEW')+picker();
    if(!selected)return contents+`<div class="upload-zone">${icon('upload')}<h2>上传一份，洞察全局</h2><p>文档、扫描件或多张合同照片<br>按当前选择顺序提交审核</p>${button('上传合同','pickContract','upload')}<div class="formats"><span>PDF</span><span>DOCX</span><span>JPG / PNG 多图</span></div></div><button class="sample-choose" data-action="chooseSample"><img src="contracts/a1.jpg" alt="科研合作协议首页"><span class="grow"><strong>科研项目合作协议</strong><small>合作协议 · 4页图片</small></span>${icon('right')}</button><p class="note">可上传自己的合同，也可选择现有样本查看完整流程。多张照片支持按名称排序和手动调整。</p>`;
    const sample=C.selection==='sample';
    const rows=sample?S.order.map(n=>({name:`a${n}.jpg`,url:`contracts/a${n}.jpg`,sub:['项目与合作主体','责任与研究任务','经费分配与投入','知识产权与签署'][n-1]})):C.files;
    return contents+`<div class="between mb"><div><h2>确认文件顺序</h2><p class="muted" style="font-size:12px">${rows.length}个文件 · ${sample?'合同图片':'本机文件'}</p></div><button class="text-btn" data-action="sortNames">${icon('refresh')}按名称排序</button></div><div class="card" style="padding:4px 15px">${rows.map((f,i)=>`<div class="page-row" data-testid="ordered-page"><div class="page-thumb">${f.url?`<img src="${f.url}" alt="${e(f.name)}预览">`:icon('file')}<span class="page-number">${i+1}</span></div><div class="grow"><strong>${e(f.name)}</strong><small>${e(f.sub||'文件待提交')}</small></div><div class="row-controls"><button class="icon-btn small" data-action="moveSelected" data-index="${i}" data-delta="-1" aria-label="将第${i+1}个文件上移" ${i===0?'disabled':''}>${icon('up')}</button><button class="icon-btn small" data-action="moveSelected" data-index="${i}" data-delta="1" aria-label="将第${i+1}个文件下移" ${i===rows.length-1?'disabled':''}>${icon('down')}</button></div></div>`).join('')}</div><div class="actions">${button('更换文件','pickContract','upload','ghost')}${button('开始审核','startSelected','ai','','id="start-review"')}</div>${sample?`<p class="note">请确认文件顺序后开始审核。</p>`:`<p class="note">文件仅在点击“开始审核”后上传至已连接的服务器，不会自动替换成样本结果。</p>`}${C.error?`<div class="field-error" role="alert">${e(C.error)}</div>`:''}`;
  }
  function loadSample() {
    C.resultMode='sample';C.sampleChosen=true;C.active=null;C.messages=[];C.session=null;C.error='';C.task=null;
    const next=JSON.parse(JSON.stringify(fixture)),order=[...S.order];
    const page=p=>order.indexOf(p)+1;
    next.risks.forEach(r=>r.page=page(r.page));next.elements.forEach(r=>r[2]=page(r[2]));next.standards.forEach(r=>r.page=page(r.page));
    next.sampleOrder=order;U.setData(next);
  }
  function fastReview(){
    if(C.fast)return;
    C.error='';C.fast=true;C.progress=0;C.clock=0;C.task=null;C.started=performance.now();
    const reduced=matchMedia('(prefers-reduced-motion: reduce)').matches;
    C.timer=setInterval(()=>{
      const ratio=Math.min(1,(performance.now()-C.started)/10000);
      C.progress=Math.floor(ratio*100);C.clock=Math.floor(ratio*240);
      if(ratio>=1){clearInterval(C.timer);C.fast=false;loadSample();S.resultTab='risks';S.riskFilter='ALL';S.expanded=new Set(['ip']);U.navigate('result');}
      else if(S.page==='audit'){
        // Update text and progress without rebuilding the scanner on each tick.
        const fill=document.querySelector('.progress-fill'),clock=document.querySelector('.fast-clock strong');
        if(fill)fill.style.width=C.progress+'%';if(clock)clock.textContent=formatTime(C.clock);
        const percent=document.querySelector('.review-progress .between.muted span:last-child');if(percent)percent.textContent=C.progress+'%';
        document.querySelectorAll('.progress-item').forEach((el,i)=>{const current=Math.min(3,Math.floor(C.progress/25));if(el.dataset.current===String(current))return;el.dataset.current=String(current);el.className='progress-item '+(i<current?'done':i===current?'running':'');el.innerHTML=icon(i<current?'checkCircle':i===current?'refresh':'clock',i===current&&!reduced?'spin':'')+stagesText(i)+`<small>${i<current?'已完成':i===current?'处理中':'等待'}</small>`;});
      }
    },100);U.render();
  }
  function stagesText(i){return ['解析合同与文字识别','合同分类与要素抽取','风险识别与企业标准比对','综合意见与报告生成'][i];}
  async function chooseFiles(files) {
    if(!files.length)return;
    const list=[...files],images=list.every(f=>/\.(jpe?g|png)$/i.test(f.name));
    if(list.some(f=>!/\.(pdf|docx|jpe?g|png)$/i.test(f.name))||(!images&&list.length!==1))throw new Error('请选择单份PDF/DOCX，或同一合同的多张JPG/PNG照片。');
    if(list.length>50||list.reduce((sum,f)=>sum+f.size,0)>30*1024*1024)throw new Error('最多50张图片，总大小不超过30MB。');
    C.files.forEach(f=>f.url&&URL.revokeObjectURL(f.url));
    C.files=list.map(file=>({file,name:file.name,url:/\.(jpe?g|png)$/i.test(file.name)?URL.createObjectURL(file):'',sub:(file.size/1024/1024).toFixed(2)+' MB'})).sort((a,b)=>collator.compare(a.name,b.name));
    C.selection='files';S.selected=true;C.task=null;C.error='';U.render();
  }
  const mapContract=c=>({id:'server-'+c.id,serverId:c.id,name:c.name,type:labels[c.contract_type]||c.contract_type,status:labels[c.status]||c.status,rawStatus:c.status,score:c.status==='COMPLETED'?c.risk_score:null,risks:c.risk_count||0});
  async function loadServer() {
    C.loading=true;C.error='';U.render();
    try {
      const [stats,contracts,rules,standards]=await Promise.all([A.request('/dashboard/statistics'),A.request('/contracts?page_size=100'),A.request('/risk-rules'),A.request('/standard-clauses')]);
      C.stats=stats;C.contracts=contracts.items;C.rules=rules;C.standards=standards;
    }finally{C.loading=false;U.render();}
  }
  async function openContract(id) {
    const raw=await A.request('/contracts/'+Number(id));
    C.active=raw;C.sampleChosen=false;C.resultMode='server';C.tab='risks';C.messages=[];C.session=null;C.chatLoaded=null;C.page=1;
    U.navigate('result');
  }
  async function submitReal() {
    if(!A.user){settings('请先连接校园服务器并登录，再提交自己的合同。');return;}
    if(!C.files.length)throw new Error('请先选择文件。');
    C.uploading=true;C.error='';C.task=null;U.render();
    try{
      const form=new FormData();
      C.files.forEach(f=>form.append(C.files.length>1?'files':'file',f.file,f.name));
      const uploaded=await A.request('/contracts/upload',{method:'POST',body:form});
      C.active=uploaded;C.resultMode='server';
      C.task=await A.request('/contracts/'+uploaded.id+'/review',{method:'POST'});
      C.uploading=false;U.render();poll(uploaded.id);
    }catch(error){C.uploading=false;C.task=null;throw error;}
  }
  async function poll(id) {
    try{
      const status=await A.request('/contracts/'+id+'/review-status');C.task=status.task;
      if(status.task?.status==='SUCCESS'){C.task=null;await openContract(id);const list=await A.request('/contracts?page_size=100');C.contracts=list.items;return;}
      if(status.task?.status==='FAILED'){C.error=fmt(status.task.error_message||'审核失败');if(S.page!=='audit')U.navigate('audit');else U.render();return;}
      if(S.page==='audit')U.render();C.timer=setTimeout(()=>poll(id),1500);
    }catch(error){C.error=error.message;U.render();U.toast('进度获取失败，可刷新后重试。');}
  }
  function serverHome(){
    const v=C.stats||{},recent=C.contracts.slice(0,3);
    return heading('智能工作台','合同、风险与审核任务统一管理。','YOUR CONTRACT COPILOT')+
      `<div class="hero"><div class="hero-label">${icon('ai')}${modelName()} · 企业规则协同</div><h2>让合同风险，清晰可见</h2><p>连接校园服务器，沿用网页端审核能力。</p>${button('上传合同','nav','upload','white','data-page="audit"')}</div>${C.error?note(e(C.error),true):''}<div class="metrics">${[['合同总览',v.total_contracts],['已完成审核',v.completed],['审核中',v.in_progress],['高风险合同',v.high_risk_contracts]].map(([t,n])=>`<div class="metric"><div class="metric-top">${icon('file')}${t}</div><div class="metric-value"><strong>${C.loading?'…':n??'—'}</strong><small>份</small></div></div>`).join('')}</div>${sectionHeading('最近合同',button('刷新','refreshServer','refresh','ghost small'))}<div class="stack">${recent.length?recent.map(c=>U.contractCard(mapContract(c))).join(''):`<div class="card empty">${C.loading?'正在加载':'暂无合同，请发起审核。'}</div>`}</div>`;
  }
  function serverContracts(){const q=S.contractSearch;const rows=C.contracts.filter(c=>(c.name||'').includes(q)&&(S.contractFilter==='ALL'||(S.contractFilter==='已审核'?c.status==='COMPLETED':c.status==='UPLOADED')));return heading('合同管理','查看服务器中的合同与当前审核版本。','YOUR CONTRACTS')+`<div class="searchbox">${icon('search')}<label class="sr-only" for="live-search">搜索合同</label><input id="live-search" type="search" placeholder="搜索合同名称" value="${e(q)}"></div><div class="filter-row">${[['ALL','全部'],['已审核','已审核'],['待审核','待审核']].map(([v,t])=>`<button class="filter-chip ${S.contractFilter===v?'active':''}" data-action="contractFilter" data-value="${v}">${t}</button>`).join('')}</div><div id="live-contract-items" class="stack">${rows.length?rows.map(c=>U.contractCard(mapContract(c))).join(''):'<div class="empty">暂无匹配合同</div>'}</div><p class="note">显示最近100份合同。服务器中的权限与合同归属规则仍然生效。</p>`;}
  function liveRisk(r,i) {
    const id=String(r.id),open=C.expanded.has(id),page=r.page_number;
    return `<article class="risk-card ${open?'open':''}"><button class="risk-toggle" data-action="liveRisk" data-id="${id}" aria-expanded="${open}"><span class="risk-index">${i+1}</span><span class="grow"><h3>${e(r.risk_name)}</h3><span class="flex gap8">${pill(labels[r.risk_level],r.risk_level)}<small class="muted">${e(r.clause_number||'缺失提示')} · ${page?'第'+page+'页':'待定位'}</small></span></span>${icon('down','chevron')}</button>${open?`<div class="risk-body"><div class="evidence"><small>原文证据</small>${e(r.evidence)}</div><h4>风险原因</h4><p>${e(r.reason)}</p><h4>潜在影响</h4><p>${e(r.potential_impact)}</p><div class="suggestion"><strong>修改建议</strong>${e(r.suggestion)}</div>${r.suggested_clause?`<h4>建议条款</h4><p>${e(r.suggested_clause)}</p>`:''}<div class="actions">${button('定位原文','livePage','pin','ghost small',`data-page="${page||''}" data-risk="${id}"`)}${button('询问助手','liveAskRisk','chat','secondary small',`data-id="${id}"`)}</div></div>`:''}</article>`;
  }
  function serverResult() {
    const d=C.active;if(!d)return note('请先选择一份合同。');
    if(d.status!=='COMPLETED')return heading(e(d.name),'合同尚未完成审核。')+note(e(d.task?.error_message||'可返回审核页发起或查看任务。'))+button('开始审核','reviewExisting','ai','block mt');
    const risks=d.risks||[],counts={HIGH:0,MEDIUM:0,LOW:0};risks.forEach(r=>counts[r.risk_level]++);const score=Math.max(0,Math.min(100,Number(d.risk_score)||0)),scoreColor=score>60?'#b42332':score>30?'#946200':'#23715a';
    let body='';
    if(C.tab==='risks')body=`<div class="card ai-summary"><h3>${icon('ai')}AI综合审核意见</h3><p>${e(d.summary?.overall_assessment||'暂无综合意见')}</p></div><div class="filter-row">${[['ALL','全部 '+risks.length],...Object.entries(counts).map(([l,n])=>[l,labels[l]+' '+n])].map(([v,t])=>`<button class="filter-chip ${C.riskFilter===v?'active':''}" data-action="liveRiskFilter" data-value="${v}">${t}</button>`).join('')}</div><div class="stack">${risks.filter(r=>C.riskFilter==='ALL'||r.risk_level===C.riskFilter).map(liveRisk).join('')||'<div class="card">当前版本未列出风险，不代表没有风险。</div>'}</div>`;
    if(C.tab==='elements')body=`<div class="card">${(d.elements||[]).map(v=>`<div class="element"><span class="element-label">${e(v.label||v.key)}</span><p>${e(v.value||'未提取')}</p>${v.page_number?`<button class="text-btn" data-action="livePage" data-page="${v.page_number}">P${v.page_number}</button>`:''}</div>`).join('')}</div>`;
    if(C.tab==='standards')body=`<div class="stack">${(d.clause_comparisons||[]).map(v=>`<article class="card"><div class="between"><h3>${e(v.standard_name)}</h3>${pill(labels[v.status],v.status)}</div><p>${e(v.difference)}</p><div class="evidence"><small>企业标准</small>${e(v.standard_clause)}</div><p>原合同：${e(v.actual_clause||'未定位')}</p><p class="muted">${e(v.suggestion)}</p></article>`).join('')}${(d.missing_clauses||[]).map(v=>`<div class="card"><h3>缺失条款：${e(v.name)}</h3><p>${e(v.reason)}</p><div class="suggestion">${e(v.recommended_clause)}</div></div>`).join('')}</div>`;
    if(C.tab==='visual')body=note('视觉结果来自服务器，候选区域不代表真实性鉴定。')+`<div class="stack mt">${(d.visual_findings||[]).map(v=>`<div class="card"><div class="between"><h3>${v.finding_type==='SEAL'?'印章':'签名'} · 第${v.page_number}页</h3>${pill(v.status==='DETECTED'?'可见候选':v.status==='MISSING'?'未检出':'待核验','outline')}</div><p>${e(v.reason)}</p>${button('定位区域','livePage','pin','secondary small',`data-page="${v.page_number}" data-visual="${v.id}"`)}</div>`).join('')||'<div class="empty">暂无视觉检查记录</div>'}</div>`;
    return heading('审核详情',e(d.name),'EXPLAINABLE REVIEW')+`<div class="card"><div class="between"><div class="score-ring" style="background:conic-gradient(${scoreColor} 0deg ${score*3.6}deg,#edf0f5 ${score*3.6}deg 360deg)"><div><strong style="color:${scoreColor}">${d.risk_score}</strong><small>风险评分 / 100</small></div></div><div>${pill(d.task?.provider==='mock'?'Mock 结果':(d.task?.model||'服务器结果'),'info')}<p>${risks.length}项风险 · v${d.review_version}</p><p class="muted">高${counts.HIGH} / 中${counts.MEDIUM} / 低${counts.LOW}</p></div></div></div><div class="actions">${button('查看原件','livePage','eye','ghost small','data-page="1"')}${button('审核报告','liveReport','file','secondary small')}</div>${(d.warnings||[]).length?note(e(d.warnings.map(fmt).join('；')),true):''}<div class="scroll-tabs" role="tablist">${[['risks','风险分析'],['elements','关键要素'],['standards','标准比对'],['visual','视觉审核']].map(([v,t])=>`<button role="tab" aria-selected="${C.tab===v}" class="${C.tab===v?'active':''}" data-action="liveTab" data-tab="${v}">${t}</button>`).join('')}</div>${body}`;
  }
  async function livePage(number,riskId,visualId) {
    const d=C.active,p=(d.pages||[]).find(p=>p.page_number===Number(number));
    if(!p){U.toast('未找到对应页面，请查看原始合同。');return;}
    const key=d.id+':'+p.id;
    if(!C.images.has(key))try{const blob=await A.request('/contracts/'+d.id+'/pages/'+p.id+'/image',{binary:true});C.images.set(key,URL.createObjectURL(blob));}catch{C.images.set(key,null);}
    if(C.active?.id!==d.id)return;
    const src=C.images.get(key),finding=(d.risks||[]).find(r=>String(r.id)===riskId)||(d.visual_findings||[]).find(v=>String(v.id)===visualId);
    const box=finding?.bbox;
    const text=p.normalized_text||(d.clauses||[]).filter(c=>c.page_start===p.page_number).map(c=>c.clause_text).join('\n');
    U.sheet('合同原文 · 第'+p.page_number+'页',`${src?`<div class="document-page"><img src="${src}" alt="服务器合同第${p.page_number}页">${box&&p.width&&p.height?`<div class="document-highlight" style="left:${box[0]/p.width*100}%;top:${box[1]/p.height*100}%;width:${(box[2]-box[0])/p.width*100}%;height:${(box[3]-box[1])/p.height*100}%"></div>`:''}</div>`:`<div class="evidence" style="white-space:pre-wrap">${e(text||'此页暂无可显示的解析原文。')}</div>`}<div class="actions">${button('上一页','livePage','back','ghost small',`data-page="${p.page_number-1}" ${p.page_number<=1?'disabled':''}`)}${button('下一页','livePage','right','ghost small',`data-page="${p.page_number+1}" ${p.page_number>=(d.pages||[]).length?'disabled':''}`)}</div>`);
  }
  function liveReport(){const d=C.active;U.sheet('审核报告',`<div class="report-paper"><div class="report-header">CONTRACTMIND · REVIEW REPORT</div><h2>${e(d.name)}</h2><p>审核版本v${d.review_version} · 风险评分${d.risk_score}</p><p>模型：${e(d.task?.model||'未记录')}</p><h3>综合意见</h3><p>${e(d.summary?.overall_assessment)}</p>${(d.risks||[]).map(r=>`<section class="report-risk"><h3>${e(r.risk_name)}</h3><p>原文证据：${e(r.evidence)}</p><p>原因：${e(r.reason)}</p><p>建议：${e(r.suggestion)}</p><p>建议条款：${e(r.suggested_clause)}</p></section>`).join('')}<p class="report-disclaimer">审核结果辅助人工复核，不构成正式法律意见。</p></div><div class="actions report-actions">${button('保存为PDF / 打印','print','print','block')}</div>`);}
  function serverLibraries(){const rows=C.library==='risk'?C.rules:C.standards;return heading('企业规则与标准','与服务器保持一致的规则和标准条款。','RULES & STANDARDS')+`<div class="library-tabs" role="tablist"><button role="tab" class="${C.library==='risk'?'active':''}" data-action="liveLibrary" data-value="risk">风险规则库</button><button role="tab" class="${C.library==='standard'?'active':''}" data-action="liveLibrary" data-value="standard">标准条款库</button></div>${C.library==='risk'&&A.user.role==='ADMIN'?button('新增规则','newServerRule','plus','secondary small'):''}<div class="stack mt">${rows.map(r=>`<article class="card rule-card"><div class="between"><h3>${e(r.name)}</h3>${pill(r.enabled?'已启用':'已停用',r.enabled?'info':'outline')}</div><p>${e(r.description||r.standard_text)}</p>${C.library==='risk'?`<div class="between">${pill(labels[r.default_level],r.default_level)}${A.user.role==='ADMIN'?`<button role="switch" class="switch" aria-label="启用${e(r.name)}" aria-checked="${r.enabled}" data-action="serverToggle" data-id="${r.id}"></button>`:''}</div>`:`<div class="evidence">${e(r.standard_text)}</div>`}</article>`).join('')||'<div class="empty">暂无记录</div>'}</div>`;}
  async function ensureChat(){
    if(!C.active||C.resultMode!=='server') {
      const first=C.contracts.find(c=>c.status==='COMPLETED');
      if(!first)return;
      C.active=await A.request('/contracts/'+first.id);C.resultMode='server';
    }
    const id=C.active.id;if(C.chatLoaded===id)return;
    C.messages=[];C.session=null;
    const sessions=await A.request('/contracts/'+id+'/chat/sessions');
    if(C.active?.id!==id)return;
    if(sessions[0]){C.session=sessions[0].id;C.messages=await A.request('/chat/sessions/'+C.session+'/messages');}
    C.chatLoaded=id;U.render();
  }
  function serverChat(){const d=C.active;return heading('AI 合同助手','结合原文、风险与历史草稿回答。','YOUR CONTRACT COPILOT')+`<label class="sr-only" for="chat-contract">选择合同</label><select id="chat-contract" class="contract-select">${C.contracts.filter(c=>c.status==='COMPLETED').map(c=>`<option value="${c.id}" ${d?.id===c.id?'selected':''}>${e(c.name)}</option>`).join('')}</select>${!d?'<div class="empty">请先完成一份合同审核。</div>':`<div class="chat-scope mt">${icon('file')}<div class="grow"><h3>${e(d.name)}</h3><small>当前审核版本 v${d.review_version}</small></div><button class="icon-btn small" data-action="liveNewChat" aria-label="新建对话">${icon('plus')}</button></div>${!C.messages.length?note('可询问合同细节、风险原因，或直接描述需要修改的条款。'):''}${C.messages.map(m=>`<article class="chat-message ${m.role}"><div class="speaker">${m.role==='user'?'你':e(m.model||modelName())}${m.provider==='mock'?pill('Mock','outline'):''}</div><div class="chat-bubble">${e(fmt(m.content))}</div>${(m.citations||[]).map(n=>`<button class="chat-citation" data-action="liveCitation" data-clause="${e(n)}">${icon('pin')}${e(n)}</button>`).join('')}${m.revision?`<div class="revision"><strong>合同原条款</strong><div class="revision-original">${e(m.revision.original_clause)}</div><strong>建议条款</strong><div class="revision-suggested">${e(m.revision.suggested_clause)}</div><p>${e(m.revision.reason)}</p></div>`:''}</article>`).join('')}${C.typing?'<p role="status">正在检索原文并生成回答…</p>':''}`}`;}
  function composer(){if(!(A.user&&C.resultMode==='server'))return null;return `<div class="chat-composer"><form id="live-chat-form"><label class="sr-only" for="live-chat-input">合同助手问题</label><textarea id="live-chat-input" maxlength="4000" placeholder="询问合同，或描述想修改的条款…"></textarea><button type="submit" class="btn" aria-label="发送问题" ${C.typing||!C.active?'disabled':''}>${icon('send')}</button></form><small>${modelName()} · 建议稿不会覆盖原合同</small></div>`;}
  async function sendLive(content){const text=content.trim();if(!text||C.typing)return;if(!C.active)throw new Error('请先选择合同');C.typing=true;C.messages.push({role:'user',content:text,citations:[]});U.render();try{if(!C.session)C.session=(await A.request('/contracts/'+C.active.id+'/chat/sessions',{method:'POST'})).id;const answer=await A.request('/chat/sessions/'+C.session+'/messages',{method:'POST',body:{content:text,review_version:C.active.review_version}});C.messages.push(answer);}catch(error){C.messages.pop();throw error;}finally{C.typing=false;U.render();window.scrollTo(0,document.documentElement.scrollHeight);}}
  function renderPage(page){
    if(page==='audit')return uploader();
    if(A.user&&page==='home')return serverHome();
    if(A.user&&page==='contracts')return serverContracts();
    if(A.user&&page==='libraries')return serverLibraries();
    if(C.resultMode==='server'&&page==='result')return serverResult();
    if(A.user&&C.resultMode==='server'&&page==='chat')return serverChat();
    return null;
  }
  function run(fn){Promise.resolve().then(fn).catch(busyError);}
  function handleClick(el){
    const action=el.dataset.action,id=el.dataset.id;
    if(action==='about'||action==='settings'){settings();return true;}
    if(action==='models'){models();return true;}
    if(action==='setModel'){A.setProvider(el.dataset.provider);U.closeOverlay();U.render();U.toast('已选择'+modelName());return true;}
    if(action==='pickContract'){document.getElementById('user-contract-files')?.click();return true;}
    if(action==='chooseSample'){U.closeOverlay();C.selection='sample';C.task=null;C.error='';S.selected=true;S.order=[1,2,3,4];U.navigate('audit');return true;}
    if(action==='sortNames'){if(C.selection==='sample')S.order.sort((a,b)=>collator.compare('a'+a+'.jpg','a'+b+'.jpg'));else C.files.sort((a,b)=>collator.compare(a.name,b.name));U.render();return true;}
    if(action==='moveSelected'){const rows=C.selection==='sample'?S.order:C.files,i=Number(el.dataset.index),j=i+Number(el.dataset.delta);if(j>=0&&j<rows.length)[rows[i],rows[j]]=[rows[j],rows[i]];U.render();return true;}
    if(action==='startSelected'){C.selection==='sample'?fastReview():run(submitReal);return true;}
    if(action==='backToSelection'){C.task=null;C.error='';U.render();return true;}
    if(action==='refreshServer'){run(async()=>{await loadServer();U.closeOverlay();});return true;}
    if(action==='logout'){run(async()=>{await A.logout();clearTimeout(C.timer);C.fast=false;C.uploading=false;C.files.forEach(f=>f.url&&URL.revokeObjectURL(f.url));C.files=[];S.selected=false;C.active=null;C.resultMode='sample';C.messages=[];C.session=null;C.contracts=[];C.stats=null;C.task=null;C.images.forEach(url=>url&&URL.revokeObjectURL(url));C.images.clear();U.setData(JSON.parse(JSON.stringify(fixture)));U.closeOverlay();U.navigate('home');});return true;}
    if(action==='contract'&&id?.startsWith('server-')){run(()=>openContract(id.slice(7)));return true;}
    if(action==='liveTab'){C.tab=el.dataset.tab;U.render();return true;}
    if(action==='liveRisk'){C.expanded.has(id)?C.expanded.delete(id):C.expanded.add(id);U.render();return true;}
    if(action==='liveRiskFilter'){C.riskFilter=el.dataset.value;U.render();return true;}
    if(action==='livePage'){run(()=>livePage(el.dataset.page,el.dataset.risk,el.dataset.visual));return true;}
    if(action==='liveReport'){liveReport();return true;}
    if(action==='reviewExisting'){run(async()=>{if(!A.user){settings();return;}C.task=await A.request('/contracts/'+C.active.id+'/review',{method:'POST'});U.navigate('audit');poll(C.active.id);});return true;}
    if(action==='liveLibrary'){C.library=el.dataset.value;U.render();return true;}
    if(action==='serverToggle'){run(async()=>{const r=C.rules.find(r=>String(r.id)===id);const body=Object.fromEntries(['code','name','category','description','default_level','keywords','regex_pattern','condition_description','suggestion_template','applicable_contract_types'].map(k=>[k,r[k]]));body.enabled=!r.enabled;await A.request('/risk-rules/'+r.id,{method:'PUT',body});r.enabled=body.enabled;U.render();});return true;}
    if(action==='newServerRule'){U.sheet('新增风险规则',`<form id="server-rule-form"><label for="live-rule-name">规则名称</label><input id="live-rule-name" required maxlength="80"><label for="live-rule-description">规则说明</label><textarea id="live-rule-description" required maxlength="500"></textarea><label for="live-rule-suggestion">修改建议</label><textarea id="live-rule-suggestion" required maxlength="500"></textarea><p class="field-error" id="server-rule-error" role="alert"></p><button type="submit" class="btn block">保存到服务器</button></form>`);return true;}
    if(action==='liveNewChat'){if(!C.typing){C.messages=[];C.session=null;U.render();}return true;}
    if(action==='liveCitation'){const clause=C.active?.clauses?.find(c=>c.clause_number===el.dataset.clause);run(()=>livePage(clause?.page_start));return true;}
    if(action==='liveAskRisk'){const risk=C.active.risks.find(r=>String(r.id)===id);run(async()=>{await ensureChat();U.navigate('chat');await sendLive('解释'+risk.clause_number+'的'+risk.risk_name+'风险，并给出修改建议');});return true;}
    if(action==='nav'&&el.dataset.page==='chat'&&A.user&&!C.sampleChosen){run(async()=>{await ensureChat();U.navigate('chat');});return true;}
    return false;
  }
  document.addEventListener('change',event=>{
    if(event.target.id==='user-contract-files')run(()=>chooseFiles(event.target.files));
    if(event.target.id==='chat-contract')run(async()=>{C.active=await A.request('/contracts/'+event.target.value);C.chatLoaded=null;await ensureChat();U.render();});
  });
  document.addEventListener('input',event=>{if(event.target.id==='live-search'){S.contractSearch=event.target.value;const target=document.getElementById('live-contract-items');const rows=C.contracts.filter(c=>(c.name||'').includes(S.contractSearch));target.innerHTML=rows.map(c=>U.contractCard(mapContract(c))).join('')||'<div class="empty">暂无匹配合同</div>';}});
  document.addEventListener('submit',event=>{
    if(event.target.id==='server-login-form'){event.preventDefault();const error=document.getElementById('server-error'),btn=document.getElementById('login-button');if(btn)btn.disabled=true;const server=document.getElementById('server-url').value,username=document.getElementById('server-username')?.value,password=document.getElementById('server-password')?.value;if(A.user){U.closeOverlay();return;}try{A.configure(server);}catch(err){error.textContent=err.message;if(btn)btn.disabled=false;return;}const returnPage=S.page;A.login(username,password).then(loadServer).then(()=>{C.active=null;C.sampleChosen=false;C.resultMode='sample';C.messages=[];C.session=null;U.closeOverlay();U.navigate(returnPage==='audit'?'audit':'home');U.toast('已连接服务器');}).catch(err=>{if(error?.isConnected)error.textContent=err.message;}).finally(()=>{if(btn?.isConnected)btn.disabled=false;});}
    if(event.target.id==='live-chat-form'){event.preventDefault();const input=document.getElementById('live-chat-input'),text=input.value;sendLive(text).catch(err=>{U.toast(err.message);const field=document.getElementById('live-chat-input');if(field)field.value=text;});}
    if(event.target.id==='server-rule-form'){event.preventDefault();const name=document.getElementById('live-rule-name').value,description=document.getElementById('live-rule-description').value,suggestion=document.getElementById('live-rule-suggestion').value;A.request('/risk-rules',{method:'POST',body:{code:'MOBILE_'+Date.now(),name,description,category:'企业规则',default_level:'MEDIUM',keywords:[],suggestion_template:suggestion,enabled:true}}).then(async()=>{C.rules=await A.request('/risk-rules');U.closeOverlay();U.render();}).catch(err=>{document.getElementById('server-rule-error').textContent=err.message;});}
  });
  window.MobileConnected={header,renderPage,composer,handleClick};
  U.render();
})();
