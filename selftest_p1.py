#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""自测：P1 时间线索 + 长度单位下沉判定层。

GPT P1 两条：
1. 时间线索进判定——「当时 / 后来变了」的证据不能作「现在」的支持。
2. 数字+单位进 missing 检查——「21 米」问句 vs「21 厘米」证据 = 值不符。
"""

from decide import judge

SECTIONS = [
    {"id": "s1", "source": "m.md", "lines": [1, 2],
     "text": "我住在长沙，后来搬到了别处。\n杜邦线总长 21 厘米。"},
    {"id": "s2", "source": "m.md", "lines": [3, 3],
     "text": "我以前住长沙，后来搬到了北京。"},
]

CASES = [
    # (问句, 期望 verdict, 说明)
    ("我现在住在长沙吗", "CONFLICT", "「后来搬走/搬到北京」= 长沙是旧值，已变"),
    ("我当时住在长沙吗", "SUPPORT", "问历史态，当时确实住长沙"),
    ("我现在住在北京吗", "SUPPORT", "「后来搬到北京」= 新值是当前状态，不是冲突"),
    ("杜邦线是 21 米长吗", "CONFLICT", "问 21 米，原文 21 厘米，单位不同值不同"),
    ("杜邦线是 21 厘米长吗", "SUPPORT", "数字单位都对上"),
]


def main():
    bad = 0
    for q, want, why in CASES:
        out = judge(q, SECTIONS, threshold=0.05, top_n=8, min_sim=0.0)
        got = out["verdict"]
        flag = "PASS" if got == want else "FAIL"
        if got != want:
            bad += 1
            print("%s  %-22s 期望 %-13s 实得 %s  | %s" % (flag, q, want, got, why))
            for it in (out["support"] or out["conflict"]):
                print("      证据 %s  %s" % (it.get("quote", ""), it.get("why", "")))
        else:
            print("%s  %-22s 期望 %-13s 实得 %s  | %s" % (flag, q, want, got, why))
    print("-" * 60)
    print("%d/%d 通过" % (len(CASES) - bad, len(CASES)))
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
