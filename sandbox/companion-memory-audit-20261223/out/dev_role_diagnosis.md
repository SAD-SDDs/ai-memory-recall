# Dev query-role + candidate-gate diagnosis

合成/匿名 dev 集，未使用 held-out 调参；诊断字段仅供审计。

## dev-neg-1 [negation] 我现在还住在东区宿舍吗？
- expected=support accepted=true verdict=SUPPORT top=dev#1 accepted_candidate=dev#1 rank=1
- bestScore=1 bestCoverage=1 bestRawCoverage=0.3876 denomRaw=31.2609 denomCanonical=12.1177 rareHit=true

| token | role | df | dfRatio | idf | inDenom | top | accepted | gold |
|---|---|---:|---:|---:|---|---|---|---|
| 我现 | function | 0 | 0 | 3.8286 | false | false | false | false |
| 现在 | content | 1 | 0.0455 | 2.73 | true | true | true | true |
| 在还 | function | 0 | 0 | 3.8286 | false | false | false | false |
| 还住 | function | 0 | 0 | 3.8286 | false | false | false | false |
| 住在 | content | 1 | 0.0455 | 2.73 | true | true | true | true |
| 在东 | function | 0 | 0 | 3.8286 | false | false | false | false |
| 东区 | content | 2 | 0.0909 | 2.2192 | true | true | true | true |
| 区宿 | content | 2 | 0.0909 | 2.2192 | true | true | true | true |
| 宿舍 | content | 2 | 0.0909 | 2.2192 | true | true | true | true |
| 舍吗 | function | 0 | 0 | 3.8286 | false | false | false | false |

Candidates: dev#1(score=1,cov=1,raw=0.3876,rare=true,pass=true); dev#2(score=0.7317,cov=0.5494,raw=0.213,rare=false,pass=false)

## dev-neg-2 [negation] 我搬走后还养着猫吗？
- expected=insufficient accepted=false verdict=INSUFFICIENT top=null accepted_candidate=null rank=null
- bestScore=0 bestCoverage=0 bestRawCoverage=0 denomRaw=30.6291 denomCanonical=15.3146 rareHit=false

| token | role | df | dfRatio | idf | inDenom | top | accepted | gold |
|---|---|---:|---:|---:|---|---|---|---|
| 我搬 | function | 0 | 0 | 3.8286 | false | false | false | false |
| 搬走 | content | 0 | 0 | 3.8286 | true | false | false | false |
| 走后 | content | 0 | 0 | 3.8286 | true | false | false | false |
| 后还 | function | 0 | 0 | 3.8286 | false | false | false | false |
| 还养 | function | 0 | 0 | 3.8286 | false | false | false | false |
| 养着 | content | 0 | 0 | 3.8286 | true | false | false | false |
| 着猫 | content | 0 | 0 | 3.8286 | true | false | false | false |
| 猫吗 | function | 0 | 0 | 3.8286 | false | false | false | false |

Candidates: 

## dev-neg-3 [negation] 我把旧木箱送给谁了？
- expected=insufficient accepted=false verdict=INSUFFICIENT top=dev#2 accepted_candidate=null rank=null
- bestScore=1 bestCoverage=0.4162 bestRawCoverage=0.192 denomRaw=28.4319 denomCanonical=13.1173 rareHit=true

| token | role | df | dfRatio | idf | inDenom | top | accepted | gold |
|---|---|---:|---:|---:|---|---|---|---|
| 我把 | function | 0 | 0 | 3.8286 | false | false | false | false |
| 把旧 | function | 0 | 0 | 3.8286 | false | false | false | false |
| 旧木 | content | 1 | 0.0455 | 2.73 | true | true | false | false |
| 木箱 | content | 1 | 0.0455 | 2.73 | true | true | false | false |
| 箱送 | content | 0 | 0 | 3.8286 | true | false | false | false |
| 送给 | content | 0 | 0 | 3.8286 | true | false | false | false |
| 给谁 | query-fragment | 0 | 0 | 3.8286 | false | false | false | false |
| 谁了 | query-fragment | 0 | 0 | 3.8286 | false | false | false | false |

Candidates: dev#2(score=1,cov=0.4162,raw=0.192,rare=true,pass=false)

## dev-unit-1 [unit] 展厅入口宽度是多少？
- expected=support accepted=true verdict=SUPPORT top=dev#3 accepted_candidate=dev#3 rank=1
- bestScore=1 bestCoverage=1 bestRawCoverage=0.6745 denomRaw=23.5266 denomCanonical=13.6501 rareHit=true

| token | role | df | dfRatio | idf | inDenom | top | accepted | gold |
|---|---|---:|---:|---:|---|---|---|---|
| 展厅 | content | 1 | 0.0455 | 2.73 | true | true | true | true |
| 厅入 | content | 1 | 0.0455 | 2.73 | true | true | true | true |
| 入口 | content | 1 | 0.0455 | 2.73 | true | true | true | true |
| 口宽 | content | 1 | 0.0455 | 2.73 | true | true | true | true |
| 宽度 | content | 1 | 0.0455 | 2.73 | true | true | true | true |
| 度是 | function | 2 | 0.0909 | 2.2192 | false | true | true | true |
| 是多 | function | 0 | 0 | 3.8286 | false | false | false | false |
| 多少 | query-fragment | 0 | 0 | 3.8286 | false | false | false | false |

Candidates: dev#3(score=1,cov=1,raw=0.6745,rare=true,pass=true); dev#4(score=0.2347,cov=0,raw=0.0943,rare=false,pass=false)

## dev-unit-2 [unit] 展厅入口宽度是 2.8 厘米吗？
- expected=support accepted=true verdict=SUPPORT top=dev#3 accepted_candidate=dev#3 rank=1
- bestScore=1 bestCoverage=0.8333 bestRawCoverage=0.7076 denomRaw=22.428 denomCanonical=16.3802 rareHit=true

| token | role | df | dfRatio | idf | inDenom | top | accepted | gold |
|---|---|---:|---:|---:|---|---|---|---|
| 展厅 | content | 1 | 0.0455 | 2.73 | true | true | true | true |
| 厅入 | content | 1 | 0.0455 | 2.73 | true | true | true | true |
| 入口 | content | 1 | 0.0455 | 2.73 | true | true | true | true |
| 口宽 | content | 1 | 0.0455 | 2.73 | true | true | true | true |
| 宽度 | content | 1 | 0.0455 | 2.73 | true | true | true | true |
| 度是 | function | 2 | 0.0909 | 2.2192 | false | true | true | true |
| 厘米 | content | 1 | 0.0455 | 2.73 | true | false | false | false |
| 米吗 | function | 0 | 0 | 3.8286 | false | false | false | false |

Candidates: dev#3(score=1,cov=0.8333,raw=0.7076,rare=true,pass=true); dev#4(score=0.4465,cov=0.1667,raw=0.2207,rare=true,pass=false)

## dev-alias-1 [entity_alias] 老陈的生日是哪天？
- expected=support accepted=false verdict=INSUFFICIENT top=dev#5 accepted_candidate=null rank=null
- bestScore=1 bestCoverage=0.5369 bestRawCoverage=0.303 denomRaw=21.9722 denomCanonical=8.267 rareHit=false

| token | role | df | dfRatio | idf | inDenom | top | accepted | gold |
|---|---|---:|---:|---:|---|---|---|---|
| 老陈 | content | 0 | 0 | 3.8286 | true | false | false | false |
| 陈的 | function | 0 | 0 | 3.8286 | false | false | false | false |
| 的生 | content | 2 | 0.0909 | 2.2192 | true | true | false | true |
| 生日 | content | 2 | 0.0909 | 2.2192 | true | true | false | true |
| 日是 | function | 2 | 0.0909 | 2.2192 | false | true | false | true |
| 是哪 | query-fragment | 0 | 0 | 3.8286 | false | false | false | false |
| 哪天 | query-fragment | 0 | 0 | 3.8286 | false | false | false | false |

Candidates: dev#5(score=1,cov=0.5369,raw=0.303,rare=false,pass=false); dev#6(score=1,cov=0.5369,raw=0.303,rare=false,pass=false)

## dev-alias-2 [entity_alias] 老陈周三把什么还回了仓库？
- expected=support accepted=false verdict=INSUFFICIENT top=dev#5 accepted_candidate=null rank=null
- bestScore=1 bestCoverage=0.6025 bestRawCoverage=0.4282 denomRaw=33.4801 denomCanonical=19.2641 rareHit=true

| token | role | df | dfRatio | idf | inDenom | top | accepted | gold |
|---|---|---:|---:|---:|---|---|---|---|
| 老陈 | content | 0 | 0 | 3.8286 | true | false | false | false |
| 陈周 | content | 0 | 0 | 3.8286 | true | false | false | false |
| 周三 | content | 2 | 0.0909 | 2.2192 | true | true | false | true |
| 三把 | content | 2 | 0.0909 | 2.2192 | true | true | false | true |
| 把什 | query-fragment | 0 | 0 | 3.8286 | false | false | false | false |
| 什么 | query-fragment | 0 | 0 | 3.8286 | false | false | false | false |
| 么还 | function | 0 | 0 | 3.8286 | false | false | false | false |
| 还回 | content | 1 | 0.0455 | 2.73 | true | true | false | true |
| 回了 | function | 1 | 0.0455 | 2.73 | false | true | false | true |
| 了仓 | content | 2 | 0.0909 | 2.2192 | true | true | false | true |
| 仓库 | content | 2 | 0.0909 | 2.2192 | true | true | false | true |

Candidates: dev#5(score=1,cov=0.6025,raw=0.4282,rare=true,pass=false); dev#6(score=0.7671,cov=0.4608,raw=0.2651,rare=false,pass=false)

## dev-multi-1 [multi_clause] 周二上午十点食堂二楼谁负责整理安全检查记录？
- expected=support accepted=false verdict=INSUFFICIENT top=dev#7 accepted_candidate=null rank=null
- bestScore=1 bestCoverage=1 bestRawCoverage=0.836 denomRaw=46.6787 denomCanonical=39.0214 rareHit=false

| token | role | df | dfRatio | idf | inDenom | top | accepted | gold |
|---|---|---:|---:|---:|---|---|---|---|
| 周二 | content | 2 | 0.0909 | 2.2192 | true | true | false | true |
| 二上 | content | 2 | 0.0909 | 2.2192 | true | true | false | true |
| 上午 | content | 2 | 0.0909 | 2.2192 | true | true | false | true |
| 午十 | content | 2 | 0.0909 | 2.2192 | true | true | false | true |
| 十点 | content | 2 | 0.0909 | 2.2192 | true | true | false | true |
| 点食 | content | 2 | 0.0909 | 2.2192 | true | true | false | true |
| 食堂 | content | 2 | 0.0909 | 2.2192 | true | true | false | true |
| 堂二 | content | 2 | 0.0909 | 2.2192 | true | true | false | true |
| 二楼 | content | 2 | 0.0909 | 2.2192 | true | true | false | true |
| 楼谁 | query-fragment | 0 | 0 | 3.8286 | false | false | false | false |
| 谁负 | query-fragment | 0 | 0 | 3.8286 | false | false | false | false |
| 负责 | content | 2 | 0.0909 | 2.2192 | true | true | false | true |
| 责整 | content | 2 | 0.0909 | 2.2192 | true | true | false | true |
| 整理 | content | 4 | 0.1818 | 1.6314 | true | true | false | true |
| 理安 | content | 2 | 0.0909 | 2.2192 | true | true | false | true |
| 安全 | content | 2 | 0.0909 | 2.2192 | true | true | false | true |
| 全检 | content | 2 | 0.0909 | 2.2192 | true | true | false | true |
| 检查 | content | 2 | 0.0909 | 2.2192 | true | true | false | true |
| 查记 | content | 2 | 0.0909 | 2.2192 | true | true | false | true |
| 记录 | content | 3 | 0.1364 | 1.8827 | true | true | false | true |

Candidates: dev#7(score=1,cov=1,raw=0.836,rare=false,pass=false); dev#8(score=1,cov=1,raw=0.836,rare=false,pass=false); dev#16(score=0.0665,cov=0.0418,raw=0.0349,rare=false,pass=false); dev#11(score=0.0624,cov=0.0901,raw=0.0753,rare=false,pass=false)

## dev-multi-2 [multi_clause] 周二上午十点食堂二楼是维修还是开会？
- expected=support accepted=true verdict=SUPPORT top=dev#7 accepted_candidate=dev#7 rank=1
- bestScore=1 bestCoverage=0.8927 bestRawCoverage=0.5093 denomRaw=44.5761 denomCanonical=25.4329 rareHit=true

| token | role | df | dfRatio | idf | inDenom | top | accepted | gold |
|---|---|---:|---:|---:|---|---|---|---|
| 周二 | content | 2 | 0.0909 | 2.2192 | true | true | true | true |
| 二上 | content | 2 | 0.0909 | 2.2192 | true | true | true | true |
| 上午 | content | 2 | 0.0909 | 2.2192 | true | true | true | true |
| 午十 | content | 2 | 0.0909 | 2.2192 | true | true | true | true |
| 十点 | content | 2 | 0.0909 | 2.2192 | true | true | true | true |
| 点食 | content | 2 | 0.0909 | 2.2192 | true | true | true | true |
| 食堂 | content | 2 | 0.0909 | 2.2192 | true | true | true | true |
| 堂二 | content | 2 | 0.0909 | 2.2192 | true | true | true | true |
| 二楼 | content | 2 | 0.0909 | 2.2192 | true | true | true | true |
| 楼是 | function | 0 | 0 | 3.8286 | false | false | false | false |
| 是维 | function | 0 | 0 | 3.8286 | false | false | false | false |
| 维修 | content | 1 | 0.0455 | 2.73 | true | false | false | true |
| 修还 | function | 0 | 0 | 3.8286 | false | false | false | false |
| 还是 | function | 0 | 0 | 3.8286 | false | false | false | false |
| 是开 | function | 0 | 0 | 3.8286 | false | false | false | false |
| 开会 | content | 1 | 0.0455 | 2.73 | true | true | true | true |

Candidates: dev#7(score=1,cov=0.8927,raw=0.5093,rare=true,pass=true); dev#8(score=0.9679,cov=0.8927,raw=0.5093,rare=true,pass=true)

## dev-syn-1 [chinese_synonym] 我这个月项目奖励是多少？
- expected=support accepted=false verdict=INSUFFICIENT top=dev#9 accepted_candidate=null rank=null
- bestScore=1 bestCoverage=0.6814 bestRawCoverage=0.3975 denomRaw=31.7717 denomCanonical=12.0187 rareHit=true

| token | role | df | dfRatio | idf | inDenom | top | accepted | gold |
|---|---|---:|---:|---:|---|---|---|---|
| 我这 | function | 0 | 0 | 3.8286 | false | false | false | false |
| 这个 | function | 2 | 0.0909 | 2.2192 | false | true | false | true |
| 个月 | function | 2 | 0.0909 | 2.2192 | false | true | false | true |
| 月项 | content | 1 | 0.0455 | 2.73 | true | true | false | true |
| 项目 | content | 1 | 0.0455 | 2.73 | true | true | false | true |
| 目奖 | content | 1 | 0.0455 | 2.73 | true | true | false | true |
| 奖励 | content | 0 | 0 | 3.8286 | true | false | false | false |
| 励是 | function | 0 | 0 | 3.8286 | false | false | false | false |
| 是多 | function | 0 | 0 | 3.8286 | false | false | false | false |
| 多少 | query-fragment | 0 | 0 | 3.8286 | false | false | false | false |

Candidates: dev#9(score=1,cov=0.6814,raw=0.3975,rare=true,pass=false); dev#10(score=0.552,cov=0,raw=0.1397,rare=false,pass=false)

## dev-syn-2 [chinese_synonym] 我这个月写稿子的收入是多少？
- expected=support accepted=false verdict=INSUFFICIENT top=dev#10 accepted_candidate=null rank=null
- bestScore=1 bestCoverage=0.3222 bestRawCoverage=0.2442 denomRaw=40.5276 denomCanonical=16.946 rareHit=true

| token | role | df | dfRatio | idf | inDenom | top | accepted | gold |
|---|---|---:|---:|---:|---|---|---|---|
| 我这 | function | 0 | 0 | 3.8286 | false | false | false | false |
| 这个 | function | 2 | 0.0909 | 2.2192 | false | true | false | true |
| 个月 | function | 2 | 0.0909 | 2.2192 | false | true | false | true |
| 月写 | content | 1 | 0.0455 | 2.73 | true | true | false | true |
| 写稿 | content | 1 | 0.0455 | 2.73 | true | true | false | true |
| 稿子 | content | 0 | 0 | 3.8286 | true | false | false | false |
| 子的 | function | 0 | 0 | 3.8286 | false | false | false | false |
| 的收 | content | 0 | 0 | 3.8286 | true | false | false | false |
| 收入 | content | 0 | 0 | 3.8286 | true | false | false | false |
| 入是 | function | 0 | 0 | 3.8286 | false | false | false | false |
| 是多 | function | 0 | 0 | 3.8286 | false | false | false | false |
| 多少 | query-fragment | 0 | 0 | 3.8286 | false | false | false | false |

Candidates: dev#10(score=1,cov=0.3222,raw=0.2442,rare=true,pass=false); dev#9(score=0.6782,cov=0,raw=0.1095,rare=false,pass=false)

## dev-long-1 [long_tail] devkey992 是什么？
- expected=support accepted=false verdict=INSUFFICIENT top=dev#11 accepted_candidate=null rank=null
- bestScore=0.1851 bestCoverage=1 bestRawCoverage=0.2628 denomRaw=10.3873 denomCanonical=2.73 rareHit=true

| token | role | df | dfRatio | idf | inDenom | top | accepted | gold |
|---|---|---:|---:|---:|---|---|---|---|
| devkey992 | content | 1 | 0.0455 | 2.73 | true | true | false | true |
| 是什 | query-fragment | 0 | 0 | 3.8286 | false | false | false | false |
| 什么 | query-fragment | 0 | 0 | 3.8286 | false | false | false | false |

Candidates: dev#11(score=0.1851,cov=1,raw=0.2628,rare=true,pass=false)

## dev-long-2 [long_tail] 长条目主题代号 devlong331
- expected=support accepted=false verdict=INSUFFICIENT top=dev#1 accepted_candidate=null rank=null
- bestScore=0.353 bestCoverage=0.2448 bestRawCoverage=0.2448 denomRaw=15.3787 denomCanonical=15.3787 rareHit=false

| token | role | df | dfRatio | idf | inDenom | top | accepted | gold |
|---|---|---:|---:|---:|---|---|---|---|
| devlong331 | content | 1 | 0.0455 | 2.73 | true | false | false | true |
| 长条 | content | 1 | 0.0455 | 2.73 | true | false | false | true |
| 条目 | content | 1 | 0.0455 | 2.73 | true | false | false | true |
| 目主 | content | 1 | 0.0455 | 2.73 | true | false | false | true |
| 主题 | content | 3 | 0.1364 | 1.8827 | true | true | false | true |
| 题代 | content | 3 | 0.1364 | 1.8827 | true | true | false | true |
| 代号 | content | 11 | 0.5 | 0.6931 | true | true | false | true |

Candidates: dev#1(score=0.353,cov=0.2448,raw=0.2448,rare=false,pass=false); dev#2(score=0.3415,cov=0.2448,raw=0.2448,rare=false,pass=false); dev#11(score=0.1851,cov=0.9549,raw=0.9549,rare=true,pass=false)

## dev-multi-3 [multi_clause] 巡检排班复核归档 devrare77？
- expected=support accepted=true verdict=SUPPORT top=dev#21 accepted_candidate=dev#22 rank=2
- bestScore=1 bestCoverage=0.8505 bestRawCoverage=0.8505 denomRaw=18.2645 denomCanonical=18.2645 rareHit=false

| token | role | df | dfRatio | idf | inDenom | top | accepted | gold |
|---|---|---:|---:|---:|---|---|---|---|
| devrare77 | content | 1 | 0.0455 | 2.73 | true | false | true | true |
| 巡检 | content | 2 | 0.0909 | 2.2192 | true | true | true | true |
| 检排 | content | 2 | 0.0909 | 2.2192 | true | true | true | true |
| 排班 | content | 2 | 0.0909 | 2.2192 | true | true | true | true |
| 班复 | content | 2 | 0.0909 | 2.2192 | true | true | true | true |
| 复核 | content | 2 | 0.0909 | 2.2192 | true | true | true | true |
| 核归 | content | 2 | 0.0909 | 2.2192 | true | true | true | true |
| 归档 | content | 2 | 0.0909 | 2.2192 | true | true | true | true |

Candidates: dev#21(score=1,cov=0.8505,raw=0.8505,rare=false,pass=false); dev#22(score=1,cov=1,raw=1,rare=true,pass=true)

