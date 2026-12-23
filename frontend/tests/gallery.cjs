const run = require('./browser.cjs')
const assert = require('node:assert/strict')
run(async (p) => {
  const button = (name) => p.getByRole('button', { name, exact: true })
  const caption = (name) => p.locator('.caption h2').getByText(name, { exact: true }).waitFor()
  for (const [width, height] of [
    [1360, 870],
    [1280, 720],
    [1440, 900],
    [1920, 1080],
    [1024, 768],
    [390, 844],
    [360, 800],
    [320, 640],
  ]) {
    await p.setViewportSize({ width, height })
    const [w, h] = await p.evaluate(() => [
      document.documentElement.scrollWidth,
      document.documentElement.scrollHeight,
    ])
    console.log('viewport', width, height, 'content', w, h)
    assert(w <= width)
    if (width >= 1280) assert(h <= height + 1)
  }
  await p.setViewportSize({ width: 1360, height: 870 })
  await button('Next project').click()
  await caption('Fashion retail')
  await p.keyboard.press('ArrowLeft')
  await caption('Smartphones Morocco')
  await p.keyboard.press('ArrowLeft')
  await caption('Beauty & skincare')
  await button('Previous project').click()
  await caption('Student laptops')
  await p.waitForTimeout(800)
  const rect = await p.locator('.shelf').boundingBox()
  const x = rect.width * 0.5,
    y = rect.y + rect.height * 0.5
  await p.mouse.move(x, y)
  await p.mouse.down()
  await p.mouse.move(x - 130, y, { steps: 8 })
  await p.mouse.up()
  await caption('Beauty & skincare')
  await p.getByLabel('Project status').selectOption('Draft')
  await caption('Fibre broadband')
  await button('grid view').click()
  assert.equal(await p.locator('.project').count(), 2)
  await p.getByLabel('Search projects').fill('zzzzz')
  await button('Clear filters').click()
  assert.equal(await p.locator('.project').count(), 6)
  await button('gallery view').click()
  await button('Select Fashion retail').click()
  await caption('Fashion retail')
  await p.getByRole('link', { name: 'Open project', exact: true }).click()
  await p.getByText('Configuration & Sources').waitFor()
  console.log('Gallery, drag, filters, shortcuts and project navigation passed')
})
