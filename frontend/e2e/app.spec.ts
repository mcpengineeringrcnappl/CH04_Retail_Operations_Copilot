import { expect, test } from '@playwright/test'

async function runReview(page) {
  await page.goto('/')
  await expect(page.getByRole('heading', { name: /Keep control of the order/i })).toBeVisible()
  await page.getByRole('button', { name: /Build replenishment review/i }).click()
  await expect(page.getByRole('region', { name: 'Replenishment review' })).toBeVisible()
  await expect(page.getByText('Evidence provenance')).toBeVisible()
}

test('retail review discovers stock and approval creates only a local order draft', async ({ page }) => {
  await runReview(page)
  await page.getByRole('button', { name: 'Preview reorder' }).click()
  await expect(page.getByRole('heading', { name: 'Inspect the exact proposed change' })).toBeVisible()
  await expect(page.getByText('Preview only. No supplier is contacted and no stock is changed until an authorized confirmation.', { exact: true })).toBeVisible()
  await page.getByRole('button', { name: 'Approve sandbox action' }).click()
  await expect(page.getByRole('status').filter({ hasText: /Sandbox purchase-order draft/ })).toBeVisible()
  await page.getByRole('link', { name: 'Orders & history' }).click()
  await expect(page.getByText('Sandbox purchase orders')).toBeVisible()
  await expect(page.getByText(/PO-[A-F0-9]+/).first()).toBeVisible()
})

test('rejecting the exact action preview leaves retail state unchanged', async ({ page }) => {
  await runReview(page)
  await page.getByRole('button', { name: 'Preview reorder' }).click()
  await page.getByRole('button', { name: 'Reject and keep unchanged' }).click()
  await expect(page.getByRole('status').filter({ hasText: 'Preview rejected. No order or stock change was created.' })).toBeVisible()
})

test('all Knowledge Base topics offer seven questions', async ({ page }) => {
  await page.goto('/quiz')
  await expect(page.locator('.quiz-question')).toHaveCount(7)
  for (const title of ['Architecture & Trust Boundaries', 'Workflow & Infographics', 'Explain the Code', 'Tools & Frameworks', 'Term glossary', 'API Contracts']) {
    await page.getByRole('button', { name: new RegExp(title) }).click()
    await expect(page.locator('.quiz-question')).toHaveCount(7)
  }
})

test('API Explorer, MCP discovery and Swagger are live', async ({ page }) => {
  await page.goto('/api')
  await expect(page.getByText(/Retail Operations Copilot API/i)).toBeVisible()
  await expect(page.getByText('/api/v1/approvals/{approval_id}/decision').first()).toBeVisible()
  await page.goto('/capabilities')
  await expect(page.getByRole('heading', { name: 'retail catalogue' })).toBeVisible()
  const swagger = await page.context().newPage()
  await swagger.goto('/docs/')
  await expect(swagger.locator('.swagger-ui .opblock').first()).toBeVisible()
  await swagger.close()
})

test('admin telemetry is role-gated and phone layouts do not overflow', async ({ page }) => {
  await page.goto('/')
  await expect(page.getByRole('link', { name: 'Capability policy' })).toHaveCount(0)
  await page.getByLabel('Demo identity').selectOption('demo-admin')
  await page.getByRole('link', { name: 'Capability policy' }).click()
  await expect(page.getByText('HTTP requests observed')).toBeVisible()
  for (const width of [1440, 390, 320]) {
    await page.setViewportSize({ width, height: 900 })
    for (const route of ['/', '/knowledge/about', '/knowledge/tools', '/knowledge/glossary', '/knowledge/code', '/quiz', '/api']) {
      await page.goto(route)
      await expect(page.locator('h1').first()).toBeVisible()
      expect(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth), `${route} overflows at ${width}px`).toBe(false)
    }
  }
  const last = await page.locator('.sidebar-bottom a').last().textContent()
  expect(last).toContain('Check My Understanding')
})
