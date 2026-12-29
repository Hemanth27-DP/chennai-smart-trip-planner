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

/** Stands in for YouTube: answers like its player, or reports that the video can't be played. */
async function fakeYouTube(page: Page, event = 'onReady') {
  const body = `<title>Video</title><script>onmessage = (e) => { (window.heard ??= []).push(e.data); parent.postMessage(JSON.stringify({ event: '${event}' }), '*') }</script>`
  await page.route('https://www.youtube-nocookie.com/**', (r) => r.fulfill({ contentType: 'text/html', body }))
}

/** Email isn't set up in the tests, so the page shows the code. */
async function register(page: Page) {
  await page.getByLabel('Name').fill('Asha')
  await page.getByLabel('Email').fill(`asha-${crypto.randomUUID()}@example.com`)
  await page.getByLabel('Password', { exact: true }).fill(password)
  await page.getByRole('button', { name: 'Create account' }).click()
  const code = await page.getByTestId('code').innerText()
  await page.getByLabel('6-digit code').fill(code)
  await page.getByRole('button', { name: 'Confirm email' }).click()
}

async function signUp(page: Page) {
  await page.goto('/plan')
  await page.getByRole('link', { name: 'Create account' }).click()
  await register(page)
  await expect(page.getByRole('heading', { name: 'Plan your trip' })).toBeVisible()
}

async function fillDemo(page: Page, budget: string) {
  await page.getByLabel('Travelling from').selectOption('Mumbai')
  await page.getByLabel('Travellers').selectOption('3')
  await page.getByLabel('Total budget').fill(budget)
  for (const i of ['Heritage', 'Temples', 'Beaches']) await page.getByRole('checkbox', { name: i, exact: true }).check()
}

test('acceptance demo: budget to booking checklist', async ({ page }) => {
  test.slow() // walks through every screen, with an accessibility scan on each
  const errors: string[] = []
  page.on('pageerror', (e) => errors.push(e.message))
  page.on('console', (m) => m.type() === 'error' && errors.push(m.text()))

  await fakeYouTube(page)
  await page.goto('/')
  await page.waitForTimeout(2600)
  await shot(page, 'landing')
  await accessible(page)
  await signUp(page)

  // Nothing filled in: errors are shown and focused
  await page.getByRole('button', { name: 'Build my plans' }).click()
  await expect(page.getByText('Enter your total budget in rupees.')).toBeVisible()
  await expect(page.getByText('Choose at least one interest.')).toBeVisible()

  await fillDemo(page, '3000')
  await expect(page.getByTestId('too-low').locator('visible=true')).toContainText('Budget too low')
  await shot(page, 'form')
  await accessible(page)
  await page.getByRole('button', { name: 'Build my plans' }).click()
  await expect(page.getByRole('heading', { name: 'This budget is too low' })).toBeVisible()
  await expect(page.getByRole('button', { name: 'Build my plans' })).toHaveCount(0)
  await shot(page, 'too-low')
  await accessible(page)

  await page.getByRole('link', { name: 'Change trip details' }).first().click()
  await page.getByLabel('Total budget').fill('15000')
  await page.getByRole('button', { name: 'Build my plans' }).click()

  const train = page.getByTestId('plan-train')
  await expect(train).toContainText('Within budget')
  await expect(page.getByTestId('plan-flight')).toContainText('over budget')
  await expect(train).toContainText('sample data')
  await expect(train).toContainText('est.')
  await shot(page, 'compare')
  await accessible(page)

  await train.getByRole('link', { name: 'View plan: train' }).click()
  await expect(page.getByRole('heading', { name: 'Your train plan' })).toBeVisible()
  await shot(page, 'plan')
  await accessible(page)

  // Swap a place: the old one goes, the new one appears, the total still adds up
  const swap = page.getByRole('button', { name: /^Swap this stop: / })
  let swapped = ''
  for (let i = 0; i < (await swap.count()) && !swapped; i++) {
    const old = (await swap.nth(i).getAttribute('aria-label'))!.slice('Swap this stop: '.length)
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
  await page.getByRole('button', { name: 'Close' }).click()
  await page.getByRole('button', { name: /^Rest at hotel: / }).last().click()
  await expect(page.getByText('Updated.')).toBeVisible()
  await expect(page.getByRole('button', { name: 'Add a place' })).toHaveCount(2)
  expect(await rupees(page)).toBeLessThanOrEqual(before)

  // Transport: the current service is marked, and choices that don't fit say why
  await page.getByRole('button', { name: /^Change: Chennai to Mumbai/ }).click()
  await expect(page.getByRole('dialog')).toContainText('Your current choice', { timeout: 15_000 })
  await shot(page, 'transport')
  await accessible(page)
  await page.keyboard.press('Escape')
  await expect(page.getByRole('dialog')).toHaveCount(0)

  // The ordered costs, and the checks made on the finished plan
  const costs = page.getByRole('complementary', { name: 'Cost breakdown' }).locator('li > div:first-child > span:first-child')
  await expect(costs).toHaveText([/^Journey out/, /^Station to hotel/, /^Hotel · 2 nights|^Hotel · \d night/, /^Entry fees/, /^Local travel/, /^Hotel to station/, /^Journey back/])
  await expect(page.getByRole('region', { name: 'How this plan was checked' }).getByText('Passed')).toHaveCount(5)

  // Place Guide without keys: the facts are there, and tabs with nothing in them (360°, Listen) are not
  await page.getByRole('button', { name: /^Look around: / }).first().click()
  await expect(page.getByRole('dialog').getByText('Opening hours', { exact: true })).toBeVisible()
  await expect(page.getByRole('tab', { name: /360|Listen/ })).toHaveCount(0)
  await shot(page, 'guide')
  await accessible(page)
  await page.keyboard.press('Escape')

  await page.getByRole('link', { name: 'Choose this plan' }).locator('visible=true').click()
  await expect(page.getByText('Nothing has been booked or charged.')).toBeVisible()
  await shot(page, 'confirm')
  await accessible(page)
  await page.getByRole('button', { name: 'Yes, guide me through booking' }).click()

  await expect(page.getByRole('heading', { name: 'Booking checklist' })).toBeVisible()
  await expect(page.getByText('We can’t see what happens on other sites')).toBeVisible()
  const ticks = page.getByRole('checkbox')
  await expect(ticks).toHaveCount(3)
  await expect(page.getByRole('link', { name: /IRCTC/ }).first()).toHaveAttribute('href', /irctc\.co\.in/)
  await expect(page.getByRole('link', { name: /Booking\.com/ })).toHaveAttribute('href', /checkin=\d{4}-/)
  await ticks.first().check()
  await expect(page.getByText('1 of 3 done')).toBeVisible()
  await page.reload()
  await expect(ticks.first()).toBeChecked()
  await shot(page, 'booking')
  await accessible(page)

  await page.getByRole('link', { name: 'See the full plan' }).click()
  await expect(page.getByRole('button', { name: /^Swap this stop: / })).toHaveCount(0)
  await page.getByRole('link', { name: 'My trips' }).click()
  await expect(page.getByText('Booking in progress')).toBeVisible()
  await shot(page, 'trips')
  await accessible(page)

  // Choosing a plan is not final: it can be opened again and changed
  await page.getByRole('link', { name: /^Booking checklist: / }).click()
  await page.getByRole('link', { name: 'Change this plan' }).click()
  await page.getByRole('button', { name: 'Change this plan' }).click()
  await expect(page.getByRole('button', { name: /^Swap this stop: / }).first()).toBeEnabled({ timeout: 15_000 })
  await shot(page, 'reopened')
  await page.goto('/trips')
  await expect(page.getByRole('link', { name: /^Continue planning: / })).toBeVisible()
  expect(errors).toEqual([])
})

test('three plans from Bengaluru, and pages that need no login', async ({ page }) => {
  await page.goto('/about')
  await expect(page.getByRole('heading', { name: 'About', exact: true })).toBeVisible()
  await shot(page, 'about')
  await accessible(page)
  await page.goto('/method')
  await expect(page.getByRole('heading', { name: 'How well it does' })).toBeVisible()
  await page.getByRole('img', { name: /^Score by length of trip/ }).press('ArrowRight')
  await expect(page.getByRole('status')).toContainText('Days: 1')
  await shot(page, 'method')
  await accessible(page)
  await page.goto('/nowhere')
  await expect(page.getByRole('heading', { name: 'Page not found' })).toBeVisible()
  await signUp(page)
  await page.getByLabel('Travelling from').selectOption('Bengaluru')
  await page.getByLabel('Total budget').fill('30000')
  await page.getByRole('checkbox', { name: 'Museums', exact: true }).check()
  await page.getByRole('checkbox', { name: 'Parks and gardens', exact: true }).check()
  await page.getByRole('checkbox', { name: 'Semmozhi Poonga' }).check()
  await page.getByRole('button', { name: 'Build my plans' }).click()
  await expect(page.getByRole('article')).toHaveCount(3)
  await shot(page, 'compare-three')
  await accessible(page)
})

test('details from the start page survive signing up', async ({ page }) => {
  await page.goto('/')
  await page.getByRole('button', { name: 'Add Marina Beach to your trip' }).click()
  await page.getByRole('link', { name: /^Shopping \d+ places$/ }).click()
  await expect(page.getByRole('heading', { name: 'Places in Chennai' })).toBeVisible()
  await expect(page.getByRole('heading', { level: 2 })).toHaveCount(1)
  await page.getByRole('button', { name: 'Add Express Avenue Mall to your trip' }).click()
  await expect(page.getByText('2/5 places added')).toBeVisible()
  await page.getByRole('radio', { name: /^All/ }).check({ force: true })
  await shot(page, 'places')
  await accessible(page)
  await page.getByLabel('Part of the city').selectOption('Outside the city')
  await page.getByLabel('Search by name').pressSequentially('beach')
  await expect(page.getByRole('heading', { level: 3 })).toHaveText(['Covelong Beach'])
  await page.getByLabel('Search by name').fill('nothing here')
  await page.getByRole('button', { name: 'Clear filters' }).click()
  await expect(page.getByRole('heading', { level: 2 }).nth(5)).toBeVisible()
  await page.getByLabel('Free entry only').check()
  await page.reload()
  await expect(page.getByLabel('Free entry only')).toBeChecked()
  await page.getByRole('link', { name: 'Tamil Nadu Trip Planner' }).click()
  await page.getByLabel('Travelling from').selectOption('Delhi')
  await page.getByLabel('Travellers').selectOption('4')
  await page.getByLabel('Total budget').fill('60,000')
  await page.getByRole('button', { name: 'Plan my trip' }).click()
  await page.getByRole('link', { name: 'Create account' }).click()
  await register(page)
  await expect(page.getByLabel('Travelling from')).toHaveValue('Delhi')
  await expect(page.getByLabel('Travellers')).toHaveValue('4')
  await expect(page.getByLabel('Total budget')).toHaveValue('60000')
  for (const name of ['Beaches', 'Shopping', 'Marina Beach', 'Express Avenue Mall'])
    await expect(page.getByRole('checkbox', { name, exact: true })).toBeChecked()
  await page.getByRole('button', { name: 'Build my plans' }).click()
  await expect(page.getByRole('heading', { name: 'Delhi to Chennai' })).toBeVisible()
  await page.goto('/credits')
  await expect(page.getByText(/^Photo by/).nth(20)).toBeVisible()
  await shot(page, 'credits')
  await accessible(page)
})

test('prices show as details are entered, for any destination', async ({ page }) => {
  await fakeYouTube(page)
  await page.goto('/')
  await page.getByLabel('Travelling from').selectOption('Guwahati')
  await page.getByLabel('Going to').selectOption('madurai')
  await expect(page.getByRole('heading', { name: 'What do you want to see in Madurai?' })).toBeVisible()
  await expect(page.getByText(/^From ₹/)).toBeVisible()

  // Dates by keyboard: the first choice is the day out, the second the day back
  await page.getByRole('button', { name: /^Dates: / }).click()
  const calendar = page.getByRole('dialog')
  await expect(calendar.getByRole('button', { name: /leave home/ })).toBeFocused()
  await page.keyboard.press('ArrowRight')
  await page.keyboard.press('Enter')
  await expect(calendar.getByRole('status')).toContainText('up to 7 days')
  await expect(calendar.getByRole('button', { name: 'Use these dates' })).toBeDisabled()
  for (let i = 0; i < 3; i++) await page.keyboard.press('ArrowRight')
  await page.keyboard.press('Enter')
  await shot(page, 'calendar')
  await accessible(page)
  await calendar.getByRole('button', { name: 'Use these dates' }).click()
  await expect(page.getByRole('button', { name: /^Dates: .* 3 nights$/ })).toBeVisible()

  // A budget that is too low is called out while typing, with an amount that would work
  await page.getByLabel('Total budget').pressSequentially('900')
  await expect(page.getByTestId('too-low')).toContainText('Budget too low')
  await shot(page, 'too-low-live')
  await page.getByRole('button', { name: /^Use ₹/ }).click()
  await expect(page.getByText('This budget works.')).toBeVisible()

  // A clip starts silent, and one press turns the sound on
  await page.getByRole('heading', { name: 'Watch Madurai' }).scrollIntoViewIfNeeded()
  await page.getByRole('button', { name: 'Turn sound on' }).click()
  await expect(page.getByRole('button', { name: 'Turn sound off' })).toBeVisible()
  const player = page.frames().find((f) => f.url().includes('youtube-nocookie'))!
  expect(player.url()).toContain('mute=1')
  expect(await player.evaluate(() => (window as unknown as { heard: string[] }).heard.join())).toContain('unMute')
  await accessible(page)
})

test('a video that can’t play gives way to the photo', async ({ page }) => {
  await fakeYouTube(page, 'onError')
  await page.goto('/places?city=ooty')
  await page.getByRole('button', { name: /^Watch clip: / }).first().click()
  await expect(page.getByText('This video can’t play here.')).toBeVisible()
  await expect(page.locator('iframe')).toHaveCount(0)
  await expect(page.getByRole('link', { name: 'Watch on YouTube' })).toBeVisible()
  await accessible(page)
})

test('signing up needs the emailed code, and the password can be shown', async ({ page }) => {
  await page.goto('/signup')
  const email = `asha-${crypto.randomUUID()}@example.com`
  const box = page.getByLabel('Password', { exact: true })
  await page.getByLabel('Name').fill('Asha')
  await page.getByLabel('Email').fill(email)
  await box.fill(password)
  await expect(box).toHaveAttribute('type', 'password')
  await page.getByRole('button', { name: 'Show password' }).click()
  await expect(box).toHaveAttribute('type', 'text')
  await shot(page, 'signup')
  await accessible(page)
  await page.getByRole('button', { name: 'Create account' }).click()
  const code = await page.getByTestId('code').innerText()
  await page.getByLabel('6-digit code').fill(code === '111111' ? '222222' : '111111')
  await page.getByRole('button', { name: 'Confirm email' }).click()
  await expect(page.getByRole('alert')).toBeVisible()
  await shot(page, 'code')
  await accessible(page)

  // Leaving now is fine: the right password later leads back to the code, never past it
  await page.goto('/trips')
  await expect(page.getByRole('heading', { name: 'Log in' })).toBeVisible()
  await page.getByLabel('Email').fill(email)
  await box.fill(password)
  await page.getByRole('button', { name: 'Log in' }).click()
  await expect(page.getByRole('heading', { name: 'Confirm your email' }).or(page.getByRole('alert'))).toBeVisible()
  await expect(page.getByRole('heading', { name: 'My trips' })).toHaveCount(0)
})

test('the plan changes with the transport, hotel and places, and so does the total', async ({ page }) => {
  test.slow()
  await fakeYouTube(page)
  await signUp(page)
  await page.getByLabel('Travelling from').selectOption('Bengaluru')
  await page.getByLabel('Travellers').selectOption('2')
  await page.getByLabel('Total budget').fill('25000')
  await page.getByRole('checkbox', { name: 'Heritage', exact: true }).check()
  await page.getByRole('checkbox', { name: 'Temples', exact: true }).check()
  await page.getByRole('button', { name: 'Build my plans' }).click()
  await page.getByRole('link', { name: 'View plan: train' }).click()

  /** The amount promised before a change is the amount the plan ends up with. */
  const shown = async (mode: string) => Number((await page.getByTestId(`mode-${mode}`).getByText(/^₹[\d,]+$/).innerText()).replace(/\D/g, ''))
  for (const mode of ['bus', 'flight', 'train']) {
    await expect(page.getByRole('button', { name: `Switch to ${mode}` })).toBeEnabled({ timeout: 15_000 })
    const promised = await shown(mode)
    // Hold back the new prices after the last switch, so the scan below also covers the panel while it updates
    if (mode === 'train') await page.route('**/modes', async (r) => { await new Promise((done) => setTimeout(done, 5000)); await r.continue() })
    await page.getByRole('button', { name: `Switch to ${mode}` }).click()
    await expect(page.getByRole('heading', { name: `Your ${mode} plan` })).toBeVisible()
    expect(await rupees(page)).toBe(promised)
    await expect(page.getByText('Updated.')).toBeVisible()
    await page.getByRole('button', { name: 'Close' }).click()
  }
  await expect(page.locator('[aria-busy=true]')).toBeVisible()
  await accessible(page)
  await page.unroute('**/modes')
  await expect(page.locator('[aria-busy=true]')).toHaveCount(0, { timeout: 15_000 })
  await shot(page, 'switched')
  await accessible(page)

  const change = async (row: ReturnType<Page['getByRole']>, name: string) => {
    const before = await rupees(page)
    const text = await row.innerText()
    const amount = Number(/₹([\d,]+) (?:more|less)/.exec(text)?.[1].replace(/\D/g, '') ?? 0) * (text.includes(' less') ? -1 : 1)
    await row.getByRole('button', { name: /^Choose: / }).click()
    await expect(page.getByRole('dialog')).toHaveCount(0)
    expect(Math.abs((await rupees(page)) - before - amount), name).toBeLessThanOrEqual(1)
  }
  const row = (pattern: RegExp) => page.getByRole('dialog').getByRole('listitem').filter({ has: page.getByRole('button', { name: /^Choose: / }) }).filter({ hasText: pattern }).first()

  await page.getByRole('button', { name: 'Change hotel', exact: true }).click()
  await change(row(/more/), 'hotel')
  await page.getByRole('button', { name: 'Add a place', exact: true }).first().click()
  await shot(page, 'add')
  await accessible(page)
  await change(row(/Fits on day/), 'added place')
  await page.getByRole('button', { name: /^Change: Bengaluru to Chennai/ }).click()
  await page.getByRole('dialog').getByRole('button', { name: 'Bus', exact: true }).click()
  await change(row(/./), 'one way by bus')
  await page.getByRole('link', { name: 'All plans for this trip' }).click()
  await expect(page.getByText('Your version')).toBeVisible()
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

test('each traveller’s likes, things to avoid, and practising a delay', async ({ page }) => {
  test.slow()
  await signUp(page)
  await page.getByLabel('Travelling from').selectOption('Bengaluru')
  await page.getByLabel('Travellers').selectOption('3')
  await page.getByLabel('Total budget').fill('30000')
  await page.getByText('Each traveller chooses').click()
  await page.getByLabel('Name or nickname').first().fill('Priya')
  await page.getByLabel('Name or nickname').nth(1).fill('Arun')
  await page.getByRole('button', { name: 'Build my plans' }).click()
  await expect(page.getByText('Choose at least one interest for each traveller')).toBeVisible()
  const pick = (group: string, type: string) => page.getByRole('group', { name: group, exact: true }).getByText(type, { exact: true }).click()
  await pick('Priya likes', 'Temples')
  await pick('Priya avoids', 'Shopping')
  await pick('Arun likes', 'Beaches')
  await pick('Arun likes', 'Shopping')
  await expect(page.getByRole('group', { name: 'Priya avoids', exact: true }).getByRole('checkbox', { name: 'Temples' })).toBeDisabled()
  await expect(page.getByRole('group', { name: 'Priya avoids', exact: true }).locator('label', { hasText: 'Shopping' })).toHaveCSS('background-color', 'rgb(173, 69, 28)')
  await page.getByRole('button', { name: 'Add another traveller' }).click()
  await pick('Traveller 3 likes', 'Museums')
  await page.getByLabel('Single places').selectOption('Marina Beach')
  await expect(page.getByRole('button', { name: 'Stop avoiding Marina Beach' })).toBeVisible()
  await page.getByRole('group', { name: 'Longest single ride' }).getByText('45 min', { exact: true }).click()
  await shot(page, 'wishes')
  await accessible(page)
  await page.getByRole('button', { name: 'Build my plans' }).click()
  await page.getByRole('link', { name: 'View plan: train' }).click()

  const shares = page.getByRole('region', { name: 'Something for everyone' })
  for (const name of ['Priya', 'Arun', 'Traveller 3']) await expect(shares).toContainText(new RegExp(`${name} likes [1-9]\\d* of \\d+ stops`))
  await expect(page.getByText('Nothing you asked to avoid is in it')).toBeVisible()
  await expect(page.getByRole('heading', { name: 'Marina Beach', exact: true })).toHaveCount(0)
  await expect(page.getByText(/^\d.* from your hotel/).first()).toBeVisible()

  // The wishes are still there when the trip is edited
  const plan = page.url()
  await page.getByRole('link', { name: 'All plans for this trip' }).click()
  await page.getByRole('link', { name: 'Change trip details' }).click()
  await expect(page.getByLabel('Name or nickname').first()).toHaveValue('Priya')
  await expect(page.getByRole('radio', { name: '45 min' })).toBeChecked()
  await page.goto(plan)

  // Practice: a two-hour delay moves or drops stops, and saves nothing
  const before = await rupees(page)
  await page.getByText('What if we run late?').click()
  await page.getByText('2 hr', { exact: true }).click()
  await shot(page, 'practice')
  await accessible(page)
  await page.getByRole('button', { name: 'Replan the rest of the day' }).click()
  const dialog = page.getByRole('dialog')
  await expect(dialog.getByText('This is practice')).toBeVisible()
  await expect(dialog.getByRole('button', { name: 'Use this plan' })).toHaveCount(0)
  await shot(page, 'replan')
  await accessible(page)
  await dialog.getByRole('button', { name: 'Close' }).click()
  const skip = page.getByRole('button', { name: /^Skip this: / }).first()
  const name = (await skip.getAttribute('aria-label'))!.slice('Skip this: '.length)
  await skip.click()
  await expect(dialog.getByText(`${name} is taken out.`)).toBeVisible()
  await expect(dialog.getByRole('listitem').filter({ hasText: name })).toHaveCount(0)
  await page.keyboard.press('Escape')
  expect(await rupees(page)).toBe(before)
})
