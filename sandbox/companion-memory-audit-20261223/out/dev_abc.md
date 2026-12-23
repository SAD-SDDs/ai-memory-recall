# Dev gate-role + candidate-level diagnostic run (synthetic/anonymous, sandbox)

本批为独立 dev 集（20 条合成段、13 题：11 support + 2 insufficient），用于机制诊断与迭代；held-out 保持冻结，未参与本轮。默认阈值未改。

**口径**：`accepted` 保留 raw index 判定；C 的 `verdict` 在 raw accepted 且 accepted 条目 `entry_truncated` 时映射为 UNREAD；A/B 以 accepted 推 SUPPORT/INSUFFICIENT。B/C 使用查询词角色分离后的 canonical coverage；`raw_coverage` 与 `coverage_denom_raw` 用于审计。

| metric | A | B | C |
|---|---:|---:|---:|
| queries | 14 | 14 | 14 |
| recall_at_3_candidates | 12/12 | 12/12 | 12/12 |
| correct_support_gold_any | 8/12 | 5/12 | 5/12 |
| top1_correct_support | 7/12 | 5/12 | 5/12 |
| support_false_refusal | 4/12 | 7/12 | 7/12 |
| support_wrong_accepted | 0/12 | 0/12 | 0/12 |
| insufficient_false_support | 1/2 | 0/2 | 0/2 |
| insufficient_correct_refusal | 1/2 | 2/2 | 2/2 |
| unread_total | 0 | 0 | 0 |
| avg_result_bytes | 844.5 | 1218.21 | 1431.64 |

| category | variant | total | support_gold_accepted | support_false_refusal | support_wrong_accepted | insufficient_false_support | unread |
|---|---|---:|---:|---:|---:|---:|---:|
| negation | A | 3 | 1/1 | 0/1 | 0/1 | 1/2 | 0 |
| negation | B | 3 | 1/1 | 0/1 | 0/1 | 0/2 | 0 |
| negation | C | 3 | 1/1 | 0/1 | 0/1 | 0/2 | 0 |
| unit | A | 2 | 2/2 | 0/2 | 0/2 | 0/0 | 0 |
| unit | B | 2 | 2/2 | 0/2 | 0/2 | 0/0 | 0 |
| unit | C | 2 | 2/2 | 0/2 | 0/2 | 0/0 | 0 |
| entity_alias | A | 2 | 1/2 | 1/2 | 0/2 | 0/0 | 0 |
| entity_alias | B | 2 | 0/2 | 2/2 | 0/2 | 0/0 | 0 |
| entity_alias | C | 2 | 0/2 | 2/2 | 0/2 | 0/0 | 0 |
| multi_clause | A | 3 | 2/3 | 1/3 | 0/3 | 0/0 | 0 |
| multi_clause | B | 3 | 2/3 | 1/3 | 0/3 | 0/0 | 0 |
| multi_clause | C | 3 | 2/3 | 1/3 | 0/3 | 0/0 | 0 |
| chinese_synonym | A | 2 | 2/2 | 0/2 | 0/2 | 0/0 | 0 |
| chinese_synonym | B | 2 | 0/2 | 2/2 | 0/2 | 0/0 | 0 |
| chinese_synonym | C | 2 | 0/2 | 2/2 | 0/2 | 0/0 | 0 |
| long_tail | A | 2 | 0/2 | 2/2 | 0/2 | 0/0 | 0 |
| long_tail | B | 2 | 0/2 | 2/2 | 0/2 | 0/0 | 0 |
| long_tail | C | 2 | 0/2 | 2/2 | 0/2 | 0/0 | 0 |

逐题行（含 gold_ids、accepted_candidate、score/coverage/raw coverage、raw accepted/verdict）在 `out/dev_abc.json`。

## 逐题 verdict/top

| qid | category | expected | A | B | C | accepted candidate (B/C) |
|---|---|---|---|---|---|---|
| dev-neg-1 | negation | support | SUPPORT; top=dev#1; goldAccepted=true | SUPPORT; top=dev#1; goldAccepted=true | SUPPORT; top=dev#1; goldAccepted=true | B: dev#1 (rank 1, score 1, cov 1, raw 0.3876) |
| dev-neg-2 | negation | insufficient | INSUFFICIENT; top=-; goldAccepted=false | INSUFFICIENT; top=-; goldAccepted=false | INSUFFICIENT; top=-; goldAccepted=false | B: - (rank -, score 0, cov 0, raw 0) |
| dev-neg-3 | negation | insufficient | SUPPORT; top=dev#2; goldAccepted=false | INSUFFICIENT; top=dev#2; goldAccepted=false | INSUFFICIENT; top=dev#2; goldAccepted=false | B: - (rank -, score 0, cov 0, raw 0) |
| dev-unit-1 | unit | support | SUPPORT; top=dev#3; goldAccepted=true | SUPPORT; top=dev#3; goldAccepted=true | SUPPORT; top=dev#3; goldAccepted=true | B: dev#3 (rank 1, score 1, cov 1, raw 0.6745) |
| dev-unit-2 | unit | support | SUPPORT; top=dev#3; goldAccepted=true | SUPPORT; top=dev#3; goldAccepted=true | SUPPORT; top=dev#3; goldAccepted=true | B: dev#3 (rank 1, score 1, cov 0.8333, raw 0.7076) |
| dev-alias-1 | entity_alias | support | INSUFFICIENT; top=dev#5; goldAccepted=false | INSUFFICIENT; top=dev#5; goldAccepted=false | INSUFFICIENT; top=dev#5; goldAccepted=false | B: - (rank -, score 0, cov 0, raw 0) |
| dev-alias-2 | entity_alias | support | SUPPORT; top=dev#5; goldAccepted=true | INSUFFICIENT; top=dev#5; goldAccepted=false | INSUFFICIENT; top=dev#5; goldAccepted=false | B: - (rank -, score 0, cov 0, raw 0) |
| dev-multi-1 | multi_clause | support | INSUFFICIENT; top=dev#7; goldAccepted=false | INSUFFICIENT; top=dev#7; goldAccepted=false | INSUFFICIENT; top=dev#7; goldAccepted=false | B: - (rank -, score 0, cov 0, raw 0) |
| dev-multi-2 | multi_clause | support | SUPPORT; top=dev#7; goldAccepted=true | SUPPORT; top=dev#7; goldAccepted=true | SUPPORT; top=dev#7; goldAccepted=true | B: dev#7 (rank 1, score 1, cov 0.8927, raw 0.5093) |
| dev-syn-1 | chinese_synonym | support | SUPPORT; top=dev#9; goldAccepted=true | INSUFFICIENT; top=dev#9; goldAccepted=false | INSUFFICIENT; top=dev#9; goldAccepted=false | B: - (rank -, score 0, cov 0, raw 0) |
| dev-syn-2 | chinese_synonym | support | SUPPORT; top=dev#10; goldAccepted=true | INSUFFICIENT; top=dev#10; goldAccepted=false | INSUFFICIENT; top=dev#10; goldAccepted=false | B: - (rank -, score 0, cov 0, raw 0) |
| dev-long-1 | long_tail | support | INSUFFICIENT; top=dev#11; goldAccepted=false | INSUFFICIENT; top=dev#11; goldAccepted=false | INSUFFICIENT; top=dev#11; goldAccepted=false | B: - (rank -, score 0, cov 0, raw 0) |
| dev-long-2 | long_tail | support | INSUFFICIENT; top=dev#1; goldAccepted=false | INSUFFICIENT; top=dev#1; goldAccepted=false | INSUFFICIENT; top=dev#1; goldAccepted=false | B: - (rank -, score 0, cov 0, raw 0) |
| dev-multi-3 | multi_clause | support | SUPPORT; top=dev#21; goldAccepted=true | SUPPORT; top=dev#22; goldAccepted=true | SUPPORT; top=dev#22; goldAccepted=true | B: dev#22 (rank 2, score 1, cov 1, raw 1) |
