const { chromium } = require('playwright')
const path = require('node:path')
const { pathToFileURL } = require('node:url')
module.exports = async function browserTest(run) {
  const browser = await chromium.launch({
    channel: process.env.BROWSER_CHANNEL || 'chrome',
    headless: true,
  })
  const page = await browser.newPage({ viewport: { width: 1360, height: 870 } })
  page.setDefaultTimeout(6000)
  page.on('pageerror', (error) => {
    console.error(error)
    process.exitCode = 1
  })
  try {
    await page.goto(
      process.env.SENTINELLE_DEMO ||
        pathToFileURL(path.join(__dirname, '..', 'Sentinelle-Archive.html')).href,
    )
    await page.getByText('Accéder aux projets',{exact:false}).first().click()
await page.getByText('Smartphones Morocco', { exact: true }).waitFor()
    await run(page)
  } catch (error) {
    console.error(error)
    process.exitCode = 1
  } finally {
    await browser.close()
  }
}
