#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""自测：双时间 validity（借 Zep：旧值失效 / 新值生效 / 事件三分开）
与锚点 locate（借 Zep Episode 索引：来源、位置、引文三个信号分开记）。

跑法： python selftest_validity.py
"""

from decide import judge, validity, locate, anchor_of
import extract_evidence as E


def get(obj, path):
    cur = obj
    for p in path.split("."):
        if cur is None:
            return None
        cur = cur.get(p) if isinstance(cur, dict) else None
    return cur


def check(name, got, want):
    bads = ["%s=%r≠%r" % (p, get(got, p), v) for p, v in want.items() if get(got, p) != v]
    ok = not bads
    print("%s  %-16s %s" % ("PASS" if ok else "FAIL", name, "; ".join(bads) if bads else "ok"))
    return ok


def main():
    bad = 0

    # --- validity：按「值」记时间线；抽不到 null，不编 ---
    cases = [
        ("更正当日", "以前叫小臭鱼，2026-11-13 改叫汐了",
         {"old.value": "小臭鱼", "old.invalid_at": "2026-11-13",
          "new.value": "汐", "new.valid_from": "2026-11-13", "new.invalid_at": None,
          "event.basis": "correction", "event.date": "2026-11-13",
          "event.date_source": "sentence_text", "event.precision": "day"}),
        ("后来无日期", "先住长沙，后来搬到北京",
         {"old.invalid_at": None, "new.valid_from": None,
          "event.basis": "shift", "event.date": None}),
        ("普通日期", "2026-03-05 搬家了",
         {"old": None, "new.valid_from": "2026-03-05", "new.value": None,
          "event.basis": "date", "event.precision": "day"}),
        ("无时间", "今天天气不错",
         {"old": None, "new.valid_from": None, "event.basis": None}),
    ]
    for name, sent, want in cases:
        if not check(name, validity(sent, E.correction(sent), E.temporal(sent)), want):
            bad += 1

    # --- locate：三个独立信号 + status 语义 ---
    text = "第一行\n第二行说机械臂抓到了东西\n第三行"
    sections = [{"id": "sec1", "source": "测试.md", "lines": [10, 12], "text": text}]
    good = {"id": "sec1", "source": "测试.md", "lines": [11, 11],
            "offset": 4, "quote": "第二行说机械臂抓到了东西"}

    r = locate(good, sections)
    if not check("锚点命中", r, {"status": "OK", "source_found": True,
                                 "position_ok": True, "quote_ok": True, "lines": [11, 11]}):
        bad += 1
    r = locate(dict(good, offset=5), sections)
    if not check("引文错位", r, {"status": "QUOTE_MISMATCH",
                                 "source_found": True, "position_ok": True, "quote_ok": False}):
        bad += 1
    r = locate(dict(good, offset=999), sections)
    if not check("位置越界", r, {"status": "POSITION_OUT_OF_RANGE",
                                 "source_found": True, "position_ok": False, "quote_ok": False}):
        bad += 1
    r = locate(dict(good, id="nope", source="别的.md"), sections)
    if not check("来源不在", r, {"status": "SOURCE_NOT_FOUND_IN_CORPUS",
                                 "source_found": False, "quote_ok": False}):
        bad += 1

    # 重复句：同一句出现两次，锚点指着第二处，只要 offset 对就应 OK（不是「造假」）
    text2 = "说机械臂抓到了东西\n说机械臂抓到了东西"
    sec2 = [{"id": "sec2", "source": "重复.md", "lines": [1, 2], "text": text2}]
    second = text2.find("说机械臂抓到了东西", 1)
    r = locate({"id": "sec2", "source": "重复.md", "offset": second,
                "quote": "说机械臂抓到了东西"}, sec2)
    if not check("重复句", r, {"status": "OK", "quote_ok": True, "lines": [2, 2]}):
        bad += 1

    # --- 端到端：CONFLICT 条目自带 validity；锚点能反查回原文 ---
    corpus = [{"id": "n1", "source": "c.md", "lines": [1, 2],
               "text": "以前叫小臭鱼，2026-11-13 改叫汐了。"}]
    out = judge("我叫小臭鱼吗", corpus)
    ok = out["verdict"] == "CONFLICT" and bool(out["conflict"])
    if ok:
        item = out["conflict"][0]
        v = item["validity"]
        ok = (v["event"]["basis"] == "correction"
              and v["old"]["invalid_at"] == "2026-11-13"
              and v["new"]["valid_from"] == "2026-11-13"
              and locate(anchor_of(item), corpus)["status"] == "OK")
    print("%s  %-16s verdict=%s" % ("PASS" if ok else "FAIL", "端到端", out["verdict"]))
    if not ok:
        bad += 1

    print("-" * 50)
    print("%d 项失败" % bad if bad else "全部通过")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
