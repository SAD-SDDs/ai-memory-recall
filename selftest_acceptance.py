#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""验收合集：柴油车（四命题）+ 部分支持（六题）+ 开放问句（十二题）。真值先行，不拟合。

跑法：python selftest_acceptance.py
"""
import json
import os

import calibrate as C
import decide

HERE = os.path.dirname(os.path.abspath(__file__))
ACC = os.path.join(HERE, "验收")


def run_claims(case_dir, has_corpus=True):
    jp = os.path.join(ACC, case_dir, "claims.json")
    if not os.path.exists(jp):
        jp = os.path.join(ACC, case_dir + ".json")
    qs = json.load(open(jp, encoding="utf-8"))
    if has_corpus:
        txt = open(os.path.join(ACC, case_dir, "语录.md"), encoding="utf-8").read()
        secs = C.split_sections(txt, "语录.md")
        for s in secs:
            s["id"] = C.stable_id(s)
    else:
        secs = []
    bad = 0
    for t in qs:
        q = t.get("q") or t.get("claim")
        out = decide.judge(q, secs, 0.0)
        if out["verdict"] != t["expect"]:
            bad += 1
            print("FAIL  %-30s 期望 %-12s 实得 %s" % (q[:28], t["expect"], out["verdict"]))
    return len(qs), bad


def main():
    total = bad = 0
    for case_dir, has_corpus in (("柴油车", True), ("部分支持", True), ("开放问句", False)):
        n, b = run_claims(case_dir, has_corpus)
        total += n
        bad += b
        print("%-8s %d/%d" % (case_dir, n - b, n))
    print("-" * 46)
    print("合计 %d / %d 通过" % (total - bad, total))
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
