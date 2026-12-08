#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""eval_rrf.py —— 候选排序 A/B：纯余弦 vs 三路 RRF

RRF 只改「哪些段进判定、按什么顺序」，不改判定规则本身。
所以对比看四件事：有据判对 / 拒答准确 / 证据支撑 / 串扰。

用法：
    python eval_rrf.py 邻接表.json
"""

import json
import sys

import decide as D
import eval_three as E3


def collect(adj_path, use_rrf):
    data = json.load(open(adj_path, encoding="utf-8"))
    sections = data.get("sections", [])
    rows = []

    for q, topic, preds in E3.SUPPORT_Q:
        out = D.judge(q, sections, use_rrf=use_rrf)
        v = out["verdict"]
        supp = out.get("support", []) or []
        hits = sum(1 for it in supp if E3.content_hit(q, it, topic, preds))
        rows.append({"q": q, "kind": "SUPPORT", "v": v, "supp": len(supp), "hits": hits})

    for q in E3.INSUFFICIENT_Q:
        rows.append({"q": q, "kind": "INSUFFICIENT",
                     "v": D.judge(q, sections, use_rrf=use_rrf)["verdict"]})

    for q in E3.CROSSTALK_Q:
        rows.append({"q": q, "kind": "CROSSTALK",
                     "v": D.judge(q, sections, use_rrf=use_rrf)["verdict"]})
    return rows


def summary(rows):
    sup = [r for r in rows if r["kind"] == "SUPPORT"]
    ins = [r for r in rows if r["kind"] == "INSUFFICIENT"]
    cro = [r for r in rows if r["kind"] == "CROSSTALK"]
    right = sum(1 for r in sup if r["v"] in ("SUPPORT", "PARTIAL"))
    ref_ok = sum(1 for r in ins if r["v"] in ("INSUFFICIENT", "OUT_OF_SCOPE"))
    hit = sum(1 for r in sup if r["v"] in ("SUPPORT", "PARTIAL") and r.get("hits"))
    cros = sum(1 for r in cro if r["v"] == "SUPPORT")
    return {
        "有据判对": "%d/%d" % (right, len(sup)),
        "拒答准确": "%d/%d" % (ref_ok, len(ins)),
        "证据支撑": ("%d/%d" % (hit, right)) if right else "0/0",
        "串扰": "%d/%d" % (cros, len(cro)),
    }


def main():
    if len(sys.argv) < 2:
        print("用法：python eval_rrf.py 邻接表.json")
        return 2
    adj = sys.argv[1]
    a = collect(adj, False)
    b = collect(adj, True)

    print("%-28s %-10s %-10s %s" % ("问题", "余弦", "RRF", "变化"))
    print("-" * 76)
    changed = 0
    for x, y in zip(a, b):
        mark = ""
        if x["v"] != y["v"]:
            mark = "→ " + y["v"]
            changed += 1
        print("%-28s %-10s %-10s %s" % (x["q"][:26], x["v"], y["v"], mark))
    print("-" * 76)
    sa, sb = summary(a), summary(b)
    for k in sa:
        print("%-8s 余弦 %-9s RRF %-9s" % (k, sa[k], sb[k]))
    print("判定变化 %d 处" % changed)
    return 0


if __name__ == "__main__":
    sys.exit(main())
