import { build } from 'vite'
import { writeFile } from 'node:fs/promises'
const { output } = await build({
  mode: 'rehearsal',
  build: {
    write: false,
    assetsInlineLimit: 5000000,
    modulePreload: false,
    rolldownOptions: { output: { codeSplitting: false } },
  },
})
const script = output.find((x) => x.type === 'chunk').code
const css = output.find((x) => x.fileName.endsWith('.css')).source
if (output.filter((x) => x.type === 'chunk').length !== 1) throw Error('Expected a single script')
await writeFile(
  'Sentinelle-Archive.html',
  `<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Sentinelle · Offline demo</title><style>${css}</style><div id="root"></div><script type="module">${script.replaceAll('</script', '<\\/script')}</script></html>`,
)
