import { readFileSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'

const here = dirname(fileURLToPath(import.meta.url))
const root = dirname(here)
const data = join(root, 'data')
const segments = JSON.parse(readFileSync(join(data, 'synthetic_segments.json'), 'utf8'))

const { ArchiveIndex: IndexA } = await import('../variants/a/lib/archive-index.js')
const { ArchiveIndex: IndexB } = await import('../variants/b/lib/archive-index.js')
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
check('C search result reports counts', longC.entry_truncated_count === 2 && longC.dropped_entries === 0, JSON.stringify({ t: longC.entry_truncated_count, d: longC.dropped_entries }))
check('C stats reports counts', c.stats().entry_truncated_count === 2 && c.stats().dropped_entries === 0)

// C: provenance markers for entries rejected by maxEntries.
const capC = new IndexC({ maxEntries: 1 })
const first = capC.addEntry({ kind: 'turn', session_id: 'cap', seq: 1, speaker: 'user', text: 'rare10 first' })
const second = capC.addEntry({ kind: 'turn', session_id: 'cap', seq: 2, speaker: 'user', text: 'rare20 second' })
const capResult = capC.search('rare10')
check('C counts maxEntries drops and preserves degraded', first === true && second === false && capResult.dropped_entries === 1 && capC.degraded === 'max_entries', JSON.stringify({ first, second, degraded: capC.degraded, result: capResult.dropped_entries }))
check('C stats includes dropped_entries', capC.stats().dropped_entries === 1)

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

console.log(JSON.stringify({ passed, failed }))
process.exit(failed === 0 ? 0 : 1)
