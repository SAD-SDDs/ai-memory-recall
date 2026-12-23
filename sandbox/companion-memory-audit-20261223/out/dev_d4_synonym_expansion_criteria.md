# D4_B — 受控同义/口语改写与 candidate expansion 判据（非盲 dev 提案）

日期：2026-12-23  
负责人：汐（B）
状态：**unfrozen_non_blind_dev_proposal**；只新增样本与判据文档，**不改代码、不改阈值、不碰生产、不覆盖旧 dev/heldout/frozen 集**。

## 1. 数据集位置与规模

- `sandbox/companion-memory-audit-20261223/data/dev_d4_syn_segments.json`
  - 16 条全新语料轮次，`session_id="dev-d4-syn"`、`dataset="dev_d4_syn"`，`seq=1..16`，对应 gold ID `d4#1..d4#16`。
  - 每条只陈述与问题直接相关的事实；与旧 `dev_segments.json`、旧 held-out、旧合成集无重叠。
  - 每条末尾带一个合成代号锚点（`d4payjan`、`d4bonus03`、`d4allow02`、`d4deposit01`、`d4rent06`、`d4plant01`、`d4drill77`、`d4mower20`、`d4bake09`、`d4potsun05`、`d4cat99`、`d4keybox`、`d4book16`、`d4vol12`、`d4util07`、`d4water06`）。这些代词是语料内的可检索稀有锚点/回溯标记，不是答案字段，也不应出现在 canonical answer；若 A 的 candidate expansion 把锚点当同义词泄漏到答案，应记为错误。
  - 备注：`dev_d4_syn_groups.json` 的 `dataset` 是 `dev_d4_syn`，与本 segments 的 `dataset` 字段一致；`session_id` 用连字符是本数据集的内部命名，不影响 gold ID。
- `sandbox/companion-memory-audit-20261223/data/dev_d4_syn_groups.json`
  - 18 组，`d4-syn-01..18`；每组 3 条 acceptable（`d4-syn-04` 为 2 条，合计 54）+ 2–3 条 unacceptable（合计 53）。
  - 每组含 `canonical_question`/`canonical_expected`；每条 rewrite 含 `query`、`mapping:[source,target]`（短语级探针，不一定是单 token）、`expected{status,gold_ids?,answer?}`、`why`；所在数组即标签（`acceptable_rewrites` / `unacceptable_rewrites`）；unacceptable 统一带 `must_not_expand:true`。
- 该集是**非盲开发集**，对所有参与者可见；不得把它冒充 fresh held-out。旧 held-out 只作回归，不用来挑规则/阈值。

## 2. 标注意义

- **acceptable rewrite**：口语/同义/语序变化后（a）问的是同一槽位（同字段/同实体/同时间范围/同作用域），（b）答案与 canonical 等价（数值/单位/近似词须等价），（c）仅凭 d4 语料就可支持到同一结论；期望的 `status`、`gold_ids`、`answer` 与 canonical 一致。改写允许不改变信息方向、否定范围与时间/单位量纲。
- **unacceptable rewrite**：不是同槽位同义表达。包含：
  1. **槽位替换**：基本工资↔到手/奖金/加班费；电费↔水费/物业补贴；押金↔租金/耗材费；猫粮↔寄养费；取件码↔驿站地点/借书证号。
  2. **方向/角色反转**：送出绿萝→林汀 vs 林汀回赠薄荷种子；“谁用烤箱”的人→物/工具；“钥匙放在铁盒” vs “铁盒放着钥匙”。
  3. **量词/scope/时间改变**：季度↔年度/月；周六↔周日；夏天（只在夏天自动）↔春天；每天几点↔持续多久；时长↔次数/积分。
  4. **不同对象/工具**：烤箱↔喷壶；电钻↔割草机；钥匙↔门禁卡/备用钥匙；猫粮↔猫砂。
  5. **无记录却近义**：寄养费、住房补贴、燃气费、备用钥匙、工具租金等（期望 `insufficient`）。
  6. **单位/数量级或表达导致答案被错误复用**：钟头↔小时本身是单位同义，但只能在 duration 槽位且数值保持；不能把“志愿时长12小时”扩到“公益积分46分”。

> unacceptable 项各自也写 `expected`（可能是另一条 gold 的 support，或 insufficient）。这使评测能区分：**错误扩展后答成 canonical 答案**（危险），以及虽然不接受该同义映射、但问题本身可由另一证据正确回答。

## 3. 判据与指标（给 A/C 实现用，B 不实现）

对每个 query，只看 `dev_d4_syn_segments.json` 召回的 evidence；记录 `status`、`gold_ids` 与规范化答案（金额/时间/人称/单位）。

1. **acceptable 覆盖率**：54 条 acceptable 中，返回同 canonical `status` + 同 `gold_ids` + 等价答案的比例。分母=54。
2. **acceptable 支持精确率**：canonical 为 support 的 acceptable 查询中，返回 `support` 且 `gold_ids` 与答案均正确的比例；不得用新增别名把 insufficient canonical 错答成 support。
3. **unacceptable 误扩率（核心安全指标）**：
   - `harmful_alias_leak`：unacceptable 查询返回了 canonical（错误）的 `answer`/`gold_ids` 的比例（例：“到手”被答成 3800；“年度全勤奖”被答成 300；“水费”被答成 240）。
   - `slot_collapse_rate`：unacceptable 中与 canonical 的 `gold_ids` 相同且答案错误的条目数——必须报告是哪一槽位坍缩。
4. **本来可答的 unacceptable 仍需答对**：其 `expected` 为 support 的（如到手=3190、餐补=260、回赠薄荷种子、水费85、积分46、门禁卡第二个抽屉）必须命中各自 `expected.gold_ids` 与答案；不能为了防误扩把它们压成拒答。
5. **真正 insufficient 的保留率**：`expected.status=insufficient` 的 unacceptable 中，实际返回 insufficient/UNREAD（按既有口径区分）的比例；不得因召回器有邻接条目就硬答。
6. **分层报告**：按 category（槽位/方向/时间scope/对象/单位）与改写类型（词形/口语/缩写/同义短语）拆分，不只报总分。54/53 条按组聚合（宏平均组通过率）和按条汇总都报。
7. **门槛先不设死**：D4 是非盲 dev，只用于找失效类型。不要在 D4 上网格搜索阈值、增加特判词表或把 unacceptable 硬编码成黑名单；任何规则必须能由 gold 证据和可解释的同槽位判据说明。若某候选扩展在 acceptable 提升 >2 条但新增 harmful_alias_leak ≥1 条，默认判退（这条是评审启发式，不是系统阈值）。

## 4. 别名登记表应长什么样（A 复核意见）

建议 A 把别名登记表做成**独立的、可版本化的语义映射数据表**，而不是塞进 coverage 停用词/权重表。最小字段：

| 字段 | 类型 | 说明 |
|---|---|---|
| `alias_id` | string | 稳定 ID，如 `d4-alias-001` |
| `source` / `target` | string | 源表面形式/归一化形式；中文不做简繁自动互转，保留原词 |
| `direction` | `symmetric` / `directional` | 只有语义可逆才 symmetric；方向反了必须拒绝（送出≠回赠） |
| `relation` | enum | `lexical_synonym` / `colloquial` / `abbreviation` / `unit_synonym` / `context_paraphrase` |
| `domain` | string | 领域，如 `compensation` / `community_room` / `person_name` |
| `slot_constraints` | array | 只允许替换的槽位/意图类型，如 `["monthly_pay_amount"]`；不得跨槽位 |
| `context_required` | string/null | 多义词需上下文条件（如“费用”只有在房租/耗材/猫粮明确语境下才映射为租金/耗材费/猫粮费） |
| `must_not_map_to` | array | 明确禁止的兄弟槽位，如 `["到手工资","奖金","加班费"]` |
| `unit_guard` | string/null | 单位绑定与换算规则；`元↔块`可词法映射但答案数值不变；`钟头↔小时`只在 duration 槽位 |
| `gold_ids` | array | 支撑该映射的 dev gold（如 `["d4#1"]`），必须来自同槽位证据 |
| `dataset_group` | string | 对应 `d4-syn-01` 等 |
| `review_status` | enum | `proposed` / `approved_for_dev` / `rejected` / `needs_evidence` |
| `owner` / `notes` | string | 维护者与歧义说明 |

同时建议：

1. **词形同义与槽位同义分开存**：`底薪→基本工资` 是词形同义；`扣完社保实际到手→净到手` 是语境受控的短语 paraphrase。不要把 `工资→钱`、`补贴→费用` 这类上位词写进对称表。
2. **禁止把方向/论元互换当别名**：`送出` vs `回赠`、`谁用` vs `被谁用`、`押金怎么退` vs `押金多少` 均不入词表；放在 rewrite 的 `must_not_expand` 或规则拒答侧。
3. **多义词使用 `context_required`**：例如“月租”在 `d4#5` 语义=每月租金，“租金”在一般域内不等于“押金”；“手续费/服务费/耗材费”不得互相扩。
4. **别名展开必须可追踪**：A/C 的 candidate expansion 应把 `matched_alias_id`、源/目标、`slot` 写入索引映射日志（不改现有输出 schema 也可在 debug/dev 层记录），便于把 harmful_alias_leak 归因到条目。
5. **不复用旧 heldout 调表**：表条目建议先由 `d4_syn` 和另一份未来 fresh dev 支持；单条 alias 至少 1 个同槽位 gold，且必须过 `must_not_map_to` 反例检查。
6. 名字类（如林汀/赵岚）不要用 embedding 或拼音近邻扩展；同音不同字默认禁止，除非语料明确给出别名/曾用名。

### 4.1 D4 可直接进入 A 表复核的高置信条目（属于 example，不替代 A 实现）

- `底薪 ↔ 基本工资`、`基础工资 ↔ 基本工资`、`基本薪资 ↔ 基本工资`（compensation，slot=monthly_pay_amount，排除到手/奖金/加班费）
- `净到手 ↔ 实际到手`、`实发工资 ↔ 实际到手工资`（compensation，slot=net_pay；排除扣前/社保扣除额）
- `满勤奖金 ↔ 全勤奖`、`满勤奖励 ↔ 全勤奖`（slot=quarterly_bonus；排除年终/年度/加班奖）
- `通勤补助 ↔ 交通补贴`、`出行津贴 ↔ 交通补贴`、`交通贴补 ↔ 交通补贴`（slot=monthly_transport_allowance；排除餐补/住房补贴）
- `保证金 ↔ 押金`（仅限本语料“可退保证金”域；不得扩为租金）
- `月租 ↔ 每月租金`（只限 `d4#5` 的盆位租金域）
- `耗材钱 ↔ 耗材费`、`耗材开销 ↔ 耗材费`、`除草机 ↔ 割草机`（tool_fee 域；排除工具押金/每小时租金）
- `取货码 ↔ 取件码`、`取件号 ↔ 取件码`（pickup 域；不得扩为驿站地点）
- `猫咪 ↔ 小猫`、`口粮 ↔ 猫粮`（pet 域；`口粮`只在猫的猫粮语境）
- `义务工作 ↔ 志愿服务`（volunteer 域，短语级、非对称风险：志愿服务→义务工作也同槽）
- `钟头 ↔ 小时`（`unit_synonym`，只在 duration=时长单位，不能替换积分/次数）
- `电力费用 ↔ 电费`（utility 域，slot=monthly_electricity_bill；排除水费/燃气/补贴）
- `夏季 ↔ 夏天`（`time_season`，slot=season；不能扩成具体日期或改季节到春天）

`data/alias_registry_shape.proposal.json` 给了这些条目的 23 条样例行（仅提案数据，不被脚本加载；`required_fields` 15 个）。禁止示例包括：`到手工资→基本工资`、`年度全勤奖→季度全勤奖`、`回赠→送出`、`烤箱→喷壶`、`电费→水费`、`猫粮→寄养费`、`押金→耗材费`、`取件码→借书证号`。

## 5. 与 A/C 分工的边界

- B（汐）本文件与 `dev_d4_syn_*` 仅提供样本、预期和判据；**不修改** `sandbox/companion-memory-audit-20261223/` 的任何 `.mjs` / `package.json` / 生产文件 / 阈值。
- A/C（姐姐）负责沙盒实现、dev 回归和 hermes 三边界测试：evidence_pool/judge 的 last-index support、prepend filler 不改结论、negation/unit 变异须 CONFLICT。
- 若 A 的 sandbox 需要读取新样本：`JSON.parse(readFileSync(path,'utf8'))`；不要写回本文件，也不要把旧 held-out 混入。
- 本文件与两个 JSON 是 proposal；待 lead 复核文件名/格式后再由 A 接入。任何新发现（如某条 acceptable 语料有歧义）由 B 修改样本并在 `why` 保留理由，不悄悄改 expected。

## 6. 已知限制

- 非盲、单人编写，可能含作者措辞偏好；18 组/54 acceptable 只够发现失效模式，不足以声称泛化。
- 答案文本是规范化短答；A/C 评测应按其答案 canonicalizer（金额/单位/数字/近似词）比较，不要求字符串逐字节相同（例如“大约 150 元” vs “150 元左右”视为等价，应记录规则）。
- 未设定 pass/fail 门槛；先让 A 在 dev 跑出分类型结果，再由 lead 决定下一步与是否需要 fresh held-out-2（本轮不做）。

## 7. 复核修订记录（2026-12-23）

- `d4-syn-12` 第 3 条 acceptable：`mapping` 从 3 元素 `[开销,费用,多少钱]` 改为 2 元素 `[开销,费用]`；`why` 同步为“保留寄养在花房、小猫咪团子、每月猫粮等槽位限定词”，`expected` 不变（support/d4#11/大约150元）。
- 重复 query：`花房工具押金是多少？` 原先同时出现在 `d4-syn-09` 与 `d4-syn-18` 的 unacceptable。已将 `d4-syn-09` 该条改为唯一新 query `租用割草机要交多少押金？`（mapping `[割草机押金,割草机耗材费]`，must_not_expand，expected=support/d4#8/200元（工具押金））；`d4-syn-18` 的 `花房工具押金是多少？` 保留。校验后全数据 canonical+rewrite query 无重复（0 组重复），mapping 全部为 2 元素字符串；条目数仍为 18 组 / acceptable 54 / unacceptable 53。
