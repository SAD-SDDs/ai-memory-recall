import { readFileSync, writeFileSync, mkdirSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'

const here = dirname(fileURLToPath(import.meta.url))
const dataDir = join(here, 'data')
const outDir = join(here, 'out')
mkdirSync(outDir, { recursive: true })
const segments = JSON.parse(readFileSync(join(dataDir, 'dev_segments.json'), 'utf8'))
const queries = JSON.parse(readFileSync(join(dataDir, 'dev_queries.json'), 'utf8'))
const BModule = await import('./variants/b/lib/archive-index.js')
const CModule = await import('./variants/c/lib/archive-index.js')
const { classifyCueTokens } = BModule

function build(Index) {
  const idx = new Index()
  for (const entry of segments) idx.addEntry(entry)
  return idx
}

const out = { generated_at: new Date().toISOString(), note: 'D1 content-only rareHit diagnostic on dev only; no thresholds changed', variants: {} }
for (const [name, Module] of [['B', BModule], ['C', CModule]]) {
  const idx = build(Module.ArchiveIndex)
  out.variants[name] = queries.map((q) => {
    const r = idx.search(q.cue, 3)
    const top = r.candidates[0] ?? null
    const accepted = r.accepted_candidate_id
      ? r.candidates.find((c) => c.id === r.accepted_candidate_id) ?? null
      : null
    return {
      qid: q.id,
      category: q.category,
      expected: q.expected,
      gold_ids: q.gold_ids ?? [],
      cue: q.cue,
      cue_roles: classifyCueTokens(q.cue),
      top_candidate_id: top?.id ?? null,
      top_candidate_rank: top ? 1 : null,
      top_rare_tokens: top?.rare_tokens ?? [],
      top_rare_hit: top?.rare_hit ?? false,
      accepted: r.accepted,
      verdict: r.verdict ?? (r.accepted ? 'SUPPORT' : 'INSUFFICIENT'),
      accepted_candidate_id: r.accepted_candidate_id,
      accepted_candidate_rank: r.accepted_candidate_rank,
      accepted_rare_tokens: r.accepted_candidate_rare_tokens ?? [],
      candidates: r.candidates.map((c, i) => ({
        rank: i + 1,
        id: c.id,
        score: c.score,
        coverage: c.coverage,
        raw_coverage: c.raw_coverage,
        rare_hit: c.rare_hit,
        rare_tokens: c.rare_tokens,
        gatePass: c.id === r.accepted_candidate_id,
      })),
    }
  })
}
writeFileSync(join(outDir, 'dev_d1_diagnosis.json'), JSON.stringify(out, null, 2) + '\n', 'utf8')

const md = ['# D1 dev 诊断：top / accepted 候选的 rare token 来源与 rank', '', '合成/匿名 dev 集；只用于机制迭代，阈值未改。', '']
for (const name of ['B', 'C']) {
  md.push(`## 变体 ${name}`, '', '| qid | expected | accepted | top id (rank) | top rare_tokens | accepted id (rank) | accepted rare_tokens |', '|---|---|---|---|---|---|---|')
  for (const row of out.variants[name]) {
    md.push(`| ${row.qid} | ${row.expected} | ${row.verdict} | ${row.top_candidate_id ?? '-'} (${row.top_candidate_rank ?? '-'}) | ${row.top_rare_tokens.join(',') || '-'} | ${row.accepted_candidate_id ?? '-'} (${row.accepted_candidate_rank ?? '-'}) | ${row.accepted_rare_tokens.join(',') || '-'} |`)
  }
  md.push('')
}
writeFileSync(join(outDir, 'dev_d1_diagnosis.md'), md.join('\n') + '\n', 'utf8')
console.log(JSON.stringify(out.variants.B.map((r) => ({ qid: r.qid, verdict: r.verdict, top: r.top_candidate_id, topRare: r.top_rare_tokens, acc: r.accepted_candidate_id, accRank: r.accepted_candidate_rank, accRare: r.accepted_rare_tokens })), null, 2))
