#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""make_labels.py —— 从邻接表自动造一批「带金标」的查询

只做三件事，不碰判定逻辑：
  1) 找含日期/数字的段落，用原文里的值造 SUPPORT 题
  2) 同样的题，把值改掉造 CONFLICT 题
  3) 用一组「语料里不存在的主题」造 INSUFFICIENT 题（先扫一遍语料确认真的不存在）

产出 JSON 可直接喂 eval_recall.py。自动造题只保证“值来自原文”，仍需人抽检。

用法：
    python make_labels.py 邻接表.json --out 标注.json --n 50
"""

import argparse
import json
import re
import sys

RE_DATE = re.compile(r"(20\d{2})-(\d{2})-(\d{2})")
RE_NUM = re.compile(r"(?<![\d.])\d{2,}(?![\d.])")

NEG_TOPICS = [
    "冰岛", "滑雪", "钢琴考级", "潜水证", "马拉松", "养蜥蜴", "开飞机", "蹦极",
    "南极", "考公务员", "学法语", "买钢琴", "养鹦鹉", "爬雪山", "跑越野",
]


def shift_date(d):
    y, m, dd = map(int, d.split("-"))
    dd = dd + 1 if dd < 28 else dd - 1
    return "%04d-%02d-%02d" % (y, m, dd)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("adj")
    ap.add_argument("--out", required=True)
    ap.add_argument("--n", type=int, default=50)
    a = ap.parse_args()

    data = json.load(open(a.adj, encoding="utf-8"))
    sections = [s for s in data["sections"] if s.get("text")]
    corpus_text = "\n".join(s.get("title", "") + "\n" + s["text"] for s in sections)

    absent = [t for t in NEG_TOPICS if t not in corpus_text]
    target_facts = max(0, a.n - len(absent))

    items = []

    # 1) 日期题
    for s in sections:
        if len(items) >= target_facts:
            break
        blob = s.get("title", "") + "\n" + s["text"]
        m = RE_DATE.search(blob)
        if not m:
            continue
        d = m.group(0)
        topic = RE_DATE.sub("", (s.get("title") or "")).strip(" ·，。") or "这条记录"
        items.append({"q": "%s 是 %s 吗？" % (topic, d), "gold": [s["id"]], "expect": "SUPPORT"})
        items.append({"q": "%s 是 %s 吗？" % (topic, shift_date(d)), "gold": [s["id"]], "expect": "CONFLICT"})

    # 2) 数字题（避开带日期的段）
    for s in sections:
        if len(items) >= target_facts:
            break
        blob = s.get("title", "") + "\n" + s["text"]
        if RE_DATE.search(blob):
            continue
        m = RE_NUM.search(blob)
        if not m:
            continue
        v = m.group(0)
        topic = RE_DATE.sub("", (s.get("title") or "")).strip(" ·，。") or "这条记录"
        items.append({"q": "%s 里的数字是 %s 吗？" % (topic, v), "gold": [s["id"]], "expect": "SUPPORT"})
        items.append({"q": "%s 里的数字是 %d 吗？" % (topic, int(v) + 1), "gold": [s["id"]], "expect": "CONFLICT"})

    # 3) 语料里确实没有的主题
    for t in absent:
        if len(items) >= a.n:
            break
        items.append({"q": "我有没有去过/做过：%s" % t, "gold": [], "expect": "INSUFFICIENT"})

    items = items[: a.n]
    with open(a.out, "w", encoding="utf-8") as fh:
        json.dump(items, fh, ensure_ascii=False, indent=1)

    kinds = {}
    for it in items:
        kinds[it["expect"]] = kinds.get(it["expect"], 0) + 1
    print("写出 %d 题：%s（不存在主题可用 %d 个）" % (len(items), kinds, len(absent)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
