import { expect, test } from '@playwright/test'
import type { Page } from '@playwright/test'

test.setTimeout(30000)

async function mockApp(page: Page, localFails = false, localConfigured = true,
  defaultProvider: 'qwen' | 'local' = 'qwen') {
  const requests: { path: string; method: string; provider?: string }[] = []
  await page.addInitScript(() => localStorage.setItem('scr_token', 'mock-browser-test-token'))
  const profiles = {
    default_provider: defaultProvider,
    server_session_id: 'test-server-run-1',
    profiles: [
      { id: 'qwen', label: '千问（云端）', model: 'qwen3.8-max', configured: true, capabilities: {} },
      { id: 'local', label: '本地大模型（自托管）', model: 'Qwen3.8-27B-NVFP4', configured: localConfigured, capabilities: {} },
    ],
  }
  await page.route('**/api/v1/**', async (route) => {
    const request = route.request()
    const path = new URL(request.url()).pathname.replace('/api/v1', '')
    const provider = request.headers()['x-llm-provider'] || defaultProvider
    requests.push({ path, method: request.method(), provider })
    let body: unknown = []
    if (path === '/auth/me') body = { id: 1, display_name: '测试管理员', username: 'admin', role: 'ADMIN' }
    if (path === '/llm/models') body = profiles
    if (path === '/system/status' && provider === 'local' && !localConfigured) {
      await route.fulfill({ status: 400, json: { message: '所选模型尚未配置' } })
      return
    }
    if (path === '/system/status') body = {
      backend: { status: 'UP' }, database: { status: 'CONNECTED', engine: 'mysql' },
      llm: {
        status: provider === 'local' && localFails ? 'ERROR' : 'CONNECTED', provider,
        model: provider === 'local' ? 'Qwen3.8-27B-NVFP4' : 'qwen3.8-max', mock: false,
        detail: 'Mock 连接检查', capabilities: { supports_json: true, supports_vision: false,
          supports_streaming: true, context_length: provider === 'local' ? 262144 : 32768 },
      },
      ocr: { status: 'READY', configured: 'rapid', active: 'rapid', fallback: false, detail: '' },
      vision: { status: 'READY', provider: 'none', cv: 'READY', vlm: 'DISABLED', detail: '' },
      settings: { provider, model: provider === 'local' ? 'Qwen3.8-27B-NVFP4' : 'qwen3.8-max',
        base_url: provider === 'local' ? 'https://local-llm.example/v1' : 'https://cloud.example/v1',
        api_key_configured: true, mock_fallback: false, max_upload_size_mb: 30,
        max_image_upload_count: 50, max_image_batch_size_mb: 100, chunk_size: 6000,
        chunk_overlap: 300, vision_provider: 'none', timezone: 'Asia/Shanghai' },
    }
    if (path === '/contracts/upload') body = { id: 12, name: 'synthetic.docx' }
    if (path === '/contracts/12') body = {
      id: 12, name: 'synthetic.docx', original_filename: 'synthetic.docx', file_type: 'docx',
      file_size: 1024, created_at: '', reviewed_at: null, status: 'UPLOADED',
      workflow_status: 'PENDING_LEGAL', workflow_label: '待法务审核', version: 1,
      review_version: 0, contract_type: 'PURCHASE', risk_score: 0, warnings: [],
      pages: [], clauses: [], elements: [], risks: [], visual_findings: [],
      clause_comparisons: [], missing_clauses: [], task: null,
      summary: {}, score_breakdown: {}, classification: {},
    }
    if (path === '/contracts/12/reviews') body = []
    if (path === '/contracts/12/review-status') body = {
      contract_status: 'UPLOADED', workflow_status: 'PENDING_LEGAL', warnings: [], task: null,
    }
    if (path === '/contracts/12/workflow') body = {
      contract: {
        id: 12, name: 'synthetic.docx', workflow_status: 'PENDING_LEGAL', version: 1,
        review_version: 0, status: 'UPLOADED', contract_type: 'PURCHASE', risk_score: 0,
        file_type: 'docx', file_size: 1024, created_at: '', owner_name: '测试经办人',
      },
      open_review: null, reviews: [], responses: [], versions: [],
      permissions: {
        can_claim: false, can_submit_review: false, can_upload_revision: false,
        can_business_respond: false, can_upload_version: false,
        can_upload_attachment: false, can_view_internal_note: false, can_delete: true,
        last_reviewer_name: '',
      },
    }
    if (path === '/contracts/12/review') {
      await route.fulfill({ status: 409, json: { message: 'Mock：已验证模型路由，不创建真实审核。' } })
      return
    }
    if (path === '/dashboard/statistics') body = { total_contracts: 0, completed: 0, in_progress: 0,
      high_risk_contracts: 0, total_risks: 0, contract_types: {}, risk_levels: {}, top_risks: {}, trend: [] }
    await route.fulfill({ json: body })
  })
  return requests
}

async function selectLocal(page: Page) {
  const selector = page.locator('.model-settings').getByRole('combobox', { name: '选择审核模型' })
  await expect(selector).toBeEnabled()
  await page.locator('.model-settings .model-switcher .el-select__wrapper').click()
  await page.getByRole('option', { name: /本地大模型/ }).click()
}

async function selectCloud(page: Page) {
  await page.locator('.model-settings .model-switcher .el-select__wrapper').click()
  await page.getByRole('option', { name: /千问3.8/ }).click()
  await expect(page.locator('.model-settings')).toContainText('已切换到 qwen3.8-max')
}

function restartedProfiles() {
  return {
    default_provider: 'local', server_session_id: 'test-server-run-2',
    profiles: [
      { id: 'qwen', model: 'qwen3.8-max', configured: true, capabilities: {} },
      { id: 'local', model: 'Qwen3.8-27B-NVFP4', configured: true, capabilities: {} },
    ],
  }
}

test('startup defaults to local, allows cloud switching, and preserves it during the same run', async ({ page }) => {
  await mockApp(page, false, true, 'local')
  await page.goto('/settings')
  await expect(page.locator('.model-settings')).toContainText('Qwen3.8-27B-NVFP4')
  await selectCloud(page)
  await page.reload()
  await expect(page.locator('.model-settings')).toContainText('qwen3.8-max')
  expect(await page.evaluate(() => sessionStorage.getItem('scr_llm_provider'))).toBe('qwen')
})

test('an old saved cloud selection is cleared before checking startup status', async ({ page }) => {
  const requests = await mockApp(page, false, true, 'local')
  await page.addInitScript(() => {
    sessionStorage.setItem('scr_llm_provider', 'qwen')
    sessionStorage.setItem('scr_llm_session', 'previous-server-run')
  })
  await page.goto('/settings')
  await expect(page.locator('.model-settings')).toContainText('Qwen3.8-27B-NVFP4')
  expect(requests.filter(r => r.path === '/system/status').every(r => r.provider === 'local')).toBe(true)
  expect(await page.evaluate(() => sessionStorage.getItem('scr_llm_provider'))).toBeNull()
})

test('restarting the server restores local in an existing tab', async ({ page }) => {
  await mockApp(page, false, true, 'local')
  await page.goto('/settings')
  await expect(page.locator('.model-settings')).toContainText('Qwen3.8-27B-NVFP4')
  await selectCloud(page)
  await page.route('**/api/v1/llm/models', route => route.fulfill({ json: restartedProfiles() }))
  await page.reload()
  await expect(page.locator('.model-settings')).toContainText('Qwen3.8-27B-NVFP4')
  expect(await page.evaluate(() => sessionStorage.getItem('scr_llm_provider'))).toBeNull()
})

test('a restart just before review submission cannot reuse the old cloud header', async ({ page }) => {
  const requests = await mockApp(page, false, true, 'local')
  await page.goto('/settings')
  await expect(page.locator('.model-settings')).toContainText('Qwen3.8-27B-NVFP4')
  await selectCloud(page)
  await page.goto('/review')
  await page.locator('#contract-upload').setInputFiles({ name: 'synthetic.docx',
    mimeType: 'application/vnd.openxmlformats-officedocument.wordprocessingml.document', buffer: Buffer.from('mock') })
  await page.getByRole('button', { name: '提交合同' }).click()
  await page.waitForURL(/\/contracts\/12$/)
  await page.route('**/api/v1/llm/models', route => route.fulfill({ json: restartedProfiles() }))
  await page.getByRole('button', { name: '执行 AI 预审' }).click()
  await expect(page.getByText('Mock：已验证模型路由，不创建真实审核。')).toBeVisible()
  expect(requests.find(r => r.path === '/contracts/12/review')?.provider).toBe('local')
  expect(await page.evaluate(() => sessionStorage.getItem('scr_llm_provider'))).toBeNull()
})

test('unreachable default local is visible and never silently switches to cloud', async ({ page }) => {
  await mockApp(page, true, true, 'local')
  await page.goto('/settings')
  await expect(page.locator('.model-settings')).toContainText('Qwen3.8-27B-NVFP4')
  await expect(page.locator('.model-settings')).toContainText('异常')
  expect(await page.evaluate(() => sessionStorage.getItem('scr_llm_provider'))).toBeNull()
})

test('administrator switches profiles, persists across refresh, and sends the selected review header', async ({ page }) => {
  const requests = await mockApp(page)
  await page.goto('/settings')
  await expect(page.locator('.model-settings')).toContainText('qwen3.8-max')
  await selectLocal(page)
  await expect(page.locator('.model-settings')).toContainText('已切换到 Qwen3.8-27B-NVFP4')
  await expect(page.locator('.model-settings')).toContainText('262,144 tokens')
  expect(await page.evaluate(() => sessionStorage.getItem('scr_llm_provider'))).toBe('local')
  await page.reload()
  await expect(page.locator('.model-settings')).toContainText('Qwen3.8-27B-NVFP4')
  await expect(page.locator('.model-settings')).toContainText('已配置，密钥不在页面显示')
  await page.screenshot({ path: '../docs/verification/ui-model-switching-settings.png', fullPage: true })
  await page.goto('/review')
  await page.locator('#contract-upload').setInputFiles({ name: 'synthetic.docx',
    mimeType: 'application/vnd.openxmlformats-officedocument.wordprocessingml.document', buffer: Buffer.from('mock') })
  await page.getByRole('button', { name: '提交合同' }).click()
  await page.waitForURL(/\/contracts\/12$/)
  await page.getByRole('button', { name: '执行 AI 预审' }).click()
  await expect(page.getByText('Mock：已验证模型路由，不创建真实审核。')).toBeVisible()
  expect(requests.find(r => r.path === '/contracts/12/review' && r.method === 'POST')?.provider).toBe('local')
})

test('failed model check keeps the previous selection and shows a recoverable error', async ({ page }) => {
  await mockApp(page, true)
  await page.goto('/settings')
  await expect(page.locator('.model-settings')).toContainText('qwen3.8-max')
  await selectLocal(page)
  await expect(page.locator('.model-settings').getByRole('alert')).toContainText('已保留原模型')
  expect(await page.evaluate(() => sessionStorage.getItem('scr_llm_provider'))).toBeNull()
  await expect(page.locator('.model-settings')).toContainText('qwen3.8-max')
})

test('model selector remains keyboard accessible without page overflow at desktop and mobile sizes', async ({ page }) => {
  await mockApp(page)
  await page.setViewportSize({ width: 1366, height: 768 })
  await page.goto('/settings')
  await expect(page.locator('.model-settings')).toContainText('qwen3.8-max')
  const selector = page.locator('.model-settings').getByRole('combobox', { name: '选择审核模型' })
  await selector.focus()
  await selector.press('ArrowDown')
  await selector.press('ArrowDown')
  await selector.press('Enter')
  await expect(page.locator('.model-settings')).toContainText('已切换到 Qwen3.8-27B-NVFP4')
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1)).toBe(true)
  await page.setViewportSize({ width: 390, height: 844 })
  await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1)).toBe(true)
  await page.screenshot({ path: '../docs/verification/ui-model-switching-mobile.png', fullPage: true })
})

test('an unavailable saved profile recovers to the server default instead of blocking the selector', async ({ page }) => {
  await mockApp(page, false, false)
  await page.addInitScript(() => sessionStorage.setItem('scr_llm_provider', 'local'))
  await page.goto('/settings')
  await expect(page.locator('.model-settings')).toContainText('已恢复服务器默认模型')
  await expect(page.locator('.model-settings')).toContainText('qwen3.8-max')
  expect(await page.evaluate(() => sessionStorage.getItem('scr_llm_provider'))).toBeNull()
})

test('immersive dashboard exposes the switcher and another tab keeps its own selection', async ({ page, context }) => {
  await mockApp(page)
  await page.setViewportSize({ width: 1600, height: 900 })
  await page.goto('/settings')
  await expect(page.locator('.model-settings')).toContainText('qwen3.8-max')
  await selectLocal(page)
  await expect(page.locator('.model-settings')).toContainText('已切换到 Qwen3.8-27B-NVFP4')
  const other = await context.newPage()
  await mockApp(other)
  await other.goto('/settings')
  await expect(other.locator('.model-settings')).toContainText('qwen3.8-max')
  await page.goto('/')
  await expect(page.locator('.model-panel').getByRole('combobox', { name: '选择审核模型' })).toBeVisible()
  await page.locator('.model-panel').evaluate(async element => {
    await Promise.all(element.getAnimations().map(animation => animation.finished))
  })
  await expect(page.locator('.model-panel .el-select__wrapper')).toBeInViewport({ ratio: 1 })
  await page.screenshot({ path: '../docs/verification/ui-model-switching-dashboard.png', fullPage: true })
  await page.setViewportSize({ width: 1366, height: 768 })
  await expect(page.locator('.model-panel .el-select__wrapper')).toBeInViewport({ ratio: 1 })
  await page.locator('.model-panel .el-select__wrapper').click()
  await page.getByRole('option', { name: /千问3.8/ }).click()
  await expect.poll(() => page.evaluate(() => sessionStorage.getItem('scr_llm_provider'))).toBe('qwen')
})
