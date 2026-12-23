#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Synthetic metamorphic diagnostics for evidence gates and pool statistics.

Five small cases exercise:
  1. negation invariance (a negated SUPPORT candidate must not stay SUPPORT)
  2. unit-token mismatch (same number, wrong unit must not be SUPPORT)
  3. insertion invariance below the pool cap
  4. insertion invariance with irrelevant sentences beyond the pool cap
  5. pool completeness when a relevant sentence sits after the cap

Case 5 verifies the fail-loud contract: a supporting sentence dropped by the cap
must not make the verdict silently INSUFFICIENT; it becomes UNREAD and reports
the dropped fact id and the machine-readable cause. Cases 4 and 5 also check the
paired pre/post truncation fields. The script prints per-case PASS/FAIL plus a
JSON block containing every pool's stats.
"""

import json
import os
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import decide as D


def section(sid, text):
    return {"id": sid, "source": "synthetic", "title": "synthetic", "text": text}


def run_pool(question, sections, max_lines):
    stats = {}
    pool = D.evidence_pool(question, sections, max_lines=max_lines, stats=stats)
    out = D.judge(question, pool, pool_stats=stats)
    return {
        "verdict": out.get("verdict"),
        "verdict_pre_truncation": out.get("verdict_pre_truncation"),
        "verdict_post_truncation": out.get("verdict_post_truncation"),
        "verdict_unread_cause": out.get("verdict_unread_cause"),
        "pool_complete": out.get("pool_complete"),
        "pool_ids": [item.get("id") for item in pool],
        "pool_stats": stats,
        "pool_stats_in_verdict": out.get("pool_stats") == stats,
    }


def main():
    results = []

    # 1. Negation invariance: positive -> SUPPORT, negated -> CONFLICT/INSUFFICIENT.
    q = "部署通过了吗？"
    pos = run_pool(q, [section("pos", "部署已经通过了。")], 400)
    neg = run_pool(q, [section("neg", "部署没有通过。")], 400)
    results.append({
        "case": "negation_invariance",
        "passed": pos["verdict"] == "SUPPORT" and neg["verdict"] in ("CONFLICT", "INSUFFICIENT"),
        "runs": {"positive": pos, "negated": neg},
        "expected": "positive=SUPPORT; negated in {CONFLICT, INSUFFICIENT}",
    })

    # 2. Unit-token mismatch: same number, different unit must not be SUPPORT.
    unit_fact = [section("unit", "记录标示实测总长 400 米。")]
    unit_ok = run_pool("线长 400 米吗？", unit_fact, 400)
    unit_bad = run_pool("线长 400 厘米吗？", unit_fact, 400)
    results.append({
        "case": "unit_token_conflict",
        "passed": unit_ok["verdict"] == "SUPPORT" and unit_bad["verdict"] == "CONFLICT",
        "runs": {"same_unit": unit_ok, "wrong_unit": unit_bad},
        "expected": "same_unit=SUPPORT; wrong_unit=CONFLICT",
    })

    # 3. Insertion invariance below the cap: appended irrelevant sentence does not change verdict.
    fact = section("fact", "部署已经通过了。")
    filler = section("filler1", "今天天气还算不错。")
    base = run_pool("部署通过了吗？", [fact], 5)
    below = run_pool("部署通过了吗？", [fact, filler], 5)
    results.append({
        "case": "insertion_invariance_below_cap",
        "passed": base["verdict"] == "SUPPORT" and below["verdict"] == base["verdict"]
        and below["pool_stats"]["pool_size"] == 2
        and below["pool_stats"]["cap_hit"] is False
        and below["pool_stats"]["dropped_sentences"] == 0
        and below["verdict_pre_truncation"] == "SUPPORT"
        and below["verdict_post_truncation"] == "SUPPORT"
        and below["verdict_unread_cause"] is None,
        "runs": {"baseline": base, "with_filler": below},
        "expected": "baseline=SUPPORT; with_filler=SUPPORT; no truncation",
    })

    # 4. Insertion invariance beyond the cap: irrelevant sentences appended after a relevant one.
    fillers = [section("filler1", "今天天气还算不错。"),
               section("filler2", "楼下新开了一家书店。"),
               section("filler3", "晚饭吃的是青菜面。")]
    beyond = run_pool("部署通过了吗？", [fact] + fillers, 2)
    results.append({
        "case": "insertion_invariance_beyond_cap",
        "passed": base["verdict"] == "SUPPORT" and beyond["verdict"] == "SUPPORT"
        and beyond["pool_stats"]["pool_size"] == 2
        and beyond["pool_stats"]["truncated"] is True
        and beyond["pool_complete"] is False
        and beyond["verdict_pre_truncation"] == "SUPPORT"
        and beyond["verdict_post_truncation"] == "SUPPORT"
        and beyond["verdict_unread_cause"] is None
        and "filler3" in beyond["pool_stats"]["dropped_ids"],
        "runs": {"baseline": base, "with_fillers_after_fact": beyond},
        "expected": "SUPPORT unchanged; cap stats report dropped filler ids",
    })

    # 5. Pool completeness: a relevant sentence placed after fillers beyond cap is dropped.
    fillers_before_fact = [
        section("filler1", "今天天气还算不错。"),
        section("filler2", "楼下新开了一家书店。"),
        section("filler3", "晚饭吃的是青菜面。"),
        fact,
    ]
    after_cap = run_pool("部署通过了吗？", fillers_before_fact, 2)
    results.append({
        "case": "pool_completeness_fact_after_cap",
        "passed": after_cap["verdict"] == "UNREAD"
        and after_cap["verdict_pre_truncation"] == "INSUFFICIENT"
        and after_cap["verdict_post_truncation"] == "UNREAD"
        and after_cap["verdict_unread_cause"] == "evidence_pool_truncated"
        and after_cap["pool_complete"] is False
        and after_cap["pool_stats"]["truncated"] is True
        and "fact" in after_cap["pool_stats"]["dropped_ids"],
        "runs": {"baseline": base, "fillers_before_fact": after_cap},
        "expected": "SUPPORT baseline -> truncated pool must be UNREAD (not INSUFFICIENT); dropped_ids reports fact",
    })

    passed = sum(1 for r in results if r["passed"])
    summary = {
        "total": len(results),
        "passed": passed,
        "failed": len(results) - passed,
        "cases": results,
    }
    for r in results:
        mark = "PASS" if r["passed"] else "FAIL"
        verdicts = {k: v["verdict"] for k, v in r["runs"].items()}
        print("%s %s  verdicts=%s" % (mark, r["case"], json.dumps(verdicts, ensure_ascii=False)))
    print("SUMMARY: %d/%d PASS" % (passed, len(results)))
    print("METAMORPHIC_JSON=" + json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    main()
