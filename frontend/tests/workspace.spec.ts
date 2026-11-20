import { expect, test } from '@playwright/test'
import type { Page } from '@playwright/test'
import fs from 'node:fs'
import path from 'node:path'

async function login(page: Page) {
  await page.goto('/login')
  await page.getByLabel('用户名', { exact: true }).fill(process.env.DEMO_ADMIN_USERNAME || 'admin')
  await page.getByLabel('密码', { exact: true }).fill(process.env.DEMO_ADMIN_PASSWORD || 'Demo@2026!')
  await page.getByRole('button', { name: '登录工作台' }).click()
  await expect(page.getByRole('heading', { name: '算力资源与 Token 全维度监控' })).toBeVisible()
  await expect(page.getByText('应用服务', { exact: true }).first()).toBeVisible()
}

test('multiple contract images use visible natural order and remain a two-page review', async ({ page }) => {
  await login(page)
  await page.goto('/review')
  const image = fs.readFileSync(path.resolve('../demo_data/scanned_purchase_risk.png'))
  await page.locator('#contract-upload').setInputFiles([
    { name: 'contract-page-10.png', mimeType: 'image/png', buffer: image },
    { name: 'contract-page-2.png', mimeType: 'image/png', buffer: image },
  ])

  const pages = page.getByTestId('page-order-item')
  await expect(pages).toHaveCount(2)
  await expect(pages.nth(0)).toContainText('第 1 页')
  await expect(pages.nth(0)).toContainText('contract-page-2.png')
  await expect(pages.nth(1)).toContainText('contract-page-10.png')

  await page.getByRole('button', { name: '将 contract-page-2.png 下移' }).click()
  await expect(pages.nth(0)).toContainText('contract-page-10.png')
  await page.getByRole('button', { name: '按文件名排序' }).click()
  await expect(pages.nth(0)).toContainText('contract-page-2.png')
  await page.screenshot({ path: '../docs/verification/ui-multi-image-order.png', fullPage: true })

  await page.setViewportSize({ width: 390, height: 844 })
  const closeNavigation = page.getByRole('button', { name: '关闭导航' })
  if (await closeNavigation.isVisible()) await closeNavigation.click()
  await page.evaluate(() => window.scrollTo({ left: 0, top: 0 }))
  await page.waitForTimeout(250)
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth + 1)).toBe(true)
  await page.screenshot({ path: '../docs/verification/ui-multi-image-order-mobile.png', fullPage: true })
  await page.setViewportSize({ width: 1440, height: 900 })

  await page.getByRole('button', { name: '提交合同' }).click()
  await page.waitForURL(/\/contracts\/\d+$/)
  await page.getByRole('button', { name: '执行 AI 预审' }).click()
  await expect(page.locator('.page-control')).toContainText('2', { timeout: 45000 })
})

test('desktop pages, real scan review, evidence linking, chat and PDF download', async ({ page }) => {
  const errors: string[] = []
  page.on('pageerror', (error) => errors.push(error.message))
  await page.goto('/login')
  await page.screenshot({ path: '../docs/verification/ui-login.png', fullPage: true })
  await login(page)
  await expect(page.getByText('24H Token 用量', { exact: true })).toBeVisible()
  await page.screenshot({ path: '../docs/verification/ui-compute-dashboard.png', fullPage: true })
  await page.getByRole('button', { name: '退出算力大屏', exact: true }).click()
  await expect(page.getByRole('heading', { name: '合同运营总览' })).toBeVisible()
  await expect(page.getByText('合同总数', { exact: true })).toBeVisible()
  await page.screenshot({ path: '../docs/verification/ui-dashboard.png', fullPage: true })
  await page.getByRole('link', { name: '提交合同', exact: true }).click()
  await expect(page.getByRole('heading', { name: '提交合同及业务信息' })).toBeVisible()
  await page.screenshot({ path: '../docs/verification/ui-upload.png', fullPage: true })
  await page.getByRole('button', { name: /扫描采购合同 · 签署异常/ }).click()
  await page.waitForURL(/\/contracts\/\d+$/)
  await page.getByRole('button', { name: '执行 AI 预审' }).click()
  await expect(page.getByText('智能审核结果', { exact: true })).toBeVisible()
  await expect(page.locator('.page-image img')).toBeVisible({ timeout: 45000 })
  await expect(page.getByRole('button', { name: '重新 AI 预审', exact: true })).toBeEnabled({
    timeout: 90000,
  })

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
  for (const [url, title, shot] of [
    ['/libraries?tab=rules', '规则与条款库', 'libraries-rules'],
    ['/libraries?tab=standards', '规则与条款库', 'libraries-standards'],
    ['/feedback', '审核反馈数据', 'feedback'],
    ['/settings', '系统设置', 'settings'],
  ] as const) {
    await page.goto(url)
    await expect(page.getByRole('heading', { name: title, exact: true })).toBeVisible()
    await expect(page.locator('.state-panel[role="alert"]')).toHaveCount(0)
    await page.screenshot({ path: `../docs/verification/ui-${shot}.png`, fullPage: true })
  }
  expect(errors).toEqual([])
})

test('rule creation takes effect in a fresh review', async ({ page }) => {
  await login(page)
  await page.goto('/libraries?tab=rules')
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
  await page.getByRole('button', { name: '执行 AI 预审' }).click()
  await expect(page.locator('.review-panel-heading .tag-outline')).toContainText('v1', {
    timeout: 45000,
  })
  await expect(page.getByRole('button', { name: '重新 AI 预审', exact: true })).toBeEnabled({
    timeout: 90000,
  })
  await page.getByRole('tab', { name: '风险条款' }).click()
  await page.getByLabel('搜索风险').fill('E2E 付款政策检查')
  await expect(page.getByRole('heading', { name: 'E2E 付款政策检查' })).toBeVisible()
  await page.goto('/libraries?tab=rules')
  await page.getByLabel('搜索库内容').fill(code)
  await page.getByRole('button', { name: '查询', exact: true }).click()
  await page.getByRole('button', { name: '删除配置' }).click()
  await page.getByRole('button', { name: '删除', exact: true }).click()
  await expect(page.getByText('已删除', { exact: true })).toBeVisible()
})

test('responsive layouts have no document horizontal overflow', async ({ page }) => {
  await login(page)
  for (const { width, height } of [
    { width: 1920, height: 1080 },
    { width: 1600, height: 900 },
    { width: 1366, height: 768 },
    { width: 390, height: 844 },
  ]) {
    await page.setViewportSize({ width, height })
    await page.goto('/')
    await expect(page.getByRole('heading', { name: '算力资源与 Token 全维度监控' })).toBeVisible()
    await expect(page.getByText('应用服务', { exact: true }).first()).toBeVisible()
    if (width === 1920) {
      await page.getByRole('button', { name: '退出算力大屏', exact: true }).click()
      await expect(page).toHaveURL(/\/overview$/)
      await expect(page.getByRole('heading', { name: '合同运营总览' })).toBeVisible()
      await page.getByRole('link', { name: '算力大屏', exact: true }).click()
      await expect(page).toHaveURL(/\/$/)
      await expect(page.getByRole('heading', { name: '算力资源与 Token 全维度监控' })).toBeVisible()
    }
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth + 1)).toBe(
      true,
    )
    if (width === 390) {
      await expect(page.getByRole('button', { name: '退出算力大屏', exact: true })).toBeVisible()
    }
    await page.waitForTimeout(850)
    await page.screenshot({ path: `../docs/verification/ui-responsive-${width}.png`, fullPage: true })
  }
})

test('system status distinguishes ready OCR and CV from optional VLM', async ({ page }) => {
  await login(page)
  await page.goto('/settings')
  await expect(page.getByRole('heading', { name: '系统设置', exact: true })).toBeVisible()
  await expect(page.getByRole('link', { name: 'API 文档' })).toHaveAttribute(
    'href',
    process.env.BACKEND_DOCS_URL || 'http://127.0.0.1:8000/docs',
  )
  const services = page.locator('.settings-services')
  await expect(services).toContainText('当前引擎 RapidOCR')
  await expect(services).toContainText('OpenCV 候选检测已就绪；VLM 增强复核未启用')
  await expect(services.getByText('基础能力可用', { exact: true })).toBeVisible()
  await expect(services.getByText('已关闭', { exact: true })).toHaveCount(0)
})

test('review history switches versions and clearing selects the current review', async ({ page }) => {
  await login(page)
  await page.goto('/review')
  await page.getByRole('button', { name: /采购合同 · 多项风险/ }).click()
  await page.waitForURL(/\/contracts\/\d+$/)
  await page.getByRole('button', { name: '执行 AI 预审' }).click()
  await expect(page.getByText('智能审核结果', { exact: true })).toBeVisible()
  await expect(page.locator('.review-panel-heading .tag-outline')).toContainText('v1', {
    timeout: 45000,
  })
  await expect(page.getByRole('button', { name: '重新 AI 预审', exact: true })).toBeEnabled({
    timeout: 90000,
  })
  await page.getByRole('button', { name: '重新 AI 预审', exact: true }).click()
  await expect(page.locator('.review-panel-heading .tag-outline')).toContainText('v2', { timeout: 30000 })
  await expect(page.getByRole('button', { name: '重新 AI 预审', exact: true })).toBeEnabled()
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
