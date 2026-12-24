# ai-memory-recall

一个面向 LLM 长期记忆的**检索与可靠性校验框架**，用来测试“模型检索到的事实，是否真的被原文支持”。
它不是记忆产品，也不替宿主生成记忆；它站在检索之后，检查证据、答案类型和冲突。

> 当前状态：研究原型，不是生产记忆系统。仓库里的数字都是开发期内测记录，不是公开基准成绩。
> 最近审计更新：2026-12-22（详见下文“审计状态与已知问题”）。

## 解决什么问题

长期记忆系统往往会遇到三个不同的错误：

1. **没找到**：相关原文或记忆卡根本没被召回。
2. **找错**：召回了相似但不支持答案的内容。
3. **说过头**：检索到了正确片段，却给出了片段不能支持的结论。

本项目负责后两类中的“证据是否支持”，并区分：

- 原文存在且支持 → `SUPPORT`
- 原文存在但互相矛盾 → `CONFLICT`
- 原文不够 → `INSUFFICIENT`
- 问题超出本次检索范围 → 提示边界或要求补证据

它不承诺逻辑蕴含，也不等同于“事实真值判定”。

## 当前模块

| 文件 | 作用 |
|---|---|
| `memory_store.py` | 最小分层记忆库：L0 原文句、L1 事实、L2 状态、变更记录；带记录时间、有效时间、来源和校验 |
| `temporal.py` | 时间语义与版本/冲突辅助；接口规范见设计文档 |
| `min_query.py` | 从问题中提取最小查询与答案类型，减少“关键词对了但问题没对上” |
| `rerank.py` | 规则重排：别名、元数据、时效等；改动需以评测数据验收 |
| `semantic.py` | 语义/极性辅助判断，用于否定、冲突和改写场景 |
| `decide.py` | 最终判定：支持、冲突、证据不足、跨域边界；含规则护栏 |
| `search.py` | 词法检索基线（BM25）+ 中文二元组回退 |
| `extract_evidence.py`, `entities.py`, `calibrate.py` | 旧版证据提取、实体与阈值校准 |
| `selftest_*.py` | 不依赖外部服务的自测与回归测试 |
| `docs/` | 设计说明、机制对照与问题描述 |
| `设计/` | 本地设计草案（含示例，默认不随仓库发布） |
| `数据/`、`设计/`、`验收/` | 本地记忆示例、设计草稿与验收数据（不随仓库发布） |
| `实验/` | 复现脚本可见仓库；原始提示词、回应和日志只在本地保存 |

## 最小数据模型

- **L0 证据**：原始句子、原文位置、记录时间、来源锚点。
- **L1 事实**：主语、关系、宾语、时间、来源证据引用。
- **L2 状态**：当前有效状态、与旧状态的关系（supersede / conflict）、证据引用。
- **变更记录**：为何新增、修改或作废；保留旧版本关系，不静默覆盖。
- **两个时间**：`valid_time`（事情何时有效）与 `recorded_at`（什么时候记下），不能混用。

## 当前检索与判定流程

1. 用 BM25（中文环境带二元组回退）召回候选记忆/原文。
2. 对候选做最小查询与答案类型匹配。
3. 把候选证据交给 `decide.py`：
   - 有不支持或断言性冲突的证据时输出 `CONFLICT` 或降级；
   - 证据不足时输出 `INSUFFICIENT`，不拿“高分相似”代替；
   - 只有通过证据检查的支持句才进 `SUPPORT`。
4. 返回答案、判定、证据引用与拒绝原因。

## 自测与运行

只依赖 Python 标准库（部分本地实验脚本可能依赖环境里已有的包，核心校验路径不依赖联网或向量库）。

```bash
python selftest_decide.py
python selftest_claims.py
python selftest_entities.py
python selftest_validity.py
python selftest_memory_store.py
python selftest_temporal.py
python selftest_min_query.py
python selftest_selection_citation.py
python selftest_document_evidence.py
python selftest_scope_conflict.py
python selftest_answer_schema.py
python selftest_answerability_gate.py
python selftest_pool_provenance.py
```

评测说明：
- 旧版 240 段语料上的证据校验自测只用于验证框架接口，不代表通用能力。
- 外部论文/长对话上的固定题集属于内部实验记录；题目、原文与逐题结果不随仓库发布，避免既污染盲测又暴露私人数据。
- 任何检索重排权重（别名、元数据、时效）必须先在固定题集和未见过的 holdout 上比较，再决定是否启用；没有通过对照的改动默认不合并。

## 审计状态与已知问题（2026-12-22）

- 上面列出的自测在当前主干 API 上通过；`selftest_state.py` 需要命令行参数，不包含在默认列表里。两份历史本地脚本 `selftest_rule_guards.py`、`selftest_module3_alias.py` 未纳入本次发布，且在当前 `decide.py` / `rerank.py` 上已经变红（缺属性 / 别名规则不一致）；在重建之前不要把它们当成通过项。
- **证据池截断的显式契约（dev 分支修复）**：`decide.evidence_pool(question, sections, topic_terms=None, pred_terms=None, max_lines=...)` 在 `topic_terms` / `pred_terms` 都为空时必须显式传 `max_lines`：省略会抛 `ValueError`；传正整数表示上限（不得超过引擎硬上限 `decide.EVIDENCE_POOL_HARD_MAX_LINES`，当前 2000 句，超过直接 `ValueError`）；传 `None` 不再是无界——引擎把它钳到 2000 句（`stats["max_lines"] == 2000`、`stats["max_lines_requested"] is None`、`stats["hard_cap_applied"] is True`）。这个硬上限是防止 `UNREAD` 重试时无界扫描/分配的安全阀，不是评测调出来的阈值；要更大的池子请收窄 `topic_terms` / `pred_terms` 或分批读，而不是抬上限。`max_lines` 数的是通过筛选后的 eligible 句，不是扫描行数（被 pred 过滤掉的噪声句不占额度）；正好排在第 `max_lines` 位的 eligible 句在池内，第 `max_lines + 1` 位起才被截。只要上限导致句子被截掉，`stats` 就记录 `pool_size / max_lines / max_lines_requested / hard_cap_applied / cap_hit / truncated / eligible_sentences / dropped_sentences / dropped_ids / dropped_ids_digest / dropped_sentence_ranges / candidate_sections`。`judge()` 会把这些统计挂到结果上并附 `pool_complete = not truncated`；只要传了 `pool_stats`，结果里就**成对**给出 `verdict_pre_truncation` / `verdict_post_truncation`（未截断或未改判时两者等于 `verdict`）。截断池若本来会判 `INSUFFICIENT`，则 `verdict = UNREAD`、`verdict_pre_truncation = INSUFFICIENT`、`verdict_post_truncation = UNREAD`，并带 `verdict_unread_cause = 'evidence_pool_truncated'`；`SUPPORT` / `CONFLICT` 不因截断改判但保留 `pool_complete=false`。`verdict_unread_cause` 只有 `UNREAD` 时非空（否则为 `null`）；另一个取值 `entry_truncated` 属于沙盒归档索引 provenance 路径（见下）。
- `verdict_unread_cause` 的两种原因：`evidence_pool_truncated` = 证据池被上限截断导致本可判 `INSUFFICIENT` 的结论变成 `UNREAD`；`entry_truncated` = 归档条目在 `maxEntryTokens` 处被截、provenance 无法确认（`sandbox/.../variants/c|d` 的 `tools.js` 在 `channels.archive.verdict` 旁给出该字段）。原因机器可读；`pool_complete=false` 但判定为 `SUPPORT` / `CONFLICT` 时没有 `UNREAD`，`verdict_unread_cause` 为 `null`。
- `dropped_ids` 的口径：被上限截掉的**句子所属 section id**，按首次被截的顺序去重；同一 section 如果既有保留句又有被截句，它的 id 可以同时在 `pool` 和 `dropped_ids` 里，所以它不是“初始 id 集合减去保留 id 集合”的严格差集。相同输入重跑时顺序稳定。
- `dropped_sentence_ranges` 的口径：**句级**截断来源，按首次出现顺序的 `{section_id, section_index, start_sentence_idx, count}` 列表（`section_index` 是 `sections` 实参里的 0 基下标，无 id 的 section 也能对上）。`sentence_idx` 是对该 section 正文调用 `sentences_with_offsets()` 得到的 0 基句序号（含因短句 / `echoes_question` / pred 过滤没进 eligible 的句子）；`count` 是同一 section 内句序号连续的、被上限截掉的句数——被过滤掉的句子会断开一段 range，range 不跨 section 合并。与可能和保留池重叠的 `dropped_ids` 不同，它精确定位 section 内从第几句起被截，可与本地拆分对账；未截断时为空列表。
- `dropped_ids_digest` 的口径：`sha256(json.dumps(dropped_ids, ensure_ascii=False))` 前 16 位 hex，`dropped_ids` 为空时为 `null`；同一丢弃列表重跑稳定，不同 cap 的两次运行可直接 diff 这个字段。
- 当前仓库是单进程内存工具，**没有**并发写层、持久化 offset、continuation token 或配置继承层；`ValueError` 在 `evidence_pool()` 返回池、进入 `judge()` 之前抛出。cursor paging / 证据泄漏对抗测试留待后续；不要在外部包装里用配置默认值偷偷绕过显式 `max_lines`。
- 这是**本仓库旧评测/调用接口的缺陷**，不等于外部生产记忆系统也走过同一路径；接入方应核对自己的检索入口、默认参数和证据池长度。本仓库没有改动生产记忆本体，也没有自动迁移任何数据。
- 推荐的外部复核顺序：先固定题集与 holdout，跑现有绿色自测作为回归底线；再单独审计长文/多段证据召回，报告每题的证据命中、是否被截断和误答类型。欢迎带可复现脚本和失败题来提 issue。

## 已知边界

- 词法检索对跨语言、转述和语义近似仍会漏召。
- 证据校验只能判断“原文是否支持 / 是否冲突 / 是否不够”，不能证明事实在现实世界中为真。
- 长文档中的句级证据定位仍受切句和窗口影响。
- 没有后台自动写入、向量库或在线学习；记忆写入由宿主导入或脚本显式完成。
- 当前评测数字来自开发期，不能当作独立第三方复现结果。

## `dsh-companion-memory` 审计发现与路线图（2026-12-23，沙盒，未上线）

只读审计生产插件（`C:\Users\cheng\.dsh\profiles\desktop\node_modules\dsh-companion-memory`）发现以下已知限制；修复只在 `sandbox/companion-memory-audit-20261223/` 的 A/B/C 副本中验证，未改生产 `cordis.patch.yml`、archive、records 或生产插件文件：

- `lib/archive-index.js`：`maxEntryTokens=600` 静默截断，无 `entry_truncated`；超过 `maxEntries` 只设 `degraded='max_entries'`，无 `dropped_entries`/dropped 计数。沙盒 C 版已加字段和回归测试（>600 token、>maxEntries），待另审批后才可移植到生产。
- `lib/archive-index.js`：coverage 分母只累计语料中存在且未被 `maxDfRatio` 过滤的 token，漏掉 missing term 与高频词；`rareHit` 是查询级全局判断，而不是最终 top 条目是否含稀有查询词。沙盒 B 版按“missing term 按 df=0 最大 IDF、高频词仍计入 coverage 分母、rareHit 要求 top 条目命中”修复；阈值未在测试集上调。
- `lib/engine.js`：`priorityOf(record)` 使用 `Date.now()` 而非传入的 `now`，固定时钟不可复现；沙盒 B/C 版改为 `priorityOf(record, now)` 并加固定时钟测试。
- 路线图：先以合成/匿名数据保持 A/B/C 基线（指标含 recall@3、false SUPPORT/CONFLICT[N-A]、UNREAD/正确拒答、结果字节/条目开销），再单独评审生产补丁、迁移方案与真实数据离线验证；不把沙盒结果当生产上线依据。

## 设计原则

- **先有证据，再有结论**：证据不足就承认不足。
- **时间分开记**：事件发生时间和被记下的时间分开。
- **更新不抹掉历史**：修订保留旧版本关系。
- **只做被验证的改动**：任何规则/权重调整都配一份可回溯的评测。
- **不把检索高分当成事实**：相似度不是真实性。

## License

Apache-2.0，见 [LICENSE](LICENSE)。
