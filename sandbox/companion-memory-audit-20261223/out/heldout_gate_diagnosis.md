# Held-out gate-level 只读诊断（h gate diagnosis）

输入冻结哈希：`heldout_segments.json`=45917ea0caa348d70a1607c71cfbfed6f20ff04bf38331cd2246460fb2511776，`heldout_queries.json`=faf5b07409a1a0b4be0d93477f5e30ff27a0ef69bdd9fd2ca3cda349abcf1482

手动门重建与真实 A/B/C `search()` 输出一致：39/39（mismatch=0）。

**口径**：A 的 coverageDenom 只计算 present 且 dfRatio≤maxDfRatio 的 token，rareHit 是全局（任意稀有词在语料出现）；B/C 的 coverageDenom 包含全部 cueTokens（missing 用 df=0 IDF、高频 token 也计入），rareHit 只看 top entry。B/C 的 scoreNorm 只统计 present 且 dfRatio≤maxDfRatio 的 token。

## 汇总

| qid | category | expected | A accepted/failed | B accepted/failed | C accepted/failed | A→B 变化 |
|---|---|---|---|---|---|---|
| hn-neg-1 | negation | support | accepted (score=1, cov=1; all-pass) | rejected (score=1, cov=0.2352; pureCjkStrong(coverage>=0.7 & score>=0.8)+coverageGate(coverage>=0.35)) | rejected (score=1, cov=0.2352; pureCjkStrong(coverage>=0.7 & score>=0.8)+coverageGate(coverage>=0.35)) | {"fromAcceptedToRejected":true,"aScore":1,"bScore":1,"aCoverage":1,"bCoverage":0.2352,"aRareHit":true,"bRareHit":true,"reasons":["pureCjkStrong(coverage>=0.7)","coverageGate","A passed all; B fails: pureCjkStrong(coverage>=0.7 & score>=0.8) + coverageGate(coverage>=0.35)"]} |
| hn-neg-2 | negation | insufficient | rejected (score=1, cov=1; rareGate) | rejected (score=1, cov=0.0867; rareGate+pureCjkStrong(coverage>=0.7 & score>=0.8)+coverageGate(coverage>=0.35)) | rejected (score=1, cov=0.0867; rareGate+pureCjkStrong(coverage>=0.7 & score>=0.8)+coverageGate(coverage>=0.35)) | 否 |
| hn-neg-3 | negation | insufficient | accepted (score=1, cov=1; all-pass) | rejected (score=1, cov=0.2774; pureCjkStrong(coverage>=0.7 & score>=0.8)+coverageGate(coverage>=0.35)) | rejected (score=1, cov=0.2774; pureCjkStrong(coverage>=0.7 & score>=0.8)+coverageGate(coverage>=0.35)) | {"fromAcceptedToRejected":true,"aScore":1,"bScore":1,"aCoverage":1,"bCoverage":0.2774,"aRareHit":true,"bRareHit":true,"reasons":["pureCjkStrong(coverage>=0.7)","coverageGate","A passed all; B fails: pureCjkStrong(coverage>=0.7 & score>=0.8) + coverageGate(coverage>=0.35)"]} |
| hn-unit-1 | unit | support | accepted (score=1, cov=0.8; all-pass) | rejected (score=1, cov=0.5107; pureCjkStrong(coverage>=0.7 & score>=0.8)) | rejected (score=1, cov=0.5107; pureCjkStrong(coverage>=0.7 & score>=0.8)) | {"fromAcceptedToRejected":true,"aScore":1,"bScore":1,"aCoverage":0.8,"bCoverage":0.5107,"aRareHit":true,"bRareHit":true,"reasons":["pureCjkStrong(coverage>=0.7)","A passed all; B fails: pureCjkStrong(coverage>=0.7 & score>=0.8)"]} |
| hn-unit-2 | unit | support | rejected (score=1, cov=0.6667; pureCjkStrong(coverage>=0.7 & score>=0.8)) | rejected (score=1, cov=0.5394; pureCjkStrong(coverage>=0.7 & score>=0.8)) | rejected (score=1, cov=0.5394; pureCjkStrong(coverage>=0.7 & score>=0.8)) | 否 |
| hn-alias-1 | entity_alias | support | rejected (score=1, cov=1; rareGate) | rejected (score=1, cov=0.2891; rareGate+pureCjkStrong(coverage>=0.7 & score>=0.8)+coverageGate(coverage>=0.35)) | rejected (score=1, cov=0.2891; rareGate+pureCjkStrong(coverage>=0.7 & score>=0.8)+coverageGate(coverage>=0.35)) | 否 |
| hn-alias-2 | entity_alias | support | rejected (score=1, cov=1; rareGate) | rejected (score=1, cov=0.2993; rareGate+pureCjkStrong(coverage>=0.7 & score>=0.8)+coverageGate(coverage>=0.35)) | rejected (score=1, cov=0.2993; rareGate+pureCjkStrong(coverage>=0.7 & score>=0.8)+coverageGate(coverage>=0.35)) | 否 |
| hn-multi-1 | multi_clause | support | accepted (score=1, cov=0.935; all-pass) | rejected (score=1, cov=0.8562; rareGate) | rejected (score=1, cov=0.8562; rareGate) | {"fromAcceptedToRejected":true,"aScore":1,"bScore":1,"aCoverage":0.935,"bCoverage":0.8562,"aRareHit":true,"bRareHit":false,"reasons":["rareGate","A passed all; B fails: rareGate"]} |
| hn-multi-2 | multi_clause | support | accepted (score=1, cov=0.9006; all-pass) | rejected (score=1, cov=0.5287; pureCjkStrong(coverage>=0.7 & score>=0.8)) | rejected (score=1, cov=0.5287; pureCjkStrong(coverage>=0.7 & score>=0.8)) | {"fromAcceptedToRejected":true,"aScore":1,"bScore":1,"aCoverage":0.9006,"bCoverage":0.5287,"aRareHit":true,"bRareHit":true,"reasons":["pureCjkStrong(coverage>=0.7)","A passed all; B fails: pureCjkStrong(coverage>=0.7 & score>=0.8)"]} |
| hn-syn-1 | chinese_synonym | support | rejected (score=1, cov=1; rareGate) | rejected (score=1, cov=0.1595; rareGate+pureCjkStrong(coverage>=0.7 & score>=0.8)+coverageGate(coverage>=0.35)) | rejected (score=1, cov=0.1595; rareGate+pureCjkStrong(coverage>=0.7 & score>=0.8)+coverageGate(coverage>=0.35)) | 否 |
| hn-syn-2 | chinese_synonym | support | rejected (score=1, cov=1; rareGate) | rejected (score=1, cov=0.1246; rareGate+pureCjkStrong(coverage>=0.7 & score>=0.8)+coverageGate(coverage>=0.35)) | rejected (score=1, cov=0.1246; rareGate+pureCjkStrong(coverage>=0.7 & score>=0.8)+coverageGate(coverage>=0.35)) | 否 |
| hn-long-1 | long_tail | support | rejected (score=0.1981, cov=1; scoreGate(score>=0.32)) | rejected (score=0.1981, cov=0.2609; scoreGate(score>=0.32)+coverageGate(coverage>=0.35)) | rejected (score=0.1981, cov=0.2609; scoreGate(score>=0.32)+coverageGate(coverage>=0.35)) | 否 |
| hn-long-2 | long_tail | support | rejected (score=0.3565, cov=0.2534; coverageGate(coverage>=0.35)) | rejected (score=0.3565, cov=0.2431; rareGate+coverageGate(coverage>=0.35)) | rejected (score=0.3565, cov=0.2431; rareGate+coverageGate(coverage>=0.35)) | 否 |

## 逐题逐变体 gate 明细

### hn-neg-1 [negation] 我现在还每天喝咖啡吗？ (expected=support)

- **A**: accepted=true verdict=SUPPORT top=heldout#1 bestScore=1 bestCoverage=1 scoreNorm=6.8955 coverageDenom=6.8955 covers=6.8955 topRareHit=true hasLatinCue=false pureCjkStrong=true failedGates=[] matchedTokens=["现在","每天","咖啡"] missingTokens=["我现","在还","还每","天喝","喝咖","啡吗"]
- **B**: accepted=false verdict=INSUFFICIENT top=heldout#1 bestScore=1 bestCoverage=0.2352 scoreNorm=6.8955 coverageDenom=29.3215 covers=6.8955 topRareHit=true hasLatinCue=false pureCjkStrong=false failedGates=[pureCjkStrong(coverage>=0.7 & score>=0.8), coverageGate(coverage>=0.35)] matchedTokens=["现在","每天","咖啡"] missingTokens=["我现","在还","还每","天喝","喝咖","啡吗"]
  - denominator-only tokens (B/C 新增分母项): 我现(df=0,missing,idf=3.7377); 在还(df=0,missing,idf=3.7377); 还每(df=0,missing,idf=3.7377); 天喝(df=0,missing,idf=3.7377); 喝咖(df=0,missing,idf=3.7377); 啡吗(df=0,missing,idf=3.7377)
- **C**: accepted=false verdict=INSUFFICIENT top=heldout#1 bestScore=1 bestCoverage=0.2352 scoreNorm=6.8955 coverageDenom=29.3215 covers=6.8955 topRareHit=true hasLatinCue=false pureCjkStrong=false failedGates=[pureCjkStrong(coverage>=0.7 & score>=0.8), coverageGate(coverage>=0.35)] matchedTokens=["现在","每天","咖啡"] missingTokens=["我现","在还","还每","天喝","喝咖","啡吗"]
  - denominator-only tokens (B/C 新增分母项): 我现(df=0,missing,idf=3.7377); 在还(df=0,missing,idf=3.7377); 还每(df=0,missing,idf=3.7377); 天喝(df=0,missing,idf=3.7377); 喝咖(df=0,missing,idf=3.7377); 啡吗(df=0,missing,idf=3.7377)

### hn-neg-2 [negation] 我喝咖啡会加糖吗？ (expected=insufficient)

- **A**: accepted=false verdict=INSUFFICIENT top=heldout#1 bestScore=1 bestCoverage=1 scoreNorm=2.1282 coverageDenom=2.1282 covers=2.1282 topRareHit=false hasLatinCue=false pureCjkStrong=true failedGates=[rareGate] matchedTokens=["咖啡"] missingTokens=["我喝","喝咖","啡会","会加","加糖","糖吗"]
- **B**: accepted=false verdict=INSUFFICIENT top=heldout#1 bestScore=1 bestCoverage=0.0867 scoreNorm=2.1282 coverageDenom=24.5542 covers=2.1282 topRareHit=false hasLatinCue=false pureCjkStrong=false failedGates=[rareGate, pureCjkStrong(coverage>=0.7 & score>=0.8), coverageGate(coverage>=0.35)] matchedTokens=["咖啡"] missingTokens=["我喝","喝咖","啡会","会加","加糖","糖吗"]
  - denominator-only tokens (B/C 新增分母项): 我喝(df=0,missing,idf=3.7377); 喝咖(df=0,missing,idf=3.7377); 啡会(df=0,missing,idf=3.7377); 会加(df=0,missing,idf=3.7377); 加糖(df=0,missing,idf=3.7377); 糖吗(df=0,missing,idf=3.7377)
- **C**: accepted=false verdict=INSUFFICIENT top=heldout#1 bestScore=1 bestCoverage=0.0867 scoreNorm=2.1282 coverageDenom=24.5542 covers=2.1282 topRareHit=false hasLatinCue=false pureCjkStrong=false failedGates=[rareGate, pureCjkStrong(coverage>=0.7 & score>=0.8), coverageGate(coverage>=0.35)] matchedTokens=["咖啡"] missingTokens=["我喝","喝咖","啡会","会加","加糖","糖吗"]
  - denominator-only tokens (B/C 新增分母项): 我喝(df=0,missing,idf=3.7377); 喝咖(df=0,missing,idf=3.7377); 啡会(df=0,missing,idf=3.7377); 会加(df=0,missing,idf=3.7377); 加糖(df=0,missing,idf=3.7377); 糖吗(df=0,missing,idf=3.7377)

### hn-neg-3 [negation] 我的咖啡机收进哪个柜子了？ (expected=insufficient)

- **A**: accepted=true verdict=SUPPORT top=heldout#1 bestScore=1 bestCoverage=1 scoreNorm=10.0454 coverageDenom=10.0454 covers=10.0454 topRareHit=true hasLatinCue=false pureCjkStrong=true failedGates=[] matchedTokens=["咖啡","啡机","收进","柜子"] missingTokens=["我的","的咖","机收","进哪","哪个","个柜","子了"]
- **B**: accepted=false verdict=INSUFFICIENT top=heldout#1 bestScore=1 bestCoverage=0.2774 scoreNorm=10.0454 coverageDenom=36.2091 covers=10.0454 topRareHit=true hasLatinCue=false pureCjkStrong=false failedGates=[pureCjkStrong(coverage>=0.7 & score>=0.8), coverageGate(coverage>=0.35)] matchedTokens=["咖啡","啡机","收进","柜子"] missingTokens=["我的","的咖","机收","进哪","哪个","个柜","子了"]
  - denominator-only tokens (B/C 新增分母项): 我的(df=0,missing,idf=3.7377); 的咖(df=0,missing,idf=3.7377); 机收(df=0,missing,idf=3.7377); 进哪(df=0,missing,idf=3.7377); 哪个(df=0,missing,idf=3.7377); 个柜(df=0,missing,idf=3.7377); 子了(df=0,missing,idf=3.7377)
- **C**: accepted=false verdict=INSUFFICIENT top=heldout#1 bestScore=1 bestCoverage=0.2774 scoreNorm=10.0454 coverageDenom=36.2091 covers=10.0454 topRareHit=true hasLatinCue=false pureCjkStrong=false failedGates=[pureCjkStrong(coverage>=0.7 & score>=0.8), coverageGate(coverage>=0.35)] matchedTokens=["咖啡","啡机","收进","柜子"] missingTokens=["我的","的咖","机收","进哪","哪个","个柜","子了"]
  - denominator-only tokens (B/C 新增分母项): 我的(df=0,missing,idf=3.7377); 的咖(df=0,missing,idf=3.7377); 机收(df=0,missing,idf=3.7377); 进哪(df=0,missing,idf=3.7377); 哪个(df=0,missing,idf=3.7377); 个柜(df=0,missing,idf=3.7377); 子了(df=0,missing,idf=3.7377)

### hn-unit-1 [unit] 工作台宽度是多少？ (expected=support)

- **A**: accepted=true verdict=SUPPORT top=heldout#3 bestScore=1 bestCoverage=0.8 scoreNorm=13.1953 coverageDenom=13.1953 covers=10.5562 topRareHit=true hasLatinCue=false pureCjkStrong=true failedGates=[] matchedTokens=["工作","作台","台宽","宽度"] missingTokens=["度是","是多","多少"]
- **B**: accepted=false verdict=INSUFFICIENT top=heldout#3 bestScore=1 bestCoverage=0.5107 scoreNorm=13.1953 coverageDenom=20.6706 covers=10.5562 topRareHit=true hasLatinCue=false pureCjkStrong=false failedGates=[pureCjkStrong(coverage>=0.7 & score>=0.8)] matchedTokens=["工作","作台","台宽","宽度"] missingTokens=["度是","是多","多少"]
  - denominator-only tokens (B/C 新增分母项): 是多(df=0,missing,idf=3.7377); 多少(df=0,missing,idf=3.7377)
- **C**: accepted=false verdict=INSUFFICIENT top=heldout#3 bestScore=1 bestCoverage=0.5107 scoreNorm=13.1953 coverageDenom=20.6706 covers=10.5562 topRareHit=true hasLatinCue=false pureCjkStrong=false failedGates=[pureCjkStrong(coverage>=0.7 & score>=0.8)] matchedTokens=["工作","作台","台宽","宽度"] missingTokens=["度是","是多","多少"]
  - denominator-only tokens (B/C 新增分母项): 是多(df=0,missing,idf=3.7377); 多少(df=0,missing,idf=3.7377)

### hn-unit-2 [unit] 工作台宽度是 1.4 厘米吗？ (expected=support)

- **A**: accepted=false verdict=INSUFFICIENT top=heldout#3 bestScore=1 bestCoverage=0.6667 scoreNorm=15.8343 coverageDenom=15.8343 covers=10.5562 topRareHit=true hasLatinCue=false pureCjkStrong=false failedGates=[pureCjkStrong(coverage>=0.7 & score>=0.8)] matchedTokens=["工作","作台","台宽","宽度"] missingTokens=["度是","厘米","米吗"]
- **B**: accepted=false verdict=INSUFFICIENT top=heldout#3 bestScore=1 bestCoverage=0.5394 scoreNorm=15.8343 coverageDenom=19.572 covers=10.5562 topRareHit=true hasLatinCue=false pureCjkStrong=false failedGates=[pureCjkStrong(coverage>=0.7 & score>=0.8)] matchedTokens=["工作","作台","台宽","宽度"] missingTokens=["度是","厘米","米吗"]
  - denominator-only tokens (B/C 新增分母项): 米吗(df=0,missing,idf=3.7377)
- **C**: accepted=false verdict=INSUFFICIENT top=heldout#3 bestScore=1 bestCoverage=0.5394 scoreNorm=15.8343 coverageDenom=19.572 covers=10.5562 topRareHit=true hasLatinCue=false pureCjkStrong=false failedGates=[pureCjkStrong(coverage>=0.7 & score>=0.8)] matchedTokens=["工作","作台","台宽","宽度"] missingTokens=["度是","厘米","米吗"]
  - denominator-only tokens (B/C 新增分母项): 米吗(df=0,missing,idf=3.7377)

### hn-alias-1 [entity_alias] 阿舟周五放回工具箱的是什么？ (expected=support)

- **A**: accepted=false verdict=INSUFFICIENT top=heldout#5 bestScore=1 bestCoverage=1 scoreNorm=10.6412 coverageDenom=10.6412 covers=10.6412 topRareHit=false hasLatinCue=false pureCjkStrong=true failedGates=[rareGate] matchedTokens=["周五","放回","回工","工具","具箱"] missingTokens=["阿舟","舟周","五放","箱的","的是","是什","什么"]
- **B**: accepted=false verdict=INSUFFICIENT top=heldout#5 bestScore=1 bestCoverage=0.2891 scoreNorm=10.6412 coverageDenom=36.8048 covers=10.6412 topRareHit=false hasLatinCue=false pureCjkStrong=false failedGates=[rareGate, pureCjkStrong(coverage>=0.7 & score>=0.8), coverageGate(coverage>=0.35)] matchedTokens=["周五","放回","回工","工具","具箱"] missingTokens=["阿舟","舟周","五放","箱的","的是","是什","什么"]
  - denominator-only tokens (B/C 新增分母项): 阿舟(df=0,missing,idf=3.7377); 舟周(df=0,missing,idf=3.7377); 五放(df=0,missing,idf=3.7377); 箱的(df=0,missing,idf=3.7377); 的是(df=0,missing,idf=3.7377); 是什(df=0,missing,idf=3.7377); 什么(df=0,missing,idf=3.7377)
- **C**: accepted=false verdict=INSUFFICIENT top=heldout#5 bestScore=1 bestCoverage=0.2891 scoreNorm=10.6412 coverageDenom=36.8048 covers=10.6412 topRareHit=false hasLatinCue=false pureCjkStrong=false failedGates=[rareGate, pureCjkStrong(coverage>=0.7 & score>=0.8), coverageGate(coverage>=0.35)] matchedTokens=["周五","放回","回工","工具","具箱"] missingTokens=["阿舟","舟周","五放","箱的","的是","是什","什么"]
  - denominator-only tokens (B/C 新增分母项): 阿舟(df=0,missing,idf=3.7377); 舟周(df=0,missing,idf=3.7377); 五放(df=0,missing,idf=3.7377); 箱的(df=0,missing,idf=3.7377); 的是(df=0,missing,idf=3.7377); 是什(df=0,missing,idf=3.7377); 什么(df=0,missing,idf=3.7377)

### hn-alias-2 [entity_alias] 阿舟的生日是哪天？ (expected=support)

- **A**: accepted=false verdict=INSUFFICIENT top=heldout#5 bestScore=1 bestCoverage=1 scoreNorm=6.3847 coverageDenom=6.3847 covers=6.3847 topRareHit=false hasLatinCue=false pureCjkStrong=true failedGates=[rareGate] matchedTokens=["的生","生日","日是"] missingTokens=["阿舟","舟的","是哪","哪天"]
- **B**: accepted=false verdict=INSUFFICIENT top=heldout#5 bestScore=1 bestCoverage=0.2993 scoreNorm=6.3847 coverageDenom=21.3354 covers=6.3847 topRareHit=false hasLatinCue=false pureCjkStrong=false failedGates=[rareGate, pureCjkStrong(coverage>=0.7 & score>=0.8), coverageGate(coverage>=0.35)] matchedTokens=["的生","生日","日是"] missingTokens=["阿舟","舟的","是哪","哪天"]
  - denominator-only tokens (B/C 新增分母项): 阿舟(df=0,missing,idf=3.7377); 舟的(df=0,missing,idf=3.7377); 是哪(df=0,missing,idf=3.7377); 哪天(df=0,missing,idf=3.7377)
- **C**: accepted=false verdict=INSUFFICIENT top=heldout#5 bestScore=1 bestCoverage=0.2993 scoreNorm=6.3847 coverageDenom=21.3354 covers=6.3847 topRareHit=false hasLatinCue=false pureCjkStrong=false failedGates=[rareGate, pureCjkStrong(coverage>=0.7 & score>=0.8), coverageGate(coverage>=0.35)] matchedTokens=["的生","生日","日是"] missingTokens=["阿舟","舟的","是哪","哪天"]
  - denominator-only tokens (B/C 新增分母项): 阿舟(df=0,missing,idf=3.7377); 舟的(df=0,missing,idf=3.7377); 是哪(df=0,missing,idf=3.7377); 哪天(df=0,missing,idf=3.7377)

### hn-multi-1 [multi_clause] 周六下午三点图书馆三楼谁负责记录机械臂报告？ (expected=support)

- **A**: accepted=true verdict=SUPPORT top=heldout#7 bestScore=1 bestCoverage=0.935 scoreNorm=40.6108 coverageDenom=40.6108 covers=37.9717 topRareHit=true hasLatinCue=false pureCjkStrong=true failedGates=[] matchedTokens=["周六","六下","下午","午三","三点","点图","图书","书馆","馆三","三楼","负责","责记","记录","录机","机械","械臂","臂报","报告"] missingTokens=["楼谁","谁负"]
- **B**: accepted=false verdict=INSUFFICIENT top=heldout#7 bestScore=1 bestCoverage=0.8562 scoreNorm=40.6108 coverageDenom=44.3484 covers=37.9717 topRareHit=false hasLatinCue=false pureCjkStrong=true failedGates=[rareGate] matchedTokens=["周六","六下","下午","午三","三点","点图","图书","书馆","馆三","三楼","负责","责记","记录","录机","机械","械臂","臂报","报告"] missingTokens=["楼谁","谁负"]
  - denominator-only tokens (B/C 新增分母项): 楼谁(df=0,missing,idf=3.7377)
- **C**: accepted=false verdict=INSUFFICIENT top=heldout#7 bestScore=1 bestCoverage=0.8562 scoreNorm=40.6108 coverageDenom=44.3484 covers=37.9717 topRareHit=false hasLatinCue=false pureCjkStrong=true failedGates=[rareGate] matchedTokens=["周六","六下","下午","午三","三点","点图","图书","书馆","馆三","三楼","负责","责记","记录","录机","机械","械臂","臂报","报告"] missingTokens=["楼谁","谁负"]
  - denominator-only tokens (B/C 新增分母项): 楼谁(df=0,missing,idf=3.7377)

### hn-multi-2 [multi_clause] 周六下午三点图书馆三楼是装修还是开会？ (expected=support)

- **A**: accepted=true verdict=SUPPORT top=heldout#7 bestScore=1 bestCoverage=0.9006 scoreNorm=26.5604 coverageDenom=26.5604 covers=23.9214 topRareHit=true hasLatinCue=false pureCjkStrong=true failedGates=[] matchedTokens=["周六","六下","下午","午三","三点","点图","图书","书馆","馆三","三楼","开会"] missingTokens=["楼是","是装","装修","修还","还是","是开"]
- **B**: accepted=false verdict=INSUFFICIENT top=heldout#7 bestScore=1 bestCoverage=0.5287 scoreNorm=26.5604 coverageDenom=45.2488 covers=23.9214 topRareHit=true hasLatinCue=false pureCjkStrong=false failedGates=[pureCjkStrong(coverage>=0.7 & score>=0.8)] matchedTokens=["周六","六下","下午","午三","三点","点图","图书","书馆","馆三","三楼","开会"] missingTokens=["楼是","是装","装修","修还","还是","是开"]
  - denominator-only tokens (B/C 新增分母项): 楼是(df=0,missing,idf=3.7377); 是装(df=0,missing,idf=3.7377); 修还(df=0,missing,idf=3.7377); 还是(df=0,missing,idf=3.7377); 是开(df=0,missing,idf=3.7377)
- **C**: accepted=false verdict=INSUFFICIENT top=heldout#7 bestScore=1 bestCoverage=0.5287 scoreNorm=26.5604 coverageDenom=45.2488 covers=23.9214 topRareHit=true hasLatinCue=false pureCjkStrong=false failedGates=[pureCjkStrong(coverage>=0.7 & score>=0.8)] matchedTokens=["周六","六下","下午","午三","三点","点图","图书","书馆","馆三","三楼","开会"] missingTokens=["楼是","是装","装修","修还","还是","是开"]
  - denominator-only tokens (B/C 新增分母项): 楼是(df=0,missing,idf=3.7377); 是装(df=0,missing,idf=3.7377); 修还(df=0,missing,idf=3.7377); 还是(df=0,missing,idf=3.7377); 是开(df=0,missing,idf=3.7377)

### hn-syn-1 [chinese_synonym] 我上个月薪水是多少？ (expected=support)

- **A**: accepted=false verdict=INSUFFICIENT top=heldout#10 bestScore=1 bestCoverage=1 scoreNorm=4.2565 coverageDenom=4.2565 covers=4.2565 topRareHit=false hasLatinCue=false pureCjkStrong=true failedGates=[rareGate] matchedTokens=["上个","个月"] missingTokens=["我上","月薪","薪水","水是","是多","多少"]
- **B**: accepted=false verdict=INSUFFICIENT top=heldout#10 bestScore=1 bestCoverage=0.1595 scoreNorm=4.2565 coverageDenom=26.6825 covers=4.2565 topRareHit=false hasLatinCue=false pureCjkStrong=false failedGates=[rareGate, pureCjkStrong(coverage>=0.7 & score>=0.8), coverageGate(coverage>=0.35)] matchedTokens=["上个","个月"] missingTokens=["我上","月薪","薪水","水是","是多","多少"]
  - denominator-only tokens (B/C 新增分母项): 我上(df=0,missing,idf=3.7377); 月薪(df=0,missing,idf=3.7377); 薪水(df=0,missing,idf=3.7377); 水是(df=0,missing,idf=3.7377); 是多(df=0,missing,idf=3.7377); 多少(df=0,missing,idf=3.7377)
- **C**: accepted=false verdict=INSUFFICIENT top=heldout#10 bestScore=1 bestCoverage=0.1595 scoreNorm=4.2565 coverageDenom=26.6825 covers=4.2565 topRareHit=false hasLatinCue=false pureCjkStrong=false failedGates=[rareGate, pureCjkStrong(coverage>=0.7 & score>=0.8), coverageGate(coverage>=0.35)] matchedTokens=["上个","个月"] missingTokens=["我上","月薪","薪水","水是","是多","多少"]
  - denominator-only tokens (B/C 新增分母项): 我上(df=0,missing,idf=3.7377); 月薪(df=0,missing,idf=3.7377); 薪水(df=0,missing,idf=3.7377); 水是(df=0,missing,idf=3.7377); 是多(df=0,missing,idf=3.7377); 多少(df=0,missing,idf=3.7377)

### hn-syn-2 [chinese_synonym] 我上个月副业收入是多少？ (expected=support)

- **A**: accepted=false verdict=INSUFFICIENT top=heldout#10 bestScore=1 bestCoverage=1 scoreNorm=4.2565 coverageDenom=4.2565 covers=4.2565 topRareHit=false hasLatinCue=false pureCjkStrong=true failedGates=[rareGate] matchedTokens=["上个","个月"] missingTokens=["我上","月副","副业","业收","收入","入是","是多","多少"]
- **B**: accepted=false verdict=INSUFFICIENT top=heldout#10 bestScore=1 bestCoverage=0.1246 scoreNorm=4.2565 coverageDenom=34.1578 covers=4.2565 topRareHit=false hasLatinCue=false pureCjkStrong=false failedGates=[rareGate, pureCjkStrong(coverage>=0.7 & score>=0.8), coverageGate(coverage>=0.35)] matchedTokens=["上个","个月"] missingTokens=["我上","月副","副业","业收","收入","入是","是多","多少"]
  - denominator-only tokens (B/C 新增分母项): 我上(df=0,missing,idf=3.7377); 月副(df=0,missing,idf=3.7377); 副业(df=0,missing,idf=3.7377); 业收(df=0,missing,idf=3.7377); 收入(df=0,missing,idf=3.7377); 入是(df=0,missing,idf=3.7377); 是多(df=0,missing,idf=3.7377); 多少(df=0,missing,idf=3.7377)
- **C**: accepted=false verdict=INSUFFICIENT top=heldout#10 bestScore=1 bestCoverage=0.1246 scoreNorm=4.2565 coverageDenom=34.1578 covers=4.2565 topRareHit=false hasLatinCue=false pureCjkStrong=false failedGates=[rareGate, pureCjkStrong(coverage>=0.7 & score>=0.8), coverageGate(coverage>=0.35)] matchedTokens=["上个","个月"] missingTokens=["我上","月副","副业","业收","收入","入是","是多","多少"]
  - denominator-only tokens (B/C 新增分母项): 我上(df=0,missing,idf=3.7377); 月副(df=0,missing,idf=3.7377); 副业(df=0,missing,idf=3.7377); 业收(df=0,missing,idf=3.7377); 收入(df=0,missing,idf=3.7377); 入是(df=0,missing,idf=3.7377); 是多(df=0,missing,idf=3.7377); 多少(df=0,missing,idf=3.7377)

### hn-long-1 [long_tail] longtail778 是什么？ (expected=support)

- **A**: accepted=false verdict=INSUFFICIENT top=heldout#11 bestScore=0.1981 bestCoverage=1 scoreNorm=2.6391 coverageDenom=2.6391 covers=2.6391 topRareHit=true hasLatinCue=true pureCjkStrong=false failedGates=[scoreGate(score>=0.32)] matchedTokens=["longtail778"] missingTokens=["是什","什么"]
- **B**: accepted=false verdict=INSUFFICIENT top=heldout#11 bestScore=0.1981 bestCoverage=0.2609 scoreNorm=2.6391 coverageDenom=10.1144 covers=2.6391 topRareHit=true hasLatinCue=true pureCjkStrong=false failedGates=[scoreGate(score>=0.32), coverageGate(coverage>=0.35)] matchedTokens=["longtail778"] missingTokens=["是什","什么"]
  - denominator-only tokens (B/C 新增分母项): 是什(df=0,missing,idf=3.7377); 什么(df=0,missing,idf=3.7377)
- **C**: accepted=false verdict=INSUFFICIENT top=heldout#11 bestScore=0.1981 bestCoverage=0.2609 scoreNorm=2.6391 coverageDenom=10.1144 covers=2.6391 topRareHit=true hasLatinCue=true pureCjkStrong=false failedGates=[scoreGate(score>=0.32), coverageGate(coverage>=0.35)] matchedTokens=["longtail778"] missingTokens=["是什","什么"]
  - denominator-only tokens (B/C 新增分母项): 是什(df=0,missing,idf=3.7377); 什么(df=0,missing,idf=3.7377)

### hn-long-2 [long_tail] 长条目主题代号 longhead221 (expected=support)

- **A**: accepted=false verdict=INSUFFICIENT top=heldout#1 bestScore=0.3565 bestCoverage=0.2534 scoreNorm=14.1397 coverageDenom=14.1397 covers=3.5835 topRareHit=true hasLatinCue=true pureCjkStrong=false failedGates=[coverageGate(coverage>=0.35)] matchedTokens=["主题","题代","代号"] missingTokens=["longhead221","长条","条目","目主"]
- **B**: accepted=false verdict=INSUFFICIENT top=heldout#1 bestScore=0.3565 bestCoverage=0.2431 scoreNorm=14.1397 coverageDenom=14.7419 covers=3.5835 topRareHit=false hasLatinCue=true pureCjkStrong=false failedGates=[rareGate, coverageGate(coverage>=0.35)] matchedTokens=["主题","题代","代号"] missingTokens=["longhead221","长条","条目","目主"]
  - denominator-only tokens (B/C 新增分母项): 代号(df=11,present,idf=0.6022)
- **C**: accepted=false verdict=INSUFFICIENT top=heldout#1 bestScore=0.3565 bestCoverage=0.2431 scoreNorm=14.1397 coverageDenom=14.7419 covers=3.5835 topRareHit=false hasLatinCue=true pureCjkStrong=false failedGates=[rareGate, coverageGate(coverage>=0.35)] matchedTokens=["主题","题代","代号"] missingTokens=["longhead221","长条","条目","目主"]
  - denominator-only tokens (B/C 新增分母项): 代号(df=11,present,idf=0.6022)

## 分类 gate 失败组合

### A

- negation: total=3, accepted=2, rejected=1, failed={"rareGate":1}
- unit: total=2, accepted=1, rejected=1, failed={"pureCjkStrong(coverage>=0.7 & score>=0.8)":1}
- entity_alias: total=2, accepted=0, rejected=2, failed={"rareGate":2}
- multi_clause: total=2, accepted=2, rejected=0, failed={}
- chinese_synonym: total=2, accepted=0, rejected=2, failed={"rareGate":2}
- long_tail: total=2, accepted=0, rejected=2, failed={"scoreGate(score>=0.32)":1,"coverageGate(coverage>=0.35)":1}

### B

- negation: total=3, accepted=0, rejected=3, failed={"pureCjkStrong(coverage>=0.7 & score>=0.8) & coverageGate(coverage>=0.35)":2,"rareGate & pureCjkStrong(coverage>=0.7 & score>=0.8) & coverageGate(coverage>=0.35)":1}
- unit: total=2, accepted=0, rejected=2, failed={"pureCjkStrong(coverage>=0.7 & score>=0.8)":2}
- entity_alias: total=2, accepted=0, rejected=2, failed={"rareGate & pureCjkStrong(coverage>=0.7 & score>=0.8) & coverageGate(coverage>=0.35)":2}
- multi_clause: total=2, accepted=0, rejected=2, failed={"rareGate":1,"pureCjkStrong(coverage>=0.7 & score>=0.8)":1}
- chinese_synonym: total=2, accepted=0, rejected=2, failed={"rareGate & pureCjkStrong(coverage>=0.7 & score>=0.8) & coverageGate(coverage>=0.35)":2}
- long_tail: total=2, accepted=0, rejected=2, failed={"scoreGate(score>=0.32) & coverageGate(coverage>=0.35)":1,"rareGate & coverageGate(coverage>=0.35)":1}

### C

- negation: total=3, accepted=0, rejected=3, failed={"pureCjkStrong(coverage>=0.7 & score>=0.8) & coverageGate(coverage>=0.35)":2,"rareGate & pureCjkStrong(coverage>=0.7 & score>=0.8) & coverageGate(coverage>=0.35)":1}
- unit: total=2, accepted=0, rejected=2, failed={"pureCjkStrong(coverage>=0.7 & score>=0.8)":2}
- entity_alias: total=2, accepted=0, rejected=2, failed={"rareGate & pureCjkStrong(coverage>=0.7 & score>=0.8) & coverageGate(coverage>=0.35)":2}
- multi_clause: total=2, accepted=0, rejected=2, failed={"rareGate":1,"pureCjkStrong(coverage>=0.7 & score>=0.8)":1}
- chinese_synonym: total=2, accepted=0, rejected=2, failed={"rareGate & pureCjkStrong(coverage>=0.7 & score>=0.8) & coverageGate(coverage>=0.35)":2}
- long_tail: total=2, accepted=0, rejected=2, failed={"scoreGate(score>=0.32) & coverageGate(coverage>=0.35)":1,"rareGate & coverageGate(coverage>=0.35)":1}

