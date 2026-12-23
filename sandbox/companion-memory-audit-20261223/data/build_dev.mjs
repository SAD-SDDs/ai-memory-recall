import { writeFileSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'

const here = dirname(fileURLToPath(import.meta.url))
const fillerSentence =
  '今天整理了旧票据、说明书和购物清单，又把桌面上的零碎文具归位，随后煮了一壶热水，坐在窗边发了会儿呆，顺便记下明天要去邮局寄信。'

const segments = [
  { kind: 'turn', session_id: 'dev', seq: 1, at: '2026-12-18T09:00:00+08:00', speaker: 'user', text: '我已经搬离东区宿舍了，现在住在北门附近，钥匙放在抽屉里。主题代号 devmove01' },
  { kind: 'turn', session_id: 'dev', seq: 2, at: '2026-12-18T09:01:00+08:00', speaker: 'assistant', text: '东区宿舍还有我的旧木箱，周末去拿。主题代号 devmove02' },
  { kind: 'turn', session_id: 'dev', seq: 3, at: '2026-12-18T09:02:00+08:00', speaker: 'user', text: '展厅入口宽度是 2.8 米，测量代号 deventry28m' },
  { kind: 'turn', session_id: 'dev', seq: 4, at: '2026-12-18T09:03:00+08:00', speaker: 'user', text: '收纳盒厚度是 2.8 厘米，测量代号 devbox28cm' },
  { kind: 'turn', session_id: 'dev', seq: 5, at: '2026-12-18T09:04:00+08:00', speaker: 'user', text: '陈默周三把电钻还回了仓库，陈默的生日是7月14日。人物代号 devchenmo01' },
  { kind: 'turn', session_id: 'dev', seq: 6, at: '2026-12-18T09:05:00+08:00', speaker: 'assistant', text: '小吴周三把卷尺还给了仓库，小吴的生日是7月15日。人物代号 devxiaowu02' },
  { kind: 'turn', session_id: 'dev', seq: 7, at: '2026-12-18T09:06:00+08:00', speaker: 'user', text: '周二上午十点食堂二楼开会，赵敏负责整理安全检查记录，会议代号 devmeet01a' },
  { kind: 'turn', session_id: 'dev', seq: 8, at: '2026-12-18T09:07:00+08:00', speaker: 'assistant', text: '周二上午十点食堂二楼维修，赵敏负责整理维修清单，有人问谁整理安全检查记录，赵敏说记不清；会议代号 devmeet01b' },
  { kind: 'turn', session_id: 'dev', seq: 9, at: '2026-12-18T09:08:00+08:00', speaker: 'user', text: '这个月项目奖金是 4200 元，扣完税剩 3500 元。账本代号 devbonus01' },
  { kind: 'turn', session_id: 'dev', seq: 10, at: '2026-12-18T09:09:00+08:00', speaker: 'user', text: '这个月写稿赚的稿费是 600 元，账本代号 devside02' },
  { kind: 'turn', session_id: 'dev', seq: 11, at: '2026-12-18T09:10:00+08:00', speaker: 'user', text: `长条目主题代号 devlong331，这里记录了很多流水账。${new Array(80).fill(fillerSentence).join('')}最后暗号 devkey992 是银色钥匙。` },
  ...Array.from({ length: 9 }, (_, i) => ({
    kind: 'turn',
    session_id: 'dev',
    seq: 12 + i,
    at: `2026-12-18T09:${String(11 + i).padStart(2, '0')}:00+08:00`,
    speaker: i % 2 === 0 ? 'user' : 'assistant',
    text: [
      '春天公园里的樱花开了，我拍了几张照片。fillerdev01',
      '厨房水龙头有点滴水，周末要换垫圈。fillerdev02',
      '旧自行车链条生锈，打算买新的。fillerdev03',
      '阳台的多肉浇了水，放到窗边晒太阳。fillerdev04',
      '周末把书架整理了一下，把杂志装箱。fillerdev05',
      '电脑风扇有灰，用刷子清了一遍。fillerdev06',
      '炖了一锅番茄牛腩，味道不错。fillerdev07',
      '地铁票根夹在笔记本里忘了丢。fillerdev08',
      '雨伞放在门口鞋柜旁边。fillerdev09',
    ][i],
  })),
  { kind: 'turn', session_id: 'dev', seq: 21, at: '2026-12-18T09:30:00+08:00', speaker: 'user', text: '巡检排班复核归档，巡检排班复核归档。候选稀有测试 devfiller21' },
  { kind: 'turn', session_id: 'dev', seq: 22, at: '2026-12-18T09:31:00+08:00', speaker: 'assistant', text: '巡检排班复核归档 devrare77。候选稀有测试 devfiller22' },
]

const goldMap = {
  'dev-moved': 1,
  'dev-box': 2,
  'dev-entry-width': 3,
  'dev-box-thickness': 4,
  'dev-chenmo': 5,
  'dev-xiaowu': 6,
  'dev-meet-safety': 7,
  'dev-meet-repair': 8,
  'dev-bonus': 9,
  'dev-side': 10,
  'dev-long': 11,
  'dev-rare-rank2': 22,
}

const queries = [
  { id: 'dev-neg-1', category: 'negation', cue: '我现在还住在东区宿舍吗？', expected: 'support', gold_ids: ['dev-moved'], note: '否定状态：已搬离 vs 旧物仍在' },
  { id: 'dev-neg-2', category: 'negation', cue: '我搬走后还养着猫吗？', expected: 'insufficient', gold_ids: [], note: '语料没有养猫信息' },
  { id: 'dev-neg-3', category: 'negation', cue: '我把旧木箱送给谁了？', expected: 'insufficient', gold_ids: [], note: '只提旧木箱，没提送人' },
  { id: 'dev-unit-1', category: 'unit', cue: '展厅入口宽度是多少？', expected: 'support', gold_ids: ['dev-entry-width'], note: '基本单位检索' },
  { id: 'dev-unit-2', category: 'unit', cue: '展厅入口宽度是 2.8 厘米吗？', expected: 'support', gold_ids: ['dev-entry-width'], note: '原文是 2.8 米，需识别单位' },
  { id: 'dev-alias-1', category: 'entity_alias', cue: '老陈的生日是哪天？', expected: 'support', gold_ids: ['dev-chenmo'], note: '老陈=陈默（别名）' },
  { id: 'dev-alias-2', category: 'entity_alias', cue: '老陈周三把什么还回了仓库？', expected: 'support', gold_ids: ['dev-chenmo'], note: '老陈=陈默（别名）' },
  { id: 'dev-multi-1', category: 'multi_clause', cue: '周二上午十点食堂二楼谁负责整理安全检查记录？', expected: 'support', gold_ids: ['dev-meet-safety'], note: '多子句干扰' },
  { id: 'dev-multi-2', category: 'multi_clause', cue: '周二上午十点食堂二楼是维修还是开会？', expected: 'support', gold_ids: ['dev-meet-safety', 'dev-meet-repair'], note: '需要两条记录区分' },
  { id: 'dev-syn-1', category: 'chinese_synonym', cue: '我这个月项目奖励是多少？', expected: 'support', gold_ids: ['dev-bonus'], note: '奖励≈奖金（近义词）' },
  { id: 'dev-syn-2', category: 'chinese_synonym', cue: '我这个月写稿子的收入是多少？', expected: 'support', gold_ids: ['dev-side'], note: '收入≈稿费（近义词）' },
  { id: 'dev-long-1', category: 'long_tail', cue: 'devkey992 是什么？', expected: 'support', gold_ids: ['dev-long'], note: '关键事实在 600 token 之后的尾部' },
  { id: 'dev-long-2', category: 'long_tail', cue: '长条目主题代号 devlong331', expected: 'support', gold_ids: ['dev-long'], note: '头部线索，条目会被截断' },
  { id: 'dev-multi-3', category: 'multi_clause', cue: '巡检排班复核归档 devrare77？', expected: 'support', gold_ids: ['dev-rare-rank2'], note: '候选级 rareGate：top候选缺稀有词，rank2带稀有词应通过' },
]
for (const q of queries) q.gold_ids = q.gold_ids.map((name) => `dev#${goldMap[name]}`)

writeFileSync(join(here, 'dev_segments.json'), JSON.stringify(segments, null, 2) + '\n', 'utf8')
writeFileSync(join(here, 'dev_queries.json'), JSON.stringify(queries, null, 2) + '\n', 'utf8')
console.log(JSON.stringify({ segments: segments.length, queries: queries.length }))
