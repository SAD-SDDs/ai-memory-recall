# dsh-companion-memory 沙盒审计（2026-12-23）

只读审计生产插件 `C:\Users\cheng\.dsh\profiles\desktop\node_modules\dsh-companion-memory` 后的离线沙盒。**未修改**生产插件、`cordis.patch.yml`、生产 archive/records 或任何记忆文件；所有评测只用本目录内合成/匿名片段。

## 变体

| 变体 | 来源 | 改动 |
|---|---|---|
| A | 生产 `lib/archive-index.js`、`lib/engine.js` 原样副本 | 现行行为基准 |
| B | A + 补丁 | `archive-index.js`：coverage 分母覆盖全部查询 token 质量（missing df=0 按最大 IDF、高频词也计入）；查询词角色分离（content 进 canonical coverageDenom，疑问词/语气词/问句模板碎片只作 function/query-fragment；同时保留 raw coverage）；`rareHit` 改为候选级判定（每个候选自己的 rare hit + gate，取排名最高的通过者），且 D1 起 `rareHit` 只由 role=content 的稀有 token 点亮；D3 增纯中文强证据通道 `strong_cjk`（不要求 rareHit：纯中文、score≥0.8、canonical coverage≥0.7、content 匹配 token 数 ≥5）；输出 `rare_tokens`/`gate_channel`/`accepted_channel`/content 匹配计数；`engine.js`：`priorityOf(record, now)` 使用传入 `now` |
| C | B + 补丁 | `archive-index.js`：加 `entry_truncated`（候选/条目级）、`entry_truncated_count`、`dropped_entries`（search 结果与 stats）、`seenIds` 去重计数和 `raw_accepted`/`verdict_pre_provenance`/`verdict`；`tools.js`：memory_recall 接 C 的 `UNREAD` 映射（raw accepted 且 accepted 条目 truncated 时） |
| D | C + 补丁（沙盒 dev；非生产） | A 别名表接入：`alias-registry.js` 独立数据表（校验/申请/阻止 trace/must_not_map_to/context guard/unit guard；relation/review_status 枚举与 context_required→guard 覆盖校验）；`archive-index.js` 用 `expandAliases` 展开 query 并记录 `original_cue`/`expanded_cue`/`alias_trace`/`alias_blocked`；长尾改为 `tokenListInTextOrder` 位置序 token 窗（默认 `longTailTokenPolicy='positional'`，可回退 `'legacy'`） |

所有阈值保持默认：`minScore=0.32`、`minCoverage=0.35`、`maxDfRatio=0.35`、`rareDfRatio=0.05`、`maxEntryTokens=600`、`maxEntries=50000`；未在测试集上调参。D3 的 `STRONG_CHANNEL_MIN_CONTENT_TOKENS=5` 仅由 dev 的 true-positive 最小 content 匹配数定出（dev 无 insufficient 强候选），不是官方阈值，也不是在生产上调参。

D 没有改任何阈值；D 别名表为汐提供的数据 `data/alias_registry_shape.proposal.json`（23 条 proposed，非盲 dev），默认不加载到 B/C，只由 D 的构造参数 `aliasRegistry` 显式启用。`proposed` 条目默认不展开，只有显式 `loadAliasRegistry(path, { allowProposed: true })`（仅非盲 dev，如 `run_d4.mjs`）才启用；`approved_for_dev` 默认可展开。`expandAliases` 只做 source→target 规范化（target 为 canonical 槽位词），不反向替换；`direction` 仅做枚举校验与 trace 记录。

## 文件

- `data/build_synthetic.mjs` → `data/synthetic_segments.json`（20 条）、`data/synthetic_queries.json`（20 题：10 support + 10 insufficient，含 missing-term / global-rare / no-match / high-freq-only 陷阱）
- `data/build_heldout.mjs` → `data/heldout_segments.json`（20 条）、`data/heldout_queries.json`（13 题：11 support + 2 insufficient，覆盖 negation/unit/entity_alias/multi_clause/chinese_synonym/long_tail）
- `data/build_dev.mjs` → `data/dev_segments.json`（22 条）、`data/dev_queries.json`（14 题：12 support + 2 insufficient；机制迭代用 dev 集，不参与 held-out）
- `data/synthetic_queries.json` 是公开给三个变体的固定评测集；仅用于沙盒诊断，不是生产评效
- `tests/sandbox-tests.mjs`：31 条回归测试（含 >600 token UNREAD、maxEntries=0/1/重复/重建、固定时钟 priority、角色分离、候选级 rareGate、D1 content-only rareHit、D3 strong_cjk 通道）
- `tests/integration-tools.mjs`：4 条真实 `memory_recall`/`memory_status` 工具定义端到端测试（UNREAD/正常 SUPPORT/尾部 miss 不误判/固定时钟 memory_status）
- `run_abc.mjs`：跑 A/B/C 并输出 `out/abc_baseline.json` + `out/abc_baseline.md`
- `run_heldout.mjs`：跑 A/B/C held-out 对抗集并输出 `out/heldout_abc.json` + `out/heldout_abc.md`
- `run_dev.mjs` / `diagnose_dev_roles.mjs`：dev 集 A/B/C 与角色/候选诊断；`run_heldout_after_roles.mjs`：机制改动后在冻结 held-out 上的一次性事后评估（不改原基线文件）
- `diagnose_dev_d1.mjs`：记录 dev 每题 top/被 accept 候选的 rare token 来源与 rank（`out/dev_d1_diagnosis.{json,md}`）；`run_heldout_d1_regression.mjs`：旧 heldout 回归/诊断（非盲），输出 `out/heldout_d1_regression_20261223.{json,md}`
- `diagnose_strong_channel.mjs` → `out/strong_channel_diagnosis.{json,md}`（hn-multi-1 强通道、hn-neg-1 cue token 表及 dev strong 候选扫描）；`diagnose_dev_d3.mjs` → `out/dev_d3_diagnosis.{json,md}`；`run_heldout_d3_regression.mjs` → `out/heldout_d3_regression_20261223.{json,md}`（旧 heldout，非盲回归）
- `diagnose_alias_syn_long_tail_d3.mjs` → `out/alias_syn_long_tail_d3_diagnosis.{json,md}`（只读逐类拆解 alias/synonym/long-tail；确认 6/6 gold 均在 top-3 候选、失败在候选内门）
- `data/dev_d4_syn_segments.json` / `groups.json`、`data/alias_registry_shape.proposal.json`、`out/dev_d4_synonym_expansion_criteria.md`：D4 非盲 dev 提议（16 段/18 组/54 可接受改写/53 不可接受改写；数据状态见 criteria 第 7 节）
- `variants/d/lib/alias-registry.js`、`variants/d/lib/{archive-index,engine,tools}.js`：D 变体（C + 别名表 + 位置序长尾 token 窗）
- `tests/d4-tests.mjs`（16 条：registry 校验/扩展 trace/context/must_not_map_to/unit guard/锚点不动/位置序长尾窗口/已有 target 内 source 不二次替换/volunteer guard 两改写/`allowProposed` opt-in/枚举与 guard 覆盖/无 guard 阻止）；`run_d4.mjs`、`run_d_regression.mjs` → `out/dev_d4_alias_eval.{json,md}`、`out/dev_heldout_longtail_regression.{json,md}`
- `out/original_selfcheck_a/b/c.txt`：原插件 `selfcheck.mjs` 对 A/B/C 的回归结果（均 41/41）
- `diffs/`：A→B 的 archive-index / engine 分离 diff、B→C 的 archive-index diff

Verdict 映射：raw accepted → `SUPPORT`；C 中 raw accepted 且 top item `entry_truncated=true` → `UNREAD`；其余 → `INSUFFICIENT`。`tools.js`（C/D）在 `channels.archive.verdict` 旁给出 `verdict_unread_cause`：`UNREAD` → `entry_truncated`，其余 → `null`（与根仓 `decide.judge()` 的 `evidence_pool_truncated` 对应，两种 UNREAD 原因都有机器可读字段）。`false_conflict` 对 archive-index 不适用，记为 0 / N/A。`recall_at_3` 用 accepted items（否则 candidates）的 top-3 是否含 gold id。

## 运行

```powershell
$node = 'D:\DeepSeek Harness\resources\runtime\primary-runtime\dependencies\node\bin\node.exe'
& $node data\build_synthetic.mjs
& $node data\build_heldout.mjs
& $node tests\sandbox-tests.mjs
& $node tests\integration-tools.mjs
& $node tests\d4-tests.mjs
& $node run_abc.mjs
& $node run_heldout.mjs
& $node run_d4.mjs
& $node run_d_regression.mjs
```

## 当前结果（详见 REPORT.md / out/abc_baseline.md）

- `tests/sandbox-tests.mjs`：31 通过 / 0 失败
- `tests/integration-tools.mjs`：4 通过 / 0 失败
- 原插件 selfcheck：A/B/C 均 41 通过 / 0 失败
- ABC 基线：A false SUPPORT 6/10 → B/C 0/10；B/C 正确拒答 10/10；C 在长条目被截断题上给 `UNREAD` 1 条（证明 provenance 标记生效）；平均结果字节 A 1051.85 / B 944.05 / C 1076.35
- Held-out 对抗集基线（冻结）：A 正确 SUPPORT 4/11、false SUPPORT 1/2；B/C 正确 SUPPORT 0/11、false SUPPORT 0/2、false refusal 11/11。B 的 coverage 分母修复消掉了假阳性，同时把自然中文线索的接受率打穿；不得当作生产结论，也不改阈值。
- 角色分离 + 候选级 rareGate（仅 dev 迭代）后的 held-out 一次性事后结果：A 正确 SUPPORT 4/11，B/C 3/11；B/C 都出现 1 个新增 false SUPPORT（`hn-multi-1`：干扰条 heldout#8 因疑问模板 bigram `谁负` 命中自身 rare 判定而通过候选级 rareGate），B/C 仍有 7/11 support 误拒、insufficient false SUPPORT 0/2、正确拒答 2/2。`dev` 上 B 纯中文 support 修复了 neg-1/unit-1/unit-2/multi-2，并新增 dev-multi-3 验证 rank2 通过 candidate rareGate；但 alias/synonym/longtail 词面天花板仍在。未再调参或重跑 held-out。
- D1（rareHit=content-only，仅 dev 迭代、阈值未改）：dev 指标与上轮相同（A/B/C support 正确 8/12 vs 5/12；误拒 4/12 vs 7/12；insufficient 误支持 1/2→0/2；多轮中 dev-multi-3 仍由 rank2 的 content rare token `devrare77` 通过）；`out/dev_d1_diagnosis.md` 已记录每题 top/被 accept 候选的 rare token 与 rank。旧 heldout 当回归/诊断集重跑（非盲）：B/C support 正确 3/11、false SUPPORT 0/11（`hn-multi-1` 假阳性消除，但因无 content rare token 仍未收回 gold）、false refusal 8/11、insufficient 误支持 0/2、正确拒答 2/2、UNREAD 0；明细在 `out/heldout_d1_regression_20261223.md`。结论：D1 修掉假阳性但未达到可用门槛，不上线；机制定稿前不建 fresh heldout-2。
- D3（纯中文强证据通道 `strong_cjk`，阈值未改）：dev B/C support 正确 5/12→6/12（救回 dev-multi-1，strong_cjk dev#7 content_matched=18），误拒 7/12→6/12，insufficient 误支持 0/2、正确拒答 2/2，UNREAD 0；dev 无新增 false SUPPORT。旧 heldout 仅作回归/诊断（非盲）：B/C support 正确 3/11→4/11（救回 hn-multi-1，strong_cjk content_matched=18），false SUPPORT 仍 0/11，误拒 8/11→7/11，insufficient 误支持 0/2、正确拒答 2/2，UNREAD 0；逐题仅 hn-multi-1 变化，其余与 D1 相同。hn-neg-1 仍因 canonical coverage=0.4798 而拒：cue token 中 content 跨词碎片 `天喝`/`喝咖` 被计入 canonicalDenom（14.3709），且 gold#1 只词面覆盖 现在/每天/咖啡，不覆盖“喝咖啡”；不降阈值。alias/synonym/long-tail 仍全部误拒，gold 其实都在 top-3 候选中，失败在候选内词面覆盖/强化门未过（逐类拆解另见 D3 诊断）。`out/dev_d3_diagnosis.md`、`out/heldout_d3_regression_20261223.md`、`out/strong_channel_diagnosis.md` 已落盘。D2 未尝试（无 dev 证据表明 function token 影响排名/分数）；fresh heldout-2 未建（机制尚未定稿）。
- D4 非盲 dev（C baseline vs D 别名+位置序长尾，`run_d4.mjs`，不碰生产、不改阈值）：125 行（18 canonical + 54 acceptable + 53 unacceptable）。C：canonical 2/18，acceptable 0/54，harmful_alias_leak 0/53，insufficient_retention 32/32，avg bytes 1996.01。D：canonical 2/18，acceptable 1/54（仅 d4-syn-06「月租→每月租金」），harmful_alias_leak 0/53，slot_collapse 0/53，insufficient_retention 32/32，alias_expanded_queries 26，avg bytes 2495.53（复核修正后：修掉 target 内 source 二次替换、放开 volunteer guard 两改写、proposed 仅 dev opt-in、补枚举/guard 校验；acceptable 仍 1/54、harmful 仍 0/53、insufficient 仍 32/32）。**主限制**：D4 语料只有 16 段，默认 `rareDfRatio=0.05` 下 df=1 的 ratio=0.0625，单段 rare 通道不触发；16 段的 rare/coverage 门很窄，故该结果只能当非盲 dev 机制/安全性诊断，不能当别名表效果结论；需汐决定扩充 dev 或另行定义 dev 口径。D 未触发 harmful leak；D4 的 `d4#N` gold 在评测脚本里映射为 ArchiveIndex 的 `dev-d4-syn#N`。旧 dev/heldout 的 D 位置序回归（无别名表）见 `out/dev_heldout_longtail_regression.md`：dev 状态变化 0/14（候选变化 1），heldout 状态变化 0/13（仅 hn-long-1 候选变化）。
