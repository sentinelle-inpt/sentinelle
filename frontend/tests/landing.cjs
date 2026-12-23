const { chromium } = require('playwright')
const assert = require('node:assert/strict')
const { pathToFileURL } = require('node:url')
const path = require('node:path')
async function test() {
  const browser = await chromium.launch({
    channel: process.env.BROWSER_CHANNEL || 'chrome',
  })
  try {
    const p = await browser.newPage({ reducedMotion: 'reduce' })
    p.setDefaultTimeout(5000)
    await p.goto(
      pathToFileURL(path.resolve(__dirname, '../Sentinelle-Archive.html')).href,
    )
    await p.getByRole('heading', { level: 1 }).waitFor()
    for (const [width, height] of [
      [1280, 720],
      [390, 844],
    ]) {
      await p.setViewportSize({ width, height })
      await p.screenshot({ path: 'work/home' + width + '.png' })
      assert(
        await p.evaluate(
          () => document.documentElement.scrollWidth <= innerWidth,
        ),
      )
    }
    await p
      .getByRole('button', { name: 'Ouvrir le relevé ↗', exact: true })
      .click()
    const readings = p.getByRole('group', {
      name: 'Relevés de prix en dirhams',
    })
    await readings.getByRole('button', { name: /^2 décembre/ }).click()
    await p.getByText('Prix de départ', { exact: false }).waitFor()
    await readings.getByRole('button', { name: /^14 décembre/ }).click()
    await p.getByText('MAD depuis le 2 déc.', { exact: false }).waitFor()
    await p
      .getByRole('button', { name: 'Refermer le relevé ↖', exact: true })
      .click()
    await p
      .getByRole('button', { name: 'Ouvrir le relevé ↗', exact: true })
      .waitFor()
    const center = p.getByRole('button', {
      name: 'Ouvrir le relevé Galaxy S26',
    })
    const bounds = await center.boundingBox()
    const x = bounds.x + bounds.width / 2
    const y = bounds.y + bounds.height / 2
    await p.mouse.move(x, y)
    await p.mouse.down()
    await p.mouse.move(x - 90, y, { steps: 8 })
    await p.mouse.up()
    await p
      .getByRole('button', {
        name: 'Ouvrir le relevé Ordinateur portable · 16 Go',
      })
      .click()
    await p
      .getByRole('heading', { name: 'Ordinateur portable · 16 Go · NovaTech' })
      .waitFor()
    await readings
      .getByRole('button', { name: /^14 décembre, 9.500 MAD$/ })
      .waitFor()
    await p.getByRole('button', { name: 'Produit suivant' }).click()
    await p
      .getByRole('button', { name: 'Ouvrir le relevé Sérum visage · 30 ml' })
      .focus()
    await p.keyboard.press('ArrowRight')
    await center.waitFor()
    await p.getByRole('button', { name: 'Exemples', exact: true }).click()
    assert(await p.evaluate(() => scrollY > 0))
    await p.getByLabel('Exemple suivant').click()
    await p.getByText('− 450 MAD').waitFor()
    await p.getByText('Retour en haut', { exact: false }).click()
    await p.getByText('Accéder aux projets', { exact: false }).first().click()
    await p.getByText('Smartphones Morocco', { exact: true }).waitFor()
    const phone = await browser.newPage({
      viewport: { width: 390, height: 844 },
      hasTouch: true,
      isMobile: true,
      reducedMotion: 'reduce',
    })
    phone.setDefaultTimeout(7000)
    await phone.goto(
      pathToFileURL(path.resolve(__dirname, '../Sentinelle-Archive.html')).href,
    )
    const cover = phone.getByRole('button', {
      name: 'Ouvrir le relevé Galaxy S26',
    })
    await cover.waitFor()
    const box = await cover.boundingBox()
    const touch = await phone.context().newCDPSession(phone)
    const touchX = Math.round(box.x + box.width / 2)
    const touchY = Math.round(box.y + box.height / 2)
    await touch.send('Input.dispatchTouchEvent', {
      type: 'touchStart',
      touchPoints: [{ x: touchX, y: touchY }],
    })
    for (const delta of [15, 32, 58, 85]) {
      await touch.send('Input.dispatchTouchEvent', {
        type: 'touchMove',
        touchPoints: [{ x: touchX + delta, y: touchY }],
      })
    }
    await touch.send('Input.dispatchTouchEvent', {
      type: 'touchEnd',
      touchPoints: [],
    })
    await phone
      .getByRole('button', { name: 'Ouvrir le relevé Sérum visage · 30 ml' })
      .tap()
    await phone
      .getByRole('heading', { name: 'Sérum visage · 30 ml · Maison Soin' })
      .waitFor()
    await phone.close()
    console.log('Landing page passed')
  } finally {
    await browser.close()
  }
}
test().catch((e) => {
  console.error(e)
  process.exitCode = 1
})
