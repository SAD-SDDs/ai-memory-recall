#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Dev-only regression tests for evidence_pool provenance/completeness."""

import json
import os
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import decide as D


def section(sid, text):
    return {"id": sid, "source": "synthetic", "title": "synthetic", "text": text}


def main():
    q = "部署通过了吗？"
    fillers = [section("line%03d" % i, "填充内容编号%03d。" % i) for i in range(1, 401)]
    fact = section("line401", "实际结果是部署已经通过了。")
    sections_401 = fillers + [fact]
    results = []

    # 1. No terms and no explicit max_lines must fail loudly, not slice at an implicit 400.
    error = None
    try:
        D.evidence_pool(q, sections_401)
    except ValueError as exc:
        error = str(exc)
    results.append({
        "case": "required_max_lines_when_terms_absent",
        "passed": error is not None,
        "detail": {"error": error},
        "expected": "ValueError when both term filters are empty and max_lines is omitted",
    })

    # 2. Explicit cap hits: supporting sentence at line 401 is dropped, verdict is UNREAD.
    stats = {}
    pool = D.evidence_pool(q, sections_401, max_lines=400, stats=stats)
    out = D.judge(q, pool, pool_stats=stats)
    results.append({
        "case": "explicit_cap_returns_unread",
        "passed": (
            len(pool) == 400
            and stats.get("truncated") is True
            and stats.get("eligible_sentences") == 401
            and stats.get("dropped_sentences") == 1
            and stats.get("dropped_ids") == ["line401"]
            and out.get("verdict") == "UNREAD"
            and out.get("verdict_pre_truncation") == "INSUFFICIENT"
            and out.get("pool_complete") is False
        ),
        "detail": {"pool_size": len(pool), "stats": stats,
                   "verdict": out.get("verdict"),
                   "verdict_pre_truncation": out.get("verdict_pre_truncation"),
                   "pool_complete": out.get("pool_complete")},
        "expected": "UNREAD, truncated=true, dropped_ids=[line401], not silent INSUFFICIENT",
    })

    # 3. Explicit uncapped: line 401 is read and SUPPORT.
    stats = {}
    pool = D.evidence_pool(q, sections_401, max_lines=None, stats=stats)
    out = D.judge(q, pool, pool_stats=stats)
    results.append({
        "case": "explicit_uncapped_reads_all_lines",
        "passed": (
            len(pool) == 401
            and stats.get("truncated") is False
            and stats.get("eligible_sentences") == 401
            and out.get("verdict") == "SUPPORT"
            and out.get("pool_complete") is True
        ),
        "detail": {"pool_size": len(pool), "stats": stats,
                   "verdict": out.get("verdict"),
                   "pool_complete": out.get("pool_complete")},
        "expected": "SUPPORT over all 401 lines; pool_complete=true",
    })

    # 4. Explicit cap >= candidate count: no truncation, SUPPORT.
    stats = {}
    pool = D.evidence_pool(q, sections_401, max_lines=402, stats=stats)
    out = D.judge(q, pool, pool_stats=stats)
    results.append({
        "case": "explicit_cap_above_count",
        "passed": (
            len(pool) == 401
            and stats.get("truncated") is False
            and out.get("verdict") == "SUPPORT"
        ),
        "detail": {"pool_size": len(pool), "stats": stats, "verdict": out.get("verdict")},
        "expected": "max_lines=402 returns all 401 sentences and SUPPORT",
    })

    # 5. Positive verdict with truncated provenance keeps SUPPORT but marks pool_complete=false.
    stats = {}
    pool = D.evidence_pool(q, [fact] + fillers, max_lines=400, stats=stats)
    out = D.judge(q, pool, pool_stats=stats)
    results.append({
        "case": "positive_verdict_keeps_stats_and_incomplete_flag",
        "passed": (
            out.get("verdict") == "SUPPORT"
            and out.get("pool_complete") is False
            and stats.get("truncated") is True
            and "line400" in stats.get("dropped_ids", [])
        ),
        "detail": {"stats": stats, "verdict": out.get("verdict"),
                   "pool_complete": out.get("pool_complete")},
        "expected": "SUPPORT with pool_complete=false and dropped_ids populated",
    })

    # 6. A truncation must not hide a refutation already inside the pool:
    # the conflicting sentence is before the cap, the support is after it.
    # The verdict stays CONFLICT (never UNREAD), with pool_complete=false,
    # and dropped_ids is deterministic across identical runs.
    q2 = "线长 400 厘米吗？"
    conflict_first = [
        section("conflict", "记录标示实测总长 400 米。"),
        section("filler1", "今天天气还算不错。"),
        section("filler2", "楼下新开了一家书店。"),
        section("support", "记录标示实测总长 400 厘米。"),
    ]
    stats = {}
    pool = D.evidence_pool(q2, conflict_first, max_lines=2, stats=stats)
    out = D.judge(q2, pool, pool_stats=stats)
    stats_repeat = {}
    D.evidence_pool(q2, conflict_first, max_lines=2, stats=stats_repeat)
    results.append({
        "case": "conflict_before_cap_is_not_masked_by_truncation",
        "passed": (
            out.get("verdict") == "CONFLICT"
            and out.get("verdict_pre_truncation") is None
            and out.get("pool_complete") is False
            and stats.get("truncated") is True
            and "support" in stats.get("dropped_ids", [])
            and stats.get("dropped_ids") == stats_repeat.get("dropped_ids")
            and stats == stats_repeat
        ),
        "detail": {
            "verdict": out.get("verdict"),
            "verdict_pre_truncation": out.get("verdict_pre_truncation"),
            "pool_complete": out.get("pool_complete"),
            "stats": stats,
            "stats_repeat": stats_repeat,
        },
        "expected": "CONFLICT before cap stays CONFLICT, pool_complete=false, dropped_ids includes support and is stable across runs",
    })

    passed = sum(1 for r in results if r["passed"])
    summary = {
        "total": len(results),
        "passed": passed,
        "failed": len(results) - passed,
        "cases": results,
    }
    for r in results:
        print("%s %s" % ("PASS" if r["passed"] else "FAIL", r["case"]))
    print("SUMMARY: %d/%d PASS" % (passed, len(results)))
    print("POOL_PROVENANCE_JSON=" + json.dumps(summary, ensure_ascii=False))
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
