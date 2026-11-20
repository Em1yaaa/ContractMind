import { chromium } from 'playwright'

const BASE = 'http://127.0.0.1:5174'
const USERS = ['admin', 'reviewer', 'bus1']
const PAGES = [
  { path: '/overview', file: 'overview' },
  { path: '/board', file: 'board' },
]

const browser = await chromium.launch({ channel: 'msedge' })
const page = await browser.newPage({ viewport: { width: 1680, height: 950 }, deviceScaleFactor: 1 })

for (const user of USERS) {
  await page.goto(`${BASE}/login`, { waitUntil: 'networkidle' })
  await page.evaluate(() => localStorage.clear())
  await page.goto(`${BASE}/login`, { waitUntil: 'networkidle' })
  await page.fill('input[type="text"], input[placeholder*="用户名"]', user)
  await page.fill('input[type="password"]', 'admin123')
  await page.click('button[type="submit"], button:has-text("登 录"), button:has-text("登录")')
  await page.waitForTimeout(2600)
  if (page.url().includes('/login')) {
    console.log('LOGIN FAILED', user)
    continue
  }
  for (const p of PAGES) {
    await page.goto(`${BASE}${p.path}`, { waitUntil: 'networkidle' })
    await page.waitForTimeout(4000)
    await page.screenshot({ path: `../output/board_shots/${p.file}_${user}.png` })
    console.log('shot', p.file, user)
  }
}

await browser.close()
