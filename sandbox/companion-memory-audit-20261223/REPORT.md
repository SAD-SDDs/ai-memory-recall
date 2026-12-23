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
