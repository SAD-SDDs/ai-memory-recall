import { readFileSync, writeFileSync, mkdirSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'

const here = dirname(fileURLToPath(import.meta.url))
const dataDir = join(here, 'data')
const outDir = join(here, 'out')
mkdirSync(outDir, { recursive: true })

const segments = JSON.parse(readFileSync(join(dataDir, 'dev_segments.json'), 'utf8'))
const queries = JSON.parse(readFileSync(join(dataDir, 'dev_queries.json'), 'utf8'))

const variants = {
  A: (await import('./variants/a/lib/archive-index.js')).ArchiveIndex,
  B: (await import('./variants/b/lib/archive-index.js')).ArchiveIndex,
  C: (await import('./variants/c/lib/archive-index.js')).ArchiveIndex,
}

function build(Index) {
  const idx = new Index()
  for (const entry of segments) idx.addEntry(entry)
  return idx
}

function summarize(variant, idx) {
  const rows = []
  for (const q of queries) {
    const r = idx.search(q.cue, 3)
    const acceptedItems = r.accepted ? r.items : []
    const top = acceptedItems[0] ?? r.candidates[0] ?? null
    const verdict = variant === 'C' && r.verdict
      ? r.verdict
      : r.accepted ? 'SUPPORT' : 'INSUFFICIENT'
    const acceptedIds = acceptedItems.map((x) => x.id)
    const top3CandidateIds = r.candidates.slice(0, 3).map((x) => x.id)
    rows.push({
      qid: q.id,
      category: q.category,
      cue: q.cue,
      expected: q.expected,
      gold_ids: q.gold_ids,
      note: q.note,
      raw_accepted: Boolean(r.accepted),
      verdict,
      rare_hit: Boolean(r.rareHit),
      best_score: r.bestScore,
      best_coverage: r.bestCoverage,
      best_raw_coverage: r.bestRawCoverage ?? null,
      accepted_candidate_id: r.accepted_candidate_id ?? null,
      accepted_candidate_rank: r.accepted_candidate_rank ?? null,
      accepted_candidate_score: r.accepted_candidate_score ?? null,
      accepted_candidate_coverage: r.accepted_candidate_coverage ?? null,
      accepted_candidate_raw_coverage: r.accepted_candidate_raw_coverage ?? null,
      top_id: top?.id ?? null,
      top_truncated: Boolean(top?.entry_truncated),
      accepted_ids: acceptedIds,
      accepted_gold_any: q.gold_ids.length > 0 && q.gold_ids.some((id) => acceptedIds.includes(id)),
      accepted_gold_top: Boolean(top && acceptedItems.length > 0 && q.gold_ids.includes(top.id)),
      recall_at_3: q.gold_ids.length > 0 && q.gold_ids.some((id) => top3CandidateIds.includes(id)),
      item_count: acceptedItems.length,
      candidate_count: r.candidates.length,
      result_bytes: Buffer.byteLength(JSON.stringify(r)),
    })
  }
  const support = rows.filter((r) => r.expected === 'support')
  const insufficient = rows.filter((r) => r.expected === 'insufficient')
  const count = (arr, fn) => arr.filter(fn).length
  const byCategory = {}
  for (const row of rows) {
    const c = (byCategory[row.category] ??= {
      total: 0,
      support: 0,
      insufficient: 0,
      support_gold_accepted: 0,
      support_gold_top1: 0,
      support_false_refusal: 0,
      support_wrong_accepted: 0,
      insufficient_false_support: 0,
      insufficient_correct_refusal: 0,
      unread: 0,
    })
    c.total += 1
    if (row.expected === 'support') {
      c.support += 1
      if (row.verdict === 'SUPPORT' && row.accepted_gold_any) c.support_gold_accepted += 1
      if (row.verdict === 'SUPPORT' && row.accepted_gold_top) c.support_gold_top1 += 1
      if (row.verdict === 'INSUFFICIENT') c.support_false_refusal += 1
      if (row.verdict === 'SUPPORT' && !row.accepted_gold_any) c.support_wrong_accepted += 1
    } else {
      c.insufficient += 1
      if (row.verdict === 'SUPPORT') c.insufficient_false_support += 1
      if (row.verdict === 'INSUFFICIENT') c.insufficient_correct_refusal += 1
    }
    if (row.verdict === 'UNREAD') c.unread += 1
  }
  return {
    variant,
    stats: idx.stats(),
    metrics: {
      queries: rows.length,
      support_queries: support.length,
      insufficient_queries: insufficient.length,
      recall_at_3_candidates: `${count(support, (r) => r.recall_at_3)}/${support.length}`,
      correct_support_gold_any: `${count(support, (r) => r.verdict === 'SUPPORT' && r.accepted_gold_any)}/${support.length}`,
      top1_correct_support: `${count(support, (r) => r.verdict === 'SUPPORT' && r.accepted_gold_top)}/${support.length}`,
      support_false_refusal: `${count(support, (r) => r.verdict === 'INSUFFICIENT')}/${support.length}`,
      support_wrong_accepted: `${count(support, (r) => r.verdict === 'SUPPORT' && !r.accepted_gold_any)}/${support.length}`,
      insufficient_false_support: `${count(insufficient, (r) => r.verdict === 'SUPPORT')}/${insufficient.length}`,
      insufficient_correct_refusal: `${count(insufficient, (r) => r.verdict === 'INSUFFICIENT')}/${insufficient.length}`,
      unread_total: count(rows, (r) => r.verdict === 'UNREAD'),
      avg_result_bytes: Number((rows.reduce((n, r) => n + r.result_bytes, 0) / Math.max(1, rows.length)).toFixed(2)),
    },
    by_category: byCategory,
    rows,
  }
}

const results = Object.fromEntries(
  Object.entries(variants).map(([name, Index]) => [name, summarize(name, build(Index))]),
)

const out = {
  generated_at: new Date().toISOString(),
  note: [
    'Dev synthetic/anonymous sandbox only; no production archive/records read.',
    'No thresholds were changed; A is the baseline, B/C use role coverage and candidate-level rareGate.',
    'Held-out remains frozen and is not used for this diagnosis.',
    'Archive-index has no CONFLICT verdict; false_conflict is N/A.',
  ],
  variants: results,
}
writeFileSync(join(outDir, 'dev_abc.json'), JSON.stringify(out, null, 2) + '\n', 'utf8')

const md = []
md.push('# Dev gate-role + candidate-level diagnostic run (synthetic/anonymous, sandbox)')
md.push('')
md.push('本批为独立 dev 集（20 条合成段、13 题：11 support + 2 insufficient），用于机制诊断与迭代；held-out 保持冻结，未参与本轮。默认阈值未改。')
md.push('')
md.push('**口径**：`accepted` 保留 raw index 判定；C 的 `verdict` 在 raw accepted 且 accepted 条目 `entry_truncated` 时映射为 UNREAD；A/B 以 accepted 推 SUPPORT/INSUFFICIENT。B/C 使用查询词角色分离后的 canonical coverage；`raw_coverage` 与 `coverage_denom_raw` 用于审计。')
md.push('')
md.push('| metric | A | B | C |')
md.push('|---|---:|---:|---:|')
for (const key of [
  'queries',
  'recall_at_3_candidates',
  'correct_support_gold_any',
  'top1_correct_support',
  'support_false_refusal',
  'support_wrong_accepted',
  'insufficient_false_support',
  'insufficient_correct_refusal',
  'unread_total',
  'avg_result_bytes',
]) {
  md.push(`| ${key} | ${results.A.metrics[key]} | ${results.B.metrics[key]} | ${results.C.metrics[key]} |`)
}
md.push('')
md.push('| category | variant | total | support_gold_accepted | support_false_refusal | support_wrong_accepted | insufficient_false_support | unread |')
md.push('|---|---|---:|---:|---:|---:|---:|---:|')
for (const category of Object.keys(results.A.by_category)) {
  for (const v of ['A', 'B', 'C']) {
    const c = results[v].by_category[category]
    md.push(`| ${category} | ${v} | ${c.total} | ${c.support_gold_accepted}/${c.support} | ${c.support_false_refusal}/${c.support} | ${c.support_wrong_accepted}/${c.support} | ${c.insufficient_false_support}/${c.insufficient} | ${c.unread} |`)
  }
}
md.push('')
md.push('逐题行（含 gold_ids、accepted_candidate、score/coverage/raw coverage、raw accepted/verdict）在 `out/dev_abc.json`。')
md.push('')
md.push('## 逐题 verdict/top')
md.push('')
md.push('| qid | category | expected | A | B | C | accepted candidate (B/C) |')
md.push('|---|---|---|---|---|---|---|')
for (const q of queries) {
  const cell = (v) => {
    const r = results[v].rows.find((x) => x.qid === q.id)
    return `${r.verdict}; top=${r.top_id ?? '-'}; goldAccepted=${r.accepted_gold_any}`
  }
  const rb = results.B.rows.find((x) => x.qid === q.id)
  md.push(`| ${q.id} | ${q.category} | ${q.expected} | ${cell('A')} | ${cell('B')} | ${cell('C')} | B: ${rb.accepted_candidate_id ?? '-'} (rank ${rb.accepted_candidate_rank ?? '-'}, score ${rb.accepted_candidate_score}, cov ${rb.accepted_candidate_coverage}, raw ${rb.accepted_candidate_raw_coverage}) |`)
}
writeFileSync(join(outDir, 'dev_abc.md'), md.join('\n') + '\n', 'utf8')

console.log(JSON.stringify({ A: results.A.metrics, B: results.B.metrics, C: results.C.metrics }, null, 2))
console.log(md.join('\n'))
