#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""eval_real_questions.py —— 用「人工盲标」的 10 条真实问句，对照标题加权开/关。

gold 来自弟的盲标（信箱 20261206-2252），只按原文证据标，不掺系统判定：
    SUPPORT ×4（Q1 Q2 Q3 Q5）、INSUFFICIENT ×6（Q4 Q6 Q7 Q8 Q9 Q10）。

用法：
    python eval_real_questions.py 邻接表.json
"""

import json
import sys

import decide as D

QUESTIONS = [
    ("我的漫画现在做到哪一步了？", "SUPPORT"),
    ("我叫什么名字？", "SUPPORT"),
    ("机械臂现在能抓东西了吗？", "SUPPORT"),
    ("我吃辣吗？", "INSUFFICIENT"),
    ("我画画用的是什么工具？", "SUPPORT"),
    ("我的账号有没有被盗过？", "INSUFFICIENT"),
    ("我现在用的音色是什么？", "INSUFFICIENT"),
    ("我住在哪个城市？", "INSUFFICIENT"),
    ("我养了什么宠物？", "INSUFFICIENT"),
    ("我去过海边吗？", "INSUFFICIENT"),
]


def run(adj):
    data = json.load(open(adj, encoding="utf-8"))
    sections = data.get("sections", [])
    med = data.get("stats", {}).get("nn_median", 0.2)
    threshold = max(0.05, med * 0.5)

    print("邻接表 %d 段，threshold=%.3f" % (len(sections), threshold))
    print("=" * 78)
    hdr = "%-4s %-24s %-9s %-12s %-12s %s" % ("#", "问句", "gold", "标题加权开", "标题加权关", "对错")
    print(hdr)
    print("-" * 78)

    acc_on = acc_off = 0
    rows = []
    for i, (q, gold) in enumerate(QUESTIONS, 1):
        v_on = D.judge(q, sections, threshold, title_bonus=True)["verdict"]
        v_off = D.judge(q, sections, threshold, title_bonus=False)["verdict"]
        ok_on = v_on == gold
        ok_off = v_off == gold
        acc_on += ok_on
        acc_off += ok_off
        rows.append((i, q, gold, v_on, v_off, ok_on, ok_off))
        mark = "✓" if ok_on else "✗"
        print("%-4d %-24s %-9s %-12s %-12s %s" % (i, q, gold, v_on, v_off, mark))

    print("-" * 78)
    print("准确率  标题加权开 %d/10  标题加权关 %d/10" % (acc_on, acc_off))
    return rows


if __name__ == "__main__":
    run(sys.argv[1])
