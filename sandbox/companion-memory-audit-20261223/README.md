# dsh-companion-memory 沙盒审计（2026-12-23）

只读审计生产插件 `C:\Users\cheng\.dsh\profiles\desktop\node_modules\dsh-companion-memory` 后的离线沙盒。**未修改**生产插件、`cordis.patch.yml`、生产 archive/records 或任何记忆文件；所有评测只用本目录内合成/匿名片段。

## 变体

| 变体 | 来源 | 改动 |
|---|---|---|
| A | 生产 `lib/archive-index.js`、`lib/engine.js` 原样副本 | 现行行为基准 |
| B | A + 补丁 | `archive-index.js`：coverage 分母覆盖全部查询 token 质量（missing df=0 按最大 IDF、高频词也计入）；`rareHit` 改为要求最终被 accepted 的 top 条目本身含稀有查询词；`engine.js`：`priorityOf(record, now)` 使用传入 `now` |
| C | B + 补丁 | `archive-index.js`：加 `entry_truncated`（候选/条目级）、`entry_truncated_count`、`dropped_entries`（search 结果与 stats） |

所有阈值保持默认：`minScore=0.32`、`minCoverage=0.35`、`maxDfRatio=0.35`、`rareDfRatio=0.05`、`maxEntryTokens=600`、`maxEntries=50000`；未在测试集上调参。

## 文件

- `data/build_synthetic.mjs` → `data/synthetic_segments.json`（20 条）、`data/synthetic_queries.json`（20 题：10 support + 10 insufficient，含 missing-term / global-rare / no-match / high-freq-only 陷阱）
- `data/synthetic_queries.json` 是公开给三个变体的固定评测集；仅用于沙盒诊断，不是生产评效
- `tests/sandbox-tests.mjs`：14 条回归测试（含 >600 token、>maxEntries、固定时钟 priority）
- `run_abc.mjs`：跑 A/B/C 并输出 `out/abc_baseline.json` + `out/abc_baseline.md`
- `out/original_selfcheck_a/b/c.txt`：原插件 `selfcheck.mjs` 对 A/B/C 的回归结果（均 41/41）
- `diffs/`：A→B 的 archive-index / engine 分离 diff、B→C 的 archive-index diff

Verdict 映射：raw accepted → `SUPPORT`；C 中 raw accepted 且 top item `entry_truncated=true` → `UNREAD`；其余 → `INSUFFICIENT`。`false_conflict` 对 archive-index 不适用，记为 0 / N/A。`recall_at_3` 用 accepted items（否则 candidates）的 top-3 是否含 gold id。

## 运行

```powershell
$node = 'C:\Users\cheng\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\node\bin\node.exe'
& $node data\build_synthetic.mjs
& $node tests\sandbox-tests.mjs
& $node run_abc.mjs
```

## 当前结果（详见 REPORT.md / out/abc_baseline.md）

- `tests/sandbox-tests.mjs`：14 通过 / 0 失败
- 原插件 selfcheck：A/B/C 均 41 通过 / 0 失败
- ABC 基线：A false SUPPORT 6/10 → B/C 0/10；B/C 正确拒答 10/10；C 在长条目被截断题上给 `UNREAD` 1 条（证明 provenance 标记生效）；平均结果字节 A 1051.85 / B 944.05 / C 1076.35
