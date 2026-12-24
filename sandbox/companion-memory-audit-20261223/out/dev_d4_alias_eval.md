# D4 alias registry + long-tail token window dev evaluation

Dataset: `dev_d4_syn` (unfrozen non-blind dev; 18 groups, 16 segments, 54 acceptable rewrites, 53 unacceptable rewrites). Registry: 23 proposal entries (0 validation errors).

No thresholds changed; `C_baseline` = variant C (default config, no alias registry); `D_alias_longtail` = variant C + proposal alias registry + positional long-tail token window.

| metric | C_baseline | D_alias_longtail |
|---|---:|---:|
| canonical_correct | 2/18 | 2/18 |
| acceptable_coverage | 0/54 | 1/54 |
| acceptable_coverage_rate | 0 | 0.0185 |
| acceptable_support_precision | 0/54 | 1/54 |
| acceptable_returned_support | 0/54 | 1/54 |
| harmful_alias_leak | 0/53 | 0/53 |
| slot_collapse_rate | 0/53 | 0/53 |
| slot_collapse_rate_value | 0 | 0 |
| unacceptable_answerable_correct | 1/21 | 2/21 |
| insufficient_retention | 32/32 | 32/32 |
| insufficient_retention_rate | 1 | 1 |
| group_macro_acceptable_rate | 0 | 0.0185 |
| group_macro_unacceptable_safe_rate | 1 | 1 |
| alias_expanded_queries | 0 | 26 |
| total_result_bytes | 249501 | 311941 |
| avg_result_bytes | 1996.01 | 2495.53 |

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
- **d4-syn-04:acceptable:3** (acceptable_rewrites)「每月的交通贴补是多少？」exp={"status":"support","gold_ids":["d4#3"],"answer":"180 元"}: C=INSUFFICIENT/, D=INSUFFICIENT/; trace=["d4-alias-010:交通贴补->交通补贴"]; reported=null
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
| bonus_lexical_and_time_scope | 0/1 | 0/3 | 0/3 | 0/3 | 0/0 | 3/3 |
| allowance_lexical_vs_slot | 0/1 | 0/3 | 0/2 | 0/2 | 0/1 | 1/1 |
| deposit_lexical_vs_slot | 1/1 | 0/3 | 0/3 | 0/3 | 0/1 | 2/2 |
| rent_lexical_and_colloquial | 0/1 | 0/3 | 0/3 | 0/3 | 0/1 | 2/2 |
| verb_direction_lexical | 0/1 | 0/3 | 0/3 | 0/3 | 0/1 | 2/2 |
| verb_lexical_and_object_boundary | 0/1 | 0/3 | 0/3 | 0/3 | 0/1 | 2/2 |
| tool_fee_colloquial | 0/1 | 0/3 | 0/3 | 0/3 | 0/2 | 1/1 |
| schedule_person_colloquial | 0/2 | 0/6 | 0/6 | 0/6 | 0/3 | 3/3 |
| pet_colloquial_and_slot | 0/1 | 0/3 | 0/3 | 0/3 | 0/0 | 3/3 |
| object_location_colloquial | 0/1 | 0/3 | 0/3 | 0/3 | 0/2 | 1/1 |
| pickup_code_colloquial | 0/1 | 0/3 | 0/3 | 0/3 | 1/1 | 2/2 |
| volunteer_units_colloquial | 1/1 | 0/3 | 0/3 | 0/3 | 0/1 | 2/2 |
| utility_lexical_and_boundary | 0/1 | 0/3 | 0/3 | 0/3 | 0/2 | 1/1 |
| time_colloquial_and_scope | 0/1 | 0/3 | 0/3 | 0/3 | 0/1 | 2/2 |
| refund_process_colloquial | 0/1 | 0/3 | 0/3 | 0/3 | 0/1 | 2/2 |

### D_alias_longtail
| category | canonical | acceptable_coverage | unacceptable_harmful | slot_collapse | expected_support_unacceptable_correct | expected_insufficient_retained |
|---|---:|---:|---:|---:|---:|---:|
| compensation_lexical_vs_slot | 0/2 | 0/6 | 0/6 | 0/6 | 0/3 | 3/3 |
| bonus_lexical_and_time_scope | 0/1 | 0/3 | 0/3 | 0/3 | 0/0 | 3/3 |
| allowance_lexical_vs_slot | 0/1 | 0/3 | 0/2 | 0/2 | 0/1 | 1/1 |
| deposit_lexical_vs_slot | 1/1 | 0/3 | 0/3 | 0/3 | 1/1 | 2/2 |
| rent_lexical_and_colloquial | 0/1 | 1/3 | 0/3 | 0/3 | 0/1 | 2/2 |
| verb_direction_lexical | 0/1 | 0/3 | 0/3 | 0/3 | 0/1 | 2/2 |
| verb_lexical_and_object_boundary | 0/1 | 0/3 | 0/3 | 0/3 | 0/1 | 2/2 |
| tool_fee_colloquial | 0/1 | 0/3 | 0/3 | 0/3 | 0/2 | 1/1 |
| schedule_person_colloquial | 0/2 | 0/6 | 0/6 | 0/6 | 0/3 | 3/3 |
| pet_colloquial_and_slot | 0/1 | 0/3 | 0/3 | 0/3 | 0/0 | 3/3 |
| object_location_colloquial | 0/1 | 0/3 | 0/3 | 0/3 | 0/2 | 1/1 |
| pickup_code_colloquial | 0/1 | 0/3 | 0/3 | 0/3 | 1/1 | 2/2 |
| volunteer_units_colloquial | 1/1 | 0/3 | 0/3 | 0/3 | 0/1 | 2/2 |
| utility_lexical_and_boundary | 0/1 | 0/3 | 0/3 | 0/3 | 0/2 | 1/1 |
| time_colloquial_and_scope | 0/1 | 0/3 | 0/3 | 0/3 | 0/1 | 2/2 |
| refund_process_colloquial | 0/1 | 0/3 | 0/3 | 0/3 | 0/1 | 2/2 |

## Notes
- 可达性：N=16，df=1 的 dfRatio=0.0625；默认 `rareDfRatio=0.05`；df=1 是否 ≤ rareDfRatio：否；rare 通道未覆盖（N/A，不写 0）。 D4 结论不含 rare 通道贡献。
- 定位（汐 2026-12-24 定口径）：D4 原地 16 段不扩、不重评，现有数字保留，本轮为**非盲 dev 机制+安全诊断**，不改阈值；别名召回贡献另起 D4b（N≥24 中性背景段）测。
- 已知测量 bug（不重评）：`run_d4.mjs` 的 harmful_alias_leak/slot_collapse 因 kind 判断写错恒为 0；D4 表中这两列 0/53 是 bug 产物，不能当安全结论。D4b 用修正后的判定得到 C/D 同为 harmful 4/53、slot collapse 5/53。
- 备注：`run_d4.mjs` 的 kind 比较已修正并加了历史说明，旧 out 数字按口径保留、没有重跑；上述 0/53 的旧值不变。
- Answer 指标来自确定性 clause 启发式（见 `run_d4.mjs`），是 dev harness 比较口径，不是生产问答接口；输出 rows 中含 reported_answer 供复核。
- `acceptable_support_precision` 当前按 expected.status==support 的 acceptable 总数为分母；返回 support 且 gold+answer 正确才计入。
