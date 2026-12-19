import { expect, test } from '@playwright/test'

test('static shell navigates perspectives and preserves disclosure', async ({ page }) => {
  const errors: string[] = []
  page.on('pageerror', error => errors.push(error.message))
  await page.goto('/')
  await expect(page.getByRole('heading', { level: 1 })).toContainText('From recorded sales')
  await page.getByLabel('Simulation perspective').selectOption('store_owner')
  await expect(page.getByRole('heading', { level: 1 })).toHaveText('Store workspace')
  await page.getByLabel('Simulation perspective').selectOption('customer')
  await expect(page.getByRole('heading', { level: 1 })).toHaveText('Customer workspace')
  await expect(page.getByRole('note')).toContainText('Not Actual Store Sales')
  expect(errors).toEqual([])
})
