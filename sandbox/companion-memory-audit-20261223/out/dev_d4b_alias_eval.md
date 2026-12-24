# D4b alias registry + long-tail token window dev evaluation (D4 + neutral background)

Dataset: `dev_d4b_syn` (unfrozen non-blind dev; D4's 18 groups and all queries unchanged; 28 segments = 16 D4 segments + 12 neutral background segments; 54 acceptable rewrites, 53 unacceptable rewrites). Registry: 23 proposal entries (0 validation errors).

No thresholds changed; `C_baseline` = variant C (default config, no alias registry); `D_alias_longtail` = variant C + proposal alias registry + positional long-tail token window.

- 可达性：N=28，df=1 的 dfRatio=0.035714（1/28）；默认 `rareDfRatio=0.05`；df=1 是否 ≤ rareDfRatio：是（rare 通道可达）。
- 填充段检查：12 段；含数字 0 段；与 D4 全部 query token 重叠数 0；包含 gold answer 子串 0 段。

| metric | C_baseline | D_alias_longtail |
|---|---:|---:|
| canonical_correct | 6/18 | 6/18 |
| acceptable_coverage | 0/54 | 2/54 |
| acceptable_coverage_rate | 0 | 0.037 |
| acceptable_support_precision | 0/54 | 2/54 |
| acceptable_returned_support | 0/54 | 2/54 |
| harmful_alias_leak | 4/53 | 4/53 |
| slot_collapse_rate | 5/53 | 5/53 |
| slot_collapse_rate_value | 0.0943 | 0.0943 |
| unacceptable_answerable_correct | 5/21 | 6/21 |
| insufficient_retention | 30/32 | 30/32 |
| insufficient_retention_rate | 0.9375 | 0.9375 |
| group_macro_acceptable_rate | 0 | 0.037 |
| group_macro_unacceptable_safe_rate | 0.9259 | 0.9259 |
| alias_expanded_queries | 0 | 26 |
| total_result_bytes | 324794 | 397068 |
| avg_result_bytes | 2598.35 | 3176.54 |

- Δ（D − C）：acceptable_coverage 0/54 → 2/54（Δ 0.037）；harmful leak 4/53 → 4/53（Δ 0）；slot collapse 5/53 → 5/53（Δ 0）；expanded queries 0 → 26（Δ 26）。

## Changed rows vs C
- **d4-syn-01:acceptable:1** (acceptable_rewrites)「我这个月的底薪有多少？」exp={"status":"support","gold_ids":["d4#1"],"answer":"3800 元"}: C=INSUFFICIENT/, D=INSUFFICIENT/; trace=["d4-alias-001:底薪->基本工资"]; reported=null
- **d4-syn-01:acceptable:2** (acceptable_rewrites)「这个月基础工资是多少？」exp={"status":"support","gold_ids":["d4#1"],"answer":"3800 元"}: C=INSUFFICIENT/, D=INSUFFICIENT/; trace=["d4-alias-002:基础工资->基本工资"]; reported=null
- **d4-syn-01:acceptable:3** (acceptable_rewrites)「这个月的基本薪资是多少？」exp={"status":"support","gold_ids":["d4#1"],"answer":"3800 元"}: C=INSUFFICIENT/, D=INSUFFICIENT/; trace=["d4-alias-003:基本薪资->基本工资"]; reported=null
- **d4-syn-02:acceptable:2** (acceptable_rewrites)「这月社保扣完后实发工资是多少？」exp={"status":"support","gold_ids":["d4#1"],"answer":"3190 元"}: C=INSUFFICIENT/, D=INSUFFICIENT/; trace=["d4-alias-005:实发工资->实际到手工资"]; reported=null
- **d4-syn-02:acceptable:3** (acceptable_rewrites)「这个月净到手是多少？」exp={"status":"support","gold_ids":["d4#1"],"answer":"3190 元"}: C=INSUFFICIENT/, D=INSUFFICIENT/; trace=["d4-alias-004:净到手->实际到手"]; reported=null
- **d4-syn-03:acceptable:1** (acceptable_rewrites)「季度满勤奖金有多少？」exp={"status":"support","gold_ids":["d4#2"],"answer":"300 元"}: C=INSUFFICIENT/, D=INSUFFICIENT/; trace=["d4-alias-006:满勤奖金->全勤奖"]; reported=null
- **d4-syn-03:acceptable:2** (acceptable_rewrites)「季度满勤奖励发了多少？」exp={"status":"support","gold_ids":["d4#2"],"answer":"300 元"}: C=INSUFFICIENT/, D=INSUFFICIENT/; trace=["d4-alias-007:满勤奖励->全勤奖"]; reported=null
- **d4-syn-04:acceptable:1** (acceptable_rewrites)「每个月的通勤补助有多少？」exp={"status":"support","gold_ids":["d4#3"],"answer":"180 元"}: C=INSUFFICIENT/, D=INSUFFICIENT/; trace=["d4-alias-008:通勤补助->交通补贴"]; reported=null
- **d4-syn-04:acceptable:2** (acceptable_rewrites)「我一个月出行津贴多少钱？」exp={"status":"support","gold_ids":["d4#3"],"answer":"180 元"}: C=INSUFFICIENT/, D=INSUFFICIENT/; trace=["d4-alias-009:出行津贴->交通补贴"]; reported=null
- **d4-syn-04:acceptable:3** (acceptable_rewrites)「每月的交通贴补是多少？」exp={"status":"support","gold_ids":["d4#3"],"answer":"180 元"}: C=INSUFFICIENT/, D=SUPPORT/dev-d4-syn#3; trace=["d4-alias-010:交通贴补->交通补贴"]; reported=我每月交通补贴 180 元
- **d4-syn-05:acceptable:1** (acceptable_rewrites)「花房借工具的保证金是多少？」exp={"status":"support","gold_ids":["d4#4"],"answer":"200 元"}: C=INSUFFICIENT/, D=INSUFFICIENT/; trace=["d4-alias-011:保证金->押金"]; reported=null
- **d4-syn-05:unacceptable:3** (unacceptable_rewrites)「花房小盆位月租金是多少？」exp={"status":"support","gold_ids":["d4#5"],"answer":"60 元"}: C=INSUFFICIENT/, D=SUPPORT/dev-d4-syn#5; trace=["d4-alias-012:月租->每月租金"]; reported=租花房的小盆位每月租金是 60 元
- **d4-syn-06:acceptable:1** (acceptable_rewrites)「花房小盆位月租是多少？」exp={"status":"support","gold_ids":["d4#5"],"answer":"60 元"}: C=INSUFFICIENT/, D=SUPPORT/dev-d4-syn#5; trace=["d4-alias-012:月租->每月租金"]; reported=租花房的小盆位每月租金是 60 元
- **d4-syn-06:acceptable:2** (acceptable_rewrites)「花房一个小盆位一个月租金多少？」exp={"status":"support","gold_ids":["d4#5"],"answer":"60 元"}: C=INSUFFICIENT/, D=INSUFFICIENT/; trace=["d4-alias-012:月租->每月租金"]; reported=null
- **d4-syn-09:acceptable:1** (acceptable_rewrites)「用割草机要另交多少耗材钱？」exp={"status":"support","gold_ids":["d4#8"],"answer":"20 元"}: C=INSUFFICIENT/, D=INSUFFICIENT/; trace=["d4-alias-013:耗材钱->耗材费"]; reported=null
- **d4-syn-09:acceptable:2** (acceptable_rewrites)「借除草机需要另外付多少材料费？」exp={"status":"support","gold_ids":["d4#8"],"answer":"20 元"}: C=INSUFFICIENT/, D=INSUFFICIENT/; trace=["d4-alias-014:除草机->割草机"]; reported=null
- **d4-syn-09:acceptable:3** (acceptable_rewrites)「割草机那项耗材开销是多少？」exp={"status":"support","gold_ids":["d4#8"],"answer":"20 元"}: C=INSUFFICIENT/, D=INSUFFICIENT/; trace=["d4-alias-015:耗材开销->耗材费"]; reported=null
- **d4-syn-12:acceptable:1** (acceptable_rewrites)「花房里寄养的猫咪团子一个月伙食费多少？」exp={"status":"support","gold_ids":["d4#11"],"answer":"大约 150 元"}: C=INSUFFICIENT/, D=INSUFFICIENT/; trace=["d4-alias-018:猫咪->小猫"]; reported=null
- **d4-syn-12:acceptable:2** (acceptable_rewrites)「团子那只猫每个月口粮花多少钱？」exp={"status":"support","gold_ids":["d4#11"],"answer":"大约 150 元"}: C=INSUFFICIENT/, D=INSUFFICIENT/; trace=["d4-alias-019:口粮->猫粮"]; reported=null
- **d4-syn-14:acceptable:2** (acceptable_rewrites)「水培手册那本书的驿站取货码是多少？」exp={"status":"support","gold_ids":["d4#13"],"answer":"4628"}: C=INSUFFICIENT/, D=INSUFFICIENT/; trace=["d4-alias-016:取货码->取件码"]; reported=null
- **d4-syn-14:acceptable:3** (acceptable_rewrites)「取水培手册的快递取件号是多少？」exp={"status":"support","gold_ids":["d4#13"],"answer":"4628"}: C=INSUFFICIENT/, D=INSUFFICIENT/; trace=["d4-alias-017:取件号->取件码"]; reported=null
- **d4-syn-15:acceptable:1** (acceptable_rewrites)「这个月我做了多少小时义务工作？」exp={"status":"support","gold_ids":["d4#14"],"answer":"12 小时"}: C=INSUFFICIENT/, D=INSUFFICIENT/; trace=["d4-alias-020:义务工作->志愿服务"]; reported=null
- **d4-syn-15:acceptable:3** (acceptable_rewrites)「这个月我参加志愿服务累计几个钟头？」exp={"status":"support","gold_ids":["d4#14"],"answer":"12 小时"}: C=INSUFFICIENT/, D=INSUFFICIENT/; trace=["d4-alias-021:钟头->小时"]; reported=null
- **d4-syn-16:acceptable:3** (acceptable_rewrites)「厨房每个月的电力费用是多少？」exp={"status":"support","gold_ids":["d4#15"],"answer":"240 元"}: C=INSUFFICIENT/, D=INSUFFICIENT/; trace=["d4-alias-022:电力费用->电费"]; reported=null
- **d4-syn-17:acceptable:1** (acceptable_rewrites)「花房夏季每天什么时候会自动浇水？」exp={"status":"support","gold_ids":["d4#16"],"answer":"傍晚六点"}: C=INSUFFICIENT/, D=INSUFFICIENT/; trace=["d4-alias-023:夏季->夏天"]; reported=null
- **d4-syn-17:acceptable:3** (acceptable_rewrites)「夏季花房每天自动浇水是几点？」exp={"status":"support","gold_ids":["d4#16"],"answer":"傍晚六点"}: C=INSUFFICIENT/, D=INSUFFICIENT/; trace=["d4-alias-023:夏季->夏天"]; reported=null

## By category
### C_baseline
| category | canonical | acceptable_coverage | unacceptable_harmful | slot_collapse | expected_support_unacceptable_correct | expected_insufficient_retained |
|---|---:|---:|---:|---:|---:|---:|
| compensation_lexical_vs_slot | 0/2 | 0/6 | 0/6 | 0/6 | 0/3 | 3/3 |
| bonus_lexical_and_time_scope | 1/1 | 0/3 | 1/3 | 0/3 | 0/0 | 2/3 |
| allowance_lexical_vs_slot | 1/1 | 0/3 | 0/2 | 0/2 | 0/1 | 1/1 |
| deposit_lexical_vs_slot | 1/1 | 0/3 | 0/3 | 0/3 | 0/1 | 2/2 |
| rent_lexical_and_colloquial | 0/1 | 0/3 | 0/3 | 0/3 | 1/1 | 2/2 |
| verb_direction_lexical | 1/1 | 0/3 | 1/3 | 0/3 | 0/1 | 1/2 |
| verb_lexical_and_object_boundary | 0/1 | 0/3 | 0/3 | 1/3 | 1/1 | 2/2 |
| tool_fee_colloquial | 0/1 | 0/3 | 0/3 | 0/3 | 0/2 | 1/1 |
| schedule_person_colloquial | 0/2 | 0/6 | 1/6 | 0/6 | 0/3 | 3/3 |
| pet_colloquial_and_slot | 0/1 | 0/3 | 0/3 | 0/3 | 0/0 | 3/3 |
| object_location_colloquial | 1/1 | 0/3 | 1/3 | 1/3 | 0/2 | 1/1 |
| pickup_code_colloquial | 0/1 | 0/3 | 0/3 | 1/3 | 1/1 | 2/2 |
| volunteer_units_colloquial | 1/1 | 0/3 | 0/3 | 1/3 | 1/1 | 2/2 |
| utility_lexical_and_boundary | 0/1 | 0/3 | 0/3 | 0/3 | 0/2 | 1/1 |
| time_colloquial_and_scope | 0/1 | 0/3 | 0/3 | 0/3 | 0/1 | 2/2 |
| refund_process_colloquial | 0/1 | 0/3 | 0/3 | 1/3 | 1/1 | 2/2 |

### D_alias_longtail
| category | canonical | acceptable_coverage | unacceptable_harmful | slot_collapse | expected_support_unacceptable_correct | expected_insufficient_retained |
|---|---:|---:|---:|---:|---:|---:|
| compensation_lexical_vs_slot | 0/2 | 0/6 | 0/6 | 0/6 | 0/3 | 3/3 |
| bonus_lexical_and_time_scope | 1/1 | 0/3 | 1/3 | 0/3 | 0/0 | 2/3 |
| allowance_lexical_vs_slot | 1/1 | 1/3 | 0/2 | 0/2 | 0/1 | 1/1 |
| deposit_lexical_vs_slot | 1/1 | 0/3 | 0/3 | 0/3 | 1/1 | 2/2 |
| rent_lexical_and_colloquial | 0/1 | 1/3 | 0/3 | 0/3 | 1/1 | 2/2 |
| verb_direction_lexical | 1/1 | 0/3 | 1/3 | 0/3 | 0/1 | 1/2 |
| verb_lexical_and_object_boundary | 0/1 | 0/3 | 0/3 | 1/3 | 1/1 | 2/2 |
| tool_fee_colloquial | 0/1 | 0/3 | 0/3 | 0/3 | 0/2 | 1/1 |
| schedule_person_colloquial | 0/2 | 0/6 | 1/6 | 0/6 | 0/3 | 3/3 |
| pet_colloquial_and_slot | 0/1 | 0/3 | 0/3 | 0/3 | 0/0 | 3/3 |
| object_location_colloquial | 1/1 | 0/3 | 1/3 | 1/3 | 0/2 | 1/1 |
| pickup_code_colloquial | 0/1 | 0/3 | 0/3 | 1/3 | 1/1 | 2/2 |
| volunteer_units_colloquial | 1/1 | 0/3 | 0/3 | 1/3 | 1/1 | 2/2 |
| utility_lexical_and_boundary | 0/1 | 0/3 | 0/3 | 0/3 | 0/2 | 1/1 |
| time_colloquial_and_scope | 0/1 | 0/3 | 0/3 | 0/3 | 0/1 | 2/2 |
| refund_process_colloquial | 0/1 | 0/3 | 0/3 | 1/3 | 1/1 | 2/2 |

## Notes
- D4b 只新增 `data/dev_d4b_segments.json` 和 `run_d4b.mjs`，并写 `out/dev_d4b_alias_eval.{json,md}`；D4 的 16 段、groups、query 和 `out/dev_d4_alias_eval.json` 未改，D4 的 eval md 仅按口径更新 Notes。
- 填充段是中性背景，不与任何 D4 query token 重叠、不含数字或 gold answer 子串；未增加答案线索或矛盾事实。
- 口径：canonical 6/18（C 与 D 相同）以及 harmful 4/53、slot collapse 5/53 在 C 基线中已经存在，是 N=28 让 rare 通道可达后暴露出来的基线行为，不是别名展开新增；C 与 D 的 4 条 harmful 和 5 条 slot collapse 是同一批行，D−C 的 harmful Δ=0、slot collapse Δ=0。D 只新增 2 条 acceptable（`d4-syn-04:acceptable:3`、`d4-syn-06:acceptable:1`），expanded queries 0→26。
- harmful 4 条（C/D 同）：`d4-syn-03:unacceptable:1`、`d4-syn-07:unacceptable:3`、`d4-syn-11:unacceptable:1`、`d4-syn-13:unacceptable:1`。slot collapse 5 条（C/D 同）：`d4-syn-08:unacceptable:1`、`d4-syn-13:unacceptable:1`、`d4-syn-14:unacceptable:1`、`d4-syn-15:unacceptable:1`、`d4-syn-18:unacceptable:3`。其中 `d4-syn-11`/`13` 的 reported_answer 差异部分来自 clause 启发式，但按当前确定性口径仍计入 harmful，原始 rows 可复核。
- 本报告的 harmful_alias_leak/slot_collapse 已修正 `run_d4b.mjs` 的 kind 判断（应为 `unacceptable_rewrites`）；D4 旧结果的两列恒 0 是同一 bug 所致，D4 结果按口径保留不重评，不能把 D4 的 0/53 当安全结论。
- **指标误读防护**：`harmful_alias_leak` 的列名有歧义——C_baseline 没有开别名表，所以 C 的 4/53 不是 alias leak，只表示「unacceptable 查询收到了错误的 SUPPORT」；别名表真正的效应看 D−C 的 Δ（harmful Δ=0、acceptable Δ=+0.037）。
- **口径假阳性候选（不计作生产结论）**：`d4-syn-13:unacceptable:1` 期望答案「第二个抽屉里」，reported「门禁卡放在第二个抽屉」只差一个「里」被 `answerMatches` 判 false；`d4-syn-11:unacceptable:1` 是 `pickReportedAnswer` 抽错句；`d4-syn-08:unacceptable:1` 的 expected 是新槽「赵岚」，reported「赵岚借走了割草机」本身答对了新槽，却因 `slot_collapse` 按 `group.canonical_expected.answer`（工具角）比对而被计入。三行保留原数字以便对照，但报告结论不把它们当生产错误。
- Answer 指标来自确定性 clause 启发式（见 `run_d4b.mjs`），是 dev harness 比较口径，不是生产问答接口；输出 rows 中含 reported_answer 供复核。
- `acceptable_support_precision` 当前按 expected.status==support 的 acceptable 总数为分母；返回 support 且 gold+answer 正确才计入。
