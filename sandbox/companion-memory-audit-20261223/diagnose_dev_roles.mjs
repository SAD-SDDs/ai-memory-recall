import { readFileSync, writeFileSync, mkdirSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'

import { ArchiveIndex as IndexB, classifyCueTokens } from './variants/b/lib/archive-index.js'

const here = dirname(fileURLToPath(import.meta.url))
const dataDir = join(here, 'data')
const outDir = join(here, 'out')
mkdirSync(outDir, { recursive: true })
const segments = JSON.parse(readFileSync(join(dataDir, 'dev_segments.json'), 'utf8'))
const queries = JSON.parse(readFileSync(join(dataDir, 'dev_queries.json'), 'utf8'))
const idx = new IndexB()
for (const entry of segments) idx.addEntry(entry)
const total = idx.entries.length

function round(n) { return Number(n.toFixed(4)) }

function candidateGate(row, hasLatin) {
  const pureCjkStrong = !hasLatin && row.score >= 0.8 && row.coverage >= 0.7
  return {
    rareGate: Boolean(row.rare_hit),
    languageGate: hasLatin || pureCjkStrong,
    pureCjkStrong,
    scoreGate: row.score >= idx.config.minScore,
    coverageGate: row.coverage >= idx.config.minCoverage,
  }
}

const rows = []
for (const q of queries) {
  const r = idx.search(q.cue, 3)
  const meta = classifyCueTokens(q.cue)
  const topEntry = idx.entries.find((e) => e.id === (r.candidates[0]?.id ?? null)) ?? null
  const acceptedEntry = idx.entries.find((e) => e.id === (r.accepted_candidate_id ?? null)) ?? null
  const tokenRows = meta.map(({ token, role }) => {
    const list = idx.postings.get(token)
    const df = list ? list.length : 0
    const dfRatio = total > 0 ? df / total : 0
    const idf = Math.log(1 + (total - df + 0.5) / (df + 0.5))
    return {
      token,
      role,
      df,
      dfRatio: round(dfRatio),
      idf: round(idf),
      present: df > 0,
      inCoverageDenominator: role === 'content',
      matchedInTopCandidate: Boolean(topEntry && topEntry.tf.has(token)),
      matchedInAcceptedCandidate: Boolean(acceptedEntry && acceptedEntry.tf.has(token)),
      matchedInAnyGold: q.gold_ids.some((id) => {
        const e = idx.entries.find((x) => x.id === id)
        return Boolean(e && e.tf.has(token))
      }),
    }
  })
  const candidates = r.candidates.map((c) => {
    const gates = candidateGate(c, r.hasLatinCue)
    return {
      id: c.id,
      score: c.score,
      coverage: c.coverage,
      raw_coverage: c.raw_coverage,
      rare_hit: Boolean(c.rare_hit),
      entry_truncated: Boolean(c.entry_truncated),
      gates,
      gatePass: gates.rareGate && gates.languageGate && gates.scoreGate && gates.coverageGate,
    }
  })
  rows.push({
    qid: q.id,
    category: q.category,
    cue: q.cue,
    expected: q.expected,
    gold_ids: q.gold_ids,
    accepted: r.accepted,
    verdict: r.verdict ?? (r.accepted ? 'SUPPORT' : 'INSUFFICIENT'),
    hasLatinCue: r.hasLatinCue,
    bestScore: r.bestScore,
    bestCoverage: r.bestCoverage,
    bestRawCoverage: r.bestRawCoverage ?? null,
    coverage_denom_raw: r.coverage_denom_raw,
    coverage_denom_canonical: r.coverage_denom_canonical,
    rareHit: r.rareHit,
    accepted_candidate_id: r.accepted_candidate_id ?? null,
    accepted_candidate_rank: r.accepted_candidate_rank ?? null,
    top_id: r.candidates[0]?.id ?? null,
    top_rare_hit: Boolean(r.candidates[0]?.rare_hit),
    tokenRows,
    candidates,
  })
}

const summary = {
  generated_at: new Date().toISOString(),
  note: [
    'Dev-only diagnostic (synthetic, anonymous). Held-out was not touched or used.',
    'B/C role split: function/query-fragment tokens are excluded from canonical coverageDenom and canonical covers; missing content tokens still count with max IDF.',
    'B/C rareGate is evaluated per candidate; the highest-ranked candidate passing all gates is accepted.',
    'No thresholds or production code changed.',
  ],
  queries: rows,
}
writeFileSync(join(outDir, 'dev_role_diagnosis.json'), JSON.stringify(summary, null, 2) + '\n', 'utf8')

const md = []
md.push('# Dev query-role + candidate-gate diagnosis')
md.push('')
md.push('合成/匿名 dev 集，未使用 held-out 调参；诊断字段仅供审计。')
md.push('')
for (const r of rows) {
  md.push(`## ${r.qid} [${r.category}] ${r.cue}`)
  md.push(`- expected=${r.expected} accepted=${r.accepted} verdict=${r.verdict} top=${r.top_id} accepted_candidate=${r.accepted_candidate_id} rank=${r.accepted_candidate_rank}`)
  md.push(`- bestScore=${r.bestScore} bestCoverage=${r.bestCoverage} bestRawCoverage=${r.bestRawCoverage} denomRaw=${r.coverage_denom_raw} denomCanonical=${r.coverage_denom_canonical} rareHit=${r.rareHit}`)
  md.push('')
  md.push('| token | role | df | dfRatio | idf | inDenom | top | accepted | gold |')
  md.push('|---|---|---:|---:|---:|---|---|---|---|')
  for (const t of r.tokenRows) md.push(`| ${t.token} | ${t.role} | ${t.df} | ${t.dfRatio} | ${t.idf} | ${t.inCoverageDenominator} | ${t.matchedInTopCandidate} | ${t.matchedInAcceptedCandidate} | ${t.matchedInAnyGold} |`)
  md.push('')
  md.push('Candidates: ' + r.candidates.map((c) => `${c.id}(score=${c.score},cov=${c.coverage},raw=${c.raw_coverage},rare=${c.rare_hit},pass=${c.gatePass})`).join('; '))
  md.push('')
}
writeFileSync(join(outDir, 'dev_role_diagnosis.md'), md.join('\n') + '\n', 'utf8')
console.log(JSON.stringify(rows.map((r) => ({ qid: r.qid, accepted: r.accepted, top: r.top_id, accId: r.accepted_candidate_id, rank: r.accepted_candidate_rank, score: r.bestScore, cov: r.bestCoverage, raw: r.bestRawCoverage })), null, 2))
