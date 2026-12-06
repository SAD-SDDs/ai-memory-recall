#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""eval_recall.py —— 用带标注的查询集衡量「召回」和「三态判定」

为什么要它：之前只看段落之间的相似度分布，那不等于「问一句能不能找到」。
这里按查询算 Recall@K，并按期望值算判定准确率。

标注文件格式（JSON 数组）：
[
  {"q": "问题", "gold": ["段id", ...], "expect": "SUPPORT" | "CONFLICT" | "INSUFFICIENT"},
  ...
]
- gold 可为空（INSUFFICIENT 类），此时只算判定准确率，不算 Recall
- expect 可省略，此时只算 Recall

用法：
    python eval_recall.py 邻接表.json 标注.json
    python eval_recall.py 邻接表.json 标注.json --json
"""

import argparse
import json
import sys

import calibrate as C
import decide as D


def rank(question, sections, k=10):
    qv, _ = D.unit_vec(D.tokens(question))
    scored = []
    for s in sections:
        full = (s.get("title", "") + "。\n" + s.get("text", "")).strip()
        if not full:
            continue
        sv, _ = D.unit_vec(D.tokens(full))
        scored.append((C.cosine(qv, sv), s.get("id", "")))
    scored.sort(key=lambda x: -x[0])
    return scored[:k]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("adj")
    ap.add_argument("labels")
    ap.add_argument("--k", type=int, default=10)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    data = json.load(open(a.adj, encoding="utf-8"))
    sections = data.get("sections", [])
    labels = json.load(open(a.labels, encoding="utf-8"))
    if not sections or not labels:
        print("邻接表或标注为空")
        return 1

    hits = {1: 0, 5: 0, 10: 0}
    n_recall = 0
    verdict_ok = 0
    n_verdict = 0
    confusion = {}
    misses = []

    for item in labels:
        q = item["q"]
        gold = item.get("gold") or []
        expect = item.get("expect")

        if gold:
            n_recall += 1
            top = rank(q, sections, max(a.k, 10))
            ids = [i for _, i in top]
            for k in (1, 5, 10):
                if any(g in ids[:k] for g in gold):
                    hits[k] += 1
            if not any(g in ids[: a.k] for g in gold):
                misses.append({"q": q, "gold": gold, "top": ids[:5]})

        if expect:
            n_verdict += 1
            got = D.judge(q, sections, threshold=0.0)["verdict"]
            if got == expect:
                verdict_ok += 1
            else:
                confusion[(expect, got)] = confusion.get((expect, got), 0) + 1

    out = {
        "queries": len(labels),
        "recall_queries": n_recall,
        "recall": {("at%d" % k): (round(hits[k] / n_recall, 3) if n_recall else None) for k in (1, 5, 10)},
        "verdict_queries": n_verdict,
        "verdict_acc": round(verdict_ok / n_verdict, 3) if n_verdict else None,
        "confusion": {"%s->%s" % k: v for k, v in sorted(confusion.items())},
        "misses": misses[:5],
    }

    if a.json:
        print(json.dumps(out, ensure_ascii=False, indent=1))
        return 0

    print("=" * 52)
    print("查询数        %d（算召回 %d / 算判定 %d）" % (out["queries"], n_recall, n_verdict))
    if n_recall:
        print("Recall@1      %.3f" % (hits[1] / n_recall))
        print("Recall@5      %.3f" % (hits[5] / n_recall))
        print("Recall@10     %.3f" % (hits[10] / n_recall))
    if n_verdict:
        print("判定准确率    %.3f" % (verdict_ok / n_verdict))
        if confusion:
            print("混淆：")
            for (want, got), n in sorted(confusion.items()):
                print("  期望 %-12s 实得 %-12s  %d 次" % (want, got, n))
    if misses:
        print("-" * 52)
        print("召回失败样例（前 5 条）：")
        for m in misses[:5]:
            print("  %s" % m["q"])
    print("=" * 52)
    return 0


if __name__ == "__main__":
    sys.exit(main())
