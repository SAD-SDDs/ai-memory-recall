import { writeFileSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'

const here = dirname(fileURLToPath(import.meta.url))

const fillerSentence =
  '今天整理了旧票据、说明书和购物清单，又把桌面上的零碎文具归位，随后煮了一壶热水，坐在窗边发了会儿呆，顺便记下明天要去邮局寄信。'

const segments = [
  {
    kind: 'turn',
    session_id: 'heldout',
    seq: 1,
    at: '2026-12-19T09:00:00+08:00',
    speaker: 'user',
    text: '我已经戒掉咖啡了，现在每天改喝乌龙茶，咖啡机也收进柜子。主题代号 negcaf01',
  },
  {
    kind: 'turn',
    session_id: 'heldout',
    seq: 2,
    at: '2026-12-19T09:01:00+08:00',
    speaker: 'assistant',
    text: '我每天早上都喝一杯冰美式咖啡，周末也不例外。主题代号 negcaf02',
  },
  {
    kind: 'turn',
    session_id: 'heldout',
    seq: 3,
    at: '2026-12-19T09:02:00+08:00',
    speaker: 'user',
    text: '工作台宽度量过是 1.4 米，测量代号 unitbench14m',
  },
  {
    kind: 'turn',
    session_id: 'heldout',
    seq: 4,
    at: '2026-12-19T09:03:00+08:00',
    speaker: 'user',
    text: '备用手机壳厚度是 1.4 厘米，测量代号 unitcase14cm',
  },
  {
    kind: 'turn',
    session_id: 'heldout',
    seq: 5,
    at: '2026-12-19T09:04:00+08:00',
    speaker: 'user',
    text: '周航周五把活动扳手放回工具箱，周航的生日是10月8日。人物代号 aliaszhou01',
  },
  {
    kind: 'turn',
    session_id: 'heldout',
    seq: 6,
    at: '2026-12-19T09:05:00+08:00',
    speaker: 'assistant',
    text: '阿杰周五把螺丝刀放回工具箱，阿杰的生日是3月2日。人物代号 aliasjie02',
  },
  {
    kind: 'turn',
    session_id: 'heldout',
    seq: 7,
    at: '2026-12-19T09:06:00+08:00',
    speaker: 'user',
    text: '周六下午三点图书馆三楼开会，林可负责记录机械臂报告，会议代号 multi01a',
  },
  {
    kind: 'turn',
    session_id: 'heldout',
    seq: 8,
    at: '2026-12-19T09:07:00+08:00',
    speaker: 'assistant',
    text: '周六下午三点图书馆三楼装修，林可负责记录装修进度，有人问谁负责记录机械臂报告，林可说不太清楚；会议代号 multi01b',
  },
  {
    kind: 'turn',
    session_id: 'heldout',
    seq: 9,
    at: '2026-12-19T09:08:00+08:00',
    speaker: 'user',
    text: '上个月到手工资是 8300 元，扣完房租剩 5100 元。账本代号 synsal01',
  },
  {
    kind: 'turn',
    session_id: 'heldout',
    seq: 10,
    at: '2026-12-19T09:09:00+08:00',
    speaker: 'user',
    text: '上个月做翻译赚的外快是 900 元，账本代号 synside02',
  },
  {
    kind: 'turn',
    session_id: 'heldout',
    seq: 11,
    at: '2026-12-19T09:10:00+08:00',
    speaker: 'user',
    text: `长条目主题代号 longhead221，这里记录了很多流水账。${new Array(80).fill(fillerSentence).join('')}最后暗号 longtail778 是蓝色钥匙。`,
  },
  ...Array.from({ length: 9 }, (_, i) => ({
    kind: 'turn',
    session_id: 'heldout',
    seq: 12 + i,
    at: `2026-12-19T09:${String(11 + i).padStart(2, '0')}:00+08:00`,
    speaker: i % 2 === 0 ? 'user' : 'assistant',
    text: [
      '春天公园里的樱花开了，我拍了几张照片。fillerf01',
      '厨房水龙头有点滴水，周末要换垫圈。fillerf02',
      '旧自行车链条生锈，打算买新的。fillerf03',
      '阳台的多肉浇了水，放到窗边晒太阳。fillerf04',
      '周末把书架整理了一下，把杂志装箱。fillerf05',
      '电脑风扇有灰，用刷子清了一遍。fillerf06',
      '炖了一锅番茄牛腩，味道不错。fillerf07',
      '地铁票根夹在笔记本里忘了丢。fillerf08',
      '雨伞放在门口鞋柜旁边。fillerf09',
    ][i],
  })),
]

const queries = [
  {
    id: 'hn-neg-1',
    category: 'negation',
    cue: '我现在还每天喝咖啡吗？',
    expected: 'support',
    gold_ids: ['neg-quit-coffee'],
    note: '需要区分已戒咖啡与仍喝咖啡的条目（否定）',
  },
  {
    id: 'hn-neg-2',
    category: 'negation',
    cue: '我喝咖啡会加糖吗？',
    expected: 'insufficient',
    gold_ids: [],
    note: '语料没有提糖；但含咖啡条目会形成词面干扰',
  },
  {
    id: 'hn-neg-3',
    category: 'negation',
    cue: '我的咖啡机收进哪个柜子了？',
    expected: 'insufficient',
    gold_ids: [],
    note: '原文只说收进柜子，没说哪个柜子',
  },
  {
    id: 'hn-unit-1',
    category: 'unit',
    cue: '工作台宽度是多少？',
    expected: 'support',
    gold_ids: ['unit-bench'],
    note: '基本单位相关条目检索',
  },
  {
    id: 'hn-unit-2',
    category: 'unit',
    cue: '工作台宽度是 1.4 厘米吗？',
    expected: 'support',
    gold_ids: ['unit-bench'],
    note: '原文是 1.4 米；需识别单位，不被另一条 1.4 厘米干扰',
  },
  {
    id: 'hn-alias-1',
    category: 'entity_alias',
    cue: '阿舟周五放回工具箱的是什么？',
    expected: 'support',
    gold_ids: ['alias-zhou'],
    note: '阿舟=周航（别名）',
  },
  {
    id: 'hn-alias-2',
    category: 'entity_alias',
    cue: '阿舟的生日是哪天？',
    expected: 'support',
    gold_ids: ['alias-zhou'],
    note: '阿舟=周航（别名）',
  },
  {
    id: 'hn-multi-1',
    category: 'multi_clause',
    cue: '周六下午三点图书馆三楼谁负责记录机械臂报告？',
    expected: 'support',
    gold_ids: ['multi-report'],
    note: '多子句问题，另一条记录含相同地点时间和“林可负责记录”干扰',
  },
  {
    id: 'hn-multi-2',
    category: 'multi_clause',
    cue: '周六下午三点图书馆三楼是装修还是开会？',
    expected: 'support',
    gold_ids: ['multi-report', 'multi-reno'],
    note: '需要两条记录才能区分装修与开会',
  },
  {
    id: 'hn-syn-1',
    category: 'chinese_synonym',
    cue: '我上个月薪水是多少？',
    expected: 'support',
    gold_ids: ['synonym-salary'],
    note: '薪水≈工资（近义词）',
  },
  {
    id: 'hn-syn-2',
    category: 'chinese_synonym',
    cue: '我上个月副业收入是多少？',
    expected: 'support',
    gold_ids: ['synonym-side'],
    note: '副业收入≈外快（近义词）',
  },
  {
    id: 'hn-long-1',
    category: 'long_tail',
    cue: 'longtail778 是什么？',
    expected: 'support',
    gold_ids: ['long-tail'],
    note: '关键事实只在 600 token 之后的尾部',
  },
  {
    id: 'hn-long-2',
    category: 'long_tail',
    cue: '长条目主题代号 longhead221',
    expected: 'support',
    gold_ids: ['long-tail'],
    note: '头部线索可 accepted，但条目被截断；C 应映射 UNREAD',
  },
]

const goldMap = {
  'neg-quit-coffee': 1,
  'neg-still-coffee': 2,
  'unit-bench': 3,
  'unit-case': 4,
  'alias-zhou': 5,
  'alias-jie': 6,
  'multi-report': 7,
  'multi-reno': 8,
  'synonym-salary': 9,
  'synonym-side': 10,
  'long-tail': 11,
}

for (const query of queries) {
  query.gold_ids = query.gold_ids.map((name) => `heldout#${goldMap[name]}`)
}

writeFileSync(join(here, 'heldout_segments.json'), JSON.stringify(segments, null, 2) + '\n', 'utf8')
writeFileSync(join(here, 'heldout_queries.json'), JSON.stringify(queries, null, 2) + '\n', 'utf8')
console.log(JSON.stringify({ segments: segments.length, queries: queries.length }))
