let pw;
try {pw=require('@playwright/test');} catch {pw=require('../../frontend/node_modules/@playwright/test');}
const {test,expect}=pw;
const path=require('node:path');
const shots=path.resolve(__dirname,'../verification');
async function nav(page,name){await page.getByRole('navigation',{name:'主导航'}).getByRole('button',{name,exact:true}).click();}
async function openReport(page){await page.getByRole('button',{name:'查看报告',exact:true}).first().click();}
test('six areas render, mobile layouts fit and all assets remain local',async({page})=>{
  const errors=[],outside=[];
  page.on('pageerror',e=>errors.push(e.message));
  page.on('request',r=>{if(!r.url().startsWith('http://127.0.0.1:5185/'))outside.push(r.url());});
  await page.goto('/');
  for(const size of [{width:360,height:740},{width:390,height:844},{width:430,height:932},{width:768,height:1024}]){
    await page.setViewportSize(size);
    for(const [name,title] of [['总览','智能工作台'],['审核','合同智能审核'],['合同','合同管理'],['规则库','企业规则与标准'],['AI助手','AI 合同助手']]){
      await nav(page,name);await expect(page.getByRole('heading',{name:title,exact:true})).toBeVisible();
      expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true);
    }
  }
  await page.setViewportSize({width:390,height:844});await nav(page,'总览');
  await page.screenshot({path:path.join(shots,'01-overview.png'),fullPage:false,animations:"disabled"});
  expect(errors).toEqual([]);expect(outside).toEqual([]);
});
test('ordered sample, reorder guard, complete fixed review and all result tabs',async({page})=>{
  await page.goto('/');await nav(page,'审核');
  await page.getByRole('button',{name:'选择演示合同',exact:true}).click();
  const rows=page.getByTestId('ordered-page');
  await expect(rows).toHaveCount(4);await expect(rows.nth(0)).toContainText('a1.jpg');
  await page.getByRole('button',{name:'将a1下移',exact:true}).click();
  await expect(rows.nth(0)).toContainText('a2.jpg');
  await expect(page.getByRole('button',{name:'开始演示审核',exact:true})).toBeDisabled();
  await page.getByRole('button',{name:'按页码恢复',exact:true}).click();
  await expect(rows.nth(0)).toContainText('a1.jpg');
  await page.screenshot({path:path.join(shots,'02-upload-order.png'),fullPage:false,animations:"disabled"});
  await page.getByRole('button',{name:'开始演示审核',exact:true}).click();
  await expect(page.getByRole('heading',{name:'正在生成演示报告'})).toBeVisible();
  await expect(page.getByRole('heading',{name:'审核详情',exact:true})).toBeVisible({timeout:10000});
  await expect(page.getByText('82',{exact:true})).toBeVisible();
  await expect(page.getByRole('heading',{name:'知识产权归属待明确',exact:true})).toBeVisible();
  await expect(page.getByRole('heading',{name:'风险原因',exact:true})).toBeVisible();
  await page.screenshot({path:path.join(shots,'03-risk-analysis.png'),fullPage:false,animations:"disabled"});
  await page.getByRole('button',{name:'定位原文',exact:true}).first().click();
  await expect(page.getByRole('dialog')).toBeVisible();await expect(page.locator('.document-highlight')).toBeVisible();
  await expect(page.getByRole('img',{name:'科研项目合作协议第4页脱敏原件'})).toBeVisible();
  await page.screenshot({path:path.join(shots,'04-evidence.png'),fullPage:false,animations:"disabled"});
  await page.getByRole('button',{name:'上一页',exact:true}).click();await expect(page.getByRole('img',{name:'科研项目合作协议第3页脱敏原件'})).toBeVisible();
  await page.getByRole('button',{name:'关闭合同原件'}).click();
  await page.getByRole('tab',{name:'关键要素',exact:true}).click();await expect(page.getByText('财政经费分配',{exact:true})).toBeVisible();
  await page.getByRole('tab',{name:'标准比对',exact:true}).click();await expect(page.getByRole('heading',{name:'研究数据保护',exact:true})).toBeVisible();
  await page.getByRole('button',{name:'查看标准与原文'}).first().click();await expect(page.getByRole('heading',{name:'企业标准条款'})).toBeVisible();
  await page.screenshot({path:path.join(shots,'05-comparison.png'),fullPage:false,animations:"disabled"});
  await page.getByRole('tab',{name:'视觉审核'}).click();await page.getByRole('button',{name:'高亮定位到原件'}).click();await expect(page.locator('.document-highlight')).toContainText('签署信息');
});
test('contract filters, both libraries, local toggle, add rule and safe text rendering',async({page})=>{
  await page.goto('/');await nav(page,'合同');await page.getByLabel('搜索合同',{exact:true}).fill('保密');await expect(page.locator('#contract-items .contract-card')).toHaveCount(1);
  await nav(page,'规则库');await expect(page.locator('#library-items .rule-card')).toHaveCount(10);
  const toggle=page.getByRole('switch',{name:'启用知识产权归属不清',exact:true});await toggle.click();await expect(toggle).toHaveAttribute('aria-checked','false');
  await page.reload();await nav(page,'规则库');await expect(page.getByRole('switch',{name:'启用知识产权归属不清',exact:true})).toHaveAttribute('aria-checked','false');
  await page.getByRole('button',{name:'新增规则',exact:true}).click();await page.getByLabel('规则名称',{exact:true}).fill('<script>测试规则</script>');await page.getByLabel('规则说明',{exact:true}).fill('用于验证本机演示规则录入。');
  await page.getByRole('button',{name:'保存演示规则',exact:true}).click();await expect(page.getByRole('heading',{name:'<script>测试规则</script>',exact:true})).toBeVisible();
  await page.getByRole('tab',{name:'标准条款库',exact:true}).click();await expect(page.locator('#library-items .rule-card')).toHaveCount(6);
  await page.locator('#library-items .rule-card').first().click();await expect(page.getByRole('dialog')).toContainText('企业标准条款');await page.getByRole('button',{name:'关闭弹窗'}).click();
  await page.screenshot({path:path.join(shots,'06-standard-library.png'),fullPage:false,animations:"disabled"});
});
test('AI details, source citations, grounded missing amount and cumulative clause drafts',async({page})=>{
  await page.goto('/');await nav(page,'AI助手');
  await page.getByRole('button',{name:'项目经费如何分配？',exact:true}).click();await expect(page.locator('.chat-message.assistant').last()).toContainText('40%');await expect(page.locator('.chat-message.assistant').last()).toContainText('合计：100%');
  async function ask(text){await page.getByLabel('合同助手问题',{exact:true}).fill(text);await page.getByRole('button',{name:'发送问题'}).click();await expect(page.getByRole('button',{name:'发送问题'})).toBeEnabled();}
  await ask('将知识产权条款改为五方共同所有');await expect(page.locator('.revision-suggested').last()).toContainText('由五方共同享有');
  await ask('保留上一版，进一步补充对外许可须共同书面同意');await expect(page.locator('.revision-suggested').last()).toContainText('未经其他各方书面同意');await expect(page.locator('.revision-suggested').last()).toContainText('由五方共同享有');
  await page.screenshot({path:path.join(shots,'07-chat-draft.png'),fullPage:false,animations:"disabled"});
  await ask('将违约责任上限改为合同金额的20%');await expect(page.locator('.chat-message.assistant').last()).toContainText('未明确统一合同总金额');
  expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true);
});
test('report preview, Android-style back navigation, reset and no real network work',async({page})=>{
  await page.goto('/');await openReport(page);await page.getByRole('button',{name:'审核报告',exact:true}).click();
  await expect(page.getByRole('dialog')).toContainText('智能审核报告');await expect(page.getByRole('button',{name:'保存为PDF / 打印'})).toBeVisible();
  expect(await page.evaluate(()=>window.ContractMindDemo.back())).toBe(true);await expect(page.getByRole('dialog')).toHaveCount(0);
  expect(await page.evaluate(()=>window.ContractMindDemo.back())).toBe(true);await expect(page.getByRole('heading',{name:'智能工作台'})).toBeVisible();
  await page.getByRole('button',{name:'查看离线演示说明'}).click();await page.getByRole('button',{name:'重置演示状态'}).click();await page.getByRole('button',{name:'确认重置',exact:true}).click();
  await nav(page,'审核');await expect(page.getByRole('button',{name:'选择演示合同',exact:true})).toBeVisible();
});
