#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""自测：双时间 validity（抄 Zep 双时间模型）与锚点 locate（抄 Zep Episode 双向索引）。

跑法： python selftest_validity.py
"""

from decide import judge, validity, locate, anchor_of
import extract_evidence as E


def check(name, got, want):
    ok = all(got.get(k) == want.get(k) for k in want)
    print("%s  %-18s %s" % ("PASS" if ok else "FAIL", name, got))
    if not ok:
        print("      期望 %s" % want)
    return ok


def main():
    bad = 0

    # --- validity：只认能机械确认的时间；抽不到给 null，不编 ---
    cases = [
        ("更正当日", "以前叫小臭鱼，2026-11-13 改叫汐了",
         {"basis": "correction", "valid_from": "2026-11-13", "invalid_at": "2026-11-13"}),
        ("后来无日期", "先住长沙，后来搬到北京",
         {"basis": "shift", "valid_from": None, "invalid_at": None}),
        ("普通日期", "2026-03-05 搬家了",
         {"basis": "date", "valid_from": "2026-03-05", "invalid_at": None}),
        ("无时间", "今天天气不错",
         {"basis": None, "valid_from": None, "invalid_at": None}),
    ]
    for name, sent, want in cases:
        v = validity(sent, E.correction(sent), E.temporal(sent))
        if not check(name, v, want):
            bad += 1

    # --- locate：锚点回原文，found / verified 是两个独立信号 ---
    text = "第一行\n第二行说机械臂抓到了东西\n第三行"
    sections = [{"id": "sec1", "source": "测试.md", "lines": [10, 12], "text": text}]
    good = {"id": "sec1", "source": "测试.md", "lines": [11, 11],
            "offset": 4, "quote": "第二行说机械臂抓到了东西"}
    r = locate(good, sections)
    if not check("锚点命中", r, {"found": True, "verified": True, "lines": [11, 11]}):
        bad += 1
    r = locate(dict(good, offset=5), sections)
    if not check("位置不对", r, {"found": True, "verified": False}):
        bad += 1
    r = locate(dict(good, id="nope", source="别的.md"), sections)
    if not check("来源不在", r, {"found": False, "verified": False}):
        bad += 1

    # --- 端到端：CONFLICT 条目自带 validity，锚点能反查回原文 ---
    corpus = [{"id": "n1", "source": "c.md", "lines": [1, 2],
               "text": "以前叫小臭鱼，2026-11-13 改叫汐了。"}]
    out = judge("我叫小臭鱼吗", corpus)
    ok = out["verdict"] == "CONFLICT" and bool(out["conflict"])
    if ok:
        item = out["conflict"][0]
        ok = item["validity"]["basis"] == "correction" \
            and item["validity"]["invalid_at"] == "2026-11-13"
        ok = ok and locate(anchor_of(item), corpus)["verified"] is True
    print("%s  %-18s verdict=%s" % ("PASS" if ok else "FAIL", "端到端", out["verdict"]))
    if not ok:
        bad += 1

    print("-" * 50)
    print("%d 项失败" % bad if bad else "全部通过")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
