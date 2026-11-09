import { expect, test } from '@playwright/test'

test.describe('ContractMind competition prototype', () => {
  test('dashboard remains composed at the smallest target viewport', async ({ page }) => {
    await page.setViewportSize({ width: 1366, height: 768 })
    await page.goto('/#/dashboard')
    await expect(page.getByRole('heading', { name: '下午好，陈明' })).toBeVisible()
    await expect(page.getByText('五重能力协同，结论直达原文')).toBeVisible()
    const hasHorizontalOverflow = await page.evaluate(() => document.documentElement.scrollWidth > document.documentElement.clientWidth)
    expect(hasHorizontalOverflow).toBeFalsy()
  })

  test('review workbench exposes evidence and every result category', async ({ page }) => {
    await page.setViewportSize({ width: 1600, height: 900 })
    await page.goto('/#/review')
    await expect(page.getByText('原文证据 · 第五条 · 赔偿安排')).toBeVisible()
    await page.getByRole('tab', { name: /关键要素/ }).click()
    await expect(page.getByText('结构化与归一化')).toBeVisible()
    await page.getByRole('tab', { name: /标准条款/ }).click()
    await expect(page.getByText('条款差异分析')).toBeVisible()
    await page.getByRole('tab', { name: /视觉审核/ }).click()
    await expect(page.getByText('辅助核验边界')).toBeVisible()
    await page.getByRole('tab', { name: /审核报告/ }).click()
    await expect(page.getByText('采购合同智能审核报告')).toBeVisible()
  })

  test('multi-image upload can explicitly reorder contract pages', async ({ page }) => {
    await page.setViewportSize({ width: 1600, height: 900 })
    await page.goto('/#/upload')
    await page.getByRole('tab', { name: /合同照片/ }).click()
    const cards = page.locator('.page-thumbnail')
    await expect(cards).toHaveCount(3)
    await cards.nth(0).getByRole('button', { name: /后移/ }).click()
    await expect(cards.nth(0)).toContainText('IMG_20260912_002.jpg')
    await expect(page.getByText('页序将在审核前锁定')).toBeVisible()
  })

  test('login and AI contract chat are interactive static demonstrations', async ({ page }) => {
    await page.setViewportSize({ width: 1600, height: 900 })
    await page.goto('/#/login')
    await expect(page.getByRole('heading', { name: /让每一项合同风险/ })).toBeVisible()
    await page.getByRole('button', { name: '进入企业空间' }).click()
    await expect(page).toHaveURL(/#\/dashboard$/)
    await page.goto('/#/chat')
    await page.getByLabel('合同问题').fill('请给出签署前整改顺序')
    await page.getByRole('button', { name: '发送问题' }).click()
    await expect(page.getByText('已结合合同原文、9 项风险结论')).toBeVisible({ timeout: 3_000 })
  })
})
