# 沙盒基线报告：`dsh-companion-memory` 检索链 A/B/C（2026-12-23）

## 结论

合成/匿名 20 段、20 题、固定阈值下：

- A（现行）：support 10/10 正确 SUPPORT；但 insufficient 10 题里有 **6 题 false SUPPORT**（missing-term 4、global-rare 2），正确拒答仅 4/10。
- B（coverage 分母 + top-entry rareHit 修复）：support 10/10，**false SUPPORT 0/10**，正确拒答 10/10；`recall_at_3` 10/10 不变。阈值没有调。
- C（B + provenance 标记）：support 9/10、**UNREAD 1/10**（长条目 >600 token 被截断，raw accepted 但标记 `entry_truncated` 后判 UNREAD），false SUPPORT 0/10、正确拒答 10/10。结果字节开销比 B 高约 14%（1076.35 vs 944.05 avg）。

## 指标表

| 指标 | A | B | C |
|---|---:|---:|---:|
| `recall_at_3` | 10/10 | 10/10 | 10/10 |
| correct SUPPORT /10 | 10/10 | 10/10 | 9/10 |
| false SUPPORT /10 | 6/10 | 0/10 | 0/10 |
| raw false SUPPORT /10 | 6/10 | 0/10 | 0/10 |
| false CONFLICT | 0 (N/A) | 0 (N/A) | 0 (N/A) |
| correct refusal /10 | 4/10 | 10/10 | 10/10 |
| UNREAD | 0 | 0 | 1 |
| false refusal (support) | 0/10 | 0/10 | 0/10 |
| avg result bytes | 1051.85 | 944.05 | 1076.35 |
| avg items | 1.7 | 1.2 | 1.2 |
| avg candidates | 2.4 | 2.4 | 2.4 |
| avg excerpt chars | 267.2 | 231.95 | 231.95 |

索引统计：20 entries / 670 distinct tokens / 742 postings / 平均 67 tokens per entry；C 的 `entry_truncated_count=2`、`dropped_entries=0`（20 条里 2 条超 600 token 截断）。

## 路径与验证

- 回归测试：`node tests\sandbox-tests.mjs` → **14/14 PASS**，覆盖：
  - missing term 按最大 IDF 进 coverage 分母（A 误收，B 拒绝）
  - 高频 token 即使被 BM25 跳过仍计入 coverage 分母（B coverage < A 的 1）
  - rareHit 必须 top 条目含稀有查询词（A 全局 rareHit 误收，B 拒绝）
  - C：>600 token 触发 `entry_truncated` 与计数；`maxEntries` 溢出触发 `dropped_entries=1` + `degraded='max_entries'`
  - B/C：`priorityOf(record, now)` 固定时钟可复现；A 的 `Date.now()` 在固定过去时钟下排序失败
- 原插件回归：`selfcheck.mjs` 对 A/B/C 临时副本分别跑均 **41/41 通过**（见 `out/original_selfcheck_{a,b,c}.txt`）
- ABC 评测：`out/abc_baseline.json`、`out/abc_baseline.md`
- diff：`diffs/a_to_b.archive-index.diff`、`diffs/a_to_b.engine.diff`、`diffs/b_to_c.archive-index.diff`

## 发现（只读审计，未上线）

1. `archive-index.js`：`maxEntryTokens=600` 静默截断；`maxEntries` 超限只有 `degraded='max_entries'`，无 dropped 计数/ID。C 为沙盒修复样例，未移植到生产。
2. `archive-index.js`：coverage 分母只统计语料中存在的 eligible token，missing/高频词被漏掉；`rareHit` 是查询级全局标志，不等于 top 条目命中。
3. `engine.js`：`priorityOf(record)` 读 `Date.now()` 而非传入 `now`，固定时钟快照不可复现。
4. `memory_recall` 是卡片召回 + 归档词法召回双通道；`tools.js` 里卡片先占 3 条/480 token 额度，归档只能吃剩余额度（只读观察，本次沙盒未改）。

## 边界

- 合成数据用拉丁 token 控制 df，不是真实中文记忆分布；只用于机制对照，不可当生产效果证明。
- `archive-index` 无 CONFLICT 判定，`false_conflict` 标 N/A；不涉及向量库、并发写入、真实记录持久化、生产插件安装。
- 生产文件、`cordis.patch.yml`、archive/records 全程未动；接入生产需另开审批和真实数据离线验证。

## 第二轮增量：held-out 对抗集、C 工具路径接入、droppedEntries

### 1. Held-out 对抗集（`out/heldout_abc.md` / `out/heldout_abc.json`）

20 条合成/匿名片段、13 题（11 support + 2 insufficient），覆盖 negation / unit / entity_alias / multi_clause / chinese_synonym / long_tail；未改阈值、未改基线配置。结果：

| 指标 | A | B | C |
|---|---:|---:|---:|
| `recall_at_3_candidates` | 11/11 | 11/11 | 11/11 |
| support 正确 SUPPORT（accepted 含 gold） | 4/11 | 0/11 | 0/11 |
| support 误拒答 | 7/11 | 11/11 | 11/11 |
| insufficient false SUPPORT | 1/2 | 0/2 | 0/2 |
| insufficient 正确拒答 | 1/2 | 2/2 | 2/2 |
| UNREAD（held-out 内触发） | 0 | 0 | 0 |
| avg result bytes | 829.38 | 669.31 | 879.92 |

- B 的 coverage 分母修复确实消掉了 A 的 `hn-neg-3` false SUPPORT；但同时所有 11 条自然中文 support 查询都变成 INSUFFICIENT（B/C）。机制上：coverage 分母加入 missing/高频 token 后，纯中文线索不再过 `pureCjkStrong` 的 coverage≥0.7 门。**这轮只报事实，不调阈值；B 尚未达到可上线状态。**
- 长条目 `hn-long-2`（头部线索）在三变体下 raw accepted 均为 false（score 0.3565 / coverage 0.2431），因此 held-out 本身没有触发 C 的 UNREAD；尾部线索 `hn-long-1` 三变体均拒答。两者都说明 provenance 只暴露出“被截断/可能不完整”，不恢复尾部内容。
- 本批仍是合成/匿名沙盒数据，不可推广为生产效果；archive-index 不判 CONFLICT，`false_conflict` 仍记 N/A。

### 2. C 的 UNREAD 接入 `memory_recall`（`tests/integration-tools.mjs`）

- 新增 `variants/c/lib/tools.js`（生产 `lib/tools.js` 沙盒副本 + memory_recall 集成）：当 archive raw accepted 且 accepted 条目 `entry_truncated` 时，search 结果 `verdict='UNREAD'`（`raw_accepted=true`、`verdict_pre_provenance='SUPPORT'`、`accepted` 保留原始布尔）；`memory_recall` 输出 `status='unread'`、items 为空、channels.archive 记录 raw/emitted 数、entry_truncated_count、dropped_entries 与 hint 提示不要补全截断内容。
- 4/4 PASS：UNREAD 映射（用专门的 `unreadkey552` 长条目夹具触发 raw accepted+truncated）、正常短条目 matched/SUPPORT、尾部 token miss 仍 INSUFFICIENT 不误判 UNREAD、`memory_status` 固定时钟端到端快照可复现。
- 注意：这是沙盒路径，**生产 tools.js 未改**。

### 3. `droppedEntries` 语义（`tests/sandbox-tests.mjs`，20/20 PASS）

- `maxEntries=0`：所有唯一 id 都被拒，每条计一次 dropped，`degraded='max_entries'`。
- `maxEntries=1`：先加入 1 条成功；其余唯一 id 计 dropped；重复 add 同一已丢弃或已加入 id 不重复计数。
- `rebuild()`：先 `clear()` 再统计，重复 rebuild 不会累计历史 dropped 数（固定为重建后超限的唯一 id 数）。
- 搜索结果的 `dropped_entries` 与实例计数一致。

## 第三轮增量：查询词角色分离 + 候选级 rareGate（dev 迭代，held-out 一次性评估）

### 1. 改动（未改阈值/默认配置）

- `variants/{b,c}/lib/archive-index.js` 新增并导出 `classifyCueToken` / `classifyCueTokens`：
  - Latin/数字、否定前缀（不/没/未/无/非/别/莫/否）和例外词 = content；疑问词（什么/怎么/哪些/谁/多少/是否…）和问句模板/语气词碎片 = query-fragment；单字功能字 = function。
  - canonical coverage：`coverageDenom` / `covers` 只计 `role=content`；同时保留 raw coverage（`raw_coverage`、`bestRawCoverage`、`coverage_denom_raw`、`coverage_denom_canonical`）供审计。`scoreNorm` 未变，阈值未变。
  - rareGate 从只取 topRow 改为候选级：对每个候选计算 `row.rare_hit && (hasLatinCue || pureCjkStrong(row)) && row.score >= minScore && row.coverage >= minCoverage`，取排名最高的 `gatePass` 候选作为 accepted/support（记录 `accepted_candidate_id/rank/score/coverage/raw_coverage`）；items 只输出 gatePass 候选；全部不通过才 INSUFFICIENT。C 的 `raw_accepted` / `verdict_pre_provenance` / `verdict=UNREAD` 仍按 accepted 后条目触发。

### 2. dev 集（22 段/14 题；只用于机制迭代）

- 新增 dev-multi-3：dev#21（top，高 tf，不含稀有 `devrare77`，rare_hit=false）+ dev#22（rank2，含 `devrare77`，rare_hit=true）→ B/C accepted=dev#22（rank 2，score 1，canonical coverage 0.8505），证明候选级 rareGate 生效；`巡检排班复核归档` 无 rare hit 时仍拒绝。
- 14 题结果（A / B / C）：
  - support 正确：8/12 / 5/12 / 5/12；support 误拒：4/12 / 7/12 / 7/12；support 误收：0 / 0 / 0。
  - insufficient 误支持：1/2 / 0/2 / 0/2；insufficient 正确拒答：1/2 / 2/2 / 2/2；UNREAD 0。
  - avg result bytes：844.50 / 1033.71 / 1297.93。
- dev 逐题：新 B 把 dev-neg-1（cov .3843→1）、dev-unit-1（.6721→1）、dev-unit-2（.7061→.8333）、dev-multi-2（.5054→.892）拉回 accepted；dev-neg-3 insufficient 仍被语言门挡；alias1/2、syn1/2、long1/2 仍因词面天花板被拒（syn1 cov .6793，差 .7 一点；未改阈值）；dev-multi-1（top rare=false 且题面无 rare token）仍拒。
- 测试：`tests/sandbox-tests.mjs` **25/25 PASS**（新增角色分离/否定保留/dev role coverage/候选级 rareGate rank2/全失败拒答 5 项）；`tests/integration-tools.mjs` **4/4 PASS**。
- 文件哈希：`data/dev_segments.json` cea89ae15effe990a65b725e9646ea1db7a247bc30e0d2bbce16f0a97c17de9e；`data/dev_queries.json` ef31bfc2db4575b2a4aa3b9a22f42828fa0bf51716407c7a76ed701a62e46014；`out/dev_abc.json` 5f183197d0fc19189bd21aa27c4dfb35553cc6b3a2b9a6dc7441bc6f34271a9d；`out/dev_role_diagnosis.json` b283cf2a85da112207888d8717b48ca9baac05569444cd5b629741b0d93969d8。

### 3. 冻结 held-out 一次性事后结果（`out/heldout_abc_after_roles_20261223.{json,md}`）

- 输入仍是冻结的 `heldout_segments.json`（45917ea0…）/ `heldout_queries.json`（faf5b074…），未编辑、未重调、原 `heldout_abc.{json,md}` 基线未覆盖。
- A / B / C：support 正确 4/11 / 3/11 / 3/11；support 误拒 7/11 / 7/11 / 7/11；support **误收 0/11 / 1/11 / 1/11**；insufficient 误支持 1/2 / 0/2 / 0/2；insufficient 正确拒答 1/2 / 2/2 / 2/2；UNREAD 0；avg result bytes 829.38 / 1104.85 / 1321.31。
- 预期兑现一部分：B 纯中文误拒确实从基线 11/11 降到 7/11（candidate/coverage 把部分题救回，3 题 accepted）；但**没有达标**：B/C 出现新增 false SUPPORT `hn-multi-1`，原因是干扰条 heldout#8 含疑问模板 bigram `谁负`（df=1），被候选级 rareGate 当成自身 rare hit 而 accepted（gold heldout#7 无该 bigram、rare_hit=false）。这说明角色分离必须同样作用于 rareHit 的稀有词判定；本次按协议不据此调参/不改机制后再刷 held-out，保留失败结论，记入下轮协议建议（held-out 已暴露，不再当未见）。
- 词面天花板：hn-alias1/2、hn-syn1/2、hn-long1/2 仍拒答；hn-neg-1/2/3、hn-unit-1/2、hn-multi-2 中部分被救回但不足，B/C 未恢复 A 的全部正确接受。
- 全部数据仍是合成/匿名沙盒，不代表生产；`false_conflict` 不适用（archive-index 无 CONFLICT 判定）；生产插件/数据/`cordis.patch.yml` 本轮到目前未改。

## 第四轮增量：D1 rareHit=content-only（仅这一件，dev 诊断）

- 实现：`variants/{b,c}/lib/archive-index.js` 的 `rareMatched` 仅在 `role === 'content' && dfRatio <= rareDfRatio` 时置位；function / query-fragment（含跨词边界碎片）永不点亮 rare。每条结果新增 `rare_tokens`、`top_candidate_id`、`top_candidate_rare_tokens`、`accepted_candidate_rare_tokens` 供审计；阈值、scoreNorm、候选级门、C provenance/UNREAD 都未动。D2（scoreNorm content-only）未试。
- 测试：`tests/sandbox-tests.mjs` **27/27 PASS**（新增两项：疑问模板 token `什么` 是 query-fragment、不得点亮 rare；输出的 rare token 列表只能含 content）；`tests/integration-tools.mjs` **4/4 PASS**。
- dev（22段/14题）结果与上一轮相同：A / B / C support 正确 8/12 / 5/12 / 5/12；support 误拒 4/12 / 7/12 / 7/12；support 误收 0/0/0；insufficient 误支持 1/2 / 0/2 / 0/2；正确拒答 1/2 / 2/2 / 2/2；UNREAD 0。`dev-multi-3` 仍为 top `dev#21`（rare_hit=false、rare_tokens=[]）、rank 2 `dev#22` 被 accept（rare_tokens=`devrare77`）。
- dev 每题 top/accepted 的 rare token 来源与 rank 已写入 `out/dev_d1_diagnosis.json/.md`；例如 dev-neg-1 top/accepted dev#1 rank1 rare=[现在,住在]；dev-neg-3 top dev#2 rare=[旧木,木箱] 不 accept；dev-syn-1 top dev#9 rare=[月项,项目,目奖] 不 accept；dev-long-1 top dev#11 rare=[devkey992] 不 accept。
- 旧 heldout（已不是盲集，封存为回归/诊断）重跑：`out/heldout_d1_regression_20261223.{json,md}`。B/C support 正确 3/11、support 误收 0/11（上一轮 `hn-multi-1` 的 false SUPPORT 已消除：疑问模板 bigram `谁负` 不再点亮 rare；但 gold heldout#7 也没有 content rare token，故仍 INSUFFICIENT）、support 误拒 8/11、insufficient 误支持 0/2、正确拒答 2/2、UNREAD 0。A 基准不变 4/11 正确、false SUPPORT 1/2。
- 结论：D1 修掉了 function-token 假阳性，但未解决自然中文 support 召回/多子句等多类误拒，仍未达上线门槛；按约定不调阈值、不再把旧 heldout 当盲集、不建 fresh heldout-2（待机制定稿/汐复核）；生产未动。

## 第五轮增量：D3 纯中文强证据通道 `strong_cjk`（dev 定下限，旧 heldout 仅回归）

- 背景：D1 后 `hn-multi-1` 的 gold heldout#7 是纯中文全匹配（score=1、canonical coverage=1、content matched=18），只差 `rare_hit=false`；按汐复核意见把 `pureCjkStrong` 从 `rareHit` 解耦成独立强证据通道，不碰官方阈值。
- 实现：`variants/{b,c}/lib/archive-index.js` 新增导出 `STRONG_CHANNEL_MIN_CONTENT_TOKENS=5`；逐候选统计 `contentMatched`（仅 role=content 且实际匹配的 token 数）、`rarePass`、`strongCjkPass`、`gateChannel`；`strongCjkPass = !hasLatinCue && score>=0.8 && coverage>=0.7 && contentMatched>=5 && score>=minScore && coverage>=minCoverage`；`gatePass = Boolean(gateChannel)`，`gateChannel = rarePass ? 'rare' : strongCjkPass ? 'strong_cjk' : null`。结果新增 `accepted_channel`、`accepted_candidate_gate_channel`、`top_candidate_content_matched`、`accepted_candidate_content_matched`，候选新增 `content_matched_count`/`rare_pass`/`strong_channel`/`gate_channel`。C 的 provenance/UNREAD 逻辑保持不动。
- 下限来源：dev strong 候选扫描（N=1..6）没有 insufficient 强候选，true-positive 的最小 content matched 为 5（dev neg-1/unit-1/unit-2 各 5，multi-1 18，multi-2 10），故取 5；这是 dev 诊断参数，不是官方阈值，也未在生产上验证。
- 测试：`tests/sandbox-tests.mjs` 31/31 PASS（更新旧断言 + 新增 dev-multi-1 strong_cjk 救回、tiny fixture cm=3<5 拒、dev neg2/neg3 不冒 false SUPPORT、C strong_cjk）；`tests/integration-tools.mjs` 4/4 PASS（代码变更后运行）。
- dev（22 段/14 题）：A / B / C support 正确 8/12 / **6/12** / 6/12（B/C 从 5/12 升至 6/12，救回 dev-multi-1）；support 误拒 4/12 / 6/12 / 6/12；support 误收 0/0/0；insufficient 误支持 1/2 / 0/2 / 0/2；正确拒答 1/2 / 2/2 / 2/2；UNREAD 0；avg result bytes 844.50 / 1622.21 / 1838.29。
- 旧 heldout 仅作回归/诊断（非盲，输入冻结哈希未变）：`out/heldout_d3_regression_20261223.{json,md}`。A / B / C support 正确 4/11 / **4/11** / 4/11（B/C 从 3/11 升至 4/11，仅 `hn-multi-1` 由 INSUFFICIENT 变为 SUPPORT，通道 strong_cjk、content_matched=18）；support 误拒 7/11 / 7/11 / 7/11；support 误收 0/11 / 0/11 / 0/11；insufficient 误支持 1/2 / 0/2 / 0/2；正确拒答 1/2 / 2/2 / 2/2；UNREAD 0；avg result bytes 829.38 / 1666.08 / 1884.38。除 hn-multi-1 外逐题与 D1 相同；没有新增 false SUPPORT。
- hn-neg-1 诊断：cue=`我现在还每天喝咖啡吗？`。cueTokens（role/df/idf）依次是：我现 function 0 3.7377；现在 content 1 2.6391（命中）；在还 function 0；还每 function 0；每天 content 2 2.1282（命中）；天喝 content 0 3.7377（canonical，不命中）；喝咖 content 0 3.7377（canonical，不命中）；咖啡 content 2 2.1282（命中）；啡吗 function 0。rawDenom=29.3217、canonicalDenom=14.3709；gold#1 只命中 现在/每天/咖啡，cov=0.4798。原因两层：content 跨词 bigram 碎片 `天喝`/`喝咖` 被计入 canonicalDenom，且 gold#1（戒咖啡、改喝乌龙茶）确实没有“喝咖啡”词面；不降阈值。
- 分类诊断（alias/synonym/long-tail，详表 `out/alias_syn_long_tail_d3_diagnosis.{json,md}`）：6 题 gold **全在 top-3 候选（6/6）**，但 6 题都 0 accepted，失败阶段全是 `in_candidate_gate_failed`，不是召回缺失。alias1 gold#5 rank1 cov=.4869 raw=.2891 cm=5 rare_hit=false（cm 够但 coverage<.7 且无 rare）；alias2 gold#5 rank1 cov=.5324 cm=2；syn1 gold#9 rank2（top 是 heldout#10，同分同 cov）cov=.2216 cm=1；syn2 gold#10 rank1 cov=.1246 cm=1；long1 gold#11 rank1 score=.1981 cov=1 rare_hit=true（rare=[longtail778]，但 score<.32 导致 rare_pass=false）；long2 gold#11 rank3 score=.1981 cov=.9592 cm=6 rare=[longhead221,长条,条目,目主] 同样 score<.32 使 rare_pass=false，top 是 heldout#1（score=.3565 cov=.2431）。结论：alias/synonym 是候选内词面覆盖不足（别名映射/近义词无匹配），long-tail 是长条目长度归一化压分 + 截断/无强通道；均不是阈值问题，也不据此调参。old heldout 不再当盲集。
- 边界：仍是合成/匿名沙盒数据，不代表生产；`false_conflict` 不适用；生产插件/配置/记忆数据全程未动。D2（scoreNorm content-only）未尝试（dev 未见 function token 影响排名/分数的证据）；fresh heldout-2 未建（等机制定稿/汐复核）。本轮 B/C 改动冻结为 D3，不再改阈值/机制除非新授权。

## 第六轮增量：D4_B 别名表 + 位置序长尾 token 窗（非盲 dev 机制+安全诊断，未上线）

### 1. 数据与改动

- D4_B 数据（汐提供、still untracked；本轮不改写）：`data/dev_d4_syn_segments.json`（16 段）、`data/dev_d4_syn_groups.json`（18 组）、`data/alias_registry_shape.proposal.json`（23 条 proposed）、`out/dev_d4_synonym_expansion_criteria.md`。复核后 groups=18、acceptable=54、unacceptable=53，mapping 均 2 元素字符串、canonical+rewrite query 无重复；criteria 第 7 节记录复核修订。数据为**非盲 dev proposal**，不是冻结盲集。
- `variants/d/lib/alias-registry.js`：加载/校验 15 必需字段与方向/重复 source；复核修正后增加 relation/review_status 枚举校验、context_required→`CONTEXT_GUARDS` 覆盖校验；`CONTEXT_GUARDS` 对 020 增加小时/钟头、对 021 数字正则加入「几」；`expandAliases` 按 source 长度降序，检查 `must_not_map_to` 与 guard（未知上下文/缺 guard 默认不扩，缺 guard 记 `context_required_no_guard`），对套用/阻止均输出 trace；source→target 字面替换并吞掉重复末字，跳过落在已有 target 内的 source（不再把「每月租金」变成「每每月租金」）。`proposed` 默认不展开，仅 `loadAliasRegistry(path, { allowProposed: true })` 显式 dev opt-in 后生效，`approved_for_dev` 默认生效；`direction` 仅枚举校验与 trace 记录（target 为 canonical，方向保持 source→target）。
- `variants/d/lib/archive-index.js`：新增 `tokenListInTextOrder`（按文本位置交错拉丁词与中文二元组）；`ArchiveIndex` 支持 `aliasRegistry` 与 `longTailTokenPolicy`（默认 `positional`，可选 `legacy`）；search 前展开 aliases，结果含 `original_cue`/`expanded_cue`/`alias_trace`/`alias_blocked`/`long_tail_token_policy`；保留 C 的全部 provenance/UNREAD 逻辑与阈值默认。
- 测试：`tests/d4-tests.mjs` **16/16 PASS**（新增：已有 target 内 source 不二次替换；volunteer 两条 guard 改写放开；proposed opt-in/approved 默认可扩；relation/review_status 枚举与 guard 覆盖；无 guard 阻止）；原有 `tests/sandbox-tests.mjs` **31/31 PASS**、`tests/integration-tools.mjs` **4/4 PASS**。D4 复核意见 m10418 的 1) 二次替换、2) 两条 guard 误拦、3) guard 覆盖/枚举/review_status 门禁均已修。

### 2. D4 非盲 dev 结果（`run_d4.mjs` → `out/dev_d4_alias_eval.{json,md}`）

| 指标 | C_baseline | D_alias_longtail |
|---|---:|---:|
| canonical 正确 | 2/18 | 2/18 |
| acceptable 覆盖 | 0/54 | 1/54 |
| acceptable_support_precision | 0/54 | 1/54 |
| harmful_alias_leak | 0/53 | 0/53 |
| slot_collapse | 0/53 | 0/53 |
| unacceptable_answerable_correct | 1/21 | 2/21 |
| insufficient_retention | 32/32 | 32/32 |
| alias_expanded_queries | 0 | 26 |
| avg result bytes | 1996.01 | 2495.53 |

- D 唯一新增 acceptable 为 `d4-syn-06`「花房小盆位月租是多少？」（月租→每月租金，→ d4#5，60 元）；D 新增的 `unacceptable_answerable_correct` 2/21 其一为本来就可答的 `d4-syn-05` 月租改写（非 harmful）。复核修正后 26 条 query 触发别名展开（两条 volunteer guard 改写现在展开，但尚未改变状态；acceptable 仍 1/54）；无 harmful leak、无 slot collapse、insufficient retention 保持 32/32。
- **定位与限制（汐 2026-12-24 定口径）**：D4 语料仅 16 段；默认 `rareDfRatio=0.05` 时 df=1 的 dfRatio=0.0625 > 0.05，任何单段稀有内容 token 都不会进入 rare 通道，加上 16 段下 coverage/分数门非常窄，canonical 仅 2/18、acceptable C=0/54、D=1/54。这个低覆盖主要是 dev 语料规模与默认配置交互，不是别名表失效；因此 D4 定位为**非盲 dev 机制+安全诊断**，**不能当成别名表效果结论**，也不能据此宣称 D 在自然语料可用。可达性：`df=1` 的 `dfRatio=0.0625`；是否 ≤ `rareDfRatio=0.05`：否；rare 通道贡献：N/A（未覆盖）。D4 结论不含 rare 通道贡献。现有 D4 数字保留，不扩段、不重评、不改阈值；想测 aliases 召回贡献另起 D4b。
- **指标 bug 更正（文档记录，不重评 D4）**：`run_d4.mjs` 的 `evaluateRow` 把 `row.kind` 与 `'unacceptable'` 比较，而实际 kind 是 `'unacceptable_rewrites'`，导致 D4 表中的 `harmful_alias_leak` 与 `slot_collapse` 恒为 0——这两列的 0/53 是测量 bug，不可当作安全结论；D4 现有 JSON/数字按口径保留不动，D4b 已修正该判定。D4b 在当前 N=28 下 C/D 都测到同样 4/53 harmful、5/53 slot collapse（见 D4b 小节），说明基线本身就存在这些误报。
- 答案指标用 `run_d4.mjs` 的 clause 启发式抽出 `reported_answer`（按 content-token 命中 + 时间/数字/人名意图 boost），是 dev harness 比较用口径，不是生产问答接口；原始 rows 中保留 `reported_answer` 供复核。D4 的 `d4#N` gold 在脚本中映射为 ArchiveIndex id `dev-d4-syn#N`（数据文件未改）。

### 3. 位置序长尾回归（`run_d_regression.mjs` → `out/dev_heldout_longtail_regression.{json,md}`）

- 不加载别名表，仅比较 C（legacy tokenList 截断）vs D（positional 截断）：dev 14 题状态变化 0、候选变化 1；旧 heldout 13 题状态变化 0、候选变化 1（仅 `hn-long-1` 候选列表变化）。旧 frozen dev/heldout 输入未修改、阈值未改；旧结果不作为新盲集。
- 说明：C 的 `tokenList` 把全文所有拉丁/数字 token 排到中文二元组前；长条目的尾部拉丁自定义词（如 `longtail778`）因此会“挤进”前 600 token 截断窗口，虽然它不在文本前 600 token 里。D 的 `tokenListInTextOrder` 让截断严格按文本位置，测试确认尾部 `longtail778` 在 positional 窗内被截掉、头部 `longhead221` 仍在。这是长尾窗口的正确性修复，不是召回增强。

### 4. 口径决定与后续

- 汐 2026-12-24 定：生产阈值 `0.05` 不动；D4 原地 16 段不扩、不重评，定位为**非盲 dev 机制+安全诊断**，现有数字保留，D4 结论不含 rare 通道贡献。
- 另起 D4b（新文件，不改 D4 数据/题集）：补中性背景段到 N≥24（建议 28），填充段不得含答案线索或冲突；同一批 query 原样跑 C vs D，报 acceptable coverage Δ、harmful leak、slot collapse、expanded queries，并加一行可达性（df=1 的 dfRatio、是否 ≤ rareDfRatio；不可达写 N/A 不写 0）。
- 生产插件、`cordis.patch.yml`、archive/records、旧冻结 dev/heldout 全程未动；D4 只写沙盒和 out 文件。

### 5. D4b 非盲 dev：别名表 + 位置序长尾（N=28）

- 新文件：`data/dev_d4b_segments.json` = D4 原 16 段原样 + 12 段中性背景（不重合任何 query token、不含数字/gold answer 子串），N=28；`run_d4b.mjs` 读取同一批 D4 groups（18 组、54 acceptable、53 unacceptable）与 23 条 proposed 别名，写 `out/dev_d4b_alias_eval.{json,md}`。D4 的 segments/groups/queries/eval JSON 未改。
- 可达性：`df=1` 的 `dfRatio=1/28=0.035714` ≤ `rareDfRatio=0.05`，**rare 通道可达**。填充段检查：12 段、含数字 0 段、与 D4 query token 重叠 0、含 gold answer 子串 0 段。
- 结果（C_baseline vs D_alias_longtail）：canonical 6/18 vs 6/18；acceptable_coverage 0/54 vs 2/54（**Δ=0.037**）；harmful_alias_leak 4/53 vs 4/53（**Δ=0**）；slot_collapse 5/53 vs 5/53（**Δ=0**）；unacceptable_answerable_correct 5/21 vs 6/21；insufficient_retention 30/32 vs 30/32；alias_expanded_queries 0 vs 26；avg result bytes 2598.35 vs 3176.54。D 新增的 acceptable 为 `d4-syn-04:acceptable:3`（交通贴补→交通补贴）与 `d4-syn-06:acceptable:1`（月租→每月租金）。
- 解释：D4b C 的 canonical 6/18（相对 D4 C 的 2/18）与 4/53 harmful / 5/53 slot collapse 都是 rare 通道在 N=28 下可达后暴露的基线行为，**不是别名表带来的**；C 没开别名表，C 的 harmful 4/53 只是「unacceptable 上给了错误 SUPPORT」，别名表真正的效应是 D−C 的 Δ（harmful Δ=0、acceptable Δ=0.037）。C/D 的 harmful 4 条与 slot collapse 5 条完全相同，D 没有新增。
- 口径假阳性候选（保留原数字，不作生产结论）：`d4-syn-13:unacceptable:1` 期望「第二个抽屉里」而 reported「门禁卡放在第二个抽屉」只差「里」；`d4-syn-11:unacceptable:1` 是 `pickReportedAnswer` 抽错句；`d4-syn-08:unacceptable:1` 的 expected 是新槽「赵岚」且 reported「赵岚借走了割草机」已答对新槽，但 `slot_collapse` 按 canonical 答案「工具角」对比而误计。D4b 只作非盲 dev 机制与安全诊断，不能替代冻结盲测；生产插件/配置/阈值未动。
- 代码注记：`run_d4.mjs` 的两行 `kind` 比较已修正为 `'unacceptable_rewrites'` 并加历史说明；为保持旧数字口径不重跑 D4 输出。`run_d4b.mjs` 加了 harmful/slot 口径提醒注释。
