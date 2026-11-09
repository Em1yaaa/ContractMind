import { expect, test, type Page } from '@playwright/test'
import fs from 'node:fs'
import path from 'node:path'

const name = '测试启明科技有限公司'
const evidence = { quote: '第一条 签署后支付全部价款。', page_number: 1, clause_number: '第一条', bbox: null }
function graphData(high = false) {
  const risk = {
    level: high ? 'HIGH' : 'REVIEW',
    label: high ? '高风险关注' : '有记录·待核验',
    factors: [{ name: '失信信息', count: 1 }],
    evidence: high
      ? [
          {
            title: '失信信息明细',
            detail: '执行法院：测试法院；案号：测试案号',
            tool: 'get_dishonest_info',
            level: 'HIGH',
          },
        ]
      : [],
    failures: [],
    checked_at: '2026-11-06T01:00:00Z',
    scope: '不是信用评级，不作自动准入决定。',
    rule: '仅有计数不直接标红，核验当前明细。',
  }
  return {
    contract_id: 1,
    review_version: 1,
    parties: [
      {
        id: 'party-1',
        name,
        roles: ['甲方'],
        origins: ['合同原文'],
        evidence: [evidence],
        record_id: 'company1',
        match_status: 'NAME_MATCH',
        risk_assessment: risk,
      },
    ],
    companies: [
      {
        id: 'company1',
        name,
        credit_code: '',
        registration_status: '存续',
        legal_representative: '测试人员',
        registered_address: '测试地址',
        registered_capital: '100万元',
        established_on: '2020-01-01',
        source_title: '企查查 · 工商登记',
        source_url: 'https://www.qcc.com/',
        as_of: '2026-11-06',
        source_kind: 'qcc',
        source_tool: 'get_company_registration_info',
        entity_type: 'ORGANIZATION',
        risk_assessment: risk,
      },
    ],
    relationships: [],
    findings: [
      {
        id: 'payment_acceptance',
        title: '付款与验收顺序需联审',
        reason: '需核对付款与验收的先后顺序。',
        suggestion: '核对条款适用范围。',
        status: 'NEEDS_REVIEW',
        clause_ids: [1, 2],
        evidence: [evidence, { ...evidence, quote: '第二条 验收合格后交付。', clause_number: '第二条' }],
      },
    ],
    entity_graph: {
      nodes: [
        { id: 'contract', label: '测试采购协议', kind: 'contract', status: '当前版本' },
        { id: 'party-1', label: name, kind: 'party', status: '候选', risk_level: high ? 'HIGH' : 'REVIEW' },
        {
          id: 'company-company1',
          label: name,
          kind: 'company',
          status: '企查查资料',
          risk_level: high ? 'HIGH' : 'REVIEW',
        },
      ],
      edges: [
        { source: 'contract', target: 'party-1', kind: 'EVIDENCE', label: '原文识别' },
        { source: 'party-1', target: 'company-company1', kind: 'NAME_MATCH', label: '名称匹配' },
      ],
    },
    clause_graph: {
      nodes: [
        { id: 'clause-1', label: '第一条 付款', kind: 'clause', status: '原文条款' },
        { id: 'clause-2', label: '第二条 验收', kind: 'clause', status: '原文条款' },
        { id: 'payment_acceptance', label: '付款与验收顺序需联审', kind: 'finding', status: '待复核' },
      ],
      edges: [
        { source: 'clause-1', target: 'payment_acceptance', kind: 'EVIDENCE', label: '关联证据' },
        { source: 'clause-2', target: 'payment_acceptance', kind: 'EVIDENCE', label: '关联证据' },
      ],
    },
    warnings: [],
    audit: { lookups: [] },
    coverage: { company_records: 1, matched_records: 1, max_hops: 2, analyzed_clauses: 2, truncated: false },
    external_lookup: 'CONFIGURED',
    limitations: ['不代表全部关联信息，不改变风险评分。'],
    method_reference: 'https://www.sac.net.cn/flfg/zlgz/202307/t20230703_60669.html',
  }
}

async function setup(
  page: Page,
  {
    fail = false,
    high = false,
    admin = false,
    snapshot = undefined,
  }: { fail?: boolean; high?: boolean; admin?: boolean; snapshot?: unknown } = {},
) {
  const calls: { path: string; method: string; body?: Record<string, unknown> }[] = []
  await page.addInitScript(() => localStorage.setItem('scr_token', 'relationship-mock-token'))
  await page.route('**/api/v1/**', async (route) => {
    const request = route.request(),
      path = new URL(request.url()).pathname.replace('/api/v1', '')
    calls.push({
      path,
      method: request.method(),
      body: request.postData() ? request.postDataJSON() : undefined,
    })
    let body: unknown = []
    if (path === '/auth/me')
      body = { id: 1, username: 'reviewer', display_name: '测试审核员', role: admin ? 'ADMIN' : 'REVIEWER' }
    if (path === '/llm/models')
      body = { default_provider: 'mock', server_session_id: 'relationship-test', profiles: [] }
    if (path === '/system/status')
      body = {
        settings: { provider: 'mock' },
        llm: { provider: 'mock', model: 'mock', status: 'CONNECTED', mock: true },
        ocr: {},
        vision: {},
        database: {},
      }
    if (path === '/contracts/1')
      body = {
        id: 1,
        name: '测试采购协议',
        original_filename: '测试.docx',
        file_type: 'docx',
        review_version: 1,
        status: 'COMPLETED',
        contract_type: 'PURCHASE',
        risk_score: 72,
        warnings: [],
        reviewed_at: '2026-11-06T09:00:00+08:00',
        pages: [
          {
            id: 1,
            page_number: 1,
            extraction_method: 'DOCX_LOGICAL',
            image_path: null,
            blocks: [],
            normalized_text: evidence.quote,
            width: 0,
            height: 0,
          },
        ],
        clauses: [1, 2].map((id) => ({
          id,
          clause_number: id === 1 ? '第一条' : '第二条',
          clause_title: '',
          clause_text: id === 1 ? evidence.quote : '第二条 验收合格后交付。',
          page_start: 1,
          page_end: 1,
        })),
        elements: [],
        risks: [],
        visual_findings: [],
        clause_comparisons: [],
        missing_clauses: [],
        task: { id: 1, status: 'SUCCESS', model: 'mock', provider: 'mock', result_snapshot: {} },
        classification: {},
        summary: { overall_assessment: '需人工复核。' },
        score_breakdown: { grade: '高' },
      }
    if (path === '/contracts/1/relationships') {
      if (fail) {
        await route.fulfill({ status: 503, json: { message: '企业关系资料暂不可用' } })
        return
      }
      body = snapshot || graphData(high)
    }
    if (path === '/contracts/1/relationships/lookup') body = { ...graphData(true), cache_hit: true }
    await route.fulfill({ json: body })
  })
  await page.goto('/contracts/1')
  await expect(page.getByRole('button', { name: '查看关联证据' })).toBeVisible()
  return calls
}

test('lazy entry, no external lookup on open, source navigation and unchanged score', async ({ page }) => {
  const calls = await setup(page)
  expect(calls.filter((c) => c.path.includes('relationships'))).toHaveLength(0)
  await page.getByRole('button', { name: '查看关联证据' }).click()
  await expect(page.getByRole('heading', { name: '从单条风险，到关联证据' })).toBeVisible()
  await expect(page.getByText('有记录·待核验').first()).toBeVisible()
  expect(calls.filter((c) => c.method === 'POST')).toHaveLength(0)
  await expect(page.getByRole('button', { name: '导入关系资料' })).toHaveCount(0)
  await page.getByRole('tab', { name: /跨条款联审/ }).click()
  await expect(page.getByRole('heading', { name: '付款与验收顺序需联审' })).toBeVisible()
  await page.screenshot({ path: '../docs/verification/ui-relationship-clauses.png', fullPage: true })
  await page.locator('.relation-evidence').first().click()
  await expect(page.getByRole('dialog')).toHaveCount(0)
  await expect(page.locator('.text-clause mark')).toHaveText(evidence.quote)
  await expect(page.locator('.score-gauge strong')).toHaveText('72')
})

test('explicit consent, minimal default scope, confirmed red label and no automatic extra calls', async ({
  page,
}) => {
  const calls = await setup(page)
  await page.getByRole('button', { name: '查看关联证据' }).click()
  await page.getByRole('button', { name: '查询企查查资料' }).click()
  await expect(page.getByLabel('额外查询股东', { exact: false })).not.toBeChecked()
  await expect(page.getByLabel('核验命中的', { exact: false })).not.toBeChecked()
  await page.getByRole('button', { name: '确认并查询' }).click()
  expect(calls.filter((c) => c.method === 'POST')).toHaveLength(0)
  await page.getByLabel('同意仅将上述名称', { exact: false }).check()
  await page.getByRole('button', { name: '确认并查询' }).click()
  await expect(page.locator('.enterprise-risk.high')).toBeVisible()
  await expect(page.getByRole('status').filter({ hasText: '未重复调用企查查' })).toBeVisible()
  const lookups = calls.filter((c) => c.path.endsWith('/lookup'))
  expect(lookups).toHaveLength(1)
  expect(lookups[0].body).toMatchObject({
    consent: true,
    company_name: name,
    include_relations: false,
    verify_risk: false,
  })
  expect(JSON.stringify(lookups[0].body)).not.toContain('第一条')
  await page.screenshot({ path: '../docs/verification/ui-relationship-enterprise.png', fullPage: true })
})

test('recoverable error without inventing graph data', async ({ page }) => {
  await setup(page, { fail: true })
  await page.getByRole('button', { name: '查看关联证据' }).click()
  await expect(page.getByRole('alert')).toContainText('企业关系资料暂不可用')
  await expect(page.getByRole('button', { name: '重试', exact: true })).toBeVisible()
  await expect(page.locator('.relation-chart')).toHaveCount(0)
})

test('responsive drawer and keyboard route at desktop and small widths', async ({ page }) => {
  await setup(page, { high: true, admin: true })
  await page.getByRole('button', { name: '查看关联证据' }).click()
  await expect(page.locator('.relation-chart canvas')).toBeVisible()
  for (const width of [1920, 1366, 390]) {
    await page.setViewportSize({ width, height: 900 })
    await page.waitForTimeout(180)
    const fits = await page.locator('.el-drawer__body').evaluate((el) => el.scrollWidth <= el.clientWidth + 1)
    expect(fits).toBe(true)
  }
  await page.screenshot({ path: '../docs/verification/ui-relationship-narrow.png', fullPage: true })
  await page.keyboard.press('Escape')
  await expect(page.getByRole('dialog')).toHaveCount(0)
  await expect(page.getByRole('button', { name: '查看关联证据' })).toBeFocused()
})

test('captured real QCC response renders without another paid query', async ({ page }) => {
  test.skip(
    process.env.QCC_UI_SNAPSHOT !== '1',
    'Explicitly opt in to the existing live snapshot; never calls QCC',
  )
  const snapshot = JSON.parse(
    fs.readFileSync(path.resolve('../docs/verification/enterprise-live-ui-snapshot.json'), 'utf8'),
  )
  const calls = await setup(page, { snapshot })
  await page.getByRole('button', { name: '查看关联证据' }).click()
  await expect(page.locator('.relation-detail h3')).toHaveText('企查查科技股份有限公司')
  await expect(page.locator('.enterprise-risk')).toContainText(snapshot.companies[0].risk_assessment.label)
  await expect(page.locator('.relation-detail')).toContainText('企查查 · 工商登记')
  expect(snapshot.companies[0].risk_assessment.factors).toHaveLength(35)
  expect(calls.filter((call) => call.method === 'POST')).toHaveLength(0)
  await page.locator('.el-drawer__body').evaluate((el) => {
    el.scrollTop = 0
  })
  await page.waitForTimeout(400) // Let the drawer's entrance transition settle for the screenshot.
  await page.screenshot({ path: '../docs/verification/ui-enterprise-live.png', fullPage: true })
})
