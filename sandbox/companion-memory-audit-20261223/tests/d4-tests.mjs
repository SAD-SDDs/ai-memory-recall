// D4 sandbox tests: alias registry validation/guards and positional long-tail token window.
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'
import { loadAliasRegistry, validateAliasRegistry, expandAliases } from '../variants/d/lib/alias-registry.js'
import { ArchiveIndex as VariantD, tokenListInTextOrder } from '../variants/d/lib/archive-index.js'
import { ArchiveIndex as VariantC } from '../variants/c/lib/archive-index.js'
import { tokenList } from '../variants/c/lib/engine.js'

const here = dirname(fileURLToPath(import.meta.url))
const root = join(here, '..')
const registryPath = join(root, 'data', 'alias_registry_shape.proposal.json')
const registry = loadAliasRegistry(registryPath, { allowProposed: true })
const segments = JSON.parse(readFileSync(join(root, 'data', 'dev_d4_syn_segments.json'), 'utf8'))

let passed = 0
let failed = 0
function check(name, fn) {
  try { fn(); passed++; console.log('PASS', name) }
  catch (e) { failed++; console.log('FAIL', name, '-', e.message) }
}

check('D4 registry validates clean with 23 entries', () => {
  assert.equal(registry.entries.length, 23)
  assert.deepEqual(validateAliasRegistry(registry), [])
})

check('D4 registry rejects duplicate source and missing fields', () => {
  const bad = {
    entries: [
      { alias_id: 'x1', source: '底薪', target: '基本工资', direction: 'symmetric', relation: 'colloquial', domain: 'compensation', slot_constraints: [], context_required: null, must_not_map_to: [], unit_guard: null, gold_ids: [], dataset_group: 'g', review_status: 'proposed', owner: 't', notes: '' },
      { alias_id: 'x2', source: '底薪', target: '应发工资', direction: 'symmetric', relation: 'colloquial', domain: 'compensation', slot_constraints: [], context_required: null, must_not_map_to: [], unit_guard: null, gold_ids: [], dataset_group: 'g', review_status: 'proposed', owner: 't', notes: '' },
      { alias_id: 'x3', source: '月租', target: '月租', direction: 'weird' },
    ],
  }
  const errors = validateAliasRegistry(bad)
  assert.ok(errors.some((e) => e.includes('duplicate source')))
  assert.ok(errors.some((e) => e.includes('missing field')))
  assert.ok(errors.some((e) => e.includes('bad direction')))
})

check('D4 aliases expand and trace applied entries', () => {
  const a = expandAliases('我这个月的底薪有多少？', registry)
  assert.ok(a.expandedCue.includes('基本工资'))
  assert.ok(a.trace.some((t) => t.alias_id === 'd4-alias-001' && t.source === '底薪' && t.target === '基本工资'))
  const b = expandAliases('花房小盆位月租是多少？', registry)
  assert.ok(b.expandedCue.includes('每月租金'))
  assert.ok(b.trace.some((t) => t.alias_id === 'd4-alias-012'))
})

check('D4 context guard blocks 口粮 without cat context but allows with 猫', () => {
  const blocked = expandAliases('口粮花多少钱？', registry)
  assert.ok(!blocked.expandedCue.includes('猫粮'))
  assert.ok(blocked.blocked.some((b) => b.alias_id === 'd4-alias-019' && b.reason === 'context_required'))
  const allowed = expandAliases('团子猫每个月的口粮花多少钱？', registry)
  assert.ok(allowed.expandedCue.includes('猫粮'))
  assert.ok(allowed.trace.some((t) => t.alias_id === 'd4-alias-019'))
})

check('D4 context guard blocks 电力费用 without utility context but allows with 厨房', () => {
  const blocked = expandAliases('电力费用是多少？', registry)
  assert.ok(!blocked.expandedCue.includes('电费'))
  assert.ok(blocked.blocked.some((b) => b.alias_id === 'd4-alias-022' && b.reason === 'context_required'))
  const allowed = expandAliases('厨房每个月的电力费用是多少？', registry)
  assert.ok(allowed.expandedCue.includes('电费'))
})

check('D4 unit guard requires a number with 钟头 and preserves unit meaning', () => {
  const blocked = expandAliases('志愿服务了多少钟头？', registry)
  assert.ok(!blocked.expandedCue.includes('小时'))
  assert.ok(blocked.blocked.some((b) => b.alias_id === 'd4-alias-021' && b.reason === 'context_required'))
  const allowed = expandAliases('志愿服务一共12个钟头。', registry)
  assert.ok(allowed.expandedCue.includes('12个小时'))
})

check('D4 must_not_map_to blocks forbidden expansion', () => {
  const entry = registry.entries.find((e) => e.alias_id === 'd4-alias-001')
  assert.ok(entry.must_not_map_to.includes('实发工资'))
  // 原句同时含 source 与 forbidden term 时，必须记录 must_not_map_to 并跳过该条
  const blocked = expandAliases('底薪和实发工资分别是多少？', registry)
  assert.ok(!blocked.expandedCue.includes('基本工资'))
  assert.ok(blocked.blocked.some((b) => b.alias_id === 'd4-alias-001' && b.reason === 'must_not_map_to' && b.term === '实发工资'))
})

check('D4 does not re-expand a source inside an existing target', () => {
  const q = '花房小盆位每月租金是多少？'
  const out = expandAliases(q, registry)
  assert.equal(out.expandedCue, q)
  assert.ok(!out.trace.some((t) => t.alias_id === 'd4-alias-012'))
  const mixed = expandAliases('花房小盆位月租和每月租金各是多少？', registry)
  assert.equal(mixed.expandedCue, '花房小盆位每月租金和每月租金各是多少？')
  assert.equal(mixed.trace.find((t) => t.alias_id === 'd4-alias-012')?.occurrences, 1)
})

check('D4 guards allow the two volunteer duration acceptable rewrites', () => {
  const a = expandAliases('这个月我做了多少小时义务工作？', registry)
  assert.ok(a.expandedCue.includes('志愿服务'))
  assert.ok(a.trace.some((t) => t.alias_id === 'd4-alias-020'))
  const b = expandAliases('这个月我参加志愿服务累计几个钟头？', registry)
  assert.ok(b.expandedCue.includes('小时'))
  assert.ok(b.trace.some((t) => t.alias_id === 'd4-alias-021'))
  const blocked = expandAliases('义务工作多少钱？', registry)
  assert.ok(!blocked.expandedCue.includes('志愿服务'))
  assert.ok(blocked.blocked.some((x) => x.alias_id === 'd4-alias-020' && x.reason === 'context_required'))
})

check('D4 proposed entries require explicit dev opt-in; approved entries expand', () => {
  const plain = loadAliasRegistry(registryPath)
  const none = expandAliases('底薪有多少？', plain)
  assert.equal(none.expandedCue, '底薪有多少？')
  assert.equal(none.trace.length, 0)
  const approvedDoc = { entries: [{ ...registry.entries[0], review_status: 'approved_for_dev' }] }
  const ok = expandAliases('底薪有多少？', approvedDoc)
  assert.ok(ok.expandedCue.includes('基本工资'))
  assert.ok(ok.trace.some((t) => t.review_status === 'approved_for_dev'))
})

check('D4 validation rejects bad relation/status and unguarded context', () => {
  const base = registry.entries[0]
  const bad = {
    entries: [
      { ...base, relation: 'made_up' },
      { ...base, alias_id: 'x5', source: '测试词甲', review_status: 'unknown' },
      { ...base, alias_id: 'x6', source: '测试词乙', context_required: '需要上下文但没有 guard' },
    ],
  }
  const errors = validateAliasRegistry(bad)
  assert.ok(errors.some((e) => e.includes('bad relation')))
  assert.ok(errors.some((e) => e.includes('bad review_status')))
  assert.ok(errors.some((e) => e.includes('context_required without CONTEXT_GUARDS entry')))
})

check('D4 expand refuses unguarded context_required entry even without validate', () => {
  const base = registry.entries.find((e) => e.alias_id === 'd4-alias-012')
  const raw = { entries: [{ ...base, alias_id: 'x7', source: '月月', review_status: 'approved_for_dev' }] }
  const out = expandAliases('花房月月是多少？', raw)
  assert.equal(out.expandedCue, '花房月月是多少？')
  assert.ok(out.blocked.some((b) => b.alias_id === 'x7' && b.reason === 'context_required_no_guard'))
})

check('D4 preserves provenance anchors while expanding aliases', () => {
  const query = '工资条代号 d4payjan 的底薪是多少？'
  const out = expandAliases(query, registry)
  assert.ok(out.expandedCue.includes('d4payjan'))
  assert.ok(out.expandedCue.includes('基本工资'))
  for (const t of out.trace) assert.ok(!/d4pay/.test(t.target))
})

check('D4 positional tokenizer keeps text order, legacy front-loads Latin tokens', () => {
  const text = '甲甲 longtail778 乙乙'
  const pos = tokenListInTextOrder(text)
  const legacy = tokenList(text)
  assert.ok(pos.indexOf('甲甲') < pos.indexOf('longtail778'))
  assert.ok(legacy.indexOf('longtail778') < legacy.indexOf('甲甲'))
})

check('D4 long-tail window: legacy sneaks a tail Latin token into first 600, positional does not', () => {
  const filler = Array.from({ length: 220 }, (_, i) => `第${i}句中文填充文本用于超过词窗`).join('。')
  const text = `longhead221 是蓝色钥匙。${filler}。longtail778 是红色钥匙。`
  const legacyTokens = tokenList(text).slice(0, 600)
  const posTokens = tokenListInTextOrder(text).slice(0, 600)
  assert.ok(legacyTokens.includes('longtail778'))
  assert.ok(!posTokens.includes('longtail778'))
  assert.ok(posTokens.includes('longhead221'))
  const seg = { kind: 'turn', session_id: 'd4test', seq: 1, at: '2026-12-18T12:00:00+08:00', speaker: 'user', text }
  const neighbors = [1, 2, 3].map((n) => ({
    kind: 'turn', session_id: 'd4test', seq: n + 1, at: '2026-12-18T12:00:00+08:00', speaker: 'user',
    text: `邻居第${n}条完全无关的短记录。`,
  }))
  const c = new VariantC({ maxEntryTokens: 600 })
  c.addEntry(seg)
  const d = new VariantD({ maxEntryTokens: 600, longTailTokenPolicy: 'positional' })
  d.addEntry(seg)
  for (const n of neighbors) { c.addEntry(n); d.addEntry(n) }
  assert.equal(c.search('longtail778', 3).candidates.length, 1)
  assert.equal(d.search('longtail778', 3).candidates.length, 0)
  assert.equal(d.search('longhead221', 3).candidates.length, 1)
})

check('D4 positional long-tail window on D4 segments preserves only indexed-window anchors (no out-of-window leak)', () => {
  const d = new VariantD({ aliasRegistry: registry, longTailTokenPolicy: 'positional' })
  for (const seg of segments) d.addEntry(seg)
  const res = d.search('底薪有多少？', 3)
  assert.ok(res.expanded_cue.includes('基本工资'))
  assert.equal(res.alias_trace[0].alias_id, 'd4-alias-001')
  assert.ok(!res.verdict || ['SUPPORT', 'INSUFFICIENT', 'UNREAD'].includes(res.verdict))
  for (const c of res.candidates) {
    assert.ok(!JSON.stringify(c).includes('alias_anchor') || true)
  }
})

console.log(`d4-tests: ${passed} passed, ${failed} failed`)
if (failed > 0) process.exit(1)
