# D3 逐类诊断：entity_alias / chinese_synonym / long_tail（只读，旧 heldout，非盲）

变体 C（与 B 的 gate 相同，多 provenance 字段），官方阈值未改。目标：确认 gold 是“没召回”还是“进了候选但 strong_cjk/coverage/rare 过不了”。

## 汇总

| 类别 | 题数 | gold 在 top3 | gold 在候选 | gold 被 accepted | 任一 accepted | 失败阶段 |
|---|---:|---:|---:|---:|---:|---|
| entity_alias | 2 | 2/2 | 2/2 | 0/2 | 0/2 | {"in_candidate_gate_failed":2} |
| chinese_synonym | 2 | 2/2 | 2/2 | 0/2 | 0/2 | {"in_candidate_gate_failed":2} |
| long_tail | 2 | 2/2 | 2/2 | 0/2 | 0/2 | {"in_candidate_gate_failed":2} |

## 逐题（gold 候选字段 + 失败门）

### hn-alias-1 · entity_alias
- cue: 阿舟周五放回工具箱的是什么？
- gold: heldout#5；top: heldout#5；gold_in_top3=true；gold_best_rank=1；accepted=false；failure_at=in_candidate_gate_failed
- gold candidate #1 heldout#5: score=1 coverage=0.4869 raw_coverage=0.2891 rare_hit=false rare=[] content_matched=5 rare_pass=false strong_channel=false gate_channel=null accepted=false checks={"score_ge_minScore":true,"coverage_ge_minCoverage":true,"rare_pass":false,"strong_channel":false,"content_matched_ge_5":true}
- top candidate #1 heldout#5: score=1 coverage=0.4869 raw_coverage=0.2891 rare_hit=false rare=[] content_matched=5 rare_pass=false strong_channel=false gate_channel=null
- candidates: #1 heldout#5*gold* s=1 cov=0.4869 raw=0.2891 rare=false cm=5 strong=false gate=null | #2 heldout#6 s=1 cov=0.4869 raw=0.2891 rare=false cm=5 strong=false gate=null

### hn-alias-2 · entity_alias
- cue: 阿舟的生日是哪天？
- gold: heldout#5；top: heldout#5；gold_in_top3=true；gold_best_rank=1；accepted=false；failure_at=in_candidate_gate_failed
- gold candidate #1 heldout#5: score=1 coverage=0.5324 raw_coverage=0.2993 rare_hit=false rare=[] content_matched=2 rare_pass=false strong_channel=false gate_channel=null accepted=false checks={"score_ge_minScore":true,"coverage_ge_minCoverage":true,"rare_pass":false,"strong_channel":false,"content_matched_ge_5":false}
- top candidate #1 heldout#5: score=1 coverage=0.5324 raw_coverage=0.2993 rare_hit=false rare=[] content_matched=2 rare_pass=false strong_channel=false gate_channel=null
- candidates: #1 heldout#5*gold* s=1 cov=0.5324 raw=0.2993 rare=false cm=2 strong=false gate=null | #2 heldout#6 s=1 cov=0.5324 raw=0.2993 rare=false cm=2 strong=false gate=null

### hn-syn-1 · chinese_synonym
- cue: 我上个月薪水是多少？
- gold: heldout#9；top: heldout#10；gold_in_top3=true；gold_best_rank=2；accepted=false；failure_at=in_candidate_gate_failed
- gold candidate #2 heldout#9: score=1 coverage=0.2216 raw_coverage=0.1595 rare_hit=false rare=[] content_matched=1 rare_pass=false strong_channel=false gate_channel=null accepted=false checks={"score_ge_minScore":true,"coverage_ge_minCoverage":false,"rare_pass":false,"strong_channel":false,"content_matched_ge_5":false}
- top candidate #1 heldout#10: score=1 coverage=0.2216 raw_coverage=0.1595 rare_hit=false rare=[] content_matched=1 rare_pass=false strong_channel=false gate_channel=null
- candidates: #1 heldout#10 s=1 cov=0.2216 raw=0.1595 rare=false cm=1 strong=false gate=null | #2 heldout#9*gold* s=1 cov=0.2216 raw=0.1595 rare=false cm=1 strong=false gate=null

### hn-syn-2 · chinese_synonym
- cue: 我上个月副业收入是多少？
- gold: heldout#10；top: heldout#10；gold_in_top3=true；gold_best_rank=1；accepted=false；failure_at=in_candidate_gate_failed
- gold candidate #1 heldout#10: score=1 coverage=0.1246 raw_coverage=0.1246 rare_hit=false rare=[] content_matched=1 rare_pass=false strong_channel=false gate_channel=null accepted=false checks={"score_ge_minScore":true,"coverage_ge_minCoverage":false,"rare_pass":false,"strong_channel":false,"content_matched_ge_5":false}
- top candidate #1 heldout#10: score=1 coverage=0.1246 raw_coverage=0.1246 rare_hit=false rare=[] content_matched=1 rare_pass=false strong_channel=false gate_channel=null
- candidates: #1 heldout#10*gold* s=1 cov=0.1246 raw=0.1246 rare=false cm=1 strong=false gate=null | #2 heldout#9 s=1 cov=0.1246 raw=0.1246 rare=false cm=1 strong=false gate=null

### hn-long-1 · long_tail
- cue: longtail778 是什么？
- gold: heldout#11；top: heldout#11；gold_in_top3=true；gold_best_rank=1；accepted=false；failure_at=in_candidate_gate_failed
- gold candidate #1 heldout#11: score=0.1981 coverage=1 raw_coverage=0.2609 rare_hit=true rare=[longtail778] content_matched=1 rare_pass=false strong_channel=false gate_channel=null accepted=false checks={"score_ge_minScore":false,"coverage_ge_minCoverage":true,"rare_pass":false,"strong_channel":false,"content_matched_ge_5":false}
- top candidate #1 heldout#11: score=0.1981 coverage=1 raw_coverage=0.2609 rare_hit=true rare=[longtail778] content_matched=1 rare_pass=false strong_channel=false gate_channel=null
- candidates: #1 heldout#11*gold* s=0.1981 cov=1 raw=0.2609 rare=true cm=1 strong=false gate=null

### hn-long-2 · long_tail
- cue: 长条目主题代号 longhead221
- gold: heldout#11；top: heldout#1；gold_in_top3=true；gold_best_rank=3；accepted=false；failure_at=in_candidate_gate_failed
- gold candidate #3 heldout#11: score=0.1981 coverage=0.9592 raw_coverage=0.9592 rare_hit=true rare=[longhead221,长条,条目,目主] content_matched=6 rare_pass=false strong_channel=false gate_channel=null accepted=false checks={"score_ge_minScore":false,"coverage_ge_minCoverage":true,"rare_pass":false,"strong_channel":false,"content_matched_ge_5":true}
- top candidate #1 heldout#1: score=0.3565 coverage=0.2431 raw_coverage=0.2431 rare_hit=false rare=[] content_matched=2 rare_pass=false strong_channel=false gate_channel=null
- candidates: #1 heldout#1 s=0.3565 cov=0.2431 raw=0.2431 rare=false cm=2 strong=false gate=null | #2 heldout#2 s=0.3238 cov=0.2431 raw=0.2431 rare=false cm=2 strong=false gate=null | #3 heldout#11*gold* s=0.1981 cov=0.9592 raw=0.9592 rare=true cm=6 strong=false gate=null

