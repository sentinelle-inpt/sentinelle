const key = 'sentinelle.rehearsal.v1'
const stamp = () => new Date().toISOString()
const id = () => crypto.randomUUID()
const day = (n) => new Date(Date.now() - n * 86400000).toISOString()
const names = [
  [
    'Smartphones Morocco',
    'Compare smartphone prices and stock across Moroccan electronics retailers.',
    'Mobile electronics',
    ['Novatel', 'Atlas Mobile', 'DigiShop'],
  ],
  [
    'Fashion retail',
    'Monitor seasonal collections and promotions across apparel stores.',
    'Fashion',
    ['Lina', 'Studio 22'],
  ],
  [
    'Fibre broadband',
    'Track home internet plans, monthly fees and connection speeds.',
    'Telecom',
    ['Telco One', 'Urban Fibre'],
  ],
  [
    'Coffee & cafés',
    'Follow menu pricing and new drinks in Casablanca and Rabat.',
    'Coffee',
    ['Café Atlas', 'Riad Coffee'],
  ],
  [
    'Student laptops',
    'Compare entry-level laptops and identify affordable models for students.',
    'Computers',
    ['Novatel'],
  ],
  [
    'Beauty & skincare',
    'Study product availability and pricing across online pharmacies.',
    'Beauty',
    ['Parashop'],
  ],
]
function seed() {
  return names.map(([name, description, industry, shops], i) => {
    const pid = id(),
      draft = [2, 4].includes(i)
    const project = {
      name,
      description,
      industry,
      id: pid,
      status: draft ? 'draft' : 'active',
      updated_at: day(i),
    }
    const configs = [
      {
        id: id(),
        version: 2,
        created_at: day(i + 1),
        settings: {
          objective: description,
          collection: {
            topics: [industry, 'Pricing'],
            keywords: [name.split(' ')[0], 'stock'],
            geography: 'Morocco',
            language: 'fr',
          },
          analysis: {
            modules: ['competitor_comparison', 'price_monitoring', 'swot'],
            currency: 'MAD',
          },
        },
      },
      {
        id: id(),
        version: 1,
        created_at: day(i + 6),
        settings: { objective: 'Monitor ' + industry.toLowerCase() + ' prices in Morocco.' },
      },
    ]
    const sources = shops.map((competitor, j) => ({
      id: id(),
      name: competitor,
      competitor,
      url: 'http://demo-sites/' + (i + j === 0 ? 'novatel' : 'shop' + j) + '.html',
      source_type: 'static_page',
      status: 'active',
    }))
    const runs = draft
      ? []
      : [2, 1].map((v) => ({
          id: id(),
          project_id: pid,
          config_version: v,
          status: 'completed',
          stage: 'done',
          created_at: day(i + (v === 2 ? 0 : 4)),
          sources,
        }))
    return { project, configs, sources, runs }
  })
}
let db = JSON.parse(localStorage.getItem(key) || 'null') || seed()
const store = () => localStorage.setItem(key, JSON.stringify(db))
store()
if (!sessionStorage.getItem('demo.opened')) {
  sessionStorage.setItem('sentinelle.m2.session', 'rehearsal')
  sessionStorage.setItem('demo.opened', 'yes')
}
const ok = (x, status = 200) =>
  new Response(JSON.stringify(x), { status, headers: { 'Content-Type': 'application/json' } })
const stages = ['acquisition', 'processing', 'analysis', 'reporting', 'done']
function advance(r) {
  if (r.status !== 'running') return
  const n = Math.min(4, Math.floor((Date.now() - Date.parse(r.created_at)) / 2200))
  r.stage = stages[n]
  if (n === 4) r.status = 'completed'
}
function records(p, r) {
  if (r.status !== 'completed') return []
  const items = /smartphone/i.test(p.project.name)
    ? [
        'Galaxy A56',
        'Redmi Note 14',
        'iPhone 16',
        'Pixel 9',
        'Galaxy S25',
        'Reno 13',
        'Honor 400',
        'iPhone 15',
        'Galaxy A36',
        'Redmi 14C',
      ]
    : Array.from({ length: 10 }, (_, i) => p.project.name + ' · ' + (i + 1))
  return r.sources.flatMap((s, j) =>
    items.slice(0, Math.max(2, 10 - j * 2 - (r.config_version === 1 ? 2 : 0))).map((entity, i) => ({
      id: r.id + '-' + j + '-' + i,
      source_id: s.id,
      entity,
      competitor: s.competitor || s.name,
      price: i === 3 && j === 0 ? null : 1999 + 400 * i + 100 * j + 20 * r.config_version,
      record_type: 'product_offer',
      currency: 'MAD',
      availability: i % 4 ? 'in_stock' : 'out_of_stock',
      language: 'fr',
      attributes: { sample: true },
      source_url: s.url,
    })),
  )
}
function info(p, r) {
  const rows = records(p, r)
  return {
    ...r,
    log: [
      'Offline simulation · no network requests',
      ...stages.slice(0, stages.indexOf(r.stage) + 1).map((s) => '› ' + s),
      r.status,
    ].filter(Boolean),
    tasks: r.sources.map((s, j) => ({
      id: s.id,
      source_name: s.name,
      source_id: s.id,
      task_type: 'acquisition',
      connector: s.source_type,
      status: r.status,
      records: rows.filter((x) => x.source_id === s.id).length,
      notes: [],
    })),
    quality: {
      raw_records: rows.length,
      processed_records: rows.length,
      duplicates_removed: 0,
      completeness: {
        price: rows.length ? rows.filter((x) => x.price !== null).length / rows.length : 0,
      },
      warnings: [],
    },
  }
}
window.fetch = async (path, opt = {}) => {
  const u = new URL(path, 'https://offline.invalid')
  const [, api, type, uid, part, child] = u.pathname.split('/')
  const post = opt.method === 'POST',
    body = opt.body ? JSON.parse(opt.body) : null
  if (api !== 'api') throw Error('Offline rehearsal')
  db.forEach((p) => p.runs.forEach(advance))
  store()
  if (type === 'projects' && !uid) {
    if (!post) return ok(db.map((p) => p.project))
    const { config, ...values } = body
    const project = { ...values, id: id(), created_at: stamp(), updated_at: stamp() }
    db.unshift({
      project,
      configs: [{ version: 1, id: id(), created_at: stamp(), settings: config }],
      sources: [],
      runs: [],
    })
    store()
    return ok(project)
  }
  const p = db.find((p) => p.project.id === uid || p.runs.some((r) => r.id === uid))
  if (!p) return ok({ detail: 'Unknown demo project.' }, 404)
  const { sources, project, configs, runs } = p
  if (type === 'projects') {
    if (!part) {
      if (opt.method === 'DELETE') {
        db.splice(db.indexOf(p), 1)
        store()
        return new Response(null, { status: 204 })
      }
      if (opt.method === 'PATCH') {
        Object.assign(project, body, { updated_at: stamp() })
        store()
      }
      return ok(project)
    }
    if (part === 'overview')
      return ok({
        project,
        sources: sources.length,
        config_version: configs[0].version,
        executions: runs.length,
        latest_execution: runs[0] || null,
      })
    if (part === 'configs') return ok(configs)
    if (part === 'config') {
      if (opt.method === 'GET') return ok(configs[0])
      configs.unshift({
        id: id(),
        version: configs[0].version + 1,
        settings: body,
        created_at: stamp(),
      })
      store()
      return ok(configs[0])
    }
    if (part === 'sources') {
      if (opt.method === 'DELETE') {
        p.sources = sources.filter((s) => s.id !== child)
        store()
        return new Response(null, { status: 204 })
      }
      if (!post) return ok(sources)
      const source = { ...body, id: id(), status: 'active' }
      sources.push(source)
      store()
      return ok(source)
    }
    if (part === 'validate') {
      const errors = []
      if (!sources.length) errors.push('Add a source under Configuration & Sources.')
      if (!configs[0].settings.objective) errors.push('Set a business objective.')
      return ok({ valid: !errors.length, errors })
    }
    if (part === 'executions') {
      if (!post) return ok(runs)
      const run = {
        id: id(),
        project_id: uid,
        created_at: stamp(),
        config_version: configs[0].version,
        status: 'running',
        stage: 'acquisition',
        sources: structuredClone(sources),
      }
      project.status = 'active'
      project.updated_at = stamp()
      runs.unshift(run)
      store()
      return ok(run)
    }
  }
  const r = runs.find((x) => x.id === uid)
  if (!r) return ok({ detail: 'Run not found.' }, 404)
  if (!part) return ok(info(p, r))
  if (part === 'cancel') {
    if (r.status === 'running') r.status = 'cancelled'
    store()
    return ok(r)
  }
  if (part === 'evidence')
    return new Response(
      '<svg xmlns="http://www.w3.org/2000/svg" width="650" height="320"><rect width="650" height="320" fill="#e8f1ff"/><g fill="#123154" font-family="Arial"><text x="38" y="55" font-size="17">OFFLINE DEMO · ILLUSTRATIVE EVIDENCE</text><text x="38" y="150" font-size="32">Sample product listing</text><text x="38" y="220" font-size="18">No external web page was captured.</text></g></svg>',
      { headers: { 'Content-Type': 'image/svg+xml' } },
    )
  if (part === 'results') {
    if (r.status !== 'completed') return ok([])
    const config = p.configs.find((c) => c.version === r.config_version)
    const rows = records(p, r)
    const payloads = {
      competitor_comparison: Object.fromEntries(
        r.sources.map((s) => [
          s.competitor || s.name,
          rows.filter((x) => x.source_id === s.id).length + ' sample listings',
        ]),
      ),
      swot: {
        Strengths: 'Broad sample catalogue',
        Weaknesses: 'Missing price information',
        Opportunities: 'Review stock gaps',
        Threats: 'Competing offers',
      },
      price_monitoring: { Status: 'Sample run. No live prices were collected.' },
      trend_detection: { Status: 'No live RSS feed in the offline demo.' },
    }
    return ok(
      (config?.settings.analysis?.modules || ['competitor_comparison']).map((analysis_type) => ({
        id: analysis_type,
        analysis_type,
        config_version: r.config_version,
        payload: payloads[analysis_type],
      })),
    )
  }
  if (part === 'reports') {
    if (!child)
      return ok(
        r.status === 'completed' ? [{ id: 'sample', format: 'csv', created_at: r.created_at }] : [],
      )
    const quote = (v) =>
      '"' +
      String(v ?? '')
        .replace(/^[=+@-]/, "'$&")
        .replaceAll('"', '""') +
      '"'
    return new Response(
      [
        'Sample competitor,Sample product,Price',
        ...records(p, r).map((x) => [x.competitor, x.entity, x.price].map(quote).join(',')),
      ].join('\r\n'),
      { headers: { 'Content-Type': 'text/csv' } },
    )
  }
  if (part === 'processed' || part === 'records') {
    const query = (u.searchParams.get('search') || '').toLowerCase()
    const data = records(p, r).filter(
      (x) =>
        (!u.searchParams.get('source_id') || x.source_id === u.searchParams.get('source_id')) &&
        (x.competitor + ' ' + x.entity).toLowerCase().includes(query),
    )
    const start = Number(u.searchParams.get('offset') || 0),
      limit = Number(u.searchParams.get('limit') || 25)
    const items = data.slice(start, start + limit).map((x, i) =>
      part === 'processed'
        ? x
        : {
            ...x,
            fields: { product: x.entity, price: x.price, stock: x.availability },
            screenshot_key: x.id,
            content_hash: 'sample-' + (i + 1),
          },
    )
    return ok({ items, total: data.length })
  }
  return ok({ detail: 'Not available in the offline rehearsal.' }, 404)
}
