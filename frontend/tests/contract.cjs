const { chromium } = require('playwright')
const assert = require('node:assert/strict')
const path = require('node:path')
const data = require('./contracts/payload-examples.json')
const contract = require('./contracts/api-endpoints-contract.json')
const openapi = require('../openapi.json')
for (const endpoint of contract.endpoints) {
  const operation = openapi.paths[endpoint.path]?.[endpoint.method.toLowerCase()]
  const name = endpoint.method + ' ' + endpoint.path
  assert(operation?.responses[endpoint.response_status], name + ' success status')
  if (endpoint.request_content_type)
    assert(operation.requestBody?.content[endpoint.request_content_type], name + ' content type')
  assert.equal(
    Boolean(operation.security?.length),
    endpoint.auth_required,
    name + ' authentication',
  )
}
const { projects, auth, sources, data_explorer, analysis_and_reports } = data
const run = data.executions.execution_detail_output_200
const project = projects.project_output
const projectPath = '/api/projects/' + project.id
const base = '/api/executions/' + run.id
const routes = {
  'POST /api/auth/register': auth.register_output_201,
  'POST /api/auth/login': auth.login_output_200,
  'GET /api/auth/me': auth.register_output_201,
  'GET /api/projects': [project],
  'POST /api/projects': project,
  ['POST ' + projectPath + '/sources']: sources.add_source_output_201,
  ['POST ' + projectPath + '/validate']: { valid: true, errors: [] },
  ['GET ' + projectPath]: project,
  ['GET ' + projectPath + '/overview']: projects.overview_output,
  ['GET ' + projectPath + '/config']: projects.config_output,
  ['GET ' + projectPath + '/configs']: [projects.config_output],
  ['GET ' + projectPath + '/sources']: [sources.add_source_output_201],
  ['GET ' + projectPath + '/executions']: [projects.overview_output.latest_execution],
  ['GET ' + base]: run,
  ['GET ' + base + '/processed']: data_explorer.processed_page_output_200,
  ['GET ' + base + '/records']: data_explorer.raw_page_output_200,
  ['GET ' + base + '/results']: analysis_and_reports.results_output_200,
  ['GET ' + base + '/reports']: analysis_and_reports.reports_output_200,
}
async function test() {
  const browser = await chromium.launch({ channel: process.env.BROWSER_CHANNEL || 'chrome' })
  try {
    const page = await browser.newPage()
    page.setDefaultTimeout(7000)
    let failLaunch = false
    const wizardWrites = []
    let expired = false,
      filtered = false
    const errors = [],
      calls = new Set()
    page.on('pageerror', (e) => errors.push(e.message))
    await page.route('**/*', async (route) => {
      const req = route.request(),
        url = new URL(req.url()),
        p = url.pathname
      if (!p.startsWith('/api/'))
        return route.fulfill({
          path: path.join(
            __dirname,
            '../dist',
            p.startsWith('/assets/') ? 'assets/' + path.basename(p) : 'index.html',
          ),
        })
      try {
        const endpoint = contract.endpoints.find(
          (e) =>
            e.method === req.method() &&
            new RegExp('^' + e.path.replace(/\{[^}]+\}/g, '[^/]+') + '$').test(p),
        )
        assert(endpoint, p)
        calls.add(p)
        if (endpoint.auth_required)
          assert.equal(req.headers().authorization, 'Bearer ' + auth.login_output_200.access_token)
        if (expired) return route.fulfill({ status: 401, json: { detail: 'Expired' } })
        if (req.method() === 'POST' && p.startsWith('/api/projects')) {
          wizardWrites.push(p)
          if (p === '/api/projects')
            assert.deepEqual(req.postDataJSON(), projects.create_project_input)
          if (p.endsWith('/sources')) assert.deepEqual(req.postDataJSON(), sources.add_source_input)
          if (p.endsWith('/executions') && failLaunch)
            return route.fulfill({ status: 422, json: data.executions.launch_error_422 })
        }
        if (p.endsWith('/register')) assert.deepEqual(req.postDataJSON(), auth.register_input)
        if (p.endsWith('/login')) {
          assert(req.headers()['content-type'].startsWith(endpoint.request_content_type))
          assert.deepEqual(
            Object.fromEntries(new URLSearchParams(req.postData())),
            Object.fromEntries(new URLSearchParams(auth.login_input_form_urlencoded)),
          )
        }
        if (p.endsWith('/records') && url.searchParams.has('source_id'))
          filtered = url.searchParams.get('source_id') === sources.add_source_output_201.id
        if (p.endsWith('/evidence')) {
          assert.equal(
            url.searchParams.get('key'),
            data_explorer.raw_page_output_200.items[0].raw_storage_key,
          )
          return route.fulfill({ contentType: 'text/plain', body: '<h1>Archived HTML</h1>' })
        }
        if (p.endsWith('/download'))
          return route.fulfill({ contentType: 'application/pdf', body: 'sample' })
        const json = routes[req.method() + ' ' + p]
        assert(json, p)
        return route.fulfill({ status: endpoint.response_status, json })
      } catch (e) {
        console.error(e)
        errors.push(e.message)
        return route.fulfill({ status: 500 })
      }
    })
    await page.goto('http://sentinelle.test/')
    const click = (t) => page.getByText(t, { exact: true }).first().click()
    await page
      .getByRole('link', { name: /Se connecter/ })
      .first()
      .click()
    await page.waitForURL('**/login')
    await page.getByRole('heading', { name: 'Welcome back' }).waitFor()
    assert.equal(await page.getByLabel('Full name').count(), 0)
    await page.getByRole('link', { name: 'Register' }).click()
    await page.waitForURL('**/register')
    await page.getByRole('heading', { name: 'Create an account' }).waitFor()
    for (const [name, v] of Object.entries(auth.register_input))
      await page.locator('input[name=' + (name === 'full_name' ? 'name' : name) + ']').fill(v)
    await page.getByRole('button', { name: 'Create account' }).click()
    await click('Open project')
    await click('Configuration & Sources')
    await page.getByLabel('Maximum items per source').waitFor()
    await page.getByText('AtlasMobile Catalog', { exact: true }).waitFor()
    await click('Data Explorer')
    await page.getByText('Samsung Galaxy S26', { exact: true }).waitFor()
    await page.getByRole('button', { name: 'Raw records' }).click()
    await page.getByLabel('Filter by source').selectOption(sources.add_source_output_201.id)
    await click('HTML')
    await page.locator('dialog pre').getByText('<h1>Archived HTML</h1>').waitFor()
    await click('Close')
    await click('Analysis')
    await page.getByText('high', { exact: true }).waitFor()
    await page.getByText('Demo catalog contains 3 fictional retailers.').waitFor()
    await click('Reports')
    await Promise.all([page.waitForEvent('download'), click('Download')])
    assert(filtered)
    for (const p of ['/api/auth/me', projectPath + '/config', projectPath + '/configs'])
      assert(calls.has(p))
    expired = true
    await click('Projects')
    await page.waitForURL('**/login')
    assert.equal(await page.evaluate(() => sessionStorage.getItem('sentinelle.m2.session')), null)
    expired = false
    await page.getByLabel('Email').fill(auth.register_input.email)
    await page.getByLabel('Password').fill(auth.register_input.password)
    await page.getByRole('button', { name: 'Log in', exact: true }).click()
    await page.waitForURL('**/projects')
    assert.equal(
      await page.evaluate(() => sessionStorage.getItem('sentinelle.m2.session')),
      auth.login_output_200.access_token,
    )
    failLaunch = true
    const { name, description, industry, config } = projects.create_project_input
    const source = sources.add_source_input
    await click('New project')
    const fill = (label, value) => page.getByLabel(label).fill(value)
    await fill('Project name', name)
    await fill('Description', description)
    await fill('Industry', industry)
    await click('Next')
    await fill('Business objective', config.objective)
    for (const label of [/Price monitoring/, /SWOT analysis/, /News trends/])
      await page.getByRole('checkbox', { name: label }).check()
    await click('Next')
    await fill('Research topics', config.collection.topics.join(', '))
    await fill('Keywords', config.collection.keywords.join(', '))
    await fill('Region', config.collection.geography)
    await page.getByLabel('Language').selectOption(config.collection.language)
    await page.getByLabel('Time range').selectOption(String(config.collection.time_range_days))
    await fill('Maximum items per source', String(config.collection.max_items_per_source))
    await click('Next')
    await fill('Source name', source.name)
    await fill('Source URL', source.url)
    await fill('Competitor', source.competitor)
    await page.getByLabel('Source type').selectOption(source.source_type)
    await fill('Wait for selector', source.wait_for)
    await click('Extraction schema (JSON)')
    await fill('Extraction schema', JSON.stringify(source.extraction_schema))
    await click('Next')
    await click('Save and launch')
    await page.getByRole('alert').getByText('Add at least one source.', { exact: false }).waitFor()
    assert.deepEqual(wizardWrites, [
      '/api/projects',
      projectPath + '/sources',
      projectPath + '/validate',
      projectPath + '/executions',
    ])
    assert.deepEqual(errors, [])
    console.log('Contract examples passed')
  } finally {
    await browser.close()
  }
}
test().catch((e) => {
  console.error(e)
  process.exitCode = 1
})
