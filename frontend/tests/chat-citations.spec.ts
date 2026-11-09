import { expect, test, type Page } from '@playwright/test'

const sourceText = '3.2 知识产权\n研究成果归属由各方另行书面约定。'
function detail(id = 1, version = 2, ambiguous = false) {
  const clauses = [
    {
      id: version * 100 + 1,
      clause_number: '前言',
      clause_title: '科研合作协议',
      clause_text: '科研合作协议\n甲方与乙方开展合作研究。',
      page_start: 1,
      page_end: 1,
      bbox: null,
    },
    {
      id: version * 100 + 2,
      clause_number: '三、',
      clause_title: '三、 经费使用',
      clause_text: '三、 经费使用\n双方按约定比例投入经费。',
      page_start: 2,
      page_end: 2,
      bbox: null,
    },
    {
      id: version * 100 + 3,
      clause_number: '3.2',
      clause_title: '3.2 知识产权',
      clause_text: version === 1 ? sourceText : '3.2 知识产权\n研究成果归甲方所有。',
      page_start: 3,
      page_end: 3,
      bbox: null,
    },
  ]
  if (ambiguous) clauses.push({ ...clauses[2], id: 999, page_start: 4, page_end: 4 })
  return {
    id,
    review_version: version,
    name: `科研合作协议${id}`,
    original_filename: '科研合作协议.docx',
    file_type: 'docx',
    status: 'COMPLETED',
    contract_type: 'COOPERATION',
    reviewed_at: '2026-11-06T09:00:00+08:00',
    risk_score: 50,
    warnings: [],
    pages: [1, 2, 3, 4].map((page) => ({
      id: page,
      page_number: page,
      width: 0,
      height: 0,
      image_path: null,
      blocks: [],
      normalized_text: '',
      extraction_method: 'DOCX_LOGICAL',
    })),
    clauses,
    elements: [],
    risks: [],
    missing_clauses: [],
    clause_comparisons: [],
    visual_findings: [],
    classification: {},
    score_breakdown: {},
    summary: { overall_assessment: '请人工核对条款。' },
    task: { id: 1, status: 'SUCCESS', provider: 'mock', model: 'mock', result_snapshot: {} },
  }
}

async function setup(
  page: Page,
  options: {
    fail?: boolean
    references?: string[]
    version?: number
    ambiguous?: boolean
    wrongVersion?: boolean
  } = {},
) {
  const requests: { path: string; version: string | null; method: string }[] = []
  let failure = Boolean(options.fail)
  await page.addInitScript(() => localStorage.setItem('scr_token', 'mock-citation-token'))
  await page.route('**/api/v1/**', async (route) => {
    const req = route.request(),
      url = new URL(req.url()),
      path = url.pathname.replace('/api/v1', '')
    requests.push({ path, version: url.searchParams.get('version'), method: req.method() })
    let body: unknown = []
    if (path === '/auth/me')
      body = { id: 1, username: 'reviewer', display_name: '测试审核员', role: 'REVIEWER' }
    if (path === '/llm/models')
      body = { default_provider: 'mock', server_session_id: 'citation-test', profiles: [] }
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
          name: `科研合作协议${id}`,
          contract_type: 'COOPERATION',
          review_version: 2,
        })),
      }
    const contract = path.match(/^\/contracts\/(\d+)$/)
    if (contract) {
      if (failure && url.searchParams.has('version')) {
        failure = false
        await route.fulfill({ status: 503, json: { message: '原文暂不可用，请重试' } })
        return
      }
      body = detail(
        Number(contract[1]),
        options.wrongVersion ? 2 : Number(url.searchParams.get('version') || 2),
        options.ambiguous,
      )
    }
    if (/\/chat\/sessions$/.test(path))
      body = [
        {
          id: path.includes('/2/') ? 22 : 11,
          title: '合同细节与修改建议',
          contract_id: path.includes('/2/') ? 2 : 1,
        },
      ]
    if (/\/chat\/sessions\/\d+\/messages$/.test(path))
      body = [
        {
          id: 1,
          role: 'assistant',
          content: '知识产权归属及经费安排需要结合对应原文核对。以下引用仅用于说明回答依据。',
          provider: 'mock',
          model: 'mock',
          review_version: options.version ?? 1,
          citations: options.references || ['3.2', '三、', '前言'],
          revision: null,
        },
      ]
    await route.fulfill({ json: body })
  })
  return requests
}

test('citations have descriptive names, pages and an expandable original-text preview', async ({ page }) => {
  const requests = await setup(page)
  await page.goto('/chat')
  const sources = page.getByRole('region', { name: '回答的原文依据' })
  await expect(sources).toContainText('原文依据')
  await expect(sources).toContainText('3 处')
  await expect(sources).toContainText('章节三 · 经费使用')
  await expect(sources).toContainText('合同前言 · 科研合作协议')
  const reference = sources.getByRole('button', { name: '查看原文依据：条款 3.2 · 知识产权', exact: true })
  await expect(reference).toContainText('逻辑第 3 页')
  await reference.click()
  await expect(reference).toHaveAttribute('aria-expanded', 'true')
  await expect(page.getByRole('region', { name: '引用原文预览' })).toContainText(sourceText)
  await expect(page.getByRole('region', { name: '引用原文预览' })).toContainText('不是 AI 生成的修改建议')
  expect(requests.filter((r) => r.path === '/contracts/1')).toHaveLength(1)
  expect(requests.some((r) => r.method === 'POST')).toBe(false)
  await page.screenshot({ path: '../docs/verification/ui-chat-citations-preview.png', fullPage: true })
  await reference.click()
  await expect(page.getByRole('region', { name: '引用原文预览' })).toHaveCount(0)
})

test('standalone citation opens the exact clause in its historical review version', async ({ page }) => {
  await setup(page)
  await page.goto('/chat')
  await page.getByRole('button', { name: '查看原文依据：条款 3.2 · 知识产权', exact: true }).click()
  await page.getByRole('button', { name: '定位到合同原文' }).click()
  await page.waitForURL('**/contracts/1?version=1&clauseId=103')
  await expect(page.locator('.text-clause.active')).toHaveAttribute('data-clause-id', '103')
  await expect(page.locator('.text-clause.active mark')).toHaveText(sourceText)
  await expect(page.locator('.text-clause.active')).not.toContainText('研究成果归甲方所有')
  await page.screenshot({ path: '../docs/verification/ui-chat-citation-location.png', fullPage: true })
})

test('embedded chat reuses the current clause data and locates without an extra detail request', async ({
  page,
}) => {
  const requests = await setup(page, { version: 2 })
  await page.goto('/contracts/1')
  await page.getByRole('tab', { name: 'AI 助手', exact: true }).click()
  const reference = page.getByRole('button', { name: '查看原文依据：条款 3.2 · 知识产权', exact: true })
  await expect(reference).toContainText('逻辑第 3 页')
  await reference.click()
  await page.getByRole('button', { name: '定位到合同原文' }).click()
  await expect(page.locator('.text-clause.active')).toHaveAttribute('data-clause-id', '203')
  expect(requests.filter((r) => r.path === '/contracts/1')).toHaveLength(1)
})

test('failed reference loading is recoverable without replacing the answer', async ({ page }) => {
  await setup(page, { fail: true })
  await page.goto('/chat')
  await page.getByRole('button', { name: '查看原文依据：条款 3.2', exact: true }).click()
  await expect(page.getByRole('alert')).toContainText('原文暂不可用')
  await expect(page.getByRole('button', { name: '定位到合同原文' })).toHaveCount(0)
  await page.getByRole('button', { name: '重新加载原文依据' }).click()
  await expect(page.getByRole('region', { name: '引用原文预览' })).toContainText(sourceText)
  await expect(
    page.getByText('知识产权归属及经费安排需要结合对应原文核对。以下引用仅用于说明回答依据。'),
  ).toBeVisible()
})

test('unmatched and ambiguous references are never guessed or silently navigated', async ({ page }) => {
  await setup(page, { references: ['第九条', '3.2', '3.2'], ambiguous: true })
  await page.goto('/chat')
  await page.getByRole('button', { name: '查看原文依据：第九条', exact: true }).click()
  await expect(page.getByRole('region', { name: '引用原文预览' })).toContainText('不会跳转到相似编号')
  await page.getByRole('button', { name: '查看原文依据：条款 3.2', exact: true }).click()
  await expect(page.getByRole('region', { name: '引用原文预览' })).toContainText('对应多处条款')
  await expect(page.getByRole('button', { name: '定位到合同原文' })).toHaveCount(0)
  await expect(page.locator('.answer-source-links button')).toHaveCount(2)
})

test('reference labels remain keyboard-accessible and wrap on small screens', async ({ page }) => {
  await setup(page)
  await page.emulateMedia({ reducedMotion: 'reduce' })
  await page.goto('/chat')
  const reference = page.getByRole('button', { name: '查看原文依据：条款 3.2 · 知识产权', exact: true })
  await reference.focus()
  await page.keyboard.press('Enter')
  await expect(reference).toHaveAttribute('aria-expanded', 'true')
  for (const width of [1920, 1366, 390]) {
    await page.setViewportSize({ width, height: 900 })
    const fits = await page.locator('.answer-sources').evaluate((el) => el.scrollWidth <= el.clientWidth + 1)
    expect(fits).toBe(true)
  }
  await page.screenshot({ path: '../docs/verification/ui-chat-citations-narrow.png', fullPage: true })
})

test('missing historical version does not borrow the current version', async ({ page }) => {
  const requests = await setup(page, { version: 0, references: ['3.2'] })
  await page.goto('/chat')
  await page.getByRole('button', { name: '查看原文依据：条款 3.2', exact: true }).click()
  await expect(page.getByRole('alert')).toContainText('未记录审核版本')
  expect(requests.filter((r) => r.path === '/contracts/1')).toHaveLength(0)
  await expect(page.getByRole('button', { name: '定位到合同原文' })).toHaveCount(0)
})

test('a mismatched server version is rejected instead of showing unrelated text', async ({ page }) => {
  await setup(page, { wrongVersion: true, references: ['3.2'] })
  await page.goto('/chat')
  await page.getByRole('button', { name: '查看原文依据：条款 3.2', exact: true }).click()
  await expect(page.getByRole('alert')).toContainText('引用原文版本不一致')
  await expect(page.getByRole('region', { name: '引用原文预览' })).not.toContainText('研究成果归甲方所有')
  await expect(page.getByRole('button', { name: '定位到合同原文' })).toHaveCount(0)
})
