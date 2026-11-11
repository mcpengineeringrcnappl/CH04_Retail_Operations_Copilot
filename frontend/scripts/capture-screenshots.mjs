import { chromium } from 'playwright'
import { mkdir } from 'node:fs/promises'
import { resolve } from 'node:path'

const base = process.env.WORKBENCH_URL ?? 'http://localhost:5177'
const output = resolve('../docs/screenshots')
await mkdir(output, { recursive: true })
const browser = await chromium.launch({ headless: true })
const page = await browser.newPage({ viewport: { width: 1440, height: 1000 }, deviceScaleFactor: 1, reducedMotion: 'reduce' })
const errors = []
page.on('pageerror', (error) => errors.push(error.message))

async function capture(route, file, fullPage = true) {
  if (route) await page.goto(`${base}${route}`, { waitUntil: 'networkidle' })
  await page.locator('h1').first().waitFor()
  const screenshotStyle = fullPage ? await page.addStyleTag({ content: '.topbar { position: static !important; backdrop-filter: none !important; }' }) : null
  await page.screenshot({ path: resolve(output, file), fullPage, animations: 'disabled' })
  if (screenshotStyle) await screenshotStyle.evaluate((element) => element.remove())
  console.log(`Captured ${file}`)
}

try {
  await capture('/', '01-retail-dashboard.png')
  await page.getByRole('button', { name: /Build replenishment review/i }).click()
  await page.getByRole('region', { name: 'Replenishment review' }).waitFor()
  await capture(null, '02-replenishment-review.png')
  await page.getByRole('button', { name: 'Preview reorder' }).click()
  await page.getByRole('heading', { name: 'Inspect the exact proposed change' }).waitFor()
  await capture(null, '03-action-preview.png')
  await capture('/capabilities', '04-mcp-capabilities.png')
  await capture('/knowledge/about', '05-about-project.png')
  await capture('/knowledge/architecture', '06-architecture.png')
  await capture('/knowledge/code', '07-explain-the-code.png')
  await capture('/knowledge/tools', '08-tools-and-frameworks.png')
  await capture('/knowledge/glossary', '09-term-glossary.png')
  await capture('/quiz', '10-check-understanding.png')
  await capture('/api', '11-api-explorer.png')
  await capture('/docs/', '12-swagger.png')
  await page.goto(`${base}/`, { waitUntil: 'networkidle' })
  await page.getByLabel('Demo identity').selectOption('demo-admin')
  await page.getByRole('link', { name: 'Capability policy' }).waitFor()
  await capture('/admin', '13-admin-observability.png')
  await page.setViewportSize({ width: 390, height: 844 })
  await capture('/', '14-retail-mobile.png')
  if (errors.length) throw new Error(`Browser errors: ${errors.join('; ')}`)
} finally {
  await browser.close()
}
