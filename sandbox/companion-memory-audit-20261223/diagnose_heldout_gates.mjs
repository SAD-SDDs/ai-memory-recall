import { readFileSync, writeFileSync, mkdirSync } from 'node:fs'
import { createHash } from 'node:crypto'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'

import { tokenList } from './variants/a/lib/engine.js'
import { ArchiveIndex as IndexA } from './variants/a/lib/archive-index.js'
import { ArchiveIndex as IndexB } from './variants/b/lib/archive-index.js'
import { ArchiveIndex as IndexC } from './variants/c/lib/archive-index.js'

const here = dirname(fileURLToPath(import.meta.url))
const dataDir = join(here, 'data')
const outDir = join(here, 'out')
mkdirSync(outDir, { recursive: true })

const segmentsPath = join(dataDir, 'heldout_segments.json')
const queriesPath = join(dataDir, 'heldout_queries.json')
const segments = JSON.parse(readFileSync(segmentsPath, 'utf8'))
const queries = JSON.parse(readFileSync(queriesPath, 'utf8'))
const sha256 = (p) => createHash('sha256').update(readFileSync(p)).digest('hex')

function build(Index) {
  const idx = new Index()
  for (const entry of segments) idx.addEntry(entry)
  return idx
}

function round(n) {
  return Number(n.toFixed(4))
}

/**
 * Reproduce the gate calculation of A or B/C without changing the variants.
 * A: denominator only present tokens with dfRatio<=maxDfRatio; global rareHit.
 * B/C: denominator all cue token idf (missing uses df=0 IDF; high-frequency
 * still counted); rareHit is on the top entry; B/C also carry provenance on C.
 */
function diagnoseVariant(idx, cue, mode) {
  const cfg = idx.config
  const entries = idx.entries
  const total = entries.length
  const avgdl = total > 0 ? idx.totalTokens / total : 0
  const cueTokens = [...new Set(tokenList(cue))]
  const hasLatinCue = cueTokens.some((token) => /[a-z0-9]/.test(token))
  const scores = new Map()
  const covers = new Map()
  const rareMatched = new Set()
  let globalRareHit = false
  let scoreNorm = 0
  let coverageDenom = 0
  const tokenRows = []
  for (const token of cueTokens) {
    const list = idx.postings.get(token)
    const df = list ? list.length : 0
    const dfRatio = total > 0 ? df / total : 0
    const idf = Math.log(1 + (total - df + 0.5) / (df + 0.5))
    const present = df > 0
    const eligibleForScore = present && dfRatio <= cfg.maxDfRatio
    const rare = present && dfRatio <= cfg.rareDfRatio
    const inCoverageDenom = mode === 'A' ? eligibleForScore : true
    const inScoreNorm = eligibleForScore
    if (inScoreNorm) scoreNorm += idf
    if (inCoverageDenom) coverageDenom += idf
    if (rare) {
      if (mode === 'A') globalRareHit = true
      else for (const idxEntry of list) rareMatched.add(idxEntry)
    }
    if (eligibleForScore) {
      for (const idxEntry of list) {
        const entry = entries[idxEntry]
        const tf = entry.tf.get(token) ?? 0
        if (tf === 0) continue
        const norm = 1 - cfg.b + (cfg.b * entry.len) / avgdl
        const partial = idf * ((tf * (cfg.k1 + 1)) / (tf + cfg.k1 * norm))
        scores.set(idxEntry, (scores.get(idxEntry) ?? 0) + partial)
        covers.set(idxEntry, (covers.get(idxEntry) ?? 0) + idf)
      }
    }
    tokenRows.push({ token, df, dfRatio: round(dfRatio), idf: round(idf), present, eligibleForScore, rare, inScoreNorm, inCoverageDenom })
  }
  const ranked = []
  for (const [idxEntry, raw] of scores) {
    const entry = entries[idxEntry]
    let score = scoreNorm > 0 ? raw / scoreNorm : 0
    if (entry.speaker === 'user') score *= cfg.userWeight
    const coverage = coverageDenom > 0 ? (covers.get(idxEntry) ?? 0) / coverageDenom : 0
    ranked.push({
      entry,
      score: Math.min(1, score),
      coverage: Math.min(1, coverage),
      topRareHit: rareMatched.has(idxEntry),
    })
  }
  ranked.sort((a, b) => b.score - a.score || (a.entry.id < b.entry.id ? -1 : 1))
  const top = ranked[0] ?? null
  const topEntry = top?.entry ?? null
  const topTokens = new Set(topEntry ? topEntry.tf.keys() : [])
  for (const row of tokenRows) {
    row.matchedTop = topEntry ? topEntry.tf.has(row.token) : false
    row.tfTop = topEntry ? (topEntry.tf.get(row.token) ?? 0) : 0
    row.countsInCoverageNumerator = row.eligibleForScore && row.matchedTop
    row.countsInCoverageDenominator = row.inCoverageDenom
    row.topRareHit = row.rare && row.matchedTop
  }
  const bestScore = top ? top.score : 0
  const bestCoverage = top ? top.coverage : 0
  const topRareHit = mode === 'A' ? globalRareHit : Boolean(top && top.topRareHit)
  const pureCjkStrong = !hasLatinCue && bestScore >= 0.8 && bestCoverage >= 0.7
  const gates = {
    rareGate: topRareHit,
    languageGate: hasLatinCue || pureCjkStrong,
    scoreGate: bestScore >= cfg.minScore,
    coverageGate: bestCoverage >= cfg.minCoverage,
  }
  const failed = []
  if (!gates.rareGate) failed.push('rareGate')
  if (!gates.languageGate) failed.push(hasLatinCue ? 'languageGate' : 'pureCjkStrong(coverage>=0.7 & score>=0.8)')
  if (!gates.scoreGate) failed.push(`scoreGate(score>=${cfg.minScore})`)
  if (!gates.coverageGate) failed.push(`coverageGate(coverage>=${cfg.minCoverage})`)
  const accepted = failed.length === 0
  const denominatorAddedByB = mode === 'A'
    ? null
    : Number(tokenRows
        .filter((row) => row.inCoverageDenom && !row.eligibleForScore)
        .reduce((sum, row) => sum + row.idf, 0).toFixed(4))
  const topEntryMatchedTokens = tokenRows.filter((row) => row.matchedTop).map((row) => row.token)
  const topEntryMissingTokens = tokenRows.filter((row) => !row.matchedTop).map((row) => row.token)
  return {
    mode,
    cueTokens,
    hasLatinCue,
    coverageDenom: round(coverageDenom),
    scoreNorm: round(scoreNorm),
    covers: topEntry ? round(covers.get(topEntry.idx) ?? 0) : 0,
    bestScore: round(bestScore),
    bestCoverage: round(bestCoverage),
    topRareHit,
    globalRareHit,
    pureCjkStrong,
    gates,
    failedGates: failed,
    accepted,
    topId: topEntry?.id ?? null,
    topScore: top ? round(top.score) : 0,
    topCoverage: top ? round(top.coverage) : 0,
    topEntryTruncated: Boolean(topEntry?.entry_truncated),
    topEntryMatchedTokens,
    topEntryMissingTokens,
    topTokensInDenominatorOnly: tokenRows
      .filter((row) => row.inCoverageDenom && !row.eligibleForScore)
      .map((row) => ({ token: row.token, df: row.df, dfRatio: row.dfRatio, idf: row.idf, present: row.present }))
      .sort((a, b) => b.idf - a.idf),
    denominatorAddedByB,
    deficit: {
      scoreToMin: round(Math.max(0, cfg.minScore - bestScore)),
      coverageToMin: round(Math.max(0, cfg.minCoverage - bestCoverage)),
      scoreToStrong: hasLatinCue ? 0 : round(Math.max(0, 0.8 - bestScore)),
      coverageToStrong: hasLatinCue ? 0 : round(Math.max(0, 0.7 - bestCoverage)),
    },
    tokenRows,
  }
}

const variants = { A: IndexA, B: IndexB, C: IndexC }
const results = { A: [], B: [], C: [] }
let diagnosticsMismatch = 0
for (const q of queries) {
  for (const [mode, Index] of Object.entries(variants)) {
    const idx = build(Index)
    const actual = idx.search(q.cue, 3)
    const diag = diagnoseVariant(idx, q.cue, mode)
    const actualTopId = actual.candidates[0]?.id ?? null
    const matches = actual.bestScore === diag.bestScore &&
      actual.bestCoverage === diag.bestCoverage &&
      actual.accepted === diag.accepted &&
      actual.rareHit === diag.topRareHit &&
      actualTopId === diag.topId
    if (!matches) diagnosticsMismatch += 1
    results[mode].push({
      ...diag,
      qid: q.id,
      category: q.category,
      cue: q.cue,
      expected: q.expected,
      goldIds: q.gold_ids,
      actual: {
        accepted: actual.accepted,
        verdict: actual.verdict ?? (actual.accepted ? 'SUPPORT' : 'INSUFFICIENT'),
        rawAccepted: actual.raw_accepted ?? actual.accepted,
        topId: actualTopId,
        bestScore: actual.bestScore,
        bestCoverage: actual.bestCoverage,
        rareHit: actual.rareHit,
      },
      diagnosticsMatchActual: matches,
    })
  }
}

function flipReason(qid) {
  const a = results.A.find((x) => x.qid === qid)
  const b = results.B.find((x) => x.qid === qid)
  if (!a || !b || a.accepted === b.accepted) return null
  if (a.accepted && !b.accepted) {
    const before = new Set(a.gates.languageGate ? [] : ['languageGate'])
    const bf = new Set(b.failedGates)
    const reasons = []
    if (!b.gates.rareGate) reasons.push('rareGate')
    if (!b.gates.languageGate) reasons.push(b.hasLatinCue ? 'languageGate' : 'pureCjkStrong(coverage>=0.7)')
    if (!b.gates.scoreGate) reasons.push('scoreGate')
    if (!b.gates.coverageGate) reasons.push('coverageGate')
    if (before.size === 0) reasons.push('A passed all; B fails: ' + b.failedGates.join(' + '))
    return { fromAcceptedToRejected: true, aScore: a.bestScore, bScore: b.bestScore, aCoverage: a.bestCoverage, bCoverage: b.bestCoverage, aRareHit: a.topRareHit, bRareHit: b.topRareHit, reasons }
  }
  return { fromRejectedToAccepted: true }
}

function categorySummary(mode) {
  const by = {}
  for (const r of results[mode]) {
    const c = (by[r.category] ??= { total: 0, accepted: 0, rejected: 0, failedGateCombos: {} })
    c.total += 1
    if (r.accepted) c.accepted += 1
    else {
      c.rejected += 1
      const key = r.failedGates.join(' & ') || '(none?)'
      c.failedGateCombos[key] = (c.failedGateCombos[key] ?? 0) + 1
    }
  }
  return by
}

const summary = {
  generated_at: new Date().toISOString(),
  frozen_inputs: {
    heldout_segments_sha256: sha256(segmentsPath),
    heldout_queries_sha256: sha256(queriesPath),
  },
  verification: {
    diagnostics_match_actual_count: results.A.length + results.B.length + results.C.length - diagnosticsMismatch,
    diagnostics_mismatch_count: diagnosticsMismatch,
    all_match_actual: diagnosticsMismatch === 0,
  },
  note: [
    'Read-only diagnostic: no thresholds/configs/variants/held-out files changed.',
    'Manual gate reconstruction is compared with actual variants A/B/C search output for every query.',
    'B gate differences vs A: coverage denominator includes missing(df=0)/high-frequency tokens; rareHit uses top entry instead of global corpus.',
    'Held-out is frozen as validation; do not tune thresholds on these 13 queries.',
  ],
  summary_by_category: { A: categorySummary('A'), B: categorySummary('B'), C: categorySummary('C') },
  a_to_b_flips: Object.fromEntries(queries.map((q) => [q.id, flipReason(q.id)])),
  variants: results,
}
writeFileSync(join(outDir, 'heldout_gate_diagnosis.json'), JSON.stringify(summary, null, 2) + '\n', 'utf8')

const md = []
md.push('# Held-out gate-level 只读诊断（h gate diagnosis）')
md.push('')
md.push(`输入冻结哈希：\`heldout_segments.json\`=${summary.frozen_inputs.heldout_segments_sha256}，\`heldout_queries.json\`=${summary.frozen_inputs.heldout_queries_sha256}`)
md.push('')
md.push(`手动门重建与真实 A/B/C \`search()\` 输出一致：${summary.verification.diagnostics_match_actual_count}/${results.A.length + results.B.length + results.C.length}（mismatch=${diagnosticsMismatch}）。`)
md.push('')
md.push('**口径**：A 的 coverageDenom 只计算 present 且 dfRatio≤maxDfRatio 的 token，rareHit 是全局（任意稀有词在语料出现）；B/C 的 coverageDenom 包含全部 cueTokens（missing 用 df=0 IDF、高频 token 也计入），rareHit 只看 top entry。B/C 的 scoreNorm 只统计 present 且 dfRatio≤maxDfRatio 的 token。')
md.push('')
md.push('## 汇总')
md.push('')
md.push('| qid | category | expected | A accepted/failed | B accepted/failed | C accepted/failed | A→B 变化 |')
md.push('|---|---|---|---|---|---|---|')
for (const q of queries) {
  const a = results.A.find((x) => x.qid === q.id)
  const b = results.B.find((x) => x.qid === q.id)
  const c = results.C.find((x) => x.qid === q.id)
  const cell = (x) => `${x.accepted ? 'accepted' : 'rejected'} (score=${x.bestScore}, cov=${x.bestCoverage}; ${x.failedGates.join('+') || 'all-pass'})`
  const flip = summary.a_to_b_flips[q.id]
  md.push(`| ${q.id} | ${q.category} | ${q.expected} | ${cell(a)} | ${cell(b)} | ${cell(c)} | ${flip ? JSON.stringify(flip) : '否'} |`)
}
md.push('')
md.push('## 逐题逐变体 gate 明细')
md.push('')
for (const q of queries) {
  md.push(`### ${q.id} [${q.category}] ${q.cue} (expected=${q.expected})`)
  md.push('')
  for (const mode of ['A', 'B', 'C']) {
    const x = results[mode].find((r) => r.qid === q.id)
    md.push(`- **${mode}**: accepted=${x.accepted} verdict=${x.actual.verdict} top=${x.topId} bestScore=${x.bestScore} bestCoverage=${x.bestCoverage} scoreNorm=${x.scoreNorm} coverageDenom=${x.coverageDenom} covers=${x.covers} topRareHit=${x.topRareHit} hasLatinCue=${x.hasLatinCue} pureCjkStrong=${x.pureCjkStrong} failedGates=[${x.failedGates.join(', ')}] matchedTokens=${JSON.stringify(x.topEntryMatchedTokens)} missingTokens=${JSON.stringify(x.topEntryMissingTokens)}`)
    if (mode !== 'A') {
      const extra = x.topTokensInDenominatorOnly.map((t) => `${t.token}(df=${t.df},${t.present ? 'present' : 'missing'},idf=${t.idf})`).join('; ')
      md.push(`  - denominator-only tokens (B/C 新增分母项): ${extra || '(none)'}`)
    }
  }
  md.push('')
}
md.push('## 分类 gate 失败组合')
md.push('')
for (const mode of ['A', 'B', 'C']) {
  md.push(`### ${mode}`)
  md.push('')
  for (const [cat, s] of Object.entries(summary.summary_by_category[mode])) {
    md.push(`- ${cat}: total=${s.total}, accepted=${s.accepted}, rejected=${s.rejected}, failed=${JSON.stringify(s.failedGateCombos)}`)
  }
  md.push('')
}
writeFileSync(join(outDir, 'heldout_gate_diagnosis.md'), md.join('\n') + '\n', 'utf8')

console.log(JSON.stringify({
  verification: summary.verification,
  inputs: summary.frozen_inputs,
  perQuery: queries.map((q) => {
    const a = results.A.find((x) => x.qid === q.id)
    const b = results.B.find((x) => x.qid === q.id)
    return { qid: q.id, category: q.category, A: { accepted: a.accepted, score: a.bestScore, cov: a.bestCoverage, gates: a.failedGates }, B: { accepted: b.accepted, score: b.bestScore, cov: b.bestCoverage, gates: b.failedGates }, flip: summary.a_to_b_flips[q.id] }
  }),
}, null, 2))
process.exit(diagnosticsMismatch === 0 ? 0 : 1)
