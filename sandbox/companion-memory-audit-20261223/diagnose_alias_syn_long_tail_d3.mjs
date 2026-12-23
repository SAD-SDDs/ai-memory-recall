// Read-only D3 per-class diagnosis: alias / synonym / long-tail.
// Does not modify variants, thresholds, or frozen inputs.
import { readFileSync, writeFileSync, mkdirSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'

const here = dirname(fileURLToPath(import.meta.url))
const dataDir = join(here, 'data')
const outDir = join(here, 'out')
mkdirSync(outDir, { recursive: true })

const segments = JSON.parse(readFileSync(join(dataDir, 'heldout_segments.json'), 'utf8'))
const queries = JSON.parse(readFileSync(join(dataDir, 'heldout_queries.json'), 'utf8'))
const Module = await import('./variants/c/lib/archive-index.js')

const idx = new Module.ArchiveIndex()
for (const entry of segments) idx.addEntry(entry)
const config = idx.config
const targetCats = new Set(['entity_alias', 'chinese_synonym', 'long_tail'])
const targetQueries = queries.filter((q) => targetCats.has(q.category) && q.expected === 'support')

const rows = []
for (const q of targetQueries) {
  const r = idx.search(q.cue, 3)
  const goldIds = new Set(q.gold_ids ?? [])
  const candidates = r.candidates.map((c, i) => ({
    rank: i + 1,
    id: c.id,
    is_gold: goldIds.has(c.id),
    score: c.score,
    coverage: c.coverage,
    raw_coverage: c.raw_coverage,
    rare_hit: c.rare_hit,
    rare_tokens: c.rare_tokens,
    content_matched_count: c.content_matched_count,
    rare_pass: c.rare_pass,
    strong_channel: c.strong_channel,
    gate_channel: c.gate_channel,
    accepted: c.id === r.accepted_candidate_id,
    gate_reasons: {
      score_ge_minScore: c.score >= config.minScore,
      coverage_ge_minCoverage: c.coverage >= config.minCoverage,
      rare_pass: c.rare_pass,
      strong_channel: c.strong_channel,
      content_matched_ge_5: c.content_matched_count >= 5,
    },
  }))
  const goldRows = candidates.filter((c) => c.is_gold)
  const goldInTop3 = candidates.slice(0, 3).some((c) => c.is_gold)
  rows.push({
    qid: q.id,
    category: q.category,
    cue: q.cue,
    note: q.note,
    gold_ids: q.gold_ids ?? [],
    top_id: r.candidates[0]?.id ?? null,
    gold_in_candidates: goldRows.length > 0,
    gold_in_top3: goldInTop3,
    gold_best_rank: goldRows.length ? Math.min(...goldRows.map((g) => g.rank)) : null,
    accepted: r.accepted,
    accepted_channel: r.accepted_channel ?? null,
    accepted_candidate_id: r.accepted_candidate_id ?? null,
    failure_at: goldInTop3 ? (goldRows.some((g) => g.accepted) ? 'accepted' : 'in_candidate_gate_failed') : 'not_in_top3',
    gold_rows: goldRows,
    top_candidate: candidates[0] ?? null,
    candidates,
  })
}

const out = {
  generated_at: new Date().toISOString(),
  variant: 'C',
  threshold_note: '官方阈值未改；diagnostic read-only；只统计 alias/synonym/long_tail support',
  categories: Object.fromEntries([...targetCats].map((cat) => {
    const catRows = rows.filter((r) => r.category === cat)
    return [cat, {
      queries: catRows.length,
      gold_in_top3: catRows.filter((r) => r.gold_in_top3).length,
      gold_in_candidates: catRows.filter((r) => r.gold_in_candidates).length,
      accepted_gold: catRows.filter((r) => r.accepted && r.gold_rows.some((g) => g.is_gold && g.accepted)).length,
      accepted_any: catRows.filter((r) => r.accepted).length,
      failure_at_counts: catRows.reduce((acc, r) => { acc[r.failure_at] = (acc[r.failure_at] ?? 0) + 1; return acc }, {}),
    }]
  })),
  rows,
}
writeFileSync(join(outDir, 'alias_syn_long_tail_d3_diagnosis.json'), JSON.stringify(out, null, 2) + '\n', 'utf8')

const lines = [
  '# D3 逐类诊断：entity_alias / chinese_synonym / long_tail（只读，旧 heldout，非盲）',
  '',
  '变体 C（与 B 的 gate 相同，多 provenance 字段），官方阈值未改。目标：确认 gold 是“没召回”还是“进了候选但 strong_cjk/coverage/rare 过不了”。',
  '',
  '## 汇总',
  '',
  '| 类别 | 题数 | gold 在 top3 | gold 在候选 | gold 被 accepted | 任一 accepted | 失败阶段 |',
  '|---|---:|---:|---:|---:|---:|---|',
]
for (const cat of targetCats) {
  const c = out.categories[cat]
  lines.push(`| ${cat} | ${c.queries} | ${c.gold_in_top3}/${c.queries} | ${c.gold_in_candidates}/${c.queries} | ${c.accepted_gold}/${c.queries} | ${c.accepted_any}/${c.queries} | ${JSON.stringify(c.failure_at_counts)} |`)
}
lines.push('', '## 逐题（gold 候选字段 + 失败门）', '')
for (const row of rows) {
  lines.push(`### ${row.qid} · ${row.category}`)
  lines.push(`- cue: ${row.cue}`)
  lines.push(`- gold: ${row.gold_ids.join(', ')}；top: ${row.top_id}；gold_in_top3=${row.gold_in_top3}；gold_best_rank=${row.gold_best_rank}；accepted=${row.accepted}；failure_at=${row.failure_at}`)
  for (const g of row.gold_rows) {
    lines.push(`- gold candidate #${g.rank} ${g.id}: score=${g.score} coverage=${g.coverage} raw_coverage=${g.raw_coverage} rare_hit=${g.rare_hit} rare=[${g.rare_tokens.join(',')}] content_matched=${g.content_matched_count} rare_pass=${g.rare_pass} strong_channel=${g.strong_channel} gate_channel=${g.gate_channel} accepted=${g.accepted} checks=${JSON.stringify(g.gate_reasons)}`)
  }
  lines.push(`- top candidate #${row.top_candidate?.rank} ${row.top_candidate?.id}: score=${row.top_candidate?.score} coverage=${row.top_candidate?.coverage} raw_coverage=${row.top_candidate?.raw_coverage} rare_hit=${row.top_candidate?.rare_hit} rare=[${row.top_candidate?.rare_tokens?.join(',')}] content_matched=${row.top_candidate?.content_matched_count} rare_pass=${row.top_candidate?.rare_pass} strong_channel=${row.top_candidate?.strong_channel} gate_channel=${row.top_candidate?.gate_channel}`)
  lines.push('- candidates: ' + row.candidates.map((c) => `#${c.rank} ${c.id}${c.is_gold ? '*gold*' : ''} s=${c.score} cov=${c.coverage} raw=${c.raw_coverage} rare=${c.rare_hit} cm=${c.content_matched_count} strong=${c.strong_channel} gate=${c.gate_channel}`).join(' | '))
  lines.push('')
}
writeFileSync(join(outDir, 'alias_syn_long_tail_d3_diagnosis.md'), lines.join('\n') + '\n', 'utf8')
console.log(JSON.stringify({ categories: out.categories, rows: out.rows.map((r) => ({ qid: r.qid, category: r.category, gold_in_top3: r.gold_in_top3, gold_best_rank: r.gold_best_rank, top_id: r.top_id, gold_rows: r.gold_rows, top_candidate: { id: r.top_candidate?.id, score: r.top_candidate?.score, coverage: r.top_candidate?.coverage, raw_coverage: r.top_candidate?.raw_coverage, rare_hit: r.top_candidate?.rare_hit, rare_tokens: r.top_candidate?.rare_tokens, content_matched_count: r.top_candidate?.content_matched_count, rare_pass: r.top_candidate?.rare_pass, strong_channel: r.top_candidate?.strong_channel, gate_channel: r.top_candidate?.gate_channel } })) }, null, 2))
