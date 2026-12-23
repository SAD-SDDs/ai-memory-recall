// Regression: D's positional long-tail token window with no alias registry must not alter dev/heldout
// outcomes relative to C, except where a tail token used to be front-loaded into the 600-token window.
import { readFileSync, writeFileSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'
import { ArchiveIndex as VariantC } from './variants/c/lib/archive-index.js'
import { ArchiveIndex as VariantD } from './variants/d/lib/archive-index.js'

const here = dirname(fileURLToPath(import.meta.url))
const dataDir = join(here, 'data')
const outDir = join(here, 'out')

function load(name) {
  return JSON.parse(readFileSync(join(dataDir, name), 'utf8'))
}

function build(Index, segments) {
  const idx = new Index({})
  for (const seg of segments) idx.addEntry(seg)
  return idx
}

function runSet(name, segFile, qFile) {
  const segments = load(segFile)
  const queries = load(qFile)
  const c = build(VariantC, segments)
  const d = build(VariantD, segments)
  const rows = queries.map((q) => {
    const rc = c.search(q.cue, 3)
    const rd = d.search(q.cue, 3)
    const sc = rc.verdict ?? (rc.accepted ? 'SUPPORT' : 'INSUFFICIENT')
    const sd = rd.verdict ?? (rd.accepted ? 'SUPPORT' : 'INSUFFICIENT')
    const ic = (rc.items ?? []).map((x) => x.id)
    const id = (rd.items ?? []).map((x) => x.id)
    const cc = (rc.candidates ?? []).map((x) => x.id)
    const cd = (rd.candidates ?? []).map((x) => x.id)
    return {
      id: q.id, category: q.category, cue: q.cue, expected: q.expected,
      status_c: sc, status_d: sd, items_c: ic, items_d: id,
      candidates_c: cc, candidates_d: cd,
      status_changed: sc !== sd || JSON.stringify(ic) !== JSON.stringify(id),
      candidates_changed: JSON.stringify(cc) !== JSON.stringify(cd),
      bestScore_c: rc.bestScore, bestScore_d: rd.bestScore,
      bestCoverage_c: rc.bestCoverage, bestCoverage_d: rd.bestCoverage,
      accepted_c: rc.accepted, accepted_d: rd.accepted,
    }
  })
  return {
    name, queries: rows.length,
    status_changed: rows.filter((r) => r.status_changed).length,
    candidates_changed: rows.filter((r) => r.candidates_changed).length,
    changed_rows: rows.filter((r) => r.status_changed || r.candidates_changed),
    rows,
  }
}

const result = {
  generated_at: new Date().toISOString(),
  note: 'No alias registry loaded; compares C (legacy tokenList truncation) vs D (positional long-tail token window). Old frozen datasets untouched.',
  dev: runSet('dev', 'dev_segments.json', 'dev_queries.json'),
  heldout: runSet('heldout', 'heldout_segments.json', 'heldout_queries.json'),
}
writeFileSync(join(outDir, 'dev_heldout_longtail_regression.json'), JSON.stringify(result, null, 2) + '\n', 'utf8')
const md = []
md.push('# D positional long-tail window regression (no alias registry)')
md.push('')
for (const s of [result.dev, result.heldout]) {
  md.push(`## ${s.name}`)
  md.push(`- queries: ${s.queries}`)
  md.push(`- status/items changed: ${s.status_changed}`)
  md.push(`- candidates changed: ${s.candidates_changed}`)
  for (const r of s.changed_rows) {
    md.push(`- ${r.id} 「${r.cue}」 expected=${r.expected}: C=${r.status_c}/${r.items_c.join(',')} cand=${r.candidates_c.join(',')} → D=${r.status_d}/${r.items_d.join(',')} cand=${r.candidates_d.join(',')} (score ${r.bestScore_c}→${r.bestScore_d}, cov ${r.bestCoverage_c}→${r.bestCoverage_d})`)
  }
  md.push('')
}
writeFileSync(join(outDir, 'dev_heldout_longtail_regression.md'), md.join('\n') + '\n', 'utf8')
console.log(JSON.stringify({ dev: { queries: result.dev.queries, status_changed: result.dev.status_changed, candidates_changed: result.dev.candidates_changed }, heldout: { queries: result.heldout.queries, status_changed: result.heldout.status_changed, candidates_changed: result.heldout.candidates_changed, changed_ids: result.heldout.changed_rows.map((r) => r.id) } }, null, 2))
