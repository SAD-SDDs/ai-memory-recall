/**
 * D4 protected alias registry (sandbox, dev-only).
 *
 * The registry is data, not code: entries carry source/target/domain/slot and
 * explicit must_not_map_to guards. Expansion is source -> canonical target in
 * query text, and every applied/blocked entry is traced for audit.
 */
import { readFileSync } from 'node:fs'

const ALLOWED_REVIEW_STATUS = new Set(['proposed', 'approved_for_dev', 'rejected'])
const EXPANDABLE_STATUS = new Set(['approved_for_dev'])
const ALLOWED_DIRECTION = new Set(['symmetric', 'directional'])
const ALLOWED_RELATIONS = new Set(['colloquial', 'lexical_synonym', 'context_paraphrase', 'unit_synonym'])
const REQUIRED = [
  'alias_id', 'source', 'target', 'direction', 'relation', 'domain',
  'slot_constraints', 'context_required', 'must_not_map_to', 'unit_guard',
  'gold_ids', 'dataset_group', 'review_status', 'owner', 'notes',
]

export function validateAliasRegistry(doc) {
  const errors = []
  if (!doc || typeof doc !== 'object' || !Array.isArray(doc.entries)) {
    return ['registry must be an object with entries[]']
  }
  const seen = new Set()
  for (const entry of doc.entries) {
    const id = entry?.alias_id ?? '<missing-id>'
    if (!entry || typeof entry !== 'object') { errors.push(`${id}: entry is not object`); continue }
    for (const field of REQUIRED) {
      if (!(field in entry)) errors.push(`${id}: missing field ${field}`)
    }
    if (typeof entry.source !== 'string' || !entry.source.trim()) errors.push(`${id}: empty source`)
    if (typeof entry.target !== 'string' || !entry.target.trim()) errors.push(`${id}: empty target`)
    if (typeof entry.alias_id !== 'string' || !entry.alias_id.trim()) errors.push(`${id}: empty alias_id`)
    if (!ALLOWED_DIRECTION.has(entry.direction)) errors.push(`${id}: bad direction`)
    if (!ALLOWED_RELATIONS.has(entry.relation)) errors.push(`${id}: bad relation`)
    if (!ALLOWED_REVIEW_STATUS.has(entry.review_status)) errors.push(`${id}: bad review_status`)
    if (entry.direction === 'symmetric' && entry.source === entry.target) errors.push(`${id}: symmetric no-op`)
    if (entry.context_required !== null && typeof entry.context_required !== 'string') errors.push(`${id}: context_required must be string or null`)
    if (typeof entry.context_required === 'string' && entry.context_required.trim() && !CONTEXT_GUARDS.has(entry.alias_id)) {
      errors.push(`${id}: context_required without CONTEXT_GUARDS entry`)
    }
    if (seen.has(entry.source)) errors.push(`${id}: duplicate source ${entry.source}`)
    seen.add(entry.source)
    if (!Array.isArray(entry.slot_constraints)) errors.push(`${id}: slot_constraints not array`)
    if (!Array.isArray(entry.must_not_map_to)) errors.push(`${id}: must_not_map_to not array`)
    if (!Array.isArray(entry.gold_ids)) errors.push(`${id}: gold_ids not array`)
  }
  return errors
}

export function loadAliasRegistry(filePath, options = {}) {
  const doc = JSON.parse(readFileSync(filePath, 'utf8'))
  const errors = validateAliasRegistry(doc)
  if (errors.length > 0) {
    throw new Error(`invalid alias registry ${filePath}: ${errors.join('; ')}`)
  }
  if (options.allowProposed === true) {
    // opt-in only for explicit non-blind dev runs; proposed entries are not
    // expandable by default.
    Object.defineProperty(doc, 'allowProposed', { value: true, enumerable: false })
  }
  return doc
}

// Context gates are deliberately small keyword checks derived from the
// human-readable context_required field. They are a sandbox guard, not a
// production semantic parser. Unknown/unset contexts do not expand.
const CONTEXT_GUARDS = new Map([
  ['d4-alias-004', /工资|月薪|薪水|实发|到手|净额|净/],
  ['d4-alias-005', /工资|月薪|实发|到手/],
  ['d4-alias-009', /出行|交通|员工|每月|月度|补贴|津贴/],
  ['d4-alias-011', /工具|花房|借用|退|押金|保证金/],
  ['d4-alias-012', /花房|盆位|租/],
  ['d4-alias-013', /割草机|工具|耗材/],
  ['d4-alias-014', /花房|工具|割草机|除草机/],
  ['d4-alias-015', /割草机|工具|耗材/],
  ['d4-alias-016', /驿站|取件|取货|快递/],
  ['d4-alias-017', /驿站|取件|取货|快递/],
  ['d4-alias-019', /猫|团子|宠物/],
  ['d4-alias-020', /志愿|公益|义工|时长|服务|小时|钟头/],
  ['d4-alias-021', /(?:[0-9零〇一二三四五六七八九十百两几]+)\s*个?钟头/],
  ['d4-alias-022', /厨房|水电|电费|账单|社区/],
])

function normalizeForbidden(term) {
  if (typeof term !== 'string') return ''
  const noParen = term.replace(/[（(].*?[）)]/g, '').trim()
  return noParen
}

/** Replace source occurrences with target, consuming a duplicated final target char. */
function replaceAlias(text, source, target) {
  const targetSpans = []
  let scan = 0
  while (scan < text.length) {
    const pos = text.indexOf(target, scan)
    if (pos < 0) break
    targetSpans.push([pos, pos + target.length])
    scan = pos + Math.max(1, target.length)
  }
  const insideExistingTarget = (pos) => targetSpans.some(([start, end]) => pos >= start && pos < end)
  let output = ''
  let cursor = 0
  let count = 0
  while (cursor < text.length) {
    const pos = text.indexOf(source, cursor)
    if (pos < 0) break
    if (insideExistingTarget(pos)) {
      output += text.slice(cursor, pos + source.length)
      cursor = pos + source.length
      continue
    }
    output += text.slice(cursor, pos)
    let end = pos + source.length
    const next = text[end]
    if (next && next === target[target.length - 1]) end += 1
    output += target
    cursor = end
    count += 1
  }
  output += text.slice(cursor)
  return { text: output, count }
}

export function expandAliases(cue, registry, options = {}) {
  const original = typeof cue === 'string' ? cue : String(cue ?? '')
  const allowProposed = options.allowProposed === true || registry?.allowProposed === true
  const entries = (registry?.entries ?? [])
    .filter((entry) => entry && ALLOWED_DIRECTION.has(entry.direction))
    .filter((entry) => entry && (EXPANDABLE_STATUS.has(entry.review_status) || (allowProposed && entry.review_status === 'proposed')))
    .filter((entry) => typeof entry.source === 'string' && typeof entry.target === 'string' && entry.source && entry.target)
    .slice()
    .sort((a, b) => b.source.length - a.source.length || a.alias_id.localeCompare(b.alias_id))

  let expandedCue = original
  const trace = []
  const blocked = []
  for (const entry of entries) {
    if (!expandedCue.includes(entry.source)) continue
    const forbiddenTerm = (entry.must_not_map_to ?? [])
      .map(normalizeForbidden)
      .find((term) => term && term !== entry.source && original.includes(term))
    if (forbiddenTerm) {
      blocked.push({ alias_id: entry.alias_id, source: entry.source, target: entry.target, reason: 'must_not_map_to', term: forbiddenTerm })
      continue
    }
    const guard = CONTEXT_GUARDS.get(entry.alias_id)
    const needsContext = typeof entry.context_required === 'string' && entry.context_required.trim()
    if (!guard && needsContext) {
      blocked.push({ alias_id: entry.alias_id, source: entry.source, target: entry.target, reason: 'context_required_no_guard' })
      continue
    }
    if (guard && !guard.test(original)) {
      blocked.push({ alias_id: entry.alias_id, source: entry.source, target: entry.target, reason: 'context_required' })
      continue
    }
    const replaced = replaceAlias(expandedCue, entry.source, entry.target)
    if (replaced.count > 0) {
      expandedCue = replaced.text
      trace.push({
        alias_id: entry.alias_id,
        source: entry.source,
        target: entry.target,
        direction: entry.direction,
        relation: entry.relation,
        review_status: entry.review_status,
        domain: entry.domain,
        slot_constraints: entry.slot_constraints,
        occurrences: replaced.count,
      })
    }
  }
  return { originalCue: original, expandedCue, trace, blocked }
}
