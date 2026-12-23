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

function build(Index) {
  const idx = new Index()
  for (const entry of segments) idx.addEntry(entry)
  return idx
}

const out = { generated_at: new Date().toISOString(), note: 'D3 strong-CJK channel diagnostic on dev only; threshold derived from dev; official thresholds unchanged', variants: {} }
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
      top_candidate_id: top?.id ?? null,
      top_candidate_rank: top ? 1 : null,
      top_gate_channel: top?.gate_channel ?? null,
      top_strong_channel: top?.strong_channel ?? false,
      top_rare_pass: top?.rare_pass ?? false,
      top_rare_tokens: top?.rare_tokens ?? [],
      top_content_matched: top?.content_matched_count ?? 0,
      accepted: r.accepted,
      verdict: r.verdict ?? (r.accepted ? 'SUPPORT' : 'INSUFFICIENT'),
      accepted_channel: r.accepted_channel ?? null,
      accepted_candidate_id: r.accepted_candidate_id,
      accepted_candidate_rank: r.accepted_candidate_rank,
      accepted_strong_channel: accepted?.strong_channel ?? false,
      accepted_rare_pass: accepted?.rare_pass ?? false,
      accepted_rare_tokens: r.accepted_candidate_rare_tokens ?? [],
      accepted_content_matched: r.accepted_candidate_content_matched ?? 0,
      candidates: r.candidates.map((c, i) => ({
        rank: i + 1,
        id: c.id,
        score: c.score,
        coverage: c.coverage,
        raw_coverage: c.raw_coverage,
        rare_hit: c.rare_hit,
        rare_tokens: c.rare_tokens,
        content_matched_count: c.content_matched_count,
        rare_pass: c.rare_pass,
        strong_channel: c.strong_channel,
        gate_channel: c.gate_channel,
        gatePass: c.id === r.accepted_candidate_id,
      })),
    }
  })
}
writeFileSync(join(outDir, 'dev_d3_diagnosis.json'), JSON.stringify(out, null, 2) + '\n', 'utf8')

const md = ['# D3 dev 诊断：top / accepted 的 rare token 来源、gate_channel、content_matched、rank', '', '合成/匿名 dev 集；仅机制迭代；官方阈值未改。', '']
for (const name of ['B', 'C']) {
  md.push(`## 变体 ${name}`, '', '| qid | expected | verdict | accepted_channel | top id (rank) | top gate/rare/content | accepted id (rank) | accepted gate/rare/content |', '|---|---|---|---|---|---|---|---|')
  for (const row of out.variants[name]) {
    const top = `${row.top_candidate_id ?? '-'} (${row.top_candidate_rank ?? '-'}) ${row.top_gate_channel ?? '-'} rare=[${row.top_rare_tokens.join(',')}] cm=${row.top_content_matched}`
    const acc = `${row.accepted_candidate_id ?? '-'} (${row.accepted_candidate_rank ?? '-'}) ${row.accepted_channel ?? '-'} rare=[${row.accepted_rare_tokens.join(',')}] cm=${row.accepted_content_matched}`
    md.push(`| ${row.qid} | ${row.expected} | ${row.verdict} | ${row.accepted_channel ?? '-'} | ${top} | ${acc} |`)
  }
  md.push('')
}
writeFileSync(join(outDir, 'dev_d3_diagnosis.md'), md.join('\n') + '\n', 'utf8')
console.log(JSON.stringify(out.variants.B.map((r) => ({ qid: r.qid, verdict: r.verdict, channel: r.accepted_channel, top: r.top_candidate_id, topRare: r.top_rare_tokens, topCm: r.top_content_matched, acc: r.accepted_candidate_id, accRank: r.accepted_candidate_rank, accChannel: r.accepted_channel, accRare: r.accepted_rare_tokens, accCm: r.accepted_content_matched })), null, 2))
