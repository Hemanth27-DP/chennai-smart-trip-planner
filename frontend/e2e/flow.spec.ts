import AxeBuilder from '@axe-core/playwright'
import { expect, type Page, test } from '@playwright/test'

/** A phone, a timezone far from India (see the config) and the acceptance demo from the brief. */
const password = 'correct horse'
const rupees = async (page: Page) => Number((await page.getByTestId('total').innerText()).replace(/\D/g, ''))

async function accessible(page: Page) {
  const { violations } = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa', 'wcag21aa', 'wcag22aa']).analyze()
  expect(violations.map((v) => `${v.id}: ${v.nodes[0].target}`)).toEqual([])
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)
  expect(overflow, 'page scrolls sideways').toBeLessThanOrEqual(0)
}

async function shot(page: Page, name: string) {
  if (!process.env.SHOTS) return
  await page.evaluate(() => { // photos below the fold load lazily
    const photos = [...document.images]
    for (const i of photos) i.loading = 'eager'
    return Promise.race([Promise.all(photos.map((i) => i.decode().catch(() => {}))), new Promise((r) => setTimeout(r, 1500))])
  }).catch(() => {})
  await page.waitForTimeout(400)
  await page.screenshot({ path: `${process.env.SHOTS}/${test.info().project.name}-${name}.png`, fullPage: true })
}

async function signUp(page: Page) {
  await page.goto('/plan')
  await page.getByRole('link', { name: 'Create account' }).click()
  await page.getByLabel('Name').fill('Asha')
  await page.getByLabel('Email').fill(`asha-${crypto.randomUUID()}@example.com`)
  await page.getByLabel('Password').fill(password)
  await shot(page, 'signup')
  await accessible(page)
  await page.getByRole('button', { name: 'Create account' }).click()
  await expect(page.getByRole('heading', { name: 'Plan your trip' })).toBeVisible()
}

async function fillDemo(page: Page, budget: string) {
  await page.getByLabel('Starting from').selectOption('Mumbai')
  await page.getByLabel('Travellers').selectOption('3')
  await page.getByLabel('Total budget').fill(budget)
  for (const i of ['Heritage', 'Temples', 'Beaches']) await page.getByRole('checkbox', { name: i, exact: true }).check()
}

test('acceptance demo: budget to booking checklist', async ({ page }) => {
  test.slow() // walks through every screen, with an accessibility scan on each
  const errors: string[] = []
  page.on('pageerror', (e) => errors.push(e.message))
  page.on('console', (m) => m.type() === 'error' && errors.push(m.text()))

  await page.route('https://www.youtube-nocookie.com/**', (r) => r.fulfill({ contentType: 'text/html', body: '<title>Video</title>' }))
  await page.goto('/')
  await page.waitForTimeout(2600)
  await shot(page, 'landing')
  await accessible(page)
  await signUp(page)

  // Nothing filled in: errors are shown and focused
  await page.getByRole('button', { name: 'Check my budget' }).click()
  await expect(page.getByText('Enter your total budget in rupees.')).toBeVisible()
  await expect(page.getByText('Choose at least one interest.')).toBeVisible()

  await fillDemo(page, '5000')
  await shot(page, 'form')
  await accessible(page)
  await page.getByRole('button', { name: 'Check my budget' }).click()
  await expect(page.getByRole('heading', { name: 'This budget is too low' })).toBeVisible()
  await expect(page.getByRole('button', { name: 'Build my plans' })).toHaveCount(0)
  await shot(page, 'too-low')
  await accessible(page)

  await page.getByRole('link', { name: 'Change trip details' }).first().click()
  await page.getByLabel('Total budget').fill('15000')
  await page.getByRole('button', { name: 'Check my budget' }).click()
  await expect(page.getByRole('heading', { name: 'Your budget works' })).toBeVisible()
  await shot(page, 'feasible')
  await page.getByRole('button', { name: 'Build my plans' }).click()

  const train = page.getByTestId('plan-train')
  await expect(train).toContainText('under budget')
  await expect(page.getByTestId('plan-flight')).toContainText('over budget')
  await expect(train).toContainText('sample data')
  await expect(train).toContainText('est.')
  await shot(page, 'compare')
  await accessible(page)

  await train.getByRole('link', { name: 'See the train plan' }).click()
  await expect(page.getByRole('heading', { name: 'Your train plan' })).toBeVisible()
  await shot(page, 'plan')
  await accessible(page)

  // Swap a place: the old one goes, the new one appears, the total still adds up
  const swap = page.getByRole('button', { name: /^Swap: / })
  let swapped = ''
  for (let i = 0; i < (await swap.count()) && !swapped; i++) {
    const old = (await swap.nth(i).getAttribute('aria-label'))!.slice(6)
    await swap.nth(i).click()
    const dialog = page.getByRole('dialog')
    await expect(dialog.getByRole('status')).toHaveCount(0)
    const pick = dialog.getByRole('button', { name: /^Choose: / }).first()
    if (await pick.count()) {
      await shot(page, 'swap')
      await accessible(page)
      swapped = (await pick.getAttribute('aria-label'))!.slice(8)
      await pick.click()
      await expect(page.getByRole('heading', { name: swapped, exact: true })).toBeVisible()
      await expect(page.getByRole('heading', { name: old, exact: true })).toHaveCount(0)
    } else await dialog.getByRole('button', { name: 'Close' }).click()
    await expect(dialog).toHaveCount(0)
  }
  expect(swapped).not.toBe('')

  // Rest instead of a place never costs more
  const before = await rupees(page)
  await page.getByRole('button', { name: /^Rest instead: / }).last().click()
  await expect(page.getByRole('button', { name: 'Add a place' })).toBeVisible()
  expect(await rupees(page)).toBeLessThanOrEqual(before)

  // Transport: the current service is marked, and choices that don't fit say why
  await page.getByRole('button', { name: /^Change: Chennai to Mumbai/ }).click()
  await expect(page.getByRole('dialog')).toContainText('Your current choice')
  await shot(page, 'transport')
  await page.keyboard.press('Escape')
  await expect(page.getByRole('dialog')).toHaveCount(0)

  // Place Guide without keys: every tab has content or says why not, and 360° never shows a broken frame
  await page.getByRole('button', { name: /^Place guide: / }).first().click()
  for (const tab of ['Photos', '360°', 'Video', 'Listen']) {
    await page.getByRole('tab', { name: tab }).click()
    await expect(page.getByRole('tabpanel').locator('p, iframe').first()).toBeVisible()
  }
  await page.getByRole('tab', { name: 'Listen' }).press('ArrowRight')
  await expect(page.getByRole('tab', { name: 'Photos' })).toBeFocused()
  await page.getByRole('tab', { name: '360°' }).click()
  await expect(page.locator('iframe')).toHaveCount(0)
  await shot(page, 'guide')
  await accessible(page)
  await page.keyboard.press('Escape')

  await page.getByRole('link', { name: 'Choose this plan' }).locator('visible=true').click()
  await expect(page.getByText('does not book or pay for anything')).toBeVisible()
  await shot(page, 'confirm')
  await accessible(page)
  await page.getByRole('button', { name: 'Choose this plan' }).click()

  await expect(page.getByRole('heading', { name: 'Booking checklist' })).toBeVisible()
  await expect(page.getByText('We can’t see your bookings')).toBeVisible()
  const ticks = page.getByRole('checkbox')
  await expect(ticks).toHaveCount(3)
  await expect(page.getByRole('link', { name: /Open IRCTC/ }).first()).toHaveAttribute('href', /irctc\.co\.in/)
  await expect(page.getByRole('link', { name: /Open Booking\.com/ })).toHaveAttribute('href', /checkin=\d{4}-/)
  await ticks.first().check()
  await expect(page.getByText('1 of 3 done')).toBeVisible()
  await page.reload()
  await expect(ticks.first()).toBeChecked()
  await shot(page, 'booking')
  await accessible(page)

  await page.getByRole('link', { name: 'See the full plan' }).click()
  await expect(page.getByRole('button', { name: /^Swap: / })).toHaveCount(0)
  await page.getByRole('link', { name: 'My trips' }).click()
  await expect(page.getByText('Plan chosen')).toBeVisible()
  await shot(page, 'trips')
  await accessible(page)
  expect(errors).toEqual([])
})

test('three plans from Bengaluru, and pages that need no login', async ({ page }) => {
  await page.goto('/about')
  await expect(page.getByRole('heading', { name: 'How it works' })).toBeVisible()
  await shot(page, 'about')
  await accessible(page)
  await page.goto('/nowhere')
  await expect(page.getByRole('heading', { name: 'Page not found' })).toBeVisible()
  await signUp(page)
  await page.getByLabel('Starting from').selectOption('Bengaluru')
  await page.getByLabel('Total budget').fill('30000')
  await page.getByRole('checkbox', { name: 'Museums' }).check()
  await page.getByRole('checkbox', { name: 'Nature' }).check()
  await page.getByRole('checkbox', { name: 'Semmozhi Poonga' }).check()
  await page.getByRole('button', { name: 'Check my budget' }).click()
  await page.getByRole('button', { name: 'Build my plans' }).click()
  await expect(page.getByRole('article')).toHaveCount(3)
  await shot(page, 'compare-three')
  await accessible(page)
})

test('details from the start page survive signing up', async ({ page }) => {
  await page.goto('/')
  await page.getByRole('button', { name: 'Add Marina Beach to your trip' }).click()
  await page.getByRole('link', { name: 'Shopping 2 places' }).click()
  await expect(page.getByRole('heading', { name: 'Places in Chennai' })).toBeVisible()
  await expect(page.getByRole('heading', { level: 3 })).toHaveCount(2)
  await page.getByRole('button', { name: 'Add Express Avenue Mall to your trip' }).click()
  await expect(page.getByText('2 of 5 places added')).toBeVisible()
  await page.getByRole('radio', { name: 'All' }).check({ force: true })
  await shot(page, 'places')
  await accessible(page)
  await page.getByLabel('Part of the city').selectOption('Outside the city')
  await page.getByLabel('Search by name').pressSequentially('beach')
  await expect(page.getByRole('heading', { level: 3 })).toHaveText(['Covelong Beach'])
  await page.getByLabel('Search by name').fill('nothing here')
  await page.getByRole('button', { name: 'Clear filters' }).click()
  await expect(page.getByRole('heading', { level: 2 })).toHaveCount(6)
  await page.getByLabel('Free entry only').check()
  await page.reload()
  await expect(page.getByLabel('Free entry only')).toBeChecked()
  await page.getByRole('link', { name: 'Chennai Trip Planner' }).click()
  await page.getByLabel('Starting from').selectOption('Delhi')
  await page.getByLabel('Travellers').selectOption('4')
  await page.getByLabel('Total budget').fill('60,000')
  await page.getByRole('button', { name: 'Start planning' }).click()
  await page.getByRole('link', { name: 'Create account' }).click()
  await page.getByLabel('Name').fill('Asha')
  await page.getByLabel('Email').fill(`asha-${crypto.randomUUID()}@example.com`)
  await page.getByLabel('Password').fill(password)
  await page.getByRole('button', { name: 'Create account' }).click()
  await expect(page.getByLabel('Starting from')).toHaveValue('Delhi')
  await expect(page.getByLabel('Travellers')).toHaveValue('4')
  await expect(page.getByLabel('Total budget')).toHaveValue('60000')
  for (const name of ['Beaches', 'Shopping', 'Marina Beach', 'Express Avenue Mall'])
    await expect(page.getByRole('checkbox', { name, exact: true })).toBeChecked()
  await page.getByRole('button', { name: 'Check my budget' }).click()
  await expect(page.getByRole('heading', { name: 'Delhi to Chennai' })).toBeVisible()
  await page.goto('/credits')
  await expect(page.getByText(/^Photo by/).nth(20)).toBeVisible()
  await shot(page, 'credits')
  await accessible(page)
})

test('feedback can be sent, seen again and changed', async ({ page }) => {
  await signUp(page)
  await page.getByRole('link', { name: 'Give feedback' }).click()
  await page.getByRole('button', { name: 'Send feedback' }).click()
  await expect(page.getByText('Choose a rating.')).toHaveCount(5)
  await expect(page.getByRole('radio').first()).toBeFocused()
  const pick = (question: string, n: string) => page.getByRole('group', { name: question }).getByText(n, { exact: true }).click()
  for (const q of ['easy to use', 'matched what I like', 'in real life', 'costs were clear']) await pick(q, '4')
  await pick('plan a trip', '5')
  await page.getByLabel('Anything else?').fill('Clear costs.')
  await shot(page, 'feedback')
  await accessible(page)
  await page.getByRole('button', { name: 'Send feedback' }).click()
  await expect(page.getByText('Your feedback is saved')).toBeVisible()
  await page.reload()
  await expect(page.getByLabel('Anything else?')).toHaveValue('Clear costs.')
  await pick('easy to use', '2')
  await page.getByRole('button', { name: 'Update my feedback' }).click()
  await expect(page.getByText('Your feedback is saved')).toBeVisible()
})

test('errors are explained and can be retried', async ({ page }) => {
  await signUp(page)
  await page.route('**/api/trips', (r) => r.fulfill({ status: 500, body: 'oops' }))
  await page.goto('/trips')
  await expect(page.getByRole('alert')).toContainText('Something went wrong on our side', { timeout: 15_000 })
  await page.unroute('**/api/trips')
  await page.getByRole('button', { name: 'Try again' }).click()
  await expect(page.getByRole('heading', { name: 'No trips yet' })).toBeVisible()
  await page.route('**/api/trips', (r) => r.fulfill({ status: 401, json: { detail: 'Please log in again.' } }))
  await page.reload()
  await expect(page.getByRole('heading', { name: 'Log in' })).toBeVisible()
})
