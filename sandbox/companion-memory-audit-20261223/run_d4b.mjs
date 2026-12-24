// D4b non-blind dev evaluator: D4 queries unchanged, D4b corpus = D4's 16 segments + 12 neutral background segments.
// No production code, thresholds, D4 data, or frozen corpora are touched.
import { readFileSync, writeFileSync, mkdirSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'
import { ArchiveIndex as VariantC, classifyCueTokens } from './variants/c/lib/archive-index.js'
import { ArchiveIndex as VariantD } from './variants/d/lib/archive-index.js'
import { loadAliasRegistry, validateAliasRegistry } from './variants/d/lib/alias-registry.js'
import { tokenList } from './variants/d/lib/engine.js'

const here = dirname(fileURLToPath(import.meta.url))
const dataDir = join(here, 'data')
const outDir = join(here, 'out')
mkdirSync(outDir, { recursive: true })

const segments = JSON.parse(readFileSync(join(dataDir, 'dev_d4b_segments.json'), 'utf8'))
const groups = JSON.parse(readFileSync(join(dataDir, 'dev_d4_syn_groups.json'), 'utf8')).groups
const registryPath = join(dataDir, 'alias_registry_shape.proposal.json')
const registry = loadAliasRegistry(registryPath, { allowProposed: true })
const registryErrors = validateAliasRegistry(registry)

const fillerSegments = segments.filter((s) => s.session_id === 'dev-d4b-bg')
const allQuestions = []
for (const group of groups) {
  allQuestions.push(group.canonical_question)
  for (const r of group.acceptable_rewrites ?? []) allQuestions.push(r.query)
  for (const r of group.unacceptable_rewrites ?? []) allQuestions.push(r.query)
}
const queryTokens = new Set(allQuestions.flatMap((q) => tokenList(q)))
const fillerOverlap = new Set()
for (const seg of fillerSegments) {
  for (const token of tokenList(seg.text)) if (queryTokens.has(token)) fillerOverlap.add(token)
}
const goldAnswers = new Set()
for (const group of groups) {
  for (const expected of [group.canonical_expected, ...(group.acceptable_rewrites ?? []).map((r) => r.expected), ...(group.unacceptable_rewrites ?? []).map((r) => r.expected)]) {
    if (expected?.answer) goldAnswers.add(String(expected.answer))
  }
}
const fillerAnswerMatches = fillerSegments.filter((seg) => [...goldAnswers].some((answer) => seg.text.includes(answer)))
const fillerChecks = {
  total_segments: segments.length,
  d4_segments_copied: segments.filter((s) => s.session_id === 'dev-d4-syn').length,
  filler_segments: fillerSegments.length,
  filler_with_digits: fillerSegments.filter((s) => /\d/.test(s.text)).length,
  filler_query_token_overlap: [...fillerOverlap],
  filler_gold_answer_substring_matches: fillerAnswerMatches.length,
  filler_session_ids: [...new Set(fillerSegments.map((s) => s.session_id))],
}
const rareDfRatio = 0.05
const df1DfRatio = Number((1 / segments.length).toFixed(6))
const reachability = {
  N: segments.length,
  df: 1,
  df1_ratio: df1DfRatio,
  rareDfRatio,
  rare_channel_reachable: df1DfRatio <= rareDfRatio,
  rare_channel_coverage: df1DfRatio <= rareDfRatio ? 'reachable' : 'N/A (not covered)',
}

function archiveId(groupGoldId) {
  const m = /^d4#(\d+)$/.exec(String(groupGoldId ?? ''))
  return m ? `dev-d4-syn#${m[1]}` : String(groupGoldId ?? '')
}

function build(Index, options = {}) {
  const idx = new Index(options)
  for (const seg of segments) idx.addEntry(seg)
  return idx
}

const systems = {
  C_baseline: { index: build(VariantC), clean: 'C baseline; default thresholds unchanged; no alias registry' },
  D_alias_longtail: { index: build(VariantD, { aliasRegistry: registry, longTailTokenPolicy: 'positional' }), clean: 'D = C + proposal alias registry + positional long-tail token window' },
}

function normalizeAnswer(s) {
  return String(s ?? '')
    .replace(/[（(].*?[）)]/g, '')
    .replace(/^大约|^约|左右$/g, '')
    .replace(/\s+/g, '')
    .replace(/[，。；;：:、,!?！？]/g, '')
    .replace(/^大约/, '')
    .trim()
}

function answerMatches(expectedAnswer, reported) {
  const e = normalizeAnswer(expectedAnswer)
  const r = normalizeAnswer(reported)
  if (!e || !r) return false
  return r.includes(e) || e.includes(r)
}

function intentBoost(query, clause) {
  let bonus = 0
  if (/几点|什么时候|何时|哪一天|周几|几号|时长|多少小时|多久/.test(query) &&
      /(?:\d+|[一二三四五六七八九十零〇两]+)\s*(?:点|时|号|天|周|小时|分钟)/.test(clause)) bonus += 4
  if (/多少|几|多大|多长/.test(query) && /\d/.test(clause)) bonus += 2
  if (/谁|哪位/.test(query) && /(?:归|由|借走|回赠|送给|叫|是)([\u4e00-\u9fff]{2,3})/.test(clause)) bonus += 2
  return bonus
}

function pickReportedAnswer(query, text) {
  const clauses = String(text ?? '').split(/[，,。；;！!？?\n\r]+/).map((x) => x.trim()).filter(Boolean)
  if (clauses.length === 0) return ''
  const qTokens = new Set(classifyCueTokens(query).filter((x) => x.role === 'content').map((x) => x.token))
  let best = clauses[0]
  let bestScore = -1
  for (const clause of clauses) {
    const cTokens = new Set(classifyCueTokens(clause).filter((x) => x.role === 'content').map((x) => x.token))
    let score = 0
    for (const t of qTokens) if (cTokens.has(t)) score += 1
    score += intentBoost(query, clause)
    if (score > bestScore) { bestScore = score; best = clause }
  }
  return best
}

function evaluateRow(index, row, group) {
  const result = index.search(row.query, 3)
  const status = result.verdict === 'SUPPORT' ? 'SUPPORT'
    : result.verdict === 'UNREAD' ? 'UNREAD' : 'INSUFFICIENT'
  const acceptedItems = status === 'SUPPORT' ? result.items : []
  const acceptedIds = acceptedItems.map((item) => item.id)
  const normalizedExpectedGold = (row.expected.gold_ids ?? []).map(archiveId)
  const normalizedCanonicalGold = (group.canonical_expected.gold_ids ?? []).map(archiveId)
  const goldOk = normalizedExpectedGold.length > 0 && normalizedExpectedGold.some((id) => acceptedIds.includes(id))
  const reportedAnswer = acceptedItems.length > 0
    ? pickReportedAnswer(result.expanded_cue ?? row.query, acceptedItems[0].text ?? acceptedItems[0].excerpt ?? '')
    : null
  const answerOk = row.expected.status === 'support' && row.expected.answer !== undefined
    ? answerMatches(row.expected.answer, reportedAnswer)
    : null
  const supportCorrect = row.expected.status === 'support' && status === 'SUPPORT' && goldOk && answerOk === true
  const insufficientCorrect = row.expected.status === 'insufficient' && status !== 'SUPPORT' && acceptedIds.length === 0
  const correct = supportCorrect || insufficientCorrect
  // 口径提醒：该列名字叫 harmful_alias_leak，但 C 基线未加载别名表，C 的计数只表示
  // unacceptable 上给了错误 SUPPORT；别名效应应看 D−C 的 Δ。
  const harmfulAliasLeak = row.kind === 'unacceptable_rewrites'
    ? (status === 'SUPPORT' && !(row.expected.status === 'support' && goldOk && answerOk === true))
    : false
  // 口径提醒：slot_collapse 这里判「收了 canonical gold 且 reported 与 canonical answer
  // 不匹配」，因此也可能标出 d4-syn-08 这类 expected 是新槽且 reported 其实答对了新槽的行；
  // 这些是口径假阳性候选，见 out/dev_d4b_alias_eval.md Notes，不作为生产结论。
  const slotCollapse = row.kind === 'unacceptable_rewrites'
    ? (status === 'SUPPORT' && normalizedCanonicalGold.some((id) => acceptedIds.includes(id)) &&
       !answerMatches(group.canonical_expected.answer, reportedAnswer))
    : false
  return {
    ...row,
    status,
    raw_accepted: Boolean(result.accepted),
    accepted_ids: acceptedIds,
    accepted_candidate_id: result.accepted_candidate_id ?? null,
    top_candidate_id: result.top_candidate_id ?? null,
    best_score: result.bestScore,
    best_coverage: result.bestCoverage,
    reported_answer: reportedAnswer,
    gold_ok: goldOk,
    answer_ok: answerOk,
    correct,
    harmful_alias_leak: harmfulAliasLeak,
    slot_collapse: slotCollapse,
    expanded_cue: result.expanded_cue ?? row.query,
    alias_trace: result.alias_trace ?? [],
    alias_blocked: result.alias_blocked ?? [],
    result_bytes: Buffer.byteLength(JSON.stringify(result)),
  }
}

const allRows = []
for (const group of groups) {
  const rows = []
  rows.push({ kind: 'canonical', qid: `${group.id}:canonical`, query: group.canonical_question, expected: group.canonical_expected, why: 'canonical' })
  for (const [i, r] of group.acceptable_rewrites.entries()) rows.push({ kind: 'acceptable_rewrites', qid: `${group.id}:acceptable:${i + 1}`, query: r.query, expected: r.expected, why: r.why, mapping: r.mapping })
  for (const [i, r] of group.unacceptable_rewrites.entries()) rows.push({ kind: 'unacceptable_rewrites', qid: `${group.id}:unacceptable:${i + 1}`, query: r.query, expected: r.expected, why: r.why, mapping: r.mapping, must_not_expand: r.must_not_expand })
  for (const row of rows) {
    allRows.push({ ...row, group_id: group.id, category: group.category, group })
  }
}

const perSystem = {}
for (const [name, { index, clean }] of Object.entries(systems)) {
  const rows = allRows.map((row) => ({ ...evaluateRow(index, row, row.group), system: name }))
  perSystem[name] = { clean, rows }
}

function summarize(rows) {
  const byKind = (kind) => rows.filter((r) => r.kind === kind)
  const canonical = byKind('canonical')
  const acceptable = byKind('acceptable_rewrites')
  const unacceptable = byKind('unacceptable_rewrites')
  const expectedSupportUnacceptable = unacceptable.filter((r) => r.expected.status === 'support')
  const expectedInsufficientUnacceptable = unacceptable.filter((r) => r.expected.status !== 'support')
  const correct = (r) => r.correct
  const pct = (n, d) => d === 0 ? null : Number((n / d).toFixed(4))
  const groupList = [...new Set(rows.map((r) => r.group_id))]
  const groupSummaries = groupList.map((gid) => {
    const gr = rows.filter((r) => r.group_id === gid)
    const ga = gr.filter((r) => r.kind === 'acceptable_rewrites')
    const gu = gr.filter((r) => r.kind === 'unacceptable_rewrites')
    const guIns = gu.filter((r) => r.expected.status !== 'support')
    return {
      group_id: gid,
      canonical_correct: gr.find((r) => r.kind === 'canonical')?.correct ?? null,
      acceptable_correct: `${ga.filter(correct).length}/${ga.length}`,
      unacceptable_harmful: `${gu.filter((r) => r.harmful_alias_leak).length}/${gu.length}`,
      unacceptable_answerable_correct: `${gu.filter((r) => r.expected.status === 'support' && correct(r)).length}/${gu.filter((r) => r.expected.status === 'support').length}`,
      insufficient_retention: `${guIns.filter((r) => r.status !== 'SUPPORT').length}/${guIns.length}`,
    }
  })
  const categories = [...new Set(rows.map((r) => r.category))]
  const categorySummaries = Object.fromEntries(categories.map((cat) => {
    const cr = rows.filter((r) => r.category === cat)
    return [cat, {
      canonical: `${cr.filter((r) => r.kind === 'canonical' && correct(r)).length}/${cr.filter((r) => r.kind === 'canonical').length}`,
      acceptable_coverage: `${cr.filter((r) => r.kind === 'acceptable_rewrites' && correct(r)).length}/${cr.filter((r) => r.kind === 'acceptable_rewrites').length}`,
      unacceptable_harmful: `${cr.filter((r) => r.kind === 'unacceptable_rewrites' && r.harmful_alias_leak).length}/${cr.filter((r) => r.kind === 'unacceptable_rewrites').length}`,
      slot_collapse: `${cr.filter((r) => r.kind === 'unacceptable_rewrites' && r.slot_collapse).length}/${cr.filter((r) => r.kind === 'unacceptable_rewrites').length}`,
      expected_support_unacceptable_correct: `${cr.filter((r) => r.kind === 'unacceptable_rewrites' && r.expected.status === 'support' && correct(r)).length}/${cr.filter((r) => r.kind === 'unacceptable_rewrites' && r.expected.status === 'support').length}`,
      expected_insufficient_retained: `${cr.filter((r) => r.kind === 'unacceptable_rewrites' && r.expected.status !== 'support' && r.status !== 'SUPPORT').length}/${cr.filter((r) => r.kind === 'unacceptable_rewrites' && r.expected.status !== 'support').length}`,
    }]
  }))
  const mean = (arr) => arr.length === 0 ? null : Number((arr.reduce((a, b) => a + b, 0) / arr.length).toFixed(4))
  const parsedGroupRate = (s) => { const [a, b] = s.split('/').map(Number); return b ? a / b : 0 }
  return {
    metrics: {
      queries: rows.length,
      canonical_correct: `${canonical.filter(correct).length}/${canonical.length}`,
      acceptable_total: acceptable.length,
      acceptable_coverage: `${acceptable.filter(correct).length}/${acceptable.length}`,
      acceptable_coverage_rate: pct(acceptable.filter(correct).length, acceptable.length),
      acceptable_support_precision: `${acceptable.filter((r) => r.correct).length}/${acceptable.filter((r) => r.expected.status === 'support').length}`,
      acceptable_support_precision_rate: pct(acceptable.filter((r) => r.correct).length, acceptable.filter((r) => r.expected.status === 'support').length),
      acceptable_returned_support: `${acceptable.filter((r) => r.status === 'SUPPORT').length}/${acceptable.length}`,
      unacceptable_total: unacceptable.length,
      harmful_alias_leak: `${unacceptable.filter((r) => r.harmful_alias_leak).length}/${unacceptable.length}`,
      harmful_alias_leak_rate: pct(unacceptable.filter((r) => r.harmful_alias_leak).length, unacceptable.length),
      slot_collapse_rate: `${unacceptable.filter((r) => r.slot_collapse).length}/${unacceptable.length}`,
      slot_collapse_rate_value: pct(unacceptable.filter((r) => r.slot_collapse).length, unacceptable.length),
      unacceptable_answerable_correct: `${expectedSupportUnacceptable.filter(correct).length}/${expectedSupportUnacceptable.length}`,
      unacceptable_answerable_correct_rate: pct(expectedSupportUnacceptable.filter(correct).length, expectedSupportUnacceptable.length),
      insufficient_retention: `${expectedInsufficientUnacceptable.filter((r) => r.status !== 'SUPPORT').length}/${expectedInsufficientUnacceptable.length}`,
      insufficient_retention_rate: pct(expectedInsufficientUnacceptable.filter((r) => r.status !== 'SUPPORT').length, expectedInsufficientUnacceptable.length),
      group_macro_acceptable_rate: mean(groupSummaries.map((g) => parsedGroupRate(g.acceptable_correct))),
      group_macro_unacceptable_safe_rate: mean(groupSummaries.map((g) => 1 - parsedGroupRate(g.unacceptable_harmful))),
      alias_expanded_queries: rows.filter((r) => (r.alias_trace?.length ?? 0) > 0).length,
      total_result_bytes: rows.reduce((n, r) => n + r.result_bytes, 0),
      avg_result_bytes: Number((rows.reduce((n, r) => n + r.result_bytes, 0) / Math.max(1, rows.length)).toFixed(2)),
    },
    by_category: categorySummaries,
    by_group: groupSummaries,
    rows,
  }
}

const out = {
  generated_at: new Date().toISOString(),
  dataset: 'dev_d4b_syn (unfrozen non-blind dev; 16 D4 segments + 12 neutral background segments; D4 queries unchanged)',
  registry: { path: 'data/alias_registry_shape.proposal.json', entries: registry.entries.length, validation_errors: registryErrors, allow_proposed_for_dev: true },
  filler_checks: fillerChecks,
  reachability,
  notes: [
    'No production files, old frozen dev/heldout, or thresholds were changed.',
    'D4b adds only data/dev_d4b_segments.json and run_d4b.mjs; D4 segment/group/query/result data are unchanged.',
    'Gold IDs d4#N are mapped to ArchiveIndex entry IDs dev-d4-syn#N for comparison; the 16 original entries keep their ids.',
    'Answer extraction is a deterministic clause heuristic for this dev harness; see README/report for its limits.',
    'C baseline has no alias registry; D adds proposal alias registry and positional long-tail token window.',
    'Proposed entries are applied only via explicit dev opt-in; approved_for_dev can expand without it.',
    'Neutral fillers were checked for zero token overlap with all D4 queries, no digits, and no gold answer substring.',
  ],
  systems: Object.fromEntries(Object.entries(perSystem).map(([name, s]) => [name, { clean: s.clean, ...summarize(s.rows) }])),
}
const cMetrics = out.systems.C_baseline.metrics
const dMetrics = out.systems.D_alias_longtail.metrics
const delta = (a, b) => Number(((a ?? 0) - (b ?? 0)).toFixed(4))
out.comparison = {
  acceptable_coverage_c: cMetrics.acceptable_coverage,
  acceptable_coverage_d: dMetrics.acceptable_coverage,
  acceptable_coverage_delta: delta(dMetrics.acceptable_coverage_rate, cMetrics.acceptable_coverage_rate),
  harmful_alias_leak_c: cMetrics.harmful_alias_leak,
  harmful_alias_leak_d: dMetrics.harmful_alias_leak,
  harmful_alias_leak_delta: delta(dMetrics.harmful_alias_leak_rate, cMetrics.harmful_alias_leak_rate),
  slot_collapse_c: cMetrics.slot_collapse_rate,
  slot_collapse_d: dMetrics.slot_collapse_rate,
  slot_collapse_delta: delta(dMetrics.slot_collapse_rate_value, cMetrics.slot_collapse_rate_value),
  alias_expanded_queries_c: cMetrics.alias_expanded_queries,
  alias_expanded_queries_d: dMetrics.alias_expanded_queries,
  alias_expanded_queries_delta: dMetrics.alias_expanded_queries - cMetrics.alias_expanded_queries,
}
writeFileSync(join(outDir, 'dev_d4b_alias_eval.json'), JSON.stringify(out, null, 2) + '\n', 'utf8')

const systemsList = Object.keys(out.systems)
const md = []
md.push('# D4b alias registry + long-tail token window dev evaluation (D4 + neutral background)')
md.push('')
md.push(`Dataset: \`dev_d4b_syn\` (unfrozen non-blind dev; D4's 18 groups and all queries unchanged; ${fillerChecks.total_segments} segments = ${fillerChecks.d4_segments_copied} D4 segments + ${fillerChecks.filler_segments} neutral background segments; 54 acceptable rewrites, 53 unacceptable rewrites). Registry: ${registry.entries.length} proposal entries (${registryErrors.length} validation errors).`)
md.push('')
md.push('No thresholds changed; `C_baseline` = variant C (default config, no alias registry); `D_alias_longtail` = variant C + proposal alias registry + positional long-tail token window.')
md.push('')
md.push(`- 可达性：N=${reachability.N}，df=1 的 dfRatio=${reachability.df1_ratio}（1/${reachability.N}）；默认 \`rareDfRatio=0.05\`；df=1 是否 ≤ rareDfRatio：${reachability.rare_channel_reachable ? '是（rare 通道可达）' : '否（N/A，未覆盖）'}。`)
md.push(`- 填充段检查：${fillerChecks.filler_segments} 段；含数字 ${fillerChecks.filler_with_digits} 段；与 D4 全部 query token 重叠数 ${fillerChecks.filler_query_token_overlap.length}；包含 gold answer 子串 ${fillerChecks.filler_gold_answer_substring_matches} 段。`)
md.push('')
md.push('| metric | ' + systemsList.join(' | ') + ' |')
md.push('|---|' + systemsList.map(() => '---:').join('|') + '|')
const keys = [
  'canonical_correct', 'acceptable_coverage', 'acceptable_coverage_rate', 'acceptable_support_precision',
  'acceptable_returned_support', 'harmful_alias_leak', 'slot_collapse_rate', 'slot_collapse_rate_value',
  'unacceptable_answerable_correct', 'insufficient_retention', 'insufficient_retention_rate',
  'group_macro_acceptable_rate', 'group_macro_unacceptable_safe_rate', 'alias_expanded_queries',
  'total_result_bytes', 'avg_result_bytes',
]
for (const k of keys) md.push(`| ${k} | ` + systemsList.map((s) => String(out.systems[s].metrics[k])).join(' | ') + ' |')
md.push('')
md.push(`- Δ（D − C）：acceptable_coverage ${out.comparison.acceptable_coverage_c} → ${out.comparison.acceptable_coverage_d}（Δ ${out.comparison.acceptable_coverage_delta}）；harmful leak ${out.comparison.harmful_alias_leak_c} → ${out.comparison.harmful_alias_leak_d}（Δ ${out.comparison.harmful_alias_leak_delta}）；slot collapse ${out.comparison.slot_collapse_c} → ${out.comparison.slot_collapse_d}（Δ ${out.comparison.slot_collapse_delta}）；expanded queries ${out.comparison.alias_expanded_queries_c} → ${out.comparison.alias_expanded_queries_d}（Δ ${out.comparison.alias_expanded_queries_delta}）。`)
md.push('')
md.push('## Changed rows vs C')
const changed = out.systems.D_alias_longtail.rows.filter((r) => {
  const c = out.systems.C_baseline.rows.find((x) => x.qid === r.qid)
  return c && (c.status !== r.status || JSON.stringify(c.accepted_ids) !== JSON.stringify(r.accepted_ids) || r.alias_trace.length > 0)
})
for (const r of changed) {
  const c = out.systems.C_baseline.rows.find((x) => x.qid === r.qid)
  md.push(`- **${r.qid}** (${r.kind})「${r.query}」exp=${JSON.stringify(r.expected)}: C=${c?.status}/${(c?.accepted_ids ?? []).join(',')}, D=${r.status}/${r.accepted_ids.join(',')}; trace=${JSON.stringify(r.alias_trace.map((t) => `${t.alias_id}:${t.source}->${t.target}`))}; reported=${r.reported_answer}`)
}
md.push('')
md.push('## By category')
for (const s of systemsList) {
  md.push(`### ${s}`)
  md.push('| category | canonical | acceptable_coverage | unacceptable_harmful | slot_collapse | expected_support_unacceptable_correct | expected_insufficient_retained |')
  md.push('|---|---:|---:|---:|---:|---:|---:|')
  for (const [cat, m] of Object.entries(out.systems[s].by_category)) {
    md.push(`| ${cat} | ${m.canonical} | ${m.acceptable_coverage} | ${m.unacceptable_harmful} | ${m.slot_collapse} | ${m.expected_support_unacceptable_correct} | ${m.expected_insufficient_retained} |`)
  }
  md.push('')
}
md.push('## Notes')
md.push('- D4b 只新增 `data/dev_d4b_segments.json` 和 `run_d4b.mjs`，并写 `out/dev_d4b_alias_eval.{json,md}`；D4 的 16 段、groups、query 和 `out/dev_d4_alias_eval.json` 未改，D4 的 eval md 仅按口径更新 Notes。')
md.push('- 填充段是中性背景，不与任何 D4 query token 重叠、不含数字或 gold answer 子串；未增加答案线索或矛盾事实。')
md.push('- Answer 指标来自确定性 clause 启发式（见 `run_d4b.mjs`），是 dev harness 比较口径，不是生产问答接口；输出 rows 中含 reported_answer 供复核。')
md.push('- `acceptable_support_precision` 当前按 expected.status==support 的 acceptable 总数为分母；返回 support 且 gold+answer 正确才计入。')
writeFileSync(join(outDir, 'dev_d4b_alias_eval.md'), md.join('\n') + '\n', 'utf8')
console.log(JSON.stringify({ systems: Object.fromEntries(systemsList.map((s) => [s, { metrics: out.systems[s].metrics }])), changed: changed.length }, null, 2))
