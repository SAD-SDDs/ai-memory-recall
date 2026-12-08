#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""eval_entity_boost.py —— 实体 boost 的 A/B 对照（只测排序，不测判定）。

A = 基线（余弦 + 标题加权，即 decide.py 现在的检索公式）
B = A + 实体命中加成（只重排，候选集合不变）

评测集：4 条有实体 + 4 条无实体（gold 由人工按 title/内容指认，不看 boost 打分）。
  · 有实体组算 Recall@1/@5、MRR@5，并逐条记录 gold 最佳名次的前后变化；
  · 无实体组不算指标，只断言「boost 前后顺序完全一致」（零干扰）。

实体识别缺失的 query 必须保留在结果里——不能只报告「识别成功」的样本，
否则 boost 看起来有效，实际只是挑了容易的题。

用法：
    python eval_entity_boost.py 邻接表.json
"""

import argparse
import json
import sys

import entity_boost as EB

# gold 是人工指认的「能回答这个问题」的段落 id（full id）。
# 干扰项故意留在语料里：例如「漫画」题里《理解漫画》的书摘是媒介，不是我的创作。
CASES = [
    {
        "q": "机械臂现在能抓东西了吗？",
        "gold": ["b8e1235fc904d759",   # 状态：卡在没电，指令能到舵机
                 "027f76c2d3a8b6a5",   # 实测结论：首次夹起烟盒、失败原因
                 "827ba46315771592"],  # 12-04 供电改定稿：夹到肩/肘 170
        "entities": {"机械臂"},
    },
    {
        "q": "我的漫画做到哪一步了？",
        "gold": ["4683f716",   # 场景·漫画 状态 11-27
                 "a45aad03",   # 11-28 交接
                 "45a4a9f9",   # 12-02 定下画风
                 "a8a48a8e"],  # 12-04 贴字版式
        "entities": {"漫画"},
    },
    {
        "q": "《理解漫画》讲了什么？",
        "gold": ["cee5426c6c38ed12",   # 通读结论
                 "477f2905cca69b95",   # 第一章书摘
                 "f6d19a1bbadce2cc"],  # 图文天平
        "entities": {"理解漫画"},
    },
    {
        "q": "暗黑地牢我备份过吗？",
        "gold": ["0332ce7a",   # 写了存档备份脚本 backup_dd.ps1
                 "eefb2a1a"],  # 存档备份说明
        "entities": {"暗黑地牢"},
    },
    # ---- 无实体组：boost 必须零干扰 ----
    {"q": "我吃辣吗？", "gold": [], "entities": set()},
    {"q": "我养了什么宠物？", "gold": [], "entities": set()},
    {"q": "我住在哪个城市？", "gold": [], "entities": set()},
    {"q": "我的账号有没有被盗过？", "gold": [], "entities": set()},
]


def first_pos(scored, gold):
    """gold 里任意一段在完整排名里的最佳名次（1 起）；没命中返回 None。

    gold 可以给完整 id 或唯一前缀（CASES 里为了可读用 8 位前缀）。
    """
    for pos, (_, s) in enumerate(scored, 1):
        sid = s.get("id", "")
        if any(sid == g or sid.startswith(g) for g in gold):
            return pos
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("adj")
    ap.add_argument("--per", type=float, default=EB._PER_HIT)
    ap.add_argument("--cap", type=float, default=EB._CAP)
    a = ap.parse_args()

    sections = json.load(open(a.adj, encoding="utf-8")).get("sections", [])
    print("邻接表 %d 段；boost 每命中 %.2f，封顶 %.2f" % (len(sections), a.per, a.cap))
    print("=" * 72)
    print("%-22s %-6s %-8s %-8s %-10s %s" % ("问句", "实体", "A名次", "B名次", "变化", "gold"))
    print("-" * 72)

    rows = []
    for c in CASES:
        q, gold = c["q"], set(c["gold"])
        sa, ea = EB.rank(q, sections, boost=False, per=a.per, cap=a.cap)
        sb, eb = EB.rank(q, sections, boost=True, per=a.per, cap=a.cap)
        pa = first_pos(sa, gold) if gold else None
        pb = first_pos(sb, gold) if gold else None

        if not gold:
            same = [s.get("id") for _, s in sa] == [s.get("id") for _, s in sb]
            change = "零干扰✓" if same else "顺序被改✗"
        elif pa is None and pb is None:
            change = "都没进"
        elif pa is None:
            change = "进榜"
        elif pb is None:
            change = "掉出"
        elif pb < pa:
            change = "提升%d" % (pa - pb)
        elif pb > pa:
            change = "压低%d" % (pb - pa)
        else:
            change = "无变化"

        ident = "有(%s)" % ",".join(sorted(eb)) if eb else "无"
        print("%-22s %-6s %-8s %-8s %-10s %s"
              % (q, ident, pa or "-", pb or "-", change,
                 ",".join(sorted(g[:8] for g in gold)) or "空"))
        rows.append({"q": q, "ents": eb, "pa": pa, "pb": pb,
                     "gold": sorted(gold), "change": change})

    # ---- 有实体组指标 ----
    have = [r for r in rows if r["gold"]]
    if have:
        def mrr(rs, key):
            s = 0.0
            for r in rs:
                p = r[key]
                s += (1.0 / p) if p and p <= 5 else 0.0
            return round(s / len(rs), 3)

        print("-" * 72)
        print("有实体组（n=%d）  A: R@1=%d/%d R@5=%d/%d MRR@5=%.3f"
              % (len(have),
                 sum(1 for r in have if r["pa"] == 1), len(have),
                 sum(1 for r in have if r["pa"] and r["pa"] <= 5), len(have),
                 mrr(have, "pa")))
        print("                   B: R@1=%d/%d R@5=%d/%d MRR@5=%.3f"
              % (sum(1 for r in have if r["pb"] == 1), len(have),
                 sum(1 for r in have if r["pb"] and r["pb"] <= 5), len(have),
                 mrr(have, "pb")))
        up = sum(1 for r in have if r["pa"] and r["pb"] and r["pb"] < r["pa"])
        down = sum(1 for r in have if r["pa"] and r["pb"] and r["pb"] > r["pa"])
        same = sum(1 for r in have if r["pa"] == r["pb"])
        print("                   提升 %d / 压低 %d / 无变化 %d" % (up, down, same))

    # ---- 无实体组 ----
    none = [r for r in rows if not r["gold"]]
    bad = [r for r in none if "✗" in r["change"]]
    print("-" * 72)
    print("无实体组（n=%d）：%s" % (len(none), "顺序零干扰✓" if not bad else "有 %d 条被改动✗" % len(bad)))
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
