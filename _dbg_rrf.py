#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""诊断：RRF 下 top8 与纯余弦 top8 的段序对比。"""
import json
import sys

sys.path.insert(0, r"D:\大肥鱼工作区\开源\ai-memory-recall")
import decide as D


def keys(question, sections, use_rrf, top_n=8):
    # 复刻 _judge_single 的排序逻辑（不跑判定），只拿段 id
    out = D.judge(question, sections, top_n=top_n, use_rrf=use_rrf)
    return [it.get("id", "?") for it in out.get("considered", [])], out["verdict"], len(out.get("support", []))


def main():
    adj = sys.argv[1]
    data = json.load(open(adj, encoding="utf-8"))
    sections = data.get("sections", [])
    qs = ["我的漫画现在做到哪一步了", "机械臂现在能抓东西了吗", "我画画用的是什么工具",
          "我的漫画只有三格对吧", "我养了一只猫对吧"]
    for q in qs:
        a, va, sa = keys(q, sections, False)
        b, vb, sb = keys(q, sections, True)
        same = a == b
        print("Q:", q)
        print("  余弦 verdict=%s support=%d" % (va, sa))
        print("  RRF  verdict=%s support=%d" % (vb, sb))
        print("  top8 相同:", same)
        if not same:
            for i in range(max(len(a), len(b))):
                x = a[i] if i < len(a) else "-"
                y = b[i] if i < len(b) else "-"
                mark = "" if x == y else "  <-"
                print("    %d: %s | %s%s" % (i + 1, x, y, mark))
        print()


if __name__ == "__main__":
    main()
