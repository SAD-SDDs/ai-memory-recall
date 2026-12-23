import { writeFile } from 'node:fs/promises'
import { fileURLToPath } from 'node:url'
import { dirname, join } from 'node:path'

const here = dirname(fileURLToPath(import.meta.url))
const base = '2026-12-20T10:00:00.000Z'

const defs = [
  ['cmnshare medalpha medbeta medgamma rare00', 'synthetic topic zero about alpha beta gamma'],
  ['cmnshare medalpha medbeta meddelta rare01', 'synthetic topic one about alpha beta delta'],
  ['cmnshare medalpha medbeta rare02', 'synthetic topic two about alpha beta'],
  ['cmnshare medalpha rare03', 'synthetic topic three about alpha'],
  ['cmnshare medbeta rare04', 'synthetic topic four about beta'],
  ['cmnshare medgamma rare05', 'synthetic topic five about gamma'],
  ['cmnshare medgamma rare06', 'synthetic topic six about gamma'],
  ['cmnshare meddelta rare07', 'synthetic topic seven about delta'],
  ['medepsilon rare08', 'synthetic topic eight about epsilon'],
  ['cmnshare medepsilon rare09', 'synthetic topic nine about epsilon'],
  ['rare10', 'synthetic topic ten'],
  ['rare11', 'synthetic topic eleven'],
  ['rare12', 'synthetic topic twelve'],
  ['rare13', 'synthetic topic thirteen'],
  ['cmnshare rare14', 'synthetic topic fourteen'],
  ['rare15', 'synthetic topic fifteen'],
  ['rare16', 'synthetic topic sixteen'],
]

const fillers = (n, prefix) => Array.from({ length: n }, (_, i) => `${prefix}${i}`).join(' ')

const segments = defs.map(([tokens, note], i) => ({
  kind: 'turn',
  session_id: 'syn-session',
  seq: i + 1,
  at: new Date(Date.parse(base) + i * 60000).toISOString(),
  speaker: i % 2 === 0 ? 'user' : 'assistant',
  system_context: false,
  text: `entry${i} ${tokens} ${note}`,
}))

segments.push({
  kind: 'turn',
  session_id: 'syn-session',
  seq: 18,
  at: new Date(Date.parse(base) + 17 * 60000).toISOString(),
  speaker: 'user',
  system_context: false,
  text: `entry17 ${Array.from({ length: 650 }, () => 'rare17').join(' ')}`,
})
segments.push({
  kind: 'turn',
  session_id: 'syn-session',
  seq: 19,
  at: new Date(Date.parse(base) + 18 * 60000).toISOString(),
  speaker: 'assistant',
  system_context: false,
  text: `entry18 tail ${fillers(650, 'filltail')} rare18`,
})
segments.push({
  kind: 'turn',
  session_id: 'syn-session',
  seq: 20,
  at: new Date(Date.parse(base) + 19 * 60000).toISOString(),
  speaker: 'user',
  system_context: false,
  text: 'entry19 rare19 final synthetic topic',
})

const queries = [
  { id: 'S01', cue: 'rare00 medalpha', expected: 'support', gold_ids: ['syn-session#1'] },
  { id: 'S02', cue: 'rare01 medbeta', expected: 'support', gold_ids: ['syn-session#2'] },
  { id: 'S03', cue: 'rare02 medalpha', expected: 'support', gold_ids: ['syn-session#3'] },
  { id: 'S04', cue: 'rare03 medalpha', expected: 'support', gold_ids: ['syn-session#4'] },
  { id: 'S05', cue: 'rare04 medbeta', expected: 'support', gold_ids: ['syn-session#5'] },
  { id: 'S06', cue: 'rare05 medgamma', expected: 'support', gold_ids: ['syn-session#6'] },
  { id: 'S07', cue: 'rare07 meddelta', expected: 'support', gold_ids: ['syn-session#8'] },
  { id: 'S08', cue: 'rare08 medepsilon', expected: 'support', gold_ids: ['syn-session#9'] },
  { id: 'S09', cue: 'rare10', expected: 'support', gold_ids: ['syn-session#11'] },
  { id: 'S10', cue: 'rare17', expected: 'support', gold_ids: ['syn-session#18'] },
  { id: 'N01', cue: 'nonexistentone', expected: 'insufficient', gold_ids: [], trap: 'no_match' },
  { id: 'N02', cue: 'ghostone ghosttwo', expected: 'insufficient', gold_ids: [], trap: 'no_match' },
  { id: 'N03', cue: 'rare02 ghostmissing ghosttwo', expected: 'insufficient', gold_ids: [], trap: 'missing_term' },
  { id: 'N04', cue: 'rare03 phantomone phantomic', expected: 'insufficient', gold_ids: [], trap: 'missing_term' },
  { id: 'N05', cue: 'cmnshare medalpha medbeta medgamma rare12', expected: 'insufficient', gold_ids: [], trap: 'global_rare' },
  { id: 'N06', cue: 'cmnshare medalpha medbeta meddelta rare11', expected: 'insufficient', gold_ids: [], trap: 'global_rare' },
  { id: 'N07', cue: 'rare11 ghostalpha ghostbeta', expected: 'insufficient', gold_ids: [], trap: 'missing_term' },
  { id: 'N08', cue: 'ghostgamma ghostdelta', expected: 'insufficient', gold_ids: [], trap: 'no_match' },
  { id: 'N09', cue: 'onlyhighfreq cmnshare', expected: 'insufficient', gold_ids: [], trap: 'high_freq_only' },
  { id: 'N10', cue: 'rare06 ghostm1 ghostm2', expected: 'insufficient', gold_ids: [], trap: 'missing_term' },
]

await writeFile(join(here, 'synthetic_segments.json'), JSON.stringify(segments, null, 2) + '\n', 'utf8')
await writeFile(join(here, 'synthetic_queries.json'), JSON.stringify(queries, null, 2) + '\n', 'utf8')
console.log(JSON.stringify({ segments: segments.length, queries: queries.length }))
