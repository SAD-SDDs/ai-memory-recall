# Synthetic ABC baseline (A=baseline, B=coverage+rareHit fix, C=B+provenance markers)

Synthetic/anonymous only. Thresholds unchanged: minScore=0.32, minCoverage=0.35, maxDfRatio=0.35, rareDfRatio=0.05, maxEntryTokens=600, maxEntries=50000.
Verdict: raw accepted -> SUPPORT; raw accepted but C top item `entry_truncated` -> UNREAD; otherwise INSUFFICIENT. `false_conflict` is N/A (archive-index has no conflict verdict).

| metric | A | B | C |
|---|---:|---:|---:|
| recall_at_3 | 10/10 | 10/10 | 10/10 |
| correct_support /10 | 10/10 | 10/10 | 9/10 |
| false_support /10 | 6/10 | 0/10 | 0/10 |
| raw_false_support /10 | 6/10 | 0/10 | 0/10 |
| false_conflict | 0 | 0 | 0 |
| correct_refusal /10 | 4/10 | 10/10 | 10/10 |
| UNREAD | 0 | 0 | 1 |
| false_refusal (support) | 0/10 | 0/10 | 0/10 |
| avg_result_bytes | 1051.85 | 944.05 | 1076.35 |
| avg_items | 1.7 | 1.2 | 1.2 |
| avg_candidates | 2.4 | 2.4 | 2.4 |
| avg_excerpt_chars | 267.2 | 231.95 | 231.95 |

| index stat | A | B | C |
|---|---:|---:|---:|
| entries | 20 | 20 | 20 |
| distinctTokens | 670 | 670 | 670 |
| postings | 742 | 742 | 742 |
| avgTokensPerEntry | 67 | 67 | 67 |
| entry_truncated_count | N/A | N/A | 2 |
| dropped_entries | N/A | N/A | 0 |
| degraded | N/A | N/A | N/A |

Per-query rows are in `out/abc_baseline.json` (including trap labels and raw accepted/verdict).
