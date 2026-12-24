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
import eval_three as E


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
            and out.get("verdict_post_truncation") == "UNREAD"
            and out.get("verdict_unread_cause") == "evidence_pool_truncated"
            and out.get("pool_complete") is False
        ),
        "detail": {"pool_size": len(pool), "stats": stats,
                   "verdict": out.get("verdict"),
                   "verdict_pre_truncation": out.get("verdict_pre_truncation"),
                   "verdict_post_truncation": out.get("verdict_post_truncation"),
                   "verdict_unread_cause": out.get("verdict_unread_cause"),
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
            and stats.get("max_lines") == D.EVIDENCE_POOL_HARD_MAX_LINES
            and stats.get("max_lines_requested") is None
            and stats.get("hard_cap_applied") is True
            and stats.get("dropped_sentence_ranges") == []
            and out.get("verdict") == "SUPPORT"
            and out.get("verdict_pre_truncation") == "SUPPORT"
            and out.get("verdict_post_truncation") == "SUPPORT"
            and out.get("verdict_unread_cause") is None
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
            and out.get("verdict_pre_truncation") == "CONFLICT"
            and out.get("verdict_post_truncation") == "CONFLICT"
            and out.get("verdict_unread_cause") is None
            and out.get("pool_complete") is False
            and stats.get("truncated") is True
            and "support" in stats.get("dropped_ids", [])
            and stats.get("dropped_ids") == stats_repeat.get("dropped_ids")
            and isinstance(stats.get("dropped_ids_digest"), str)
            and len(stats.get("dropped_ids_digest")) == 16
            and stats.get("dropped_ids_digest") == stats_repeat.get("dropped_ids_digest")
            and stats == stats_repeat
        ),
        "detail": {
            "verdict": out.get("verdict"),
            "verdict_pre_truncation": out.get("verdict_pre_truncation"),
            "verdict_post_truncation": out.get("verdict_post_truncation"),
            "verdict_unread_cause": out.get("verdict_unread_cause"),
            "pool_complete": out.get("pool_complete"),
            "stats": stats,
            "stats_repeat": stats_repeat,
        },
        "expected": "CONFLICT before cap stays CONFLICT (paired pre/post equal, cause null), pool_complete=false, dropped_ids and digest are stable across runs",
    })

    # 7. Cap boundary, included side: a conflict sitting exactly at the
    # max_lines-th eligible sentence is still inside the pool.
    boundary_sections = [
        section("filler1", "今天天气还算不错。"),
        section("atcap", "记录标示实测总长 400 米。"),
        section("pastcap", "记录标示实测总长 400 厘米。"),
    ]
    stats = {}
    pool = D.evidence_pool(q2, boundary_sections, max_lines=2, stats=stats)
    out = D.judge(q2, pool, pool_stats=stats)
    results.append({
        "case": "conflict_at_cap_is_included",
        "passed": (
            [item["id"] for item in pool] == ["filler1", "atcap"]
            and len(pool) == 2
            and stats.get("eligible_sentences") == 3
            and stats.get("truncated") is True
            and stats.get("dropped_ids") == ["pastcap"]
            and stats.get("dropped_ids_digest") is not None
            and out.get("verdict") == "CONFLICT"
            and out.get("verdict_pre_truncation") == "CONFLICT"
            and out.get("verdict_post_truncation") == "CONFLICT"
            and out.get("verdict_unread_cause") is None
            and out.get("pool_complete") is False
        ),
        "detail": {"pool_ids": [item["id"] for item in pool], "stats": stats,
                   "verdict": out.get("verdict"),
                   "verdict_pre_truncation": out.get("verdict_pre_truncation"),
                   "verdict_post_truncation": out.get("verdict_post_truncation"),
                   "verdict_unread_cause": out.get("verdict_unread_cause"),
                   "pool_complete": out.get("pool_complete")},
        "expected": "the max_lines-th eligible sentence is in the pool: CONFLICT, pool_complete=false, only pastcap dropped",
    })

    # 8. Cap boundary, excluded side: the same conflict one eligible sentence
    # later is dropped. The pool is incomplete, so INSUFFICIENT must surface as
    # UNREAD with the explicit cause rather than a silent "no evidence".
    shifted_sections = [
        section("filler1", "今天天气还算不错。"),
        section("filler2", "楼下新开了一家书店。"),
        section("pastcap", "记录标示实测总长 400 米。"),
    ]
    stats = {}
    pool = D.evidence_pool(q2, shifted_sections, max_lines=2, stats=stats)
    out = D.judge(q2, pool, pool_stats=stats)
    results.append({
        "case": "conflict_past_cap_becomes_unread_with_cause",
        "passed": (
            [item["id"] for item in pool] == ["filler1", "filler2"]
            and stats.get("truncated") is True
            and stats.get("dropped_ids") == ["pastcap"]
            and out.get("verdict") == "UNREAD"
            and out.get("verdict_pre_truncation") == "INSUFFICIENT"
            and out.get("verdict_post_truncation") == "UNREAD"
            and out.get("verdict_unread_cause") == "evidence_pool_truncated"
            and out.get("pool_complete") is False
        ),
        "detail": {"pool_ids": [item["id"] for item in pool], "stats": stats,
                   "verdict": out.get("verdict"),
                   "verdict_pre_truncation": out.get("verdict_pre_truncation"),
                   "verdict_post_truncation": out.get("verdict_post_truncation"),
                   "verdict_unread_cause": out.get("verdict_unread_cause"),
                   "pool_complete": out.get("pool_complete")},
        "expected": "UNREAD from INSUFFICIENT after truncation, cause=evidence_pool_truncated, pool_complete=false",
    })

    # 9. The cap counts eligible sentences, not scanned lines: sentences that
    # fail the predicate filter never enter the pool and never consume budget.
    noise_section = section(
        "noise",
        "今天天气还算不错。楼下新开了一家书店。晚饭吃的是青菜面。",
    )
    fact_section = section("fact", "实际结果是部署已经通过了。")
    stats = {}
    pool = D.evidence_pool(q, [noise_section, fact_section], pred_terms=["通过"], max_lines=1, stats=stats)
    out = D.judge(q, pool, pool_stats=stats)
    results.append({
        "case": "cap_counts_eligible_sentences_not_scanned",
        "passed": (
            [item["id"] for item in pool] == ["fact"]
            and stats.get("eligible_sentences") == 1
            and stats.get("truncated") is False
            and stats.get("dropped_sentences") == 0
            and stats.get("dropped_ids") == []
            and stats.get("dropped_ids_digest") is None
            and out.get("verdict") == "SUPPORT"
            and out.get("verdict_pre_truncation") == "SUPPORT"
            and out.get("verdict_post_truncation") == "SUPPORT"
            and out.get("verdict_unread_cause") is None
            and out.get("pool_complete") is True
        ),
        "detail": {"pool_ids": [item["id"] for item in pool], "stats": stats,
                   "verdict": out.get("verdict"),
                   "verdict_pre_truncation": out.get("verdict_pre_truncation"),
                   "verdict_post_truncation": out.get("verdict_post_truncation"),
                   "verdict_unread_cause": out.get("verdict_unread_cause"),
                   "pool_complete": out.get("pool_complete")},
        "expected": "pred-filtered noise does not consume max_lines=1: fact kept, SUPPORT, not truncated, digest null",
    })

    # 10. Paired pre/post fields + cause across the four states: clean SUPPORT,
    # clean INSUFFICIENT, truncated SUPPORT and truncated INSUFFICIENT.
    def judge_with(sections, cap):
        st = {}
        p = D.evidence_pool(q, sections, max_lines=cap, stats=st)
        return D.judge(q, p, pool_stats=st)

    clean_support = judge_with([fact_section], 400)
    clean_insufficient = judge_with([section("f1", "今天天气还算不错。")], 400)
    trunc_support = judge_with([fact_section, section("f2", "楼下新开了一家书店。"), section("f3", "晚饭吃的是青菜面。")], 1)
    trunc_insufficient = judge_with([section("f4", "今天天气还算不错。"), section("f5", "楼下新开了一家书店。"), fact_section], 1)
    results.append({
        "case": "verdict_paired_fields_across_states",
        "passed": (
            clean_support.get("verdict") == "SUPPORT"
            and clean_support.get("verdict_pre_truncation") == "SUPPORT"
            and clean_support.get("verdict_post_truncation") == "SUPPORT"
            and clean_support.get("verdict_unread_cause") is None
            and clean_support.get("pool_complete") is True
            and clean_insufficient.get("verdict") == "INSUFFICIENT"
            and clean_insufficient.get("verdict_pre_truncation") == "INSUFFICIENT"
            and clean_insufficient.get("verdict_post_truncation") == "INSUFFICIENT"
            and clean_insufficient.get("verdict_unread_cause") is None
            and clean_insufficient.get("pool_complete") is True
            and trunc_support.get("verdict") == "SUPPORT"
            and trunc_support.get("verdict_pre_truncation") == "SUPPORT"
            and trunc_support.get("verdict_post_truncation") == "SUPPORT"
            and trunc_support.get("verdict_unread_cause") is None
            and trunc_support.get("pool_complete") is False
            and trunc_insufficient.get("verdict") == "UNREAD"
            and trunc_insufficient.get("verdict_pre_truncation") == "INSUFFICIENT"
            and trunc_insufficient.get("verdict_post_truncation") == "UNREAD"
            and trunc_insufficient.get("verdict_unread_cause") == "evidence_pool_truncated"
            and trunc_insufficient.get("pool_complete") is False
        ),
        "detail": {
            "clean_support": {k: clean_support.get(k) for k in ("verdict", "verdict_pre_truncation", "verdict_post_truncation", "verdict_unread_cause", "pool_complete")},
            "clean_insufficient": {k: clean_insufficient.get(k) for k in ("verdict", "verdict_pre_truncation", "verdict_post_truncation", "verdict_unread_cause", "pool_complete")},
            "trunc_support": {k: trunc_support.get(k) for k in ("verdict", "verdict_pre_truncation", "verdict_post_truncation", "verdict_unread_cause", "pool_complete")},
            "trunc_insufficient": {k: trunc_insufficient.get(k) for k in ("verdict", "verdict_pre_truncation", "verdict_post_truncation", "verdict_unread_cause", "pool_complete")},
        },
        "expected": "pre/post always paired and equal unless INSUFFICIENT was masked; only UNREAD carries a cause",
    })

    # 11. The postfilter may reject judge()'s apparent support. Recompute the
    # pre-truncation verdict and preserve the paired completeness/cause contract.
    postfilter_input = {
        "verdict": "SUPPORT",
        "support": [{"quote": "画了很多次", "source": "synthetic"}],
        "conflict": [],
        "pool_stats": {"truncated": True},
        "pool_complete": False,
        "verdict_pre_truncation": "SUPPORT",
        "verdict_post_truncation": "SUPPORT",
        "verdict_unread_cause": None,
    }
    postfiltered = E.postfilter(
        postfilter_input, "我的漫画拿过奖吗？", ["漫画"], ["拿过奖"]
    )
    results.append({
        "case": "postfilter_keeps_unread_fields_paired",
        "passed": (
            postfiltered.get("verdict") == "UNREAD"
            and postfiltered.get("verdict_pre_truncation") == "INSUFFICIENT"
            and postfiltered.get("verdict_post_truncation") == "UNREAD"
            and postfiltered.get("verdict_unread_cause") == "evidence_pool_truncated"
            and postfiltered.get("pool_complete") is False
        ),
        "detail": {k: postfiltered.get(k) for k in (
            "verdict", "verdict_pre_truncation", "verdict_post_truncation",
            "verdict_unread_cause", "pool_complete")},
        "expected": "postfilter-rejected support becomes INSUFFICIENT before truncation and UNREAD after, with cause",
    })

    # 12. Sentence-level truncation provenance: one section can keep its first
    # sentence and drop the rest. dropped_ids only names the section; the range
    # must pin the first dropped sentence index and the count of dropped sentences.
    q3 = "结论是什么？"
    mixed = section(
        "mixed",
        "记录里写着结论已经确认了。今天天气还算不错。楼下新开了一家书店。晚饭吃的是青菜面。",
    )
    stats = {}
    pool = D.evidence_pool(q3, [mixed], max_lines=1, stats=stats)
    sent_texts = [s for s, _a, _b in D.sentences_with_offsets(mixed["text"])]
    results.append({
        "case": "dropped_sentence_ranges_pin_first_dropped_sentence",
        "passed": (
            len(pool) == 1
            and pool[0]["text"] == sent_texts[0]
            and stats.get("dropped_sentences") == 3
            and stats.get("dropped_ids") == ["mixed"]
            and stats.get("dropped_sentence_ranges") == [{
                "section_id": "mixed",
                "section_index": 0,
                "start_sentence_idx": 1,
                "count": 3,
            }]
        ),
        "detail": {"sentences": sent_texts, "stats": stats},
        "expected": "one range {section_id:'mixed', section_index:0, start_sentence_idx:1, count:3}",
    })

    # 13. sentence_idx counts every split sentence (including ones filtered out),
    # so ranges stay aligned with sentences_with_offsets(); a filtered sentence
    # breaks a run, and ranges never merge across sections.
    q4 = "部署完成了吗？"
    gap = section(
        "gap",
        "记录说部署已经完成了。今天天气还算不错。项目组确认部署全部完成。楼下新开了一家书店。",
    )
    other = section("other", "另一个团队也确认部署全部完成。晚饭吃的是青菜面。")
    stats = {}
    pool = D.evidence_pool(q4, [gap, other], pred_terms=["完成"], max_lines=1, stats=stats)
    results.append({
        "case": "dropped_sentence_ranges_keep_raw_sentence_index_across_filters",
        "passed": (
            [item["id"] for item in pool] == ["gap"]
            and stats.get("eligible_sentences") == 3
            and stats.get("dropped_sentences") == 2
            and stats.get("dropped_ids") == ["gap", "other"]
            and stats.get("dropped_sentence_ranges") == [
                {"section_id": "gap", "section_index": 0, "start_sentence_idx": 2, "count": 1},
                {"section_id": "other", "section_index": 1, "start_sentence_idx": 0, "count": 1},
            ]
        ),
        "detail": {"pool_ids": [item["id"] for item in pool], "stats": stats,
                   "gap_sentences": [s for s, _a, _b in D.sentences_with_offsets(gap["text"])],
                   "other_sentences": [s for s, _a, _b in D.sentences_with_offsets(other["text"])]},
        "expected": "ranges use raw sentence index; filtered sentences are skipped, not counted; no cross-section merge",
    })

    # 14. max_lines=None is bounded by the engine hard ceiling: eligible sentences
    # beyond it are truncated with provenance and the UNREAD cause, never unbounded.
    hard = D.EVIDENCE_POOL_HARD_MAX_LINES
    big_sections = [section("h%04d" % i, "填充内容编号%04d。" % i) for i in range(1, hard + 2)]
    last_id = "h%04d" % (hard + 1)
    stats = {}
    pool = D.evidence_pool(q, big_sections, max_lines=None, stats=stats)
    out = D.judge(q, pool, pool_stats=stats)
    results.append({
        "case": "none_is_clamped_by_hard_ceiling",
        "passed": (
            len(pool) == hard
            and stats.get("max_lines") == hard
            and stats.get("max_lines_requested") is None
            and stats.get("hard_cap_applied") is True
            and stats.get("truncated") is True
            and stats.get("eligible_sentences") == hard + 1
            and stats.get("dropped_sentences") == 1
            and stats.get("dropped_ids") == [last_id]
            and stats.get("dropped_sentence_ranges") == [{
                "section_id": last_id,
                "section_index": hard,
                "start_sentence_idx": 0,
                "count": 1,
            }]
            and out.get("verdict") == "UNREAD"
            and out.get("verdict_pre_truncation") == "INSUFFICIENT"
            and out.get("verdict_post_truncation") == "UNREAD"
            and out.get("verdict_unread_cause") == "evidence_pool_truncated"
            and out.get("pool_complete") is False
        ),
        "detail": {"pool_size": len(pool), "hard": hard,
                   "stats": {k: v for k, v in stats.items() if k != "dropped_sentence_ranges"},
                   "dropped_sentence_ranges": stats.get("dropped_sentence_ranges"),
                   "verdict": out.get("verdict"),
                   "verdict_pre_truncation": out.get("verdict_pre_truncation"),
                   "verdict_post_truncation": out.get("verdict_post_truncation"),
                   "verdict_unread_cause": out.get("verdict_unread_cause")},
        "expected": "None is clamped to the hard ceiling; pool_size=hard, the extra sentence is dropped with a range, verdict UNREAD (cause evidence_pool_truncated)",
    })

    # 15. An explicit max_lines above the engine ceiling is rejected, not clamped silently.
    error = None
    try:
        D.evidence_pool(q, [fact_section], max_lines=hard + 1, stats={})
    except ValueError as exc:
        error = str(exc)
    results.append({
        "case": "explicit_max_lines_over_hard_ceiling_rejected",
        "passed": error is not None and "硬上限" in error,
        "detail": {"error": error},
        "expected": "ValueError mentioning the engine hard ceiling",
    })

    # 16. A caller-supplied cap below the ceiling keeps its own max_lines and is not
    # marked as hard-cap clamped; empty range list when nothing is dropped.
    stats = {}
    D.evidence_pool(q, [fact_section], max_lines=400, stats=stats)
    results.append({
        "case": "caller_cap_is_not_flagged_as_hard_cap",
        "passed": (
            stats.get("max_lines") == 400
            and stats.get("max_lines_requested") == 400
            and stats.get("hard_cap_applied") is False
            and stats.get("dropped_sentence_ranges") == []
        ),
        "detail": {"stats": stats},
        "expected": "max_lines=400, requested=400, hard_cap_applied=false, empty ranges",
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

