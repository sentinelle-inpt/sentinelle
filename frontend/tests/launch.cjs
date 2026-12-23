const run = require('./browser.cjs')
const assert = require('node:assert/strict')
run(async (p) => {
  const click = (s) => p.getByText(s, { exact: true }).first().click()
  const fill = (s, t) => p.getByLabel(s).first().fill(t)
  async function fit() {
    const dims = await p.evaluate(() => [
      document.documentElement.scrollWidth,
      innerWidth,
      location.hash,
    ])
    assert(dims[0] <= dims[1], dims.join(' '))
  }
  await p.setViewportSize({ width: 360, height: 800 })
  await p.evaluate(() => {
    const f = window.fetch
    window.calls = []
    window.fetch = (path, opts) => {
      window.calls.push([path, opts.method])
      return f(path, opts)
    }
  })
  await fill('Search projects', 'fashion')
  assert.equal(await p.locator('.project').count(), 1)
  await fill('Search projects', '')
  await p.getByLabel('list view').click()
  await fit()
  await click('New project')
  await fill('Project name', 'Launch test')
  await fit()
  await click('Next')
  await fill('Business objective', 'Monitor competition')
  await p.getByRole('checkbox', { name: /SWOT analysis/ }).check()
  await fit()
  await click('Next')
  await fill('Keywords', 'laptops, budget')
  await fit()
  await click('Next')
  await fill('Source name', 'Novatel')
  await fill('Source URL', 'http://demo-sites/novatel.html')
  await click('Add source')
  await fit()
  await click('Next')
  await fit()
  await click('Save and launch')
  await p.getByText('Agent log').waitFor()
  await fit()
  await p.screenshot({ path: 'work/launch.png', fullPage: true })
  await p.locator('.history .completed').waitFor({ timeout: 16000 })
  await p.getByText('Cancel', { exact: true }).waitFor({ state: 'detached' })
  const calls = await p.evaluate(() => window.calls.slice())
  console.log('Requests before completion', calls.length)
  assert.deepEqual(
    calls.filter(([path, m]) => m === 'POST').map(([path]) => path.split('/').pop()),
    ['projects', 'sources', 'validate', 'executions'],
  )
  await p.waitForTimeout(2600)
  assert.equal(await p.evaluate(() => window.calls.length), calls.length, 'Polling should stop')
  for (const tab of ['Overview', 'Configuration & Sources', 'Data Explorer', 'Analysis', 'Reports']) {
    await click(tab)
    await p.waitForTimeout(150)
    await fit()
  }
  await p.reload()
  await p.getByText('Download', { exact: true }).waitFor()
  console.log('Mobile launch, archive, navigation and polling passed')
})
