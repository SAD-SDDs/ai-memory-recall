# Strong-channel diagnostic (dev + old heldout regression, read-only)

## hn-neg-1 cue token 明细（B）

cue: 我现在还每天喝咖啡吗？

| token | role | df | dfRatio | idf | inCanonicalDenom | matchesGold#1 |
|---|---|---:|---:|---:|---|---|
| 我现 | function | 0 | 0 | 3.7377 | false | false |
| 现在 | content | 1 | 0.05 | 2.6391 | true | true |
| 在还 | function | 0 | 0 | 3.7377 | false | false |
| 还每 | function | 0 | 0 | 3.7377 | false | false |
| 每天 | content | 2 | 0.1 | 2.1282 | true | true |
| 天喝 | content | 0 | 0 | 3.7377 | true | false |
| 喝咖 | content | 0 | 0 | 3.7377 | true | false |
| 咖啡 | content | 2 | 0.1 | 2.1282 | true | true |
| 啡吗 | function | 0 | 0 | 3.7377 | false | false |

canonicalDenom=14.3709; top=heldout#1; accepted=null; verdict=INSUFFICIENT

gold#1 text: 我已经戒掉咖啡了，现在每天改喝乌龙茶，咖啡机也收进柜子。主题代号 negcaf01

gold#1 matched:
["现在","每天","咖啡"]
content:
["现在","每天","咖啡"]
function:
[]

## hn-multi-1 cue/gold（B）

cue: 周六下午三点图书馆三楼谁负责记录机械臂报告？

top=heldout#7; topCandidate={
  "rank": 1,
  "id": "heldout#7",
  "score": 1,
  "coverage": 1,
  "raw_coverage": 0.8562,
  "rare_hit": false,
  "rare_tokens": [],
  "contentMatchedCount": 18,
  "contentTotal": 18,
  "contentRatio": 1,
  "matches": [
    "周六",
    "六下",
    "下午",
    "午三",
    "三点",
    "点图",
    "图书",
    "书馆",
    "馆三",
    "三楼",
    "负责",
    "责记",
    "记录",
    "录机",
    "机械",
    "械臂",
    "臂报",
    "报告"
  ],
  "contentMatches": [
    "周六",
    "六下",
    "下午",
    "午三",
    "三点",
    "点图",
    "图书",
    "书馆",
    "馆三",
    "三楼",
    "负责",
    "责记",
    "记录",
    "录机",
    "机械",
    "械臂",
    "臂报",
    "报告"
  ],
  "functionMatches": [],
  "strongPass": true
}

gold#7 text: 周六下午三点图书馆三楼开会，林可负责记录机械臂报告，会议代号 multi01a

gold#7 detail:
{
  "id": "heldout#7",
  "text": "周六下午三点图书馆三楼开会，林可负责记录机械臂报告，会议代号 multi01a",
  "len": 26,
  "matches": [
    "周六",
    "六下",
    "下午",
    "午三",
    "三点",
    "点图",
    "图书",
    "书馆",
    "馆三",
    "三楼",
    "负责",
    "责记",
    "记录",
    "录机",
    "机械",
    "械臂",
    "臂报",
    "报告"
  ],
  "contentMatches": [
    "周六",
    "六下",
    "下午",
    "午三",
    "三点",
    "点图",
    "图书",
    "书馆",
    "馆三",
    "三楼",
    "负责",
    "责记",
    "记录",
    "录机",
    "机械",
    "械臂",
    "臂报",
    "报告"
  ],
  "functionMatches": [],
  "contentMatchedCount": 18
}

## dev strong-channel sweep (non-gold strong candidates by N)

N=1: []
N=2: []
N=3: []
N=4: []
N=5: []
N=6: []

## dev per-query strong candidates

- dev-neg-1 [support] verdict=SUPPORT accepted=dev#1: strong=[{"id":"dev#1","rank":1,"cm":5,"ct":5,"rare":["现在","住在"]}]
- dev-neg-2 [insufficient] verdict=INSUFFICIENT accepted=null: strong=[]
- dev-neg-3 [insufficient] verdict=INSUFFICIENT accepted=null: strong=[]
- dev-unit-1 [support] verdict=SUPPORT accepted=dev#3: strong=[{"id":"dev#3","rank":1,"cm":5,"ct":5,"rare":["展厅","厅入","入口","口宽","宽度"]}]
- dev-unit-2 [support] verdict=SUPPORT accepted=dev#3: strong=[{"id":"dev#3","rank":1,"cm":5,"ct":6,"rare":["展厅","厅入","入口","口宽","宽度"]}]
- dev-alias-1 [support] verdict=INSUFFICIENT accepted=null: strong=[]
- dev-alias-2 [support] verdict=INSUFFICIENT accepted=null: strong=[]
- dev-multi-1 [support] verdict=INSUFFICIENT accepted=null: strong=[{"id":"dev#7","rank":1,"cm":18,"ct":18,"rare":[]},{"id":"dev#8","rank":2,"cm":18,"ct":18,"rare":[]}]
- dev-multi-2 [support] verdict=SUPPORT accepted=dev#7: strong=[{"id":"dev#7","rank":1,"cm":10,"ct":11,"rare":["开会"]},{"id":"dev#8","rank":2,"cm":10,"ct":11,"rare":["维修"]}]
- dev-syn-1 [support] verdict=INSUFFICIENT accepted=null: strong=[]
- dev-syn-2 [support] verdict=INSUFFICIENT accepted=null: strong=[]
- dev-long-1 [support] verdict=INSUFFICIENT accepted=null: strong=[]
- dev-long-2 [support] verdict=INSUFFICIENT accepted=null: strong=[]
- dev-multi-3 [support] verdict=SUPPORT accepted=dev#22: strong=[]
