import { readFileSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'

const here = dirname(fileURLToPath(import.meta.url))
const root = dirname(here)
const data = join(root, 'data')
const segments = JSON.parse(readFileSync(join(data, 'synthetic_segments.json'), 'utf8'))
const devSegments = JSON.parse(readFileSync(join(data, 'dev_segments.json'), 'utf8'))

const { ArchiveIndex: IndexA } = await import('../variants/a/lib/archive-index.js')
const { ArchiveIndex: IndexB, classifyCueTokens } = await import('../variants/b/lib/archive-index.js')
const { ArchiveIndex: IndexC } = await import('../variants/c/lib/archive-index.js')
const { resolveConfig, buildSnapshot: snapshotA } = await import('../variants/a/lib/engine.js')
const { buildSnapshot: snapshotB } = await import('../variants/b/lib/engine.js')

let passed = 0
let failed = 0
function check(name, cond, detail = '') {
  if (cond) {
    passed += 1
    console.log(`PASS ${name}`)
  } else {
    failed += 1
    console.log(`FAIL ${name} ${detail}`)
  }
}

function build(Index, cfg = {}) {
  const index = new Index(cfg)
  for (const entry of segments) index.addEntry(entry)
  return index
}

const a = build(IndexA)
const b = build(IndexB)
const c = build(IndexC)

check('A/B/C build 20 entries', a.size === 20 && b.size === 20 && c.size === 20, `${a.size}/${b.size}/${c.size}`)

// B: missing query term contributes maximum IDF to coverage denominator.
const missA = a.search('rare00 ghostmissing ghosttwo')
const missB = b.search('rare00 ghostmissing ghosttwo')
check('A falsely accepts query with two missing terms', missA.accepted === true && missA.rareHit === true)
check('B rejects missing-term query (coverage < minCoverage)', missB.accepted === false && missB.bestCoverage < 0.35, JSON.stringify({ score: missB.bestScore, coverage: missB.bestCoverage }))

// B: high-frequency term is excluded from BM25 but still counted in coverage denominator.
const hfA = a.search('cmnshare medalpha rare00')
const hfB = b.search('cmnshare medalpha rare00')
check('high-frequency token lowers coverage in B while A remains 1', hfA.bestCoverage > hfB.bestCoverage && hfB.bestCoverage < 1, JSON.stringify({ a: hfA.bestCoverage, b: hfB.bestCoverage }))

// B: rareHit must be on the top entry, not merely present anywhere in the corpus.
const rareA = a.search('cmnshare medalpha medbeta medgamma rare12')
const rareB = b.search('cmnshare medalpha medbeta medgamma rare12')
check('A global rareHit falsely accepts wrong top entry', rareA.accepted === true && rareA.rareHit === true)
check('B rareHit is top-entry-specific and rejects', rareB.accepted === false && rareB.rareHit === false)

// C: provenance markers for >600-token entries.
const longC = c.search('rare17')
const longCLow = build(IndexC, { minScore: 0.2 }).search('rare17')
check('C marks >600-token top item entry_truncated', longCLow.accepted === true && longCLow.items[0]?.entry_truncated === true && longC.candidates[0]?.entry_truncated === true, JSON.stringify({ lowItem: longCLow.items[0] || null, cand: longC.candidates[0] || null }))
check('C maps accepted+truncated item to UNREAD while preserving raw verdict', longCLow.raw_accepted === true && longCLow.accepted === true && longCLow.verdict_pre_provenance === 'SUPPORT' && longCLow.verdict === 'UNREAD' && longCLow.truncated_accepted_count === 1, JSON.stringify({ raw: longCLow.raw_accepted, accepted: longCLow.accepted, pre: longCLow.verdict_pre_provenance, verdict: longCLow.verdict, n: longCLow.truncated_accepted_count }))
check('C search result reports counts', longC.entry_truncated_count === 2 && longC.dropped_entries === 0, JSON.stringify({ t: longC.entry_truncated_count, d: longC.dropped_entries }))
check('C stats reports counts', c.stats().entry_truncated_count === 2 && c.stats().dropped_entries === 0)

// C: provenance markers for entries rejected by maxEntries.
const capC = new IndexC({ maxEntries: 1 })
const first = capC.addEntry({ kind: 'turn', session_id: 'cap', seq: 1, speaker: 'user', text: 'rare10 first' })
const second = capC.addEntry({ kind: 'turn', session_id: 'cap', seq: 2, speaker: 'user', text: 'rare20 second' })
const capResult = capC.search('rare10')
check('C counts maxEntries drops and preserves degraded', first === true && second === false && capResult.dropped_entries === 1 && capC.degraded === 'max_entries', JSON.stringify({ first, second, degraded: capC.degraded, result: capResult.dropped_entries }))
check('C stats includes dropped_entries', capC.stats().dropped_entries === 1)

// C: droppedEntries boundary and dedupe semantics.
const e1 = { kind: 'turn', session_id: 'cap2', seq: 1, speaker: 'user', text: 'rare10 first' }
const e2 = { kind: 'turn', session_id: 'cap2', seq: 2, speaker: 'user', text: 'rare20 second' }
const e3 = { kind: 'turn', session_id: 'cap2', seq: 3, speaker: 'user', text: 'rare30 third' }
const capDup = new IndexC({ maxEntries: 1 })
const dupSeq = [
  capDup.addEntry(e1), // true, fills capacity
  capDup.addEntry(e2), // false, dropped #1
  capDup.addEntry(e2), // duplicate dropped id must not recount
  capDup.addEntry(e1), // duplicate already-indexed id must not count as dropped
  capDup.addEntry(e3), // false, dropped #2
]
check('maxEntries=1 drops count unique over-cap ids once', dupSeq[0] === true && dupSeq[1] === false && dupSeq[2] === false && dupSeq[3] === false && dupSeq[4] === false && capDup.size === 1 && capDup.droppedEntries === 2 && capDup.degraded === 'max_entries', JSON.stringify({ seq: dupSeq, size: capDup.size, dropped: capDup.droppedEntries }))
check('maxEntries=1 search reports dropped_entries=2', capDup.search('rare10').dropped_entries === 2)
const capZero = new IndexC({ maxEntries: 0 })
check('maxEntries=0 rejects all entries and counts each unique id as dropped', capZero.addEntry(e1) === false && capZero.addEntry(e2) === false && capZero.addEntry(e1) === false && capZero.size === 0 && capZero.droppedEntries === 2 && capZero.degraded === 'max_entries', JSON.stringify({ size: capZero.size, dropped: capZero.droppedEntries }))
check('maxEntries=1 accepts exactly one entry without degraded', capZero.degraded === 'max_entries' && new IndexC({ maxEntries: 1 }).addEntry(e1) === true && new IndexC({ maxEntries: 1 }).degraded === null)
const rebuildIndex = new IndexC({ maxEntries: 1 })
const rebuildStore = { readArchiveLines: async () => [e1, e2, e2, e3] }
await rebuildIndex.rebuild(rebuildStore)
const firstRebuild = { size: rebuildIndex.size, dropped: rebuildIndex.droppedEntries, degraded: rebuildIndex.degraded }
await rebuildIndex.rebuild(rebuildStore)
const secondRebuild = { size: rebuildIndex.size, dropped: rebuildIndex.droppedEntries, degraded: rebuildIndex.degraded }
check('C rebuild resets dropped count instead of accumulating across rebuilds', firstRebuild.size === 1 && secondRebuild.size === 1 && firstRebuild.dropped === 2 && secondRebuild.dropped === 2 && JSON.stringify(firstRebuild) === JSON.stringify(secondRebuild), JSON.stringify({ firstRebuild, secondRebuild }))

// B/C: priorityOf uses the passed now; fixed-clock reproducibility.
const fixedNow = Date.parse('2020-01-10T12:00:00.000Z')
const config = resolveConfig({
  budgets: { pinnedTokens: 160, hotTokens: 960, recalledTokens: 480 },
  selection: { maxHotPoolItems: 10, maxHotItemsPerRequest: 4, maxHotItemsPerTopic: 2 },
})
const mentions = Array.from({ length: 6 }, (_, i) => ({
  kind: 'substantive',
  interaction_id: `interaction-${i}`,
  occurred_at: `2020-01-0${i + 1}T12:00:00.000Z`,
}))
const makeRecords = () => [
  {
    id: 'ongoing-less-hot',
    status: 'valid',
    tier: 'hot',
    summary: 'ongoing task',
    created_at: '2020-01-09T12:00:00.000Z',
    last_user_mention_at: '2020-01-09T12:00:00.000Z',
    ongoing_until: '2020-02-01T00:00:00.000Z',
    pinned: false,
    recall_only: false,
    mention_events: [],
    facets: {},
    topic_id: 't',
  },
  {
    id: 'heated-more-hot',
    status: 'valid',
    tier: 'hot',
    summary: 'heated task',
    created_at: '2020-01-09T12:00:00.000Z',
    last_user_mention_at: '2020-01-08T12:00:00.000Z',
    ongoing_until: null,
    pinned: false,
    recall_only: false,
    mention_events: mentions,
    facets: {},
    topic_id: 't',
  },
]
const storeFrom = (records) => ({ list: () => records, state: { entity: {} } })
const snapA = snapshotA(storeFrom(makeRecords()), config, fixedNow)
const snapB = snapshotB(storeFrom(makeRecords()), config, fixedNow)
const snapB2 = snapshotB(storeFrom(makeRecords()), config, fixedNow)
check('A (Date.now) fails fixed-clock priority: heated ranks first', snapA.hot[0]?.id === 'heated-more-hot', snapA.hot.map((x) => x.id).join(','))
check('B (now param) ranks ongoing first at fixed clock', snapB.hot[0]?.id === 'ongoing-less-hot', snapB.hot.map((x) => x.id).join(','))
check('B fixed-clock snapshot is reproducible', JSON.stringify(snapB.hot) === JSON.stringify(snapB2.hot))

// B: query-role separation keeps missing content words in the canonical
// denominator while dropping pronoun/particle/question-template fragments.
const roleRows = classifyCueTokens('我现在还住在东区宿舍吗？')
const roleMap = new Map(roleRows.map((r) => [r.token, r.role]))
check('role split marks question/particle boundary bigrams as function/query-fragment',
  roleMap.get('我现') !== 'content' && roleMap.get('舍吗') !== 'content' && roleMap.get('在还') !== 'content' &&
  roleMap.get('现在') === 'content' && roleMap.get('住在') === 'content' && roleMap.get('宿舍') === 'content',
  JSON.stringify(roleRows))
check('role split retains negation as content',
  classifyCueTokens('不是').every((r) => r.role === 'content') &&
  classifyCueTokens('没有').every((r) => r.role === 'content'))
const roleDevB = new IndexB()
for (const entry of devSegments) roleDevB.addEntry(entry)
const roleNeg = roleDevB.search('我现在还住在东区宿舍吗？', 3)
check('role coverage recovers pure-CJK dev support without threshold change',
  roleNeg.accepted === true && roleNeg.bestCoverage >= 0.7 && roleNeg.accepted_candidate_id === 'dev#1',
  JSON.stringify({ accepted: roleNeg.accepted, cov: roleNeg.bestCoverage, top: roleNeg.bestCoverage, id: roleNeg.accepted_candidate_id }))

// B: rareGate is evaluated per candidate; rank2 with its own rare hit can win.
const devRare = roleDevB.search('巡检排班复核归档 devrare77？', 3)
const devRareWrong = roleDevB.search('巡检排班复核归档', 3)
check('candidate-level rareGate accepts rank2 when top candidate lacks its own rare hit',
  devRare.accepted === true && devRare.candidates[0]?.id === 'dev#21' &&
  devRare.accepted_candidate_id === 'dev#22' && devRare.accepted_candidate_rank === 2 &&
  devRare.items[0]?.id === 'dev#22',
  JSON.stringify({ accepted: devRare.accepted, top: devRare.candidates[0]?.id, id: devRare.accepted_candidate_id, rank: devRare.accepted_candidate_rank, items: devRare.items.map((x) => x.id) }))
const noGateDev = roleDevB.search('我搬走后还养着猫吗？', 3)
check('candidate-level rareGate still rejects when no candidate passes', noGateDev.accepted === false && noGateDev.items.length === 0)

// D1: function/query-fragment tokens must never light rareHit (content-only).
const funcRareIndex = new IndexB()
funcRareIndex.addEntry({ kind: 'turn', session_id: 'funcrare', seq: 1, speaker: 'user', text: '现在做什么' })
funcRareIndex.addEntry({ kind: 'turn', session_id: 'funcrare', seq: 2, speaker: 'assistant', text: '现在休息' })
for (let i = 1; i <= 20; i++) {
  funcRareIndex.addEntry({ kind: 'turn', session_id: 'funcrare', seq: 2 + i, speaker: 'assistant', text: `filler${String(i).padStart(2, '0')}token` })
}
const funcRareMeta = classifyCueTokens('现在做什么')
const funcRareMap = new Map(funcRareMeta.map((r) => [r.token, r.role]))
const funcRare = funcRareIndex.search('现在做什么', 3)
check('D1 content-only rareHit: query-template rare token (什么) does not light rare',
  funcRareMap.get('什么') === 'query-fragment' &&
  funcRare.candidates.some((c) => c.id === 'funcrare#1' && c.rare_hit === false && c.rare_tokens.every((t) => classifyCueToken(t) === 'content')) &&
  funcRare.rareHit === false &&
  funcRare.accepted === false,
  JSON.stringify({ meta: funcRareMeta, accepted: funcRare.accepted, top: funcRare.candidates[0], rareHit: funcRare.rareHit, acceptedRareTokens: funcRare.accepted_candidate_rare_tokens }))
check('D1 content-only rareHit: rare token list stored on result is content-only',
  [...funcRare.top_candidate_rare_tokens, ...funcRare.accepted_candidate_rare_tokens].every((t) => classifyCueToken(t) === 'content'))

// D3: independent strong-CJK evidence channel (no rareHit required), with a
// dev-derived matched-content-token floor.
const strongDev = roleDevB.search('周二上午十点食堂二楼谁负责整理安全检查记录？', 3)
check('strong-CJK channel rescues full-coverage pure-CJK support without rareHit',
  strongDev.accepted === true &&
  strongDev.accepted_channel === 'strong_cjk' &&
  strongDev.accepted_candidate_id === 'dev#7' &&
  strongDev.accepted_candidate_content_matched >= 5 &&
  strongDev.accepted_candidate_rare_tokens.length === 0,
  JSON.stringify({ accepted: strongDev.accepted, channel: strongDev.accepted_channel, id: strongDev.accepted_candidate_id, cm: strongDev.accepted_candidate_content_matched, rare: strongDev.accepted_candidate_rare_tokens }))
const strongTiny = new IndexB({ rareDfRatio: 0, userWeight: 2 })
strongTiny.addEntry({ kind: 'turn', session_id: 'strongtiny', seq: 1, speaker: 'user', text: '现在喝咖啡' })
for (let i = 1; i <= 20; i++) {
  strongTiny.addEntry({ kind: 'turn', session_id: 'strongtiny', seq: 1 + i, speaker: 'assistant', text: `fill${String(i).padStart(2, '0')}token` })
}
const strongTinyRes = strongTiny.search('现在喝咖啡', 3)
check('strong-CJK channel enforces dev-derived matched content token lower bound',
  strongTinyRes.candidates[0]?.score >= 0.8 &&
  strongTinyRes.candidates[0]?.coverage >= 0.7 &&
  strongTinyRes.candidates[0]?.content_matched_count < 5 &&
  strongTinyRes.candidates[0]?.strong_channel === false &&
  strongTinyRes.accepted === false &&
  strongTinyRes.accepted_channel === null,
  JSON.stringify({ c: strongTinyRes.candidates[0], accepted: strongTinyRes.accepted, channel: strongTinyRes.accepted_channel }))
const strongNeg2 = roleDevB.search('我搬走后还养着猫吗？', 3)
const strongNeg3 = roleDevB.search('我把旧木箱送给谁了？', 3)
check('strong-CJK channel does not create dev insufficient false SUPPORT',
  strongNeg2.accepted === false && strongNeg3.accepted === false &&
  strongNeg2.accepted_channel === null && strongNeg3.accepted_channel === null,
  JSON.stringify({ neg2: strongNeg2.accepted_channel, neg3: strongNeg3.accepted_channel }))
const roleDevC = new IndexC()
for (const entry of devSegments) roleDevC.addEntry(entry)
const strongDevC = roleDevC.search('周二上午十点食堂二楼谁负责整理安全检查记录？', 3)
check('strong-CJK channel is present in C variants too',
  strongDevC.accepted === true && strongDevC.accepted_channel === 'strong_cjk' && strongDevC.accepted_candidate_id === 'dev#7',
  JSON.stringify({ accepted: strongDevC.accepted, channel: strongDevC.accepted_channel, id: strongDevC.accepted_candidate_id }))

console.log(JSON.stringify({ passed, failed }))
process.exit(failed === 0 ? 0 : 1)
