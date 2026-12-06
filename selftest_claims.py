#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""claim 级验收：柴油车四命题。真值写在 claims.json 里，先定真值再跑，不做逆向拟合。

跑法：python selftest_claims.py
"""
import json
import os

import calibrate as C
import decide

HERE = os.path.dirname(os.path.abspath(__file__))
CASE = os.path.join(HERE, "验收", "柴油车")


def main():
    txt = open(os.path.join(CASE, "语录.md"), encoding="utf-8").read()
    secs = C.split_sections(txt, "语录.md")
    for s in secs:
        s["id"] = C.stable_id(s)
    truth = json.load(open(os.path.join(CASE, "claims.json"), encoding="utf-8"))

    bad = 0
    for t in truth:
        out = decide.judge(t["claim"], secs, 0.0)
        ok = "PASS" if out["verdict"] == t["expect"] else "FAIL"
        if out["verdict"] != t["expect"]:
            bad += 1
        print("%s  %-24s 期望 %-12s 实得 %-12s" % (ok, t["claim"][:22], t["expect"], out["verdict"]))
    print("-" * 46)
    print("%d / %d 通过" % (len(truth) - bad, len(truth)))
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
