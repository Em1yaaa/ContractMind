import { expect, test } from '@playwright/test'
import type { Page } from '@playwright/test'

async function setup(page: Page, fail = false) {
  await page.addInitScript(() => localStorage.setItem('scr_token', 'mock-chat-token'))
  const calls: string[] = []
  let release: (() => void) | undefined
  const gate = new Promise<void>((resolve) => {
    release = resolve
  })
  await page.route('**/api/v1/**', async (route) => {
    const request = route.request()
    const path = new URL(request.url()).pathname.replace('/api/v1', '')
    let body: unknown = []
    if (path === '/auth/me')
      body = { id: 1, display_name: '测试审核员', username: 'reviewer', role: 'REVIEWER' }
    if (path === '/llm/models')
      body = { default_provider: 'mock', server_session_id: 'mock-chat-run', profiles: [] }
    if (path === '/system/status')
      body = {
        settings: { provider: 'mock' },
        llm: { provider: 'mock', model: 'mock', status: 'CONNECTED', mock: true },
        ocr: {},
        vision: {},
        database: {},
      }
    if (path === '/contracts')
      body = {
        items: [1, 2].map((id) => ({
          id,
          name: `测试合同${id}`,
          contract_type: 'PURCHASE',
          review_version: 1,
        })),
      }
    if (path === '/contracts/1')
      body = {
        id: 1,
        review_version: 1,
        pages: [],
        clauses: [
          {
            id: 2,
            clause_number: '第二条',
            clause_title: '第二条 违约责任',
            clause_text: '第二条 乙方承担无限责任。',
            page_start: 1,
            page_end: 1,
            bbox: null,
          },
        ],
      }
    if (/\/chat\/sessions$/.test(path))
      body = request.method() === 'GET' ? [] : { id: 11, title: '合同咨询', contract_id: 1 }
    if (path === '/chat/sessions/11/messages' && request.method() === 'POST') {
      const content = request.postDataJSON().content as string
      calls.push(content)
      if (calls.length === 1) await gate
      if (fail) {
        await route.fulfill({ status: 422, json: { message: '回答未通过原文或修改指令校验，请重试' } })
        return
      }
      body = {
        id: calls.length * 2,
        role: 'assistant',
        content: '已生成建议稿，原合同尚未覆盖。',
        citations: ['第二条'],
        provider: 'mock',
        model: 'mock',
        review_version: 1,
        revision: {
          original_clause: '第二条 乙方承担无限责任。',
          suggested_clause: `第二条 赔偿上限为合同金额的${calls.length === 1 ? '20%' : '25%'}。`,
          changes: ['调整累计责任上限'],
          reason: '按用户要求明确责任边界',
          risk_reduction: '需结合全文人工复核',
        },
      }
    }
    await route.fulfill({ json: body })
  })
  await page.goto('/chat')
  await expect(page.getByRole('heading', { name: '查细节、问风险，逐轮完善条款' })).toBeVisible()
  return { calls, release: () => release?.() }
}

test('pending question, cumulative drafts, reasons and switching contracts', async ({ page }) => {
  const { calls, release } = await setup(page)
  const input = page.getByLabel('合同助手问题')
  await input.fill('把第二条上限改为20%')
  await page.getByRole('button', { name: '发送', exact: true }).click()
  await expect(page.getByLabel('正在发送的问题')).toContainText('改为20%')
  await expect(page.getByRole('button', { name: '新建会话' })).toBeDisabled()
  await input.fill('保留其他内容，再改为25%')
  release()
  await expect(page.locator('.diff-suggested')).toContainText('20%')
  await expect(input).toHaveValue('保留其他内容，再改为25%')
  await page.getByRole('button', { name: '发送', exact: true }).click()
  await expect(page.locator('.diff-suggested').last()).toContainText('25%')
  await expect(page.getByText('按用户要求明确责任边界').last()).toBeVisible()
  await expect(page.getByRole('button', { name: '复制建议条款' })).toHaveCount(2)
  expect(calls).toEqual(['把第二条上限改为20%', '保留其他内容，再改为25%'])
  await expect(page.locator('.chat-message.user')).toHaveCount(2)
  await page.screenshot({ path: '../docs/verification/ui-chat-multiturn.png', fullPage: true })
  await page.getByRole('button', { name: '测试合同2' }).click()
  await expect(page.locator('.revision-diff')).toHaveCount(0)
  await expect(page.getByRole('heading', { name: '查细节、问风险，逐轮完善条款' })).toBeVisible()
})

test('failed grounded response keeps question editable and shows recoverable error', async ({ page }) => {
  const { release } = await setup(page, true)
  await page.getByLabel('合同助手问题').fill('把第二条改为20%')
  await page.getByRole('button', { name: '发送', exact: true }).click()
  release()
  await expect(page.getByRole('alert')).toContainText('未通过原文')
  await expect(page.getByLabel('合同助手问题')).toHaveValue('把第二条改为20%')
  await expect(page.locator('.revision-diff')).toHaveCount(0)
  await expect(page.getByRole('button', { name: '发送', exact: true })).toBeEnabled()
})
