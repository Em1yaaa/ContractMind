import { chromium } from 'playwright'
import { mkdir } from 'node:fs/promises'
import { fileURLToPath } from 'node:url'

const baseURL = 'http://127.0.0.1:4173'
const output = fileURLToPath(new URL('../screenshots/', import.meta.url))
const executablePath = process.platform === 'win32'
  ? 'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe'
  : undefined

await mkdir(output, { recursive: true })
const browser = await chromium.launch({ executablePath })

async function capture(name, route, viewport, action) {
  const page = await browser.newPage({ viewport, deviceScaleFactor: 1 })
  await page.goto(`${baseURL}/#/${route}`)
  await page.waitForTimeout(350)
  if (action) await action(page)
  await page.screenshot({ path: `${output}${name}.png`, fullPage: false })
  await page.close()
}

await capture('01-dashboard-1600x900', 'dashboard', { width: 1600, height: 900 })
await capture('02-review-explainable-1920x1080', 'review', { width: 1920, height: 1080 })
await capture('03-standard-comparison-1600x900', 'review', { width: 1600, height: 900 }, async (page) => {
  await page.getByRole('tab', { name: /标准条款/ }).click()
})
await capture('04-visual-review-1600x900', 'review', { width: 1600, height: 900 }, async (page) => {
  await page.getByRole('tab', { name: /视觉审核/ }).click()
})
await capture('05-ai-chat-1600x900', 'chat', { width: 1600, height: 900 })
await capture('06-login-1600x900', 'login', { width: 1600, height: 900 })
await capture('07-upload-images-1366x768', 'upload', { width: 1366, height: 768 }, async (page) => {
  await page.getByRole('tab', { name: /合同照片/ }).click()
})
await capture('08-rules-library-1600x900', 'knowledge', { width: 1600, height: 900 })
await capture('09-contract-center-1600x900', 'contracts', { width: 1600, height: 900 })

await browser.close()
console.log('Captured 9 competition-ready screenshots in ui-prototype/screenshots.')
