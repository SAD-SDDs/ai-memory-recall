#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""eval_ablation.py —— 标题加权 A/B 对照（检索层，与判定层分开）

只测「排序」，不测「判定」。同一批标注、同一份邻接表，两种排名：
  A) 纯余弦（基线）
  B) 余弦 + 标题加权（decide.py 里的 bonus = min(0.25, 0.05 * |问句内容字 ∩ 标题内容字|)）

指标（每条有 gold 的查询各算一次）：
  Recall@1 / Recall@5 / MRR@5 / FP@5（前五里「不是 gold」的占比）

用法：
    python eval_ablation.py 邻接表.json 标注.json
"""

import argparse
import json
import sys

import calibrate as C
import decide as D


def content_chars_of_title(title):
    return D.content_chars(title)


def rank_a(qv, sections):
    """纯余弦。"""
    scored = []
    for s in sections:
        full = (s.get("title", "") + "。\n" + s.get("text", "")).strip()
        if not full:
            continue
        sv, _ = D.unit_vec(D.tokens(full))
        scored.append((C.cosine(qv, sv), s.get("id", "")))
    scored.sort(key=lambda x: -x[0])
    return scored


def rank_b(qv, q_chars, sections):
    """余弦 + 标题加权（与 decide.py 相同公式）。"""
    scored = []
    for s in sections:
        full = (s.get("title", "") + "。\n" + s.get("text", "")).strip()
        if not full:
            continue
        sv, _ = D.unit_vec(D.tokens(full))
        base = C.cosine(qv, sv)
        title_chars = D.content_chars(s.get("title", ""))
        bonus = min(0.25, 0.05 * len(q_chars & title_chars))
        scored.append((base + bonus, s.get("id", "")))
    scored.sort(key=lambda x: -x[0])
    return scored


def metrics(rankings, gold_sets):
    n = len(gold_sets)
    r1 = r5 = 0
    mrr = 0.0
    fp5 = 0.0
    for top, gold in zip(rankings, gold_sets):
        ids = [i for _, i in top]
        if any(g in ids[:1] for g in gold):
            r1 += 1
        if any(g in ids[:5] for g in gold):
            r5 += 1
        # MRR@5：相关段第一次出现在第几位（1..5），没进前五记 0
        for pos, i in enumerate(ids[:5], 1):
            if i in gold:
                mrr += 1.0 / pos
                break
        # FP@5：前五里不在 gold 的比例
        fp5 += sum(1 for i in ids[:5] if i not in gold) / 5.0
    return {
        "n": n,
        "recall_at1": round(r1 / n, 3) if n else None,
        "recall_at5": round(r5 / n, 3) if n else None,
        "mrr_at5": round(mrr / n, 3) if n else None,
        "fp_at5": round(fp5 / n, 3) if n else None,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("adj")
    ap.add_argument("labels")
    a = ap.parse_args()

    sections = json.load(open(a.adj, encoding="utf-8")).get("sections", [])
    labels = json.load(open(a.labels, encoding="utf-8"))

    gold_sets = []
    qs = []
    for item in labels:
        gold = item.get("gold") or []
        if not gold:
            continue
        qs.append(item["q"])
        gold_sets.append(set(gold))

    rank_a_all, rank_b_all = [], []
    for q in qs:
        qv, _ = D.unit_vec(D.tokens(q))
        q_plain = q
        for f in D.QUESTION_NEG:
            q_plain = q_plain.replace(f, "")
        q_chars = D.content_chars(q_plain)
        rank_a_all.append(rank_a(qv, sections))
        rank_b_all.append(rank_b(qv, q_chars, sections))

    print("=" * 54)
    print("标题加权 A/B 对照（只测检索排序，%d 条有 gold 的查询）" % len(qs))
    print("=" * 54)
    ma, mb = metrics(rank_a_all, gold_sets), metrics(rank_b_all, gold_sets)
    rows = [
        ("Recall@1", ma["recall_at1"], mb["recall_at1"]),
        ("Recall@5", ma["recall_at5"], mb["recall_at5"]),
        ("MRR@5   ", ma["mrr_at5"], mb["mrr_at5"]),
        ("FP@5    ", ma["fp_at5"], mb["fp_at5"]),
    ]
    print("指标         A(纯余弦)   B(标题加权)")
    for name, x, y in rows:
        print("%s      %-10s %-10s" % (name, x, y))
    print("=" * 54)
    # 逐条看「加了加权后，第一名变了没、变好还是变坏」
    print("逐条变化（@1 命中与否）：")
    for i, q in enumerate(qs):
        a1 = [i for _, i in rank_a_all[i][:1]][0] in gold_sets[i]
        b1 = [i for _, i in rank_b_all[i][:1]][0] in gold_sets[i]
        mark = "改对" if (not a1 and b1) else ("改错" if (a1 and not b1) else "   ")
        print("  [%s] %s" % (mark, q))
    return 0


if __name__ == "__main__":
    sys.exit(main())
