import { expect, test } from '@playwright/test'
import type { Page } from '@playwright/test'
import path from 'node:path'

async function login(page: Page) {
  await page.goto('/login')
  await page.getByLabel('用户名', { exact: true }).fill(process.env.DEMO_ADMIN_USERNAME || 'admin')
  await page.getByLabel('密码', { exact: true }).fill(process.env.DEMO_ADMIN_PASSWORD || 'Demo@2026!')
  await page.getByRole('button', { name: '登录工作台' }).click()
  await expect(page.getByRole('heading', { name: '合同审核总览' })).toBeVisible()
}

test('desktop pages, real scan review, evidence linking, chat and PDF download', async ({ page }) => {
  const errors: string[] = []
  page.on('pageerror', (error) => errors.push(error.message))
  await page.goto('/login')
  await page.screenshot({ path: '../docs/verification/ui-login.png', fullPage: true })
  await login(page)
  await expect(page.getByText('合同总数', { exact: true })).toBeVisible()
  await page.screenshot({ path: '../docs/verification/ui-dashboard.png', fullPage: true })
  await page.getByRole('link', { name: '合同智能审核', exact: true }).click()
  await expect(page.getByRole('heading', { name: '让合同风险，清晰可见' })).toBeVisible()
  await page.screenshot({ path: '../docs/verification/ui-upload.png', fullPage: true })
  await page.getByRole('button', { name: /扫描采购合同 · 签署异常/ }).click()
  await page.waitForURL(/\/contracts\/\d+$/)
  await expect(page.getByText('智能审核结果', { exact: true })).toBeVisible()
  await expect(page.locator('.page-image img')).toBeVisible()
  await page.getByRole('tab', { name: '印章签名' }).click()
  await expect(page.getByRole('heading', { name: '疑似印章' })).toBeVisible()
  await expect(page.getByText('需人工复核', { exact: true }).first()).toBeVisible()
  await page.getByRole('button', { name: '定位区域' }).first().click()
  await expect(page.locator('.selected-region')).toHaveCount(1)
  await expect(page.locator('.ocr-boxes rect').first()).toBeVisible()
  await page.screenshot({ path: '../docs/verification/ui-visual.png', fullPage: true })
  await page.getByRole('tab', { name: '风险条款' }).click()
  await page.locator('.risk-evidence').first().click()
  await expect(page.locator('.selected-region')).toHaveCount(1)
  await page.screenshot({ path: '../docs/verification/ui-risk.png', fullPage: true })
  await page.getByRole('button', { name: '正确', exact: true }).first().click()
  await expect(page.getByText('反馈已保存', { exact: true })).toBeVisible()
  await page.getByRole('tab', { name: '条款比对' }).click()
  await page.locator('.comparison-heading').first().click()
  await expect(page.locator('.comparison-grid')).toBeVisible()
  await page.screenshot({ path: '../docs/verification/ui-comparison.png', fullPage: true })
  await page.getByRole('tab', { name: 'AI 助手', exact: true }).click()
  await page.getByLabel('合同助手问题').fill('把违约责任上限改为合同金额的20%')
  await page.getByRole('button', { name: '发送', exact: true }).click()
  await expect(page.locator('.diff-suggested')).toContainText('20%')
  await page.screenshot({ path: '../docs/verification/ui-chat.png', fullPage: true })
  await page.getByRole('button', { name: '导出报告', exact: true }).click()
  const downloaded = page.waitForEvent('download')
  await page.getByRole('menuitem', { name: 'PDF 审核报告' }).click()
  const file = await downloaded
  await file.saveAs(path.resolve('../docs/verification/ui-export-report.pdf'))
  for (const [url, title] of [
    ['/risk-rules', '风险规则库'],
    ['/standard-clauses', '标准条款库'],
    ['/feedback', '审核反馈数据'],
    ['/evaluation', '模型评测'],
    ['/settings', '系统设置'],
  ]) {
    await page.goto(url!)
    await expect(page.getByRole('heading', { name: title!, exact: true })).toBeVisible()
    await expect(page.locator('.state-panel[role="alert"]')).toHaveCount(0)
    await page.screenshot({ path: `../docs/verification/ui-${url!.slice(1)}.png`, fullPage: true })
  }
  expect(errors).toEqual([])
})

test('rule creation takes effect in a fresh review', async ({ page }) => {
  await login(page)
  await page.goto('/risk-rules')
  await page.getByRole('button', { name: '新增风险规则' }).click()
  const code = `E2E_${Date.now()}`
  await page.getByLabel('唯一编码', { exact: true }).fill(code)
  await page.getByLabel('名称', { exact: true }).fill('E2E 付款政策检查')
  await page.getByLabel('关键词（逗号分隔）').fill('180日')
  await page.getByLabel('修改建议模板').fill('请将付款周期缩短至双方约定的合理期限。')
  await page.getByRole('button', { name: '保存配置' }).click()
  await expect(page.getByText('已保存，下次审核将使用新配置')).toBeVisible()
  await page.goto('/review')
  await page.getByRole('button', { name: /采购合同 · 多项风险/ }).click()
  await page.waitForURL(/\/contracts\/\d+$/)
  await page.getByRole('tab', { name: '风险条款' }).click()
  await page.getByLabel('搜索风险').fill('E2E 付款政策检查')
  await expect(page.getByRole('heading', { name: 'E2E 付款政策检查' })).toBeVisible()
  await page.goto('/risk-rules')
  await page.getByLabel('搜索库内容').fill(code)
  await page.getByRole('button', { name: '查询', exact: true }).click()
  await page.getByRole('button', { name: '删除配置' }).click()
  await page.getByRole('button', { name: '删除', exact: true }).click()
  await expect(page.getByText('已删除', { exact: true })).toBeVisible()
})

test('responsive layouts have no document horizontal overflow', async ({ page }) => {
  await login(page)
  for (const width of [1920, 1366, 390]) {
    await page.setViewportSize({ width, height: width === 390 ? 844 : 900 })
    await page.goto('/')
    await expect(page.getByRole('heading', { name: '合同审核总览' })).toBeVisible()
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth + 1)).toBe(
      true,
    )
    if (width === 390) {
      await page.getByRole('button', { name: '打开导航' }).click()
      await expect(page.getByRole('link', { name: '风险规则库', exact: true })).toBeVisible()
      await page.getByRole('button', { name: '关闭导航' }).click()
    }
    await page.screenshot({ path: `../docs/verification/ui-responsive-${width}.png`, fullPage: true })
  }
})

test('review history switches versions and clearing selects the current review', async ({ page }) => {
  await login(page)
  await page.goto('/review')
  await page.getByRole('button', { name: /采购合同 · 多项风险/ }).click()
  await page.waitForURL(/\/contracts\/\d+$/)
  await expect(page.getByText('智能审核结果', { exact: true })).toBeVisible()
  await page.getByRole('button', { name: '重新审核', exact: true }).click()
  await expect(page.locator('.review-panel-heading .tag-outline')).toContainText('v2', { timeout: 30000 })
  await expect(page.getByRole('button', { name: '重新审核', exact: true })).toBeEnabled()
  await page.locator('.version-select').click()
  await page.getByRole('option', { name: 'v1 · mock', exact: true }).click()
  await expect(page.locator('.review-panel-heading .tag-outline')).toContainText('v1')
  await page.locator('.version-select').hover()
  await page.locator('.version-select .el-select__clear').click()
  await expect(page.locator('.review-panel-heading .tag-outline')).toContainText('v2')
  await expect(page.locator('.state-panel[role="alert"]')).toHaveCount(0)
  await page.setViewportSize({ width: 390, height: 844 })
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth + 1)).toBe(true)
})
