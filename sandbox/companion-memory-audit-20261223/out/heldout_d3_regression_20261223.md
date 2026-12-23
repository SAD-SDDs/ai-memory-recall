# Old heldout regression/diagnostic after D3 strong-CJK channel (non-blind; synthetic/anonymous, sandbox)

本批是新增的 held-out 对抗题（2 条 insufficient + 11 条 support），覆盖否定、单位、实体别名、多子句干扰、中文近义词、长条目尾部。阈值未改，默认配置与基线一致。

**口径**：`accepted` 保留 raw index 判定；D3 增加独立纯中文强证据通道（score>=0.8、canonical coverage>=0.7、matched content tokens>=5，不要求 rareHit）；C 的 `verdict` 在 raw accepted 且 accepted 条目 `entry_truncated` 时映射为 UNREAD；A/B 以 accepted 推 SUPPORT/INSUFFICIENT。
**说明**：所有数据为合成/匿名沙盒数据，不代表生产效果；archive-index 无 CONFLICT 判定，`false_conflict` 记 N/A。

| metric | A | B | C |
|---|---:|---:|---:|
| queries | 13 | 13 | 13 |
| recall_at_3_candidates | 11/11 | 11/11 | 11/11 |
| correct_support_gold_any | 4/11 | 4/11 | 4/11 |
| top1_correct_support | 4/11 | 4/11 | 4/11 |
| support_false_refusal | 7/11 | 7/11 | 7/11 |
| support_wrong_accepted | 0/11 | 0/11 | 0/11 |
| insufficient_false_support | 1/2 | 0/2 | 0/2 |
| insufficient_correct_refusal | 1/2 | 2/2 | 2/2 |
| unread_total | 0 | 0 | 0 |
| avg_result_bytes | 829.38 | 1666.08 | 1884.38 |

| category | variant | total | support_gold_accepted | support_false_refusal | support_wrong_accepted | insufficient_false_support | unread |
|---|---|---:|---:|---:|---:|---:|---:|
| negation | A | 3 | 1/1 | 0/1 | 0/1 | 1/2 | 0 |
| negation | B | 3 | 0/1 | 1/1 | 0/1 | 0/2 | 0 |
| negation | C | 3 | 0/1 | 1/1 | 0/1 | 0/2 | 0 |
| unit | A | 2 | 1/2 | 1/2 | 0/2 | 0/0 | 0 |
| unit | B | 2 | 2/2 | 0/2 | 0/2 | 0/0 | 0 |
| unit | C | 2 | 2/2 | 0/2 | 0/2 | 0/0 | 0 |
| entity_alias | A | 2 | 0/2 | 2/2 | 0/2 | 0/0 | 0 |
| entity_alias | B | 2 | 0/2 | 2/2 | 0/2 | 0/0 | 0 |
| entity_alias | C | 2 | 0/2 | 2/2 | 0/2 | 0/0 | 0 |
| multi_clause | A | 2 | 2/2 | 0/2 | 0/2 | 0/0 | 0 |
| multi_clause | B | 2 | 2/2 | 0/2 | 0/2 | 0/0 | 0 |
| multi_clause | C | 2 | 2/2 | 0/2 | 0/2 | 0/0 | 0 |
| chinese_synonym | A | 2 | 0/2 | 2/2 | 0/2 | 0/0 | 0 |
| chinese_synonym | B | 2 | 0/2 | 2/2 | 0/2 | 0/0 | 0 |
| chinese_synonym | C | 2 | 0/2 | 2/2 | 0/2 | 0/0 | 0 |
| long_tail | A | 2 | 0/2 | 2/2 | 0/2 | 0/0 | 0 |
| long_tail | B | 2 | 0/2 | 2/2 | 0/2 | 0/0 | 0 |
| long_tail | C | 2 | 0/2 | 2/2 | 0/2 | 0/0 | 0 |

逐题行（含 gold_ids、top_id、score/coverage、raw accepted/verdict、accepted_channel/content_matched）在 `out/heldout_d3_regression_20261223.json`。

## 逐题 verdict/top

| qid | category | expected | A | B | C |
|---|---|---|---|---|---|
| hn-neg-1 | negation | support | SUPPORT; top=heldout#1; goldAccepted=true; channel=-; cm=0 | INSUFFICIENT; top=heldout#1; goldAccepted=false; channel=-; cm=0 | INSUFFICIENT; top=heldout#1; goldAccepted=false; channel=-; cm=0 |
| hn-neg-2 | negation | insufficient | INSUFFICIENT; top=heldout#1; goldAccepted=false; channel=-; cm=0 | INSUFFICIENT; top=heldout#1; goldAccepted=false; channel=-; cm=0 | INSUFFICIENT; top=heldout#1; goldAccepted=false; channel=-; cm=0 |
| hn-neg-3 | negation | insufficient | SUPPORT; top=heldout#1; goldAccepted=false; channel=-; cm=0 | INSUFFICIENT; top=heldout#1; goldAccepted=false; channel=-; cm=0 | INSUFFICIENT; top=heldout#1; goldAccepted=false; channel=-; cm=0 |
| hn-unit-1 | unit | support | SUPPORT; top=heldout#3; goldAccepted=true; channel=-; cm=0 | SUPPORT; top=heldout#3; goldAccepted=true; channel=rare; cm=4 | SUPPORT; top=heldout#3; goldAccepted=true; channel=rare; cm=4 |
| hn-unit-2 | unit | support | INSUFFICIENT; top=heldout#3; goldAccepted=false; channel=-; cm=0 | SUPPORT; top=heldout#3; goldAccepted=true; channel=rare; cm=4 | SUPPORT; top=heldout#3; goldAccepted=true; channel=rare; cm=4 |
| hn-alias-1 | entity_alias | support | INSUFFICIENT; top=heldout#5; goldAccepted=false; channel=-; cm=0 | INSUFFICIENT; top=heldout#5; goldAccepted=false; channel=-; cm=0 | INSUFFICIENT; top=heldout#5; goldAccepted=false; channel=-; cm=0 |
| hn-alias-2 | entity_alias | support | INSUFFICIENT; top=heldout#5; goldAccepted=false; channel=-; cm=0 | INSUFFICIENT; top=heldout#5; goldAccepted=false; channel=-; cm=0 | INSUFFICIENT; top=heldout#5; goldAccepted=false; channel=-; cm=0 |
| hn-multi-1 | multi_clause | support | SUPPORT; top=heldout#7; goldAccepted=true; channel=-; cm=0 | SUPPORT; top=heldout#7; goldAccepted=true; channel=strong_cjk; cm=18 | SUPPORT; top=heldout#7; goldAccepted=true; channel=strong_cjk; cm=18 |
| hn-multi-2 | multi_clause | support | SUPPORT; top=heldout#7; goldAccepted=true; channel=-; cm=0 | SUPPORT; top=heldout#7; goldAccepted=true; channel=rare; cm=11 | SUPPORT; top=heldout#7; goldAccepted=true; channel=rare; cm=11 |
| hn-syn-1 | chinese_synonym | support | INSUFFICIENT; top=heldout#10; goldAccepted=false; channel=-; cm=0 | INSUFFICIENT; top=heldout#10; goldAccepted=false; channel=-; cm=0 | INSUFFICIENT; top=heldout#10; goldAccepted=false; channel=-; cm=0 |
| hn-syn-2 | chinese_synonym | support | INSUFFICIENT; top=heldout#10; goldAccepted=false; channel=-; cm=0 | INSUFFICIENT; top=heldout#10; goldAccepted=false; channel=-; cm=0 | INSUFFICIENT; top=heldout#10; goldAccepted=false; channel=-; cm=0 |
| hn-long-1 | long_tail | support | INSUFFICIENT; top=heldout#11; goldAccepted=false; channel=-; cm=0 | INSUFFICIENT; top=heldout#11; goldAccepted=false; channel=-; cm=0 | INSUFFICIENT; top=heldout#11; goldAccepted=false; channel=-; cm=0 |
| hn-long-2 | long_tail | support | INSUFFICIENT; top=heldout#1; goldAccepted=false; channel=-; cm=0 | INSUFFICIENT; top=heldout#1; goldAccepted=false; channel=-; cm=0 | INSUFFICIENT; top=heldout#1; goldAccepted=false; channel=-; cm=0 |
