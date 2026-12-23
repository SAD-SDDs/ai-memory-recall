import { readFileSync, writeFileSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'

const here = dirname(fileURLToPath(import.meta.url))
const dataDir = join(here, 'data')
const outDir = join(here, 'out')
const B = await import('./variants/b/lib/archive-index.js')
const C = await import('./variants/c/lib/archive-index.js')
const { tokenList } = await import('./variants/b/lib/engine.js')
const devSegments = JSON.parse(readFileSync(join(dataDir, 'dev_segments.json'), 'utf8'))
const devQueries = JSON.parse(readFileSync(join(dataDir, 'dev_queries.json'), 'utf8'))
const heldoutSegments = JSON.parse(readFileSync(join(dataDir, 'heldout_segments.json'), 'utf8'))
const heldoutQueries = JSON.parse(readFileSync(join(dataDir, 'heldout_queries.json'), 'utf8'))

function build(Index, segments) {
  const idx = new Index()
  for (const entry of segments) idx.addEntry(entry)
  return idx
}

function queryMeta(idx, cue) {
  const total = idx.entries.length
  const meta = B.classifyCueTokens(cue).map(({ token, role }) => {
    const list = idx.postings.get(token)
    const df = list ? list.length : 0
    const dfRatio = total > 0 ? df / total : 0
    const idf = Math.log(1 + (total - df + 0.5) / (df + 0.5))
    return { token, role, df, dfRatio: Number(dfRatio.toFixed(4)), idf: Number(idf.toFixed(4)), inCanonicalDenom: role === 'content', inRawDenom: true }
  })
  const rawDenom = meta.reduce((s, t) => s + t.idf, 0)
  const canonicalDenom = meta.filter((t) => t.role === 'content').reduce((s, t) => s + t.idf, 0)
  return { meta, rawDenom: Number(rawDenom.toFixed(4)), canonicalDenom: Number(canonicalDenom.toFixed(4)) }
}

function entryDetail(idx, entryId, cue, indexMod) {
  const entry = idx.entries[idx.byId.get(entryId)]
  if (!entry) return null
  const tokens = tokenList(cue)
  const matches = tokens.filter((t) => entry.tf.has(t))
  const meta = indexMod.classifyCueTokens(cue)
  const roleMap = new Map(meta.map((t) => [t.token, t.role]))
  const contentMatches = matches.filter((t) => roleMap.get(t) === 'content')
  const functionMatches = matches.filter((t) => roleMap.get(t) !== 'content')
  return {
    id: entry.id,
    text: entry.text,
    len: entry.len,
    matches,
    contentMatches,
    functionMatches,
    contentMatchedCount: contentMatches.length,
  }
}

function analyze(Module, segments, queries) {
  const idx = build(Module.ArchiveIndex, segments)
  return queries.map((q) => {
    const r = idx.search(q.cue, 3)
    const byId = new Map(r.candidates.map((c) => [c.id, c]))
    const details = r.candidates.map((c, i) => {
      const d = entryDetail(idx, c.id, q.cue, Module)
      const contentTotal = B.classifyCueTokens(q.cue).filter((t) => t.role === 'content').length
      return {
        rank: i + 1,
        id: c.id,
        score: c.score,
        coverage: c.coverage,
        raw_coverage: c.raw_coverage,
        rare_hit: c.rare_hit,
        rare_tokens: c.rare_tokens,
        contentMatchedCount: d?.contentMatchedCount ?? 0,
        contentTotal,
        contentRatio: d && contentTotal > 0 ? Number((d.contentMatchedCount / contentTotal).toFixed(4)) : 0,
        matches: d?.matches ?? [],
        contentMatches: d?.contentMatches ?? [],
        functionMatches: d?.functionMatches ?? [],
        strongPass: Boolean(!r.hasLatinCue && c.score >= 0.8 && c.coverage >= 0.7),
      }
    })
    return {
      qid: q.id,
      category: q.category,
      expected: q.expected,
      gold_ids: q.gold_ids ?? [],
      cue: q.cue,
      meta: queryMeta(idx, q.cue),
      hasLatinCue: r.hasLatinCue,
      top_candidate_id: r.top_candidate_id,
      accepted_candidate_id: r.accepted_candidate_id,
      accepted_candidate_rank: r.accepted_candidate_rank,
      verdict: r.verdict ?? (r.accepted ? 'SUPPORT' : 'INSUFFICIENT'),
      candidates: details,
    }
  })
}

const devB = analyze(B, devSegments, devQueries)
const devC = analyze(C, devSegments, devQueries)
const hoB = analyze(B, heldoutSegments, heldoutQueries)
const hoC = analyze(C, heldoutSegments, heldoutQueries)

// For threshold sweep, compute per-query whether any non-gold candidate would be strong-accepted
// and whether the gold candidate is strong-accepted. Also apply actual accepted gate:
// accept if (existing gatePass) OR strongChannel(row).
function sweep(rows) {
  const out = []
  for (let n = 1; n <= 6; n++) {
    const qrows = []
    for (const q of rows) {
      const strong = q.candidates.find((c) => c.strongPass && c.contentMatchedCount >= n)
      const strongNonGold = strong && !q.gold_ids.includes(strong.id)
      if (strongNonGold) qrows.push({ qid: q.qid, expected: q.expected, id: strong.id, rank: strong.rank, score: strong.score, cov: strong.coverage, cm: strong.contentMatchedCount, contentTotal: strong.contentTotal })
    }
    out.push({ n, hits: qrows })
  }
  return out
}

const hnNeg = hoB.find((r) => r.qid === 'hn-neg-1')
const hnMulti = hoB.find((r) => r.qid === 'hn-multi-1')
const hnNegGold = entryDetail(build(B.ArchiveIndex, heldoutSegments), 'heldout#1', hnNeg.cue, B)
const hnMultiGold = entryDetail(build(B.ArchiveIndex, heldoutSegments), 'heldout#7', hnMulti.cue, B)

const out = {
  generated_at: new Date().toISOString(),
  note: 'read-only strong-channel diagnostic (dev + old heldout regression); thresholds not changed in code',
  hn_neg_1: {
    q: hnNeg,
    gold: hnNegGold,
  },
  hn_multi_1: {
    q: hnMulti,
    gold: hnMultiGold,
  },
  dev_sweep_B: sweep(devB),
  dev_sweep_C: sweep(devC),
  dev: devB.map((q) => ({ qid: q.qid, expected: q.expected, gold_ids: q.gold_ids, cue: q.cue, meta: q.meta, verdict: q.verdict, accepted: q.accepted_candidate_id, candidates: q.candidates.map((c) => ({ rank: c.rank, id: c.id, score: c.score, cov: c.coverage, raw_cov: c.raw_coverage, rare: c.rare_hit, rare_tokens: c.rare_tokens, cm: c.contentMatchedCount, ct: c.contentTotal, strongPass: c.strongPass, contentMatches: c.contentMatches, functionMatches: c.functionMatches })) })),
  heldout_B: hoB.map((q) => ({ qid: q.qid, expected: q.expected, gold_ids: q.gold_ids, cue: q.cue, verdict: q.verdict, accepted: q.accepted_candidate_id, top: q.top_candidate_id, candidates: q.candidates.map((c) => ({ rank: c.rank, id: c.id, score: c.score, cov: c.coverage, raw_cov: c.raw_coverage, rare: c.rare_hit, rare_tokens: c.rare_tokens, cm: c.contentMatchedCount, ct: c.contentTotal, strongPass: c.strongPass, contentMatches: c.contentMatches, functionMatches: c.functionMatches })) })),
}
writeFileSync(join(outDir, 'strong_channel_diagnosis.json'), JSON.stringify(out, null, 2) + '\n', 'utf8')

const md = ['# Strong-channel diagnostic (dev + old heldout regression, read-only)', '']
md.push('## hn-neg-1 cue token 明细（B）', '')
const hn = hnNeg
md.push(`cue: ${hn.cue}`, '', '| token | role | df | dfRatio | idf | inCanonicalDenom | matchesGold#1 |', '|---|---|---:|---:|---:|---|---|')
const idxH = build(B.ArchiveIndex, heldoutSegments)
const goldEntry1 = idxH.entries[idxH.byId.get('heldout#1')]
for (const t of hn.meta.meta) md.push(`| ${t.token} | ${t.role} | ${t.df} | ${t.dfRatio} | ${t.idf} | ${t.inCanonicalDenom} | ${goldEntry1.tf.has(t.token)} |`)
md.push('', `canonicalDenom=${hn.meta.canonicalDenom}; top=${hn.top_candidate_id}; accepted=${hn.accepted_candidate_id}; verdict=${hn.verdict}`, '', `gold#1 text: ${goldEntry1.text}`, '')
md.push('gold#1 matched:', JSON.stringify(hnNegGold.matches), 'content:', JSON.stringify(hnNegGold.contentMatches), 'function:', JSON.stringify(hnNegGold.functionMatches), '')
md.push('## hn-multi-1 cue/gold（B）', '')
const hm = hnMulti
md.push(`cue: ${hm.cue}`, '', `top=${hm.top_candidate_id}; topCandidate=${JSON.stringify(hm.candidates[0], null, 2)}`, '', `gold#7 text: ${hnMultiGold?.text ?? '(' + hm.gold_ids + ')'}`, '')
md.push('gold#7 detail:', JSON.stringify(hnMultiGold, null, 2), '')
md.push('## dev strong-channel sweep (non-gold strong candidates by N)', '')
for (const s of out.dev_sweep_B) md.push(`N=${s.n}: ${JSON.stringify(s.hits)}`)
md.push('', '## dev per-query strong candidates', '')
for (const q of out.dev) {
  const strong = q.candidates.filter((c) => c.strongPass)
  md.push(`- ${q.qid} [${q.expected}] verdict=${q.verdict} accepted=${q.accepted}: strong=${JSON.stringify(strong.map((c) => ({ id: c.id, rank: c.rank, cm: c.cm, ct: c.ct, rare: c.rare_tokens })))}`)
}
writeFileSync(join(outDir, 'strong_channel_diagnosis.md'), md.join('\n') + '\n', 'utf8')
console.log(JSON.stringify({ hnNegMeta: hnNeg.meta, hnNegGold: hnNegGold, hnNegCandidates: hnNeg.candidates, hnMultiCandidates: hnMulti.candidates, hnMultiGold: hnMultiGold, devSweepB: out.dev_sweep_B, devSweepC: out.dev_sweep_C }, null, 2))
