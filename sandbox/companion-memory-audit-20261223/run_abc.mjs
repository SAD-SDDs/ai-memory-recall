import { readFileSync, writeFileSync, mkdirSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'

const here = dirname(fileURLToPath(import.meta.url))
const dataDir = join(here, 'data')
const outDir = join(here, 'out')
mkdirSync(outDir, { recursive: true })

const segments = JSON.parse(readFileSync(join(dataDir, 'synthetic_segments.json'), 'utf8'))
const queries = JSON.parse(readFileSync(join(dataDir, 'synthetic_queries.json'), 'utf8'))

const variants = {
  A: (await import('./variants/a/lib/archive-index.js')).ArchiveIndex,
  B: (await import('./variants/b/lib/archive-index.js')).ArchiveIndex,
  C: (await import('./variants/c/lib/archive-index.js')).ArchiveIndex,
}

function build(Index) {
  const idx = new Index()
  for (const e of segments) idx.addEntry(e)
  return idx
}

function summarize(variant, idx) {
  const rows = []
  for (const q of queries) {
    const r = idx.search(q.cue, 3)
    const top = r.items[0] ?? r.candidates[0] ?? null
    const provenanceFlag = variant === 'C' && r.accepted && Boolean(top && top.entry_truncated)
    const verdict = r.accepted
      ? (provenanceFlag ? 'UNREAD' : 'SUPPORT')
      : 'INSUFFICIENT'
    const topKIds = (r.accepted ? r.items : r.candidates).slice(0, 3).map((x) => x.id)
    const goldHitAt3 = q.gold_ids.length > 0 && q.gold_ids.some((id) => topKIds.includes(id))
    rows.push({
      qid: q.id,
      cue: q.cue,
      expected: q.expected,
      trap: q.trap ?? null,
      raw_accepted: r.accepted,
      verdict,
      provenance_flag: provenanceFlag,
      rare_hit: r.rareHit,
      best_score: r.bestScore,
      best_coverage: r.bestCoverage,
      top_id: top?.id ?? null,
      top_truncated: Boolean(top?.entry_truncated),
      gold_hit_at_3: goldHitAt3,
      result_bytes: Buffer.byteLength(JSON.stringify(r)),
      item_count: r.items.length,
      candidate_count: r.candidates.length,
      excerpt_chars: [...r.items, ...r.candidates].reduce((n, x) => n + (x.excerpt?.length ?? 0), 0),
    })
  }
  const support = rows.filter((r) => r.expected === 'support')
  const insufficient = rows.filter((r) => r.expected === 'insufficient')
  const avg = (arr, fn) => (arr.length ? Number((arr.reduce((n, x) => n + fn(x), 0) / arr.length).toFixed(2)) : 0)
  const stats = idx.stats()
  return {
    variant,
    stats,
    metrics: {
      queries: rows.length,
      support_queries: support.length,
      insufficient_queries: insufficient.length,
      recall_at_3: `${support.filter((r) => r.gold_hit_at_3).length}/${support.length}`,
      gold_hit_at_3_count: support.filter((r) => r.gold_hit_at_3).length,
      recall_at_3_rate: support.length ? Number((support.filter((r) => r.gold_hit_at_3).length / support.length).toFixed(4)) : 0,
      correct_support: support.filter((r) => r.verdict === 'SUPPORT').length,
      false_support: insufficient.filter((r) => r.verdict === 'SUPPORT').length,
      raw_false_support: insufficient.filter((r) => r.raw_accepted).length,
      false_conflict: 0,
      false_conflict_note: 'archive-index has no CONFLICT verdict; tracked as 0 / N-A',
      correct_refusal: insufficient.filter((r) => r.verdict === 'INSUFFICIENT').length,
      unread: rows.filter((r) => r.verdict === 'UNREAD').length,
      false_refusal: support.filter((r) => r.verdict === 'INSUFFICIENT').length,
      avg_result_bytes: avg(rows, (r) => r.result_bytes),
      avg_items: avg(rows, (r) => r.item_count),
      avg_candidates: avg(rows, (r) => r.candidate_count),
      avg_excerpt_chars: avg(rows, (r) => r.excerpt_chars),
    },
    rows,
  }
}

const results = Object.fromEntries(
  Object.entries(variants).map(([name, Index]) => [name, summarize(name, build(Index))]),
)

const out = {
  generated_at: new Date().toISOString(),
  note: 'Synthetic/anonymous sandbox only; no production archive/records were read or modified. Default thresholds unchanged across A/B/C.',
  variants: results,
}
writeFileSync(join(outDir, 'abc_baseline.json'), JSON.stringify(out, null, 2) + '\n', 'utf8')

const md = []
md.push('# Synthetic ABC baseline (A=baseline, B=coverage+rareHit fix, C=B+provenance markers)')
md.push('')
md.push('Synthetic/anonymous only. Thresholds unchanged: minScore=0.32, minCoverage=0.35, maxDfRatio=0.35, rareDfRatio=0.05, maxEntryTokens=600, maxEntries=50000.')
md.push('Verdict: raw accepted -> SUPPORT; raw accepted but C top item `entry_truncated` -> UNREAD; otherwise INSUFFICIENT. `false_conflict` is N/A (archive-index has no conflict verdict).')
md.push('')
md.push('| metric | A | B | C |')
md.push('|---|---:|---:|---:|')
const order = [
  ['recall_at_3', (m) => m.recall_at_3],
  ['correct_support /10', (m) => `${m.correct_support}/${m.support_queries}`],
  ['false_support /10', (m) => `${m.false_support}/${m.insufficient_queries}`],
  ['raw_false_support /10', (m) => `${m.raw_false_support}/${m.insufficient_queries}`],
  ['false_conflict', (m) => m.false_conflict],
  ['correct_refusal /10', (m) => `${m.correct_refusal}/${m.insufficient_queries}`],
  ['UNREAD', (m) => m.unread],
  ['false_refusal (support)', (m) => `${m.false_refusal}/${m.support_queries}`],
  ['avg_result_bytes', (m) => m.avg_result_bytes],
  ['avg_items', (m) => m.avg_items],
  ['avg_candidates', (m) => m.avg_candidates],
  ['avg_excerpt_chars', (m) => m.avg_excerpt_chars],
]
for (const [label, fn] of order) {
  md.push(`| ${label} | ${fn(results.A.metrics)} | ${fn(results.B.metrics)} | ${fn(results.C.metrics)} |`)
}
md.push('')
md.push('| index stat | A | B | C |')
md.push('|---|---:|---:|---:|')
for (const key of ['entries', 'distinctTokens', 'postings', 'avgTokensPerEntry', 'entry_truncated_count', 'dropped_entries', 'degraded']) {
  md.push(`| ${key} | ${results.A.stats[key] ?? 'N/A'} | ${results.B.stats[key] ?? 'N/A'} | ${results.C.stats[key] ?? 'N/A'} |`)
}
md.push('')
md.push('Per-query rows are in `out/abc_baseline.json` (including trap labels and raw accepted/verdict).')
writeFileSync(join(outDir, 'abc_baseline.md'), md.join('\n') + '\n', 'utf8')
console.log(JSON.stringify({ A: results.A.metrics, B: results.B.metrics, C: results.C.metrics }, null, 2))
console.log(md.join('\n'))
