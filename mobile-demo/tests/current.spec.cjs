let pw;try{pw=require('@playwright/test');}catch{pw=require('../../frontend/node_modules/@playwright/test');}
const {test,expect}=pw,path=require('node:path');
const shots=path.resolve(__dirname,'../verification');
async function nav(page,name){await page.getByRole('navigation',{name:'主导航'}).getByRole('button',{name,exact:true}).click();}
async function sample(page){await nav(page,'审核');await page.getByRole('button',{name:'科研项目合作协议',exact:false}).click();}
async function shot(page,file){await page.screenshot({path:path.join(shots,file),animations:'disabled'});}
test('all pages have normal product wording and fit phone widths',async({page})=>{
  const errors=[],remote=[];page.on('pageerror',e=>errors.push(e.message));page.on('request',r=>{if(!r.url().startsWith('http://127.0.0.1:5185/'))remote.push(r.url());});
  await page.goto('/');
  for(const width of [360,390,430]){await page.setViewportSize({width,height:844});for(const name of ['总览','审核','合同','规则库','AI助手']){await nav(page,name);await expect(page.locator('body')).not.toContainText(/演示|离线|预[置制]|样本回答/);expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true);}}
  await page.setViewportSize({width:390,height:844});await nav(page,'总览');await shot(page,'v13-overview.png');
  await page.getByRole('button',{name:'选择审核模型'}).click();await expect(page.getByRole('dialog')).toContainText('千问 3.8');await page.getByRole('button',{name:'关闭弹窗'}).click();expect(errors).toEqual([]);expect(remote).toEqual([]);
});
test('sample sorting and ten-second fast forward',async({page})=>{
  await page.goto('/');await sample(page);await page.getByRole('button',{name:'将第1个文件下移'}).click();await expect(page.getByTestId('ordered-page').first()).toContainText('a2.jpg');await expect(page.getByRole('button',{name:'开始审核',exact:true})).toBeEnabled();
  await page.getByRole('button',{name:'按名称排序'}).click();await expect(page.getByTestId('ordered-page').first()).toContainText('a1.jpg');await expect(page.locator('body')).not.toContainText('页序正确');await shot(page,'v13-upload.png');
  const start=Date.now();await page.getByRole('button',{name:'开始审核',exact:true}).click();await expect(page.getByText('流程回放',{exact:true})).toBeVisible();await expect(page.locator('.speed-mark')).toHaveCount(0);await expect(page.locator('body')).not.toContainText(/▶|预[置制]|样本回答/);await expect(page.locator('body')).not.toContainText(/48\s*[×x]|[×x]\s*48/i);await page.waitForTimeout(1100);await shot(page,'v13-fast-forward.png');
  await expect(page.getByRole('heading',{name:'审核详情',exact:true})).toBeVisible({timeout:12000});const elapsed=Date.now()-start;expect(elapsed).toBeGreaterThanOrEqual(9800);expect(elapsed).toBeLessThan(13000);await expect(page.getByText('82',{exact:true})).toBeVisible();await page.getByRole('button',{name:'审核报告',exact:true}).click();await expect(page.getByRole('dialog')).not.toContainText(/预[置制]|样本回答|▶/);await expect(page.getByRole('dialog')).toContainText('未发起本次模型审核');await page.getByRole('button',{name:'关闭弹窗'}).click();
  await page.getByRole('button',{name:'定位原文',exact:true}).first().click();await expect(page.locator('.document-highlight')).toBeVisible();await page.getByRole('button',{name:'关闭合同原件'}).click();for(const tab of ['关键要素','标准比对','视觉审核']){await page.getByRole('tab',{name:tab,exact:true}).click();await expect(page.locator('body')).not.toContainText(/演示|离线|预[置制]|样本回答/);}
});
test('own files are selectable and never become a fake completed review',async({page})=>{
  await page.goto('/');await nav(page,'审核');await expect(page.getByRole('button',{name:'上传合同',exact:true})).toBeVisible();await page.locator('#user-contract-files').setInputFiles([{name:'page-10.png',mimeType:'image/png',buffer:Buffer.from('a')},{name:'page-2.png',mimeType:'image/png',buffer:Buffer.from('b')}]);
  await expect(page.getByTestId('ordered-page').first()).toContainText('page-2.png');await page.getByRole('button',{name:'开始审核',exact:true}).click();await expect(page.getByRole('dialog')).toContainText('请先连接校园服务器');await expect(page.getByLabel('服务器地址',{exact:true})).toHaveValue('http://172.11.22.22:8001');
});
test('sample chat and both libraries',async({page})=>{
  await page.goto('/');await nav(page,'AI助手');await page.getByRole('button',{name:'将知识产权条款改为五方共同所有',exact:true}).click();await expect(page.locator('.revision-suggested').last()).toContainText('五方共同享有');await page.getByLabel('合同助手问题',{exact:true}).fill('保留上一版，进一步补充对外许可须共同书面同意');await page.getByRole('button',{name:'发送问题'}).click();await expect(page.locator('.revision-suggested').last()).toContainText('未经其他各方书面同意');await expect(page.locator('body')).not.toContainText(/预[置制]|样本回答/);await nav(page,'规则库');await expect(page.locator('#library-items .rule-card')).toHaveCount(10);await page.getByRole('tab',{name:'标准条款库'}).click();await expect(page.locator('#library-items .rule-card')).toHaveCount(6);await expect(page.locator('body')).not.toContainText(/演示|离线|预[置制]|样本回答/);
});
async function server(page,{fail=false}={}){
  const calls=[],headers={'access-control-allow-origin':'*','access-control-allow-headers':'authorization,content-type,x-llm-provider','access-control-allow-methods':'GET,POST,PUT,DELETE,OPTIONS'};let polls=0;
  const contract={id:71,name:'银河技术服务合同',contract_type:'TECH_SERVICE',status:'COMPLETED',risk_score:37,risk_count:1,review_version:2};
  const risk={id:9,risk_name:'付款期限过长',risk_level:'MEDIUM',clause_number:'第一条',page_number:1,bbox:[10,10,90,40],evidence:'验收后180日支付',reason:'账期较长。',potential_impact:'资金占用。',suggestion:'协商合理账期。',suggested_clause:'第一条 验收后在双方书面确认的合理期限内支付。'};
  const rule={id:11,code:'PAY',name:'账期规则',category:'付款',description:'检查账期',default_level:'MEDIUM',keywords:['180日'],regex_pattern:'',condition_description:'',suggestion_template:'协商合理账期',applicable_contract_types:['ALL'],enabled:true};
  const detail={...contract,task:{model:'backend-local-model',provider:'local',status:'SUCCESS'},summary:{overall_assessment:'服务器意见：付款期限需协商。'},warnings:[],risks:[risk],elements:[{label:'金额',value:'16800元',page_number:1}],clause_comparisons:[],missing_clauses:[],visual_findings:[],pages:[{id:81,page_number:1,width:100,height:100,normalized_text:'第一条 验收后180日支付。'}],clauses:[{clause_number:'第一条',page_start:1,clause_text:'第一条 验收后180日支付。'}]};
  await page.route('**/api/v1/**',async route=>{
    const req=route.request(),p=new URL(req.url()).pathname.replace('/api/v1',''),m=req.method();if(m==='OPTIONS'){await route.fulfill({status:204,headers});return;}calls.push({path:p,method:m,provider:req.headers()['x-llm-provider'],body:req.postData(),type:req.headers()['content-type']});if(fail){await route.abort('failed');return;}
    let body=[];
    if(p==='/auth/login')body={access_token:'test-token',user:{id:1,username:'test-user',display_name:'审核用户',role:'ADMIN'}};
    else if(p==='/llm/models')body={default_provider:'local',server_session_id:'test-run',profiles:[{id:'local',model:'backend-local-model',configured:true},{id:'qwen',model:'qwen3.8-max',configured:true}]};
    else if(p==='/dashboard/statistics')body={total_contracts:14,completed:10,in_progress:1,high_risk_contracts:2};
    else if(p==='/contracts')body={items:[contract],total:1};
    else if(p==='/risk-rules')body=m==='GET'?[rule]:{...rule,...JSON.parse(req.postData())};
    else if(p==='/risk-rules/11')body={...rule,...JSON.parse(req.postData())};
    else if(p==='/standard-clauses')body=[{id:12,name:'付款标准',standard_text:'双方约定合理账期。',enabled:true}];
    else if(p==='/contracts/upload')body={...contract,status:'UPLOADED'};
    else if(p==='/contracts/71/review')body={status:'RUNNING',progress:10,stage_description:'合同解析',model:'backend-local-model'};
    else if(p==='/contracts/71/review-status')body={task:{status:++polls>=3?'SUCCESS':'RUNNING',progress:polls>=3?100:45,stage_description:'风险识别'}};
    else if(p==='/contracts/71')body=detail;
    else if(p==='/contracts/71/chat/sessions')body=m==='POST'?{id:99}:[];
    else if(p==='/chat/sessions/99/messages')body={id:2,role:'assistant',content:'服务器回答：原合同约定验收后180日支付。',citations:['第一条'],revision:null,provider:'qwen',model:'qwen3.8-max',review_version:2};
    else if(p==='/contracts/71/pages/81/image'){await route.fulfill({headers,contentType:'image/png',body:Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+/tXkAAAAASUVORK5CYII=','base64')});return;}
    await route.fulfill({headers,json:body});
  });
  await page.goto('/');await page.getByRole('button',{name:'服务器与账号'}).click();await page.getByLabel('服务器地址',{exact:true}).fill('http://127.0.0.1:8001');await page.getByLabel('账号',{exact:true}).fill('test-user');await page.getByLabel('密码',{exact:true}).fill('fake-password');await page.getByRole('button',{name:'连接并登录'}).click();if(!fail){await expect(page.getByRole('dialog')).toHaveCount(0);await expect(page.getByText('14',{exact:true})).toBeVisible();}return {calls,detail};
}
test('real upload uses backend results and actual progress',async({page})=>{
  const {calls}=await server(page);await nav(page,'审核');await page.locator('#user-contract-files').setInputFiles({name:'own-contract.pdf',mimeType:'application/pdf',buffer:Buffer.from('%PDF-1.4 mock fixture')});await page.getByRole('button',{name:'开始审核',exact:true}).click();await expect(page.getByRole('heading',{name:'正在审核合同',exact:true})).toBeVisible();await expect(page.getByText('流程回放',{exact:true})).toHaveCount(0);await expect(page.getByRole('heading',{name:'审核详情',exact:true})).toBeVisible({timeout:10000});await expect(page.getByText('37',{exact:true})).toBeVisible();await expect(page.getByText('82',{exact:true})).toHaveCount(0);await expect(page.getByRole('heading',{name:'付款期限过长'})).toBeVisible();const upload=calls.find(c=>c.path==='/contracts/upload');expect(upload.type).toContain('multipart/form-data');expect(upload.body).toContain('own-contract.pdf');expect(calls.find(c=>c.path==='/contracts/71/review').provider).toBe('local');await shot(page,'v13-connected-review.png');
});
test('model switch, server chat and admin rule update',async({page})=>{
  const {calls}=await server(page);await page.getByRole('button',{name:'选择审核模型'}).click();await page.getByRole('button',{name:'千问 3.8',exact:false}).click();await nav(page,'合同');await page.getByRole('button',{name:'查看报告',exact:true}).click();await nav(page,'AI助手');await page.getByLabel('合同助手问题',{exact:true}).fill('付款条件是什么？');await page.getByRole('button',{name:'发送问题'}).click();await expect(page.getByText('服务器回答：原合同约定验收后180日支付。',{exact:true})).toBeVisible();const call=calls.find(c=>c.path==='/chat/sessions/99/messages');expect(call.provider).toBe('qwen');expect(JSON.parse(call.body).review_version).toBe(2);await page.getByRole('button',{name:'第一条',exact:true}).click();await expect(page.getByRole('dialog')).toContainText('合同原文');await page.getByRole('button',{name:'关闭弹窗'}).click();await nav(page,'规则库');await page.getByRole('switch',{name:'启用账期规则'}).click();await expect(page.getByRole('switch',{name:'启用账期规则'})).toHaveAttribute('aria-checked','false');expect(calls.some(c=>c.path==='/risk-rules/11'&&c.method==='PUT')).toBe(true);
});
test('connection errors stay visible while preset remains available',async({page})=>{
  await server(page,{fail:true});await expect(page.getByRole('alert')).toContainText('无法连接服务器');await page.getByRole('button',{name:'关闭弹窗'}).click();await sample(page);await page.getByRole('button',{name:'开始审核',exact:true}).click();await expect(page.getByText('流程回放',{exact:true})).toBeVisible();await expect(page.getByRole('heading',{name:'审核详情',exact:true})).toBeVisible({timeout:13000});
});
