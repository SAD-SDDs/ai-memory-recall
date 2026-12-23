import { mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'

import { registerMemoryTools } from '../variants/c/lib/tools.js'
import { resolveConfig } from '../variants/c/lib/engine.js'
import { ArchiveIndex } from '../variants/c/lib/archive-index.js'

const here = dirname(fileURLToPath(import.meta.url))
const root = dirname(here)
const segments = JSON.parse(readFileSync(join(root, 'data', 'heldout_segments.json'), 'utf8'))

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

function makeTools(store, config, archiveIndex) {
  const recallState = { at: 0, cue: '', status: 'not_run', tokens: 0, degraded: 'lexical_fallback', items: [] }
  const definitions = {}
  const ctx = {
    effect(fn) { fn() },
    tools: { register(def) { definitions[def.name] = def } },
  }
  registerMemoryTools(ctx, {
    store,
    runtimeFor: () => ({ store, recallState, archiveIndex }),
    config,
    runLifecycle: () => ({ changes: [], hotPoolSize: 0, pinOverflow: [] }),
    archive: null,
  })
  return { definitions, recallState }
}

const tempDir = mkdtempSync(join(tmpdir(), 'companion-memory-it-'))
const tempArchive = join(tempDir, 'archive.jsonl')
const integrationSegments = [
  ...segments,
  {
    kind: 'turn',
    session_id: 'fixture',
    seq: 1,
    at: '2020-01-01T00:00:00.000Z',
    speaker: 'user',
    text: `${Array.from({ length: 8 }, () => 'unreadkey552').join(' ')} ${'填充内容 '.repeat(700)}`,
  },
]
writeFileSync(tempArchive, integrationSegments.map((entry) => JSON.stringify(entry)).join('\n') + '\n', 'utf8')
const archiveStore = {
  list: () => [],
  readArchiveLines: async () => integrationSegments,
  archivePath: tempArchive,
  state: { entity: {} },
  size: () => 0,
  stats: async () => ({ records: 0 }),
}
const archiveIndex = new ArchiveIndex(resolveConfig({}).archiveIndex)
const archiveTools = makeTools(archiveStore, resolveConfig({}), archiveIndex)

const unread = await archiveTools.definitions.memory_recall.execute(
  { cue: 'unreadkey552' },
  { agent: {} },
)
check(
  'memory_recall maps accepted+truncated top to UNREAD and preserves raw verdict',
  unread.ok === true &&
    unread.status === 'unread' &&
    unread.items.length === 0 &&
    unread.channels.archive.accepted === false &&
    unread.channels.archive.raw_accepted === true &&
    unread.channels.archive.verdict === 'UNREAD' &&
    unread.channels.archive.verdict_unread_cause === 'entry_truncated' &&
    unread.channels.archive.verdict_pre_provenance === 'SUPPORT' &&
    unread.channels.archive.raw_items >= 1 &&
    unread.channels.archive.emitted_items === 0 &&
    unread.channels.archive.entry_truncated_count >= 1 &&
    String(unread.hint).includes('截断'),
  JSON.stringify({
    status: unread.status,
    items: unread.items.length,
    archive: unread.channels.archive,
    hint: unread.hint,
  }),
)

const normal = await archiveTools.definitions.memory_recall.execute(
  { cue: 'unitbench14m' },
  { agent: {} },
)
check(
  'memory_recall normal short accepted entry remains matched/SUPPORT',
  normal.ok === true &&
    normal.status === 'matched' &&
    normal.items.some((item) => item.source === 'archive' && item.id === 'heldout#3') &&
    normal.channels.archive.accepted === true &&
    normal.channels.archive.verdict === 'SUPPORT' &&
    normal.channels.archive.verdict_unread_cause === null &&
    normal.channels.archive.verdict_pre_provenance === 'SUPPORT' &&
    normal.channels.archive.raw_accepted === true,
  JSON.stringify({ status: normal.status, items: normal.items, archive: normal.channels.archive }),
)

const tailMiss = await archiveTools.definitions.memory_recall.execute(
  { cue: 'longtail778' },
  { agent: {} },
)
check(
  'memory_recall tail-only miss stays INSUFFICIENT (not falsely UNREAD/SUPPORT)',
  tailMiss.ok === true &&
    tailMiss.status !== 'matched' &&
    tailMiss.items.length === 0 &&
    tailMiss.channels.archive.accepted === false &&
    tailMiss.channels.archive.raw_accepted === false &&
    tailMiss.channels.archive.verdict === 'INSUFFICIENT' &&
    tailMiss.channels.archive.verdict_unread_cause === null &&
    tailMiss.channels.archive.verdict_pre_provenance === 'INSUFFICIENT',
  JSON.stringify({ status: tailMiss.status, items: tailMiss.items, archive: tailMiss.channels.archive }),
)

// End-to-end memory_status: fixed-clock snapshot assertion through the tool path.
const fixedNow = Date.parse('2020-01-10T12:00:00.000Z')
function makeRecords() {
  const mentions = Array.from({ length: 6 }, (_, i) => ({
    kind: 'substantive',
    interaction_id: `interaction-${i}`,
    occurred_at: `2020-01-0${i + 1}T12:00:00.000Z`,
  }))
  return [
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
}
function makeRecordStore() {
  const records = makeRecords()
  return {
    list: () => records,
    size: () => records.length,
    state: { entity: {} },
    stats: async () => ({ records: records.length, archiveBytes: 0 }),
  }
}
const statusConfig = resolveConfig({
  budgets: { pinnedTokens: 160, hotTokens: 960, recalledTokens: 480 },
  selection: { maxHotPoolItems: 10, maxHotItemsPerRequest: 4, maxHotItemsPerTopic: 2 },
})
const realNow = Date.now
Date.now = () => fixedNow
let status1
let status2
try {
  const s1 = makeRecordStore()
  status1 = await makeTools(s1, statusConfig, null).definitions.memory_status.execute({ top: 5 }, { agent: {} })
  const s2 = makeRecordStore()
  status2 = await makeTools(s2, statusConfig, null).definitions.memory_status.execute({ top: 5 }, { agent: {} })
} finally {
  Date.now = realNow
}
check(
  'memory_status fixed-clock snapshot is end-to-end reproducible',
  status1.ok === true &&
    status2.ok === true &&
    status1.snapshot.hot[0] === 'ongoing-less-hot' &&
    status1.snapshot.hot[0] === status2.snapshot.hot[0] &&
    JSON.stringify(status1.snapshot) === JSON.stringify(status2.snapshot),
  JSON.stringify({ s1: status1.snapshot, s2: status2.snapshot }),
)

rmSync(tempDir, { recursive: true, force: true })
console.log(JSON.stringify({ passed, failed }))
process.exit(failed === 0 ? 0 : 1)
